"""Street plans. Coordinates are offsets from the market or the turnaround.

A positive U is always toward the end of town. Native doors, props, actors
and paths use actual pavements. The yard and terminal districts use a single
level street, even where the bypass rises in the next exterior cell.
"""
import math
from .atlas import REGIONS
from .dialogue import person
from .records import *
from .identity import lead,actor,device
from .stories import JOBS
from .gates import CACHE,DEPOT,REPORT,SUPPLY,STASH

# Offsets to the entry slab or lowest intact footing, measured from the native
# local-space origin. Conservative footprints keep pedestrians away from walls.
KIT={
 # name: base, z, x radius, y radius
 # WaterTower01 has its concrete footing tops at local z -668. Only
 # the upper 54 units of those four foundations belong above ground.
 'water':(0x105cbb,-3,262,148),'tower':(0x154b5,722,625,640),
 'mill':(0x10515e,-2,130,135),'silo':(0x8f248,-3,254,254),
 'barn':(0x8f249,-5,446,819),'church':(0x3e5de,-5,420,776),
 'house':(0x911a9,298,382,506),'house2':(0x9df9b,298,382,506),
 'burned':(0x15467,171,504,419),'bombed':(0x1d401,134,468,412),
 'cafe':(0x367da,186,373,765),'pump':(0xbaf4e,-2,689,468),
 'gas':(0xbaf4f,1,680,527),'motel':(0xcb163,-3,912,2075),
 'clinic':(0x6014ae6,-2,363,384),'court':(0x341e3,-3,832,768),
 'intake':(0x42790,91,166,237),
 'shed':(0xeac2f,0,410,586),'office':(0xeac2d,-2,488,685),
 'hall':(0xeac2e,4,1072,604),'station':(0xe6750,0,518,573),
 'signal':(0xe62a2,0,285,375),'train':(0x11fc09,0,137,719),
 'carriage':(0x7d323,0,137,574),'engine':(0x12060d,0,137,719),
 'freight':(0xbafe6,-3,508,191),'truck':(0x17150c,0,304,132),
 'lorry':(0x17150d,0,304,132),'fire':(0x14eb51,7,391,126),
 'motor':(0x17221b,6,395,128),'tin':(0x225e8,51,229,102),
 'blue':(0x225fe,55,277,104),'coach':(0x225e4,137,132,454),
 'hoist':(0x8b5bf,0,217,217),'boiler':(0x8b5c2,-1,233,188),
 'plant':(0x8b5ba,0,405,142),'bench':(0x75005,17.2,62,44),
 'camp':(0x13e3fe,3,37,32),
 'crate':(0x137bd9,57,46,89),'crates':(0x10ac4b,0,54,54),
 'drum':(0x47b31,-1,33,33),'tires':(0x3ddba,55,91,188),
 'shell':(0x225e2,140,147,231),'lamp':(0x1f970,-8,33,33),
 'scrap':(0x1e009,0,37,37),'bed':(0x15849,6,75,79),
 'firepit':(0x1dd62,-1,33,33),'pole':(0x22609,-6,33,33),
 'fountain':(0xabf66,48,16,22),'booth':(0x6482a,-2,195,112),
 'canopy':(0x64849,-2,133,126),'shelter':(0x14a8b,-2,190,114),
 'bus':(0x14f32,1,263,139),'awning':(0x36c02,158,156,357),
 'coupe':(0x25fdc,-2,141,69),'stack':(0x469d2,52,278,106),
 'dolly':(0xd7068,-2,41,80),'bike':(0x77b45,36,74,27),
 'rack':(0x40c41,53,99,147),'cargo':(0xce9a6,47,303,114),
 'oil':(0x47b34,-1,264,288),
 'bin':(0x9b595,-2,55,90),'pushcart':(0x96bc0,-1,28,54),
 'polelight':(0x109ca9,-5,35,35),'stop':(0x153ed,-2,22,10),
 'trolley':(0x10a713,-3,87,179),
}
# Each plan protects the north-south delivery street, the transverse saddle
# and the east/west approach from the dead end. No foundation platforms.
HUB=(
 [('pump',-1620,1800,-90),('water',-1190,2870,0),('mill',-2040,3090,60),
  ('train',-2130,-2250,180),('carriage',-2130,-950,180),('station',-1280,-2050,180),
  ('freight',-1360,-3230,-6),('clinic',1420,1910,180),('hoist',1200,2820,0),
  ('cafe',1450,-1880,0),('lorry',1810,-3110,-9),('tin',1010,-3080,90),
  ('crates',1720,885,30),('tower',1450,3910,30),('truck',-1340,865,-9)],
 [('motel',-1650,-420,180),('gas',1370,-1720,90),('hoist',2150,-2540,0),
  ('motor',1020,-3460,68),('lorry',1600,-3020,85),('blue',980,-2750,82),
  ('cafe',1640,1830,180),('fire',1580,3310,87),('water',-1410,2710,90),
  ('mill',-1860,3010),('burned',-1260,-3480,180),('tires',1880,-740,8)],
 [('station',-1330,1810,0),('train',-2060,2860),('carriage',-2060,1544),
  ('carriage',-2060,392),('carriage',-2060,-760),('engine',-2060,-2076,180),
  ('signal',-1280,-1130,0),('water',-1250,-2040,0),('house',1620,1560),
  ('cafe',1480,-1950),('intake',1370,3010,90),('freight',1620,-3280,2),
  ('crates',1190,-988),('lorry',1010,2350,0)],
 [('barn',-1710,2040,180),('silo',1480,1250),('silo',1480,1780),
  ('silo',1480,2310),('silo',2020,2310),('mill',902,2850),
  ('tower',1550,-1850),('truck',1410,-3010,3),('house',-1560,-1640),
  ('clinic',-1500,-3150,180),('water',-1680,3450),('mill',-1510,3860),
  ('intake',1420,-705,90),
  ('freight',1530,3190,-3),('plant',-1670,878,180)],
 [('hall',-1510,-1705,90),('pump',-1550,1850,-90),('church',1630,2020,0),
  ('cafe',1410,-2190,180),('truck',1350,-929,-4),('lorry',1360,3370,76),
  ('motor',1790,3250,86),('crates',-974,1170),('water',-900,-3370),
  ('burned',-1850,-3260),('house',-1550,3270,180),('mill',-910,3490)],
 [('tower',-1570,-1850),('intake',-1100,-3150,-90),('water',-1670,-2920),('water',-1670,-3330),
  ('clinic',-1600,3080),('hoist',-1150,4120),('train',1920,-2980),
  ('carriage',1920,-1660),('signal',1120,-1450),('lorry',1240,-2600,90),
  ('pump',1510,1670,90),('plant',1480,2770),('boiler',1660,3370),('mill',-1850,4000)],
 [('church',-1560,-1740),('clinic',1400,1340),('house',1400,2500,180),
  ('house2',1400,3630),('shed',-1560,1810),('plant',-1250,2630),
  ('signal',1270,-1400),('engine',1920,-1580),('carriage',1920,-2880),
  ('tower',-1380,3540),('pump',-1420,-3250,0),('crates',923,-2850)],
 [('pump',-1470,1560,-90),('shed',-1450,-1780),('fire',-1780,-3330,-87),
  ('motor',-1200,-3210,-90),('freight',1590,1260),('freight',1590,1740),
  ('lorry',1050,2680,78),('truck',1490,2810,83),('motor',1910,2650,85),
  ('court',1580,-1990),('house',1540,-3370),('mill',1150,3630),('tin',-1750,-920,15)],
)
END=(
 [('water',-1120,1630),('clinic',-1170,-1530),('plant',1280,-1190,90),
  ('water',-1120,2070),('hoist',1210,1530),('burned',1090,2460),('lorry',-1210,-2650,6)],
 [('coach',-1290,-1270,-50),('tin',-1270,-1930,-37),('shell',-1840,-1990,85),
  ('pump',1380,1390,90),('blue',-1210,1130,97),('tires',-1610,1340,0),
  ('office',1440,-1650),('fire',-1300,2230,-16),('bombed',-1110,-2700,87)],
 [('signal',-1270,1340),('station',1340,-1880,180),('engine',-1520,-1550),
  ('carriage',-1520,-2870),('mill',1210,1250),('office',1230,2390,90),
  ('boiler',-1100,2080)],
 [('silo',-1450,1380),('silo',-1450,1910),('house',1290,1700,180),
  ('freight',-1400,-1260),('lorry',-1480,-1850,18),('mill',-1000,-2350),
  ('barn',1450,-1870)],
 [('office',-1270,1470),('burned',1230,-1355),('pump',1380,1620,90),
  ('freight',-1110,-1490,92),('lorry',-1340,-2680,87),('house2',1190,-2430)],
 [('water',-1230,1410),('water',-1230,1810),('house',1340,1780),
  ('tower',1270,-1670),('shed',-1370,-1480),('plant',-1300,-2470),('boiler',1020,2680)],
 [('church',1300,1870),('burned',-1230,1520),('house',-1130,-1580),
  ('signal',1260,-1340),('hoist',1240,-2070),('mill',-1120,2310)],
 [('motor',-1310,-1580,90),('fire',-1710,-1430,65),('pump',1340,1490,90),
  ('blue',-1250,1430,-40),('tin',-1310,1850,16),('bombed',1170,-1520),
  ('office',-1120,-2760,180),('coach',1580,-2580,105)],
)

WORKERS=('Pump hand','Winch operator','Signal runner','Grain buyer','Mail porter',
         'Levee hand','Cage tender','Pool mechanic')
def workers(people):
    data=b''
    for r in REGIONS:
        i=r.number-1
        man=(0x104f07,0x104f09,0x104f02,0xb8977)[i%4]
        woman=(0xb8965,0xb8979,0x104f05)[i%3]
        clothes=(0x3411a,0x34122,0x1ba00,0x18de5,0x34123,0x1cbdb,0xbf6fd,0x3411b)
        for role,name in enumerate((WORKERS[i],'Road watch','Relief driver')):
            face=man if role!=1 else woman
            gear=(clothes[i],0x20423,0x8c83c)[role]
            hat=(0x73d57,0x28ffa,0x9b189)[(i+role)%3]
            inv=[(gear,1),(hat,1),(0x4333,1),(0x6b53c,42),(0xf,9+2*i)]
            data+=person(people[face],r.world+0x51+role,name,r.key+'Crew'+str(role),
                         0x2e if role==1 else 0x2d,inv,pack=0x18e6a if role!=1 else 0x21e97)
        from .lots import lots,meta
        for p in lots(r):
            n=p.number
            sex=(r.number+n)%2
            face=people[woman if sex else man]
            kit=[(clothes[(i+2*n+3)%len(clothes)],1),((0x9b189,0x73d57,0x28ffa)[n],1),
                 (0x4333,1),(0x6b53c,27),(0xf,3+4*n+i)]
            shade=((53,34,17),(117,93,70),(208,194,159),(98,60,43))[(i+n)%4]
            data+=person(face,r.world+0x54+n,meta(r,p)[0],r.key+'Warden'+str(n),0x2d+sex,kit,
                         dye=shade,pack=0x21e97 if n==1 else 0x18e6a)
    return data

class District:
    def __init__(self,scene,terminal=False):
        self.scene=scene
        r=self.r=scene.r
        self.job=JOBS[r.number-1]
        self.terminal=terminal
        self.x=r.end_x if terminal else r.lane
        self.y=r.town_y
        self.z=r.town_z
    def pt(self,u,v,z=0):return self.x+self.r.side*u,self.y+v,self.z+z
    def kit(self,name,u,v,rot=0):
        scene=self.scene
        base,dz,dx,dy=KIT[name]
        yaw=rot*self.r.side
        x,y,z=self.pt(u,v,dz)
        scene.stat(base,x,y,z,yaw)
        if name in ('camp','bench'):
            scene.workshops[name]=dict(id=self.r.world+scene.serial,base=base,
                                        point=[x,y,z],view=[x+(-103 if u>0 else 103)*self.r.side,y,self.z])
        phi=math.radians(yaw)
        c,s=abs(math.cos(phi)),abs(math.sin(phi))
        w,h=c*dx+s*dy,c*dy+s*dx
        scene.sites.append((x-w,x+w,y-h,y+h))
        scene.landmarks.append((name,x,y,z,yaw,dx,dy,self.terminal))
        if name=='motel':scene.motel=(x,y,z,yaw)
    def street(self):
        scene=self.scene
        r=self.r
        sign=90*r.side
        j=self.job
        building_plan=(END if self.terminal else HUB)[r.number-1]
        for row in building_plan:self.kit(*row)
        if self.terminal:
            scene.id(31,r.end,self.pt(-605,0,36),12)
            # Leave an open circle inside the fence. Cache and quest
            # activators have separate references and cannot eat one another.
            scene.path(*self.pt(0,0),1792,7360,
                       lambda px,py:abs(scene.terrain.ground(px,py)-r.town_z)>4)
            scene.path(*self.pt(-1490,0),1536,896)
            scene.sign(0x1105,*self.pt(1490,0)[:2],sign)
            for v in (-1024,0):
                scene.stat(0x1d553,*self.pt(1710,v),-90)
            for v in (-512,-256,0,256,512):
                scene.stat(0x213f2,*self.pt(1270,v,-1),-sign+90)
            scene.fixed+=ref(device(r),SELF+0xa00+10+r.number,self.pt(1095,285),sign,
                             name=r.key+'Task',persist=True)
            scene.pick(12,SELF+0xa00+CACHE,'Box',*self.pt(1000,-337,1),0)
            scene.pick(13,SELF+0xa00+SUPPLY,'Kit',*self.pt(-1320,530),sign)
            scene.pick(14,0x34,'Turn',*self.pt(-64,0,13),sign)
            scene.pick(15,0x34,'Evidence',*self.pt(960,284,12),sign)
            scene.sites.extend([(self.x-88+a*r.side,self.x+88+a*r.side,self.y+b-60,self.y+b+60)
                                for a,b in ((1095,285),(1000,-337),(-1320,530))])
            for row in [('firepit',1050,474),('drum',1110,-512),('crate',1055,-690,17),
                        ('lamp',-855,733,-90),('tires',-1790,570,55),('firepit',-1120,490)]:
                self.kit(*row)
            scene.stat(0x3bf5,*self.pt(880,300,195))
            scene.stat(0x13acb4,*self.pt(-1100,495,94),12,scale=.37)
            return
        # The cashier and the dispatch are together on the side opposite
        # the spur. The caller can come back into this street from either road.
        s=1 if r.town_y>=0 else -1
        scene.path(*self.pt(0,0),1664,7900)
        scene.path(*self.pt(1740,0),2800,920)
        scene.id(30,r.town,self.pt(0,505*s,35),2)
        scene.pick(8,0x34,'Stop',*self.pt(-242,595*s,14),-sign)
        scene.pick(9,SELF+0xa00+DEPOT,'Service',*self.pt(-663,914*s),-sign)
        scene.pick(10,SELF+0xa00+REPORT,'Radio',*self.pt(-659,1034*s),-sign)
        scene.pick(11,0x34,'ServicePad',*self.pt(26,1330*s,19),180 if s>0 else 0)
        scene.fixed+=ref(lead(r),actor(r),self.pt(-478,597*s,14),sign,
                         kind='ACHR',name=r.key+'Contact',persist=True)
        self.kit('canopy' if r.number in (2,5,7) else 'booth',-548,619*s,-90)
        scene.sign(0x1106,*self.pt(-745,1190*s)[:2],-sign)           # beside the locker and the radio, not behind them
        scene.sites.append((self.x-102-665*r.side,self.x+102-665*r.side,
                            self.y+965*s-140,self.y+965*s+140))
        for i,(u,v) in enumerate(((470,-1270),(-462,-1920),(478,1900))):
            scene.pick(0x60+i,r.world+0x51+i,'Local'+str(i),*self.pt(u,v*s,15),
                       sign if u<0 else -sign,kind='ACHR',flags=0x800 if i==2 else 0)
        for u,v,model in [(-490,1175,'firepit'),(-555 if r.number==2 else -655,1410 if r.number==2 else 1330,'bench'),(-630,1540,'fountain'),
                          (-665,1800,'bed'),(-650,2010,'crate'),(664,-1620,'bed'),
                          (663,-1370,'crates'),(632,-1800,'camp'),(600,2950,'pole'),
                          (-600,-2580,'pole')]:
            self.kit(model,u,v*s,-90 if u<0 else 90)
        for index,(u,v) in enumerate(((563,474),(508,-751),(-512,-2510),(523,2400))):
            if r.number==8 and index==3:v=2701
            self.kit('lamp',u,v*s,90 if u<0 else -90)
            x,y,z=self.pt(u*.74,v*s,408)
            scene.pick(0x68+index,0x3bf3,'Light'+str(index),x,y,z,0,flags=0x800 if index>0 else 0)
        scene.stat(0x3c73,*self.pt(-473,700*s,182))
        scene.stat(0x71fed,*self.pt(-490,1175*s,97),0,scale=.7)

def build(scene):
    scene.workshops={}
    District(scene).street()
    District(scene,True).street()
    from .curbs import frontage
    frontage(scene,District)
