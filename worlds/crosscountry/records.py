"""Read the local TTW winners and write FNV plugin records. Never change a master."""
from __future__ import annotations
import math
import mmap
import os
import struct
import zlib
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from .. import home
from worlds.names import MAKER, ROAD, ROAD_PLUGIN
from worlds.plugin_records import records, fields, body

DATA = Path(os.environ.get('FC_ROAD_BUILD') or home.BUILT / 'the-long-haul/Data')       # build elsewhere first while somebody plays this one
OUT = home.OUT
WORK = Path(os.environ.get('FC_ROAD_WORK') or home.WORK / 'the-long-haul')               # two builds at once need a desk each
MO = home.place('organizer')
PROFILE = 'FC Private Playtest'
GAME = home.new_vegas() / 'Data'
ESP = ROAD_PLUGIN
MASTERS = ('FalloutNV.esm','DeadMoney.esm','HonestHearts.esm','OldWorldBlues.esm',
           'LonesomeRoad.esm','GunRunnersArsenal.esm','Fallout3.esm','Anchorage.esm',
           'ThePitt.esm','BrokenSteel.esm','PointLookout.esm','Zeta.esm',
           'CaravanPack.esm','ClassicPack.esm','MercenaryPack.esm','TribalPack.esm',
           'TaleOfTwoWastelands.esm','YUPTTW.esm')
SELF = len(MASTERS) << 24
DC = MASTERS.index('Fallout3.esm') << 24
NV = 0xda726
CAPITAL = DC | 0x07ea1f
# The flag "needs water adjustment" of a land. Without it the game measures the ground from the middle of each square's own
# heights, and cuts away the water of every square whose bed is not flat or whose sea lies below zero.
OVER_ITS_BED = b'\x80'
P = struct.pack
U = struct.unpack
def u(i): return P('<I',i)
def ui(b): return int.from_bytes(b,'little')
def text(b): return b.rstrip(b'\0').decode('cp1252',errors='replace')
def sub(tag,data):
    if isinstance(data,str): data=data.encode('cp1252')+b'\0'
    if isinstance(data,int): data=u(data)
    assert len(data)<65536
    return P('<4sH',tag.encode(),len(data))+data
def rec(tag,fid,data,flags=0,*,compress=False):
    if compress:
        data=u(len(data))+zlib.compress(data,2)
        flags|=0x40000
    return P('<4sIIIIHH',tag.encode(),len(data),flags,fid,0,15,0)+data
def group(label,kind,data):
    if isinstance(label,int):label=u(label)
    if isinstance(label,str):label=label.encode()
    return P('<4sI4sI8x',b'GRUP',len(data)+24,label,kind)+data
def glob(name,i,value=0,kind='s'):
    return rec('GLOB',i,sub('EDID',name)+sub('FNAM',kind.encode())+sub('FLTV',P('<f',value)))
def ref(i,base,xyz,yaw=0,*,name='',persist=False,extra=b'',scale=1,flags=0,kind='REFR',pitch=0,roll=0):
    payload=sub('EDID',name) if name else b''
    payload+=sub('NAME',base)+extra
    if scale!=1:payload+=sub('XSCL',P('<f',scale))
    payload+=sub('DATA',P('<6f',*xyz,*map(math.radians,(pitch,roll,yaw))))
    return rec(kind,i,payload,flags|(0x400 if persist else 0))
def marker(i,label,xyz,icon=3,visible=True,parent=b'',name=''):
    return ref(i,0x10,xyz,persist=True,name=name,extra=parent+sub('XMRK',b'')+sub('FNAM',bytes([1 if visible else 0]))+
               sub('FULL',label)+sub('TNAM',P('<H',icon)))
def portal(i,dest,yaw=0):
    return sub('XTEL',P('<I6fI',i,*dest,0,0,math.radians(yaw),0))
def children(i,kind,contents):
    return group(i,6,group(i,kind,contents))
def plugin(data,next_id,*,description=f'{MAKER} | {ROAD}: eight crossings between the Mojave and the Capital',masters=MASTERS):
    def count(start,end):
        total=0
        while start<end:
            tag,n=struct.unpack_from('<4sI',data,start)
            total+=1
            if tag==b'GRUP':
                assert n>=24
                total+=count(start+24,start+n)
                start+=n
            else:start+=24+n
        assert start==end
        return total
    header=sub('HEDR',P('<fII',1.34,count(0,len(data)),next_id))
    header+=sub('CNAM',MAKER)+sub('SNAM',description)
    for m in masters:header+=sub('MAST',m)+sub('DATA',bytes(8))
    return rec('TES4',0,header)+data

@dataclass(frozen=True)
class Source:
    name:str
    path:Path
    maps:tuple
    def remap(self,fid):
        if fid<0x800:return fid
        index=fid>>24
        if index>=len(self.maps):raise ValueError((self.name,hex(fid)))
        return self.maps[index]|(fid&0xffffff)
    def form(self,b):return self.remap(ui(b))
    def scan(self,tops=()):
        with self.path.open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as blob:
            for tag,fid,flags,pos,n,path in records(blob,tops=tops):
                if n<0 or pos+n>len(blob): raise ValueError('Invalid record')
                yield tag,self.remap(fid),flags,path,blob,pos,n
    def named(self,tag):
        for typ,i,fl,path,data,pos,n in self.scan((tag,)):
            if typ!=tag or fl&0x20:continue
            raw=list(fields(body(data,fl,pos,n)))
            yield i,raw
def sources(mo=MO,profile=PROFILE,game=GAME):
    p=mo/'profiles'/profile
    order=[s.strip().lstrip('*') for s in (p/'plugins.txt').read_text(encoding='utf-8-sig').splitlines()
           if s.strip() and not s.lstrip().startswith('#')]
    if [n.lower() for n in order[:len(MASTERS)]]!=[n.lower() for n in MASTERS]:
        raise ValueError('Expected the TTW masters and YUPTTW in load order')
    roots=[mo/'overwrite']+[mo/'mods'/l[1:] for l in (p/'modlist.txt').read_text(encoding='utf-8-sig').splitlines()
                           if l.startswith('+')]+[game]
    prefix={n.lower():i<<24 for i,n in enumerate(MASTERS)}
    for name in MASTERS:
        path=next((d/name for d in roots if (d/name).is_file()),None)
        if not path:raise FileNotFoundError(name)
        with path.open('rb') as f:
            h=f.read(24)
            if h[:4]!=b'TES4':raise ValueError(name)
            ms=[text(v) for k,v in fields(f.read(ui(h[4:8]))) if k==b'MAST']
        yield Source(name,path,tuple(prefix[m.lower()] for m in ms+[name]))

def index_objects(files,types):
    index={}
    for src in files:
        for tag,i,fl,path,m,p,n in src.scan(types):
            if tag not in types:continue
            if fl&0x20:
                index.pop(i,None)
                continue
            d=dict(fields(body(m,fl,p,n)))
            index[i]=(tag.decode(),text(d.get(b'EDID',b'')),text(d.get(b'MODL',b'')),
                      U('<6h',d[b'OBND']) if len(d.get(b'OBND',b''))==12 else None,src.name)
    return index

if __name__=='__main__':
    import json
    types=tuple(t.encode() for t in 'LTEX STAT DOOR ACTI MSTT FURN CONT LIGH NPC_ CREA VTYP CLMT WTHR IDLM PACK MISC WEAP AMMO KEYM ALCH FACT SOUN IMGS DIAL QUST'.split())
    WORK.mkdir(parents=True,exist_ok=True)
    idx=index_objects(sources(),types)
    (WORK/'palette.json').write_text(json.dumps(idx))
    print(len(idx),'winning definitions in the isolated TTW profile')
