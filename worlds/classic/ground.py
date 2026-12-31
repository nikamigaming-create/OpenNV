"""The open land as New Vegas terrain: heights, paint, sea and distant ground."""
import math
import numpy as np
from ..crosscountry.records import sub,P
from .source import M,PX
CELL=4096
SEA=-4*M
# Textures by reference: warm desert dirt, scrub that grows grass, rubble, banded rock, and tarmac that still reads as a road.
DIRT,SCRUB,STONY,ROCK,ASPHALT,SAND=0x357ba,0x63a8d,0x38a28,0x13f0fc,0x1f95c,0x103ff7
FAR={DIRT:(114,102,86),SCRUB:(99,93,81),STONY:(87,82,69),ROCK:(125,114,106),ASPHALT:(74,75,69),SAND:(124,117,102)}

TILES=((4,40,44),(8,48,48),(16,64,64))   # far land of a whole world: size of a tile, and how many cells it reaches east and north of the middle

def smooth(a,b,x):
    t=np.clip((np.asarray(x,'f4')-a)/(b-a),0,1);return t*t*(3-2*t)
TABLE=np.random.default_rng(1997).random((1024,1024),dtype='f4')
def grain(x,y,seed=0):
    x=np.asarray(x,'f4');y=np.asarray(y,'f4');fx,fy=np.floor(x),np.floor(y);u,v=x-fx,y-fy;u*=u*(3-2*u);v*=v*(3-2*v)
    i=(fx.astype('i4')+seed*97)&1023;j=(fy.astype('i4')+seed*211)&1023;p=(i+1)&1023;q=(j+1)&1023
    a=TABLE[j,i];c=TABLE[q,i];a=a+(TABLE[j,p]-a)*u;c=c+(TABLE[q,p]-c)*u
    return a+(c-a)*v
def field(x,y,seed=0):return (grain(x,y,seed)*.55+grain(x*2.7+5,y*2.7+5,seed)*.3+grain(x*7.1+9,y*7.1+9,seed)*.15).astype('f4')

class Ground:
    """A lattice of 128 units over the whole land, one row wider than its cells on every side."""
    def __init__(self,land,key):
        self.land=land;self.key=key
        self.hx=math.ceil(land.width*PX/2/CELL)+1;self.hy=math.ceil(land.height*PX/2/CELL)+1
        self.x0,self.y0=-self.hx*CELL,-self.hy*CELL
        nx,ny=2*self.hx*32+3,2*self.hy*32+3
        self.x=self.x0+(np.arange(nx)-1)*128.;self.y=self.y0+(np.arange(ny)-1)*128.
        X,Y=np.meshgrid(self.x,self.y);self.X,self.Y=X,Y
        mx,my=land.map(X,Y);z=land.level((np.clip(mx,0,land.width-1),np.clip(my,0,land.height-1)))
        beyond=np.maximum(np.maximum(-mx,mx-land.width+1),np.maximum(-my,my-land.height+1))
        wet=z<-4;rise=smooth(0,60,beyond)*(18+22*field(X/9000,Y/9000,3));z=np.where(wet,z,z+rise)
        # Small relief that three metre steps cannot hold. Roads, towns and beaches stay as they were made.
        self.road=self._road(X,Y)
        self.town=np.full(X.shape,1e6,'f4');self.level={}
        for place in land.said['places']:
            wx,wy=land.world(place['at']);dx=np.abs(X-wx)/M-land.said['half'][0];dy=np.abs(Y-wy)/M-land.said['half'][1]
            self.town=np.minimum(self.town,np.maximum(dx,dy))
        for site in land.said['sites']:
            wx,wy=land.world(site['at']);self.town=np.minimum(self.town,np.hypot(X-wx,Y-wy)/M-site['clear'])
        calm=smooth(3,14,self.road)*smooth(2,24,self.town)*smooth(-3.6,-1,z)
        z=z+calm*((field(X/900,Y/900,5)-.5)*1.1+(field(X/310,Y/310,6)-.5)*.45)
        for place in land.said['places']:
            if 'of' in place or place.get('sea'):
                self._platform(X, Y, z, place)
        if getattr(land,'joined',None):z=self._bed(X,Y,z)
        parents = {p['name']: p for p in land.said['places'] if p.get('sea') and 'of' not in p}
        for place in land.said['places']:
            if place.get('of') in parents:
                self._causeway(X, Y, z, parents[place['of']], place)
        self.heights=np.rint(z*M/8).astype('i4')
        for place in land.said['places']:
            if place['under']:continue
            wx,wy=land.world(place['at']);inside=(np.abs(X-wx)<=(land.said['half'][0]+2)*M)&(np.abs(Y-wy)<=(land.said['half'][1]+2)*M)
            self.level[place['name']]=round(place['level']*M/8);self.heights[inside]=self.level[place['name']]
        self._climb();self._paint(z)
    def _road(self,X,Y):
        """Metres to the middle of the nearest road."""
        far=np.full(X.shape,60,'f4')
        for road in self.land.said['roads']:
            pts=np.array([self.land.world(p) for p in road])
            for a,b in zip(pts,pts[1:]):
                lo,hi=np.minimum(a,b)-60*M,np.maximum(a,b)+60*M;i=slice(*np.searchsorted(self.x,(lo[0],hi[0])));j=slice(*np.searchsorted(self.y,(lo[1],hi[1])))
                d=b-a;l=max(1e-6,float(d@d));t=np.clip(((X[j,i]-a[0])*d[0]+(Y[j,i]-a[1])*d[1])/l,0,1)
                far[j,i]=np.minimum(far[j,i],np.hypot(X[j,i]-a[0]-t*d[0],Y[j,i]-a[1]-t*d[1])/M)
        return far
    def _platform(self, X, Y, z, place):
        """Keep the water between offshore platforms outside the causeways."""
        wx, wy = self.land.world(place['at'])
        hx, hy = self.land.said['half']
        # The normal 46 m fringe joins adjacent decks into a single island.
        # The offshore plots leave a 21 m slot for water between deck edges.
        shoulder = 5 if place.get('sea') else 46
        rx, ry = (hx + 3 + shoulder)*M, (hy + 3 + shoulder)*M
        cols = slice(*np.searchsorted(self.x, (wx - rx, wx + rx)))
        rows = slice(*np.searchsorted(self.y, (wy - ry, wy + ry)))
        dx = np.maximum(np.abs(X[rows, cols] - wx)/M - hx - 3, 0)
        dy = np.maximum(np.abs(Y[rows, cols] - wy)/M - hy - 3, 0)
        weight = smooth(shoulder, 0, np.hypot(dx, dy))
        patch = z[rows, cols]
        patch[:] = patch*(1 - weight) + place['level']*weight

    def _causeway(self, X, Y, z, parent, district):
        """Carry a short walk over the seabed at the height of both decks."""
        if parent['level'] * M <= SEA or district['level'] != parent['level']:
            raise ValueError(f"Invalid offshore deck height at {district['name']}")
        a, b = (np.array(self.land.world(p['at'])) for p in (parent, district))
        d = b - a
        low, high = np.minimum(a, b) - 16*M, np.maximum(a, b) + 16*M
        i = slice(*np.searchsorted(self.x, (low[0], high[0])))
        j = slice(*np.searchsorted(self.y, (low[1], high[1])))
        x, y = X[j, i] - a[0], Y[j, i] - a[1]
        t = np.clip((x*d[0] + y*d[1]) / float(d@d), 0, 1)
        weight = smooth(16, 5, np.hypot(x - t*d[0], y - t*d[1]) / M)
        z[j, i] = np.maximum(z[j, i], z[j, i]*(1 - weight) + parent['level']*weight)

    def _bed(self,X,Y,z):
        """Cut and fill under the new stretch between the gate and the old roads."""
        pts,level=self.land.joined;pts=np.array([self.land.world(p) for p in pts]);far=np.full(X.shape,40.,'f4');at=np.zeros(X.shape,'f4')
        for a,b,p,q in zip(pts,pts[1:],level,level[1:]):
            lo,hi=np.minimum(a,b)-40*M,np.maximum(a,b)+40*M;i=slice(*np.searchsorted(self.x,(lo[0],hi[0])));j=slice(*np.searchsorted(self.y,(lo[1],hi[1])));d=b-a
            t=np.clip(((X[j,i]-a[0])*d[0]+(Y[j,i]-a[1])*d[1])/max(1e-6,float(d@d)),0,1);r=np.hypot(X[j,i]-a[0]-t*d[0],Y[j,i]-a[1]-t*d[1])/M;w=r<far[j,i];far[j,i]=np.where(w,r,far[j,i]);at[j,i]=np.where(w,p+(q-p)*t,at[j,i])
        k=smooth(26,6,far);return z*(1-k)+at*k
    def _climb(self):
        """The format holds at most 1016 units between neighbours."""
        h=self.heights
        for _ in range(60):
            worst=0
            for axis in (0,1):
                d=np.diff(h,axis=axis);over=np.maximum(np.abs(d)-124,0);worst=max(worst,int(over.max()))
                step=(np.sign(d)*((over+1)//2)).astype('i4');a=[slice(None)]*2;b=a.copy();a[axis]=slice(None,-1);b[axis]=slice(1,None);h[tuple(a)]+=step;h[tuple(b)]-=step
            if not worst:return
        raise ValueError('The land stays too steep for the terrain format')
    def _paint(self,z):
        X,Y=self.X/M,self.Y/M;h=self.heights*8.
        gy,gx=np.gradient(h,128.);k=1/np.sqrt(gx*gx+gy*gy+1);up=k
        n=np.stack((-gx*k,-gy*k,k),2);self.normals=np.rint(n[1:-1,1:-1]*127).astype('i1')
        slope=1-up;patches=field(X*.021,Y*.021,11);fine=field(X*.17,Y*.17,12);away=self.town
        self.scrub=smooth(.46,.6,patches+(fine-.5)*.35)*smooth(-6,8,away)
        self.stony=smooth(.5,.66,field(X*.035,Y*.035,13)+(fine-.5)*.3+smooth(.02,.1,slope)*.25)
        self.rock=smooth(.095,.21,slope+(fine-.5)*.3*.5+(patches-.5)*.06)
        self.sand=smooth(-1.4,-2.9,z+fine*.8)
        broken=field(X*.33,Y*.33,14);edge=3.9+(broken-.5)*2.4;self.tar=smooth(edge+.9,edge-.9,self.road)*smooth(.84,.62,patches*.45+broken*.55)
        track=smooth(9.5,3.6,self.road+(fine-.5)*5);self.scrub*=1-track;self.stony*=1-.8*track
        mx,my=self.land.map(self.X,self.Y);from PIL import Image,ImageFilter
        old=np.asarray(Image.fromarray(self.land.colours).filter(ImageFilter.GaussianBlur(7)),'f4')/255
        i=np.clip(np.rint(mx).astype(int),0,self.land.width-1);j=np.clip(np.rint(my).astype(int),0,self.land.height-1);old=old[j,i]
        light=np.maximum(.02,old@np.array([.3,.59,.11],'f4'));tint=np.clip(old/light[...,None],.6,1.5)
        tint[...,1]=np.minimum(tint[...,1],tint[...,0]*1.03);tint[...,2]=np.minimum(tint[...,2],tint[...,0]*.86)
        colour=(1+(tint-1)*.45)*(np.clip(light*3.4,.74,1.12)*.5+.5)[...,None]*(.9+.16*(fine-.5)+.12*(patches-.5))[...,None]
        colour*=(1-.5*smooth(-3.6,-4.4,z))[...,None]*(1-.07*track)[...,None];self.color=np.clip(colour*232,40,255).astype('u1')
        self.layers=((DIRT,None),(SCRUB,self.scrub),(STONY,self.stony),(ROCK,self.rock),(SAND,self.sand),(ASPHALT,self.tar))
    def tread(self,x,y,colour,weight,form=None):
        """Lets a town's bare ground tint the terrain it lies on."""
        i=int(round((x-self.x0)/128))+1;j=int(round((y-self.y0)/128))+1;c=self.color[j,i].astype('f4');self.color[j,i]=np.clip(c+(np.asarray(colour)-c)*weight,30,255)
    def z(self,x,y):
        """The drawn surface, on the same triangles the game uses."""
        fx=(np.asarray(x,'f8')-self.x0)/128+1;fy=(np.asarray(y,'f8')-self.y0)/128+1;i=np.clip(np.floor(fx).astype(int),0,len(self.x)-2);j=np.clip(np.floor(fy).astype(int),0,len(self.y)-2);u,v=fx-i,fy-j;h=self.heights
        a,b,c,d=h[j,i],h[j,i+1],h[j+1,i],h[j+1,i+1];odd=((i-1)^(j-1))&1
        one=np.where(u+v<=1,a+(b-a)*u+(c-a)*v,d+(c-d)*(1-u)+(b-d)*(1-v));two=np.where(u>=v,a+(b-a)*u+(d-b)*v,a+(c-a)*v+(d-c)*u)
        return np.where(odd,one,two)*8.
    def cells(self):
        for y in range(-self.hy,self.hy):
            for x in range(-self.hx,self.hx):yield x,y
    def cell(self,x,y):
        x0,y0=(x+self.hx)*32,(y+self.hy)*32;at=np.s_[y0+1:y0+34,x0+1:x0+34];h=self.heights[at];diff=np.empty_like(h);diff[:,1:]=np.diff(h,axis=1);diff[0,0]=0;diff[1:,0]=np.diff(h[:,0])
        if diff.min()<-128 or diff.max()>127:raise ValueError(('steep',x,y,diff.min(),diff.max()))
        raw=sub('DATA',P('<I',31))+sub('VNML',self.normals[y0:y0+33,x0:x0+33].tobytes())+sub('VHGT',P('<f',float(h[0,0]))+diff.astype('i1').tobytes()+bytes(3))+sub('VCLR',self.color[at].tobytes())
        for q in range(4):raw+=sub('BTXT',P('<IBBH',DIRT,q,0,0xffff))
        for q in range(4):
            a,b=y0+1+16*(q//2),x0+1+16*(q%2);l=0
            for form,v in self.layers[1:]:
                block=v[a:a+17,b:b+17].ravel();ids=np.nonzero(block>.03)[0]
                if not len(ids):continue
                pairs=np.empty(len(ids),dtype=[('i','<u4'),('v','<f4')]);pairs['i']=ids|0xffff0000;pairs['v']=block[ids];raw+=sub('ATXT',P('<IBBH',form,q,0,l))+sub('VTXT',pairs.tobytes());l+=1
        return raw
    def wet(self,x,y):
        x0,y0=(x+self.hx)*32,(y+self.hy)*32;return bool((self.heights[y0+1:y0+34,x0+1:x0+34].min()*8)<SEA)
    def albedo(self):
        rgb=np.broadcast_to(np.array(FAR[DIRT],'f4'),self.heights.shape+(3,)).copy()
        for form,w in self.layers[1:]:rgb+=(np.array(FAR[form],'f4')-rgb)*w[...,None]
        return np.clip(rgb*self.color/235,8,235).astype('u1')

def join(land,gate):
    """The easiest way over the land from a gate on its edge to the nearest old road."""
    import heapq
    step=4;h=land.heights[::step,::step];wet=land.water[::step,::step];ny,nx=h.shape;goal=np.zeros(h.shape,bool)
    for road in land.said['roads']:
        for a,b in zip(road,road[1:]):
            for t in np.linspace(0,1,max(2,int(math.dist(a,b)/2))):goal[min(ny-1,int((a[1]+(b[1]-a[1])*t)/step)),min(nx-1,int((a[0]+(b[0]-a[0])*t)/step))]=True
    first=(int(gate[1]/step),int(gate[0]/step));best={first:0.};back={};queue=[(0.,first)]
    while queue:
        cost,(j,i)=heapq.heappop(queue)
        if cost>best[(j,i)]:continue
        if goal[j,i]:break
        for dj,di in ((0,1),(1,0),(0,-1),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)):
            q=(j+dj,i+di)
            if not(0<=q[0]<ny and 0<=q[1]<nx) or wet[q]:continue
            far=math.hypot(dj,di);c=cost+far*(1+(abs(float(h[q])-float(h[j,i]))/(far*step*3)*14)**2)
            if c<best.get(q,1e18):best[q]=c;back[q]=(j,i);heapq.heappush(queue,(c,q))
    else:raise ValueError('No way from the gate to a road')
    path=[(j,i)]
    while path[-1]!=first:path.append(back[path[-1]])
    pts=np.array([(i*step+.5,j*step+.5) for j,i in path[::-1]],'f8');pts[0]=gate
    for _ in range(12):pts[1:-1]=pts[1:-1]*.5+(pts[:-2]+pts[2:])*.25
    level=land.level((pts[:,0],pts[:,1])).astype('f8')
    for _ in range(25):level[1:-1]=level[1:-1]*.5+(level[:-2]+level[2:])*.25
    land.said['roads'].append([tuple(p) for p in pts]);land.joined=(pts,level);return pts

def signature(land,key):
    """All grids and the effective layout, including connecting roads and generated districts."""
    import hashlib,json
    from pathlib import Path
    code=Path(__file__)
    stamp=hashlib.sha256()
    for path in (code,code.with_name('source.py'),code.with_name('ways.py')):
        stamp.update(path.read_bytes())
    stamp.update(json.dumps([key,land.said],sort_keys=True,default=lambda v:v.tolist()).encode())
    for values in (land.heights,land.road,land.water,land.colours,*getattr(land,'joined',())):
        stamp.update(repr((values.shape,values.dtype.str)).encode())
        stamp.update(np.ascontiguousarray(values).data)
    return stamp.hexdigest()

def ground(land,key):
    """The finished terrain, kept beside the export until either changes."""
    import pickle
    sign=signature(land,key);path=land.folder/'ground.pickle'
    if path.is_file():
        with path.open('rb') as f:
            if pickle.load(f)==sign:g=pickle.load(f);g.land=land;return g
    g=Ground(land,key);del g.X,g.Y;g.land=None
    with path.open('wb') as f:pickle.dump(sign,f);pickle.dump(g,f,5)
    g.land=land;return g

def distant(g,data,around=None):
    """Terrain seen beyond the loaded cells, with The Long Haul's own tile writer."""
    from ..crosscountry import horizon
    horizon.DATA=data
    class Region:key=g.key;peak=2600;seed=5
    class Tile:r=Region;x0=g.x0;y0=g.y0;heights=g.heights
    around=around or TILES;level,edge,_=around[-1]
    # The game lays the far land out from the south-west corner. The third number is how far it goes: all the way across.
    conf=horizon.settings(Region);conf.parent.mkdir(parents=True,exist_ok=True);conf.write_bytes(P('<3I4hI',around[0][0],level,2*edge,-edge,-edge,edge-1,edge-1,around[0][0]))
    rgb=g.albedo();n=0
    for level,hx,hy in around:
        for y in range(-hy,hy,level):
            for x in range(-hx,hx,level):
                mesh,day,normal=horizon.filenames(Region,level,x,y)
                for p in (mesh,day,normal):p.parent.mkdir(parents=True,exist_ok=True)
                mesh.write_bytes(horizon.layer(Tile,level,x,y));n+=1
                for path,im in zip((day,normal),horizon.images(Tile,rgb,level,x,y)):horizon.dds(im,path.stem,path.parent)
    return n
