"""Dispatch the installed CLI with explicit workspace selection."""

import argparse
from pathlib import Path
import sqlite3
import sys

from . import __version__
from .context_paths import KNOWLEDGE_ROOT_VARIABLE, knowledge_root, legacy_profile


def main(argv=None):
    """Run a command; reject invalid roots before workspace access and report scoped errors."""
    parser = argparse.ArgumentParser(
        prog='stratum',
        description='Persistent knowledge and bounded context for engineering.',
        epilog='Commands: build, check, features, search, read, goal, show, history, context; '
               'author, snapshot, corpus, demo, tooldocs. Use COMMAND --help for details.')
    parser.add_argument('--version', action='version', version=f'StratumKB {__version__}')
    parser.add_argument('--knowledge-root', type=Path,
                        help=f'Knowledge data directory; overrides {KNOWLEDGE_ROOT_VARIABLE}')
    parser.add_argument('command', nargs='?')
    parser.add_argument('arguments', nargs=argparse.REMAINDER)
    if argv is None:
        argv = sys.argv[1:]
    try:
        if '--version' not in argv and legacy_profile():
            parser.epilog += ' Unreal commands: cvar, subsystem, metadata-*.'
    except ValueError as error:
        parser.exit(1, f'{error}\n')
    args = parser.parse_args(argv)
    rest = args.arguments
    if args.command is None:
        parser.print_help()
        return
    try:
        if args.command == 'demo':
            from .context_demo import main as demo
            return demo(rest)
        if args.command == 'snapshot':
            from .context_snapshot import main as snapshot
            return snapshot(rest, knowledge=args.knowledge_root)
        if '--help' in rest or '-h' in rest:
            root = None
        else:
            root = knowledge_root(args.knowledge_root)
        if args.command == 'author':
            from .context_author import main as author
            return author(root, rest)
        if args.command == 'corpus':
            from .consolidate_game_metadata import Corpus
            return Corpus(root).main(rest)
        if args.command == 'tooldocs':
            from .context_tooldocs import main as tooldocs
            return tooldocs(root, rest)
        from .context_index import main as index
        return index(root, [args.command, *rest])
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f'{error}\n')
