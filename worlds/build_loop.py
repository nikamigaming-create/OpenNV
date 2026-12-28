"""Build the Sandy Valley exterior and paired gates from the installed MO2 profile."""
import argparse
import math
import mmap
import struct
from collections import defaultdict
from pathlib import Path

from plugin_records import body, fields, records
from highway import HALF_LENGTH, centerline, layout

P = struct.pack
SELF = 0x01000000
MOJAVE, MOJAVE_CELL = 0xDA726, 0x846EA
VALLEY, VALLEY_CELL = SELF + 0x800, SELF + 0x801
DOOR, MARKER = 0x3A16E, 0x34
SIGN_STAT, SIGN_REF = SELF+0x803, SELF+0x5310
SIGN_PATH = r'shatteredamerica\freight_lane_sign.nif'
# Faces south towards northbound traffic, ahead of the turn into the freight frontage.
SIGN_XY = (890, -8040)
# Trigger center, outward compass heading, arrival on the road facing away.
GATES = (
    ("West Pass", (-68400, 23184, 8992), 0, (-68400, 22400, 9120)),
    ("Jean Freight", (-60120, -13544, 7000), 120, (-60800, -13152, 7064)),
    ("Sandy North", (0, HALF_LENGTH, 48), 0, (0, HALF_LENGTH-896, 48)),
    ("Sandy South", (0, -HALF_LENGTH+1024, 48), 180, (0, -HALF_LENGTH+1920, 48)),
)

def sub(tag, data):
    return tag.encode() + P('<H', len(data)) + data

def rec(tag, fid, data, flags=0):
    return tag.encode() + P('<IIIIHH', len(data), flags, fid, 0, 15, 0) + data

def group(label, kind, data):
    if isinstance(label, int):
        label = P('<I', label)
    return b'GRUP' + P('<I', 24+len(data)) + label + P('<IHHHH', kind, 0, 0, 0, 0) + data

def string(tag, value):
    return sub(tag, value.encode('ascii') + b'\0')

def winners(mo2, profile, game_data):
    folder = mo2 / 'profiles' / profile
    roots = [mo2 / 'overwrite']
    roots += [mo2 / 'mods' / line[1:] for line in
              (folder/'modlist.txt').read_text(encoding='utf-8-sig').splitlines() if line.startswith('+')]
    roots.append(game_data)
    parents = {}
    for line in (folder/'plugins.txt').read_text(encoding='utf-8-sig').splitlines():
        name = line.strip().lstrip('*')
        if not name or name.startswith('#') or name == 'The Long Hauls.esp':
            continue
        plugin = next(root/name for root in roots if (root/name).is_file())
        with plugin.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
            for tag, fid, flags, pos, size, path in records(data, tops=(b'WRLD',)):
                if (tag, fid) not in ((b'WRLD', MOJAVE), (b'CELL', MOJAVE_CELL)):
                    continue
                raw = body(data, flags, pos, size)
                # World OFST is an offset table private to the source file.
                raw = b''.join(sub(k.decode(),v) for k,v in fields(raw) if k != b'OFST')
                for k,v in fields(raw):
                    if k in (b'CNAM', b'NAM2', b'NAM3', b'INAM', b'XCAS', b'LTMP', b'WNAM', b'XEZN'):
                        if int.from_bytes(v, 'little') >> 24:
                            raise ValueError(f'{name} has an unmapped {k!r} master reference')
                parents[fid] = rec(tag.decode(), fid, raw, flags & ~0x40000)
                print(f'{name}: {tag.decode()} {fid:08X}')
    return parents[MOJAVE], parents[MOJAVE_CELL]

def elevation(x,y):
    # Shared global lattice makes both heights and normals continuous across cell edges.
    apron = 7000 * min(1,max(0,(13500-abs(y))/4000))
    apron = max(apron,5600*min(1,max(0,(6600-abs(y-51200))/1600)))
    side = max(0, abs(x-centerline(y))-max(750,apron))
    return round((min(2200,side*.32) * (.82+.18*math.cos(y/1700)) +
                  max(0, abs(y)-HALF_LENGTH-800)*.12) / 8)

def terrain(cx,cy):
    heights, normals = bytearray(),bytearray()
    for j in range(33):
        for i in range(33):
            x,y = 4096*cx+128*i,4096*cy+128*j
            h = elevation(x,y)
            prev = elevation(x-128,y) if i else elevation(x,y-128) if j else h
            heights += P('b',h-prev)
            nx = (elevation(x-128,y)-elevation(x+128,y))/32
            ny = (elevation(x,y-128)-elevation(x,y+128))/32
            n = math.sqrt(nx*nx+ny*ny+1)
            normals += P('3b',round(127*nx/n),round(127*ny/n),round(127/n))
    raw = sub('DATA',P('<I',7)) + sub('VNML',normals)
    raw += sub('VHGT',P('<f',elevation(4096*cx,4096*cy))+heights+bytes(3))
    # Native landscape texture layers give the gravel surface continuous wheel collision.
    for q in range(4):
        raw += sub('BTXT',P('<IBBH',0x2FAE4,q,0,0))
        paint = bytearray()
        for j in range(17):
            for i in range(17):
                x = cx*4096 + (16*(q%2)+i)*128
                y = cy*4096 + (16*(q//2)+j)*128
                strength = min(1,max(0,(450-abs(x-centerline(y)))/180))
                if strength:
                    paint += P('<HHf',j*17+i,0,strength)
        if paint:
            raw += sub('ATXT',P('<IBBH',0x20524,q,0,0)) + sub('VTXT',paint)
    return raw

def reference(fid, base, xyz, degrees=0, extra=b'', persistent=False, editor=''):
    data = string('EDID',editor) if editor else b''
    data += sub('NAME',P('<I',base)) + extra
    data += sub('DATA',P('<6f',*xyz,0,0,math.radians(degrees)))
    return rec('REFR',fid,data,0x400 if persistent else 0)

def gate_refs(indices):
    result = bytearray()
    for i in indices:
        name,pos,angle,arrival = GATES[i]
        stem = 'FCWastes'+name.replace(' ','')
        other = i^2
        _,_,other_angle,other_arrival = GATES[other]
        dest = P('<I6fI',SELF+0x810+other,*other_arrival,0,0,math.radians((other_angle+180)%360),0)
        # The hand-operated fence is on the shoulder. Keep the vehicle lane clear.
        a = math.radians(angle)
        shoulder = (pos[0]+1400*math.cos(a),pos[1]-1400*math.sin(a),pos[2])
        result += reference(SELF+0x810+i, DOOR, shoulder, angle, sub('XTEL',dest),True,stem+'Door')
        result += reference(SELF+0x820+i, MARKER,pos,angle,persistent=True,editor=stem+'Sensor')
        result += reference(SELF+0x830+i, MARKER,arrival,(angle+180)%360,persistent=True,editor=stem+'Arrival')
    return result

def children(fid,kind,contents):
    return group(fid,6,group(fid,kind,contents))

def motor_court(master):
    """Fit a local stock motel-room kit to a new door, including its bed and navmesh."""
    room,inside,outside,nav = (SELF+n for n in (0x4100,0x4101,0x4102,0x4103))
    worker,worker_ref = SELF+0x4104,SELF+0x4105
    source_cell = 0xCD3DF
    door_in,door_out,building = 0xCD476,0xCD4B0,0x864EA
    refs = {}
    types = {}
    with master.open('rb') as stream, mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ) as data:
        for tag,fid,flags,pos,size,path in records(data):
            types[fid] = tag
            if fid in (source_cell,door_in,door_out,building,0x104F02) or (6,P('<I',source_cell)) in path:
                refs[fid] = list(fields(body(data,flags,pos,size)))
    # Project the native facade's original door and exit marker into the
    # new facade transform; both use GECK's clockwise yaw in radians.
    bx,by,bz,_,_,old_angle = struct.unpack('<6f',dict(refs[building])[b'DATA'])
    angle = math.pi-old_angle
    def project(pose):
        x,y,z,rx,ry,rz=pose
        dx,dy=x-bx,y-by
        return (5500+dx*math.cos(angle)+dy*math.sin(angle),
                3700-dx*math.sin(angle)+dy*math.cos(angle),z-bz,rx,ry,rz+angle)
    def teleport(target,pose):
        return sub('XTEL',P('<I6fI',target,*pose,0))
    inner,outer=dict(refs[door_in]),dict(refs[door_out])
    xyz=project(struct.unpack('<6f',outer[b'DATA']))
    ext_door=reference(outside,int.from_bytes(outer[b'NAME'],'little'),xyz[:3],math.degrees(xyz[5]),
                       teleport(inside,struct.unpack_from('<6f',outer[b'XTEL'],4)),True,'FCWastesMotorCourtDoor')
    xyz=struct.unpack('<6f',inner[b'DATA'])
    exit_pose=project(struct.unpack_from('<6f',inner[b'XTEL'],4))
    inner_door=reference(inside,int.from_bytes(inner[b'NAME'],'little'),xyz[:3],math.degrees(xyz[5]),
                         teleport(outside,exit_pose)+sub('XNDP',P('<I',nav)+inner[b'XNDP'][4:]),True,'FCWastesMotorCourtExit')
    raw=string('EDID','FCWastesMotorCourt')+string('FULL','Sandy Valley Motor Court')
    raw+=b''.join(sub(k.decode(),v) for k,v in refs[source_cell] if k in
                  (b'DATA',b'XCLL',b'LTMP',b'LNAM',b'XCLW',b'XNAM',b'XCMO',b'XCAS'))
    furniture=bytearray()
    for number,(fid,item) in enumerate(sorted(refs.items())):
        d=dict(item)
        if types[fid]==b'NAVM':
            mesh=b''.join(sub(k.decode(),P('<I',room)+v[4:] if k==b'DATA' else
                             P('<I',inside)+v[4:] if k==b'NVDP' else v) for k,v in item)
            furniture+=rec('NAVM',nav,mesh)
        if types[fid]!=b'REFR' or fid in (door_in,door_out,building):
            continue
        base=int.from_bytes(d[b'NAME'],'little')
        if types.get(base) not in (b'STAT',b'FURN',b'LIGH',b'CONT',b'MSTT') or base<256:
            continue
        data=b''.join(sub(k.decode(),v) for k,v in item if k in (b'NAME',b'XEMI',b'XSCL',b'XRDS',b'DATA'))
        furniture+=rec('REFR',SELF+0x4200+number,data)
    # Use a local sandbox package in place of the Goodsprings resident's town schedules.
    npc=bytearray()
    for k,v in refs[0x104F02]:
        if k in (b'SNAM',b'SCRI',b'PKID'): continue
        if k==b'CNAM': npc+=sub('PKID',P('<I',0x18E6A))
        if k==b'EDID': v=b'FCWastesNightClerk\0'
        if k==b'FULL': v=b'Night Clerk\0'
        npc+=sub(k.decode(),v)
    entry=struct.unpack_from('<6f',outer[b'XTEL'],4)
    clerk=rec('ACHR',worker_ref,sub('NAME',P('<I',worker))+sub('DATA',P('<6f',entry[0]+64,entry[1]+80,*entry[2:])),0x400)
    inner_group=group(room,6,group(room,8,inner_door+clerk)+group(room,9,furniture))
    cell=group(b'CELL',0,group((room&0xFFFFFF)%10,2,group(((room&0xFFFFFF)//10)%10,3,rec('CELL',room,raw)+inner_group)))
    return rec('NPC_',worker,npc),cell[24:],ext_door

def intake_vault(master):
    """Reuse the owned game's unconnected Vault 74 tutorial kit and local walk mesh."""
    cell_id, outside, inside, nav, keeper, keeper_ref = (SELF+n for n in range(0x5001,0x5007))
    temp=bytearray()
    source=0x15405F
    tags={}
    structs={}
    with master.open('rb') as stream, mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ) as data:
        for t,i,fl,pos,n,path in records(data):
            tags[i]=t
            if i in (source,0x104F05) or (6,P('<I',source)) in path:
                structs[i]=list(fields(body(data,fl,pos,n)))
    room=string('EDID','FCWastesIntakeVault')+string('FULL','Cistern Wells Vault Intake')
    room+=b''.join(sub(k.decode(),v) for k,v in structs[source] if k in
                   (b'DATA',b'XCLL',b'LTMP',b'LNAM',b'XCLW',b'XCMO',b'XCAS'))
    npc=bytearray()
    for k,v in structs[0x104F05]:
        if k in (b'SNAM',b'SCRI',b'PKID'): continue
        if k==b'CNAM': npc+=sub('PKID',P('<I',0x18E6A))
        if k==b'EDID': v=b'FCWastesPumpKeeper\0'
        if k==b'FULL': v=b'Pump Keeper\0'
        npc+=sub(k.decode(),v)
    for seq,(i,item) in enumerate(sorted(structs.items())):
        d=dict(item)
        if tags[i]==b'NAVM':
            assert not d.get(b'NVEX') and not d.get(b'NVDP')
            temp+=rec('NAVM',nav,b''.join(sub(k.decode(),P('<I',cell_id)+v[4:] if k==b'DATA' else v) for k,v in item))
        if tags[i]!=b'REFR' or i==0x154086: continue
        base=int.from_bytes(d[b'NAME'],'little')
        if base<256 or tags.get(base) not in (b'STAT',b'DOOR',b'FURN',b'LIGH',b'MSTT',b'CONT'):continue
        if any(k in d for k in (b'XPRM',b'XRMR',b'XESP',b'XTEL',b'XPOD',b'XLRM')):continue
        # A plain vault gear door avoids inheriting a numbered vault identity.
        if i==0x15407A: d[b'NAME']=P('<I',0x41E9)
        temp+=rec('REFR',SELF+0x5100+seq,b''.join(sub(k.decode(),d[k]) for k in (b'NAME',b'XEMI',b'XSCL',b'XRDS',b'DATA') if k in d))
    pos=(-3720,51200,5)
    mark=(5312,2992,7872,0,0,1.5*math.pi)
    ext=reference(outside,0x1591D3,pos,0,sub('XTEL',P('<I6fI',inside,*mark,0)),True,'FCWastesIntakeHatch')
    d=dict(structs[0x154086])
    exit_ref=rec('REFR',inside,string('EDID','FCWastesIntakeExit')+sub('NAME',d[b'NAME'])+
                 sub('XTEL',P('<I6fI',outside,-3540,51200,12,0,0,math.pi/2,0))+sub('DATA',d[b'DATA']),0x400)
    attendant=rec('ACHR',keeper_ref,sub('NAME',P('<I',keeper))+sub('DATA',P('<6f',1072,2120,7552,0,0,0)),0x400)
    marker=SELF+0x5300
    for name,xyz,kind in [('Sandy Valley Freight',(800,7000,30),3),('Cistern Wells',(-750,53248,30),3),
                          ('Cistern Wells Vault Intake',pos,14)]:
        ext+=reference(marker,0x10,xyz,extra=sub('XMRK',b'')+sub('FNAM',b'\0')+string('FULL',name)+sub('TNAM',P('<H',kind)),persistent=True)
        marker+=1
    block=group((cell_id&0xFFFFFF)%10,2,group(((cell_id&0xFFFFFF)//10)%10,3,rec('CELL',cell_id,room)+
                group(cell_id,6,group(cell_id,8,exit_ref+attendant)+group(cell_id,9,temp))))
    return rec('NPC_',keeper,npc),block,ext

def build(mojave, mojave_cell, master, *, freight_sign=False):
    npc, lodge, lodge_door = motor_court(master)
    keeper,vault,hatch=intake_vault(master)
    old = mojave+group(MOJAVE,1,mojave_cell+children(MOJAVE_CELL,8,gate_refs(range(2))))
    world = string('EDID','FCWastesSandyValley')+string('FULL','Sandy Valley Freight')
    world += sub('CNAM',P('<I',0x8809B))+sub('DNAM',P('<2f',0,-4096))+sub('DATA',b'\0')
    world += sub('NAM0',P('<2f',-8192,-94208))+sub('NAM9',P('<2f',8192,94208))
    persistent = rec('CELL',VALLEY_CELL,sub('DATA',b'\0'),0x400)
    cells = persistent + children(VALLEY_CELL,8,gate_refs(range(2,4))+lodge_door+hatch)
    blocks = defaultdict(lambda:defaultdict(bytearray))
    scenery = defaultdict(bytearray)
    for number,(base,xyz,rot) in enumerate(layout()):
        px,py,pz = xyz
        # Road and interchange have a shared construction datum. The six
        # remote buildings sit on the local ground beyond the shoulder.
        height = pz+(8*elevation(px,py) if pz==0 else 0)
        scenery[math.floor(px/4096),math.floor(py/4096)] += reference(
            SELF+0x1000+number,base,(px,py,height),rot)
    if freight_sign:
        sx,sy=SIGN_XY
        assert abs(sx-centerline(sy))>=640, 'Freight sign inside the driving envelope'
        scenery[math.floor(sx/4096),math.floor(sy/4096)] += reference(
            SIGN_REF,SIGN_STAT,(sx,sy,8*elevation(sx,sy)),editor='FCWastesFreightNorthboundSign')
    for x in range(-2,2):
        for y in range(-23,23):
            if -4<=y<4:
                fid = SELF + 0x900 + ((x+2)*8+y+4)*8
            else:
                fid = SELF + 0x3000 + ((x+2)*64+y+32)*2
            land = rec('LAND',fid+1,terrain(x,y))
            land += scenery.pop((x,y),b'')
            cell = rec('CELL',fid,sub('DATA',b'\0')+sub('XCLC',P('<iiI',x,y,0)))
            blocks[(y//32,x//32)][(y//8,x//8)] += cell+children(fid,9,land)
    assert not scenery, 'Scenery outside the authored cells'
    for block,parts in sorted(blocks.items()):
        cells += group(P('<hh',*block),4,b''.join(group(P('<hh',*s),5,data) for s,data in sorted(parts.items())))
    pending = rec('GLOB',SELF+0x802,string('EDID','FCWastesSeatPending')+sub('FNAM',b's')+sub('FLTV',P('<f',0)))
    worlds = group(b'GLOB',0,pending)+group(b'NPC_',0,npc+keeper)+group(b'CELL',0,lodge+vault)+group(b'WRLD',0,old+rec('WRLD',VALLEY,world)+group(VALLEY,1,cells))
    if freight_sign:
        sign=string('EDID','FCWastesFreightLaneSign')+sub('OBND',P('<6h',-69,-7,0,69,6,120))+string('MODL',SIGN_PATH)
        worlds=group(b'STAT',0,rec('STAT',SIGN_STAT,sign))+worlds
    def count(start,end):
        total = 0
        while start < end:
            tag,n = struct.unpack_from('<4sI',worlds,start)
            total += 1
            if tag==b'GRUP':
                total += count(start+24,start+n)
                start += n
            else:
                start += 24+n
        return total
    hdr = sub('HEDR',P('<fII',1.34,count(0,len(worlds)),0x5400))
    hdr += string('CNAM','Filthy Casuals')+string('MAST','FalloutNV.esm')+sub('DATA',bytes(8))
    return rec('TES4',0,hdr)+worlds

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mo2',type=Path,default=Path('D:/TTWVR/MO2'))
    parser.add_argument('--profile',default='FC Private Arcade QA')
    parser.add_argument('--data',type=Path,default=Path('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data'))
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--freight-sign',action='store_true',help='QA only: add the original test sign; requires new NIF and DDS')
    args=parser.parse_args()
    content=build(*winners(args.mo2,args.profile,args.data),args.data/'FalloutNV.esm',freight_sign=args.freight_sign)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_bytes(content)
    print(f'{args.out}: {len(content)} bytes')
