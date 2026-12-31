"""The first two walks of the old games, by hand: out of Vault 13 to Shady Sands, and from Arroyo to Klamath.

The old maps begin and end at the towns; what lies between is ours. Each stop here stands once in the whole land and
has a reason to be there. Everything is a reference to the player's own New Vegas. Every road also gets ground that
people know how to walk on, so that a companion can follow and an enemy does not give up.
"""
import math
import numpy as np
from .source import M
from .wild import CARS,CLIFF,CAMPER,TRUCK,BUS,TENT,FIRE,BAGS,SUITCASE,DEAD,RAIDERS

ANYWHERE=-1e4                                        # a place without an old map on the land keeps nothing clear round it
BANK=520                                             # units from the middle of a road to where a stop begins
STEP,WIDE=9,13                                       # metres between two patches of a road's paths, and how far each reaches
RAT,MOLE_RAT,GECKO,SCORPION,COYOTE=0x14f3ff,0x14f404,0x14f47c,0x14f475,0x104162      # small ones: nobody has more than a pistol yet
BAG,MEDICINE=0x167992,0x167994                       # duffle bags of New Vegas that fill with early finds

BONES='clutter/skeleton/'
REMAINS='nvdlc03/clutter/nvdlc03skeletonstatic'      # the only whole skeleton without joints: the others fly apart when they touch anything
RIBS,HORNS='clutter/skeleton/brahminribcage','clutter/skeleton/brahminskull'
PAINTED='nvdlc02/clutter/skeleton/nvdlc02paintedbrahminskull'
CONE,CHAIR,ROCKER='clutter/office/trafficcone01','furniture/chair01','furniture/chair03'
UMBRELLA,TELEVISION,TUB='clutter/umbrella','furniture/suburban/tvsetdirty','clutter/bathroom/bathtub01'
TROLLEY,PICK,LANTERN='clutter/junk/shoppingcart01','clutter/pick_axe/nv_pickaxe','clutter/graves/gravelantern'
GRAVES,OPEN_GRAVE=['clutter/graves/grave0'+n for n in ('1c','2b','3d')],'clutter/coffin/nv_opengrave'
BARRIER='architecture/paradisefalls/parkinglot/jerseybarricade0%d'
BOULDER,STONE='landscape/rocks/boulder/nvboulder01','landscape/rocks/boulder/nvbouldersm'
BILLBOARD,MACHINE='clutter/billboards/billboard08b','clutter/vendingmachine/vendingmachinestatic'
DUMMIES,RAIL=['clutter/mannequins/mannequin0%d'%n for n in (2,5,7)],'clutter/fence/fencepickburntmid02'
IDOL,TOTEM='clutter/mannequins/mannequin04','nvdlc02/clutter/nvdlc02_totemwhitelegs/nvdlc02_totemwhitelegs'
HIDE,MATTRESS='nvdlc02/clutter/nvdlc02_bighornerhidebed','furniture/bedmattress01static'
STALKS=['landscape/plants/wastelandfungusstalk0%d'%n for n in (1,3,4)]

class Stop:
    """A spot beside a road. ``u`` runs along the road and ``v`` away from it, both in units."""
    def __init__(self,wild,x,y,yaw):
        self.wild,self.x,self.y,self.yaw=wild,x,y,yaw;r=math.radians(yaw);self.across,self.away=math.cos(r),math.sin(r)
    def at(self,u,v):
        v+=BANK
        return self.x+u*self.across+v*self.away,self.y+v*self.across-u*self.away
    def put(self,name,u,v,turn=0,**k):
        return self.wild.put(name,*self.at(u,v),self.yaw+turn,**{'gap':0,'lean':260,'town':ANYWHERE,**k})
    def small(self,name,u,v,turn=0,**k):
        """Something that lies on the ground, however close to the next thing."""
        return self.put(name,u,v,turn,force=True,sink=0,**k)
    def rest(self,u,v,turn=0):
        """Somebody who lay down here long ago, on their back."""
        ground=float(self.wild.g.z(*self.at(u,v)))
        return self.put(REMAINS,u,v,turn,force=True,z=ground+9,tilt=(-90,0))
    def box(self,form,u,v,turn=0):self.wild.crates.append((form,*self.at(u,v),self.yaw+turn))
    def live(self,form,*spots,people=False):
        for n,(u,v) in enumerate(spots):
            self.wild.live.append(('ACHR' if people else 'ACRE',form[n%len(form)] if people else form,*self.at(u,v),self.yaw+130*n))
        self.wild.fields.append(self.at(*spots[0]))

def queue(s):
    """The brochure said to queue behind the cones. Three did, and the vault had shut."""
    for n in range(6):s.small(CONE,-900+n*330,145+190*(n%2),20*n)
    s.small(CHAIR,-560,250,90);s.rest(-540,150,90)
    s.rest(40,235,78);s.box(SUITCASE,150,300,15)
    s.small(UMBRELLA,640,250);s.small(ROCKER,600,260,95);s.small(TELEVISION,700,190,250)
    s.put(CAMPER,300,1050,8)

def larder(s):
    """Somebody's shopping, somebody's brahmin, and the rats that found both."""
    s.small(TROLLEY,-260,330,40);s.small(TROLLEY,-160,420,205,tilt=(0,88))
    s.small(RIBS,120,460,20,scale=1.6);s.small(HORNS,260,520,70,scale=1.6)
    s.put(BOULDER,-620,760,30,scale=1.2);s.put(DEAD,520,900,10)
    s.box(BAG,-330,470,80);s.live(RAT,(60,560),(330,620),(-90,690))

def drive_in(s):
    """The last picture show: five cars before a billboard, and nobody drove home."""
    s.small(BILLBOARD,0,2050,0)
    for n,u in enumerate((-1150,-600,-40,530,1100)):s.put(CARS[n%4],u,900+60*(n%2),(4,-3,1,-6,3)[n],lean=300)
    s.rest(-320,760,165);s.small(MACHINE,1520,1200,-60);s.box(MEDICINE,-330,840,30)

def caravan(s):
    """A trader who trusted the short cut."""
    s.put(TRUCK,-200,520,84,lean=320);s.small(RIBS,520,430,15,scale=1.7);s.small(HORNS,620,350,-40,scale=1.7);s.small(RIBS,820,610,130,scale=1.6)
    s.small(MATTRESS,210,700,60);s.box(BAG,330,560,200);s.put(STONE,900,900,0,scale=2.2);s.live(SCORPION,(560,650),(760,820))

def burials(s):
    """He dug four graves for his partners and himself. Nobody was left to fill in the last."""
    for n,name in enumerate(GRAVES):s.small(name,-420+n*250,560,(3,-5,2)[n])
    s.small(OPEN_GRAVE,420,560,2);s.small(PICK,560,480,70);s.small(LANTERN,330,440);s.rest(470,760,-70)
    s.put(DEAD,-60,1000,120,scale=1.15);s.live(COYOTE,(-250,1150),(320,1250))

def toll(s):
    """A road tax, as raised by two men, a bathtub and no road worth the name."""
    for n in range(4):s.small(BARRIER%(n+1),-420+n*270,130,90+(5,-8,3,11)[n])
    s.small(TUB,560,300,20);s.small(BAGS,-300,420,6);s.put(TENT,150,1050,185);s.small(FIRE,60,640);s.small(CHAIR,220,600,-60)
    s.box(BAG,-120,860,10);s.live(RAIDERS,(150,480),(-140,600),people=True)

def scarecrows(s):
    """The first field that Shady Sands gave up. The crows are not afraid of shop dummies, and nor was the frost."""
    for n,(u,v) in enumerate(((-420,640),(180,980),(520,560))):s.small(DUMMIES[n],u,v,(170,215,120)[n]);s.small(HORNS,u+30,v-60,40*n)
    for n in range(7):s.small(RAIL,-760+n*250,300,(2,-3,4,0,-6,3,1)[n])
    s.small(TUB,-60,520,85);s.box(BAG,300,700,140)

def shrine(s):
    """Where Arroyo ends. The tribe left the Vault Dweller here, as well as it could remember him."""
    s.small(CHAIR,0,560,180);s.small(IDOL,0,640,180)
    for n,u in enumerate((-330,-170,170,330)):s.small(PAINTED,u,520+abs(u)//4,180+(20,8,-8,-20)[n],scale=1.4)
    s.put(TOTEM,-620,820,150);s.small(LANTERN,-90,450);s.small(LANTERN,90,450);s.box(MEDICINE,60,760,180);s.put(BOULDER,480,1050,75,scale=1.4)

def trapper(s):
    """The trapper went to look at his snares. So did the geckos."""
    s.put(TENT,-260,760,170);s.small(FIRE,150,560);s.small(HIDE,340,690,25);s.small(HIDE,470,540,80);s.rest(30,980,40)
    s.box(BAG,-60,640,60);s.live(GECKO,(420,900),(160,1080))

def machine(s):
    """It took his coin. He shook it. It fell."""
    s.small(MACHINE,0,520,12,tilt=(-84,0));s.rest(20,400,0);s.small(TROLLEY,330,470,130)
    s.put(CARS[1],-560,640,65);s.box(SUITCASE,300,640,-20);s.live(MOLE_RAT,(200,900),(-250,1000))

def bus_stop(s):
    """The Klamath coach is a little late."""
    s.put(BUS,-900,700,95,lean=320)
    for n,u in enumerate((0,130,260)):s.small(CHAIR,u,330,180+(0,6,-9)[n])
    s.rest(132,240,185);s.small(UMBRELLA,250,350);s.small(CONE,-140,250);s.box(SUITCASE,330,420,170)

def dripping(s):
    """Where the caves breathe out, something grows that needs no sun."""
    for n,(u,v) in enumerate(((-300,420),(-120,620),(140,460),(330,700),(40,860))):s.small(STALKS[n%3],u,v,70*n,scale=1.5+.2*(n%3))
    s.put(BOULDER,-560,700,140,scale=1.3);s.put(STONE,520,480,20,scale=2.);s.small(BONES+'skull',210,560,40)

# Which road of the land, named by the towns at its ends, and what stands how many metres along it on which side.
WALKS={'fallout-1':((('Vault 13','Shady Sands'),((55,1,queue),(170,-1,larder),(290,1,drive_in),(410,-1,caravan),(520,1,burials),(625,-1,toll),(755,1,scarecrows))),),
       'fallout-2':((('Arroyo','Klamath Toxic Caves'),((135,1,shrine),(225,-1,trapper),(315,1,machine),(400,-1,dripping))),
                    (('Klamath Toxic Caves','Klamath'),((40,1,bus_stop),)))}

def road_between(land,start,end):
    """The points of the old road from one town to another, in units."""
    at={p['name']:tuple(p['at']) for p in land.said['places']}
    for road in land.said['roads']:
        ends=tuple(road[0]),tuple(road[-1])
        if ends==(at[start],at[end]):return np.array([land.world(p) for p in road])
        if ends==(at[end],at[start]):return np.array([land.world(p) for p in road[::-1]])
    raise ValueError(f'No old road from {start} to {end}')

def walked(points,far):
    """The spot ``far`` units along a road, and the way it runs there."""
    legs=np.hypot(*np.diff(points,axis=0).T);marks=np.r_[0,np.cumsum(legs)];n=min(len(legs)-1,int(np.searchsorted(marks,far,'right')-1))
    way=points[min(len(points)-1,n+3)]-points[max(0,n-2)]
    return points[n]+(points[n+1]-points[n])*((far-marks[n])/max(1,legs[n])),way

def length(points):return float(np.hypot(*np.diff(points,axis=0).T).sum())

def mouths(wild,places):
    """The rock round the caves. Nothing of the old maps lies there, so the hill about the opening is ours too."""
    from .mouths import BEFORE
    for (x,y,_),yaw in places:
        for far in range(-200,int(BEFORE)+900,120):
            r=math.radians(yaw);j,i=wild.at(x+far*math.sin(r),y+far*math.cos(r));wild.full[j-3:j+4,i-3:i+4]=True
        shoulders=yaw+42,yaw+318
        wild.ring(x,y,CLIFF,7,11,44,(.9,1.4),lean=1700,arc=shoulders,gap=-150,town=ANYWHERE)
        wild.ring(x,y,[BOULDER,STONE],9,8,40,(.8,1.9),arc=shoulders,gap=0,town=ANYWHERE)
        wild.ring(x,y,[DEAD],3,12,34,(.8,1.2),arc=(yaw+25,yaw+90),gap=0,town=ANYWHERE)
        wild.ring(x,y,[STONE],5,14,34,(.8,1.6),arc=(yaw-90,yaw-25),gap=0,town=ANYWHERE)

def walks(wild,campaign,places):
    """Set the stops down before anything else takes their room. ``places``: where each cave opens, and which way."""
    luck,wild.rng=wild.rng,np.random.default_rng(1997 if campaign=='fallout-1' else 1998);mouths(wild,places);made=[]
    for ends,stops in WALKS[campaign]:
        points=road_between(wild.g.land,*ends)
        for metres,side,stop in stops:
            (x,y),way=walked(points,metres*M);yaw=math.degrees(math.atan2(-way[1],way[0]))+(0 if side>0 else 180);s=Stop(wild,x,y,yaw)
            wild.pad(*s.at(0,700),17);before=len(wild.refs);stop(s);made.append((stop.__name__,len(wild.refs)-before))
    wild.rng=luck;return made

def paths_along(paths,wild,places):
    """Ground to walk on along every old road and before every cave."""
    for road in wild.g.land.said['roads']:
        points=np.array([wild.g.land.world(p) for p in road])
        for far in np.arange(0,length(points),STEP*M):
            (x,y),_=walked(points,far);paths.field(x,y,WIDE*M,wild.full)
    for (x,y,_),yaw in places:
        r=math.radians(yaw);paths.field(x+1500*math.sin(r),y+1500*math.cos(r),70*M,wild.full,town=ANYWHERE)
