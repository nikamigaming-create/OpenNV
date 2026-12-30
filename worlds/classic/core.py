"""The one shared description of the Fallout 1 and 2 people, which OpenNV and the New Vegas worlds both read.

Clothes by picture (classic-humanoids-v1.json), described people (classic-cast-v1.json) and the voices (art/voices) belong to
OpenNV's runtime, which goes on changing them. ``core.lock.json`` holds the exact version the worlds were last built from,
so nothing here moves until somebody moves it on purpose: python -m worlds.classic.core --update

A packed copy of the builder brings its own version along, so a player needs neither Git nor OpenNV's history for it.
"""
import argparse,hashlib,json,os,subprocess
from functools import lru_cache
from pathlib import Path
from ..home import ROOT
PACKED=ROOT/'core'
HOME=Path(os.getenv('OPENNV_HOME',ROOT))
FILES={'clothes':'runtime/config/classic-humanoids-v1.json','cast':'runtime/config/classic-cast-v1.json','voices':'art/voices/cast.json'}
ASSETS={'gizmo_desk':'runtime/assets/classic/props/gizmo_desk.glb'}
LOCK=Path(__file__).with_name('core.lock.json')
def git(*a):return subprocess.run(['git','-C',str(HOME),*a],capture_output=True)
def files(root):return lambda path:(root/path).read_bytes() if (root/path).is_file() else None
def tidy(b):return b.replace(b'\r\n',b'\n').removeprefix(b'\xef\xbb\xbf')
def mark(b):return hashlib.sha256(tidy(b)).hexdigest()
def shelves():
    """The builder's own copy first, then OpenNV as it is now."""
    if PACKED.is_dir():yield 'the builder itself',files(PACKED)
    yield str(HOME),files(HOME)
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
    raise SystemExit(f'The shared {FILES[name]} has changed or is missing (looked at: {", ".join(seen) or "nothing"}). Run: python -m worlds.classic.core --update')
@lru_cache(None)
def asset(name):
    """A model out of the shared core, in the locked version."""
    want=json.loads(LOCK.read_text(encoding='utf8')).get('assets',{}).get(name,{}).get('sha256');path=ASSETS[name]
    for where,get in shelves():
        raw=get(path)
        if raw is not None and want in (None,hashlib.sha256(raw).hexdigest()):return raw
    for raw in older(path):
        if hashlib.sha256(raw).hexdigest()==want:return raw
    raise SystemExit(f'The shared {path} has changed or is missing. Run: python -m worlds.classic.core --update')
def clothes():
    data=read('clothes');assert data['Schema']=='opennv-classic-humanoids/v1';return {a:b for b in data['Bindings'] for a in b['ArtBases']}
def voices():return {v['id']:v for v in read('voices')['references']}
def voice(campaign,script,female):
    """The voice in our own collection that somebody described comes nearest to, or one that hangs on the part's name."""
    from .cast import everybody
    sex='f' if female else 'm';v=voices()
    for person in everybody().get((campaign,script),()):
        if person.female==bool(female) and person.voice and v[person.voice['Like']]['sex']==sex:return person.voice['Like']
    pool=sorted(k for k,r in v.items() if r['sex']==sex and r['register'] not in ('system','weathered'));return pool[int(hashlib.sha1(script.encode()).hexdigest(),16)%len(pool)]
def check():
    """Everything one part says about another must exist."""
    from .cast import everybody
    from .features import EVEN,WORDS
    v=voices();c=clothes();people=[p for row in everybody().values() for p in row];faults=[]
    for p in people:
        who=(p.campaign,p.key)
        if p.voice and p.voice['Like'] not in v:faults.append((who,'no such voice',p.voice['Like']))
        faults+=[(who,'no such word for a face',w) for w in p.features or () if w!=EVEN and w not in WORDS]
    keys=[(p.campaign,p.key) for p in people];faults+=[(k,'described twice') for k in set(keys) if keys.count(k)>1]
    print(len(c),'pictures clothed,',len(people),'described people,',sum(p.face is not None for p in people),'with a face of their own,',len(v),'voices, faults:',faults or 'none');return not faults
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
