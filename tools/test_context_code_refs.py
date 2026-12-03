import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from stratumkb.context_code_refs import SOURCE_FILES, references
from stratumkb.context_paths import MOD_ROOT_VARIABLE, PROFILE_VARIABLE
from stratumkb.context_research_routes import metadata_leads, metadata_query


class CodeReferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'knowledge'
        mods = self.root.with_name('mods')
        environment = patch.dict(os.environ, {MOD_ROOT_VARIABLE: str(mods), PROFILE_VARIABLE: 'unreal-engine'})
        environment.start()
        self.addCleanup(environment.stop)
        self.relative = SOURCE_FILES[0]
        self.source = mods / self.relative
        self.source.parent.mkdir(parents=True)
        (self.root / 'context').mkdir(parents=True)
        self.write_source('''engine.find("/Script/UMG.WidgetBlueprintLibrary")
engine.find("/Script/UMG." .. kind)
-- engine.find("/Script/UMG.WidgetBlueprintLibrary")
path = "/Script/UMG.WidgetBlueprintLibrary",
engine.find("/Script/UMG.WidgetBlueprintLibrary")
''')

    def write_source(self, content):
        raw = content.encode()
        self.source.write_bytes(raw)
        (self.root / 'context/sources.json').write_text(json.dumps({
            'inputs': [{'path': self.relative, 'sha256': hashlib.sha256(raw).hexdigest()}]
        }))

    def test_literals_and_duplicates_but_not_computed_or_comments(self):
        rows = references(self.root, '/Script/UMG.WidgetBlueprintLibrary', sources=(self.relative,))
        self.assertEqual([line for _, line, _ in rows], [1, 4, 5])
        self.assertEqual(rows, references(self.root, '/Script/UMG.WidgetBlueprintLibrary',
                                          sources=(self.relative, self.relative)))

    def test_stale_source_is_rejected(self):
        self.source.write_text('engine.find("/Script/UMG.WidgetBlueprintLibrary")\n')
        with self.assertRaisesRegex(ValueError, 'changed'):
            references(self.root, '/Script/UMG.WidgetBlueprintLibrary', sources=(self.relative,))

    def test_allowlist_change_requires_explicit_selection_and_index(self):
        with self.assertRaisesRegex(ValueError, 'Unselected'):
            references(self.root, '/Script/UMG.WidgetBlueprintLibrary', sources=('other.lua',))
        with self.assertRaisesRegex(ValueError, 'Unselected'):
            references(self.root, '/Script/UMG.WidgetBlueprintLibrary', sources=(SOURCE_FILES[1],))

    def test_scoped_objective_cues_and_absent_corpus(self):
        self.assertEqual(metadata_query('make enemy NPCs lose track of a player'), 'perception forget')
        self.assertEqual(metadata_query('make heavy fog appear during a weather event'), 'fog weather')
        self.assertEqual(metadata_query('customize gameplay HUD'), 'game HUD')
        self.assertEqual(metadata_query('reduce player stamina drain while sprinting'), 'stamina')
        self.assertIsNone(metadata_query('sort email inbox'))
        self.assertIsNone(metadata_leads(self.root, 'modify NPC detection'))

    def test_metadata_drift_withholds_candidates(self):
        (self.root / 'context/metadata-current.json').write_text('{}')
        with patch('stratumkb.context_research_routes.context_metadata.search',
                   return_value='Source drift; current-source pointers withheld.\nclass:/Script/AIModule.AIController\n'):
            self.assertNotIn('class:/Script/', metadata_leads(self.root, 'modify NPC detection'))


if __name__ == '__main__':
    unittest.main()
