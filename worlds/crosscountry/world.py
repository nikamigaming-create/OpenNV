"""Native exterior cells. Surfaces, markers, actors and pathing share one datum."""
import math
from collections import defaultdict
from .records import *
from .atlas import Surface,CELL,M,REGIONS,WHOLE,PATCHED
from .gates import GATES,fixtures

class Scene:
    def __init__(self,r):
        self.r=r
        self.terrain=Surface(r)
        self.fixed=bytearray()
        self.loose=defaultdict(bytearray)
        self.serial=0x2000
        self.sites=[]
        self.put=[]
        self.distant=[]
        self.meshes=[]
        self.landmarks=[]
        self.navs=[]
    def stat(self,base,x,y,z=None,yaw=0,*,dz=0,**kw):
        if z is None:z=self.terrain.ground(x,y)
        from .distance import catalog
        if base in catalog() and not kw.get('extra'):
            self.distant.append((base,x,y,z+dz,yaw,kw.get('scale',1)))
        self.serial+=1
        self.put.append((x,y))
        assert self.serial<0x8000
        self.loose[(math.floor(x/CELL),math.floor(y/CELL))].extend(
            ref(self.r.world+self.serial,base,(x,y,z+dz),yaw,**kw))
    def pick(self,offset,base,stem,x,y,z,yaw=0,**kw):
        assert 8<=offset<0x1000 or offset>=0x8000
        self.fixed+=ref(self.r.world+offset,base,(x,y,z),yaw,name=self.r.key+stem,persist=True,**kw)
    def id(self,offset,title,xyz,icon=3):
        self.fixed+=marker(self.r.world+offset,title,xyz,icon=icon)
    def path(self,x,y,z,width,depth,mask=None):
        self.navs.append((int(x),int(y),int(z),int(width),int(depth),mask))
    def sign(self,kind,x,y,yaw,scale=1,dz=-2,**kw):
        idx=0x1200+16*self.r.number+kind if kind<16 else kind
        self.stat(SELF+idx,x,y,yaw=yaw,scale=scale,dz=dz,**kw)
    def pavement(self):
        r=self.r
        from .switches import hardtop
        from .atlas import road_models
        for p,condition in hardtop(self):
            if r.bridge is not None and abs(p.y-r.bridge)<=2*M:
                assert p.x==0 and p.base in (WHOLE,PATCHED)
                for tag in (-256,256):
                    self.stat(0x2c9b3,0,p.y+tag,p.z,90)
                continue
            for base,x,y,z,yaw,scale in road_models(p):
                self.stat(base,x,y,z,yaw,scale=scale,extra=condition)
        if r.bridge is not None:
            # Leave both lanes of the lower freeway clear at Fairfax.
            for delta in ((-1792,1792) if r.number==8 else (-1536,0,1536)):
                self.stat(0x395b,0,r.bridge+delta,r.ridge-1290,90)
            for k in (1,-1):
                for j in (-1,1):
                    self.stat(0x23829,k*332,r.bridge+j*2688,r.ridge+42,0 if k>0 else 180)
                    self.stat(0x3d5b0,k*395,r.bridge+j*2816,r.ridge-3)
            self.id(32+16,'River crossing' if r.water>-4096 else 'Viaduct',(0,r.bridge+3010,r.ridge+32),10)
        from .mainstreet import build as streets
        streets(self)
        from .flyovers import place
        place(self)
        for s in (1,-1):
            for n in range(1,12):
                self.stat(WHOLE,r.side*n*M,r.fork*s,0,0)
    def lanes(self):
        r=self.r
        for gate in GATES:
            if gate.area==r.number:self.fixed+=fixtures(gate)
        for d in (1,-1):
            i=0 if d==1 else 1
            yaw=0 if d==1 else 180
            x=d*528
            # Arrival is upstream of the route decision at either coast.
            self.sign(6,x,-d*(r.mouths-2460),yaw,1.32)
            self.sign(10,r.lane+x,-d*(r.mouths-2420),yaw,1.28)
            self.sign(i,x,-d*(r.fork+1560),yaw,1.34)
            self.sign(12,r.lane+x,-d*(r.fork+1030),yaw,1.1)
            self.sign(11,x,-d*(r.fork-1450),yaw)
            self.sign(4+i,x,d*(r.fork+1350),yaw,1.45)
            self.sign(4+i,r.lane+x,d*(r.fork+1490),yaw,1.25)
            self.sign(8,x,-d*4310,yaw,1.16)
            self.sign(i,x,-d*1790,yaw)
            # Direction is west/east along the transverse connector.
            angle=90 if r.side==1 else 270
            self.sign(12,8700*r.side,r.fork*d-496*r.side,angle)
            self.sign(13,2400*r.side,r.fork*d+496*r.side,(angle+180)%360)
            # Warning countdown. Use modest roadside lighting for a night exit.
            for offset in (1940,1130,190):
                for branch in (0,r.lane):
                    self.stat(0x1dd62,branch-d*370,d*(r.mouths-offset),dz=-1)
        for s in (1,-1):
            self.sign(0x1105,0,s*(r.mouths+1290),0 if s==1 else 180,1.35)
            self.sign(0x1105,r.lane,s*(r.mouths+1290),0 if s==1 else 180,1.35)
            for base in (0,r.lane):
                for offset in range(-2,3):
                    self.stat(0xbe80b,base+offset*159,s*(r.mouths+1424),0,90)
        a=90 if r.side>0 else 270
        self.sign(9,r.end_x-3240*r.side,r.town_y-520*r.side,a,1.16)
        self.sign(0x1107,r.side*3150,-520*r.side,a,1.22)
    def write(self):
        from .navigation import append_patches
        r=self.r
        t=self.terrain
        self.pavement()
        self.lanes()
        if getattr(self,'ports',()):
            from .navigation import bake
            from .interiors import outside
            self.paths=bake(self)
            self.fixed+=outside(self)
            if getattr(self,'shops',()):
                from . import waysides
                self.fixed+=waysides.outside(self)
        (lo,hi),(bottom,top)=r.bounds
        from .skies import climate
        world=sub('EDID',r.key)+sub('FULL',r.name)+sub('CNAM',climate(r))
        if r.water>-4096:
            world+=sub('NAM2',0x30009)+sub('NAM3',0x30009)+sub('NAM4',P('<f',r.water))
        from .cartography import paper
        world+=sub('DNAM',P('<2f',0,r.water))+paper(r).header(r)+sub('DATA',b'\0')
        world+=sub('NAM0',P('<2f',lo*CELL,bottom*CELL))+sub('NAM9',P('<2f',hi*CELL,top*CELL))
        p=r.world+1
        root=rec('CELL',p,sub('DATA',b'\0'),0x400)+children(p,8,self.fixed)
        blocks=defaultdict(lambda:defaultdict(bytearray))
        number=0
        for y in range(bottom,top):
            for x in range(lo,hi):
                i=r.world+0x1000+number*2
                number+=1
                assert i+1<r.world+0x2000
                children_raw=rec('LAND',i+1,t.cell(x,y),compress=True)
                children_raw+=append_patches(self,x,y,i)
                children_raw+=self.loose.pop((x,y),b'')
                wet=r.water>-4096 and abs((y+.5)*CELL-r.bridge)<6000 and (x+.5)*CELL*r.side<7800
                cell=sub('DATA',bytes([2 if wet else 0]))+sub('XCLC',P('<iiI',x,y,0))
                if wet:cell+=sub('XCLW',P('<f',r.water))
                blocks[(y//32,x//32)][(y//8,x//8)].extend(rec('CELL',i,cell)+children(i,9,children_raw))
        assert not self.loose, list(self.loose)
        cells=bytearray(root)
        for block,parts in sorted(blocks.items()):
            cells+=group(P('<hh',*block),4,b''.join(group(P('<hh',*s),5,data) for s,data in sorted(parts.items())))
        print(r.number,r.name,number,'cells',self.serial-0x2000,'temporary refs',len(self.meshes),'nav patches',flush=True)
        return rec('WRLD',r.world,world)+group(r.world,1,cells)
