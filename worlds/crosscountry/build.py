"""Compile the optional Filthy Casuals TTW road expansion from local inputs."""
import json
import argparse
import os
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from .records import *
from .. import options
from ..names import ROAD
from ..farland.make import make
from .dialogue import conversations,cast,journals,subject,state
from .identity import GLOBALS,OPTIONS,g
from .atlas import REGIONS
from .stories import JOBS
from .survey import world_parents,parent
from .gates import GATES,posts,fixtures
from .world import Scene
from . import navigation,signs,roadside,towns,weathering,switches,lots,verges,interiors,stalls,waysides,stencils,sights,mouths,tunnels,lids,strewn,occluders,stages,clearway,life,life_cast,lining
from .survey_streets import footprints

FAR_AT_ONCE=4                                   # each holds the lists of all archives three times

def far_land(key):
    make(DATA,ESP,[key])

def stretch(number):
    """Everything of one stretch: its land, its rooms, its doors, its ground to walk on, and what is told about it."""
    from .witnesses import populate
    from .provisions import garden,sounds
    r=REGIONS[number-1]
    chambers={}
    doors={}
    s=Scene(r)
    towns.build(s)
    interiors.connect(s)
    waysides.connect(s)
    stencils.stamp(s)
    from .curbs import wayfinding
    wayfinding(s)
    stalls.build(s)
    lots.build(s)
    lots.courtyards(s)
    stages.build(s)
    sights.build(s)
    mouths.build(s)
    switches.build(s)
    roadside.scenery(s)
    from .curbs import detail
    detail(s)
    populate(s)
    garden(s)
    sounds(s)
    life.reserve(s)
    weathering.yards(s)
    verges.build(s)
    strewn.build(s)
    occluders.build(s)
    issues=list(footprints(s))
    if issues:raise ValueError(issues)
    from .cartography import generate
    generate(s.terrain)
    s.pavement()
    s.lanes()
    life.build(s)                                      # last, for they have to go round all the rest
    clearway.check(s)
    land=s.write()
    life.settled(s)
    home=interiors.base(r)
    chambers[home]=interiors.room_body(s)
    for door,(mesh,triangle) in s.door_triangles.items():
        doors.setdefault(mesh,[]).append(door)
    doors[home+3]=[home+2]
    from .backrooms import SidePlan
    for entry in s.shops:
        i=entry['id']
        chambers[i]=waysides.room(s,entry,SidePlan(r,entry['index']))
        doors[i+3]=[i+2]
    about=dict(id=r.number,region=r.name,world=r.key,
      stalls=s.stalls,shops=s.shops,people=s.bystanders,
      crops=s.garden,workshops=s.workshops,
      inside=dict(title=interiors.ROOMS[r.number-1].name,entrance=s.entry[1],exit=s.entry[2]),
      shoulders=len(s.verge),sights=s.sights,approaches=[v.y for v in roadside.tolls(s.terrain)],town=[r.lane,r.town_y,r.town_z],
      end=[r.end_x,r.town_y,r.town_z],bound=r.mouths,passage=r.fork,
      sites=len(s.landmarks)+len(s.suburbs),paths=len(s.meshes),
      services=[dict(name=p.title,point=p.location(),link=lots.through(r,p)) for p in lots.lots(r)])
    return land,chambers,doors,s.meshes,about

def compile_land(files,only=()):
    """All stretches, or ``only`` some of them to look at."""
    db=world_parents(files)
    info={}
    for w,(src,f,fl) in db[0].items():
        ed=text(dict(f)[b'EDID'])
        info['mojave' if w==NV else 'capital']=ed
        print(hex(w),src.name,ed,flush=True)
    roads=bytearray()
    for area,w in ((0,NV),(9,CAPITAL)):
        roads+=parent(w,db,b''.join(fixtures(k) for k in GATES if k.area==area))
    grid=[]
    chambers={}
    doors={}
    info['roads']=[]
    numbers=[r.number for r in REGIONS if not only or r.number in only]
    # Nothing of one stretch touches another, so they go side by side. What comes back is put together in their order.
    with ProcessPoolExecutor(len(numbers)) as builders:
        for land,rooms,ways,meshes,about in builders.map(stretch,numbers):
            roads+=land
            chambers.update(rooms)
            for mesh,through in ways.items():doors.setdefault(mesh,[]).extend(through)
            grid+=meshes
            info['roads'].append(about)
    return roads,navigation.index(grid,doors),info,interiors.group_rooms(chambers)

def audit(raw):
    counts=Counter()
    allids=set()
    names=set()
    refer=set()
    for t,i,fl,p,n,path in records(raw):
        if i in allids:raise ValueError((t,hex(i)))
        allids.add(i)
        counts[t.decode()]+=1
        for k,v in fields(body(raw,fl,p,n)):
            if k==b'EDID':
                name=text(v).lower()
                if name in names:raise ValueError(f'Duplicate editor name {name}')
                names.add(name)
            if k in (b'NAME',b'QSTI',b'SCRO',b'QSTA',b'SCRI',b'XTEL',b'XESP'):
                if ui(v[:4])>=SELF:refer.add(ui(v[:4]))
        if t in (b'REFR',b'ACHR',b'ACRE'):
            if (path[-1][0]==8)!=bool(fl&0x400):raise ValueError(hex(i))
    if refer-allids:raise ValueError([hex(x) for x in sorted(refer-allids)])
    from .booth import lines
    if counts['LAND']<3800 or counts['INFO']!=sum(1 for _ in lines()) or counts['NAVM']<80:raise ValueError(counts)
    return counts

def arguments(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--signs',action='store_true')
    ap.add_argument('--reuse-land',action='store_true',help='For dialogue or script iteration on an unchanged atlas')
    ap.add_argument('--only',type=int,nargs='+',default=(),help='Some stretches only, to look at them while working on them. Never to be played')
    ap.add_argument('--near',action='store_true',help='Leave the far land as it is, for a quick look at something near')
    args=ap.parse_args(argv)
    if args.only and not (os.environ.get('FC_ROAD_BUILD') and os.environ.get('FC_ROAD_WORK')):
        ap.error('--only would write over the road that is played: name other folders in FC_ROAD_BUILD and FC_ROAD_WORK')
    if args.only and args.reuse_land:
        ap.error('--only makes its own land, so it cannot be used with --reuse-land')
    return args

def main():
    args=arguments()
    files=tuple(sources())
    DATA.mkdir(parents=True,exist_ok=True)
    WORK.mkdir(parents=True,exist_ok=True)
    from . import notices
    if args.signs:
        signs.generate()
        notices.generate()
    boards,paints=(a+b for a,b in zip(signs.definitions(),notices.definitions(),strict=True))      # a missing picture stops the build here
    terrain=WORK/'terrain.dat'
    geography=WORK/'roads.json'
    if not args.reuse_land:
        roads,nav,info,chambers=compile_land(files,args.only)
        terrain.write_bytes(chambers+group('WRLD',0,roads)+group('NAVI',0,nav))
        geography.write_text(json.dumps(info,indent=2))
    data=[]
    def add(t,content):
        if content:data.append(group(t,0,content))
    variables=b''.join(glob('FCW'+k,g(k),0,'l' if k in ('Trip','Seed','Miles','Payout','Receipts','Run') else 's')
                      for k in GLOBALS)
    for r in REGIONS:
        variables+=glob(subject(r),state(r))
        for i,k in enumerate(('Stage','BoxRun','FreightRun','KitRun','Threat','Charge','Toll','Raised','Scout','Crossed','Report','Day','Layout','Sights','Skies')):
            variables+=glob(r.key+k,r.world+0x20+i,0,'l')
        for i,k in enumerate(('StopRun0','StopRun1','StopRun2','Shift')):
            variables+=glob(r.key+k,r.world+0x3e0+i,0,'l')
    from . import episodes,witnesses
    house,keycodes,items,details=episodes.definitions(files)
    page=options.records('FCW',ROAD,OPTIONS)
    add('GLOB',variables+house+witnesses.variables()+page['GLOB'])
    add('MISC',page['MISC'])
    scripts,actions=posts(files)
    add('SCPT',scripts+keycodes)
    from .landforms import soils
    add('LTEX',soils(files))
    add('ACTI',actions+items)
    from .headlamps import lamps
    add('LIGH',lamps())
    add('TXST',paints)
    add('STAT',boards+details+strewn.definitions()+lining.definitions()+tunnels.definitions()+lids.definitions(args.only))
    letters,lockers=interiors.objects()
    post,street=stalls.definitions(files)
    from . import effects
    memos,bags,keys=effects.definitions(files)
    add('CONT',lockers+street+bags)
    add('KEYM',keys)
    add('NOTE',letters+post+memos)
    actors,people=cast(files)
    travellers,animals=life_cast.records()
    add('NPC_',actors+towns.workers(people)+episodes.guests(people)+witnesses.actors(people)+travellers)
    add('CREA',animals)
    from .skies import definitions
    weather,climate=definitions(files)
    add('WTHR',weather)
    add('CLMT',climate)
    data.append(terrain.read_bytes())
    add('DIAL',conversations(files))
    add('QUST',b''.join(journals(r,j) for r,j in zip(REGIONS,JOBS))+witnesses.journals())
    raw=plugin(b''.join(data),0x90000)
    counts={} if args.only else audit(raw)
    dest=DATA/ESP
    tmp=dest.with_suffix('.part')
    tmp.write_bytes(raw)
    tmp.replace(dest)
    print(dest,len(raw),dict(counts))
    lining.write(DATA);tunnels.write(DATA);lids.write(DATA,args.only)
    if not (args.reuse_land or args.near):
        with ProcessPoolExecutor(FAR_AT_ONCE) as makers:        # without it the land ends in haze two squares from the player
            list(makers.map(far_land,[r.key for r in REGIONS if not args.only or r.number in args.only]))
    # The plugin and the scripts that switch its pieces belong together. Old scripts leave new pieces switched off for good.
    if not args.only:
        from .runtime import generate
        generate()

if __name__=='__main__':main()
