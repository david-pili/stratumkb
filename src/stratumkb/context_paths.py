"""Resolve portable evidence paths against their owning checkout."""

import os
from pathlib import Path

MOD_DIRECTORIES = frozenset({'projects', 'profiles', 'benchmarks'})
MOD_ROOT_VARIABLE = 'UNREAL_ENGINE_MODS_ROOT'
OLD_MOD_ROOT_VARIABLE = 'STALKER2_MODS_ROOT'
SOURCE_ROOT_VARIABLE = 'STRATUMKB_SOURCE_ROOT'
PROFILE_VARIABLE = 'STRATUMKB_PROFILE'


def legacy_profile():
    """Return whether environment selection enables the optional Unreal Engine profile.

    An explicit STRATUMKB_PROFILE takes precedence and must be engineering or
    unreal-engine. Otherwise a mod root selects it only without a source root.
    Reject unsupported profiles and an obsolete root that would silently select
    engineering; do not inspect root paths.
    """
    profile = os.environ.get(PROFILE_VARIABLE)
    if profile is not None:
        if profile not in {'engineering', 'unreal-engine'}:
            raise ValueError(f'{PROFILE_VARIABLE} must be engineering or unreal-engine.')
        return profile == 'unreal-engine'
    if (SOURCE_ROOT_VARIABLE not in os.environ and MOD_ROOT_VARIABLE not in os.environ
            and OLD_MOD_ROOT_VARIABLE in os.environ):
        raise ValueError(f'{OLD_MOD_ROOT_VARIABLE} is no longer supported; use {MOD_ROOT_VARIABLE}.')
    return SOURCE_ROOT_VARIABLE not in os.environ and MOD_ROOT_VARIABLE in os.environ


def checkout_environment(source, *, legacy=False):
    """Return a subprocess environment with isolated workspace/profile selection.

    Copy the current environment, remove inherited root/profile settings, set the
    requested profile and optional source root, and disable Python bytecode writes.
    The source path is stringified, not validated; the caller owns its layout.
    """
    env = {name: value for name, value in os.environ.items()
           if name not in (MOD_ROOT_VARIABLE, OLD_MOD_ROOT_VARIABLE, SOURCE_ROOT_VARIABLE, PROFILE_VARIABLE, KNOWLEDGE_ROOT_VARIABLE)}
    env[PROFILE_VARIABLE] = 'unreal-engine' if legacy else 'engineering'
    if source is not None:
        env[MOD_ROOT_VARIABLE if legacy else SOURCE_ROOT_VARIABLE] = str(source)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    return env


def is_mod_path(value):
    """Return whether the first logical path component names a legacy mod directory."""
    return value.partition('/')[0] in MOD_DIRECTORIES


def is_external_path(value):
    """Return whether a logical path belongs to a separate source or active legacy mod checkout."""
    return value.partition('/')[0] == 'source' or (legacy_profile() and is_mod_path(value))


def source_root(knowledge_root):
    """Resolve the configured absolute source root outside the knowledge checkout.

    Require an existing directory with neither root containing the other. Raise
    ValueError with setup guidance for missing, relative, invalid or overlapping
    roots; no files are created.
    """
    configured = os.environ.get(SOURCE_ROOT_VARIABLE)
    guidance = f'Set {SOURCE_ROOT_VARIABLE} to the absolute path of the source checkout.'
    if not configured or not Path(configured).is_absolute():
        raise ValueError(guidance)
    try:
        candidate = outside_installation(configured)
        knowledge = Path(knowledge_root).resolve()
    except (OSError, RuntimeError) as error:
        raise ValueError(guidance) from error
    if not candidate.is_dir() or candidate.is_relative_to(knowledge) or knowledge.is_relative_to(candidate):
        raise ValueError(f'Use a separate source checkout. {guidance}')
    return candidate


def mod_root(knowledge_root):
    """Resolve the absolute legacy mod root and validate its projects directory.

    Reject overlap with the knowledge checkout, a missing projects directory or
    its resolved escape from the mod root. Raise ValueError with setup guidance.
    """
    configured = os.environ.get(MOD_ROOT_VARIABLE)
    guidance = f'Set {MOD_ROOT_VARIABLE} to the absolute path of the mod checkout.'
    if not configured or not Path(configured).is_absolute():
        raise ValueError(guidance)
    try:
        candidate = outside_installation(configured)
        knowledge_root = Path(knowledge_root).resolve()
        projects = (candidate / 'projects').resolve()
    except (OSError, RuntimeError) as error:
        raise ValueError(guidance) from error
    if (candidate.is_relative_to(knowledge_root) or knowledge_root.is_relative_to(candidate)
            or not projects.is_relative_to(candidate) or not projects.is_dir()):
        raise ValueError(f'Invalid mod checkout: {candidate}. {guidance}')
    return candidate


def workspace_path(root, value):
    """Resolve a portable logical path inside its owning checkout.

    The source/ prefix selects the external source root; active legacy mod paths
    select the mod root; all others use root. Reject empty, noncanonical, absolute,
    backslash or traversal paths and resolved symlink escapes with ValueError.
    The returned path need not exist; this does not verify content or freshness.
    """
    if not isinstance(value, str) or not value or '\\' in value:
        raise ValueError('invalid workspace-relative path')
    relative = Path(value)
    if relative.is_absolute() or '..' in relative.parts or relative.as_posix() != value or value == '.':
        raise ValueError('invalid workspace-relative path')
    if relative.parts[0] == 'source':
        owner = source_root(root)
        relative = Path(*relative.parts[1:])
    else:
        owner = mod_root(root) if legacy_profile() and is_mod_path(value) else Path(root).resolve()
    path = owner / relative
    try:
        contained = path.resolve().is_relative_to(owner)
    except RuntimeError as error:
        raise ValueError(f'Invalid source path: {value}') from error
    if not contained:
        raise ValueError(f'Source path escapes its checkout: {value}')
    return path


KNOWLEDGE_ROOT_VARIABLE = 'STRATUMKB_KNOWLEDGE_ROOT'


def outside_installation(path):
    """Reject data roots containing or contained by this interpreter's environment."""
    import sys
    if isinstance(path, str) and not path:
        raise ValueError('Path must not be empty.')
    environment = Path(sys.prefix).resolve()
    resolved = Path(path).resolve()
    if resolved.is_relative_to(environment) or environment.is_relative_to(resolved):
        raise ValueError('Knowledge and source roots must be separate from the Stratum installation environment.')
    return resolved


def knowledge_root(value=None):
    """Resolve explicit CLI or absolute environment selection without inferring a data root.

    Require an existing directory outside the installation environment; CLI relative
    paths resolve against the invocation directory. This function creates no files.
    """
    if value is None:
        configured = os.environ.get(KNOWLEDGE_ROOT_VARIABLE)
        if not configured or not Path(configured).is_absolute():
            raise ValueError(f'Use --knowledge-root PATH or set {KNOWLEDGE_ROOT_VARIABLE} to an absolute path.')
        value = Path(configured)
    elif isinstance(value, str) and not value:
        raise ValueError(f'Use --knowledge-root PATH or set {KNOWLEDGE_ROOT_VARIABLE} to an absolute path.')
    root = outside_installation(value)
    if not root.is_dir():
        raise ValueError(f'Knowledge root must be an existing directory: {root}')
    if not (root / 'context').resolve().is_relative_to(root):
        raise ValueError('Knowledge context directory escapes its workspace')
    active = MOD_ROOT_VARIABLE if legacy_profile() else SOURCE_ROOT_VARIABLE
    if configured_active := os.environ.get(active):
        if not Path(configured_active).is_absolute():
            guidance = (f'Set {MOD_ROOT_VARIABLE} to the absolute path of the mod checkout.'
                        if active == MOD_ROOT_VARIABLE
                        else f'Set {SOURCE_ROOT_VARIABLE} to the absolute path of the source checkout.')
            raise ValueError(guidance)
        outside_installation(configured_active)
    return root
