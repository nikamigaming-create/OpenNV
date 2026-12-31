"""Read a finished add-on back: python -m worlds.classic.check fallout-1"""
import json
import re
import sys
from collections import Counter,defaultdict
from ..names import ROAD,ROAD_PLUGIN
from ..cinematic.crossing_assets import BSA
from ..crosscountry.records import records,fields,body,text,ui
from .build import payload
from .target import EXPORT,MASTERS,OWN as SELF,archives,sources

GREETING=(b'DIAL',0xc8)
SHARED=(b'TES4',b'WRLD',b'CELL',b'NAVI')                        # what every plugin with a map of its own repeats
POINTS=(b'NAME',b'SCRI',b'SCRO',b'XESP',b'BTXT',b'ATXT',b'CNTO',b'SNAM',b'RNAM',b'PNAM',b'HNAM',b'ENAM')
PEOPLE=(b'NPC_',b'CREA',b'CONT')                                # elsewhere the last five hold other things than forms
PICTURE=re.compile(rb'textures[\\/][\x20-\x7e]+?\.dds',re.I)

def pointed(tag,row):
    """The forms one record leans on."""
    for k,v in row:
        if k in POINTS[:6] and tag!=b'WRLD' or k in POINTS[6:] and tag in PEOPLE and len(v)>=4:
            if k!=b'SNAM' or tag!=b'CONT':yield ui(v[:4])

def standing():
    """Every form of the masters that a world could lean on."""
    found=set()
    for source in sources():
        for tag,i,*_ in source.scan(TOPS):
            found.add(i)
    return found
TOPS=tuple(t.encode() for t in 'GLOB CLAS FACT HDPT HAIR EYES RACE SOUN LTEX ENCH SPEL ACTI TACT TERM ARMO BOOK CONT DOOR INGR LIGH MISC STAT SCOL MSTT PWAT GRAS TREE FURN WEAP AMMO NPC_ CREA LVLC LVLN KEYM ALCH IDLM NOTE PROJ LVLI PACK CSTY IMOD CHIP CMNY CCRD VTYP SCPT TXST BPTD'.split())

def pictures(files):
    """Textures our own models ask for that nothing provides."""
    held={str(r).lower().replace('\\','/') for r in files}
    want=defaultdict(set)
    for r,p in files.items():
        if r.suffix=='.nif' and r.parts[1].lower()=='fcworlds':
            for name in PICTURE.findall(p.read_bytes()):want[name.decode('cp1252').lower().replace('\\','/')].add(r.name)
    for path in archives():
        if set(want)<=held:break
        held|=set(BSA(path).index)
    return sorted(n for n in want if n not in held)

def unknown(files,known,key):
    """Names of ours that a script calls and no plugin holds."""
    miss=set()
    for r,p in files.items():
        if r.suffix!='.txt':continue
        said=re.sub(r'"[^"]*"','',p.read_text('cp1252'))
        miss|={w for w in re.findall(r'\b[A-Za-z]\w+',said) if w[:3]!='fcW' and w.lower().startswith((key,'fcw')) and w.lower() not in known}
    return miss

def left_out(campaign):
    """Keep the export's geometry omissions visible in the add-on check."""
    pages = sorted((EXPORT / campaign / 'maps').glob('*.json'))
    if not pages:
        raise FileNotFoundError(f'No exported maps to check for {campaign}')
    return [(page.stem, piece) for page in pages
            for piece in json.loads(page.read_text(encoding='utf8')).get('left_out', ())]

def check(campaign):
    esp,files=payload(campaign,True)
    raw=next(p for r,p in files.items() if r.name==esp).read_bytes()
    seen=set();names={};want=set();count=Counter();bad=[]
    meshes={str(r).lower().replace('/','\\') for r in files}
    for t,i,fl,p,n,path in records(raw):
        if i in seen:bad.append(('twice',hex(i)))
        seen.add(i);count[t.decode()]+=1
        # Greetings are added to the shared list, as every plugin does.
        if i<SELF and t not in SHARED and (t,i)!=GREETING:bad.append(('changes another plugin',t,hex(i)))
        row=list(fields(body(raw,fl,p,n)))
        want|=set(pointed(t,row))
        for k,v in row:
            if k==b'MAST':continue
            if k==b'EDID' and i>=SELF:
                name=text(v).lower()
                if name in names:bad.append(('name twice',name))
                names[name]=i
            if k==b'MODL' and i>=SELF and text(v).lower().startswith('fcworlds') and 'meshes\\'+text(v).lower() not in meshes:bad.append(('no mesh',text(v)))
        if t in (b'REFR',b'ACHR',b'ACRE') and (path[-1][0]==8)!=bool(fl&0x400):bad.append(('persistence',hex(i)))
    masters=tuple(text(v) for t,i,fl,p,n,_ in records(raw) if t==b'TES4' for k,v in fields(body(raw,fl,p,n)) if k==b'MAST')
    if masters!=MASTERS:bad.append(('other masters',masters))
    base=standing()
    lost=[hex(i) for i in sorted(want) if i and i not in seen and i not in base and i>=0x800]
    print(esp,dict(count),'bytes',len(raw));print('dangling',lost[:9],len(lost));print('faults',bad[:9],len(bad))
    # Every name the scripts call must exist here. Nothing may lean on The Long Haul.
    key='fcf1' if campaign=='fallout-1' else 'fcf2'
    miss=unknown(files,set(names),key)|{r.name+' calls '+ROAD for r,p in files.items() if r.suffix=='.txt' and ROAD_PLUGIN[:-4] in p.read_text('cp1252')}
    print('names not found',sorted(miss)[:9])
    bare=pictures(files)
    print('pictures not found',bare[:9],len(bare))
    out = left_out(campaign)
    print('pieces of the old maps left out', out[:9], len(out))
    return not(lost or bad or miss or bare or out)

if __name__=='__main__':sys.exit(0 if check(sys.argv[1]) else 1)
