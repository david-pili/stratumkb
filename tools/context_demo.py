#!/usr/bin/env python3
"""Create an indexed knowledge workspace and mod checkout from synthetic inputs."""

import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

from context_snapshot import GENERATED, KNOWLEDGE, MODS


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_TOOLS = (
    'consolidate_game_metadata.py', 'context_author.py', 'context_code_refs.py',
    'context_index.py', 'context_knowledge.py', 'context_metadata.py',
    'context_paths.py', 'context_research_routes.py', 'context_snapshot.py',
    'context_subsystem.py',
)


def commit_fixture(repo):
    subprocess.run(['git', 'init', '--quiet', '--initial-branch=main', '--template='], cwd=repo, check=True)
    subprocess.run(['git', 'add', '--', '.'], cwd=repo, check=True)
    subprocess.run(['git', '-c', 'user.name=StratumKB Demo', '-c', 'user.email=demo@example.invalid',
                    '-c', 'commit.gpgsign=false', 'commit', '--quiet', '-m', 'Synthetic demo inputs'],
                   cwd=repo, check=True)


def create(destination):
    destination = destination.resolve()
    if destination.exists():
        raise ValueError(f'Destination already exists: {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    fixtures = ROOT / 'fixtures/demo'
    with tempfile.TemporaryDirectory(prefix='.stratumkb-demo-', dir=destination.parent) as directory:
        stage = Path(directory) / 'demo'
        knowledge = stage / KNOWLEDGE
        mods = stage / MODS
        shutil.copytree(fixtures / 'knowledge', knowledge)
        shutil.copytree(fixtures / 'mods', mods)
        (knowledge / 'tools').mkdir()
        for name in RUNTIME_TOOLS:
            shutil.copy2(ROOT / 'tools' / name, knowledge / 'tools' / name)
        ignored = ['__pycache__/', '/context/metadata-*', '/context/.metadata-*']
        ignored.extend('/' + path for path in sorted(GENERATED))
        (knowledge / '.gitignore').write_text('\n'.join(ignored) + '\n', encoding='utf-8')
        for repo in (knowledge, mods):
            commit_fixture(repo)
        env = dict(os.environ, STALKER2_MODS_ROOT=str(mods), PYTHONDONTWRITEBYTECODE='1')
        for command in ('build', 'check'):
            subprocess.run([sys.executable, 'tools/context_index.py', command],
                           cwd=knowledge, env=env, check=True)
        stage.rename(destination)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        destination = create(args.destination)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'{error}\n')
    print(f'cd {shlex.quote(str(destination / KNOWLEDGE))}')
    print(f'export STALKER2_MODS_ROOT={shlex.quote(str(destination / MODS))}')
    print(f'{shlex.quote(sys.executable)} tools/context_index.py cvar r.Demo.Visibility')


if __name__ == '__main__':
    main()
