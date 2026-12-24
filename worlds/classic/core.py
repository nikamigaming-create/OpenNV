"""The one shared description of the Fallout 1 and 2 people, which OpenNV and this mod both read.

It lives in OpenNV: clothes by picture (classic-humanoids-v1.json), named people (classic-cast-v1.json) and the voices
(art/voices). ``core.lock.json`` holds the exact version this mod was last built from, so nothing here moves until
somebody moves it on purpose: python -m wastes.classic.core --update
"""
import argparse,hashlib,json,os,subprocess
from functools import lru_cache
from pathlib import Path
HOME=Path(os.getenv('OPENNV_HOME','D:/code/OpenNV'));BRANCHES=('codex/opennv-unified','codex/classic-land-export')
FILES={'clothes':'runtime/config/classic-humanoids-v1.json','cast':'runtime/config/classic-cast-v1.json','voices':'art/voices/cast.json'}
LOCK=Path(__file__).with_name('core.lock.json')
def git(*a):return subprocess.run(['git','-C',str(HOME),*a],capture_output=True)
def tidy(b):return b.replace(b'\r\n',b'\n').removeprefix(b'\xef\xbb\xbf')
def mark(b):return hashlib.sha256(tidy(b)).hexdigest()
def shelves():
    """The newest committed copy first, then one that waits in a working folder to be committed."""
    for b in BRANCHES:
        yield b,lambda path,b=b:(lambda r:r.stdout if r.returncode==0 else None)(git('show',f'{b}:{path}'))
    rows=git('worktree','list','--porcelain').stdout.decode().split('\n\n')
    for row in rows:
        said=dict(l.split(' ',1) for l in row.splitlines() if ' ' in l)
        if said.get('branch','').removeprefix('refs/heads/') in BRANCHES:
            root=Path(said['worktree']);yield 'uncommitted in '+root.name,lambda path,root=root:(root/path).read_bytes() if (root/path).is_file() else None
@lru_cache(None)
def read(name):
    want=json.loads(LOCK.read_text(encoding='utf8'))['files'][name]['sha256'] if LOCK.is_file() else None;seen=[]
    for where,get in shelves():
        raw=get(FILES[name])
        if raw is None:continue
        seen.append(where)
        if want in (None,mark(raw)):return json.loads(tidy(raw))
    # The locked version may have been moved on since: it is still in the history.
    for c in git('log','--all','--format=%H','--',FILES[name]).stdout.decode().split():
        raw=git('show',f'{c}:{FILES[name]}').stdout
        if mark(raw)==want:return json.loads(tidy(raw))
    raise SystemExit(f'The shared {FILES[name]} has changed or is missing (looked at: {", ".join(seen) or "nothing"}). Run: python -m wastes.classic.core --update')
def clothes():
    data=read('clothes');assert data['Schema']=='opennv-classic-humanoids/v1';return {a:b for b in data['Bindings'] for a in b['ArtBases']}
def cast():
    data=read('cast');assert data['Schema']=='opennv-classic-cast/v1';return {(p['Campaign'],p['Script']):p for p in data['People']}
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
    LOCK.write_text(json.dumps(dict(files=files),indent=1)+'\n',encoding='utf8',newline='\n');read.cache_clear()
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--update',action='store_true');a=a.parse_args()
    if a.update:update()
    raise SystemExit(not check())
