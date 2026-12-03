#!/usr/bin/env python3
"""Create an indexed knowledge workspace and source checkout from synthetic inputs."""

import argparse
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

from context_paths import PROFILE_VARIABLE, SOURCE_ROOT_VARIABLE, checkout_environment
from context_snapshot import GENERATED, KNOWLEDGE, SOURCE


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_TOOLS = (
    'consolidate_game_metadata.py', 'context_author.py', 'context_code_refs.py',
    'context_index.py', 'context_knowledge.py', 'context_metadata.py',
    'context_paths.py', 'context_research_routes.py', 'context_snapshot.py',
    'context_subsystem.py', 'context_stalker2.py',
)


def commit_fixture(repo):
    """Initialize and commit a synthetic Git repository at repo.

    Use local command-scoped demo identity and disable commit signing. Run Git
    with check=True so failures raise CalledProcessError; no remote is configured.
    """
    subprocess.run(['git', 'init', '--quiet', '--initial-branch=main', '--template='], cwd=repo, check=True)
    subprocess.run(['git', 'add', '--', '.'], cwd=repo, check=True)
    subprocess.run(['git', '-c', 'user.name=StratumKB Demo', '-c', 'user.email=demo@example.invalid',
                    '-c', 'commit.gpgsign=false', 'commit', '--quiet', '-m', 'Synthetic demo inputs'],
                   cwd=repo, check=True)


def create(destination):
    """Create a fresh synthetic source/knowledge demo at destination.

    Stage fixtures and selected runtime tools, commit both input repositories,
    then build/check the engineering index with an isolated source environment.
    Publish by renaming the staged directory and return the resolved destination.
    Reject an existing destination; failed staging is cleaned automatically.
    """
    destination = destination.resolve()
    if destination.exists():
        raise ValueError(f'Destination already exists: {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    fixtures = ROOT / 'fixtures/demo'
    with tempfile.TemporaryDirectory(prefix='.stratumkb-demo-', dir=destination.parent) as directory:
        stage = Path(directory) / 'demo'
        knowledge = stage / KNOWLEDGE
        source = stage / SOURCE
        shutil.copytree(fixtures / 'knowledge', knowledge)
        shutil.copytree(fixtures / 'source', source)
        (knowledge / 'tools').mkdir()
        for name in RUNTIME_TOOLS:
            shutil.copy2(ROOT / 'tools' / name, knowledge / 'tools' / name)
        ignored = ['__pycache__/', '/context/metadata-*', '/context/.metadata-*']
        ignored.extend('/' + path for path in sorted(GENERATED))
        (knowledge / '.gitignore').write_text('\n'.join(ignored) + '\n', encoding='utf-8')
        for repo in (knowledge, source):
            commit_fixture(repo)
        env = checkout_environment(source)
        for command in ('build', 'check'):
            subprocess.run([sys.executable, 'tools/context_index.py', command],
                           cwd=knowledge, env=env, check=True)
        stage.rename(destination)
    return destination


def main():
    """Create the requested demo and print shell commands for using its checkouts.

    Exit nonzero on invalid destinations, I/O errors or failed Git/index commands.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        destination = create(args.destination)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'{error}\n')
    print(f'cd {shlex.quote(str(destination / KNOWLEDGE))}')
    print(f'export {PROFILE_VARIABLE}=engineering')
    print(f'export {SOURCE_ROOT_VARIABLE}={shlex.quote(str(destination / SOURCE))}')
    print(f'{shlex.quote(sys.executable)} tools/context_index.py search retry_delay --kind source')


if __name__ == '__main__':
    main()
