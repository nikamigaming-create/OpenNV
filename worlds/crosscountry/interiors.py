"""Eight original rooms built from the office and industrial modular kits.

Use the same world transform as the storefront for the outside door and
the point you step back to. Entrance, nav triangle and exit share an ID pair.
"""
from collections import defaultdict
from dataclasses import dataclass
import math
from .records import *
from .atlas import REGIONS,CELL
from .places import Plan,AMBIENT

@dataclass(frozen=True)
class Room:
    name:str
    kind:str
    depth:int
    industrial:bool
    letter:str
    text:str
    contents:tuple

ROOMS=(
 Room('Dunn & Vela Electrical','pump',3,True,'The pencil under the fuse box',
      "Kit,\\n\\nYou wanted to know how old Louis gets home after sundown. Wait at the last pylon. He puts his hand on the cable and walks until he feels the nick I made with the pliers.\\n\\nIf that ceramic breaker is gone again, look behind the sandbags at Black Cable. I left you two pieces of scrap. Keep the lights on.\\n\\nDad",
      ((0x31944,2),(0x4241,8))),
 Room('Room 6 - Kingman Motor Court','motel',3,False,'Message on the mirror',
      "If the bus isn't here when you wake up, I went to Culvert Nine with the wrecker. You remember the road with the wire across the end of it.\\n\\nI paid Gus for two nights. I told him I was your brother. Don't you dare tell him what I really am. He'll double the price.\\n\\nM.",
      ((0x151a3,2),(0x15169,1))),
 Room('Albuquerque Night Office','station',4,False,'Last call on the wire',
      "02.11   Two short whistles.\\n02.12   Heard a woman out at Relay Mesa. Couldn't answer her. Contact's burned through.\\n02.19   Same two whistles. Checked the track with my lamp. Empty.\\n02.24   The woman is saying my name.\\n\\nRuth, if you're reading this, I finally figured out how far that signal carries.",
      ((0x6b53c,11),(0x1519e,1))),
 Room('Avery Cold Store','house',4,True,'Grease pencil tally',
      "Seventeen mouths. Sixteen bowls.\\n\\nOld Avery's been eating out of the pot so nobody sees him skip a meal. That weigh slip at Deadweight would put another sack of maize on his porch.\\n\\nIf the elevator road is gone, follow the wind pumps from Adrian. The farm track joins the highway at both ends.",
      ((0x151a3,1),(0x15163,1))),
 Room('Parish Sorting Room','church',3,False,'Undeliverable',
      "Dear Pearl,\\n\\nI'm writing on the back of your letter because I can't afford to send it twice. I found the axle. Please send the seal from Dead Letter and I'll get the parts on the westbound.\\n\\nNo, I don't want my old job back. You can keep the hat.\\n\\nBess",
      ((0x15167,1),(0x4240,12))),
 Room('Intake Relief Station','intake',4,True,'River watch at three',
      "Red light means stop. Two red lights means the water is above the cab. No light means find Otis Bell.\\n\\nThe new fuse was in the last load to Intake Row. We saw a fire barrel burning out there at three. Keep your motor going if you take the levee.\\n\\nGive the kid on the ferry my coat.",
      ((0x15168,2),(0x15169,1))),
 Room('Flint Mine Rescue','clinic',4,True,'Chalk marks',
      "Six hard hats. Seven lunch tins. Don't close the cage.\\n\\nJune, I took the float out of the gauge to dry it off. It's in the lamp room cabinet at Last Shift. Go by the service track from Winch Hill. If you can still hear me down here, knock twice on the pipe.\\n\\nLen",
      ((0x31944,1),(0x140a68,1),(0x15169,1))),
 Room('County Motor Records','court',4,False,'Unmatched passenger',
      "Number 81 came in on the back of a flatbed at sunrise. No identification except a bus ticket and a postcard of Goodsprings.\\n\\nVic says the register from County Line will put a name to the number.\\n\\nShe woke up this morning. Her name is Alice. She asked who won the war.",
      ((0xf,33),(0xe2f6c,1))),
)

def base(r):return r.world+0x9000

def objects():
    letters,lockers=bytearray(),bytearray()
    for r,t in zip(REGIONS,ROOMS,strict=True):
        i=base(r)
        letter=sub('EDID',r.key+'Letter')+sub('OBND',bytes(12))+sub('FULL',t.letter)
        letter+=sub('DATA',b'\1')+sub('TNAM',t.text.replace('\\n','\r\n'))
        letters+=rec('NOTE',i+4,letter)
        locker=sub('EDID',r.key+'Strongbox')+sub('OBND',P('<6h',-23,-20,0,23,23,144))
        locker+=sub('FULL',t.name+' - Key locker')+sub('MODL',r'Dungeons\Vault\Accessories\LockerVault01.NIF')
        for obj,n in ((i+4,1),*t.contents):locker+=sub('CNTO',P('<Ii',obj,n))
        lockers+=rec('CONT',i+5,locker+sub('DATA',bytes(5)))
    return bytes(letters),bytes(lockers)

# Local door origin, then a clear return point, for the shells in towns.KIT.
# The cellar doors are inclined meshes. Their origin is below the house pivot.
SOCKET={
 'clinic':(0x1ccd2,(297.9,-219.1,-.6,356.1),(405,-219,17,90)),
 'court':(0x1227b9,(-328,0,104,180),(-430,0,122,270)),
 'intake':(0x444b1,(0,-160,-2.9,0),(0,-281,-75,180)),
 'pump':(0xfb730,(-425.15,-335.68,32.17,270),(-485,-456,14,180)),
 'motel':(0xb3e4d,(-94.49,602.31,8.22,194.57),(-6,563,26,110.63)),
 'station':(0xe6757,(34.45,-528.62,71.61,269.83),(38,-622,19,179.08)),
 'house':(0x112605,(-385.44,216.62,-280.75,90),(-520,208,-282,271.72)),
 'church':(0xe29db,(-200,808,32,0),(-71,807,39,90)),
}
# Finish the two wings before attaching the doors. Seal unused openings
# with non-interactive door panels. The guest room uses the live door.
MOTEL_PANELS=(
    (-.24,-1241.29,8.2,359.16),(-263.3,-694,8.2,179.8),
    (-251.85,-377.53,8.22,184.62),(-159.1,306.3,8.22,190.84),
    (113.22,1271.73,8.22,199.57),(234.7,1551.7,8.22,205.76),
    (-264.77,-690.87,251,179.84),(-252,-376,251,184),
    (-161.47,306.55,250.55,190.5),(-95.32,602.17,250.55,196.57),
    (113,1270,250.6,201),(234.69,1551.68,250.55,205.76))

def entrance(scene):
    r=scene.r
    t=ROOMS[r.number-1]
    name,x,y,z,yaw,*_=next(item for item in scene.landmarks if item[0]==t.kind and not item[-1])
    rad=math.radians(yaw)
    co,si=math.cos(rad),math.sin(rad)
    def local(u,v,dz,turn):
        return (x+u*co+v*si,y-u*si+v*co,z+dz,(yaw+turn)%360)
    if t.kind=='station':
        # Ground-level front walk, lowered posts built into the station deck.
        scene.stat(0xe6752,*local(-7,3,2.6,0))
    if t.kind=='motel':
        for wing in (0x17b7a3,0x17b7a2):scene.stat(wing,x,y,z,yaw)
        for j,socket in enumerate(MOTEL_PANELS):
            if j in (2,4):continue # Working doors on either side of Room 6.
            scene.stat((0xb3e4b,0x1fc94,0xb3e4c)[j%3],*local(*socket))
        # This courtyard is inside the full building AABB. The wall near
        # room 6 runs along local -X and the forecourt opens to positive X.
        zone=next(zone for zone in scene.sites if zone[0]<x<zone[1] and zone[2]<y<zone[3])
        a,b,c,d=zone
        scene.sites.remove(zone)
        assert yaw%360==180 and a<x<b and c<y<d
        # Leave the actual covered gallery open to the return points.
        # Each step in the wall follows the azimuth at its opening.
        scene.sites.extend([(a,b,c,y-1500),(a,b,y+601,d),(x-202,b,y-1500,y-900),
                            (x+15,b,y-900,y-232),(x+164,b,y-232,y+601)])
    model,door,back=SOCKET[t.kind]
    return model,local(*door),local(*back)

def connect(scene):
    r=scene.r
    model,door,back=scene.entry=entrance(scene)
    if ROOMS[r.number-1].kind=='house':
        from .cellars import place
        place(scene,door,'pantry')
    x,y,z,yaw=back
    from .shopfront import place
    place(scene)
    # Weathering and the pedestrian mesh see this ground before the door is
    # linked. Clear the arrival point of bushes. No airport-style map stack.
    scene.path(x,y,r.town_z,1290,1024)
    scene.landings=[(x-119,x+119,y-119,y+119)]
    # A small pool at the latch, clear of the player's eyes. In particular
    # the pale plaster at the farm entrance is bright enough in daylight.
    if r.number in (6,7):scene.stat(0x3bf5,x,y,z+138)
    scene.fixed+=ref(base(r)+0x43,0x3bf5,(x,y,z+164),persist=True,
                    name=r.key+'Porch',flags=0x800)
    scene.fixed+=marker(base(r)+7,ROOMS[r.number-1].name,(x,y,z+48),icon=3,visible=False)
    if abs(scene.terrain.ground(x,y)-r.town_z)>8:raise ValueError((r.name,'entry site',x,y))
    scene.ports=[(base(r)+1,x,y,r.town_z)]

def outside(scene):
    r=scene.r
    i=base(r)
    model,door,back=scene.entry
    mesh,tri=scene.door_triangles[i+1]
    return ref(i+1,model,door[:3],door[3],name=r.key+'Entrance',persist=True,
               extra=portal(i+2,(-15 if ROOMS[r.number-1].industrial else 0,31,14),0)+sub('XNDP',P('<IHH',mesh,tri,0)))

def aisle(plan):
    from .places import walkable,STEP
    valid=walkable(plan)
    i=plan.i
    idx={}
    tr=[]
    pairs={}
    gate=None
    for x,y in sorted(valid):
        if x==0 and y==-64:gate=len(tr)
        ids=tuple(idx.setdefault((x+u,y+v,1),len(idx)) for u,v in ((0,0),(STEP,0),(STEP,STEP),(0,STEP)))
        for points in (ids[:3],(ids[2],ids[3],ids[0])):
            for j in range(3):pairs[points[j],points[(j+1)%3]]=len(tr)
            tr.append(points)
    assert gate is not None
    data=sub('NVER',11)+sub('DATA',P('<6I',i,len(idx),len(tr),0,0,1))
    data+=sub('NVVX',b''.join(P('<3f',*p) for p in idx))
    raw=bytearray()
    for k,row in enumerate(tr):
        edge=[pairs.get((row[(j+1)%3],row[j]),-1) for j in range(3)]
        raw+=P('<6hI',*row,*edge,0xc00 if k==gate else 0x800)
    data+=sub('NVTR',raw)+sub('NVDP',P('<IHH',i+2,gate,0))
    axes=list(zip(*idx))
    lo,hi=tuple(map(min,axes)),tuple(map(max,axes))
    grid=P('<I8fH',1,hi[0]-lo[0],hi[1]-lo[1],*lo,*hi,len(tr))
    data+=sub('NVGD',grid+P(f'<{len(tr)}H',*range(len(tr))))
    return rec('NAVM',i+3,data),gate

def room_body(scene):
    r=scene.r
    i=base(r)
    t=ROOMS[r.number-1]
    plan=Plan(r,t)
    nav,tri=aisle(plan)
    scene.meshes.append((i+3,i,(0,0),(0,plan.end/2,1),[]))
    x,y,z,yaw=scene.entry[2]
    out=portal(i+1,(x,y,z),yaw)+sub('XNDP',P('<IHH',i+3,tri,0))
    shape,dy,theta=(0x463ce,-105,0) if t.industrial else (0x159a6,-117,270)
    dz=0
    if r.number==3:shape,dy,dz,theta=0x914e1,-118,71.5,90
    door=ref(i+2,shape,(0,dy,dz),theta,persist=True,name=r.key+'Exit',extra=out)
    door+=plan.fixed
    door+=ref(i+8,0x34,(0,48,16),0,persist=True,name=r.key+'Threshold')
    palette=bytes.fromhex('4b413700000000004c4137000000a54300404e45200000004e000000cdcccc3d005050450000803f')
    ambient=bytes.fromhex(AMBIENT[r.number-1])+palette[3:]
    cell=rec('CELL',i,sub('EDID',r.key+'Room')+sub('FULL',t.name)+sub('DATA',b'\1')+sub('XCLL',ambient))
    parents=group(i,6,group(i,8,door)+group(i,9,nav+plan.loose))
    return cell+parents

def group_rooms(rooms):
    by_block=defaultdict(lambda:defaultdict(bytearray))
    for fid,body in sorted(rooms.items()):
        local=fid&0xffffff
        by_block[local%10][(local//10)%10]+=body
    return group('CELL',0,b''.join(group(block,2,b''.join(group(piece,3,body)
                   for piece,body in sorted(parts.items()))) for block,parts in sorted(by_block.items())))
