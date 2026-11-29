"""Resolve portable evidence paths against their owning checkout."""

import os
from pathlib import Path

MOD_DIRECTORIES = frozenset({'projects', 'profiles', 'benchmarks'})
MOD_ROOT_VARIABLE = 'STALKER2_MODS_ROOT'


def is_mod_path(value):
    return value.partition('/')[0] in MOD_DIRECTORIES


def mod_root(knowledge_root):
    configured = os.environ.get(MOD_ROOT_VARIABLE)
    guidance = f'Set {MOD_ROOT_VARIABLE} to the absolute path of the stalker2-mods checkout.'
    if not configured or not Path(configured).is_absolute():
        raise ValueError(guidance)
    try:
        candidate = Path(configured).resolve()
        knowledge_root = knowledge_root.resolve()
        projects = (candidate / 'projects').resolve()
    except (OSError, RuntimeError) as error:
        raise ValueError(guidance) from error
    if (candidate.is_relative_to(knowledge_root) or knowledge_root.is_relative_to(candidate)
            or not projects.is_relative_to(candidate) or not projects.is_dir()):
        raise ValueError(f'Invalid mod checkout: {candidate}. {guidance}')
    return candidate


def workspace_path(root, value):
    if not isinstance(value, str) or not value or '\\' in value:
        raise ValueError('invalid workspace-relative path')
    relative = Path(value)
    if relative.is_absolute() or '..' in relative.parts or relative.as_posix() != value or value == '.':
        raise ValueError('invalid workspace-relative path')
    owner = mod_root(root) if is_mod_path(value) else root.resolve()
    path = owner / relative
    try:
        contained = path.resolve().is_relative_to(owner)
    except RuntimeError as error:
        raise ValueError(f'Invalid source path: {value}') from error
    if not contained:
        raise ValueError(f'Source path escapes its checkout: {value}')
    return path
