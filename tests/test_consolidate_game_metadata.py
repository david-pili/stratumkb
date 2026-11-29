import importlib.util
import io
import json
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
spec = importlib.util.spec_from_file_location('corpus', Path(__file__).resolve().parents[1] / 'tools/consolidate_game_metadata.py')
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)

class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old = c.ROOT, c.DEST, c.SOURCES, c.BUILD, c.PLAN
        c.ROOT, c.DEST = self.root, self.root/'reference/game-metadata/stalker2'
        c.SOURCES = [('a.tar.gz','clean-menu'),('b.tar.gz','clean-ingame'),('c.tar.gz','modded-ingame')]
        self.archive('a.tar.gz', {'Mods/shared/types/a.lua':b'clean', 'UE4SS_SDK/a.hpp':b'sdk'})
        self.archive('b.tar.gz', {'Mods/shared/types/a.lua':b'clean', 'UE4SS_SDK/a.hpp':b'sdk'})
        self.archive('c.tar.gz', {'Mods/shared/types/a.lua':b'modded', 'Mods/shared/types/b.lua':b'exclusive'})
    def tearDown(self):
        c.ROOT, c.DEST, c.SOURCES, c.BUILD, c.PLAN = self.old
        self.tmp.cleanup()
    def archive(self, name, files):
        with tarfile.open(self.root/name,'w:gz') as t:
            for n,data in files.items():
                m=tarfile.TarInfo(n); m.size=len(data); t.addfile(m,io.BytesIO(data))
    def test_unsafe_paths_and_types(self):
        for name in ('../escape','/absolute','a/../b','a\\b','a//b','C:/escape'):
            with self.assertRaises(ValueError): c.safe(tarfile.TarInfo(name))
        m=tarfile.TarInfo('link'); m.type=tarfile.SYMTYPE; m.linkname='outside'
        with self.assertRaises(ValueError): c.safe(m)
    def test_duplicates_conflicts_and_idempotence(self):
        records=c.inspect(); conflicts=c.allocate(records)
        self.assertEqual(conflicts, {'lua-types':1})
        lua=[r for r in records if r['relative']=='a.lua']
        self.assertEqual(lua[0]['destination'],lua[1]['destination'])
        self.assertIn('/variants/modded-ingame/',lua[2]['destination'])
        self.assertIn('/modded/',next(r for r in records if r['relative']=='b.lua')['destination'])
        c.build(records,conflicts); before=(c.DEST/'manifest.json').read_bytes()
        again=c.inspect(); again_conflicts=c.allocate(again); c.build(again,again_conflicts)
        self.assertEqual(before,(c.DEST/'manifest.json').read_bytes())
        c.verify(c.DEST)
        p=c.DEST/lua[0]['destination']; p.write_bytes(b'corrupted')
        with self.assertRaises(ValueError): c.verify(c.DEST)
    def test_missing_manifest_association_rejected(self):
        records=c.inspect(); conflicts=c.allocate(records); c.build(records,conflicts)
        path=c.DEST/'manifest.json'; m=json.loads(path.read_text())
        m['artifacts'].pop(); path.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError, 'inventory'): c.verify(c.DEST)

    def test_duplicate_capture_rejected(self):
        c.SOURCES[1]=(c.SOURCES[1][0],c.SOURCES[0][1])
        with self.assertRaisesRegex(ValueError, 'duplicate capture'): c.inspect()

    def test_unsafe_manifest_path_rejected(self):
        records=c.inspect(); conflicts=c.allocate(records); c.build(records,conflicts)
        path=c.DEST/'manifest.json'; m=json.loads(path.read_text())
        m['artifacts'][0]['destination']='../outside'; path.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError, 'unsafe manifest path'): c.verify(c.DEST)

    def test_omitted_archive_rejected(self):
        records=c.inspect(); conflicts=c.allocate(records); c.build(records,conflicts)
        path=c.DEST/'manifest.json'; m=json.loads(path.read_text())
        m['archives'].pop(); path.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError, 'source archives'): c.verify(c.DEST)

    def test_symlink_outside_corpus_rejected(self):
        records=c.inspect(); conflicts=c.allocate(records); c.build(records,conflicts)
        r=records[0]; target=c.DEST/r['destination']
        outside=self.root/'outside'; outside.write_bytes(target.read_bytes())
        target.unlink(); target.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, 'escapes root'): c.verify(c.DEST, source_check=False)

    def test_future_plan_keeps_baseline_and_variants(self):
        sha='a'*64
        plan={'schema_version':1,'build_identity':'build-example','executable_sha256':sha,
              'identity_evidence':'hash reported and capture association recorded',
              'captures':[{'archive':'a.tar.gz','id':'clean-a','condition':'clean','executable_sha256':sha,'notes':'menu'},
                          {'archive':'c.tar.gz','id':'modded-c','condition':'modded','executable_sha256':sha,'notes':'modded'}]}
        planpath=self.root/'plan.json'; planpath.write_text(json.dumps(plan))
        c.configure_plan(planpath,self.root/'future')
        records=c.inspect(); conflicts=c.allocate(records); c.build(records,conflicts)
        first=next(r for r in records if r['capture']=='clean-a' and r['relative']=='a.lua')
        changed=next(r for r in records if r['capture']=='modded-c' and r['relative']=='a.lua')
        self.assertIn('/base-game/',first['destination'])
        self.assertIn('/variants/modded-c/',changed['destination'])
        self.assertEqual(c.verify(c.DEST)['capture_plan'],plan)
        again=c.inspect(); c.build(again,c.allocate(again))
        plan['captures'][1]['notes']='different conditions'
        planpath.write_text(json.dumps(plan)); c.configure_plan(planpath,self.root/'future')
        with self.assertRaisesRegex(ValueError,'plan or build identity'): c.verify(c.DEST)

    def test_future_unknown_build_cannot_be_mixed(self):
        plan={'schema_version':1,'build_identity':'unknown-1','executable_sha256':None,'identity_evidence':'unknown',
              'captures':[{'id':'a','archive':'a.tar.gz','condition':'clean','executable_sha256':None,'notes':'one'},
                          {'id':'b','archive':'b.tar.gz','condition':'clean','executable_sha256':None,'notes':'two'}]}
        path=self.root/'plan.json'; path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError,'isolated'): c.configure_plan(path,self.root/'future')
        plan['captures'].pop(); path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError,'separate'): c.configure_plan(path,self.root/'reference/game-metadata/stalker2')
        c.configure_plan(path,self.root/'future')
        records=c.inspect(); c.build(records,c.allocate(records)); c.verify(c.DEST)

    def test_interrupted_build_removes_stage_without_publication(self):
        records=c.inspect(); conflicts=c.allocate(records)
        with mock.patch.object(c.shutil, 'copyfileobj', side_effect=OSError('interrupted')):
            with self.assertRaisesRegex(OSError, 'interrupted'): c.build(records,conflicts)
        self.assertFalse(c.DEST.exists())
        self.assertEqual(list(c.DEST.parent.glob('.stalker2-stage-*')),[])
        c.build(records,conflicts); c.verify(c.DEST)

    def test_changed_source_after_inventory_does_not_publish(self):
        records=c.inspect(); conflicts=c.allocate(records)
        self.archive('a.tar.gz', {'Mods/shared/types/a.lua':b'different'})
        with self.assertRaises((ValueError, KeyError)): c.build(records,conflicts)
        self.assertFalse(c.DEST.exists())

    def test_future_plan_rejects_mismatched_capture_hash(self):
        plan={'schema_version':1,'build_identity':'build-1','executable_sha256':'a'*64,
              'identity_evidence':'reported','captures':[{'id':'a','archive':'a.tar.gz','condition':'clean',
              'executable_sha256':'b'*64,'notes':'capture association'}]}
        path=self.root/'plan.json'; path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError,'explicitly match'): c.configure_plan(path,self.root/'future')

    def test_historical_evidence_source_must_remain_available(self):
        source=self.root/'research/foliage-rtpc-2026-11-28/appmanifest_1643320.acf'
        source.parent.mkdir(parents=True); source.write_bytes(b'historical evidence')
        records=c.inspect(); c.build(records,c.allocate(records))
        source.unlink()
        with self.assertRaisesRegex(ValueError,'historical Steam source missing'): c.verify(c.DEST)

    def test_referenced_identification_evidence_must_exist_and_match(self):
        records=c.inspect(); c.build(records,c.allocate(records))
        path=c.DEST/'manifest.json'; m=json.loads(path.read_text())
        m['identification_evidence']={'path':'builds/unverified-captures/identification/manifest.json',
                                      'size':1,'sha256':'0'*64}
        path.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError,'identification evidence missing'): c.verify(c.DEST,source_check=False)

    def test_publication_never_replaces_existing_empty_directory(self):
        stage=self.root/'stage'; dest=self.root/'destination'; stage.mkdir(); dest.mkdir()
        with self.assertRaises(FileExistsError): c.publish_stage(stage,dest)
        self.assertTrue(stage.is_dir()); self.assertTrue(dest.is_dir())

    def test_unlisted_managed_file_rejected(self):
        records=c.inspect(); c.build(records,c.allocate(records))
        extra=c.DEST/'builds/unverified-captures/generated/extra.hpp'
        extra.parent.mkdir(parents=True,exist_ok=True); extra.write_bytes(b'extra')
        with self.assertRaisesRegex(ValueError,'unlisted managed file'): c.verify(c.DEST)

    def test_conflicting_existing_corpus_rejected(self):
        records=c.inspect(); conflicts=c.allocate(records); c.build(records,conflicts)
        m=json.loads((c.DEST/'manifest.json').read_text()); m['artifacts'][1]['destination']=m['artifacts'][0]['destination']
        (c.DEST/'manifest.json').write_text(json.dumps(m))
        with self.assertRaises(ValueError): c.verify(c.DEST)

if __name__=='__main__': unittest.main()
