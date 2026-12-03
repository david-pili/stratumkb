"""Small, scoped objective cues for metadata discovery on catalog misses."""

import re
from . import context_features as features

from . import context_metadata
def metadata_query(objective):
    """Map explicit supported objective words to a narrow metadata query, or None outside those routes."""
    words = set(re.findall(r'[a-z0-9]+', objective.casefold()))
    if words & {'email', 'inbox', 'calendar'}:
        return None
    if words & {'npc', 'enemy', 'enemies', 'detection', 'perception', 'detect', 'spot'}:
        return 'perception forget' if words & {'forget', 'lose', 'lost'} else 'perception component'
    if 'weather' in words and 'fog' in words:
        return 'fog weather'
    if 'fog' in words:
        return 'fog'
    if 'weather' in words:
        return 'weather'
    if words & {'stamina', 'sprint', 'sprinting'}:
        return 'stamina'
    if words & {'echo', 'reverb'}:
        return 'reverb'
    if words & {'hud', 'heads', 'interface'}:
        return 'game HUD' if 'gameplay' in words else 'hud'
    if 'inventory' in words:
        return 'inventory'
    if 'reload' in words:
        return 'reload'
    return None


def metadata_leads(root, objective, *, limit=5):
    """Return bounded captured-definition leads for a scoped objective, or None without a route/index.

    Search the clean-ingame snapshot and preserve drift warnings, no-match
    uncertainty and domain-specific interpretation limits. Names do not establish
    mutation APIs, live availability or proven behavioral controls.
    """
    state = features.load(root)['switches']
    if not state['domain'] or not state['objective_routes'] or not state['metadata_retrieval']:
        return None
    query = metadata_query(objective)
    if not query or not (root / 'context/metadata-current.json').is_file():
        return None
    report = context_metadata.search(root, query, capture='clean-ingame')
    if 'Source drift; current-source pointers withheld.' in report:
        return 'Metadata input drift detected. Run metadata-check and metadata-build before using source routes.'
    identifiers = re.findall(r'^(?:class|function|struct|enum|package):[^\n]+', report, re.M)
    if not identifiers:
        return ('No indexed metadata match for this scoped query; this does not establish absence. '
                f'Try metadata-search {query!r} or a targeted symbol search.')
    lines = [f'Metadata leads for {query!r} (clean-ingame indexed snapshot; original bytes unchecked this query):']
    lines.extend(identifiers[:limit])
    caveat = ('Inventory name matches do not establish an item mutation API.' if query == 'inventory'
              else 'Weather names and VFX assets do not establish simulation control.' if query in ('fog weather', 'weather')
              else 'Generic perception interfaces do not establish game-specific detection control.' if query.startswith('perception')
              else 'Stamina names do not establish a drain-setting mechanism.' if query == 'stamina'
              else 'Reload names may include unrelated classes; verify weapon ownership before inferring control.' if query == 'reload'
              else 'These are definitions or assets, not proven controls.')
    followup = ' Use metadata-detail ID --capture clean-ingame'
    if state['code_links']:
        followup += ', then metadata-code ID for selected Lua literals'
    lines.append(caveat + followup + '.')
    return '\n'.join(lines)
