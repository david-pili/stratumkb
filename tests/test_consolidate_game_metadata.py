import importlib.util
import io
import json
import sys
import shutil
import tarfile
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from stratumkb.consolidate_game_metadata import Corpus

class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.c = Corpus(self.root)
        self.c.sources = [('a.tar.gz','clean-menu'),('b.tar.gz','clean-ingame'),('self.c.tar.gz','modded-ingame')]
        self.archive('a.tar.gz', {'Mods/shared/types/a.lua':b'clean', 'UE4SS_SDK/a.hpp':b'sdk'})
        self.archive('b.tar.gz', {'Mods/shared/types/a.lua':b'clean', 'UE4SS_SDK/a.hpp':b'sdk'})
        self.archive('self.c.tar.gz', {'Mods/shared/types/a.lua':b'modded', 'Mods/shared/types/b.lua':b'exclusive'})
    def tearDown(self):
        self.tmp.cleanup()
    def archive(self, name, files):
        with tarfile.open(self.root/name,'w:gz') as t:
            for n,data in files.items():
                m=tarfile.TarInfo(n); m.size=len(data); t.addfile(m,io.BytesIO(data))
    def test_unsafe_paths_and_types(self):
        for name in ('../escape','/absolute','a/../b','a\\b','a//b','C:/escape'):
            with self.assertRaises(ValueError): self.c.safe(tarfile.TarInfo(name))
        m=tarfile.TarInfo('link'); m.type=tarfile.SYMTYPE; m.linkname='outside'
        with self.assertRaises(ValueError): self.c.safe(m)
    def test_duplicates_conflicts_and_idempotence(self):
        records=self.c.inspect(); conflicts=self.c.allocate(records)
        self.assertEqual(conflicts, {'lua-types':1})
        lua=[r for r in records if r['relative']=='a.lua']
        self.assertEqual(lua[0]['destination'],lua[1]['destination'])
        self.assertIn('/variants/modded-ingame/',lua[2]['destination'])
        self.assertIn('/modded/',next(r for r in records if r['relative']=='b.lua')['destination'])
        self.c.build(records,conflicts); before=(self.c.destination/'manifest.json').read_bytes()
        again=self.c.inspect(); again_conflicts=self.c.allocate(again); self.c.build(again,again_conflicts)
        self.assertEqual(before,(self.c.destination/'manifest.json').read_bytes())
        self.c.verify(self.c.destination)
        p=self.c.destination/lua[0]['destination']; p.write_bytes(b'corrupted')
        with self.assertRaises(ValueError): self.c.verify(self.c.destination)
    def test_missing_manifest_association_rejected(self):
        records=self.c.inspect(); conflicts=self.c.allocate(records); self.c.build(records,conflicts)
        path=self.c.destination/'manifest.json'; m=json.loads(path.read_text())
        m['artifacts'].pop(); path.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError, 'inventory'): self.c.verify(self.c.destination)

    def test_duplicate_capture_rejected(self):
        self.c.sources[1]=(self.c.sources[1][0],self.c.sources[0][1])
        with self.assertRaisesRegex(ValueError, 'duplicate capture'): self.c.inspect()

    def test_unsafe_manifest_path_rejected(self):
        records=self.c.inspect(); conflicts=self.c.allocate(records); self.c.build(records,conflicts)
        path=self.c.destination/'manifest.json'; m=json.loads(path.read_text())
        m['artifacts'][0]['destination']='../outside'; path.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError, 'unsafe manifest path'): self.c.verify(self.c.destination)

    def test_omitted_archive_rejected(self):
        records=self.c.inspect(); conflicts=self.c.allocate(records); self.c.build(records,conflicts)
        path=self.c.destination/'manifest.json'; m=json.loads(path.read_text())
        m['archives'].pop(); path.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError, 'source archives'): self.c.verify(self.c.destination)

    def test_symlink_outside_corpus_rejected(self):
        records=self.c.inspect(); conflicts=self.c.allocate(records); self.c.build(records,conflicts)
        r=records[0]; target=self.c.destination/r['destination']
        outside=self.root/'outside'; outside.write_bytes(target.read_bytes())
        target.unlink(); target.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, 'escapes root'): self.c.verify(self.c.destination, source_check=False)

    def test_future_plan_keeps_baseline_and_variants(self):
        sha='a'*64
        plan={'schema_version':1,'build_identity':'build-example','executable_sha256':sha,
              'identity_evidence':'hash reported and capture association recorded',
              'captures':[{'archive':'a.tar.gz','id':'clean-a','condition':'clean','executable_sha256':sha,'notes':'menu'},
                          {'archive':'self.c.tar.gz','id':'modded-c','condition':'modded','executable_sha256':sha,'notes':'modded'}]}
        planpath=self.root/'plan.json'; planpath.write_text(json.dumps(plan))
        self.c.configure_plan(planpath,self.root/'future')
        records=self.c.inspect(); conflicts=self.c.allocate(records); self.c.build(records,conflicts)
        first=next(r for r in records if r['capture']=='clean-a' and r['relative']=='a.lua')
        changed=next(r for r in records if r['capture']=='modded-c' and r['relative']=='a.lua')
        self.assertIn('/base-game/',first['destination'])
        self.assertIn('/variants/modded-c/',changed['destination'])
        self.assertEqual(self.c.verify(self.c.destination)['capture_plan'],plan)
        again=self.c.inspect(); self.c.build(again,self.c.allocate(again))
        plan['captures'][1]['notes']='different conditions'
        planpath.write_text(json.dumps(plan)); self.c.configure_plan(planpath,self.root/'future')
        with self.assertRaisesRegex(ValueError,'plan or build identity'): self.c.verify(self.c.destination)

    def test_future_unknown_build_cannot_be_mixed(self):
        plan={'schema_version':1,'build_identity':'unknown-1','executable_sha256':None,'identity_evidence':'unknown',
              'captures':[{'id':'a','archive':'a.tar.gz','condition':'clean','executable_sha256':None,'notes':'one'},
                          {'id':'b','archive':'b.tar.gz','condition':'clean','executable_sha256':None,'notes':'two'}]}
        path=self.root/'plan.json'; path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError,'isolated'): self.c.configure_plan(path,self.root/'future')
        plan['captures'].pop(); path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError,'separate'): self.c.configure_plan(path,self.root/'reference/game-metadata/stalker2')
        self.c.configure_plan(path,self.root/'future')
        records=self.c.inspect(); self.c.build(records,self.c.allocate(records)); self.c.verify(self.c.destination)

    def test_interrupted_build_removes_stage_without_publication(self):
        records=self.c.inspect(); conflicts=self.c.allocate(records)
        with mock.patch.object(shutil, 'copyfileobj', side_effect=OSError('interrupted')):
            with self.assertRaisesRegex(OSError, 'interrupted'): self.c.build(records,conflicts)
        self.assertFalse(self.c.destination.exists())
        self.assertEqual(list(self.c.destination.parent.glob('.stalker2-stage-*')),[])
        self.c.build(records,conflicts); self.c.verify(self.c.destination)

    def test_changed_source_after_inventory_does_not_publish(self):
        records=self.c.inspect(); conflicts=self.c.allocate(records)
        self.archive('a.tar.gz', {'Mods/shared/types/a.lua':b'different'})
        with self.assertRaises((ValueError, KeyError)): self.c.build(records,conflicts)
        self.assertFalse(self.c.destination.exists())

    def test_future_plan_rejects_mismatched_capture_hash(self):
        plan={'schema_version':1,'build_identity':'build-1','executable_sha256':'a'*64,
              'identity_evidence':'reported','captures':[{'id':'a','archive':'a.tar.gz','condition':'clean',
              'executable_sha256':'b'*64,'notes':'capture association'}]}
        path=self.root/'plan.json'; path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError,'explicitly match'): self.c.configure_plan(path,self.root/'future')

    def test_historical_evidence_source_must_remain_available(self):
        source=self.root/'research/foliage-rtpc-2026-11-28/appmanifest_1643320.acf'
        source.parent.mkdir(parents=True); source.write_bytes(b'historical evidence')
        records=self.c.inspect(); self.c.build(records,self.c.allocate(records))
        source.unlink()
        with self.assertRaisesRegex(ValueError,'historical Steam source missing'): self.c.verify(self.c.destination)

    def test_referenced_identification_evidence_must_exist_and_match(self):
        records=self.c.inspect(); self.c.build(records,self.c.allocate(records))
        path=self.c.destination/'manifest.json'; m=json.loads(path.read_text())
        m['identification_evidence']={'path':'builds/unverified-captures/identification/manifest.json',
                                      'size':1,'sha256':'0'*64}
        path.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError,'identification evidence missing'): self.c.verify(self.c.destination,source_check=False)

    def test_publication_never_replaces_existing_empty_directory(self):
        stage=self.root/'stage'; dest=self.root/'destination'; stage.mkdir(); dest.mkdir()
        with self.assertRaises(FileExistsError): self.c.publish_stage(stage,dest)
        self.assertTrue(stage.is_dir()); self.assertTrue(dest.is_dir())

    def test_unlisted_managed_file_rejected(self):
        records=self.c.inspect(); self.c.build(records,self.c.allocate(records))
        extra=self.c.destination/'builds/unverified-captures/generated/extra.hpp'
        extra.parent.mkdir(parents=True,exist_ok=True); extra.write_bytes(b'extra')
        with self.assertRaisesRegex(ValueError,'unlisted managed file'): self.c.verify(self.c.destination)

    def test_conflicting_existing_corpus_rejected(self):
        records=self.c.inspect(); conflicts=self.c.allocate(records); self.c.build(records,conflicts)
        m=json.loads((self.c.destination/'manifest.json').read_text()); m['artifacts'][1]['destination']=m['artifacts'][0]['destination']
        (self.c.destination/'manifest.json').write_text(json.dumps(m))
        with self.assertRaises(ValueError): self.c.verify(self.c.destination)

if __name__=='__main__': unittest.main()
