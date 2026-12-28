"""The one shared description of the Fallout 1 and 2 people, which OpenNV and this mod both read.

It lives in OpenNV: clothes by picture (classic-humanoids-v1.json), named people (classic-cast-v1.json) and the voices
(art/voices). ``core.lock.json`` holds the exact version this mod was last built from, so nothing here moves until
somebody moves it on purpose: python -m wastes.classic.core --update

A packed copy of the builder brings its own version along, so a player needs neither Git nor OpenNV's history for it.
"""
import argparse,hashlib,json,os,subprocess
from functools import lru_cache
from pathlib import Path
PACKED=Path(__file__).resolve().parents[2]/'core'
HOME=Path(os.getenv('OPENNV_HOME','D:/code/OpenNV'));BRANCHES=('codex/opennv-unified','codex/classic-land-export')
FILES={'clothes':'runtime/config/classic-humanoids-v1.json','cast':'runtime/config/classic-cast-v1.json','voices':'art/voices/cast.json'}
ASSETS={'gizmo_desk':'runtime/assets/classic/props/gizmo_desk.glb'}
LOCK=Path(__file__).with_name('core.lock.json')
def git(*a):return subprocess.run(['git','-C',str(HOME),*a],capture_output=True)
def files(root):return lambda path:(root/path).read_bytes() if (root/path).is_file() else None
def tidy(b):return b.replace(b'\r\n',b'\n').removeprefix(b'\xef\xbb\xbf')
def mark(b):return hashlib.sha256(tidy(b)).hexdigest()
def shelves():
    """The builder's own copy first, then the newest committed one, then one that waits in a working folder."""
    if PACKED.is_dir():yield 'the builder itself',files(PACKED)
    if not (HOME/'.git').exists():
        yield str(HOME),files(HOME);return
    for b in BRANCHES:
        yield b,lambda path,b=b:(lambda r:r.stdout if r.returncode==0 else None)(git('show',f'{b}:{path}'))
    rows=git('worktree','list','--porcelain').stdout.decode().split('\n\n')
    for row in rows:
        said=dict(l.split(' ',1) for l in row.splitlines() if ' ' in l)
        if said.get('branch','').removeprefix('refs/heads/') in BRANCHES:
            root=Path(said['worktree']);yield 'uncommitted in '+root.name,files(root)
def older(path):
    """The locked version may have been moved on since: it is still in the history."""
    if (HOME/'.git').exists():
        for c in git('log','--all','--format=%H','--',path).stdout.decode().split():yield git('show',f'{c}:{path}').stdout
@lru_cache(None)
def read(name):
    want=json.loads(LOCK.read_text(encoding='utf8'))['files'][name]['sha256'] if LOCK.is_file() else None;seen=[]
    for where,get in shelves():
        raw=get(FILES[name])
        if raw is None:continue
        seen.append(where)
        if want in (None,mark(raw)):return json.loads(tidy(raw))
    for raw in older(FILES[name]):
        if mark(raw)==want:return json.loads(tidy(raw))
    raise SystemExit(f'The shared {FILES[name]} has changed or is missing (looked at: {", ".join(seen) or "nothing"}). Run: python -m wastes.classic.core --update')
@lru_cache(None)
def asset(name):
    """A model out of the shared core, in the locked version."""
    want=json.loads(LOCK.read_text(encoding='utf8')).get('assets',{}).get(name,{}).get('sha256');path=ASSETS[name]
    for where,get in shelves():
        raw=get(path)
        if raw is not None and want in (None,hashlib.sha256(raw).hexdigest()):return raw
    for raw in older(path):
        if hashlib.sha256(raw).hexdigest()==want:return raw
    raise SystemExit(f'The shared {path} has changed or is missing. Run: python -m wastes.classic.core --update')
def clothes():
    data=read('clothes');assert data['Schema']=='opennv-classic-humanoids/v1';return {a:b for b in data['Bindings'] for a in b['ArtBases']}
@lru_cache(None)
def cast():
    """The named people. A face that was fitted to an old portrait is fitted again here, from the player's own games."""
    from .likeness import fitted
    from .portraits import MARKS
    data=read('cast');assert data['Schema']=='opennv-classic-cast/v1';people={(p['Campaign'],p['Script']):p for p in data['People']}
    for (_,script),p in people.items():
        if script in MARKS and 'Shape' not in p:p['Shape']=fitted(script,p['Race'])
    return people
def voices():return {v['id']:v for v in read('voices')['references']}
def voice(campaign,script,female):
    """Whose voice somebody has: a named person's own, one cast for the part, or one that hangs on the part's name."""
    p=cast().get((campaign,script));sex='f' if female else 'm';v=voices();known=p['Voice'] if p else read('cast').get('Voices',{}).get(campaign,{}).get(script)
    if known and v[known]['sex']==sex:return known
    pool=sorted(k for k,r in v.items() if r['sex']==sex and r['register'] not in ('system','weathered'));return pool[int(hashlib.sha1(script.encode()).hexdigest(),16)%len(pool)]
def check():
    """Everything one part says about another must exist."""
    v=voices();c=clothes();faults=[]
    for key,p in cast().items():
        if p['Voice'] not in v:faults.append((key,'no such voice',p['Voice']))
        elif v[p['Voice']]['sex']!=('f' if p['Female'] else 'm'):faults.append((key,'voice of the other sex',p['Voice']))
        s=p.get('Shape')
        if s and (len(s['Even']),len(s['Uneven']))!=(50,30):faults.append((key,'bad face'))
    faults+=[(s,'no such voice',i) for c in read('cast').get('Voices',{}).values() for s,i in c.items() if i not in v]
    used=[(p['Campaign'],p['Voice']) for p in cast().values()];faults+=[(k,'one voice for two people') for k in set(used) if used.count(k)>1]
    print(len(c),'pictures clothed,',len(cast()),'named people,',sum('Shape' in p for p in cast().values()),'with a face of their own,',len(v),'voices, faults:',faults or 'none');return not faults
def update():
    files={}
    for name,path in FILES.items():
        for where,get in shelves():
            raw=get(path)
            if raw is not None:files[name]=dict(path=path,sha256=mark(raw));print(name,'from',where);break
        else:raise SystemExit('missing '+path)
    assets={}
    for name,path in ASSETS.items():
        for where,get in shelves():
            raw=get(path)
            if raw is not None:assets[name]=dict(path=path,sha256=hashlib.sha256(raw).hexdigest());print(name,'from',where);break
        else:raise SystemExit('missing '+path)
    LOCK.write_text(json.dumps(dict(files=files,assets=assets),indent=1)+'\n',encoding='utf8',newline='\n');read.cache_clear();asset.cache_clear()
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--update',action='store_true');a=a.parse_args()
    if a.update:update()
    raise SystemExit(not check())
