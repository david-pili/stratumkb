"""Invoke the installed application and locate an explicit test wheel."""

import os
from pathlib import Path
import subprocess
import sys


def command(root, script, *arguments):
    groups = {'context_author': 'author', 'context_snapshot': 'snapshot',
              'context_demo': 'demo', 'context_tooldocs': 'tooldocs'}
    return [sys.executable, '-m', 'stratumkb', '--knowledge-root', str(root),
            *([groups[script]] if script in groups else []), *map(str, arguments)]


def tool_wheel():
    selected = os.environ.get('STRATUM_TEST_WHEEL')
    if not selected:
        raise AssertionError('Set STRATUM_TEST_WHEEL to the wheel built for installed CLI tests')
    return Path(selected).resolve()
