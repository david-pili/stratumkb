"""Dispatch the installed CLI with explicit workspace selection."""

import argparse
from pathlib import Path
import sqlite3
import sys

from . import __version__
from .context_paths import KNOWLEDGE_ROOT_VARIABLE, knowledge_root, legacy_profile


def parse_knowledge_root(value):
    """Parse a non-empty CLI --knowledge-root path argument."""
    if not value:
        raise argparse.ArgumentTypeError('must not be empty')
    return Path(value)


def split_cli_arguments(argv, parser):
    """Extract command, remaining arguments, and --knowledge-root before or after the command.

    Support both --knowledge-root PATH and --knowledge-root=PATH before and after
    the subcommand, stopping extraction at --, preserving -- and trailing tokens
    for subcommands, and matching argparse errors for missing or empty values.
    """
    selected = None
    top_level = []
    index = 0
    command = None
    rest = []

    def consume_root(tokens, pos):
        """Consume --knowledge-root PATH or --knowledge-root=PATH starting at pos."""
        token = tokens[pos]
        if token == '--knowledge-root':
            if pos + 1 >= len(tokens):
                parser.error('argument --knowledge-root: expected one argument')
            raw = tokens[pos + 1]
            if raw.startswith('-') and raw != '-':
                parser.error('argument --knowledge-root: expected one argument')
            step = 2
        else:
            raw = token.split('=', 1)[1]
            step = 1
        try:
            return parse_knowledge_root(raw), pos + step
        except argparse.ArgumentTypeError as error:
            parser.error(f'argument --knowledge-root: {error}')

    while index < len(argv):
        token = argv[index]
        if token == '--':
            if index + 1 < len(argv):
                command = argv[index + 1]
                rest = list(argv[index + 2:])
            break
        if token == '--knowledge-root' or token.startswith('--knowledge-root='):
            selected, index = consume_root(argv, index)
            continue
        if token in ('-h', '--help', '--version'):
            parser.parse_args([token])
        if token.startswith('-') and token != '-':
            top_level.append(token)
            index += 1
            continue
        command = token
        pos = index + 1
        while pos < len(argv):
            sub = argv[pos]
            if sub == '--':
                rest.extend(argv[pos:])
                break
            if sub == '--knowledge-root' or sub.startswith('--knowledge-root='):
                selected, pos = consume_root(argv, pos)
                continue
            rest.append(sub)
            pos += 1
        break

    if top_level:
        parser.parse_args(top_level)
    return selected, command, rest


def main(argv=None):
    """Run a command; reject invalid roots before workspace access and report scoped errors."""
    parser = argparse.ArgumentParser(
        prog='stratum',
        description='Persistent knowledge and bounded context for engineering.',
        epilog='Commands: build, check, features, search, read, goal, show, history, context; '
               'author, snapshot, corpus, demo, tooldocs. Use COMMAND --help for details.')
    parser.add_argument('--version', action='version', version=f'StratumKB {__version__}')
    parser.add_argument('--knowledge-root', type=parse_knowledge_root,
                        help=f'Knowledge data directory; overrides {KNOWLEDGE_ROOT_VARIABLE}')
    parser.add_argument('command', nargs='?')
    parser.add_argument('arguments', nargs=argparse.REMAINDER)
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        if '--version' not in argv and legacy_profile():
            parser.epilog += ' Unreal commands: cvar, subsystem, metadata-*.'
    except ValueError as error:
        parser.exit(1, f'{error}\n')
    selected_root, command, rest = split_cli_arguments(argv, parser)
    if command is None:
        parser.print_help()
        return
    try:
        if command == 'demo':
            from .context_demo import main as demo
            return demo(rest)
        if command == 'snapshot':
            from .context_snapshot import main as snapshot
            return snapshot(rest, knowledge=selected_root)
        before_dash = rest[:rest.index('--')] if '--' in rest else rest
        if '--help' in before_dash or '-h' in before_dash:
            root = None
        else:
            root = knowledge_root(selected_root)
        if command == 'author':
            from .context_author import main as author
            return author(root, rest)
        if command == 'corpus':
            from .consolidate_game_metadata import Corpus
            return Corpus(root).main(rest)
        if command == 'tooldocs':
            from .context_tooldocs import main as tooldocs
            return tooldocs(root, rest)
        from .context_index import main as index
        return index(root, [command, *rest])
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f'{error}\n')
