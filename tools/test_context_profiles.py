"""Profile boundaries and CVar publication contracts using synthetic originals."""

import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest

from stratumkb.context_paths import PROFILE_VARIABLE, checkout_environment
import test_context_demo as demo_checks


ROOT = Path(__file__).resolve().parents[1]


class ProfileBoundaries(unittest.TestCase):
    cli = demo_checks.DemoTests.cli

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.root = self.base / 'knowledge'
        self.mods = self.base / 'mods'
        shutil.copytree(ROOT / 'src/stratumkb/resources/demo/knowledge/context/knowledge',
                        self.root / 'context/knowledge')
        self.cache = 'reference/cvars/cvar-cache.tsv'
        self.put(self.cache, '# Synthetic cache\nr.Nanite.Test\tfixture\t1\tNanite quality control\n'
                 'x.Other\tfixture\t0\tOther control\nr.Nanite.Next\tfixture\t2\tSecond Nanite control\n')
        self.put('reference/ue4ss/docs/Test.md', '# Test API\nSynthetic engine contract.\n')
        self.put('docs/guide.md', '# Guide\nSynthetic engineering guide.\n')
        self.put('context/workspace.json', '{"index_paths":["docs"]}\n')
        source = self.mods / 'projects/FSRControlPanel/main.lua'
        source.parent.mkdir(parents=True)
        source.write_text('function demo_engine() end\n')
        ref_path = 'reference/ue4ss/docs/Test.md'
        evidence = {
            'schema_version': 1, 'id': 'evidence:test-control', 'title': 'Control observation',
            'summary': 'A synthetic static control contract.', 'scope': 'Synthetic fixture only.',
            'kind': 'observation', 'mode': 'static',
            'sources': [{'path': ref_path, 'anchor': 'Synthetic engine contract.',
                         'sha256': hashlib.sha256((self.root / ref_path).read_bytes()).hexdigest()}],
        }
        self.put('context/knowledge/control-evidence.json', json.dumps(evidence))
        self.capability = {
            'schema_version': 1, 'id': 'capability:test-control', 'title': 'Synthetic control',
            'summary': 'Locate synthetic control evidence.', 'scope': 'Synthetic fixture only.',
            'domains': ['reliability'], 'mechanisms': ['retry'], 'aliases': ['synthetic control'],
            'validation': 'static_observed',
            'evidence': [{'id': evidence['id'], 'role': 'support'}], 'cvars': ['r.Nanite.Test'],
        }
        self.record = 'context/knowledge/control.json'
        self.save_record()

    def put(self, name, body):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8')

    def save_record(self):
        self.put(self.record, json.dumps(self.capability))

    def published(self):
        return {path.name: path.read_bytes() for path in (self.root / 'context').iterdir()
                if path.suffix in {'.sqlite3', '.tsv'} or path.name == 'sources.json'}

    def rejected(self, env, message):
        for script, arguments in (
                ('context_index', ('build',)), ('context_author', ('check', self.record))):
            with self.subTest(script=script):
                error = self.cli(self.root, script, *arguments, env=env, success=False)
                self.assertIn(self.record, error)
                self.assertIn(message, error)
                self.assertNotIn('Traceback', error)
                self.assertNotIn('no such table', error)

    def test_engineering_rejects_cvars_before_cache_access_and_preserves_publication(self):
        env = checkout_environment(None)
        self.capability.pop('cvars')
        self.save_record()
        self.cli(self.root, 'context_index', 'build', env=env)
        previous = self.published()
        for cache_present in (True, False):
            if not cache_present:
                (self.root / self.cache).unlink()
            for value in ([], None, 'r.Nanite.Test', {}, [None], [['nested']], ['r.Nanite.Test']):
                with self.subTest(cache=cache_present, value=value):
                    self.capability['cvars'] = value
                    self.save_record()
                    self.rejected(env, "capability field 'cvars' requires the unreal-engine profile")
                    self.assertEqual(self.published(), previous)
        self.capability.pop('cvars')
        self.save_record()
        self.assertIn('Fresh:', self.cli(self.root, 'context_index', 'check', env=env))

    def test_unreal_explicit_and_implicit_profiles_have_equivalent_outputs(self):
        expected = None
        for explicit in (True, False):
            env = checkout_environment(self.mods, legacy=True)
            if not explicit:
                env.pop(PROFILE_VARIABLE)
            commands = [
                ('context_index', 'build'), ('context_index', 'check'),
                ('context_author', 'check', self.record),
                ('context_index', 'cvar', 'r.nanite.test'),
                ('context_index', 'search', 'contract', '--kind', 'doc'),
                ('context_index', 'search', 'demo_engine', '--kind', 'source'),
                ('context_index', 'subsystem', 'nanite'),
                ('context_index', 'goal', 'synthetic control'),
                ('context_index', 'show', self.capability['id']),
                ('context_index', 'context', 'synthetic control', '--budget', 1800),
            ]
            outputs = [self.cli(self.root, command[0], *command[1:], env=env)
                       for command in commands]
            if expected is None:
                expected = outputs
            else:
                self.assertEqual(outputs, expected)
            rendered = outputs[-2]
            self.assertIn('CVar mapping rule: exact name r.Nanite.Test', rendered)
            self.assertIn('Live value and engine access flags are unverified.', rendered)
            self.assertIn(self.cache + ':2', rendered)
            self.assertLessEqual(len(outputs[-1].encode('utf-8')), 1800)
            self.assertEqual((self.root / 'context/cvar-prefixes.tsv').read_text(),
                             'Prefix\tCount\nr\t2\nx\t1\n')
            with sqlite3.connect(self.root / 'context/reference.sqlite3') as db:
                item = json.loads(db.execute('SELECT body FROM knowledge WHERE id=?',
                                             (self.capability['id'],)).fetchone()[0])
            self.assertEqual(item['cvar_sources'], {
                self.cache: hashlib.sha256((self.root / self.cache).read_bytes()).hexdigest(),
            })
        self.put(self.cache, (self.root / self.cache).read_text() + '# changed original\n')
        rendered = self.cli(self.root, 'context_index', 'show', self.capability['id'], env=env)
        self.assertIn('CVar source changed', rendered)
        self.assertNotIn('Cache snapshot: 1', rendered)

    def test_unreal_invalid_cvars_preserve_previous_publication(self):
        env = checkout_environment(self.mods, legacy=True)
        self.cli(self.root, 'context_index', 'build', env=env)
        previous = self.published()
        for value, message in (
                ([], 'expected a list'), (None, 'expected a list'),
                ('r.Nanite.Test', 'expected a list'), ({}, 'expected a list'),
                ([None], 'expected printable text'), ([['nested']], 'expected printable text'),
                (['r.Nanite.Test', 'r.Nanite.Test'], 'duplicate exact CVar name'),
                (['r.Unknown'], 'unknown exact CVar name r.Unknown'),
                (['r.nanite.test'], 'unknown exact CVar name r.nanite.test')):
            with self.subTest(value=value):
                self.capability['cvars'] = value
                self.save_record()
                self.rejected(env, message)
                self.assertEqual(self.published(), previous)

    def test_old_profile_marker_requires_rebuild(self):
        env = checkout_environment(self.mods, legacy=True)
        self.cli(self.root, 'context_index', 'build', env=env)
        marker = self.root / 'context/sources.json'
        data = json.loads(marker.read_text())
        self.assertEqual(data['profile'], 'unreal-engine')
        data['profile'] = 'stalker2'
        marker.write_text(json.dumps(data))
        self.assertIn('profile changed', self.cli(self.root, 'context_index', 'check', env=env, success=False))
        self.cli(self.root, 'context_index', 'build', env=env)
        self.assertIn('Fresh:', self.cli(self.root, 'context_index', 'check', env=env))

    def test_obsolete_settings_report_migration_guidance(self):
        env = checkout_environment(None)
        env['STRATUMKB_PROFILE'] = 'stalker2'
        error = self.cli(self.root, 'context_index', '--help', env=env, success=False)
        self.assertIn('engineering or unreal-engine', error)
        self.assertNotIn('Traceback', error)
        env.pop('STRATUMKB_PROFILE')
        env['STALKER2_MODS_ROOT'] = str(self.mods)
        error = self.cli(self.root, 'context_index', '--help', env=env, success=False)
        self.assertIn('STALKER2_MODS_ROOT', error)
        self.assertIn('UNREAL_ENGINE_MODS_ROOT', error)
        self.assertNotIn('Traceback', error)

    def test_local_authoring_checks_selected_cache_rows_and_uses_index_decoding(self):
        env = checkout_environment(self.mods, legacy=True)
        # An unrelated bad row stays outside a focused local check's scope.
        self.put(self.cache, 'unrelated malformed row\nr.Nanite.Test\tfixture\t1\thelp\\ttext\n')
        self.assertIn('Local check passed', self.cli(self.root, 'context_author', 'check',
                                                   self.record, env=env))
        self.assertIn('Malformed cache row 1', self.cli(self.root, 'context_index', 'build',
                                                      env=env, success=False))
        # A literal escaped backslash must decode consistently in both paths.
        self.capability['cvars'] = [r'r.Nanite.\Test']
        self.save_record()
        self.put(self.cache, r'r.Nanite.\\Test' + '\tfixture\t1\thelp\\ttext\n')
        self.assertIn('Local check passed', self.cli(self.root, 'context_author', 'check',
                                                   self.record, env=env))
        self.cli(self.root, 'context_index', 'build', env=env)
        self.assertIn('help\ttext', self.cli(self.root, 'context_index', 'show',
                                           self.capability['id'], env=env))

    def test_unreal_indexes_fsr_panel_overlay_research_and_skips_excluded_dirs(self):
        env = checkout_environment(self.mods, legacy=True)
        overlay_files = {
            'projects/FSRPanelOverlay/source/FSRPanelOverlay/Native/cvar_store.hpp':
                'struct CvarStore {\n    int count = 0;\n};\n',
            'projects/FSRPanelOverlay/source/FSRPanelOverlay/Native/overlay.cpp':
                'class OverlayHost {\n};\nvoid ipcRoot() {}\n',
            'projects/FSRPanelOverlay/source/FSRPanelOverlay/Scripts/main.lua':
                'local function publishSnapshot()\nend\n',
            'projects/FSRPanelOverlay/build/generated.cpp':
                'struct IgnoredBuildSymbol {};\n',
            'projects/FSRPanelOverlay/vendor/imgui.hpp':
                'struct IgnoredVendorSymbol {};\n',
            'projects/FSRPanelOverlay/archives/old.md':
                '# IgnoredArchiveToken\n',
            'projects/FSRPanelOverlay/.hidden/secret.md':
                '# IgnoredHiddenDirToken\n',
        }
        for rel, body in overlay_files.items():
            path = self.mods / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding='utf-8')

        self.put('research/panel-notes/design.md', '# Panel Design\nUniqueResearchToken\n')
        self.put('research/panel-notes/private/secret.md', '# Private\nSecretPrivateToken\n')
        self.put('research/panel-notes/.hidden.txt', 'HiddenFileToken\n')

        self.cli(self.root, 'context_index', 'build', env=env)
        self.assertIn('Fresh:', self.cli(self.root, 'context_index', 'check', env=env))

        indexed_paths = {
            entry['path']
            for entry in json.loads((self.root / 'context/sources.json').read_text(encoding='utf-8'))['inputs']
        }
        for expected in (
            'projects/FSRPanelOverlay/source/FSRPanelOverlay/Native/cvar_store.hpp',
            'projects/FSRPanelOverlay/source/FSRPanelOverlay/Native/overlay.cpp',
            'projects/FSRPanelOverlay/source/FSRPanelOverlay/Scripts/main.lua',
            'research/panel-notes/design.md',
        ):
            self.assertIn(expected, indexed_paths)
        for skipped in (
            'projects/FSRPanelOverlay/build/generated.cpp',
            'projects/FSRPanelOverlay/vendor/imgui.hpp',
            'projects/FSRPanelOverlay/archives/old.md',
            'projects/FSRPanelOverlay/.hidden/secret.md',
            'research/panel-notes/private/secret.md',
            'research/panel-notes/.hidden.txt',
        ):
            self.assertNotIn(skipped, indexed_paths)

        source_map = (self.root / 'context/source-map.tsv').read_text(encoding='utf-8')
        self.assertIn(
            'projects/FSRPanelOverlay/source/FSRPanelOverlay/Native/cvar_store.hpp\tCvarStore:1',
            source_map,
        )
        self.assertIn(
            'projects/FSRPanelOverlay/source/FSRPanelOverlay/Native/overlay.cpp\tOverlayHost:1',
            source_map,
        )
        self.assertIn(
            'projects/FSRPanelOverlay/source/FSRPanelOverlay/Scripts/main.lua\tpublishSnapshot:1',
            source_map,
        )

        self.assertIn(
            'cvar_store.hpp',
            self.cli(self.root, 'context_index', 'search', 'CvarStore', '--kind', 'source', env=env),
        )
        self.assertIn(
            'overlay.cpp',
            self.cli(self.root, 'context_index', 'search', 'ipcRoot', '--kind', 'source', env=env),
        )
        self.assertIn(
            'main.lua',
            self.cli(self.root, 'context_index', 'search', 'publishSnapshot', '--kind', 'source', env=env),
        )
        self.assertIn(
            'research/panel-notes/design.md',
            self.cli(self.root, 'context_index', 'search', 'UniqueResearchToken', env=env),
        )
        for hidden_token in ('IgnoredBuildSymbol', 'IgnoredVendorSymbol', 'IgnoredArchiveToken', 'SecretPrivateToken', 'HiddenFileToken'):
            self.assertIn('No matches.', self.cli(self.root, 'context_index', 'search', hidden_token, env=env))


if __name__ == '__main__':
    unittest.main()
