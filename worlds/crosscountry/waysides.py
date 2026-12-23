"""Enterable side streets and terminal buildings. The storefront, map,
navigation, furniture and return teleport all use one entrance transform.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from .records import P,rec,ref,sub,portal,marker,group
from .interiors import SOCKET,MOTEL_PANELS,aisle
from .places import AMBIENT

@dataclass(frozen=True)
class Shop:
    name:str
    shell:str
    interior:str
    mood:int

# First two are in town. The third is at the end of the district spur.
SHOPS=(
    (Shop('Freight Yard Bunkhouse','station','bunk',3),
     Shop('County Blood Bank','clinic','blood',7),
     Shop('Black Cable Switch House','clinic','relay',6)),
    (Shop('Kingman Room 3','suite2','birthday',2),
     Shop('Kingman Room 8','suite4','odds',5),
     Shop('Nine Mile Towing','pump','tow',4)),
    (Shop('Dispatch House','house','kitchen',2),
     Shop('Undertrack Cistern','intake','water',6),
     Shop('Mesa Signal Box','station','signal',7)),
    (Shop('Amarillo Seed Exchange','clinic','seed',4),
     Shop('Grain Elevator Sump','intake','sump',3),
     Shop('Brick Farmhouse','house','farm',8)),
    (Shop('Parcel Inspection','pump','post',4),
     Shop('Westcott Boarding House','house','board',8),
     Shop('Unclaimed Mail Room','pump','mail',1)),
    (Shop('Dockside Infirmary','clinic','doctor',5),
     Shop('Packet Boat Chandler','pump','dock',6),
     Shop('Lamplighter’s Flat','house','lamps',2)),
    (Shop('Miners’ Union Chapel','church','hall',8),
     Shop('Company House 17','house','coal',3),
     Shop('Last Shift Memorial','church','wake',1)),
    (Shop('Fairfax Wrecker Bay','pump','garage',6),
     Shop('Driver Rest Stop','house','game',4),
     Shop('County Line Triage','pump','aid',7)),
)

def key(r,index):return r.key+'Shop'+str(index)
def address(r,index):return r.world+0xa000+0x400*index

def connect(scene):
    r=scene.r
    scene.shops=[]
    for ix,shop in enumerate(SHOPS[r.number-1]):
        kind=shop.shell
        dead=ix==2
        name='motel' if kind.startswith('suite') else kind
        _,x,y,z,yaw,*_=next(site for site in scene.landmarks if site[0]==name and site[-1]==dead)
        if name=='motel':
            latch=MOTEL_PANELS[int(kind[-1])]
            u,v,h,angle=latch
            theta=math.radians(angle-90)
            # Bring the leaf just clear of the wall. In the curved wing
            # both have geometry at +3 on the door's outward axis. At arm's
            # length the right controller resolves that tie to the building.
            latch=(u+4.5*math.sin(theta),v+4.5*math.cos(theta),h,angle)
            # The lattice is 112-123 units out from these two sockets. Stand
            # on the porch and face along it towards the break in the fence.
            # A landing beyond the rail can still focus the door through it.
            turn=90 if kind=='suite2' else -90
            step=(u+64*math.sin(theta),v+64*math.cos(theta),h+18,angle-90+turn)
            model=SOCKET['motel'][0]
        else:model,latch,step=SOCKET[kind]
        if kind=='pump':step=(-485,-524,14,180)
        rad=math.radians(yaw)
        c,s=math.cos(rad),math.sin(rad)
        def at(u,v,dz,angle):
            return (x+c*u+s*v,y+c*v-s*u,z+dz,(angle+yaw)%360)
        if kind=='station':scene.stat(0xe6752,*at(-7,3,2.6,0))
        door=at(*latch)
        if kind=='house':
            from .cellars import place
            place(scene,door,shop.interior)
        home=at(*step)
        a,b,h,facing=home
        if abs(scene.terrain.ground(a,b)-r.town_z)>8:
            raise ValueError((shop.name,'sloped entry',home))
        i=address(r,ix)
        scene.shops.append(dict(index=ix,id=i,title=shop.name,model=model,door=door,outside=home))
        scene.path(a,b,r.town_z,1216,1216)
        scene.ports.append((i+1,a,b,r.town_z))
        for point in (door,home):
            dx,dy=point[:2]
            scene.landings.append((dx-122,dx+122,dy-122,dy+122))
        # A pin appears on discovery. Avoid a permanent tangle of labels
        # over the main map's job and town icons.
        if dead:scene.fixed+=marker(i+4,shop.name,(a,b,h+24),icon=3,visible=False)

def outside(scene):
    fixed=bytearray()
    for entry in scene.shops:
        i=entry['id']
        door=entry['door']
        mesh,tri=scene.door_triangles[i+1]
        data=portal(i+2,(0,41,14),0)+sub('XNDP',P('<IHH',mesh,tri,0))
        fixed+=ref(i+1,entry['model'],door[:3],door[3],name=key(scene.r,entry['index'])+'In',
                   persist=True,extra=data)
    return fixed

def room(scene,entry,plan):
    """Keep both door ends linked in NAVM, NAVI and REFR."""
    r=scene.r
    ix=entry['index']
    shop=SHOPS[r.number-1][ix]
    i=entry['id']
    stem=key(r,ix)
    nav,triangle=aisle(plan)
    scene.meshes.append((i+3,i,(0,0),(0,plan.end/2,1),[]))
    x,y,z,angle=entry['outside']
    link=portal(i+1,(x,y,z),angle)+sub('XNDP',P('<IHH',i+3,triangle,0))
    base,dy,yaw=(0x463ce,-105,0) if plan.industrial else (0x159a6,-117,270)
    inside=ref(i+2,base,(0,dy,0),yaw,persist=True,name=stem+'Out',extra=link)
    palette=bytes.fromhex('4b413700000000004c4137000000a54300404e45200000004e000000cdcccc3d005050450000803f')
    tone={'wake':'26252b','relay':'30363e','lamps':'302822','sump':'272e33',
          'birthday':'332f28','odds':'2e3026'}
    ambient=bytes.fromhex(tone.get(shop.interior,AMBIENT[shop.mood-1]))+palette[3:]
    cell=rec('CELL',i,sub('EDID',stem+'Room')+sub('FULL',shop.name)+sub('DATA',b'\1')+sub('XCLL',ambient))
    return cell+group(i,6,group(i,8,inside+plan.fixed)+group(i,9,nav+plan.loose))
