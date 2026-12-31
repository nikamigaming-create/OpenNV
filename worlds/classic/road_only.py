"""Puts a newly made road into a land that is already built: python -m worlds.classic.road_only fallout-1

The land itself takes the better part of an hour. The road beside it is made in a minute and lies in the same plugin.
"""
import math,struct,sys
from collections import defaultdict
from ..crosscountry.records import P,group
from . import california,gates
from .build import WORLD,BOOKS,GATES,NEW,SELF,SOUTH,CELL,described,distant,draw,ground,join,plugin,worldspace
from .source import Land
from .target import BUILT
from ..names import mod

def pieces(raw):
    """The plugin's header, then every record and group of the top level inside its worlds."""
    at=24+struct.unpack_from('<I',raw,4)[0]
    while at<len(raw):
        size=struct.unpack_from('<I',raw,at+4)[0];yield raw[at:at+4],raw[at+8:at+12],at,at+size;at+=size

def swap(raw,world,new):
    """The same worlds, with one of them exchanged."""
    out=b''
    for kind,label,a,b in pieces(raw):
        if label!=b'WRLD':out+=raw[a:b];continue
        inside,at=b'',a+24
        while at<b:
            tag,size=raw[at:at+4],struct.unpack_from('<I',raw,at+4)[0];end=at+size+(0 if tag==b'GRUP' else 24);ours=struct.unpack_from('<I',raw,at+(8 if tag==b'GRUP' else 12))[0]==world
            if not ours:inside+=raw[at:end]
            elif tag==b'WRLD':inside+=new
            at=end
        out+=group('WRLD',0,inside)
    return out

def renew(raw,extra):
    """A world's group with these references among the ones it always keeps. One that is there already gives way."""
    size,kind=struct.unpack_from('<I',raw,4)[0],struct.unpack_from('<I',raw,12)[0];ids={struct.unpack_from('<I',extra,at+12)[0] for at in starts(extra)}
    inside,done,at=b'',False,24
    while at<size:
        end=at+struct.unpack_from('<I',raw,at+4)[0]+(0 if raw[at:at+4]==b'GRUP' else 24);part=raw[at:end];at=end
        if part[:4]==b'GRUP' and kind!=8 and not done:part,done=renew(part,extra)
        elif kind==8 and struct.unpack_from('<I',part,12)[0] in ids:continue
        inside+=part
    if kind==8:inside+=extra;done=True
    return raw[:4]+struct.pack('<I',len(inside)+24)+raw[8:24]+inside,done

def starts(records):
    at=0
    while at<len(records):yield at;at+=24+struct.unpack_from('<I',records,at+4)[0]

def dressed(raw,world,extra):
    """The plugin with these references in the world of the old land."""
    for kind,label,a,b in pieces(raw):
        if label!=b'WRLD':continue
        at=a+24
        while at<b:
            size=struct.unpack_from('<I',raw,at+4)[0];end=at+size+(0 if raw[at:at+4]==b'GRUP' else 24)
            if raw[at:at+4]==b'GRUP' and struct.unpack_from('<I',raw,at+8)[0]==world:
                made,done=renew(raw[at:end],extra)
                if not done:raise SystemExit('the land keeps no references')
                return raw[:a+4]+struct.pack('<I',b-a+len(made)-(end-at))+raw[a+8:at]+made+raw[end:]
            at=end
    raise SystemExit('the land is not in this plugin')

def main(campaign):
    esp,key,title,_=BOOKS[campaign];data=BUILT/mod({'fallout-1':SOUTH,'fallout-2':NEW}[campaign]);raw=(data/esp).read_bytes()
    land=Land(campaign);entry=join(land,GATES[campaign])[[0,6]];g=ground(land,key);road=california.Road(campaign);strip=california.Strip(road);ways=gates.spots(road,land,g,strip,entry)
    valley=california.build(road,strip,SELF|0x210000);held=gates.records(road,ways,SELF,strip,g)[-1];side=defaultdict(bytearray)
    for x,y,one in valley.loose:side[(math.floor(x/CELL),math.floor(y/CELL))]+=one
    mark=gates.landmark(road,SELF|0xb39,ways[3],g)
    if valley.missing:raise SystemExit(f'not in this load order: {sorted(valley.missing)}')
    new=worldspace(road.world,road.title,strip,SELF|0x200000,SELF|0x201000,valley.fixed+held[road.world],side)
    next_id=struct.unpack_from('<I',raw,24+6+8)[0];made=plugin(swap(dressed(raw,WORLD,mark) if mark else raw,SELF|0x200000,new),max(next_id,(valley.next&0xffffff)+1),described(title))
    part=(data/esp).with_suffix('.part');part.write_bytes(made);part.replace(data/esp)
    draw(strip,road.world,road.title,data);distant(strip,data,((4,24,12),(8,32,16),(16,32,32)));print(f'{esp}: {road.title} is new, {len(made)/1e6:.1f} MB')

if __name__=='__main__':main(sys.argv[1])
