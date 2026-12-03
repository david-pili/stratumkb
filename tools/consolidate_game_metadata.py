#!/usr/bin/env python3
"""Inventory, stage and verify the STALKER 2 metadata corpus; no archive extraction APIs."""
import argparse, collections, ctypes, hashlib, json, os, re, shutil, sys, tarfile, tempfile
from pathlib import Path, PurePosixPath

from context_unreal_engine import CORPUS

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / CORPUS
SOURCES = [('start.tar.gz', 'clean-menu'), ('ingame.tar.gz', 'clean-ingame'), ('modded.tar.gz', 'modded-ingame')]
BUILD = 'builds/unverified-captures'
PLAN = None

def digest(path):
    """Stream a file in 1 MiB blocks and return its original-byte SHA-256 identity."""
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''): h.update(b)
    return h.hexdigest()

def safe(m):
    """Validate a regular-file/directory tar member path and return its PurePosixPath; reject unsafe entries."""
    p = PurePosixPath(m.name)
    if not m.name or m.name.startswith('/') or '\\' in m.name or ':' in m.name or any(x in ('', '.', '..') for x in m.name.split('/')) or not (m.isfile() or m.isdir()):
        raise ValueError('unsafe archive member: ' + repr(m.name))
    return p

def classify(path):
    """Map known UE4SS archive paths to a category and corpus-relative artifact name; preserve unknowns."""
    p = path.removeprefix('ue4ss/')
    for prefix, category in [('Mods/shared/types/', 'lua-types'), ('CXXHeaderDump/', 'cpp-headers'), ('UHTHeaderDump/', 'uht-headers'), ('UE4SS_SDK/', 'sdk')]:
        if p.startswith(prefix): return category, p[len(prefix):]
    if p.endswith('.jmap'): return 'capture', 'reflection.jmap'
    if p.endswith('.usmap'): return 'capture', 'mappings.usmap'
    if p == 'UE4SS_ObjectDump.txt': return 'capture', 'objects.txt'
    if p.endswith('_actor_data.csv'): return 'capture', 'actors.csv'
    if p == 'UE4SS.log': return 'capture', 'UE4SS.log'
    return 'other', p

def inspect():
    """Inventory configured gzip tar archives without extracting them to disk.

    Validate source/capture uniqueness and safe nonduplicate archive members;
    stream file hashes and return capture provenance, size, timestamp and category
    records. Missing archives and malformed entries fail instead of fabricating coverage.
    """
    if len({a for a, _ in SOURCES}) != len(SOURCES):
        raise ValueError('duplicate source archive')
    if len({c for _, c in SOURCES}) != len(SOURCES):
        raise ValueError('duplicate capture identifier')
    result = []
    for archive, capture in SOURCES:
        seen = set()
        with tarfile.open(ROOT / archive, 'r|gz') as tar:
            for member in tar:
                safe(member)
                if member.name in seen: raise ValueError('duplicate member: ' + member.name)
                seen.add(member.name)
                if member.isfile():
                    h = hashlib.sha256(); f = tar.extractfile(member)
                    for block in iter(lambda: f.read(1024 * 1024), b''): h.update(block)
                    category, relative = classify(member.name)
                    result.append(dict(archive=archive,capture=capture,member=member.name,size=member.size,mtime=member.mtime,sha256=h.hexdigest(),category=category,relative=relative))
    return result

def allocate(records):
    # The plan orders clean captures before modded/unknown captures.
    """Assign destinations in-place and return variant conflict counts by category.

    Prefer captures in configured order, deduplicate identical generated headers
    and type files, retain differing bytes as variants, and keep SDKs/observations
    capture-specific. Allocation alone does not verify artifact behavior or build identity.
    """
    kinds = {item['id']: item['condition'] for item in PLAN['captures']} if PLAN else {}
    preferred = {}; variants = {}; conflicts = collections.Counter()
    for r in records:
        cat, rel, cap, sha = (r[k] for k in ('category','relative','capture','sha256'))
        if cat in ('lua-types','cpp-headers','uht-headers'):
            key=(cat,rel); entry=preferred.get(key)
            if entry is None:
                collection = ('base-game' if kinds[cap] == 'clean' else kinds[cap]) if PLAN else ('modded' if cap == 'modded-ingame' and cat != 'uht-headers' else 'base-game')
                dest=f'{BUILD}/generated/{cat}/{collection}/{rel}'
                preferred[key]=(sha,dest,cap)
                variants[(key,sha)]=dest
            elif (key,sha) in variants:
                dest=variants[(key,sha)]
            else:
                dest=f'{BUILD}/generated/{cat}/variants/{cap}/{rel}'
                variants[(key,sha)]=dest; conflicts[cat]+=1
            r['destination']=dest
        elif cat == 'sdk': r['destination']=f'{BUILD}/generated/sdk/{cap}/{rel}'
        elif cat == 'capture': r['destination']=f'{BUILD}/captures/{cap}/{rel}'
        else: r['destination']=f'{BUILD}/captures/{cap}/original/{rel}'
    return dict(conflicts)

def add_build_evidence(base):
    """Copy recognized historical Steam evidence and write its scoped identification record.

    Do nothing if the original manifest is absent; reject changed known bytes.
    User-reported executable identity and capture association remain explicitly
    unverified. This legacy helper is not used for capture-plan corpora.
    """
    source = ROOT / 'appmanifest_1643320.acf'
    if not source.is_file():
        return
    if digest(source) != 'be6c20ea2ceb5df3f663efc5cf88cfa5eaf83f580aebb684829f050ee4aa646c':
        raise ValueError('supplied Steam manifest changed; review identification evidence')
    folder = base / BUILD / 'identification'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / 'appmanifest_1643320.acf'
    shutil.copyfile(source, target)
    write_json(folder / 'manifest.json', {
        'schema_version': 1,
        'steam_manifest': {'source': 'appmanifest_1643320.acf', 'path': 'appmanifest_1643320.acf', 'size': target.stat().st_size, 'sha256': digest(target), 'appid': '1643320', 'buildid': '26123434', 'depot': '1643321', 'depot_manifest': '3209184840178594215'},
        'executable': {'name': 'Stalker2-Win64-Shipping.exe', 'sha256': '2bd3f115b959a8eee7e5c4b42b0142dd0025bd437e1014f92dfc60b9afee5479', 'evidence': 'Hash reported by user; executable bytes not supplied or independently hashed.'},
        'association': 'User confirmed that the supplied Steam manifest and executable hash describe the installation used for all three archived captures. Executable hash and capture association have not been independently verified.'
    })

def write_json(p, obj):
    """Create parent directories and write deterministic indented JSON with a final newline."""
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, sort_keys=True)+'\n')

def make_manifest(records, conflicts):
    """Return a corpus provenance manifest from allocated records and conflict counts.

    Use schema v2 for an explicit capture plan, otherwise preserve legacy historical
    attribution/limitations and matching existing references. Hash original archives;
    recorded legacy labels are not independently verified installed-build facts.
    """
    if PLAN is not None:
        return {'schema_version': 2, 'game': 'S.T.A.L.K.E.R. 2: Heart of Chornobyl',
                'build_identity': PLAN['build_identity'], 'capture_plan': PLAN,
                'selection': 'First clean capture in plan order, followed by modded and unknown; distinct bytes retained as variants.',
                'archives': [{'path':'archives/'+a,'source':a,'size':(ROOT/a).stat().st_size,'sha256':digest(ROOT/a)} for a,_ in SOURCES],
                'existing_identical_references': [], 'conflicts': conflicts, 'artifacts': records}
    references = []
    for r in records:
        if r['category'] == 'other' and r['relative'].startswith('UE4SS_Signatures/'):
            p = ROOT / 'reference/ue4ss' / r['relative']
            if p.is_file() and p.stat().st_size == r['size'] and digest(p) == r['sha256']:
                references.append({'capture':r['capture'],'member':r['member'],'path':str(p.relative_to(ROOT)),'sha256':r['sha256'],'size':r['size']})
    manifest = {'schema_version':1,'game':'S.T.A.L.K.E.R. 2: Heart of Chornobyl','build_identity':'unverified-captures','build_verification':'user-reported common installation; capture-to-executable association and executable hash not independently verified','capture_conditions':{'clean-menu':'reported menu and clean; not independently verified','clean-ingame':'reported in-game and clean; not independently verified','modded-ingame':'reported modded and in-game; not independently verified'},'limitations':['Capture labels are reported conditions, not verified facts.','Artifacts are not assumed to be an atomic snapshot.','Generated defaults are not established factory defaults.','Modded-only definitions may reflect different loading conditions.','SDK aggregate syntax check stops at missing external UE4SS development headers; compilability remains unverified.','Steam manifest is historical evidence, not proof of capture build identity.','No standalone JMAP or USMAP found in prior investigation.'],'observations':{'clean-menu':{'ue4ss':'v4.0.0 Git SHA 30afe5ff (UE4SS.log)','diagnostic_mods_started':['KismetDebuggerMod','EventViewerMod']},'clean-ingame':{'ue4ss':'v4.0.0 Git SHA 30afe5ff (UE4SS.log)','diagnostic_mods_started':['KismetDebuggerMod','EventViewerMod']},'modded-ingame':{'ue4ss':'unknown; matching filename is not proof of runtime identity','diagnostic_mods_started':'unknown; no log in archive'}},'jmap_corroboration':{'engine_version':'5.5','image_base':'0x140000000','engine_offsets_identical_across_captures':True,'capture_executable_sha256_independently_verified':False},'steam_snapshot':{'appid':'1643320','buildid':'26123434','depot':'1643321','depot_manifest':'3209184840178594215','applicability':'historical installation only; capture association unverified'},'selection':'First available clean capture in menu, ingame order; UHT includes additional modded-only files. Distinct nonpreferred bytes are variants.','archives':[{'path':'archives/'+a,'source':a,'size':(ROOT/a).stat().st_size,'sha256':digest(ROOT/a)} for a,_ in SOURCES], 'existing_identical_references':references,'conflicts':conflicts,'artifacts':records}


    if (ROOT / 'appmanifest_1643320.acf').is_file():
        manifest['identification_evidence'] = {
            'path': BUILD + '/identification/manifest.json',
            'sha256': 'd2e76c3f1668958e089f0abaa4f2309cf4185cbe5cdf94b9dda3e72a09b4de5b',
            'size': 825,
        }
    return manifest


def safe_manifest_path(value):
    """Require a nonempty canonical relative manifest path without traversal, backslashes or colons."""
    if not isinstance(value, str) or not value or value.startswith('/') or '\\' in value or ':' in value or any(x in ('', '.', '..') for x in value.split('/')):
        raise ValueError('unsafe manifest path: ' + repr(value))

def contained(base, relative):
    """Return a validated manifest path inside base, rejecting resolved symlink escapes."""
    safe_manifest_path(relative)
    path = base / relative
    if not path.resolve().is_relative_to(base.resolve()):
        raise ValueError('manifest path escapes root: ' + relative)
    return path

def verify(base, source_check=True):
    """Verify corpus originals, archives, provenance and managed-tree completeness.

    By default re-inventory source archives and compare allocation/identity records;
    source_check=False skips those source-archive comparisons but still validates
    published content and referenced local evidence. Reject changed hashes, unsafe
    paths, symlinks, conflicting destinations and unmanaged files. Print counts and
    return the manifest; this does not verify runtime/build compatibility.
    """
    m=json.loads((base/'manifest.json').read_text()); paths={}; count=0
    managed = {r['destination'] for r in m['artifacts']} | {a['path'] for a in m['archives']}
    if PLAN is None:
        if m.get('schema_version') != 1 or m.get('build_identity') != 'unverified-captures':
            raise ValueError('unsupported manifest schema or build identity')
    elif m.get('schema_version') != 2 or m.get('capture_plan') != PLAN or m.get('build_identity') != PLAN['build_identity']:
        raise ValueError('manifest capture plan or build identity differs')
    # Never follow manifest paths outside the corpus or workspace.
    for r in m['artifacts']:
        safe_manifest_path(r['destination'])
    for a in m['archives']:
        safe_manifest_path(a['path']); safe_manifest_path(a['source'])
    for ref in m.get('existing_identical_references', []): safe_manifest_path(ref['path'])
    if source_check:
        records = inspect(); conflicts = allocate(records)
        if m['artifacts'] != records or m['conflicts'] != conflicts:
            raise ValueError('manifest does not match source archive inventory and allocation')
        expected = make_manifest(records, conflicts)
        for key in ('archives', 'existing_identical_references', 'identification_evidence'):
            if m.get(key) != expected.get(key):
                raise ValueError('manifest does not match source ' + key)
    evidence_record = m.get('identification_evidence')
    evidence = base / BUILD / 'identification' / 'manifest.json'
    if evidence_record is not None:
        managed.add(evidence_record['path'])
        evidence = contained(base, evidence_record['path'])
        if not evidence.is_file() or (evidence.stat().st_size, digest(evidence)) != (evidence_record['size'], evidence_record['sha256']):
            raise ValueError('identification evidence missing or changed')
    if evidence.exists():
        e=json.loads(evidence.read_text()); a=e['steam_manifest']; safe_manifest_path(a['path']); safe_manifest_path(a['source']); p=contained(evidence.parent,a['path'])
        managed.add(evidence.relative_to(base).as_posix()); managed.add(p.relative_to(base).as_posix())
        if not p.is_file() or (p.stat().st_size,digest(p)) != (a['size'],a['sha256']): raise ValueError('bad supplied Steam manifest')
        if source_check and (not contained(ROOT,a['source']).is_file() or digest(contained(ROOT,a['source'])) != a['sha256']): raise ValueError('supplied Steam manifest missing or changed')
    for a in m['archives']:
        p=contained(base,a['path'])
        if not p.is_file() or p.stat().st_size != a['size'] or digest(p)!=a['sha256']: raise ValueError('bad archive '+str(p))
        if source_check and digest(ROOT/a['source']) != a['sha256']: raise ValueError('changed source archive '+a['source'])
    for ref in m.get('existing_identical_references', []):
        p=contained(ROOT,ref['path'])
        if not p.is_file() or (p.stat().st_size,digest(p)) != (ref['size'],ref['sha256']): raise ValueError('changed existing reference '+str(p))
    if 'historical_steam_manifest' in m:
        a=m['historical_steam_manifest']; safe_manifest_path(a['source']); safe_manifest_path(a['destination']); p=contained(base,a['destination'])
        managed.add(a['destination'])
        if not p.is_file() or (p.stat().st_size,digest(p)) != (a['size'],a['sha256']): raise ValueError('bad historical Steam manifest')
        if source_check:
            source = contained(ROOT,a['source'])
            if not source.is_file() or (source.stat().st_size,digest(source)) != (a['size'],a['sha256']): raise ValueError('historical Steam source missing or changed')
    for r in m['artifacts']:
        p=contained(base,r['destination']); expected=(r['size'],r['sha256'])
        if r['destination'] in paths and paths[r['destination']] != expected: raise ValueError('conflicting destination '+str(p))
        if r['destination'] not in paths:
            if not p.is_file() or (p.stat().st_size,digest(p)) != expected: raise ValueError('bad artifact '+str(p))
            paths[r['destination']]=expected; count+=1
    for folder in ('archives', 'builds'):
        root = base / folder
        if root.is_symlink(): raise ValueError('symlink in managed corpus: ' + str(root))
        for directory, dirs, files in os.walk(root):
            for name in dirs + files:
                candidate = Path(directory) / name
                if candidate.is_symlink(): raise ValueError('symlink in managed corpus: ' + str(candidate))
            for name in files:
                candidate = Path(directory) / name
                if candidate.relative_to(base).as_posix() not in managed:
                    raise ValueError('unlisted managed file: ' + str(candidate))
    print('Verified',len(m['artifacts']),'source associations,',count,'destination files and',len(m['archives']),'archives')
    return m

def publish_stage(stage, destination):
    """Publish a staged directory atomically without replacing an existing destination.

    Use Windows rename or Linux renameat2(RENAME_NOREPLACE). Raise on collisions
    or unsupported primitives/platforms rather than fall back to unsafe overwrite.
    """
    if os.name == 'nt':
        os.rename(stage, destination)  # Windows rename refuses an existing target.
        return
    if not sys.platform.startswith('linux'):
        raise NotImplementedError('atomic no-replace directory publication is unavailable on this platform')
    libc = ctypes.CDLL(None, use_errno=True)
    rename = getattr(libc, 'renameat2', None)
    if rename is None:
        raise NotImplementedError('renameat2 is required for safe publication')
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(stage), -100, os.fsencode(destination), 1) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(destination))

def build(records, conflicts):
    """Stage, verify and publish configured archives and originals into the corpus.

    Verify equivalent existing corpora without replacement and reject differing
    ones. Recheck extracted bytes against inventory, preserve historical evidence
    where applicable and clean temporary staging on success or failure. No archive
    extraction API is used; missing originals prevent full verification.
    """
    if DEST.exists():
        old=verify(DEST)
        new=make_manifest(records, conflicts)
        if 'historical_steam_manifest' in old:
            steam=old['historical_steam_manifest']
            if digest(ROOT/steam['source']) != steam['sha256'] or digest(DEST/steam['destination']) != steam['sha256']: raise ValueError('historical Steam manifest differs')
            new['historical_steam_manifest']=steam
        if old != new: raise ValueError('existing corpus differs; refusing overwrite')
        print('Existing corpus is equivalent'); return
    DEST.parent.mkdir(parents=True, exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix='.stalker2-stage-',dir=DEST.parent))
    try:
        m=make_manifest(records,conflicts)
        for a in m['archives']:
            out=stage/a['path']; out.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(ROOT/a['source'],out)
        by_archive=collections.defaultdict(dict)
        for r in records: by_archive[r['archive']][r['member']]=r
        written={}
        for archive, capture in SOURCES:
            with tarfile.open(ROOT/archive,'r|gz') as tar:
                for member in tar:
                    safe(member)
                    if not member.isfile():continue
                    r=by_archive[archive][member.name]; dest=r['destination']; expected=(r['size'],r['sha256'])
                    if dest in written:
                        if written[dest]!=expected: raise ValueError('conflicting destination '+dest)
                        continue
                    p=stage/dest; p.parent.mkdir(parents=True,exist_ok=True)
                    with tar.extractfile(member) as src, p.open('xb') as out: shutil.copyfileobj(src,out,1024*1024)
                    if (p.stat().st_size,digest(p)) != expected: raise ValueError('source changed '+member.name)
                    written[dest]=expected
        steam=ROOT/'research/foliage-rtpc-2026-11-28/appmanifest_1643320.acf'
        if PLAN is None and steam.exists():
            target=stage/BUILD/'appmanifest_1643320.acf'; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(steam,target)
            m['historical_steam_manifest']={'source':str(steam.relative_to(ROOT)),'destination':str(target.relative_to(stage)),'sha256':digest(target),'size':target.stat().st_size}
        write_json(stage/'manifest.json',m)
        if PLAN is None: add_build_evidence(stage)
        verify(stage)
        publish_stage(stage,DEST)
        print('Published',DEST)
    finally:
        if stage.exists(): shutil.rmtree(stage)

def configure_plan(path, destination):
    """Validate a capture plan and set PLAN, SOURCES, BUILD and DEST for this process.

    Enforce matching executable declarations, capture order, unique contained
    archive paths and a separate destination inside the workspace. Unknown
    executable identity permits one isolated capture; raise ValueError on invalid
    plans. Configuration does not establish that reported capture identity is true.
    """
    global PLAN, SOURCES, BUILD, DEST
    plan = json.loads(path.read_text())
    if plan.get('schema_version') != 1:
        raise ValueError('unsupported capture plan schema')
    identity = plan.get('build_identity')
    if not isinstance(identity, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', identity):
        raise ValueError('invalid build identity')
    captures = plan.get('captures')
    if not isinstance(captures, list) or not captures:
        raise ValueError('capture plan must contain captures')
    sha = plan.get('executable_sha256')
    if sha is not None and (not isinstance(sha, str) or not re.fullmatch(r'[0-9a-f]{64}', sha)):
        raise ValueError('invalid executable SHA-256')
    if sha is None and len(captures) != 1:
        raise ValueError('unknown executable identity requires an isolated single-capture plan')
    if not isinstance(plan.get('identity_evidence'), str) or not plan['identity_evidence'].strip():
        raise ValueError('identity evidence or explicit unknown reason is required')
    ranks = {'clean': 0, 'modded': 1, 'unknown': 2}
    last = -1
    for item in captures:
        if not isinstance(item, dict) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', item.get('id', '')):
            raise ValueError('invalid capture identifier')
        condition = item.get('condition')
        if condition not in ranks or ranks[condition] < last:
            raise ValueError('capture conditions must be clean, modded, unknown in that order')
        last = ranks[condition]
        if item.get('executable_sha256') != sha:
            raise ValueError('each capture must explicitly match the plan executable SHA-256, or both must be null')
        if not isinstance(item.get('notes'), str) or not item['notes'].strip():
            raise ValueError('capture notes are required')
        safe_manifest_path(item.get('archive'))
        contained(ROOT, item['archive'])
    sources = [(item['archive'], item['id']) for item in captures]
    if len({a for a, _ in sources}) != len(sources) or len({c for _, c in sources}) != len(sources):
        raise ValueError('duplicate archive or capture identifier')
    target = destination.resolve()
    legacy = (ROOT / CORPUS).resolve()
    if not target.is_relative_to(ROOT.resolve()) or target == legacy or target in legacy.parents or legacy in target.parents:
        raise ValueError('destination must be separate from the existing corpus and inside the workspace')
    PLAN, SOURCES, BUILD, DEST = plan, sources, 'builds/' + identity, target

def main():
    """Dispatch corpus inventory/build/verify with paired optional plan/destination arguments and scoped errors."""
    parser=argparse.ArgumentParser(); parser.add_argument('command',choices=['inventory','build','verify'])
    parser.add_argument('--plan',type=Path,help='JSON capture plan for a separate future corpus')
    parser.add_argument('--destination',type=Path,help='separate workspace destination for the capture plan')
    args=parser.parse_args()
    if bool(args.plan) != bool(args.destination): parser.error('--plan and --destination must be used together')
    try:
        if args.plan: configure_plan(args.plan,args.destination)
        if args.command=='verify': verify(DEST); return
        records=inspect(); conflicts=allocate(records)
        print('Inventory:',len(records),'files; categories',dict(collections.Counter(r['category'] for r in records)),'conflicts',conflicts,flush=True)
        if args.command=='build': build(records,conflicts)
    except FileNotFoundError as error:
        parser.exit(1, f'Missing corpus input: {error.filename}. See README.md for local inputs.\n')
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.exit(1, f'Corpus error: {error}\n')

if __name__=='__main__': main()
