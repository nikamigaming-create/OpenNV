"""Build one optional world from the player's own games: python -m worlds.classic.build fallout-1 [towns...]"""
import argparse,json,math,re,time
import numpy as np
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from ..names import MAKER,NEW,SOUTH
from ..crosscountry.records import sub,rec,group,ref,marker,children,P
from .source import Land,Export,EXPORT,M,PX,output,page
from .target import BASE,GAME,MASTERS,OWN as SELF,notes
from .ground import ground,distant,join,CELL,SEA
from . import alive,california,gates,pipboy,far as sky
from .. import options
from .litter import scatter,arrival
from .wild import Wild,outskirts,pockets,country,lines
from .paint import Painter
from .town import Stand,write
from .growth import plant,forms
from .people import Folk
from .speech import Speech
from . import by_number,junktown,owned
from .paths import Paths
from .chart import header,draw
from ..crosscountry.navigation import index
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
    said+=header(g,key)+sub('INAM',0x8809d)+sub('DATA',b'\0')+sub('NAM0',P('<2f',-g.hx*CELL,-g.hy*CELL))+sub('NAM9',P('<2f',g.hx*CELL,g.hy*CELL))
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
    folder=output(campaign);esp=BOOKS[campaign][0];pack=folder/(Path(esp).stem+' - Main.bsa')
    if not (folder/esp).is_file():raise RuntimeError(f'Build {campaign} first')
    return esp,{r:f for f in folder.rglob('*') if f.is_file() for r in [f.relative_to(folder)] if (f!=pack if loose else not pack.exists() or r.parts[0] not in PACKED)}
PACKED=('meshes','textures')
def bundle(campaign):
    """Thousands of small models and pictures in one archive. The game and the installer both open it far sooner."""
    from .archive import write as archive
    folder=output(campaign);pack=folder/(Path(BOOKS[campaign][0]).stem+' - Main.bsa');files={str(f.relative_to(folder)):f for p in PACKED for f in (folder/p).rglob('*') if f.is_file()};n,kept=archive(pack,files,3)
    print(f'  {pack.name}: {n} files, {kept} different, {pack.stat().st_size/1e6:.0f} MB',flush=True)

def build(campaign,only=None,far=True,workers=6,look=None,keep=False):
    esp,key,title,gateway=BOOKS[campaign];DATA=output(campaign);clock=time.time();land=Land(campaign);entry=join(land,GATES[campaign])[[0,6]];g=ground(land,key);print(f'{title}: land {time.time()-clock:.0f}s',flush=True)
    painter=Painter(DATA);stand=Stand(key,painter,DATA,DATA/'meshes/FCWorlds'/key if keep else None);maps=EXPORT/campaign/'maps';middle=land.said['middle'];built=[]
    x=Export(campaign,'sites');folk=Folk(campaign,key,SELF);paths=Paths(SELF|0x340000,WORLD,g,CELLS)
    talk=Speech(campaign,key,SELF,folk.items,folk.things) if campaign==junktown.TOWN else None;junk=junktown.Junktown(talk,folk,SELF) if talk else None;kept=[]
    def site(t):
        s=land.said['sites'][t['site']];return (*land.world(s['at']),s['level']*M),(0,0,0)
    stand.put(x,site)
    for place in land.said['places']:
        if place['under'] or not place['ways']:continue
        stem=place['ways'][0]['map'].split('/')[-1].split('.')[0];files=sorted(maps.glob(page(place['ways'][0])))
        if not files or only and place['name'] not in only:continue
        x=Export(campaign,files[0].stem);origin=(*land.world(place['at']),g.level[place['name']]*8.);doors={o['serial'] for o in x.objects if o['door']};first=len(stand.refs)
        stand.floors(x,g,origin,middle);stand.put(x,lambda t:(origin,middle),(),folk.cupboards(x),doors);town=junk if stem in junktown.MAPS else None
        if town:junk.map=stem
        known=folk.settle(x,origin,middle,town);kept+=[(first,len(stand.refs))] if town else []
        if town:run=owned.scripts(campaign,stem);junk.stock+=[g_ for o in x.objects if run.get(o['script'])=='killstor' for g_ in folk.goods(o['inventory'])]
        paths.town(x,origin,middle,name=place['name']);built.append(place['name']);print(f"  {place['name']}: {len(stand.jobs)} meshes, {len(stand.refs)} placed, {len(known)} by name, {time.time()-clock:.0f}s",flush=True)
    if look:
        from .glance import picture
        for place in land.said['places']:
            if place['name'] in built:picture(stand,g,DATA,np.array([*land.world(place['at']),g.level[place['name']]*8.+200]),EXPORT/campaign/f"glance-{place['name']}.jpg",**look)
        return
    folder=DATA/'meshes/FCWorlds'/key;jobs=[(n,folder/(n+'.nif'),m,s) for n,(m,s,_) in stand.jobs.items() if m is not None];faults=[];tris=0
    with ProcessPoolExecutor(workers) as pool:
        for name,size,fault,t,parts in pool.map(write,jobs,chunksize=8):
            tris+=t
            if fault:faults.append((name,fault))
    print(f'  {len(jobs)} mesh files, {tris} triangles, {len(faults)} without collision, {time.time()-clock:.0f}s',flush=True)
    ids={};stats=bytearray()
    for n,(name,(_,_,box)) in enumerate(stand.jobs.items()):
        ids[name]=MODELS+n;stats+=rec('STAT',ids[name],sub('EDID',name)+sub('OBND',P('<6h',*box))+sub('MODL',f'FCWorlds\\{key}\\{name}.nif'))
    assert MODELS+len(ids)<REFS
    loose=defaultdict(bytearray);taken=defaultdict(list);serial=REFS
    # The country between the towns, set round everything the old maps already put down.
    road=california.Road(campaign);strip=california.Strip(road);ways=gates.spots(road,land,g,strip,entry);known=forms();wild=Wild(g,known,4400+len(campaign)+int(campaign[-1]),[(x,y) for name,(x,y,z),*_ in stand.refs if '_cell_' not in name])
    for x,y in [p[:2] for w in ways if w[0]==key for p in w[1:4]]:j,i=wild.at(x,y);wild.full[max(0,j-14):j+15,max(0,i-14):i+15]=True
    cities=outskirts(wild,campaign);stops=pockets(wild);open_=country(wild);poles=lines(wild);wild.settle()
    for x,y in wild.fields:paths.field(x,y,24*M,wild.full)
    print(f'  outdoors: {len(wild.refs)} things, {len(wild.live)} living, {len(wild.crates)} boxes, {poles} poles, stops {stops}, open country {open_}, streets {cities}, missing {sorted(wild.missing)}, {time.time()-clock:.0f}s',flush=True)
    streets=scatter(paths,stand.refs)
    walks,listed=paths.bake();print(f'  {sum(map(len,paths.sheets.values()))} path triangles in {len(walks)} squares, most in one {max(map(len,paths.sheets.values()))}, {time.time()-clock:.0f}s',flush=True)
    for c,raw in walks.items():loose[c]+=raw
    def put(form,x,y,z,yaw,scale,kind='REFR',tilt=(0,0),extra=b''):
        nonlocal serial
        loose[(math.floor(x/CELL),math.floor(y/CELL))].extend(ref(serial,form,(x,y,z),yaw,scale=round(scale,4),kind=kind,pitch=tilt[0],roll=tilt[1],extra=extra));serial+=1
    for n,(name,(x,y,z),yaw,scale,use) in enumerate(stand.refs):
        form=ids[name];owner=sub('XOWN',junk.sides['Town']) if use and any(a<=n<b for a,b in kept) else b''
        if use and use[0]=='box':form=folk.box(f'{name}_{serial&0xffffff:x}',use[1],f'FCWorlds\\{key}\\{name}.nif',stand.jobs[name][2],use[2])
        elif use:form,z=use[1],z+6
        put(form,x,y,z,yaw,1. if use and use[0]=='thing' else scale,extra=owner)
        if '_cell_' not in name:taken[(int(x//1400),int(y//1400))].append((x,y))
    def used(x,y,far):
        if wild.full[wild.at(x,y)]:return True
        i,j=int(x//1400),int(y//1400);return any((x-a)**2+(y-b)**2<(far*M)**2 for p in (-1,0,1) for q in (-1,0,1) for a,b in taken.get((i+p,j+q),()))
    for form,(x,y,z),yaw,kind,_ in folk.loose:put(form,x,y,z,yaw,1.,kind)
    print('  living in the towns:',dict(folk.count),'not carried over:',dict(folk.lost.most_common(12)),'no such item here:',folk.missing,flush=True)
    for form,x,y,z,yaw,scale,_,tilt in wild.refs:put(form,x,y,z,yaw,scale,tilt=tilt)
    for form,x,y,yaw in wild.crates:put(form,x,y,float(g.z(x,y))+2,yaw,1.)
    for kind,form,x,y,yaw in wild.live:put(form,x,y,float(g.z(x,y))+12,yaw,1.,kind)
    for row in streets:put(*row)
    before=serial
    for row in plant(g,used):put(*row)
    print(f'  {serial-before} plants, rocks and wrecks, {time.time()-clock:.0f}s',flush=True)
    fixed=bytearray();spots=SELF|0x1100
    for n,place in enumerate(land.said['places']):
        x,y=arrival(paths,streets,place['name'],land.world(place['at']));z=float(g.z(x,y))+40;fixed+=marker(spots+n,place['name'],(x,y,z),icon=1 if not place['under'] else 5,name=f'{key}Mark{n:02}')
    valley=california.build(road,strip,SELF|0x210000)
    variables,scripts,acts,yard,held=gates.records(road,ways,SELF,strip);gates.functions(road,valley,DATA,esp)
    said=junktown.speak(talk,junk,DATA,esp) if junk and junk.where else {};needs=alive.records(key,title,SELF|0xc00);page=options.records(key,title,SELF|gates.OPTIONS)
    if said:fixed+=b''.join(junk.people);junktown.keep(junk,notes(campaign),dict(GLOB=variables+needs['GLOB']+page['GLOB'],CONT=bytes(folk.boxes),QUST=needs['QUST']),SELF)
    side=defaultdict(bytearray)
    for x,y,raw in valley.loose:side[(math.floor(x/CELL),math.floor(y/CELL))]+=raw
    worlds=yard+worldspace(road.world,road.title,strip,SELF|0x200000,SELF|0x201000,valley.fixed+held[road.world],side)+worldspace(key,title,g,WORLD,CELLS,fixed+held[key],loose)
    if valley.missing:print('  not in this load order:',sorted(valley.missing))
    data=b''.join(group(t,0,d) for t,d in (('GLOB',variables+needs['GLOB']+page['GLOB']+said.get('GLOB',b'')),('FACT',said.get('FACT',b'')),('RACE',folk.own_records['RACE']),('SCPT',scripts+needs['SCPT']),('ACTI',acts),('ARMO',folk.own_records['ARMO']),('CONT',bytes(folk.boxes)+said.get('CONT',b'')),('MISC',page['MISC']+said.get('MISC',b'')),('STAT',bytes(stats)),('FURN',folk.own_records['FURN']),('LIGH',folk.own_records['LIGH']),('NPC_',bytes(folk.npcs)),('CREA',bytes(folk.beasts)),('WRLD',worlds),('NAVI',index(listed)),('DIAL',said.get('DIAL',b'')),('QUST',needs['QUST']+said.get('QUST',b'')),('PACK',folk.own_records['PACK']),('MESG',needs['MESG'])) if d)
    serial=max(serial,valley.next,SELF|0x342000,*folk.next.values(),talk.info if talk else 0)
    (DATA/esp).write_bytes(plugin(data,(serial&0xffffff)+1,described(title)))
    by_number.rewrite(DATA,((esp,(DATA/esp).read_bytes()),),(BASE,(GAME/'Data'/BASE).read_bytes()))
    pipboy.write(land,key,title,DATA);draw(g,key,title,DATA);draw(strip,road.world,road.title,DATA)
    # Distant shapes: everything big enough to be seen past the loaded squares.
    big={n:folder/(n+'.nif') for n,(_,_,b) in stand.jobs.items() if '_floor_' not in n and '_cell_' not in n and b[5]-b[2]>1.6*M and max(b[3]-b[0],b[4]-b[1],b[5]-b[2])>3.2*M};own=sky.ours(big,DATA);theirs=sky.stock([q[6] for q in wild.refs if q[6] and not re.search('trees/|effects/|fence/|playground/|streetdressing/',q[6])]+['architecture/suburban/houseruined01'])
    seen=[(own[n],x,y,z,yaw,scale) for n,(x,y,z),yaw,scale,use in stand.refs if own.get(n) and not use]+[(theirs[n],x,y,z,yaw,scale) for _,x,y,z,yaw,scale,n,_ in wild.refs if n and theirs.get(n)]
    print('  distant tiles, triangles, most in one, left out:',sky.write(key,DATA,seen),len(seen),f'things, {time.time()-clock:.0f}s',flush=True)
    if far:distant(strip,DATA,((4,24,12),(8,32,16),(16,32,32)));print(f'  {distant(g,DATA)} distant tiles, {time.time()-clock:.0f}s',flush=True)
    report=dict(world=key,plugin=esp,towns=built,meshes=len(stand.jobs),placed=serial-REFS,triangles=tris,no_collision=faults,left_out=dict(stand.skipped),bytes=(DATA/esp).stat().st_size,
                spots={p['name']:[*land.world(p['at']),float(g.z(*land.world(p['at'])))] for p in land.said['places']})
    bundle(campaign)
    (notes(campaign)/'built.json').write_text(json.dumps(report,indent=1));print(f"  {esp} {report['bytes']/1e6:.1f} MB, done in {time.time()-clock:.0f}s",flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('campaign',choices=BOOKS);a.add_argument('towns',nargs='*');a.add_argument('--workers',type=int,default=3);a.add_argument('--near',action='store_true');a.add_argument('--keep',action='store_true',help='keep meshes that are already built');a.add_argument('--look',type=float,help='only draw a rough picture this many units wide');a=a.parse_args();build(a.campaign,a.towns or None,not a.near,workers=a.workers,keep=a.keep,look={'span':a.look} if a.look else None)
