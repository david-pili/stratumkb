"""Bounded, literal-only references in explicitly selected production Lua."""

from . import context_features as features
import hashlib
import json
import re

from .context_paths import workspace_path

from .context_unreal_engine import SOURCE_FILES
MAX_SOURCE_BYTES = 2 * 1024 * 1024
PATH = r'(/Script/[^"\'\s]+|/Game/[^"\'\s]+)'
CALL = re.compile(r'\b(StaticFindObject|FindFirstOf|FindAllOf|RegisterHook|engine\.find)\s*\(\s*(["\'])' + PATH + r'\2\s*\)')
ASSIGN = re.compile(r'\bpath\s*=\s*(["\'])' + PATH + r'\1\s*[,}]')


def references(root, target, *, sources=SOURCE_FILES):
    """Return (logical path, line, call/field kind) matches for an exact Unreal object path.

    Read only allowlisted indexed Lua sources within a shared 2 MiB budget and
    verify their original hashes. Match complete literal API arguments or path
    fields after stripping line comments; reject unselected, stale or oversized
    sources. This does not interpret Lua, computed references, execution or live
    object availability.
    """
    features.require_switch(root, 'code_links')
    if not target.startswith(('/Script/', '/Game/')):
        raise ValueError('Use an exact Unreal object path')
    marker = json.loads((root / 'context/sources.json').read_bytes())
    expected = {entry['path']: entry['sha256'] for entry in marker['inputs']}
    results = []
    consumed = 0
    for relative in dict.fromkeys(sources):
        if relative not in SOURCE_FILES or relative not in expected:
            raise ValueError(f'Unselected or unindexed Lua source: {relative}')
        path = workspace_path(root, relative)
        with path.open('rb') as source:
            raw = source.read(MAX_SOURCE_BYTES - consumed + 1)
        consumed += len(raw)
        if consumed > MAX_SOURCE_BYTES:
            raise ValueError('Selected Lua sources exceed read budget')
        if hashlib.sha256(raw).hexdigest() != expected[relative]:
            raise ValueError(f'Lua source changed; rebuild context index: {relative}')
        for number, line in enumerate(raw.decode('utf-8-sig').splitlines(), 1):
            code = line.split('--', 1)[0]
            for pattern in (CALL, ASSIGN):
                for match in pattern.finditer(code):
                    literal = match.group(3) if pattern is CALL else match.group(2)
                    if literal == target:
                        results.append((relative, number, match.group(1) if pattern is CALL else 'path field'))
    return results
