"""Resolve cooperative assistance switches independently of indexed evidence."""

import json
from pathlib import Path

from .context_paths import legacy_profile, workspace_path

POLICY = 'context/features.json'
LAYERS = {
    'retrieval': ('lexical_search', 'original_reads', 'context_packets'),
    'knowledge': ('exact_lookup', 'objective_matching', 'research_history'),
    'authoring': ('templates', 'references', 'local_validation'),
    'domain': ('cvar_lookup', 'subsystem_discovery', 'metadata_retrieval',
               'code_links', 'objective_routes'),
}
SWITCHES = tuple(key for layer, children in LAYERS.items() for key in (layer, *children))


def resolve(value):
    """Expand full/off or a versioned partial policy; reject unknown/nonboolean switches."""
    if isinstance(value, str) and value in ('full', 'off'):
        return {'schema_version': 1, 'switches': dict.fromkeys(SWITCHES, value == 'full')}
    if (not isinstance(value, dict) or set(value) != {'schema_version', 'switches'}
            or type(value['schema_version']) is not int or value['schema_version'] != 1
            or not isinstance(value['switches'], dict)):
        raise ValueError('Feature policy requires schema_version: 1 and a switches object.')
    overrides = value['switches']
    if set(overrides) - set(SWITCHES):
        raise ValueError('Unknown feature switches: ' + ', '.join(sorted(set(overrides) - set(SWITCHES))))
    if any(type(enabled) is not bool for enabled in overrides.values()):
        raise ValueError('Feature switches must be boolean.')
    return {'schema_version': 1, 'switches': {**dict.fromkeys(SWITCHES, True), **overrides}}


def selection(value):
    """Resolve a preset name or JSON file path to a complete declared policy."""
    return resolve(value if value in ('full', 'off') else json.loads(Path(value).read_text(encoding='utf-8')))


def load(root):
    """Load only the workspace policy; missing configuration preserves full assistance."""
    path = workspace_path(root, POLICY)
    return resolve(json.loads(path.read_text(encoding='utf-8'))) if path.exists() else resolve('full')


def inspect(root):
    """Return declared/effective switches and profile availability without opening indexes."""
    declared = load(root)['switches']
    available = dict.fromkeys(SWITCHES, True)
    for key in ('domain', *LAYERS['domain']):
        available[key] = legacy_profile()
    effective = dict(declared)
    for layer, children in LAYERS.items():
        effective[layer] = declared[layer] and available[layer]
        for key in children:
            effective[key] = declared[key] and effective[layer] and available[key]
    return {'schema_version': 1, 'profile': 'unreal-engine' if legacy_profile() else 'engineering',
            'declared': declared, 'available': available, 'effective': effective}


def enabled(root, key):
    """Return effective availability of one assistance capability."""
    return inspect(root)['effective'][key]


def require(root, key):
    """Reject a disabled direct operation before it accesses assistance resources."""
    if not enabled(root, key):
        raise ValueError(f'Feature disabled: {key} ({POLICY} or active profile).')


def require_switch(root, key):
    """Gate an explicit adapter API by policy; CLI/query dispatch owns profile availability.

    Adapter APIs historically operate on explicitly supplied roots, independent
    of environment profile. Preserve that contract while enforcing trial switches.
    """
    declared = load(root)['switches']
    layer = next(layer for layer, children in LAYERS.items() if key in children)
    if not declared[layer] or not declared[key]:
        raise ValueError(f'Feature disabled: {key} ({POLICY}).')
