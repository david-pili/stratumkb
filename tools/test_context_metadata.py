"""M5 independent adapter, identity, freshness, pagination and publication gates."""
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from stratumkb import context_metadata as m


class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.entries = []
        self.path = '/Script/Test.Owner:Call'
        for capture in m.CAPTURES:
            props = [{'name':'ReturnValue', 'type':'MapProperty', 'flags':'CPF_Parm | CPF_ReturnParm',
                      'array_dim':1, 'key_prop':{'type':'NameProperty'},
                      'value_prop':{'type':'ArrayProperty','inner':{'type':'StructProperty','struct':'/Script/Test.Data'}}},
                     {'name':'Out', 'type':'StructProperty', 'struct':'/Script/Test.Data',
                      'flags':'CPF_Parm | CPF_OutParm | CPF_ReferenceParm', 'unknown_future':{'data':'é' * 2400}}]
            record = {'type':'Function','address':'0x123','outer':'/Script/Test.Owner',
                      'super_struct':None,'properties':props,'function_flags':'FUNC_Public',
                      'unknown_future':['keep', capture if capture == 'modded-ingame' else 'clean']}
            self.add(capture, 'reflection.jmap', json.dumps({'metadata':{},'objects':{
                self.path:record, '/Script/Other.Owner:Call':dict(record, outer='/Script/Other.Owner'),
                '/Script/Test.Data':{'type':'ScriptStruct','properties':[],'super_struct':'/Script/Test.Base'},
                '/Script/Test.Mode':{'type':'Enum','names':[['A',0],['B',4]]},
                '/Game/UI.Default__Widget':{'type':'Widget','address':'0x999'}},'vtables':{}}).encode())
            if capture != 'modded-ingame':
                raw = (b'[00000001] Class /Script/Test.Owner [c: 00000001] [or: 00000000]\n'
                       b'[00000002] AkAudioEvent /Game/Audio.Event [c: 00000001] [or: 00000003]\n'
                       b'DoubleProperty Inner./Script/Test.Owner:Values\n')
                self.add(capture, 'objects.txt', raw)
        self.write_manifest()

    def add(self, capture, name, raw):
        destination = f'builds/unverified-captures/captures/{capture}/{name}'
        path = self.root / m.CORPUS / destination
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        self.entries.append({'capture':capture,'destination':destination,'category':'capture',
                             'sha256':m.digest(raw),'size':len(raw), 'archive':capture+'.tar.gz','member':name})

    def write_manifest(self):
        (self.root / m.MANIFEST).write_text(json.dumps({'artifacts':self.entries}))

    def test_streaming_and_invalid_records(self):
        p = self.root / 'sample.json'
        value = {'objects':{'/a~/b':{'type':'Class','unknown':'é'*70000}},'after':[1,2]}
        p.write_text(json.dumps(value, ensure_ascii=False))
        self.assertEqual(list(m.jmap_records(p))[0][1], value['objects']['/a~/b'])
        self.assertEqual(list(m.jmap_records(p))[0][2]['pointer'], '/objects/~1a~0~1b')
        for raw in ('{"objects":{"a":{"type":"Class","properties":{}}}}',
                    '{"objects":{"a":{"type":"Class"}},}', '{"objects":{} garbage',
                    '{"objects":{}} trailing', '{"metadata":{}}', '{"objects":{"a":4}}'):
            p.write_text(raw)
            with self.subTest(raw=raw), self.assertRaises(ValueError): list(m.jmap_records(p))
        p.write_bytes(b'broken\n')
        with self.assertRaises(ValueError): list(m.object_records(p))
        p.write_bytes(b'DoubleProperty Inner./Owner:Field\n')
        self.assertIsNone(list(m.object_records(p))[0][1]['address'])

    def test_variants_membership_and_exact_pagination(self):
        marker = m.build(self.root)
        self.assertEqual(marker['missing'], ['modded-ingame/objects.txt'])
        output = m.search(self.root, 'Call')
        self.assertLessEqual(len(output.encode()), m.LIMIT)
        self.assertIn('variants: 2', output)
        self.assertIn('function:/Script/Other.Owner:Call', output)
        identifier = 'function:' + self.path
        self.assertIn('Select --capture', m.detail(self.root, identifier))
        offset, chunks = 0, []
        while True:
            output = m.detail(self.root, identifier, 'clean-menu', offset)
            self.assertLessEqual(len(output.encode()), m.LIMIT)
            lines = output.splitlines()
            chunks.append(lines[-2])
            if lines[-1] == 'end-of-record': break
            offset = int(lines[-1].split(': ')[1])
        record = json.loads(''.join(chunks))['record']
        self.assertEqual(record['properties'][1]['unknown_future']['data'], 'é' * 2400)
        with m.snapshot(self.root) as (db, _):
            for row in db.execute('SELECT * FROM records'):
                m.checked_payload(row)
            raw = db.execute('SELECT payload FROM records WHERE id=? AND capture=?', (identifier,'clean-menu')).fetchone()[0]
        self.assertEqual(record, json.loads(raw))
        result = m.detail(self.root,'uobject:clean-menu:00000002','clean-menu')
        self.assertIn('/Script/Test.Owner', result)
        self.assertIn('unresolved in this capture: 00000003', result)
        self.assertIn('asset', m.search(self.root,'Event',lane='instance'))
        self.assertIn('No indexed match',m.search(self.root,'Event',capture='modded-ingame',lane='instance'))
        resolved = m.detail(self.root, identifier, 'clean-menu', resolve=True)
        self.assertIn('verified this deep operation', resolved)
        self.assertIn('Original artifact',m.detail(self.root,'property:'+self.path+':ReturnValue','clean-menu',resolve=True))
        self.assertEqual(marker['logical_sha256'],m.build(self.root)['logical_sha256'])
        m.check(self.root)

    def test_missing_changed_and_same_stat_bytes(self):
        m.build(self.root)
        path = self.root / m.CORPUS / self.entries[0]['destination']
        stat = path.stat(); raw = path.read_bytes()
        path.write_bytes(raw.replace(b'FUNC_Public', b'FUNC_Secret'))
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        result = m.detail(self.root, 'function:'+self.path,'clean-menu')
        self.assertIn('original bytes unchecked',result)
        self.assertNotIn('Source drift',result)
        with self.assertRaises(ValueError): m.check(self.root)
        with self.assertRaises(ValueError): m.detail(self.root,'function:'+self.path,'clean-menu',resolve=True)
        path.write_bytes(raw + b' ')
        result=m.detail(self.root,'function:'+self.path,'clean-menu')
        self.assertIn('locator withheld',result)
        self.assertNotIn('"artifact":',result)
        path.unlink()
        self.assertIn('Source drift',m.search(self.root,'Call'))
        with self.assertRaises(OSError): m.check(self.root)

    def test_manifest_drift_and_publication_failures_preserve_generation(self):
        m.build(self.root)
        pointer=self.root/'context/metadata-current.json'; before=pointer.read_bytes()
        self.entries.pop(); self.write_manifest()
        with self.assertRaises(ValueError): m.check(self.root)
        self.assertIn('Source drift',m.search(self.root,'Call'))
        with self.assertRaises(ValueError): m.build(self.root)
        self.assertEqual(pointer.read_bytes(),before)

    def test_failed_extraction_and_interrupted_pointer(self):
        m.build(self.root)
        pointer=self.root/'context/metadata-current.json'; before=pointer.read_bytes()
        with patch.object(m,'jmap_records',side_effect=ValueError('extraction failed')):
            with self.assertRaises(ValueError): m.build(self.root)
        self.assertEqual(pointer.read_bytes(),before)
        original=Path.replace
        def fail(path, target):
            if path.name=='.metadata-current.tmp': raise OSError('interrupted publication')
            return original(path,target)
        with patch.object(Path,'replace',fail):
            with self.assertRaises(OSError): m.build(self.root)
        self.assertEqual(pointer.read_bytes(),before)
        m.check(self.root)
        with m.snapshot(self.root) as (db,marker):
            generation = self.root/'context'/('metadata-'+m.digest(before))/'metadata.sqlite3'
        with sqlite3.connect(generation) as db:
            db.execute("UPDATE records SET payload='{}' WHERE id=?",('function:'+self.path,))
        with self.assertRaises(ValueError): m.detail(self.root,'function:'+self.path,'clean-menu')
        with self.assertRaises(ValueError): m.check(self.root)
        m.build(self.root)
        m.check(self.root)  # Rebuilding identical inputs repairs a damaged published cache.

    def test_duplicate_properties_and_zero_address_enum_members(self):
        entry=self.entries[0]; path=self.root/m.CORPUS/entry['destination']
        data=json.loads(path.read_bytes())
        data['objects'][self.path]['properties'].append(data['objects'][self.path]['properties'][0])
        raw=json.dumps(data).encode();path.write_bytes(raw)
        entry.update(sha256=m.digest(raw),size=len(raw));self.write_manifest()
        m.build(self.root)
        for occurrence in (0,1):
            result=m.detail(self.root,'property:'+self.path+':ReturnValue#'+str(occurrence),'clean-menu',resolve=True)
            self.assertIn('verified this deep operation',result)
        enum=m.object_record(b'[00000000] CIM_Linear [n: 1] [v: 0]\n',42,'/Script/Test.Mode')
        self.assertIsNone(enum['address']);self.assertEqual(enum['owner'],'/Script/Test.Mode')
        self.assertEqual(enum['fields']['v'],'0')

    def test_unassociated_input_and_query_does_not_hash_originals(self):
        m.build(self.root)
        with patch.object(m,'file_digest',side_effect=AssertionError('ordinary query hashed original')):
            self.assertIn('Call',m.search(self.root,'Call'))
            m.detail(self.root,'function:'+self.path,'clean-menu')
        self.assertIn('/Game/Audio.Event',m.search(self.root,'',lane='instance',class_name='/Script/Test.Owner'))
        extra=self.root/m.CORPUS/'builds/unverified-captures/captures/modded-ingame/objects.txt'
        extra.write_text('[00000001] Class /Script/Test.Owner [c: 00000001]\n')
        with self.assertRaises(ValueError):m.check(self.root)
        with self.assertRaises(ValueError):m.build(self.root)

    def test_changed_during_extraction_and_concurrent_builder(self):
        m.build(self.root)
        pointer=self.root/'context/metadata-current.json'; before=pointer.read_bytes()
        original=m.validate_inputs; calls=[]
        def fail_second(root,entries):
            calls.append(1)
            if len(calls)==2: raise ValueError('source changed during extraction')
            return original(root,entries)
        with patch.object(m,'validate_inputs',fail_second):
            with self.assertRaises(ValueError):m.build(self.root)
        self.assertEqual(pointer.read_bytes(),before)
        import fcntl
        with (self.root/'context/.metadata-build.lock').open('a') as handle:
            fcntl.flock(handle,fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaisesRegex(ValueError,'already running'):m.build(self.root)


if __name__ == '__main__': unittest.main()
