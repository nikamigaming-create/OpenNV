"""Build one optional world from the player's own games: python -m worlds.classic.build fallout-1 [towns...]"""
import argparse,json,math,re,shutil,time
import numpy as np
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from ..names import MAKER,NEW,SOUTH
from ..crosscountry.records import sub,rec,group,ref,marker,children,P,OVER_ITS_BED
from .source import Land,Export,EXPORT,M,PX,output,page
from .target import BASE,GAME,MASTERS,OWN as SELF,notes
from .ground import ground,join,CELL,SEA
from . import alive,california,gates,pipboy
from .. import options
from .litter import scatter,arrival
from .wild import Wild,outskirts,pockets,country,lines
from .paint import Painter
from .town import Stand,write
from .growth import plant,forms
from .doors import record as door_record
from .lamps import Lamps
from .lifts import Lifts
from .handling import Handling
from .happening import stage
from .mouths import Mouths
from .rooms import Rooms
from . import house_names,houses
from .ways import ROOM,Ways,belonging
from .people import Folk
from .speech import Speech
from . import by_number,junktown,owned,towns,waiting,wares
from .paths import Paths
from .waysides import paths_along,walks as hand_made
from .chart import header,draw
from ..farland.make import make
from .blocks import join as into_blocks
from ..crosscountry.navigation import index
from ..crosscountry.interiors import group_rooms
BOOKS={'fallout-1':('FCFallout1.esp','FCF1',SOUTH,'The Hub'),'fallout-2':('FCFallout2.esp','FCF2',NEW,'NCR')}
# Where the road from the Mojave comes in: on the old interstate east of the Hub, and past Vault 15 on the way to NCR.
GATES={'fallout-1':(1385,700),'fallout-2':(1390,1430)}
WORLD,ROOTCELL,CELLS,MODELS,REFS=SELF|0x1000,SELF|0x1001,SELF|0x2000,SELF|0x10000,SELF|0x40000

def described(title):
    """What the mod manager shows about the plugin."""
    return f"{MAKER} | {title}, made on this PC from your own copy of the game. Do not share it."

MASTER_FILE=1            # without this flag the game leaves out the skin made for each face
def plugin(data,next_id,description,masters=MASTERS,flags=MASTER_FILE):
    def count(a,b):
        n=0
        while a<b:
            tag,size=data[a:a+4],int.from_bytes(data[a+4:a+8],'little');n+=1
            if tag==b'GRUP':n+=count(a+24,a+size);a+=size
            else:a+=24+size
        assert a==b;return n
    h=sub('HEDR',P('<fII',1.34,count(0,len(data)),next_id))+sub('CNAM',MAKER)+sub('SNAM',description)
    for m in masters:h+=sub('MAST',m)+sub('DATA',bytes(8))
    return rec('TES4',0,h,flags)+data

def worldspace(key,title,g,world,cells,fixed,loose):
    """One outdoor world: its header, the persistent cell and every square of land."""
    said=sub('EDID',key)+sub('FULL',title)+sub('CNAM',0x8809b)+sub('NAM2',0x30009)+sub('NAM3',0x30009)+sub('NAM4',P('<f',SEA))+sub('DNAM',P('<2f',0,SEA))
    said+=header(g,key)+sub('INAM',0x8809d)+sub('DATA',OVER_ITS_BED)+sub('NAM0',P('<2f',-g.hx*CELL,-g.hy*CELL))+sub('NAM9',P('<2f',g.hx*CELL,g.hy*CELL))
    blocks=defaultdict(lambda:defaultdict(bytearray))
    for n,(x,y) in enumerate(g.cells()):
        i=cells+2*n;wet=g.wet(x,y);cell=sub('DATA',bytes([2 if wet else 0]))+sub('XCLC',P('<iiI',x,y,0))+(sub('XCLW',P('<f',SEA)) if wet else b'')
        blocks[(y//32,x//32)][(y//8,x//8)].extend(rec('CELL',i,cell)+children(i,9,rec('LAND',i+1,g.cell(x,y),compress=True)+bytes(loose.pop((x,y),b''))))
    assert not loose,list(loose)[:9]
    out=bytearray(rec('CELL',world+1,sub('DATA',b'\0'),0x400)+children(world+1,8,bytes(fixed)))
    for b,parts in sorted(blocks.items()):out+=group(P('<hh',*b),4,b''.join(group(P('<hh',*s),5,d) for s,d in sorted(parts.items())))
    return rec('WRLD',world,said)+group(world,1,bytes(out))

def payload(campaign,loose=False):
    """The plugin's name and every built file of one world. What is in its archives is left out, unless asked for."""
    folder=output(campaign);esp=BOOKS[campaign][0];packs=[pack for part in ARCHIVES for pack in volumes_of(folder,esp,part)]
    if not (folder/esp).is_file():raise RuntimeError(f'Build {campaign} first')
    return esp,{r:f for f in folder.rglob('*') if f.is_file() for r in [f.relative_to(folder)] if (f not in packs if loose else not packs or r.parts[0] not in PACKED)}
PACKED=('meshes','textures')
FAR,JOINED=('landscape','lod'),('FCWorlds','blocks')
ARCHIVES={'Main':lambda parts:parts[1:3] not in (FAR,JOINED),'Far':lambda parts:parts[1:3]==FAR,'Blocks':lambda parts:parts[1:3]==JOINED}
def volumes_of(folder,esp,part):
    """The archives that hold one part of a land: 'Main', and 'Main 2' when one is not enough."""
    return sorted(folder.glob(f'{Path(esp).stem} - {part}.bsa'))+sorted(folder.glob(f'{Path(esp).stem} - {part} [0-9].bsa'))
def bundle(campaign):
    """Thousands of small models and pictures in a few archives. The game and the installer both open them far sooner."""
    from .archive import volumes,write as archive
    folder=output(campaign);files={f.relative_to(folder):f for p in PACKED for f in (folder/p).rglob('*') if f.is_file()}
    for part,belongs in ARCHIVES.items():
        old=set(volumes_of(folder,BOOKS[campaign][0],part))
        for number,held in enumerate(volumes({str(r):f for r,f in files.items() if belongs(r.parts)}),1):
            pack=folder/f"{Path(BOOKS[campaign][0]).stem} - {part}{f' {number}' if number>1 else ''}.bsa";n,kept=archive(pack,held,3);old.discard(pack)
            print(f'  {pack.name}: {n} files, {kept} different, {pack.stat().st_size/1e6:.0f} MB',flush=True)
        for pack in old:pack.unlink()

class Writer:
    """Writes the models of a land town by town. All of them at once would need more memory than most computers have."""
    def __init__(self, stand, folder, workers):
        self.stand, self.folder, self.pool = stand, folder, ProcessPoolExecutor(workers)
        self.faults, self.triangles, self.files = [], 0, 0

    def write(self):
        """Writes what has been made since the last time. Only the size of each model is still needed afterwards."""
        fresh = [(name, self.folder / f'{name}.nif', meshes, solid)
                 for name, (meshes, solid, _) in self.stand.jobs.items() if meshes is not None]
        for name, _, fault, triangles, _ in self.pool.map(write, fresh, chunksize=8):
            self.triangles += triangles
            if fault:
                self.faults.append((name, fault))
            self.stand.jobs[name] = None, None, self.stand.jobs[name][2]
        self.files += len(fresh)

    def close(self):
        """Writes what is left and sends the helpers home."""
        self.write()
        self.pool.shutdown()


def build(campaign,only=None,far=True,workers=6,look=None,keep=False):
    esp,key,title,gateway=BOOKS[campaign];DATA=output(campaign);clock=time.time();land=Land(campaign);entry=join(land,GATES[campaign])[[0,6]];g=ground(land,key);print(f'{title}: land {time.time()-clock:.0f}s',flush=True)
    shutil.rmtree(DATA/'NVSE',ignore_errors=True)   # a script of an earlier build would still run
    painter=Painter(DATA,workers);stand=Stand(key,painter,DATA,DATA/'meshes/FCWorlds'/key if keep else None);maps=EXPORT/campaign/'maps';middle=land.said['middle'];built=[];ways=Ways(campaign);lamps=Lamps(SELF|0x330000);hung=[]
    x=Export(campaign,'sites');folk=Folk(campaign,key,SELF);paths=Paths(SELF|0x340000,WORLD,g,CELLS)
    talk=Speech(campaign,key,SELF,folk.items,folk.things)
    # Junktown's scripts are written anew for New Vegas. In every other town people talk and remember.
    junk=junktown.Junktown(talk,folk,SELF) if campaign==junktown.TOWN else None
    rest=towns.Towns(talk)
    kept=[];folder=DATA/'meshes/FCWorlds'/key;writer=None if look else Writer(stand,folder,workers)
    handling=Handling(talk,SELF|0x32c000);rooms=Rooms(campaign,key,ways,stand,folk,lamps,handling)
    def site(t):
        s=land.said['sites'][t['site']];return (*land.world(s['at']),s['level']*M),(0,0,0)
    stand.put(x,site)
    for place in land.said['places']:
        if place['under'] or not place['ways']:continue
        stem=place['ways'][0]['map'].split('/')[-1].split('.')[0];files=sorted(maps.glob(page(place['ways'][0])))
        if not files or only and place['name'] not in only:continue
        x=Export(campaign,files[0].stem);origin=(*land.world(place['at']),g.level[place['name']]*8.);first=len(stand.refs);floor=rooms.outdoors(x,origin,middle)
        floor.town=place.get('of') or place['name']
        town=junk if junk and stem in junktown.MAPS else rest
        town.map=stem
        buildings = houses.find(x)
        if town is junk:
            floor.owner = junk.sides['Town']
        stand.floors(x, g, origin, middle)
        rooms.put(floor, CELL, buildings)
        hung.extend(floor.lamps if buildings else lamps.hang(x, origin, middle))
        known = folk.settle(x, origin, middle, town, homes=floor.homes)
        if town is junk:kept.append((first,len(stand.refs)))
        if town is junk:run=owned.scripts(campaign,stem);junk.stock+=[g_ for o in x.objects if run.get(o['script'])=='killstor' for g_ in folk.goods(o['inventory'])]
        entrances = (way.outside for building in buildings for way in building.openings)
        paths.town(x, origin, middle, name=place['name'], exclude=floor.homes, entrances=entrances)
        built.append(place['name'])
        if writer:writer.write()
        print(f"  {place['name']}: {len(stand.jobs)} meshes, {len(stand.refs)} placed, {len(known)} by name, {time.time()-clock:.0f}s",flush=True)
    homes=belonging(land.said['places'],ways);mouths=Mouths(land,g,homes|{p['name']:[ways.floor(p['ways'][0])] for p in land.said['places'] if p.get('of') and p['under']},SELF|0x1300)
    # A part of a land gets the cellars of its own towns only.
    wanted={p.get('of') or p['name'] for p in land.said['places'] if not only or p['name'] in only}
    for floor in dict.fromkeys(f for town,floors in homes.items() if not only or town in wanted for f in floors if f not in rooms.floors):
        file=maps/f'{floor[0]}-{floor[1]}.json';x=Export(campaign,file.stem) if file.is_file() else None
        if x is None or x.outdoors:print('  still to come:',*floor,'' if x is None else 'on the land',flush=True);continue
        rest.map=floor[0];rooms.add(x,rest)
        if writer:writer.write()
        print(f'  {ways.names[floor]}: {len(rooms.floors[floor].refs)} placed, {time.time()-clock:.0f}s',flush=True)
    rooms.join(mouths.door,{f:floors[0] for floors in homes.values() for f in floors[1:]});lifts=Lifts(key,SELF|0x1400,ways,rooms);painter.finish();print(f'  no way yet: {rooms.shut_off}, all pictures {time.time()-clock:.0f}s',flush=True)
    if look:
        from .glance import picture
        for place in land.said['places']:
            if place['name'] in built:picture(stand,g,DATA,np.array([*land.world(place['at']),g.level[place['name']]*8.+200]),EXPORT/campaign/f"glance-{place['name']}.jpg",**look)
        return
    writer.close();faults,tris=writer.faults,writer.triangles
    print(f'  {writer.files} mesh files, {tris} triangles, {len(faults)} without collision, {time.time()-clock:.0f}s',flush=True)
    ids={};stats=bytearray();doors=bytearray()
    for n,(name,(_,_,box)) in enumerate(stand.jobs.items()):
        ids[name]=MODELS+n;mesh=f'FCWorlds\\{key}\\{name}.nif'
        if name in stand.hung:doors+=door_record(ids[name],name,stand.hung[name],mesh,box);continue
        stats+=rec('STAT',ids[name],sub('EDID',name)+sub('OBND',P('<6h',*box))+sub('MODL',mesh))
    assert MODELS+len(ids)<REFS
    loose=defaultdict(bytearray);taken=defaultdict(list);serial=REFS
    # The country between the towns, set round everything the old maps already put down.
    road=california.Road(campaign);strip=california.Strip(road);crossings=gates.spots(road,land,g,strip,entry);known=forms();wild=Wild(g,known,4400+len(campaign)+int(campaign[-1]),[(x,y) for name,(x,y,z),*_ in stand.refs if '_cell_' not in name])
    for x,y in [p[:2] for w in crossings if w[0]==key for p in w[1:4]]:j,i=wild.at(x,y);wild.full[max(0,j-14):j+15,max(0,i-14):i+15]=True
    openings=mouths.openings();print('  on the first walks:',*hand_made(wild,campaign,openings),flush=True)
    cities=outskirts(wild,campaign);stops=pockets(wild);open_=country(wild);poles=lines(wild);wild.settle()
    for x,y in wild.fields:paths.field(x,y,24*M,wild.full)
    paths_along(paths,wild,openings)
    print(f'  outdoors: {len(wild.refs)} things, {len(wild.live)} living, {len(wild.crates)} boxes, {poles} poles, stops {stops}, open country {open_}, streets {cities}, missing {sorted(wild.missing)}, {time.time()-clock:.0f}s',flush=True)
    streets=scatter(paths,stand.refs,rooms.street_doors.values())
    walks, listed = paths.bake(rooms.street_doors.items())
    rooms.street_gates = paths.door_triangles
    print(f'  {sum(map(len,paths.sheets.values()))} path triangles in {len(walks)} squares, most in one {max(map(len,paths.sheets.values()))}, {time.time()-clock:.0f}s',flush=True)
    for c,raw in walks.items():loose[c]+=raw
    def put(form,x,y,z,yaw,scale,kind='REFR',tilt=(0,0),extra=b'',flags=0):
        nonlocal serial
        loose[(math.floor(x/CELL),math.floor(y/CELL))].extend(ref(serial,form,(x,y,z),yaw,scale=round(scale,4),kind=kind,pitch=tilt[0],roll=tilt[1],extra=extra,flags=flags));serial+=1
    fixed=bytearray();spots=SELF|0x1100
    def base_of(name,use,serial):
        """The form of something that stands somewhere: a cupboard with what is in it, a thing of this game, or a model of ours."""
        if use and use[0]=='box':return folk.box(f'{name}_{serial&0xffffff:x}',use[1],f'FCWorlds\\{key}\\{name}.nif',stand.jobs[name][2],use[2])
        if use and use[0]=='act':return handling.form(name,use[1],f'FCWorlds\\{key}\\{name}.nif',stand.jobs[name][2])
        return use[1] if use else ids[name]
    for n,(name,(x,y,z),yaw,scale,use) in enumerate(stand.refs):
        if use and use[0]=='door':fixed+=ref(use[1],ids[name],(x,y,z),yaw,scale=round(scale,4),persist=True,extra=rooms.lead(use[1]));continue
        form=base_of(name,use,use[-1] if use else serial);owner=sub('XOWN',junk.sides['Town']) if use and any(a<=n<b for a,b in kept) else b''
        if use and use[0]=='thing':z+=6
        if use:
            one=ref(use[-1],form,(x,y,z),yaw,scale=1. if use[0]=='thing' else round(scale,4),persist=use[0]=='box',extra=owner)
            if use[0]=='box':fixed+=one
            else:loose[(math.floor(x/CELL),math.floor(y/CELL))]+=one
        else:put(form,x,y,z,yaw,scale)
        if '_cell_' not in name:taken[(int(x//1400),int(y//1400))].append((x,y))
    def used(x,y,far):
        if wild.full[wild.at(x,y)]:return True
        i,j=int(x//1400),int(y//1400);return any((x-a)**2+(y-b)**2<(far*M)**2 for p in (-1,0,1) for q in (-1,0,1) for a,b in taken.get((i+p,j+q),()))
    for form,(x,y,z),yaw,kind,_ in folk.loose:
        folk.refs[form]=serial
        if rooms.kept(form):
            fixed += ref(serial, form, (x, y, z), yaw, persist=True, kind=kind, flags=folk.away(form))
            serial += 1
        else:
            put(form,x,y,z,yaw,1.,kind,flags=folk.away(form))
    for form,at in hung:put(form,*at,0,1.)
    print('  living in the towns:',dict(folk.count),'not carried over:',dict(folk.lost.most_common(12)),'no such item here:',folk.missing,flush=True)
    for form,x,y,z,yaw,scale,_,tilt in wild.refs:put(form,x,y,z,yaw,scale,tilt=tilt)
    for form,x,y,yaw in wild.crates:put(form,x,y,float(g.z(x,y))+2,yaw,1.)
    for kind,form,x,y,yaw in wild.live:put(form,x,y,float(g.z(x,y))+12,yaw,1.,kind)
    for row in streets:put(*row)
    before=serial
    for row in plant(g,used):put(*row)
    print(f'  {serial-before} plants, rocks and wrecks, {time.time()-clock:.0f}s',flush=True)
    for n,place in enumerate(land.said['places']):
        x,y=arrival(paths,streets,place['name'],land.world(place['at']));z=float(g.z(x,y))+40;fixed+=marker(spots+n,house_names.PLACES.get(place['name'],place['name']),(x,y,z),icon=1 if not place['under'] else 5,name=f'{key}Mark{n:02}')
    lift, calls, buttons, held_in = lifts.records()
    lifts.functions(DATA, ways.names)
    if junk and junk.maps:
        junk.prepare(rooms, held_in)
    made, sheets, ways_out = rooms.cells(ids, base_of, held_in)
    fixed += mouths.records(rooms) + rooms.outside(ids)
    fixed += b''.join(raw for floor, raw in held_in.items() if not rooms.under(floor))
    valley=california.build(road,strip,SELF|0x210000)
    variables,scripts,acts,yard,held=gates.records(road,crossings,SELF,strip,g);gates.functions(road,valley,DATA,esp)
    # A town without anybody in it has nothing to say: a build of a few towns may leave Junktown out.
    inhabited=[place for place in (junk,rest) if place and place.maps]
    marks={p['ways'][0]['map'].split('/')[-1].split('.')[0].lower():f'{key}Mark{n:02}' for n,p in enumerate(land.said['places']) if p['ways']}
    where=stage(esp,key,rooms.floors,rooms.rooms,folk,marks)
    said=towns.speak(talk,inhabited,DATA,esp,handling,where) if inhabited else {}
    needs=alive.records(key,title,SELF|0xc00);menu=options.records(key,title,SELF|gates.OPTIONS)
    goods=menu['MISC']+wares.records(campaign,key,SELF)
    if said:towns.keep(talk,inhabited,handling,where,notes(campaign),folk.items,dict(GLOB=variables+lift+needs['GLOB']+menu['GLOB'],CONT=bytes(folk.boxes),MISC=goods,QUST=needs['QUST']))
    side=defaultdict(bytearray)
    for x,y,raw in valley.loose:side[(math.floor(x/CELL),math.floor(y/CELL))]+=raw
    worlds=yard+worldspace(road.world,road.title,strip,SELF|0x200000,SELF|0x201000,valley.fixed+held[road.world],side)+worldspace(key,title,g,WORLD,CELLS,fixed+held[key],loose)
    if valley.missing:print('  not in this load order:',sorted(valley.missing))
    data=b''.join(d if t=='CELL' else group(t,0,d) for t,d in (('GLOB',variables+lift+needs['GLOB']+menu['GLOB']+said.get('GLOB',b'')),('FACT',said.get('FACT',b'')),('RACE',folk.own_records['RACE']),('SCPT',scripts+calls+needs['SCPT']+handling.touches),('ACTI',acts+buttons+handling.record),('TACT',handling.talking),('ARMO',folk.own_records['ARMO']),('CONT',bytes(folk.boxes)+said.get('CONT',b'')),('MISC',goods+said.get('MISC',b'')),('STAT',bytes(stats)),('DOOR',bytes(doors)),('FURN',folk.own_records['FURN']),('LIGH',folk.own_records['LIGH']+bytes(lamps.records)),('NPC_',bytes(folk.npcs)),('CREA',bytes(folk.beasts)),('CELL',group_rooms(made) if made else b''),('WRLD',worlds),('NAVI',index(listed+sheets,ways_out)),('DIAL',said.get('DIAL',b'')),('QUST',needs['QUST']+said.get('QUST',b'')),('PACK',folk.own_records['PACK']),('MESG',needs['MESG'])) if d)
    serial=max(serial,valley.next,SELF|max(ways.numbers.values())+ROOM,*folk.next.values(),talk.info)
    (DATA/esp).write_bytes(plugin(data,(serial&0xffffff)+1,described(title)))
    by_number.rewrite(DATA,((esp,(DATA/esp).read_bytes()),),(BASE,(GAME/'Data'/BASE).read_bytes()));print(f'  {waiting.wait(DATA)} scripts wait until they are needed',flush=True)
    pipboy.write(land,key,title,DATA);draw(g,key,title,DATA);draw(strip,road.world,road.title,DATA)
    if far:make(DATA,esp,(road.world,key))
    # The far land is made from the single pieces, so they are joined only now.
    for file in into_blocks(DATA,esp,(road.world,key)):(DATA/file).unlink()
    report=dict(world=key,plugin=esp,towns=built,meshes=len(stand.jobs),placed=serial-REFS,triangles=tris,no_collision=faults,left_out=dict(stand.skipped),bytes=(DATA/esp).stat().st_size,
                spots={p['name']:[*land.world(p['at']),float(g.z(*land.world(p['at'])))] for p in land.said['places']})
    bundle(campaign)
    (notes(campaign)/'built.json').write_text(json.dumps(report,indent=1));print(f"  {esp} {report['bytes']/1e6:.1f} MB, done in {time.time()-clock:.0f}s",flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('campaign',choices=BOOKS);a.add_argument('towns',nargs='*');a.add_argument('--workers',type=int,default=3);a.add_argument('--near',action='store_true');a.add_argument('--keep',action='store_true',help='keep meshes that are already built');a.add_argument('--look',type=float,help='only draw a rough picture this many units wide');a=a.parse_args();build(a.campaign,a.towns or None,not a.near,workers=a.workers,keep=a.keep,look={'span':a.look} if a.look else None)
