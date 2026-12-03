#!/usr/bin/env python3
"""Freeze and prepare independent workspaces for manual knowledge-tool trials."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import email
import uuid
import venv
import zipfile

from .context_paths import MOD_ROOT_VARIABLE, OLD_MOD_ROOT_VARIABLE, PROFILE_VARIABLE, checkout_environment
from . import context_features as features


KNOWLEDGE = 'knowledge'
SOURCE = 'source'
LEGACY_LAYOUT = ('stalker2-knowledge', 'stalker2-mods')
ENGINEERING_LAYOUT = (KNOWLEDGE, SOURCE)
MANIFEST = 'manifest.json'
GENERATED = {'context/' + name for name in (
    'reference.sqlite3', 'sources.json', 'docs-index.tsv', 'source-map.tsv',
)}
LEGACY_GENERATED = GENERATED | {'context/cvar-prefixes.tsv'}


def run(args, *, cwd=None, env=None, **kwargs):
    """Run a subprocess with check=True and return CompletedProcess; propagate command failures."""
    return subprocess.run(args, cwd=cwd, env=env, check=True, **kwargs)


def relative(value):
    """Validate a canonical relative snapshot path excluding traversal and sensitive Git/agent directories."""
    path = PurePosixPath(value)
    if (not path.parts or path.is_absolute() or path.as_posix() != value
            or any(part in {'.git', '.repo.git', '.codex', '.aws', '..'} for part in path.parts)):
        raise ValueError(f'Invalid workspace path: {value}')
    return path


def file_entry(path):
    """Return mode and streamed SHA-256 identity for a regular file; reject other file types."""
    mode = path.lstat().st_mode
    if not stat.S_ISREG(mode):
        raise ValueError(f'Expected a regular file: {path}')
    with path.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'sha256': sha, 'mode': stat.S_IMODE(mode)}


def checkout_layout(workspace):
    """Identify a supported knowledge/source directory layout, rejecting symlink roots or extra entries."""
    if workspace.is_symlink() or not workspace.is_dir():
        raise ValueError(f'Expected a workspace directory: {workspace}')
    names = {path.name for path in workspace.iterdir()}
    for layout in (ENGINEERING_LAYOUT, LEGACY_LAYOUT, (KNOWLEDGE,),
                   (SOURCE,), (LEGACY_LAYOUT[1],)):
        if names == set(layout) and all((workspace / name).is_dir() for name in layout):
            return layout
    raise ValueError('Expected a supported knowledge/source workspace layout.')


def inventory(workspace):
    """Return regular-file fingerprints for a supported workspace, rejecting symlinks and unsafe paths."""
    checkout_layout(workspace)
    entries = {}
    for path in sorted(workspace.rglob('*')):
        name = path.relative_to(workspace).as_posix()
        relative(name)
        if path.is_symlink() or not path.is_dir():
            entries[name] = file_entry(path)
    return entries


def digest(payload):
    """Return the SHA-256 of a JSON payload serialized with sorted keys and compact separators."""
    encoded = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(encoded).hexdigest()


def write_manifest(stage, fields):
    """Inventory a staged workspace, write its content-addressed manifest and return the snapshot/trial ID."""
    payload = {'schema': 1, **fields, 'files': inventory(stage / 'workspace')}
    manifest = {**payload, 'id': digest(payload)}
    (stage / MANIFEST).write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return manifest['id']


def verify(directory):
    """Verify manifest identity and exact current workspace inventory, returning the manifest.

    Raise ValueError on identity/content changes. Byte equality does not establish
    semantic equivalence, agent isolation or successful engineering outcomes.
    """
    manifest = json.loads((directory / MANIFEST).read_text(encoding='utf-8'))
    payload = {key: value for key, value in manifest.items() if key != 'id'}
    if manifest.get('schema') not in (1, 2) or digest(payload) != manifest.get('id'):
        raise ValueError('Manifest digest or schema mismatch')
    layout = checkout_layout(directory / 'workspace')
    mode = manifest.get('baseline_mode', 'full-workspace')
    if mode == 'source-only':
        if (manifest.get('kind') != 'trial'
                or layout not in ((SOURCE,), (LEGACY_LAYOUT[1],))
                or manifest.get('omitted_knowledge_checkout') !=
                    (KNOWLEDGE if layout == (SOURCE,) else LEGACY_LAYOUT[0])
                or manifest.get('retained_source_inventory') != manifest['files']
                or manifest.get('patch_sha256') is not None
                or manifest.get('feature_changes') != []):
            raise ValueError('Invalid source-only trial declaration')
    elif mode != 'full-workspace' or layout in ((SOURCE,), (LEGACY_LAYOUT[1],)):
        raise ValueError('Workspace layout does not match declared baseline mode')
    if changed := differences(manifest['files'], inventory(directory / 'workspace')):
        raise ValueError('Workspace differs from manifest: ' + ', '.join(sorted(changed)[:20]))
    if 'features' in manifest:
        knowledge_name = checkout_layout(directory / 'workspace')[0]
        path = f'{knowledge_name}/{features.POLICY}'
        if manifest['files'].get(path, {}).get('sha256') != manifest['features'].get('sha256'):
            raise ValueError('Feature policy digest mismatch')
    if manifest['schema'] == 2:
        verify_toolchain(directory, manifest)
    return manifest


def differences(before, after):
    """Return paths added, removed or changed between two fingerprint mappings."""
    return {path for path in before.keys() | after.keys() if before.get(path) != after.get(path)}


def export(repo, revision, target):
    """Export a committed Git revision into a new target directory and return its commit ID.

    Validate archive members and allow only regular files/directories. Uncommitted
    working-tree changes and ignored originals are excluded; Git/I/O errors propagate.
    """
    commit = run(['git', 'rev-parse', '--verify', '--end-of-options', revision + '^{commit}'],
                 cwd=repo, stdout=subprocess.PIPE, text=True).stdout.strip()
    target.mkdir()
    with tempfile.TemporaryFile(dir=target.parent) as stream:
        run(['git', 'archive', commit], cwd=repo, stdout=stream)
        stream.seek(0)
        with tarfile.open(fileobj=stream) as archive:
            for member in archive.getmembers():
                relative(member.name)
                if not (member.isfile() or member.isdir()):
                    raise ValueError(f'Unsupported Git archive entry: {member.name}')
            archive.extractall(target, filter='data')
    return commit


def copy_ignored(repo, target, value):
    """Copy one explicitly requested ignored original into a staged checkout.

    Require a contained regular non-symlink file, no existing target, and a path
    outside known generated indexes. Verify source/destination identity around
    copying; raise ValueError for disallowed paths or a moving input.
    """
    path = relative(value)
    source = repo / path
    destination = target / path
    if (value in LEGACY_GENERATED or value.startswith(('context/metadata-', 'context/.metadata-'))
            or not source.resolve().is_relative_to(repo) or source.is_symlink()
            or not source.is_file() or destination.exists()
            or subprocess.run(['git', 'check-ignore', '-q', '--', value], cwd=repo).returncode != 0):
        raise ValueError(f'Expected an ignored original file outside generated indexes: {value}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    before = file_entry(source)
    shutil.copy2(source, destination)
    if file_entry(destination) != before or file_entry(source) != before:
        raise ValueError(f'Input changed during freeze: {value}')


def freeze(stage, args):
    """Export requested committed checkouts and explicit ignored originals into stage.

    Support knowledge-only, separate source and legacy layouts. Return the written
    snapshot manifest ID; reject source inclusions without a source checkout.
    The caller stages and publishes the destination.
    """
    workspace = stage / 'workspace'
    workspace.mkdir()
    knowledge, source = LEGACY_LAYOUT if args.mods else ENGINEERING_LAYOUT
    repos = {knowledge: args.knowledge.resolve()}
    if args.mods or args.source:
        repos[source] = (args.mods or args.source).resolve()
    elif args.include_source:
        raise ValueError('--include-source requires --source')
    revisions = {knowledge: args.knowledge_ref, source: args.source_ref}
    extras = {knowledge: sorted(set(args.include_knowledge)), source: sorted(set(args.include_source))}
    commits = {}
    for name, repo in repos.items():
        target = workspace / name
        commits[name] = export(repo, revisions[name], target)
        for value in extras[name]:
            copy_ignored(repo, target, value)
    if not args.tool_wheel:
        raise ValueError('New snapshots require --tool-wheel PATH to an explicit Stratum wheel')
    if (workspace / knowledge / 'tools/context_index.py').exists():
        raise ValueError('Remove vendored runtime tools before freezing a new snapshot')
    toolchain = capture_wheel(stage, args.tool_wheel)
    return write_manifest(stage, {'schema': 2, 'kind': 'snapshot', 'commits': commits,
                                  'ignored_inputs': extras, 'toolchain': toolchain})


def prepare(stage, args):
    """Create a full indexed or source-only trial from a verified frozen snapshot.

    Source-only copies only the separate frozen source and checks its inventory.
    Full mode copies inputs, optionally applying a patch whose actual changes match the
    allowlist, then build/check fresh text indexes under an isolated environment.
    Reject inherited generated indexes and unexpected file changes. This does
    not launch agents or enforce filesystem isolation between evaluation arms.
    """
    source = args.snapshot.resolve()
    snapshot = verify(source)
    if snapshot['kind'] != 'snapshot':
        raise ValueError('Prepare requires a frozen snapshot')
    if args.source_only:
        if args.features is not None or args.tool_wheel is not None or args.environment_root is not None:
            raise ValueError('--source-only rejects --features, --tool-wheel and --environment-root')
        if args.patch or args.allow_change:
            raise ValueError('--source-only rejects --patch and --allow-change')
        layout = checkout_layout(source / 'workspace')
        if len(layout) != 2:
            raise ValueError('--source-only requires a frozen snapshot with a separate source checkout')
        knowledge_name, source_name = layout
        workspace = stage / 'workspace'
        workspace.mkdir()
        shutil.copytree(source / 'workspace' / source_name, workspace / source_name)
        retained = {path: entry for path, entry in snapshot['files'].items()
                    if path.startswith(source_name + '/')}
        if inventory(workspace) != retained or verify(source) != snapshot:
            raise ValueError('Input changed during source-only preparation')
        return write_manifest(stage, {
            'schema': snapshot['schema'], 'kind': 'trial', 'snapshot': snapshot['id'], 'baseline_mode': 'source-only',
            'retained_source_inventory': retained,
            'omitted_knowledge_checkout': knowledge_name,
            'patch_sha256': None, 'feature_changes': [],
        })
    if snapshot['schema'] == 1 and (args.tool_wheel or args.environment_root):
        raise ValueError('Historical snapshots use their captured tools, not external wheels/environments')
    if bool(args.patch) != bool(args.allow_change):
        raise ValueError('Supply both --patch and explicit --allow-change paths for a candidate')
    workspace = stage / 'workspace'
    shutil.copytree(source / 'workspace', workspace)
    layout = checkout_layout(workspace)
    knowledge_name = layout[0]
    source_name = layout[1] if len(layout) > 1 else None
    knowledge = workspace / knowledge_name
    legacy = (knowledge_name, source_name) == LEGACY_LAYOUT
    generated = LEGACY_GENERATED if legacy else GENERATED
    patch_hash = None
    changes = []
    if features.POLICY in args.allow_change:
        raise ValueError('Candidate patches cannot target reserved ' + features.POLICY)
    if args.patch:
        permitted = {f'{knowledge_name}/{relative(path)}' for path in args.allow_change}
        patch = args.patch.resolve().read_bytes()
        patch_hash = hashlib.sha256(patch).hexdigest()
        env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(workspace))
        run(['git', 'apply', '--check', '-'], cwd=knowledge, env=env, input=patch)
        run(['git', 'apply', '-'], cwd=knowledge, env=env, input=patch)
        changes = sorted(differences(snapshot['files'], inventory(workspace)))
        if set(changes) != permitted or any(path in LEGACY_GENERATED for path in args.allow_change):
            raise ValueError(f'Candidate changes must exactly match --allow-change: {changes}')
    feature_selection = getattr(args, 'features', None)
    if feature_selection is not None and getattr(args, 'source_only', False):
        raise ValueError('Cannot combine source-only preparation with --features')
    policy = (features.selection(feature_selection) if feature_selection is not None
              else features.load(knowledge))
    selected = feature_selection if feature_selection is not None else (
        'snapshot' if (knowledge / features.POLICY).exists() else 'full')
    before_policy = inventory(workspace)
    policy_path = knowledge / features.POLICY
    policy_path.parent.mkdir(parents=True, exist_ok=True)
    policy_path.write_text(json.dumps(policy, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    policy_changes = sorted(differences(before_policy, inventory(workspace)))
    policy_identity = file_entry(policy_path)['sha256']
    if any((knowledge / path).exists() for path in LEGACY_GENERATED):
        raise ValueError('Generated text indexes must be built in the trial')
    env = checkout_environment(workspace / source_name if source_name else None, legacy=legacy)
    tool_fields = {}
    if snapshot['schema'] == 2:
        wheel = args.tool_wheel or (source / snapshot['toolchain']['path'])
        toolchain = capture_wheel(stage, wheel)
        environment = create_environment(args, stage / toolchain['path'])
        command = [str(environment / 'bin/python'), '-I', '-m', 'stratumkb',
                   '--knowledge-root', str(knowledge)]
        tool_fields = {'schema': 2, 'toolchain': toolchain,
                       'environment': {'path': str(environment), 'python': sys.version.split()[0]}}
        inspection = run([*command, 'features', '--json'], cwd=knowledge, env=env,
                         stdout=subprocess.PIPE, text=True)
        if json.loads(inspection.stdout).get('declared') != policy['switches']:
            raise ValueError('Trial tools did not resolve the materialized feature policy')
    else:
        # Historical tools select their own old/new mod root without rewriting captures.
        if legacy:
            env.pop(PROFILE_VARIABLE)
            env[OLD_MOD_ROOT_VARIABLE] = env[MOD_ROOT_VARIABLE]
        command = [sys.executable, 'tools/context_index.py']
        if (knowledge / 'tools/context_features.py').is_file():
            inspection = run([*command, 'features', '--json'], cwd=knowledge, env=env,
                             stdout=subprocess.PIPE, text=True)
            if json.loads(inspection.stdout).get('declared') != policy['switches']:
                raise ValueError('Trial tools did not resolve the materialized feature policy')
        elif policy != features.resolve('full'):
            raise ValueError('Snapshot tools do not support feature policies; supply a reviewed implementation patch')
    for action in ('build', 'check'):
        run([*command, action], cwd=knowledge, env=env)
    files = inventory(workspace)
    expected = set(changes) | set(policy_changes) | {f'{knowledge_name}/{path}' for path in generated}
    if differences(snapshot['files'], files) != expected:
        raise ValueError('Index generation changed unexpected files')
    return write_manifest(stage, {**tool_fields, 'kind': 'trial', 'snapshot': snapshot['id'],
                                  'patch_sha256': patch_hash, 'feature_changes': changes,
                                  'features': {'selection': selected, 'sha256': policy_identity,
                                               'materialization_changes': policy_changes}})


def publish(args, operation):
    """Stage a freeze/prepare operation and rename it to a new destination.

    Reject existing destinations and destinations nested in input trees. Clean
    failed staging and print the resulting ID/path. Publication is a directory
    rename with an existence check, not the corpus no-replace publication primitive.
    """
    from .context_paths import outside_installation
    destination = outside_installation(args.destination)
    inputs = (tuple(path for path in (args.knowledge, args.mods or args.source) if path is not None)
              if operation is freeze else (args.snapshot,))
    if any(destination.is_relative_to(path.resolve()) for path in inputs):
        raise ValueError('Place the destination outside the input trees')
    if destination.exists():
        raise ValueError(f'Destination already exists: {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.context-snapshot-', dir=destination.parent) as tmp:
        stage = Path(tmp) / 'stage'
        stage.mkdir()
        args.created_environment = None
        try:
            identity = operation(stage, args)
            if destination.exists():
                raise ValueError(f'Destination already exists: {destination}')
            stage.rename(destination)
        except BaseException:
            if args.created_environment is not None:
                shutil.rmtree(args.created_environment, ignore_errors=True)
            raise
    print(f'{identity} {destination}')


def main(argv=None, *, knowledge=None):
    """Dispatch snapshot freeze, prepare or verify and exit nonzero on invalid inputs or failed commands."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    command = commands.add_parser('freeze')
    command.add_argument('destination', type=Path)
    command.add_argument('--knowledge', type=Path, default=knowledge)
    source = command.add_mutually_exclusive_group()
    source.add_argument('--source', type=Path, help='Optional external source checkout')
    source.add_argument('--mods', type=Path, help=argparse.SUPPRESS)
    command.add_argument('--tool-wheel', type=Path, help='Explicit Stratum wheel to capture')
    command.add_argument('--knowledge-ref', default='HEAD')
    command.add_argument('--source-ref', default='HEAD')
    command.add_argument('--mods-ref', dest='source_ref', default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    command.add_argument('--include-knowledge', action='append', default=[])
    command.add_argument('--include-source', action='append', default=[])
    command.add_argument('--include-mods', dest='include_source', action='append',
                         default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    command = commands.add_parser('prepare')
    command.add_argument('snapshot', type=Path)
    command.add_argument('destination', type=Path)
    command.add_argument('--source-only', action='store_true',
                         help='Retain only the frozen separate source checkout; run no Stratum tools')
    command.add_argument('--tool-wheel', type=Path, help='Explicit candidate wheel replacing the captured version')
    command.add_argument('--environment-root', type=Path, help='External parent for a fresh trial virtualenv')
    command.add_argument('--features', metavar='full|off|PATH')
    command.add_argument('--patch', type=Path)
    command.add_argument('--allow-change', action='append', default=[])
    command = commands.add_parser('verify')
    command.add_argument('directory', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'freeze':
            from .context_paths import knowledge_root, outside_installation
            args.knowledge = knowledge_root(args.knowledge)
            if args.mods or args.source:
                outside_installation(args.mods or args.source)
        if args.command == 'verify':
            manifest = verify(args.directory)
            print(f"Verified {manifest['kind']} {manifest['id']}")
        else:
            publish(args, freeze if args.command == 'freeze' else prepare)
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError) as error:
        parser.exit(1, f'{error}\n')




def wheel_identity(path):
    """Validate a regular Stratum wheel and return its immutable package identity."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.suffix != '.whl':
        raise ValueError('Expected a regular Stratum .whl file')
    try:
        with zipfile.ZipFile(path) as archive:
            names = [name for name in archive.namelist() if name.endswith('.dist-info/METADATA')]
            if len(names) != 1:
                raise ValueError('Wheel must contain exactly one distribution')
            metadata = email.message_from_bytes(archive.read(names[0]))
            if metadata['Name'] != 'stratumkb' or not metadata['Version']:
                raise ValueError('Wheel must identify the stratumkb distribution and version')
            if metadata.get_all('Requires-Dist'):
                raise ValueError('Trial wheels must retain the dependency-free Stratum runtime')
        return {'sha256': file_entry(path)['sha256'], 'version': metadata['Version']}
    except (zipfile.BadZipFile, KeyError) as error:
        raise ValueError(f'Invalid Stratum wheel: {error}') from error


def capture_wheel(stage, wheel):
    """Copy a selected wheel outside project data and detect a changing input."""
    wheel = Path(wheel)
    identity = wheel_identity(wheel)
    target = stage / 'toolchain' / wheel.name
    target.parent.mkdir()
    shutil.copyfile(wheel, target)
    if wheel_identity(target) != identity or wheel_identity(wheel) != identity:
        raise ValueError('Wheel changed during capture')
    return {'path': 'toolchain/' + wheel.name, **identity}


def verify_toolchain(directory, manifest):
    """Verify schema-2 wheel bytes and declarations without requiring a live virtualenv."""
    expected = {MANIFEST, 'workspace'}
    if manifest.get('baseline_mode') != 'source-only':
        expected.add('toolchain')
    if {path.name for path in directory.iterdir()} != expected:
        raise ValueError('Unexpected snapshot/trial files outside the declared inventory')
    if manifest.get('baseline_mode') == 'source-only':
        if 'toolchain' in manifest or 'environment' in manifest or (directory / 'toolchain').exists():
            raise ValueError('Source-only trials must omit the Stratum toolchain and environment')
        return
    identity = manifest.get('toolchain')
    if not isinstance(identity, dict) or set(identity) != {'path', 'sha256', 'version'}:
        raise ValueError('Missing or invalid captured toolchain')
    path = relative(identity['path'])
    if len(path.parts) != 2 or path.parts[0] != 'toolchain':
        raise ValueError('Invalid captured wheel path')
    target = directory / path
    if target.parent.is_symlink() or set(target.parent.iterdir()) != {target}:
        raise ValueError('Unexpected captured toolchain files')
    if wheel_identity(target) != {key: identity[key] for key in ('sha256', 'version')}:
        raise ValueError('Captured wheel identity mismatch')


def create_environment(args, wheel):
    """Create a fresh external virtualenv at its permanent path and install offline.

    Remember the owned path for publication failure cleanup. Do not copy or rename
    environments, inherit user installation settings, or download dependencies.
    """
    parent = (args.environment_root or Path.home() / '.local/share/stratum/trial-venvs').resolve()
    protected = [args.snapshot.resolve(), args.destination.resolve(), Path(sys.prefix).resolve()]
    for root in protected:
        if parent.is_relative_to(root) or root.is_relative_to(parent):
            raise ValueError('Trial environment root must be separate from input/output workspaces and the installation')
    parent.mkdir(parents=True, exist_ok=True)
    environment = parent / ('trial-' + uuid.uuid4().hex)
    # mkdir reserves the final name; publication owns cleanup from this point.
    environment.mkdir()
    args.created_environment = environment
    venv.EnvBuilder(with_pip=True).create(environment)
    run([str(environment / 'bin/python'), '-I', '-m', 'pip', '--isolated', 'install',
         '--no-index', '--no-deps', '--no-cache-dir', str(wheel.resolve())],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return environment
