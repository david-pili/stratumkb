"""Normalize lexical search queries and render bounded retrieval results."""

from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

from . import context_knowledge as knowledge
from .context_paths import is_external_path

TERM_PATTERN = re.compile(r'\w+(?:(?:[.:]+|->)\w+)*')


def clean(text: str) -> str:
    """Collapse runs of whitespace into single spaces for compact result summaries."""
    return re.sub(r'\s+', ' ', text).strip()


def extract_terms(raw_query: str) -> list[str]:
    """Extract qualified identifier and word terms from a raw search query."""
    return TERM_PATTERN.findall(raw_query)


def build_fts_query(raw_query: str) -> tuple[str, list[str]]:
    """Build an FTS5 MATCH expression and return it alongside extracted terms.

    Qualified identifiers containing dots, colons, or arrows are quoted as
    adjacent-token FTS5 phrases and combined with AND. Raise ValueError when no
    searchable terms can be extracted.
    """
    terms = extract_terms(raw_query)
    if not terms:
        raise ValueError('Enter search terms')
    expr = ' AND '.join('"' + term.replace('"', '""') + '"' for term in terms)
    return expr, terms


def select_matching_line(body: str, terms: list[str], chunk_line: int) -> tuple[int, str, int]:
    """Return (matched_line_no, matched_line_text, zero_based_idx) within a chunk body.

    Prefer the first line matching all extracted terms case-insensitively (or
    all constituent sub-tokens when terms use separators), else the first line
    matching any extracted term (or sub-token), else the chunk's first line.
    """
    chunk_line = int(chunk_line)
    lines = body.splitlines()
    if not lines:
        return chunk_line, '', 0
    if not terms:
        return chunk_line, lines[0], 0
    folded_terms = [term.casefold() for term in terms]
    subtokens = [sub for term in folded_terms for sub in re.findall(r'\w+', term)]
    folded_lines = [line.casefold() for line in lines]

    for idx, line_cf in enumerate(folded_lines):
        if all(term in line_cf for term in folded_terms):
            return chunk_line + idx, lines[idx], idx
    if subtokens:
        for idx, line_cf in enumerate(folded_lines):
            if all(sub in line_cf for sub in subtokens):
                return chunk_line + idx, lines[idx], idx
    for idx, line_cf in enumerate(folded_lines):
        if any(term in line_cf for term in folded_terms):
            return chunk_line + idx, lines[idx], idx
    if subtokens:
        for idx, line_cf in enumerate(folded_lines):
            if any(sub in line_cf for sub in subtokens):
                return chunk_line + idx, lines[idx], idx
    return chunk_line, lines[0], 0


def format_compact(
    kind: str,
    title: str,
    path: str,
    chunk_line: int,
    body: str,
    terms: list[str],
    chars: int,
) -> str:
    """Format a search hit as a single line showing path, matched line, kind, and summary."""
    chunk_line = int(chunk_line)
    if kind == 'cvar':
        match_line = chunk_line
        summary = f'{title} — {clean(body)}'
    else:
        match_line, matched_line, _ = select_matching_line(body, terms, chunk_line)
        cleaned = clean(matched_line)
        summary = cleaned if cleaned else str(title)
    max_len = min(chars, 160)
    if len(summary) > max_len:
        summary = (summary[:max_len - 3] + '...') if max_len >= 3 else summary[:max_len]
    return f'{path}:{match_line} [{kind}] {summary}'


def format_context_lines(
    kind: str,
    title: str,
    path: str,
    chunk_line: int,
    body: str,
    terms: list[str],
    context_lines: int,
    chars: int,
) -> str:
    """Format a search hit with numbered surrounding context lines from its chunk body."""
    if not 0 <= context_lines <= 50:
        raise ValueError('context-lines must be 0..50')
    chunk_line = int(chunk_line)
    if kind == 'cvar':
        return f'[{kind}] {title}\n{path}:{chunk_line}\n{chunk_line}: {title} — {body[:chars]}\n'
    body_lines = body.splitlines()
    match_line, _, idx = select_matching_line(body, terms, chunk_line)
    start = max(0, idx - context_lines)
    end = min(len(body_lines), idx + context_lines + 1)
    rendered = '\n'.join(f'{chunk_line + i}: {body_lines[i]}' for i in range(start, end))[:chars]
    return f'[{kind}] {title}\n{path}:{match_line}\n{rendered}\n'


def _indexed_external_sources(root: Path, connection: sqlite3.Connection) -> dict[str, str]:
    """Return expected external input hashes after checking database/manifest generation coupling."""
    raw = ((root / 'context') / 'sources.json').read_bytes()
    if connection.execute('SELECT manifest_sha256 FROM snapshot').fetchone() != (knowledge.digest(raw),):
        raise ValueError('Index generation mismatch. Run build and check before using source routes.')
    return {
        entry['path']: entry['sha256']
        for entry in json.loads(raw)['inputs']
        if is_external_path(entry['path'])
    }


def run_search(
    root: Path,
    connection: sqlite3.Connection,
    raw_query: str,
    *,
    kind: str | None = None,
    limit: int = 5,
    chars: int = 850,
    path_prefix: str | None = None,
    files_only: bool = False,
    compact: bool = False,
    context_lines: int | None = None,
    cvar_enabled: bool = True,
    history_enabled: bool = True,
) -> tuple[list[str], bool]:
    """Execute a normalized FTS5 search, verify external sources, and render lines.

    Return (rendered_lines, matched) where matched indicates whether any SQL row
    matched the query filters. External source paths are verified via SourceCheck
    against indexed hashes before emitting any path, line, or excerpt; unverified
    external paths emit one deduplicated notice and withhold their hits.
    """
    mode_count = sum((bool(files_only), bool(compact), context_lines is not None))
    if mode_count > 1:
        raise ValueError('Conflicting output mode selectors.')
    if limit < 1:
        raise ValueError('limit must be at least 1')
    if chars < 1:
        raise ValueError('chars must be at least 1')
    if path_prefix is not None and not path_prefix:
        raise ValueError('path prefix must not be empty')
    if context_lines is not None and not 0 <= context_lines <= 50:
        raise ValueError('context-lines must be 0..50')

    fts_expr, terms = build_fts_query(raw_query)

    if files_only:
        columns = 'path'
    elif compact or context_lines is not None:
        columns = 'kind,title,path,line,body'
    else:
        columns = 'kind,title,path,line,snippet(search,4,"[", "]", " ... ",48)'

    sql = f'SELECT {columns} FROM search WHERE search MATCH ?'
    params: list[object] = [fts_expr]
    if not cvar_enabled:
        sql += " AND kind != 'cvar'"
    if not history_enabled:
        sql += " AND path NOT IN (SELECT path FROM knowledge WHERE id != 'taxonomy' AND id NOT LIKE 'capability:%')"
    if kind:
        sql += ' AND kind = ?'
        params.append(kind)
    if path_prefix is not None:
        sql += ' AND substr(path, 1, ?) = ?'
        params.extend((len(path_prefix), path_prefix))
    sql += ' ORDER BY bm25(search), path, CAST(line AS INTEGER)'
    if not files_only:
        sql += ' LIMIT ?'
        params.append(limit)

    source_check = knowledge.SourceCheck(root)
    withheld: set[str] = set()
    rendered: list[str] = []

    if files_only:
        external_sources: dict[str, str] | None = None
        emitted_files: set[str] = set()
        saw_rows = False
        with closing(connection.execute(sql, params)) as cursor:
            for (path,) in cursor:
                saw_rows = True
                if path in emitted_files or path in withheld:
                    continue
                if is_external_path(path):
                    if external_sources is None:
                        external_sources = _indexed_external_sources(root, connection)
                    state = source_check.status(path, external_sources.get(path))
                    if state != 'verified':
                        rendered.append(f'Source {state} [{path}]. {knowledge.REBUILD}')
                        withheld.add(path)
                        continue
                emitted_files.add(path)
                rendered.append(path)
                if len(emitted_files) == limit:
                    break
        return rendered, saw_rows

    rows = connection.execute(sql, params).fetchall()
    external_sources = (
        _indexed_external_sources(root, connection)
        if any(is_external_path(row[2]) for row in rows)
        else {}
    )
    for row_kind, title, path, line, payload in rows:
        if is_external_path(path):
            state = source_check.status(path, external_sources.get(path))
            if state != 'verified':
                if path not in withheld:
                    rendered.append(f'Source {state} [{path}]. {knowledge.REBUILD}')
                    withheld.add(path)
                continue
        if compact:
            rendered.append(format_compact(row_kind, title, path, line, payload, terms, chars))
        elif context_lines is not None:
            rendered.append(
                format_context_lines(row_kind, title, path, line, payload, terms, context_lines, chars)
            )
        else:
            rendered.append(f'[{row_kind}] {title}\n{path}:{line}\n{payload[:chars]}\n')
    return rendered, bool(rows)
