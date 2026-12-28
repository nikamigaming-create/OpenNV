"""Comparable exterior samples from the locally installed TTW masters.

Count the winning records in equal horizontal circles. This measures
authored opportunities. Visibility and access still require a playthrough.
Do not export any record bodies, strings, meshes or geometry.
"""
from collections import Counter
from dataclasses import dataclass
import math
import struct
from .records import Source,MASTERS,ESP,DATA,NV,CAPITAL,sources,ui,fields,body
from .atlas import REGIONS

@dataclass(frozen=True)
class Site:
    name:str
    world:int
    x:int
    y:int

REFS=(
    Site('Goodsprings',NV,-70992,2560),
    Site('Novac',NV,22205,-32624),
    Site('Springvale',CAPITAL,-7218,-13203),
    Site('Zion Ranger Station',0x0200683b,-6496,11077),
    Site('High Road interchange',0x04002f73,14013,4193),
    Site('Junction 7',0x04002f73,20058,-4507),
    Site('Homestead Motel',0x0a000802,-3597,4425),
    Site('Pilgrim’s Landing',0x0a000802,-1881,-2809),
)
OURS=tuple(Site(r.town,r.world,r.lane,r.town_y) for r in REGIONS)
ENDS=tuple(Site(r.end,r.world,r.end_x,r.town_y) for r in REGIONS)
ITEMS='WEAP MISC AMMO ALCH ARMO BOOK KEYM NOTE'.split()
TAGS=tuple(i.encode() for i in (*ITEMS,*'STAT MSTT SCOL TREE FURN ACTI TACT CONT TERM DOOR NPC_ CREA LVLC LIGH SOUN FLOR'.split()))
def count(sites=REFS+OURS+ENDS,radius=3500):
    by_world={}
    for a in sites:by_world.setdefault(a.world,[]).append(a)
    kinds={}
    physical=set()
    picked={}
    overrides=[Source(ESP,DATA/ESP,tuple(i<<24 for i in range(len(MASTERS)+1)))]
    for src in [*sources(),*overrides]:
        for tag,i,flags,path,m,p,n in src.scan(TAGS+(b'WRLD',)):
            if tag in TAGS:
                if flags&32:kinds.pop(i,None)
                else:kinds[i]=tag.decode()
                if tag in (b'ACTI',b'TACT',b'TERM',b'CONT',b'FURN',b'FLOR'):
                    # ACTI also covers trigger volumes, invisible script
                    # markers and the glass in every lit craftsman window.
                    d=dict(fields(body(m,flags,p,n)))
                    physical.discard(i)
                    if d.get(b'MODL',b'').strip(b'\0 ') and d.get(b'FULL',b'').strip(b'\0 '):
                        physical.add(i)
                continue
            if tag not in (b'REFR',b'ACHR',b'ACRE'):continue
            picked.pop(i,None)
            if flags&0x20:continue
            w=next((src.form(k) for kind,k in path if kind==1),0)
            if w not in by_world:continue
            # DATA is the final 24-byte position for most placed references.
            raw=None
            if not flags&0x40000 and m[p+n-30:p+n-24]==b'DATA\x18\x00':
                x,y=struct.unpack_from('<ff',m,p+n-24)
            else:
                raw=dict(fields(body(m,flags,p,n)))
                if len(raw.get(b'DATA',b''))<24:continue
                x,y=struct.unpack_from('<ff',raw[b'DATA'])
            nearby=[a for a in by_world[w] if math.hypot(x-a.x,y-a.y)<=radius]
            if not nearby:continue
            raw=raw or dict(fields(body(m,flags,p,n)))
            if len(raw.get(b'NAME',b''))!=4:continue
            base=src.form(raw[b'NAME'])
            picked[i]=(nearby,tag,base,b'XTEL' in raw,bool(flags&0x800),b'XESP' in raw)
    out={a.name:Counter() for a in sites}
    common={}
    for nearby,tag,base,portal,disabled,conditional in picked.values():
        kind=kinds.get(base)
        if not kind:continue
        for site in nearby:
            c=out[site.name]
            if disabled:
                c['conditional']+=1
                continue
            if conditional:c['parented']+=1
            if tag==b'ACHR' or tag==b'ACRE':c['actors']+=1
            elif portal:c['linked']+=1
            elif kind in ITEMS:c['loose']+=1
            elif base in physical:c['uses']+=1
            elif kind in ('STAT','MSTT','SCOL','TREE'):
                c['scenery']+=1
                common.setdefault(site.name,set()).add(base)
            elif kind in ('SOUN','LIGH'):c['ambience']+=1
            c[kind]+=1
    for name,c in out.items():c['models']=len(common.get(name,()))
    return out

if __name__=='__main__':
    keys='scenery models linked actors uses CONT FURN loose ambience'.split()
    print('3500 game units from the surveyed centers, disabled references excluded')
    print('Location'.ljust(26),' '.join(k.rjust(7) for k in keys))
    for name,c in count().items():
        print(name.ljust(26),' '.join(str(c[k]).rjust(7) for k in keys))
