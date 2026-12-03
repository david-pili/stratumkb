"""Portable source ownership and containment regression checks."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from context_paths import legacy_profile, workspace_path


class WorkspacePaths(unittest.TestCase):
    def test_profile_selection(self):
        for values, expected in (({}, False), ({'STALKER2_MODS_ROOT': '/missing'}, True),
                                 ({'STALKER2_MODS_ROOT': '/missing', 'STRATUMKB_PROFILE': 'engineering'}, False),
                                 ({'STRATUMKB_PROFILE': 'stalker2'}, True),
                                 ({'STRATUMKB_PROFILE': 'stalker2', 'STRATUMKB_SOURCE_ROOT': '/missing',
                                   'STALKER2_MODS_ROOT': '/missing'}, True),
                                 ({'STRATUMKB_SOURCE_ROOT': '/missing', 'STALKER2_MODS_ROOT': '/missing'}, False)):
            with self.subTest(values=values), patch.dict(os.environ, values, clear=True):
                self.assertEqual(legacy_profile(), expected)
        with patch.dict(os.environ, {'STRATUMKB_PROFILE': 'unknown'}, clear=True):
            with self.assertRaisesRegex(ValueError, 'engineering or stalker2'):
                legacy_profile()

    def test_legacy_paths_remain_scoped_to_the_selected_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            knowledge, mods = base / 'knowledge', base / 'mods'
            knowledge.mkdir()
            for folder in ('projects', 'profiles', 'benchmarks'):
                (knowledge / folder).mkdir()
                (mods / folder).mkdir(parents=True)
                (mods / folder / 'sample.txt').write_text('mod evidence\n')
            (base / 'private.txt').write_text('outside\n')
            (mods / 'projects/escape.txt').symlink_to(base / 'private.txt')
            for explicit in (True, False):
                values = {'STALKER2_MODS_ROOT': str(mods)}
                if explicit:
                    values['STRATUMKB_PROFILE'] = 'stalker2'
                with patch.dict(os.environ, values, clear=True):
                    for folder in ('projects', 'profiles', 'benchmarks'):
                        self.assertEqual(workspace_path(knowledge, f'{folder}/sample.txt'),
                                         mods / folder / 'sample.txt')
                    for path in ('projects/escape.txt', 'projects/../private.txt'):
                        with self.subTest(path=path), self.assertRaises(ValueError):
                            workspace_path(knowledge, path)
                    os.environ['STRATUMKB_PROFILE'] = 'engineering'
                    for folder in ('projects', 'profiles', 'benchmarks'):
                        self.assertEqual(workspace_path(knowledge, f'{folder}/sample.txt'),
                                         knowledge / folder / 'sample.txt')

    def test_portable_paths_and_escape_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            knowledge, source = base / 'knowledge', base / 'source'
            knowledge.mkdir()
            source.mkdir()
            (source / 'retry.py').write_text('def retry_delay(): pass\n')
            (source / 'escape.py').symlink_to(base / 'private.py')
            (base / 'private.py').write_text('outside checkout\n')
            with patch.dict(os.environ, {'STRATUMKB_PROFILE': 'engineering',
                                         'STRATUMKB_SOURCE_ROOT': str(source)}, clear=True):
                self.assertEqual(workspace_path(knowledge, 'source/retry.py'), source / 'retry.py')
                self.assertEqual(workspace_path(knowledge, 'projects/file.py'), knowledge / 'projects/file.py')
                for path in ('source/../private.py', '../private.py', '/private.py',
                             'source//retry.py', 'source/escape.py', 'source\\retry.py'):
                    with self.subTest(path=path), self.assertRaises(ValueError):
                        workspace_path(knowledge, path)
                relocated = base / 'relocated'
                source.rename(relocated)
                os.environ['STRATUMKB_SOURCE_ROOT'] = str(relocated)
                self.assertIn('retry_delay', workspace_path(knowledge, 'source/retry.py').read_text())
                os.environ['STRATUMKB_SOURCE_ROOT'] = str(knowledge)
                with self.assertRaises(ValueError):
                    workspace_path(knowledge, 'source/retry.py')
