"""Summarize a local Codex rollout as auditable JSON for offline trial comparison."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import shlex
import sys


CATEGORIES = ('retrieval', 'maintenance', 'authoring', 'direct_read', 'validation', 'other')
TOKEN_FIELDS = ('input_tokens', 'cached_input_tokens', 'cache_write_input_tokens',
                'output_tokens', 'reasoning_output_tokens', 'total_tokens')
RETRIEVAL = {'search', 'read', 'context', 'goal', 'history', 'show', 'subsystem', 'cvar',
             'metadata-search', 'metadata-detail', 'metadata-code', 'metadata-resolve'}

# Keep quoted operators inside words. Reject unsupported syntax instead of scanning its contents.
WORD = re.compile(r"""(?:[^\s'"\\;&|()<>`]+|'[^']*'|"(?:(?:\\.)|[^"\\])*"|\\.)+""")
REDIRECT = re.compile(r'(?:[0-9]+)?(?:>>?|<)(?:&[0-9]+|\s*)')
HEREDOC = re.compile(r"""\s*(python[\d.]*\s+-|cat)\s*<<\s*(['"]?)(\w+)\2\s*""")
PYTHON = re.compile(r'python(?:\d+(?:\.\d+)*)?')


def shell_segments(script):
    """Yield literal argv segments of simple shell lists, skipping supported heredoc bodies.

    Raise ValueError for unsupported shell grammar. Classification is atomic per script.
    Lists and pipelines describe submitted commands, without per-segment runtime status.
    """
    lines = iter(script.split('\n'))
    for line in lines:
        heredoc = HEREDOC.fullmatch(line)
        if heredoc:
            if not any(body == heredoc[3] for body in lines):
                raise ValueError('unterminated heredoc')
            yield heredoc[1].split()
            continue
        pos = 0
        words = []
        while pos < len(line):
            char = line[pos]
            if char.isspace():
                pos += 1
                continue
            if char == '#':
                break
            if line.startswith(('<<', '<(', '>('), pos):
                raise ValueError('unsupported shell input')
            redirect = REDIRECT.match(line, pos)
            if redirect:
                pos = redirect.end()
                if '&' not in redirect[0]:
                    target = WORD.match(line, pos)
                    if not target:
                        raise ValueError('unsupported redirection')
                    pos = target.end()
                continue
            if char in ';|&':
                if words:
                    yield words
                    words = []
                pos += 2 if line[pos:pos + 2] in ('&&', '||') else 1
                continue
            match = WORD.match(line, pos)
            if not match:
                raise ValueError('unsupported shell syntax')
            word = shlex.split(match[0])[0]
            if not words and word in {'if', 'for', 'case', 'while', 'until', 'function',
                                      'select', '!', '{', 'time', '[['}:
                raise ValueError('unsupported shell control flow')
            words.append(word)
            pos = match.end()
        if words:
            yield words


def classify(argv):
    """Return a category and compact command label without paths, query text or source."""
    words = list(argv)
    if words and Path(words[0]).name == 'env':
        words.pop(0)
    while words and re.match(r'^[A-Za-z_]\w*=', words[0]):
        words.pop(0)
    if not words:
        return 'other', 'assignment'
    name = Path(words[0]).name
    args = words[1:]
    if PYTHON.fullmatch(name):
        if args[:2] in (['-m', 'unittest'], ['-m', 'pytest']):
            return 'validation', 'python ' + ' '.join(args[:2])
        if args and args[0].endswith('.py'):
            name, args = Path(args[0]).name, args[1:]
    first = args[0] if args else ''
    if name == 'context_index.py':
        if first in RETRIEVAL:
            return 'retrieval', f'{name} {first}'
        if first in {'build', 'check', 'metadata-build', 'metadata-check'}:
            return 'maintenance', f'{name} {first}'
    if name == 'context_tooldocs.py' and (not args or first == '--check'):
        return 'maintenance', (name + ' ' + first).strip()
    if name == 'context_author.py' and first in {'types', 'ref', 'template', 'check'}:
        return 'authoring', f'{name} {first}'
    if name in {'cat', 'rg', 'grep', 'head', 'tail', 'less', 'find', 'ls', 'wc'}:
        return 'direct_read', name
    if name == 'sed' and first == '-n':
        return 'direct_read', 'sed -n'
    if name == 'git' and first == 'diff' and '--check' in args:
        return 'validation', 'git diff --check'
    if name == 'git' and first in {'status', 'diff', 'show', 'log', 'ls-files', 'grep'}:
        return 'direct_read', f'git {first}'
    if name == 'pytest':
        return 'validation', name
    return 'other', 'unclassified'


def command_labels(command):
    """Classify a recorded process argv or the literal segments in sh/bash -c wrappers."""
    if not isinstance(command, list) or not command or not all(isinstance(w, str) for w in command):
        raise ValueError('missing argv')
    if Path(command[0]).name in {'bash', 'sh', 'zsh', 'fish', 'dash'}:
        if (Path(command[0]).name in {'bash', 'sh', 'dash'} and len(command) == 3
                and command[1] in {'-c', '-lc'}):
            return [classify(words) for words in shell_segments(command[2])]
        raise ValueError('unsupported shell wrapper')
    return [classify(command)]


def summarize(stream):
    """Read one JSONL stream, retaining event locators, classifications and final counters."""
    runs = []
    counts = dict.fromkeys(CATEGORIES, 0)
    seen = set()
    first = last = None
    tokens = {}
    token_line = session_id = None
    recognized = False
    for line, raw in enumerate(stream, 1):
        if not raw.strip():
            continue
        try:
            record = json.loads(raw)
            if not isinstance(record, dict) or not isinstance(record.get('payload'), dict):
                raise ValueError('expected an event object with a payload object')
            kind, data = record.get('type'), record['payload']
            stamp = record.get('timestamp')
            if stamp is not None:
                point = datetime.fromisoformat(stamp)
                if point.utcoffset() is None:
                    raise ValueError('expected timestamp with UTC offset')
                last = (line, point)
                if first is None:
                    first = last
            if kind == 'session_meta':
                recognized = True
                new_id = data.get('session_id') or data.get('id')
                if new_id and session_id and session_id != new_id:
                    raise ValueError('multiple sessions in one input')
                session_id = new_id or session_id
            usage = None
            if kind == 'event_msg' and data.get('type') == 'token_count':
                info = data.get('info')
                if isinstance(info, dict):
                    usage = info.get('total_token_usage')
            elif kind == 'token_usage_record':
                usage = data.get('thread_token_usage')
            if isinstance(usage, dict):
                recognized = True
                tokens, token_line = usage, line
            if kind != 'event_msg' or data.get('type') != 'item_completed':
                continue
            item = data.get('item')
            if not isinstance(item, dict) or item.get('type') != 'CommandExecution':
                continue
            recognized = True
            event_id = item.get('id')
            if event_id and event_id in seen:
                continue
            seen.add(event_id)
            entry = {'line': line, 'exit_code': item.get('exit_code'), 'commands': []}
            runs.append(entry)
            try:
                labels = command_labels(item.get('command'))
            except ValueError as exc:
                entry['unparsed'] = str(exc)
                continue
            for category, label in labels:
                counts[category] += 1
                entry['commands'].append({'category': category, 'command': label})
        except (ValueError, TypeError) as exc:
            raise ValueError(f'line {line}: {exc}') from exc
    if not recognized:
        raise ValueError('no supported Codex session or telemetry records')
    elapsed = (last[1] - first[1]).total_seconds() if first and first != last else None
    if elapsed is not None and elapsed < 0:
        raise ValueError('last timestamp precedes first timestamp')
    if not any('unparsed' not in run for run in runs):
        counts = dict.fromkeys(CATEGORIES)
    return {'schema_version': 1, 'session_id': session_id,
            'elapsed_seconds': elapsed, 'timestamp_lines': [first[0], last[0]] if first else [],
            'cumulative_tokens': {key: tokens.get(key) for key in TOKEN_FIELDS},
            'token_line': token_line, 'command_executions': len(runs) if runs else None,
            'observed_counts': counts, 'executions': runs}


def main():
    """Print one JSON report to stdout or a diagnostic to stderr on invalid input."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rollout', type=Path, help='local Codex rollout JSONL')
    args = parser.parse_args()
    try:
        with args.rollout.open(encoding='utf-8') as stream:
            report = summarize(stream)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{args.rollout}: {exc}\n')
    json.dump(report, sys.stdout, indent=2)
    print()


if __name__ == '__main__':
    main()

