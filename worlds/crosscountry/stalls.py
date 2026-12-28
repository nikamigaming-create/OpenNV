"""Street life. Local salvage, useful furniture and small personal histories.

Place objects on their actual supports. Every ordinary pickup, lock, bed,
chair, vending machine and toolbox is handled by the engine. The trip script
never hands these out again or pretends a scavenging action is a reward.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from .records import rec,sub,ref,P,SELF
from .atlas import REGIONS
from .places import PROPS

# A different pair of notes and possessions at each end of each side road.
# The reader can find either end first. The second document changes the
# meaning of the first and gives the other address a purpose.
POST=(
  ('Pay window','Short a driver',
   "Louis left his lunch here again. Says he can walk to Black Cable with his eyes closed. I said he ought to, with what we pay him.\n\nIf he comes for his wages, give him my share too. Don’t tell him about the job in the east.",
   'Splice crew','An envelope for Lou',
   "Found four sets of prints on the walk back. Three pair of boots and the blunt end of a cane. They stopped at every pole.\n\nTell the clerk at Freight Yard I’m fine. Leave my lunch on the counter."),
  ('Lost and found','Return fare',
   "He left two tickets on the counter. One for Kingman and one for Culvert Nine. I kept the second for him.\n\nThere’s a lady on the platform every morning in a good coat. I don’t know how to tell her we don’t run a bus.",
   'Conductor’s bag','End of service',
   "Gus — You can stop holding the second ticket. I taught her to drive.\n\nP.S. I took your sign down. Four people tried to get on while I was changing a tire."),
  ('Parcel counter','Glass inside',
   "DO NOT RING THE BELL. Every time you hit it the man up on Relay Mesa thinks we’ve got a train coming.\n\nSend the camera back when he’s finished taking pictures of nothing.",
   'Survey negatives','Frame twelve',
   "All that black stuff on the negative isn’t dust. Develop it again, slower. Two headlights in the cut. A third one going east.\n\nThe man at the parcel counter knows how to get these to Ruth."),
  ('Company scale','Mrs. Brick, on account',
   "Put two pounds of corn and a clean shirt in the north bin. Call it spillage on the sheet. Nobody at Deadweight needs to know I used to be her boy.",
   'Scale house tin','Correction to the books',
   "Keep the shirt. I still have your father’s.\n\nTell Hollis at the Amarillo scale I can read my own name upside down and he’s not to dock you again."),
  ('Night collection','Postage due',
   "A letter to my wife came back here today. Address correct. Postage correct. Open and empty.\n\nIf the sorters at Dead Letter are reading this one too, please leave me the envelope.",
   'Undeliverable','All the blue envelopes',
   "Her eyes are going. I read her the mail and she says the answers out loud. She wants him to know she heard every word.\n\nTake the blue ones to the night collection at Tulsa Exchange."),
  ('Dock clerk','Third watch',
   "Two red lamps across the river again. I turned mine off to see what they’d do. One went out. The second stayed on until dawn.\n\nAsk the kids at Intake Row who’s keeping watch.",
   'Ferry locker','A shift change',
   "Mister Bell — We take turns with the lantern. The little one won’t go to sleep until she knows you made it back to Saint Louis Wharf.\n\nYou can stop leaving the light on after midnight now. She can count."),
  ('Lamp check','Clock card 17',
   "Seventeen lamps out. Sixteen back. The boy from Last Shift came in with two and I didn’t have the heart to ask who carried the other one down.",
   'Rescue cache','Take both',
   "Flint says we’re running short again. Take both lamps back to Charleston Works.\n\nIf anybody asks, I came up yesterday and went straight to bed."),
  ('Motor pool intake','Passenger list',
   "The girl they brought in from County Line asked if the driver was all right. Whole room went quiet.\n\nHe drove in here on three wheels with his left hand tied to the door.",
   'Driver’s seat bag','The long way home',
   "To whoever comes for the truck — My hand’s fine. The door latch isn’t. If you can drive a stick with one hand, tell Vic at Fairfax I owe him a wheel.\n\nLeave the ball for Alice."),
)

def letter_id(r,dead):return r.world+0xc000+int(dead)*2
def bin_id(r,dead):return letter_id(r,dead)+1
def anchor(r,dead):return r.world+0xc010+int(dead)*0x10

def definitions(files):
    # Build original containers with a local stock model reference. No
    # merchant, quest or respawn scripts from the model donor are inherited.
    wanted=(0x14bd3,0xfe2f6,0x4525d,0x1eff7,0x1679f6,0x35ea,0x19fa2)
    shapes={}
    for src in files:
        for i,fields in src.named(b'CONT'):
            if i in wanted:shapes[i]=dict(fields)
    notes=bytearray()
    cases=bytearray()
    for r,row in zip(REGIONS,POST,strict=True):
        for dead in (False,True):
            title,heading,copy=row[3*int(dead):3*int(dead)+3]
            stem=r.key+('Relay' if dead else 'Street')
            k=letter_id(r,dead)
            note=sub('EDID',stem+'Letter')+sub('OBND',bytes(12))+sub('FULL',heading)
            notes+=rec('NOTE',k,note+sub('DATA',b'\1')+sub('TNAM',copy.replace('\n','\r\n')))
            model=PROPS[receptacle(r,dead)][0]
            d=shapes[model]
            store=sub('EDID',stem+'Tin')+sub('OBND',d[b'OBND'])+sub('FULL',title)+sub('MODL',d[b'MODL'])
            keepsake=POCKETS[r.number-1][dead]
            for obj,n in ((k,1),(keepsake,1),(0xf,4+r.number if not dead else 13+r.number)):
                store+=sub('CNTO',P('<Ii',obj,n))
            cases+=rec('CONT',k+1,store+sub('DATA',bytes(5)))
    return notes,cases

POCKETS=((0x22107,0x220fc),(0x2210c,0x34067),(0x34062,0x22109),(0x151a0,0x3406c),
         (0x5b63c,0x34067),(0x151a3,0x220fc),(0x22102,0x34051),(0x2210d,0x220fe))
def receptacle(r,dead):
    return (('file','parts'),('case','duffel'),('file','box'),('box','parts'),
            ('file','duffel'),('box','locker'),('parts','duffel'),('file','case'))[r.number-1][dead]

# Object origin above its resting plane, from the placed model in game units.
# The half-unit allowance lets the physics engine settle a loose pickup.
THINGS={
    'pencil':(0x5b63c,.4),'forms':(0x25235,.6),'tackle':(0x22107,.5),
    'kettle':(0x25421,15.4),'mug':(0x3406c,8.2),'cup':(0x3406c,8.2),
    'tea':(0x5b63b,7.9),'pan':(0x3409c,1.7),'bread':(0x3359c,5),
    'steak':(0x293a9,7),'drink':(0x1519e,11.3),'empty':(0x22103,11.3),
    'bar':(0x15197,9.4),'tin':(0x22104,6.8),'bent':(0x5b6ca,7.8),
    'wrench':(0x5b6d0,.65),'lighter':(0x220fc,1.7),'lever':(0x220fe,3.5),
    'glue':(0x2210a,10.8),'switch':(0x22102,4),'sensor':(0x22109,2.5),
    'whiskey':(0x32c75,.3),'ash':(0x34057,.4),'pack':(0x34069,6.4),
    'bear':(0x1f21f,16.2),'ball':(0x2b40b,3.8),'glove':(0x2b410,10.7),
    'bleach':(0x22106,8.9),'sugar':(0x8c551,9.5),'water':(0x151a4,7),
    'saline':(0x34051,1.5),'brace':(0x2210d,5.9),'cash':(0x34067,.4),
    'bottle':(0x5b6ce,.5),'light':(0x5516b,.3),'camera':(0x34062,15.7),
}
LOCAL={
    'stool':(0x157e5,24.1),'urban':(0x1d2c9,20.4),'rest':(0x1d542,33.2),
    'usable':(0x157f2,26.5),'student':(0x6b553,0),'plastic':(0x2700a,34),
    'dustbin':(0x1cccd,.1),'trash':(0x1cf65,.1),'ashcan':(0x1cfe4,.1),
    'vendo':(0x20525,.05),'ammo':(0x22d8c,20.3),'heater':(0x47b31,-1),
}

# Native desk, four objects across alternating rows, the owner's container
# and a detail that connects the two ends of the road. Each row has a
# separate silhouette, inventory and spatial relationship.
WINDOWS=(
    (('forms','pencil','cash','mug','tackle'),'file','plastic'),
    (('glove','pencil','ball','cup','empty'),'duffel','urban'),
    (('camera','forms','pencil','switch','tea'),'box','stool'),
    (('sugar','tin','pencil','forms','bleach'),'parts','student'),
    (('forms','glue','pack','ash','cash'),'file','usable'),
    (('light','sensor','mug','tin','lighter'),'locker','stool'),
    (('lever','switch','mug','tin','sensor'),'file','plastic'),
    (('saline','mug','forms','pencil','brace'),'duffel','rest'),
)
COUNTERS=(
    (('lever','switch','glue','sensor','wrench'),'tires','stool'),
    (('bear','drink','empty','pack','ash'),'case','plastic'),
    (('switch','pencil','forms','sensor','water'),'engine','plastic'),
    (('tackle','mug','cash','tin','pencil'),'case','student'),
    (('forms','pencil','glue','tin','mug'),'file','usable'),
    (('light','pack','ash','bent','switch'),'ammo','stool'),
    (('saline','switch','lighter','water','brace'),'oxygen','usable'),
    (('wrench','tin','glue','ball','glove'),'parts','student'),
)

def object_(key):
    return LOCAL[key] if key in LOCAL else PROPS[key][:2]

def clutter(emit,items,table=False):
    slots=((-26,-8,11),(1,13,22),(26,-12,3)) if table else (
           (-59,4,8),(-25,-10,348),(2,12,26),(28,-11,4),(57,2,351))
    assert len(items)==len(slots)
    for key,(x,y,rot) in zip(items,slots):
        base,z=THINGS[key]
        emit(base,x,y,z+(55.1 if table else 56.1),rot)

@dataclass(frozen=True)
class Group:
    kind:str
    u:int # preferred side and distance from the road
    v:int # preferred distance along street from the junction
    w:int # frontage half width
    h:int # depth half width
    def points(self,r,dead):
        center=r.end_x if dead else r.lane
        # The door and road take priority. Vary the gaps between stalls.
        for jump in range(0,3200,64):
            for offset in ((-jump,jump) if jump else (0,)):
                v=self.v+offset
                if abs(v)<(994 if dead else 480)+self.w or abs(v)>3200:continue
                for sign in (1,-1):
                    side=sign*(1 if self.u>0 else -1)*r.side
                    y=r.town_y+v
                    if not dead and side*r.side<0 and abs(y)<470+self.w:continue
                    for inset in (abs(self.u),610,726,526,834,956,1136):
                        if inset-self.h<397:continue
                        x=center+side*inset
                        yield abs(offset)+int(sign<0)*812+abs(inset-abs(self.u)),x,y,-90*side

def groups(r,dead):
    # Keep plot clues and useful supplies on different sides. The street
    # is open at both ends, so looking back also reveals a new cluster.
    a,b,c,d=(
       (1380,-2140,2720,-1240),(-2630,1230,2150,-1660),(2240,-1410,-2950,1040),
       (2480,-2160,-940,1660),(-1360,2070,-2880,1430),(1830,-1000,2780,-2440),
       (-1680,2480,1050,-2640),(-1250,1740,-2440,2770))[r.number-1]
    side=1 if a>0 else -1
    if dead:
        a,b,c,d=[int(math.copysign(max(1440,abs(n)),n)) for n in (a,b,c,d)]
        side=-side
    yield Group('counter',675*side,a,252,120)
    yield Group('mess',-640*side,b,171,91)
    yield Group('rest',-585*side,c,150,76)
    yield Group('work',745*side,d,181,88)
    yield Group('waste',-592*side,a,86,54)
    yield Group('goods',682*side,c,142,79)
    if not dead:
        yield Group('post',-750*side,d,151,70)
        yield Group('discard',562*side,b,95,48)

def dress(scene,dead,kind,x,y,yaw,z,proof):
    r=scene.r
    idx=r.number-1
    s=1 if yaw==90 else -1
    def pos(a,b,h):return x+b*s,y-a*s,z+h
    def emit(model,a,b,h,turn=0,extra=b''):
        scene.stat(model,*pos(a,b,h),yaw+turn,extra=extra)
    def place(key,a,b,turn=0,lock=None):
        base,h=object_(key)
        extra=b'' if lock is None else sub('XLOC',P('<B19x',lock))
        emit(base,a,b,h,turn,extra)
    def bench(key,items):
        place(key,0,-22)
        clutter(lambda base,a,b,h,t:emit(base,a,b-22,h,t),items,key=='table')
    variety=(r.number+3*dead)%4
    if kind=='counter':
        items,case,chair=(COUNTERS if dead else WINDOWS)[idx]
        # The service canopy has one central pillar. The derelict range
        # roof has three posts and a thin cast footing. Bury the footing
        # below grade and keep the posts behind the counter in both cases.
        if variety in (1,2):emit(0x6020277,-16,-101,0)
        else:emit(0x6036f2e,0,-20,134,-90)
        emit(0x3bf5,-19,-3,139)
        bench('desk',items)
        place(case,-144,-28,180)
        place(chair,0,55,180)
        _,dz=object_(receptacle(r,dead))
        # A named, persistent ordinary container. A controller can take the
        # note and the keepsake individually or leave them where they lie.
        at=pos(138,-17,dz)
        scene.fixed+=ref(anchor(r,dead),bin_id(r,dead),at,yaw+180,
                         name=r.key+('Relay' if dead else 'Street')+'Post',persist=True)
        proof['locker']=[*at,yaw+180]
        proof['view']=[*pos(138,104,12),(yaw+180)%360]
    elif kind=='mess':
        bench('table',(('steak','tin','cup'),('kettle','tea','mug'),('drink','empty','pack'),
                       ('bar','ash','whiskey'))[variety])
        place(('student','plastic','stool','usable')[variety],0,53,180)
        place(('case','box','duffel','parts')[variety],-108,5,180)
        place(('drum','heater','drum','dustbin')[variety],105,-29)
    elif kind=='rest':
        place(('rest','urban','rest','urban')[variety],0,-13)
        place(('trash','case','duffel','ashcan')[variety],107,0,180)
        for i,key in enumerate((('empty','bent'),('glove','ball'),('bear','bottle'),('tin','bread'))[variety]):
            model,h=THINGS[key]
            emit(model,-104+i*27,-10+24*i,h,46+77*i)
    elif kind=='work':
        if not dead or variety in (0,2):
            if dead:place('tool',-69,-6,180)
            else:
                emit(0x15361f,-69,-6,0,180)
                scene.workshops['load']=dict(id=r.world+scene.serial,base=0x15361f,
                                              point=pos(-69,-6,0),view=pos(-69,102,0))
            place('parts',22,16,90)
            place(('locker','engine','ammo','file')[variety],114,-28,180)
        else:
            place('cot',-75,-4,90)
            place('duffel',55,-19,180)
            place('oxygen' if idx==6 else 'stool',133,5,180)
    elif kind=='waste':
        place(('dustbin','trash','ashcan','trash')[variety],-32,-9,180)
        for i,key in enumerate((('empty','tin','bent'),('bottle','pack','tin'),
                                ('empty','bent','bar'),('bread','tin','water'))[variety]):
            model,h=THINGS[key]
            emit(model,6+23*i,(11,-17,19)[i],h,i*87)
    elif kind=='goods':
        first=('tires','vendo','locker','files')[variety]
        place(first,-47,-17,180)
        place(('box','file','trash','parts')[variety],80,-14,180)
    elif kind=='post':
        place(('vendo','steel','rack','engine')[variety],-78,-14,180)
        place(('dustbin','file','case','trash')[variety],9,17,180)
        place(('ammo','box','parts','ammo')[variety],85,-9,180,25 if idx<4 else 50)
    elif kind=='discard':
        place('ashcan',-38,0,180)
        place(('drum','stool','dustbin','box')[variety],40,1,180)
    else:raise ValueError(kind)

def build(scene):
    r=scene.r
    t=scene.terrain
    result=[]
    # Keep furniture off the vehicle paths and out of the standing and
    # return positions, including the blind side of a player-sized locker.
    for dead in (False,True):
        protected=list(scene.landings)+list(scene.sites)
        sign=1 if r.town_y>=0 else -1
        if not dead:
            for u,v in ((470,-1270),(-462,-1920),(478,1900),(-478,597),(-590,950)):
                x,y=r.lane+u*r.side,r.town_y+sign*v
                protected.append((x-137,x+137,y-146,y+146))
        center=r.end_x if dead else r.lane
        city={'groups':{}}
        for g in groups(r,dead):
            for _,x,y,yaw in sorted(set(g.points(r,dead))):
                # Provide space for opening, looting and standing from a
                # bench. Reserve the path, but leave it on the navmesh.
                reach=-1 if x>center else 1
                a,b=x-g.h,x+g.h
                lo,hi=y-g.w,y+g.w
                if g.kind=='counter':
                    rear=287 if (r.number+3*dead)%4 in (1,2) else 182
                    if reach>0:a=x-rear
                    else:b=x+rear
                l,h=min(a,x+reach*(g.h+55)),max(b,x+reach*(g.h+55))
                if any(xx< h+18 and xx2>l-18 and yy<hi+18 and yy2>lo-18
                       for xx,xx2,yy,yy2 in protected):continue
                if any(abs(t.ground(i,j)-r.town_z)>1 for i in (a,x,b) for j in (lo,y,hi)):continue
                scene.sites.append((a,b,lo,hi))
                protected.append((l,h,lo,hi))
                scene.landings.append((l,h,lo,hi))
                city['groups'][g.kind]=[x,y,r.town_z,yaw]
                # Connect the two pedestrian verges, including desks beyond
                # the turnaround. Clip occupied tiles after final dressing.
                scene.path((center+x)/2,y,r.town_z,abs(x-center)+416,2*g.w+512,
                           lambda px,py:abs(t.ground(px,py)-r.town_z)>4)
                dress(scene,dead,g.kind,x,y,yaw,r.town_z,city)
                break
            else:raise ValueError((r.number,dead,g,'no level street frontage'))
        result.append(city)
    scene.stalls=result
