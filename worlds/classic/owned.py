"""Read words and scripts straight from the player's own Fallout 1 and 2. Nothing is kept."""
import json,os,re,struct,zlib
from functools import lru_cache
from pathlib import Path

def _which(folder):
    """Which of the two games a folder really holds, going by how its main archive is written and not by what it is called."""
    try:files={p.name.lower():p for p in folder.iterdir()}
    except OSError:return None
    if not {'master.dat','critter.dat'}<=set(files):return None
    path=files['master.dat'];size=path.stat().st_size
    if size<1<<20:return None
    with open(path,'rb') as f:f.seek(-4,2);return 'fallout-2' if struct.unpack('<I',f.read(4))[0]==size else 'fallout-1'
def _keys(root,path):
    """Every value under a registry key and the keys inside it."""
    import winreg
    try:key=winreg.OpenKey(root,path)
    except OSError:return
    with key:
        a,b,_=winreg.QueryInfoKey(key)
        for n in range(b):name,value,_=winreg.EnumValue(key,n);yield name.lower(),value
        inside=[winreg.EnumKey(key,n) for n in range(a)]
    for n in inside:yield from _keys(root,path+'\\'+n)
def _places():
    """Where Steam, GOG and Epic say they put games. Only the folders just below a library are looked at."""
    import winreg
    steam=[Path(v) for r,k in ((winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\WOW6432Node\Valve\Steam'),(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam')) for n,v in _values(r,k) if n in ('installpath','steampath')]
    for root in list(steam):
        try:steam+=[Path(m.replace('\\\\','\\')) for m in re.findall(r'"path"\s+"([^"]+)"',(root/'steamapps/libraryfolders.vdf').read_text(encoding='utf8',errors='replace'))]
        except OSError:pass
    for root in dict.fromkeys(steam):
        try:yield from sorted(p for p in (root/'steamapps/common').iterdir() if p.is_dir())
        except OSError:pass
    for name,value in _keys(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\WOW6432Node\GOG.com\Games'):
        if name=='path':yield Path(value)
    for p in Path(os.environ.get('ProgramData','C:/ProgramData'),'Epic/EpicGamesLauncher/Data/Manifests').glob('*.item'):
        try:yield Path(json.loads(p.read_text(encoding='utf8'))['InstallLocation'])
        except (OSError,ValueError,KeyError):pass
def _values(root,path):
    import winreg
    try:key=winreg.OpenKey(root,path)
    except OSError:return []
    with key:return [(n.lower(),v) for n,v,_ in (winreg.EnumValue(key,i) for i in range(winreg.QueryInfoKey(key)[1]))]
def shop(*names):
    """A game's folder by the names the shops give it."""
    return next((p for n in names for p in _places() if p.name.lower()==n.lower()),None)
@lru_cache(None)
def home(campaign):
    """The player's own copy. FC_FALLOUT_1 or FC_FALLOUT_2 names the folder when it is somewhere no shop knows of."""
    named=os.environ.get('FC_'+campaign.upper().replace('-','_'))
    if named:
        if _which(Path(named))!=campaign:raise FileNotFoundError(f"{named} does not hold {campaign.replace('-',' ').title()}")
        return Path(named)
    for p in _places():
        # Some shops put the game one folder further in.
        for q in (p,*(p/n for n in ('Fallout','Fallout 2','game'))):
            if _which(q)==campaign:return q
    raise FileNotFoundError(f"{campaign.replace('-',' ').title()} is not installed here. Install your own copy, or set FC_{campaign.upper().replace('-','_')} to its folder.")

def _unpack(raw,size):
    """The first game's packing."""
    out=bytearray();p=0
    while len(out)<size and p+2<=len(raw):
        n=struct.unpack_from('>h',raw,p)[0];p+=2
        if n==0:break
        if n<0:out+=raw[p:p-n];p-=n;continue
        end=p+n;ring=bytearray(b' '*4096);at=4078
        while p<end:
            flags=raw[p];p+=1
            for bit in range(8):
                if p>=end:break
                if flags>>bit&1:c=raw[p];p+=1;out.append(c);ring[at]=c;at=(at+1)&4095
                else:
                    a,b=raw[p],raw[p+1];p+=2;start=a|(b&0xf0)<<4
                    for k in range((b&15)+3):c=ring[(start+k)&4095];out.append(c);ring[at]=c;at=(at+1)&4095
    return bytes(out)

class Archive:
    def __init__(self,path,first):
        self.path,self.first,self.files=path,first,{}
        with open(path,'rb') as f:
            if first:
                count=struct.unpack('>4I',f.read(16))[0];word=lambda:f.read(f.read(1)[0]).decode('latin1')
                for folder in [word() for _ in range(count)]:
                    for _ in range(struct.unpack('>4I',f.read(16))[0]):
                        name=word();a,off,size,pack=struct.unpack('>4I',f.read(16));self.files[(folder+'\\'+name if folder!='.' else name).lower()]=(a==0x40,size,pack or size,off)
            else:
                f.seek(-8,2);end=f.tell()+8;tree=struct.unpack('<II',f.read(8))[0];f.seek(end-tree-8);n=struct.unpack('<I',f.read(4))[0];raw=f.read(tree-4);p=0
                for _ in range(n):
                    l=struct.unpack_from('<I',raw,p)[0];name=raw[p+4:p+4+l].decode('latin1').lower();c,size,pack,off=struct.unpack_from('<BIII',raw,p+4+l);p+=17+l;self.files[name]=(bool(c),size,pack,off)
    def read(self,name):
        packed,size,pack,off=self.files[name]
        with open(self.path,'rb') as f:f.seek(off);raw=f.read(pack)
        return raw if not packed else _unpack(raw,size) if self.first else zlib.decompress(raw)

@lru_cache(None)
def archives(campaign):
    folder=home(campaign);return [Archive(p,campaign=='fallout-1') for n in ('patch000.dat','critter.dat','master.dat') for p in folder.iterdir() if p.name.lower()==n]
@lru_cache(None)
def read(campaign,name):
    name=name.replace('/','\\').lower();loose=home(campaign)/'data'/name
    if loose.is_file():return loose.read_bytes()
    for a in archives(campaign):
        if name in a.files:return a.read(name)
def messages(campaign,name):
    raw=read(campaign,'text\\english\\'+name)
    return {int(a):' '.join(b.split()) for a,b in re.findall(r'\{(\d+)\}\s*\{[^}]*\}\s*\{([^}]*)\}',(raw or b'').decode('cp1252','replace'))}
@lru_cache(None)
def maps(campaign):
    """The number each map has in the scripts, by its name. Fallout 1 keeps the table among its messages."""
    table=read(campaign,'data\\maps.txt')
    if table:rows=re.findall(r'\[Map (\d+)\][^\[]*?map_name=(\w+)',table.decode('cp1252'))
    else:rows=[(n,name[:-4]) for n,name in messages(campaign,'game\\map.msg').items() if name.lower().endswith('.map')]
    return {name.lower():int(n) for n,name in rows}
@lru_cache(None)
def beginnings(campaign,name='data\\vault13'):
    """What the whole game, or one map, remembers before anything has happened: a number for each of its variables."""
    return [int(n) for n in re.findall(r'^\s*\w+\s*:=\s*(-?\d+)',(read(campaign,name+'.gam') or b'').decode('cp1252'),re.M)]
@lru_cache(None)
def programs(campaign):return [l.split('.')[0].strip().lower() for l in read(campaign,'scripts\\scripts.lst').decode('cp1252').splitlines()]
@lru_cache(None)
def scripts(campaign,name):
    """Which script every object of a map runs: its number there to the script's name."""
    raw=read(campaign,'maps\\'+name+'.map');head=struct.unpack_from('>I16s9i',raw,0);local,world=head[5],head[9];p=236+4*(max(0,local)+max(0,world))+40000*sum(not head[7]&b for b in (2,4,8));out={};known=programs(campaign)
    for kind in range(5):
        count=struct.unpack_from('>i',raw,p)[0];p+=4
        if count<=0:continue
        assert count<4000,(name,kind,count)
        for n in range((count+15)//16*16):
            if n%16==0:
                rest=struct.unpack_from('>i',raw,p+sum(64+{1:8,2:4}.get(struct.unpack_from('>I',raw,p+0)[0]>>24,0) for _ in range(16)))[0] if kind not in (1,2) else 16
            sid=struct.unpack_from('>I',raw,p)[0];shift={1:8,2:4}.get(sid>>24,0);index=struct.unpack_from('>i',raw,p+12+shift)[0]
            if n%16<rest and 0<=index<len(known):out[sid]=known[index]
            p+=64+shift
            if n%16==15:p+=8
    return out
@lru_cache(None)
def natures(campaign,name):
    """Strength, perception, endurance, charisma, intelligence, agility and luck of the people on a map, by their script."""
    from .target import EXPORT
    kinds=read(campaign,'proto\\critters\\critters.lst').decode('cp1252').split();run=scripts(campaign,name);out={}
    for floor in sorted((EXPORT/campaign/'maps').glob(name+'-*.json')):
        for thing in json.loads(floor.read_text(encoding='utf8'))['objects']:
            script=run.get(thing['script'])
            if thing['type']==1 and script:out.setdefault(script,struct.unpack_from('>7i',read(campaign,'proto\\critters\\'+kinds[(thing['pid']&0xffffff)-1]),48))
    return out
@lru_cache(None)
def called(campaign,script):
    """The proper name in "You see Aradesh.", if the person has one."""
    for text in messages(campaign,f'dialog\\{script}.msg').values():
        m=re.match(r"You see (?!an? |the |some |one |your )([A-Z][\w'’-]+(?: (?:the |of |[A-Z])[\w'’-]*)*)[.,!]",text)
        if m and m[1].split()[0] not in ('An','A','The'):return plain(m[1])
def plain(name):
    """The old scripts call some people "Generic Bartender 2". Nobody should read that over a head."""
    name=re.sub(r'\s*\d+$','',name).replace('Mordino Men','Mordino Man')
    if re.search(r'slut|whore|hooker|pimp|porn',name,re.I):return None
    if name.startswith('Hero '):return None
    return re.sub(r'^((Generic|Weak|Average|Bad|Tough|Strong|Agile|Clever|Grand|Master|Combat|Big Gun|Gun|Melee)\s+)+','',re.sub(r'\s*\((Fem|M)ale\)$','',name)) or None
@lru_cache(None)
@lru_cache(None)
def described(campaign,script):
    """What the game calls somebody who has no proper name, as in: You see a scholar."""
    for text in messages(campaign,f'dialog\\{script}.msg').values():
        m=re.match(r'You see (?:an?|one of the|the) ([\w -]{3,40})[.,!]',text)
        if m:return m[1].strip().title()
    return ''
def kinds(campaign,file):return {k//100:v for k,v in messages(campaign,f'game\\{file}.msg').items() if k%100==0}
if __name__=='__main__':
    from .target import EXPORT
    for c in ('fallout-1','fallout-2'):
        for f in sorted((EXPORT/c/'maps').glob('*.json')):
            j=json.loads(f.read_text('utf8'));rows=[o for o in j.get('objects',[]) if o['type']==1]
            if not rows:continue
            run=scripts(c,f.stem.rsplit('-',1)[0]);names=[called(c,run.get(o['script'],'')) or '-' for o in rows]
            print(c[-1],f.stem,len(rows),'scripted',sum(o['script'] in run for o in rows),', '.join(sorted({n for n in names if n!='-'})))
