"""The country round the old towns. The first games drew only pockets of each place; this is the rest of it.

Everything stands on a reference to the player's own New Vegas and Fallout 3, so nothing here is anybody's art. The old
maps keep their ground: nothing is set inside a town, on a road, in water or on top of something else.
"""
import json,math,zlib
from collections import defaultdict
import numpy as np
from ..crosscountry.records import sources,text,WORK
from .source import M
import struct
U,W='architecture/urban/','architecture/wasteland/'
LOW=[U+'oldtown/'+n for n in ('rowhouse01','rowhouse02','rowhouse03','rowhouse04','otbldg01','otbldg02','otbldg03','otbldg04')]+[U+'artdeco/'+n for n in ('artdeco01','artdeco02','artdeco03','artdeco04','artdecocor01','artdecocor02')]
HOMES=['architecture/suburban/'+n for n in ('houseruined01','houseruined02','houseruined03','bldgcorner01','bldgcorner03')]
MID=[U+'buildingscomplete/'+n for n in ('bld02c5x2','bld06c5x5','bld05c9x4custom01','classicbldcoval01','classicbldcmall01','blddupontangled01','blddupontangled02','schoolchunk01','schoolchunk02')]
FALLEN=['nvdlc04/architecture/fallenbuilding/nvdlc04fallen'+n for n in ('builda01','builda02','builda04','buildb01')]
TALL=[U+'backdrop/bgbld03',U+'backdrop/bgbld04']
CASINO=['architecture/strip/nv_thetops-hotel02','architecture/strip/nv_thetops-hotel03','architecture/strip/nv_thetops-hotel04','architecture/strip/gamorrah01_wl']
CLIFF=['landscape/rocks/cliffs/'+n for n in ('cliffcanyonl01','cliffcanyonl02','cliffcanyonl03','cliffcanyonm01','limestonecliff01','limestonecliff03','limestonecliff04')]
PEAK=['landscape/rocks/cliffs/cliffverti_a1','landscape/rocks/cliffs/cliffverti_a2'];GIANT=['landscape/rocks/cliffs/cliffverti_d1','landscape/rocks/cliffs/cliffverti_d2']
FREEWAY=[W+'highway/'+n for n in ('overpasssection01','overpassramp01','overpasscurve01')]
RUBBLE=[U+'rubblepiles/'+n for n in ('rubblepile01','rubblepile02','rubblepile03','rubblepile04','rubblewall01')]
CARS=['vehicles/carhulk01','vehicles/carhulk02','vehicles/carhulk03','vehicles/car10hulk'];STACK=['vehicles/wreckage/carstack0%d'%n for n in (1,2,3,4)]
TRUCK,CAMPER,BUS='dlcanch/vehicles/dlcanchtruckhulk05static','vehicles/camper01','vehicles/wreckage/bushulkbackstatic01'
TOWER,RADIO,CRANE,DISH,DISH2=W+'watertower01',W+'radiotower02',W+'cranestatic01',W+'satellitefacilitybroken01',W+'nvsatellitedishblackmountain02'
BARN,SILO,SILO2,MILL,HUT='clutter/farm/barn01','clutter/farm/grainsilo01','clutter/farm/grainsilobroken','clutter/farm/windmill01_nv',W+'woodshack03'
FARM=[W+'wastelandhomeext0%d'%n for n in (2,3,4,5,6,7,8)];CHURCH,GAS,GASSIGN=W+'wastelandchurch01',W+'gasstation01','architecture/generic/poseidongasstationsign'
PYLON=W+'electricitypylon01';SMOKE,SMOKE2='dungeons/warehouse/exterior/warextchimneystacks','nvdlc03/architecture/wasteland/nvdlc03warchimneystack02'
COASTER,WHEEL='architecture/primm/eldiablocoaster','dlc04/architecture/boardwalk/dlc04ferriswheelstatic01'
BOMBER,PLANE,COPTER='vehicles/b29/b29_damagestatic','vehicles/nvsmallpropplane01','vehicles/nvnavarrovertibirdstatic'
BOATS=['vehicles/boat01a','vehicles/boat01b','vehicles/boat01d'];BOARDS=['clutter/billboards/'+n for n in ('billboard01b','billboard08b','billboard01a','billboard02a')]
MARKET,STATION,TRANS=W+'superdupermart01','architecture/suburban/policestation01','architecture/transmissionbuildings/transmissionbldgl'
FIRE,TENT,BAGS,POLE='clutter/camps/campfire01','architecture/bittersprings/nv_bs-refugee-tent','clutter/sandbag/sandbag_straight01',0x22608
MILITARY,HOUSEHOLD,TOOLS,SUITCASE=0xe7667,0xccf97,0x4525d,0xa9e65;RAIDERS=(0xf1c7b,0xf1c7c,0xf1c7d);BEASTS=((0x3a6fc,3),(0x101440,3),(0x3a6fa,4),(0x104162,4))
# Bombed California. A street building has one real front, on its own -Y side; the bare sides were made to stand against a neighbour.
DECO=[U+'artdeco/'+n for n in ('artdeco01','artdeco02','artdeco03','artdeco04')];BRICK=LOW[:8];LEFT,RIGHT=U+'artdeco/artdecocor01',U+'artdeco/artdecocor02'
PALMS=['landscape/trees/'+n for n in ('nvqueenpalm01','nvqueenpalm01','nvdatepalm03','nvdatepalm02')];DEAD='landscape/trees/treedead01'
LAMP,SIGNAL=U+'streetdressing/streetlight01',U+'streetdressing/trafficlight02';MOTEL,DINER='architecture/novac/novac_motel','architecture/diner/dinernosign'
CLOVER,GANTRY,CHUNK=W+'highway/highwaybeltwayinterchange01',W+'highway/highwaypasssign01','landscape/roads/overpass/roadoverpasscollapsedchunk01'
MONORAIL=[U+'monorail/'+n for n in ('nv_mrstraightdmg01','nv_mrstraightdmg02')];BURNT='nvdlc02/architecture/nvdlc02burnedbuilding';PLAY=['clutter/playground/ruined/'+n for n in ('swingsruined01','slideruined01','merrygoroundruined01','rocketfort01')]
FENCE=['clutter/fence/fencepickburntmid01','clutter/fence/fencepickburntmid01','clutter/fence/fencepickburntbroken01'];SMOKE3,BLAZE='dlc03/effects/dlc03fxdarksmoke','effects/ambient/fxfiremed01'
# How deep a thing sits, as a part of its height. Rock grows out of the ground, houses stand on it.
SINK={**{n:.3 for n in CLIFF},**{n:.32 for n in PEAK+GIANT},**{n:.03 for n in RUBBLE}}

def boxes():
    path=WORK/'sizes.json'
    if not path.is_file():
        out={}
        for src in sources():
            for tag in (b'STAT',b'MSTT',b'SCOL',b'TREE',b'ACTI'):
                for i,row in src.named(tag):
                    r=dict(row);o=r.get(b'OBND');m=text(r.get(b'MODL',b'')).lower().replace('\\','/')
                    if o and len(o)==12 and m:out.setdefault(m[:-4],struct.unpack('<6h',o))
        path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(out))
    return json.loads(path.read_text())

class Wild:
    def __init__(self,g,known,seed,taken=()):
        """``taken`` are (x, y) of what the towns and the story places already put down."""
        self.g,self.known,self.box=g,known,boxes();self.rng=np.random.default_rng(seed);self.full=np.zeros(g.heights.shape,bool);self.refs=[];self.live=[];self.crates=[];self.fields=[];self.missing=set();self.count=defaultdict(int)
        for x,y in taken:j,i=self.at(x,y);self.full[max(0,j-1):j+2,max(0,i-1):i+2]=True
    def at(self,x,y):g=self.g;return int(np.clip(round((y-g.y0)/128)+1,0,len(g.y)-1)),int(np.clip(round((x-g.x0)/128)+1,0,len(g.x)-1))
    def pick(self,names):return names[int(self.rng.integers(len(names)))]
    def foot(self,name,x,y,yaw,scale,grow=0):
        """Points of the terrain grid under a thing."""
        a,b,_,c,d,_=self.box[name];n=max(1,math.ceil((c-a)*scale/100)),max(1,math.ceil((d-b)*scale/100));u,v=np.meshgrid(np.linspace(a*scale-grow,c*scale+grow,n[0]+1),np.linspace(b*scale-grow,d*scale+grow,n[1]+1));r=math.radians(yaw);k,s=math.cos(r),math.sin(r)
        px,py=x+u*k+v*s,y+v*k-u*s;g=self.g;return px,py,np.clip(np.rint((py-g.y0)/128).astype(int)+1,0,len(g.y)-1),np.clip(np.rint((px-g.x0)/128).astype(int)+1,0,len(g.x)-1)
    def put(self,name,x,y,yaw=0,scale=1.,lean=260,road=7.5,town=5,gap=60,sink=None,force=False,z=None,tilt=(0,0)):
        """Set a thing down where there is room for it, or say no."""
        if name not in self.box or name+'.nif' not in self.known:self.missing.add(name);return False
        g=self.g;px,py,j,i=self.foot(name,x,y,yaw,scale,gap);h=g.heights[j,i]*8.
        if abs(px).max()>(g.hx-1)*4096 or abs(py).max()>(g.hy-1)*4096:return False
        if h.min()<-150 and z is None:return False
        if not force and (self.full[j,i].any() or g.road[j,i].min()<road or g.town[j,i].min()<town or np.ptp(h)>lean):return False
        a=self.box[name];low,high=a[2]*scale,a[5]*scale;deep=SINK.get(name,.0) if sink is None else sink;base=float(h.min())
        if z is None:z=base-(low if low>60 or -low>.3*(high-low) else 0)-deep*(high-low)-(4 if low<=60 else 0)
        self.full[j,i]=True;self.refs.append((self.known[name+'.nif'][0],x,y,z,yaw%360,scale,name,tilt));self.count[name.split('/')[-1]]+=1;return True
    def pad(self,x,y,reach):
        """Level a building plot into a slope, leaving roads, towns and whatever already stands there as they are."""
        from .ground import smooth
        g=self.g;r=reach*M;j,i=self.at(x,y);n=int(r*1.9/128)+1;J=slice(max(1,j-n),min(len(g.y)-1,j+n+1));I=slice(max(1,i-n),min(len(g.x)-1,i+n+1));X,Y=np.meshgrid(g.x[I],g.y[J]);d=np.hypot(X-x,Y-y)/r;h=g.heights[J,I]
        if h.min()*8<-120:return False
        inside=(d<1)&~self.full[J,I]
        if inside.sum()<4:return False
        level=float(np.median(h[inside]))
        if np.ptp(h[d<1])*8>1500:return False
        # Held to what is near it, so the plot meets the road at the road's own height.
        k=smooth(1.9,1.,d)*smooth(6,17,g.road[J,I])*smooth(1,14,g.town[J,I]);k[self.full[J,I]]=0;g.heights[J,I]=np.rint(h+(level-h)*k).astype(h.dtype);self.padded=True;return True
    def settle(self):
        """After the last pad: slopes the terrain format can hold, and light that matches them. Things follow the ground."""
        g=self.g;old=[float(g.z(q[1],q[2])) for q in self.refs];g._climb();h=g.heights*8.;gy,gx=np.gradient(h,128.);k=1/np.sqrt(gx*gx+gy*gy+1);g.normals=np.rint(np.stack((-gx*k,-gy*k,k),2)[1:-1,1:-1]*127).astype('i1')
        self.refs=[(*q[:3],q[3]+float(g.z(q[1],q[2]))-o,*q[4:]) for q,o in zip(self.refs,old)]
    def street(self,x0,y0,x1,y1,half=4.2):
        """Old tarmac painted into the land."""
        g=self.g;i=slice(*sorted((self.at(0,0)[1]+int((min(x0,x1)-900)/128),self.at(0,0)[1]+int((max(x0,x1)+900)/128))));j=slice(*sorted((self.at(0,0)[0]+int((min(y0,y1)-900)/128),self.at(0,0)[0]+int((max(y0,y1)+900)/128))))
        X,Y=np.meshgrid(g.x[i],g.y[j]);dx,dy=x1-x0,y1-y0;t=np.clip(((X-x0)*dx+(Y-y0)*dy)/(dx*dx+dy*dy),0,1);d=np.hypot(X-x0-t*dx,Y-y0-t*dy)/M;w=np.clip((half+.9-d)/1.6,0,1)*(.55+.45*np.sin(X*.0031+np.sin(Y*.0043)*2)**2);ok=(g.town[j,i]>2)&(g.heights[j,i]*8>-100)
        g.tar[j,i]=np.maximum(g.tar[j,i],np.where(ok,w,0))
    def room(self,x,y,reach):
        """How much of a square with this half width, in metres, could be built on."""
        g=self.g;r=reach*M;u=np.linspace(-r,r,9);X,Y=np.meshgrid(x+u,y+u)
        if abs(X).max()>(g.hx-1)*4096 or abs(Y).max()>(g.hy-1)*4096:return 0.
        ij=[self.at(a,b) for a,b in zip(X.ravel(),Y.ravel())];h=np.array([g.heights[p]*8 for p in ij],'f4');ok=np.array([g.town[p]>4 and not self.full[p] for p in ij])&(h>-120);return float(ok.mean())*(1-min(1,float(np.std(h))/1500))
    def sides(self,x,y,far,reach,count=1,apart=70):
        """The best directions out of a town, by the room there is."""
        got=sorted(((self.room(x+math.sin(math.radians(a))*far*M,y+math.cos(math.radians(a))*far*M,reach),a) for a in range(0,360,15)),reverse=True);out=[]
        for s,a in got:
            if s>.35 and all(abs((a-b+180)%360-180)>=apart for b in out):out.append(a)
            if len(out)==count:break
        return out
    def row(self,x,y,yaw,length,names,ends=True,gone=.15):
        """Shops shoulder to shoulder, fronts on one line. ``x, y`` is the middle of that line; some of them have come down."""
        r=math.radians(yaw);k,q=math.cos(r),math.sin(r);u=-length/2;got=0;first=True
        while True:
            left=length/2-u;fit=[n for n in names if n in self.box and self.box[n][3]-self.box[n][0]<=left]
            if ends and first:n=LEFT
            elif ends and left<2*(self.box[RIGHT][3]-self.box[RIGHT][0]) and left>=self.box[RIGHT][3]-self.box[RIGHT][0]:n=RIGHT
            elif fit:n=self.pick(fit)
            else:break
            a=self.box[n];wide=a[3]-a[0];at=lambda c,d:(x+c*k+d*q,y+d*k-c*q)
            if self.rng.random()<gone and not first:
                if self.put(self.pick(RUBBLE[:3]),*at(u+wide/2,700),yaw+self.rng.uniform(0,360),.9,lean=500,gap=-150) and self.rng.random()<.3:self.put(BLAZE,*at(u+wide/2,240),0,1.2,lean=300,gap=0,force=True)
            else:got+=self.put(n,*at(u-a[0],-a[1]),yaw,lean=620,gap=-95)
            u+=wide;first=False
            if n==RIGHT:break
        return got
    def kerb(self,x0,y0,x1,y1,palms):
        """Lamps and palms down both sides of a street, some of them leaning or gone."""
        l=math.hypot(x1-x0,y1-y0);dx,dy=(x1-x0)/l,(y1-y0)/l;head=math.degrees(math.atan2(dx,dy))
        for m,s in enumerate(np.arange(560,l-400,870)):
            for side in (-1,1):
                px,py=x0+dx*s+dy*side*385,y0+dy*s-dx*side*385
                if m%3==1:
                    if self.rng.random()<.7:self.put(LAMP,px,py,head+(90 if side>0 else -90),lean=200,gap=-20,sink=0,road=6,tilt=(float(self.rng.normal(0,4)),float(self.rng.normal(0,4))))
                elif self.rng.random()<palms:self.put(self.pick(PALMS) if self.rng.random()<.8 else DEAD,px,py,self.rng.uniform(0,360),float(self.rng.uniform(.9,1.25)),lean=200,gap=-330,sink=.02,road=6,tilt=(float(self.rng.normal(0,3)),float(self.rng.normal(0,3))))
    def city(self,x,y,nx,ny,low,high=(),pitch=58,fill=.88,tall=.0,palms=.55):
        """Blocks along painted streets: rows of shops, taller ones standing alone towards the middle, some of it down."""
        x=round(x/64)*64;y=round(y/64)*64;p=pitch*M;w,h=nx*p/2,ny*p/2;flat=[n for n in low if n in BRICK];deco=[n for n in low if n in DECO]
        for i in range(nx+1):self.street(x-w+i*p,y-h,x-w+i*p,y+h)
        for j in range(ny+1):self.street(x-w,y-h+j*p,x+w,y-h+j*p)
        for i in range(nx):
            for j in range(ny):
                cx,cy=x-w+(i+.5)*p,y-h+(j+.5)*p;mid=1-max(abs(i+.5-nx/2)/(nx/2),abs(j+.5-ny/2)/(ny/2))
                if self.rng.random()>fill:self.crater(cx,cy,float(self.rng.uniform(9,13)));self.ring(cx,cy,RUBBLE,2,12,22,(.6,1),lean=500,gap=-60);continue
                done=False
                if high and self.rng.random()<.2+.7*mid:
                    turn=90*int(self.rng.integers(4))
                    for _ in range(4):
                        n=self.pick(TALL) if tall and self.rng.random()<tall else self.pick(high);a=self.box.get(n)
                        if not a or max(a[3]-a[0],a[4]-a[1])>(pitch-9)*M:continue
                        ox,oy=-(a[0]+a[3])/2,-(a[1]+a[4])/2;r=math.radians(turn);k,s=math.cos(r),math.sin(r)
                        if self.put(n,cx+ox*k+oy*s,cy+oy*k-ox*s,turn,lean=700,gap=20):done=True;break
                        turn+=90
                if not done:
                    # Two rows, back to back across an alley, on the block's north and south or east and west streets.
                    kind=deco if deco and self.rng.random()<.6 else flat;turn=90*int(self.rng.integers(2));reach=(pitch/2-7.4)*M
                    if not kind:
                        for u in (-1,1):
                            for v in (-1,1):
                                if self.rng.random()<.8:self.put(self.pick(HOMES[:3]),cx+u*p*.25,cy+v*p*.25,90*int(self.rng.integers(4)),lean=420,gap=10)
                    else:
                        for a in (turn,turn+180):
                            if self.rng.random()<.84:r=math.radians(a);self.row(cx-math.sin(r)*reach,cy-math.cos(r)*reach,a,2*reach,kind,kind is deco)
                for _ in range(2):
                    side=self.rng.choice((-1,1));along=self.rng.uniform(-.4,.4)*p
                    if self.rng.random()<.6:self.put(self.pick(CARS),cx+side*(p/2-150),cy+along,self.rng.normal(0,14)+(0 if side>0 else 180),lean=130,gap=0,sink=0)
                if self.rng.random()<.45:self.put(self.pick(RUBBLE),cx+self.rng.uniform(-.4,.4)*p,cy+self.rng.uniform(-.4,.4)*p,self.rng.uniform(0,360),self.rng.uniform(.6,1),lean=350,gap=-60)
        for i in range(nx+1):self.kerb(x-w+i*p,y-h,x-w+i*p,y+h,palms*(1 if i%2==0 else .25))
        for i in range(nx+1):
            for j in range(ny+1):
                if self.rng.random()<.3:self.put(SIGNAL,x-w+i*p+430,y-h+j*p+430,90*int(self.rng.integers(4)),lean=200,gap=-60,road=6,tilt=(0,float(self.rng.normal(0,5))))
        self.put(SMOKE3,x+self.rng.uniform(-.3,.3)*2*w,y+self.rng.uniform(-.3,.3)*2*h,0,1.5,lean=2000,force=True,gap=-300)
    def crater(self,x,y,reach):
        """A hole with a lip and scorched ground round it."""
        g=self.g;r=reach*M;j,i=self.at(x,y);n=int(r*2/128)+1;J=slice(max(1,j-n),min(len(g.y)-1,j+n+1));I=slice(max(1,i-n),min(len(g.x)-1,i+n+1));X,Y=np.meshgrid(g.x[I],g.y[J]);d=np.hypot(X-x,Y-y)/r
        if self.full[J,I][d<1.1].any() or g.town[J,I].min()<4 or g.road[J,I][d<1.4].min()<8 or g.heights[J,I].min()*8<-120:return False
        dig=np.where(d<1,-(1-d**2)*reach*.27*M+.8*M*d**4,.8*M*np.clip((1.7-d)/.7,0,1)**2);g.heights[J,I]=np.rint(g.heights[J,I]+dig/8).astype(g.heights.dtype)
        burn=np.clip((1.9-d)/1.2,0,1)[...,None];g.color[J,I]=np.clip(g.color[J,I]*(1-.48*burn),30,255).astype('u1');g.scrub[J,I]*=1-burn[...,0];g.stony[J,I]=np.maximum(g.stony[J,I],burn[...,0]*.8);g.tar[J,I]*=np.clip(d-.6,0,1);self.full[J,I]|=d<1.05;self.count['crater']+=1;return True
    def suburb(self,x,y,yaw,n=4):
        """A burnt street of tract houses, picket fences and somebody's playground."""
        r=math.radians(yaw);k,q=math.cos(r),math.sin(r);at=lambda u,v:(x+u*k+v*q,y+v*k-u*q);half=n*840;self.pad(x,y,half/M+6);self.street(*at(-half,0),*at(half,0),3.6);got=0
        for m in range(n):
            u=(m-n/2+.5)*1680
            for side in (-1,1):
                if self.rng.random()<.2:self.put(self.pick(RUBBLE[:3]),*at(u,side*1300),self.rng.uniform(0,360),.8,lean=500,gap=-60);continue
                got+=self.put(self.pick(HOMES[:3]+[BURNT]),*at(u,side*1350),yaw+(0 if side>0 else 180)+self.rng.normal(0,3),lean=460,gap=0)
                for f in range(-3,4):
                    if self.rng.random()<.62:self.put(self.pick(FENCE),*at(u+f*128,side*620),yaw,lean=200,gap=-60,sink=0)
        self.kerb(*at(-half,0),*at(half,0),.6)
        for m,name in enumerate(PLAY):self.put(name,*at(half+700+(m%2)*520,-500+(m//2)*700),yaw+40*m,lean=250,gap=0)
        self.ring(x,y,CARS,3,5,40,lean=200,gap=0);return got
    def ring(self,x,y,names,n,near,far,scale=(1,1),lean=900,arc=(0,360),gap=40,**k):
        """Up to ``n`` things between two distances, in metres."""
        got=0
        for _ in range(n*9):
            a=math.radians(self.rng.uniform(*arc));d=math.sqrt(self.rng.uniform(near*near,far*far))*M
            if self.put(self.pick(names),x+math.sin(a)*d,y+math.cos(a)*d,self.rng.uniform(0,360),float(self.rng.uniform(*scale)),lean=lean,gap=gap,**k):got+=1
            if got==n:break
        return got
    def freeway(self,x,y,yaw,n=4):
        """A stretch of the old interstate, up in the air, with the usual piece missing."""
        r=math.radians(yaw)
        for i in range(n):
            u=(i-n/2+.5)*4990
            if n>2 and i==n//2 and self.rng.random()<.8:
                # What fell, and what was driving on it.
                at=lambda c,d:(x+(u+c)*math.cos(r)+d*math.sin(r),y+d*math.cos(r)-(u+c)*math.sin(r));self.put(self.pick(RUBBLE),*at(0,0),yaw,1.2,lean=900,road=5,gap=-100)
                for c,d,t in ((-1500,-120,17),(1350,160,-21),(-620,300,9)):self.put(CHUNK,*at(c,d),yaw+90+self.rng.normal(0,14),1.15,lean=900,road=5,gap=-250,tilt=(t,float(self.rng.normal(0,9))))
                for c,d in ((-900,-700),(300,-820),(1100,740),(-300,860)):self.put(self.pick(CARS),*at(c,d),self.rng.uniform(0,360),lean=300,road=5,gap=-30,tilt=(0,float(self.rng.choice((0,0,90,170)))))
                continue
            self.put(FREEWAY[0],x+u*math.cos(r),y-u*math.sin(r),yaw,lean=900,road=8,gap=-60)
    def farm(self,x,y):
        self.pad(x+900,y+300,42);a=float(self.rng.integers(0,4)*90+self.rng.normal(0,6));r=math.radians(a);k,s=math.cos(r),math.sin(r);at=lambda u,v:(x+u*k+v*s,y+v*k-u*s);ok=self.put(self.pick(FARM),*at(0,0),a,lean=200)
        if not ok:return False
        self.put(BARN,*at(1750,500),a+90,lean=260);self.put(self.pick([SILO,SILO2]),*at(2500,-350),0,lean=300);self.put(MILL,*at(-1150,900),a,lean=200);self.put(self.pick(CARS),*at(-650,-900),a+30,lean=130)
        if self.rng.random()<.5:self.put(HUT,*at(200,2100),a+180,lean=220)
        return True
    def enemies(self,x,y,share=1.):
        """Somebody's camp, or somebody's nest, with ground they can run on."""
        if self.rng.random()>share:return
        self.fields.append((x,y));people=self.rng.random()<.45;kinds=RAIDERS if people else None;b=BEASTS[int(self.rng.integers(len(BEASTS)))];n=int(self.rng.integers(2,5)) if people else b[1]
        for i in range(n):
            a=math.tau*(i/n)+self.rng.uniform(0,1)
            for d in (330,460,610):
                px,py=x+math.cos(a)*d,y+math.sin(a)*d;j,q=self.at(px,py)
                if not self.full[j,q] and self.g.town[j,q]>25:self.live.append(('ACHR' if people else 'ACRE',kinds[i%3] if people else b[0],px,py,self.rng.uniform(0,360)));break

def pockets(w):
    """Something to stop for between the towns: places of our own, beside every old road."""
    g=w.g;rng=w.rng
    def gas(x,y,a,at):
        if w.put(GAS,*at(0,900),a,lean=200):w.put(GASSIGN,*at(900,420),a+90,lean=200);w.put(w.pick(CARS),*at(-420,300),a+80,lean=130);w.put(w.pick(CARS),*at(500,1500),a+10,lean=130);w.crates.append((TOOLS,*at(-900,950),a));return True
    def farm(x,y,a,at):
        if w.farm(*at(0,1900)):w.crates.append((HOUSEHOLD,*at(-620,1500),a));return True
    def trailers(x,y,a,at):
        n=sum(w.put(CAMPER,*at(u,v),a+t,lean=170) for u,v,t in ((-900,900,15),(0,1350,80),(950,950,-35),(-500,2000,120),(700,2100,20)))
        if n>1:w.put(FIRE,*at(80,800),0,gap=0);w.put(w.pick(CARS),*at(1500,500),a+20,lean=130);w.crates.append((SUITCASE,*at(300,900),a));return True
    def bomber(x,y,a,at):
        if w.put(BOMBER,*at(0,2700),a+rng.uniform(-40,40),lean=420,sink=.06):w.ring(*at(0,2700),RUBBLE[3:4],2,18,34,(.5,.8));w.crates.append((MILITARY,*at(0,1100),a));return True
    def plane(x,y,a,at):
        if w.put(PLANE,*at(0,1100),a+60,lean=220,tilt=(0,8)):w.crates.append((SUITCASE,*at(500,900),a));return True
    def radio(x,y,a,at):
        if w.put(RADIO,*at(0,1800),a,lean=300):w.put(TRANS,*at(1500,1700),a,lean=240);w.put(w.pick(CARS),*at(700,700),a+30,lean=130);w.crates.append((TOOLS,*at(600,1300),a));return True
    def church(x,y,a,at):
        if w.put(CHURCH,*at(0,1700),a,lean=220):w.ring(*at(1500,2300),['landscape/trees/treedead01'],3,4,14);w.crates.append((HOUSEHOLD,*at(500,800),a));return True
    def overpass(x,y,a,at):
        if w.put(FREEWAY[0],*at(0,1500),a+rng.normal(0,5),lean=900,road=6):w.put(FREEWAY[0],*at(5000,1900),a+4,lean=1200,road=6);w.ring(*at(0,2300),CARS,4,8,30,lean=200);w.ring(*at(0,2300),RUBBLE,2,14,30,(.6,.9));return True
    def convoy(x,y,a,at):
        n=sum(w.put(TRUCK,*at(u,v),a+90+t,lean=170,road=6) for u,v,t in ((-1300,620,4),(100,680,-9),(1500,760,14)))
        if n:[w.put(BAGS,*at(u,1300),a+t,gap=-20) for u,t in ((-500,0),(-180,10),(380,-8))];w.crates.append((MILITARY,*at(700,1350),a));return True
    def tower(x,y,a,at):
        if w.put(TOWER,*at(0,1500),a,lean=260):w.put(HUT,*at(1500,1500),a+180,lean=220);w.crates.append((HOUSEHOLD,*at(900,700),a));return True
    def fair(x,y,a,at):
        if w.put(WHEEL,*at(0,3000),a,lean=420):w.ring(*at(0,2600),[CAMPER,BUS],3,24,42,lean=200);w.ring(*at(0,2600),BOARDS[:2],1,22,36,lean=250);w.crates.append((SUITCASE,*at(600,1200),a));return True
    def market(x,y,a,at):
        if w.put(MARKET,*at(0,2700),a,lean=240):w.ring(*at(0,900),CARS,6,4,24,lean=150);w.crates.append((HOUSEHOLD,*at(-300,900),a));return True
    def pileup(x,y,a,at):
        n=sum(w.put(w.pick(CARS+STACK),*at(u,v),a+rng.uniform(0,360),lean=150,road=5.5) for u,v in ((-900,520),(-500,900),(0,560),(450,1000),(900,600),(100,1400)))
        if n>2:w.put(BUS,*at(1500,900),a+100,lean=170);w.crates.append((TOOLS,*at(300,1250),a));return True
    def rocks(x,y,a,at):
        if w.put(w.pick(CLIFF[:4]),*at(0,2100),rng.uniform(0,360),lean=1300):w.ring(*at(0,2100),CLIFF[3:],4,20,60,lean=1200);w.put(FIRE,*at(-200,700),0,gap=0);w.crates.append((SUITCASE,*at(200,800),a));return True
    def motel(x,y,a,at):
        if w.put(MOTEL,*at(300,2600),a+90,lean=260):w.put(DINER,*at(-2300,1500),a+90,lean=240);[w.put(w.pick(PALMS),*at(u,520+rng.uniform(-60,60)),rng.uniform(0,360),float(rng.uniform(.95,1.25)),lean=200,gap=-330,road=6) for u in range(-2700,2701,900)];w.ring(*at(0,1100),CARS,4,3,18,lean=150);w.put(LAMP,*at(1500,600),a,lean=150,gap=-20);w.crates.append((SUITCASE,*at(-500,1100),a));return True
    def hole(x,y,a,at):
        if w.crater(*at(0,1900),14.):w.ring(*at(0,1900),CARS+[BUS],4,17,30,lean=300);w.ring(*at(0,1900),RUBBLE,3,16,30,(.5,.8),lean=400);w.put(SMOKE3,*at(0,1900),0,1.2,force=True,lean=3000);w.crates.append((TOOLS,*at(400,600),a));return True
    def homes(x,y,a,at):
        if w.room(*at(0,2300),32)>.8 and w.suburb(*at(0,2300),a,4)>2:w.crates.append((HOUSEHOLD,*at(400,900),a));return True
    kinds=[gas,farm,trailers,bomber,plane,radio,church,overpass,convoy,tower,fair,market,pileup,rocks,motel,motel,hole,homes,homes,overpass];rare={bomber:2,fair:2,market:4,church:5,hole:5};used=defaultdict(int);made=[];last=None
    for road in g.land.said['roads']:
        pts=np.array([g.land.world(p) for p in road]);seg=np.hypot(*np.diff(pts,axis=0).T);far=np.r_[0,np.cumsum(seg)];s=rng.uniform(40,110)*M
        while s<far[-1]:
            i=min(len(seg)-1,int(np.searchsorted(far,s,'right')-1));t=(s-far[i])/max(1,seg[i]);x,y=pts[i]+(pts[i+1]-pts[i])*t;s+=rng.uniform(125,215)*M
            if g.town[w.at(x,y)]<38 or any(math.hypot(x-a,y-b)<95*M for a,b in made):continue
            d=pts[min(len(pts)-1,i+3)]-pts[max(0,i-2)];yaw=math.degrees(math.atan2(-d[1],d[0]));side=int(rng.choice((-1,1)))
            for go in range(8):
                kind=kinds[int(rng.integers(len(kinds)))]
                if kind is last or used[kind]>=rare.get(kind,99):continue
                a=yaw+(180 if (go%2)^(side<0) else 0);r=math.radians(a);k,q=math.cos(r),math.sin(r)
                if go<2:w.pad(x+2300*q,y+2300*k,30)
                if kind(x,y,a,lambda u,v:(x+u*k+(v+520)*q,y+(v+520)*k-u*q)):
                    used[kind]+=1;last=kind;made.append((x,y));w.enemies(x+1100*q,y+1100*k,.62);break
    return {k.__name__:n for k,n in used.items()}

def country(w):
    """Far from any road there is still something on the skyline worth walking to."""
    g=w.g;rng=w.rng;step=300*M;used=defaultdict(int)
    def hamlet(x,y):
        if rng.random()<.5:n=w.suburb(x,y,rng.uniform(0,360),4);w.crates.append((HOUSEHOLD,x+200,y+250,0));return n
        w.pad(x,y,46);a=rng.uniform(0,360);r=math.radians(a);k,q=math.cos(r),math.sin(r);w.street(x-3000*k,y+3000*q,x+3000*k,y-3000*q,3.4)
        n=sum(w.put(w.pick(HOMES+FARM[2:]),x+u*k+v*q,y+v*k-u*q,a+(0 if v>0 else 180)+rng.normal(0,5),lean=420) for u in (-2100,-700,700,2100) for v in (1150,-1150) if rng.random()<.75);w.ring(x,y,CARS,3,4,38,lean=200,gap=0);w.crates.append((HOUSEHOLD,x+200,y+250,a));return n
    def mesa(x,y):return w.put(w.pick(GIANT+PEAK),x,y,rng.uniform(0,360),lean=2600,gap=-250)+w.ring(x,y,CLIFF+PEAK,7,24,85,(1,1.4),lean=1900,gap=-160)
    def ridge(x,y):
        a=rng.uniform(0,math.tau);return sum(w.put(w.pick(CLIFF),x+math.cos(a)*u+rng.normal(0,300),y+math.sin(a)*u+rng.normal(0,300),math.degrees(-a)+rng.normal(0,25),rng.uniform(1,1.5),lean=1900,gap=-200) for u in range(-6000,6001,1900))
    def freeway(x,y):w.freeway(x,y,rng.uniform(0,360),5);return 1
    def grid(x,y):
        a=rng.uniform(0,math.tau);return sum(w.put(PYLON,x+math.cos(a)*u,y+math.sin(a)*u,math.degrees(-a)+90,lean=700,tilt=(0,float(rng.normal(0,2)))) for u in range(-10500,10501,4200))
    def yard(x,y):w.pad(x,y,40);n=w.put(w.pick([TRANS,CRANE,TOWER]),x,y,rng.uniform(0,360),lean=500);w.ring(x,y,STACK+CARS+[TRUCK],9,12,44,lean=240,gap=0);w.crates.append((TOOLS,x+700,y+900,0));return n
    def works(x,y):w.pad(x,y,44);n=w.put(w.pick([SMOKE2,SMOKE]),x,y,0,lean=500)+w.put(w.pick(MID[:3]+FALLEN),x+1500,y+1900,90*int(rng.integers(4)),lean=700);w.ring(x,y,RUBBLE,3,14,44,(.6,1),lean=500);return n
    def farm(x,y):return w.farm(x,y)
    def wreck(x,y):w.pad(x,y,40);return w.put(w.pick([BOMBER,COPTER,PLANE]),x,y,rng.uniform(0,360),lean=600,sink=.06)
    def dish(x,y):w.pad(x,y,30);n=w.put(w.pick([DISH,DISH2,RADIO]),x,y,rng.uniform(0,360),lean=700);w.put(HUT,x+1600,y-900,0,lean=400);w.crates.append((TOOLS,x+1500,y-1500,0));return n
    flat=[hamlet,farm,farm,freeway,grid,yard,works,wreck,dish,hamlet,mesa];steep=[mesa,mesa,ridge,ridge,ridge,dish,grid,mesa];spots=[(i,j) for i in range(-14,15) for j in range(-14,15)];rng.shuffle(spots)
    for i,j in spots:
        for _ in range(4):
            x,y=(i+rng.uniform(.1,.9))*step,(j+rng.uniform(.1,.9))*step
            if abs(x)>g.hx*4096-9000 or abs(y)>g.hy*4096-9000:continue
            b,a=w.at(x,y);n=int(48*M/128);box=(slice(max(0,b-n),b+n+1),slice(max(0,a-n),a+n+1));h=g.heights[box]*8.
            if h.min()<-150 or g.town[b,a]<135 or w.full[box].mean()>.02 or g.road[b,a]<30:continue
            kind=(steep if np.std(h)>330 else flat)[int(rng.integers(8 if np.std(h)>330 else 11))]
            if kind is wreck and used[wreck]>5:kind=hamlet
            if kind(x,y):used[kind]+=1;w.enemies(x+1700,y-1500,.4)
            break
    return {k.__name__:n for k,n in used.items()}

def lines(w):
    """Telephone poles along the old roads, and one march of pylons over the hills."""
    g=w.g;n=0
    for m,road in enumerate(g.land.said['roads']):
        pts=np.array([g.land.world(p) for p in road]);seg=np.hypot(*np.diff(pts,axis=0).T);far=np.r_[0,np.cumsum(seg)];side=1 if m%2 else -1
        for s in np.arange(500,far[-1],2450):
            i=min(len(seg)-1,int(np.searchsorted(far,s,'right')-1));x,y=pts[i]+(pts[i+1]-pts[i])*((s-far[i])/max(1,seg[i]));d=pts[min(len(pts)-1,i+2)]-pts[max(0,i-1)];l=math.hypot(*d) or 1;x-=side*d[1]/l*620;y+=side*d[0]/l*620;j,q=w.at(x,y)
            if w.rng.random()<.12 or g.town[j,q]<3 or w.full[j,q] or g.heights[j,q]*8<-60 or g.road[j,q]<6:continue
            w.full[j,q]=True;w.refs.append((POLE,x,y,float(g.z(x,y))-8,(math.degrees(math.atan2(-d[1],d[0]))+90)%360,1.,None,(float(w.rng.normal(0,3)),float(w.rng.normal(0,3)))));n+=1
    return n

def outskirts(w,campaign):
    """Round every town, what the player's memory and the story say was there."""
    g=w.g;at={p['name']:g.land.world(p['at']) for p in g.land.said['places']};done={}
    def out(name,a,d):x,y=at[name];r=math.radians(a);return x+math.sin(r)*d*M,y+math.cos(r)*d*M
    def city(name,count,nx,ny,low,high=(),far=205,**k):
        reach=max(nx,ny)*29
        for a in w.sides(*at[name],far,reach,count):w.city(*out(name,a,far),nx,ny,low,high,**k);done.setdefault(name,[]).append(a)
    def farms(name,n):
        x,y=at[name];got=0
        for _ in range(n*12):
            a=w.rng.uniform(0,360);d=w.rng.uniform(125,300)
            if w.farm(*out(name,a,d)):got+=1
            if got==n:break
    def stone(name,n,giants=0,near=125,far=330):
        x,y=at[name]
        if giants:w.ring(x,y,GIANT,giants,near+70,far+90,lean=2600,gap=-300,road=12)
        w.ring(x,y,PEAK,n//3,near+20,far,lean=2200,gap=-200,road=11);w.ring(x,y,CLIFF,n,near,far,(1,1.35),lean=1700,gap=-150,road=10)
    def some(name,names,n,near=112,far=240,**k):w.ring(*at[name],names,n,near,far,**{'lean':420,**k})
    def bridges(name,n=1,d=215):
        for a in w.sides(*at[name],d,70,n,90):w.freeway(*out(name,a,d),a+90+w.rng.normal(0,6),4)
    if campaign=='fallout-1':
        city('Boneyard',3,4,4,LOW,MID+FALLEN,far=235,tall=.42);bridges('Boneyard',3,250);some('Boneyard',TALL,15,240,560,lean=2600,gap=-120,road=12);some('Boneyard',[CLOVER],1,180,420,lean=1500,gap=-200);some('Boneyard',MONORAIL,5,115,300,lean=900,gap=-60);some('Boneyard',PALMS,40,104,330,gap=-300);some('Boneyard',FALLEN+MID,6,130,380,lean=900);some('Boneyard',RUBBLE,14,105,320)
        some('Cathedral',PALMS,18,104,260,gap=-300);city('Cathedral',2,3,3,LOW+HOMES,MID,tall=.15);some('Cathedral',RUBBLE,8)
        city('Necropolis',3,4,3,LOW+HOMES,MID+FALLEN,tall=.12);some('Necropolis',TALL,4,250,430,lean=2200,gap=-120,road=12);some('Necropolis',RUBBLE,12);bridges('Necropolis',1)
        bridges('Hub',2,220);city('Hub',2,3,3,LOW+HOMES,MID[:4]);some('Hub',[TOWER,SILO,BARN,TRANS],7);some('Hub',[CAMPER,TRUCK,BUS],8,105,180,lean=200);farms('Hub',3);some('Hub',BOARDS,3)
        some('Junktown',STACK+CARS,26,103,190,lean=200,gap=10);some('Junktown',[CRANE],1,130,220,lean=600);bridges('Junktown',1);some('Junktown',[TOWER,TRUCK,CAMPER,BUS],7);city('Junktown',1,3,3,HOMES+LOW)
        farms('Shady Sands',6);stone('Shady Sands',9,2,200,380);some('Shady Sands',[TOWER,MILL,SILO],5)
        stone('Vault 13',18,4,30,260);stone('Vault 15',16,3);some('Vault 15',[HUT,CAMPER],3);stone('Raiders',14,2);some('Raiders',[CAMPER,HUT,BUS],5,105,170,lean=220)
        some('Brotherhood',[DISH,DISH2],3,130,280,lean=600);some('Brotherhood',[RADIO,PYLON],4,115,300);stone('Brotherhood',8,1,220,380)
        stone('Military Base',18,4);some('Military Base',[RADIO,DISH2],3,120,240,lean=600);some('Military Base',[TRUCK],5,105,190,lean=200)
        stone('Glow',12,2,190,380);some('Glow',FALLEN,6,120,260,lean=900);some('Glow',RUBBLE,18,105,230,lean=600);some('Glow',[DISH],1,150,260,lean=700)
    else:
        stone('Arroyo',20,5);some('Arroyo',['landscape/trees/treedead01'],14,100,260);stone('Klamath',14,3,170,380);some('Klamath',[HUT,CAMPER,BARN],8);some('Klamath',[COPTER],1,130,260)
        city('Den',2,3,3,LOW+HOMES,MID[:3]);some('Den',RUBBLE,9);some('Den',STACK+CARS,10,103,190,lean=200);bridges('Den',1);farms('Modoc',7);some('Modoc',[SILO,TOWER,MILL],6);some('Modoc',[CHURCH],1);farms('Ghost Farm',4)
        stone('Vault City',16,4,150,360);farms('Vault City',4);some('Vault City',[PYLON],3);some('Gecko',[SMOKE2,SMOKE],4,120,230);some('Gecko',[TRANS,PYLON,TOWER],7);stone('Gecko',8,1,200,360);city('Gecko',1,2,2,HOMES)
        stone('Broken Hills',16,3,140,340);some('Broken Hills',[CRANE],2,120,240,lean=700);some('Broken Hills',[HUT,SILO,TOWER],6)
        city('New Reno',2,4,4,LOW,MID+CASINO,far=225,tall=.25,pitch=72);some('New Reno',CASINO,4,125,260,lean=700);some('New Reno',[COASTER],1,170,330,lean=900,gap=0);some('New Reno',BOARDS,6,104,220);bridges('New Reno',1,260);some('New Reno',CARS+[BUS],14,103,220,lean=200)
        stone('Sierra Army Base',14,3);some('Sierra Army Base',[DISH,DISH2,RADIO],4,120,260,lean=600);some('Sierra Army Base',[TRUCK],5,105,190,lean=200);stone('Vault 15',12,2);some('Vault 15',[TENT,CAMPER,HUT],9,103,180,lean=200)
        city('NCR',2,4,3,LOW,MID[:6]);farms('NCR',6);some('NCR',[TOWER,SILO],5);bridges('NCR',1);stone('Vault 13',16,4,30,260);stone('Military Base',18,4);some('Military Base',[TRUCK,RADIO],6,110,220,lean=300)
        stone('Redding',14,3,150,360);some('Redding',[CRANE],1,120,240,lean=700);some('Redding',[HUT,SILO,TOWER,SMOKE],8);city('Redding',1,3,2,LOW)
        city('San Francisco',3,4,4,LOW,MID+FALLEN,far=235,tall=.5);some('San Francisco',MID+FALLEN,6,130,360,lean=900);bridges('San Francisco',2,250);some('San Francisco',TALL,11,240,520,lean=2600,gap=-120,road=12);some('San Francisco',RUBBLE,12,105,300)
        some('Navarro',[COPTER,PLANE],4,112,220,lean=300);some('Navarro',[RADIO,DISH2,PYLON],5,120,260,lean=600);some('Navarro',[TRUCK,GAS],5,108,200,lean=220);stone('Raiders',16,3);stone('Den Slave Run',14,2);stone('Klamath Toxic Caves',12,2,60,240);farms('Reno Stables',3);some('Reno Stables',BOARDS,2)
    return done
