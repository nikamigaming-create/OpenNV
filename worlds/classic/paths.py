"""Ground that people and creatures can walk on, taken from the old map's own walkable tiles.

A fine board is laid over each map square. Free squares are gathered into the largest blocks that fit, so open ground
costs little and a doorway one tile wide still lets somebody through. The original game's busiest square holds 1,275
triangles; many more than that and it loads slowly and can stop. Tiles that only a person or a door was blocking are
open here, since both can move.
"""
import math
from collections import defaultdict
import numpy as np
from ..crosscountry.records import sub,rec,P,U
from ..crosscountry.navigation import nearest
from .source import TURN,M
CELL=4096
STEP=32;SIDE=CELL//STEP;LONG=20
SHAPES=sorted(((w,h) for w in range(1,LONG+1) for h in range(1,LONG+1)),key=lambda q:(-q[0]*q[1],abs(q[0]-q[1])))
def blocks(free):
    """Largest pieces first. Every free square ends up in exactly one."""
    free=free.copy();out=[]
    for w,h in SHAPES:
        if free.sum()<w*h:continue
        t=np.zeros((SIDE+1,SIDE+1),'i4');t[1:,1:]=free.cumsum(0).cumsum(1)
        for y,x in np.argwhere(t[h:,w:]-t[:-h,w:]-t[h:,:-w]+t[:-h,:-w]==w*h):
            if free[y:y+h,x:x+w].all():free[y:y+h,x:x+w]=False;out.append((int(x),int(y),w,h))
    return out
def centre(t):x=t%200;return -x*.8660254,t//200-.5*(x%2)
def near(t,steps):
    """Tiles within a square of the old map around one tile."""
    x,y=t%200,t//200
    for a in range(max(0,x-steps),min(200,x+steps+1)):
        for b in range(max(0,y-steps),min(200,y+steps+1)):yield b*200+a

def trim(pieces,least=6):
    """Drops slivers along slanted walls, but never one that joins two places."""
    owner={(i,j):n for n,(x,y,w,h) in enumerate(pieces) for i in range(x,x+w) for j in range(y,y+h)};beside=[set() for _ in pieces]
    for (i,j),n in owner.items():
        for q in ((i+1,j),(i,j+1)):
            m=owner.get(q,n)
            if m!=n:beside[n].add(m);beside[m].add(n)
    gone=set()
    for n in sorted(range(len(pieces)),key=lambda n:pieces[n][2]*pieces[n][3]):
        x,y,w,h=pieces[n]
        if w*h>least:break
        if x==0 or y==0 or x+w==SIDE or y+h==SIDE:continue  # The next map square may lean on it.
        near_=beside[n]-gone
        if len(near_)>1:
            seen={next(iter(near_))};todo=list(seen)
            while todo and not near_<=seen:
                for m in beside[todo.pop(0)]-gone-seen-{n}:seen.add(m);todo.append(m)
            if not near_<=seen:continue
        gone.add(n)
    return [q for n,q in enumerate(pieces) if n not in gone]

def touching(sheets):
    """Which cell and triangle lies on each edge. The height counts too: storeys lie above each other."""
    near={}
    for c,ts in sheets.items():
        for i,t in enumerate(ts):
            for e in range(3):near.setdefault((t[e],t[(e+1)%3]),(c,i))
    return near

class Level:
    """The flat floor of a room, as the paths ask a land for it."""
    def __init__(self,squares):self.squares=range(-squares,squares)
    def cells(self):return [(x,y) for y in self.squares for x in self.squares]
    def z(self,x,y):return np.zeros(np.shape(x))

class Paths:
    def __init__(self,first,world,g,cells):
        """``first`` is the number of the first path record, ``cells`` that of the first cell."""
        self.first,self.world,self.g=first,world,g;self.order={c:n for n,c in enumerate(g.cells())};self.cells=cells;self.sheets=defaultdict(list);self.free={};self.yards=[]
    def town(self,x,origin,middle,reach=6,name='',only=None,exclude=(),house=False,entrances=()):
        """The ground of one old map. ``only``: the tiles that count, when not all do."""
        busy=set()
        if house:
            tiles = only
        else:
            for tile in entrances:
                busy.update(near(tile, reach))
            for o in x.objects:
                if o['tile']>=0 and o['type'] in (0,1,2,3):busy.update(near(o['tile'],reach))
            tiles=(set(x.walkable)|{o['tile'] for o in x.objects if o['tile']>=0 and (o['type']==1 or o['door'])})&busy
            if only is not None:
                tiles &= only
            tiles.difference_update(exclude)
        if not tiles:
            return
        board=np.zeros(40000,bool);board[list(tiles)]=True
        spots=np.array([TURN@(np.array([a,0,b])-middle)*M+origin for a,b in map(centre,tiles)])[:,:2];lo,hi=np.floor(spots.min(0)/STEP).astype(int)-2,np.ceil(spots.max(0)/STEP).astype(int)+2
        gx,gy=np.meshgrid(np.arange(lo[0],hi[0]),np.arange(lo[1],hi[1]));p=np.stack([gx*STEP+STEP/2-origin[0],gy*STEP+STEP/2-origin[1],np.zeros(gx.shape)],-1)/M@TURN+middle
        # Which six-sided tile is each square in? The nearest centre, of the columns either side.
        col=np.round(-p[...,0]/.8660254).astype(int);best=np.full(gx.shape,9.);tile=np.zeros(gx.shape,int)
        for c in (col-1,col,col+1):
            r=np.round(p[...,2]+.5*(c%2)).astype(int);d=np.hypot(p[...,0]+c*.8660254,p[...,2]-r+.5*(c%2));ok=(d<best)&(c>=0)&(c<200)&(r>=0)&(r<200);best[ok]=d[ok];tile[ok]=(r*200+c)[ok]
        open_=board[tile]&(best<.6);high=self.g.z(gx*STEP+STEP/2.,gy*STEP+STEP/2.);open_&=high>origin[2]-90
        # Nothing walks along a strip half a metre wide.
        two=open_[:-1,:-1]&open_[1:,:-1]&open_[:-1,1:]&open_[1:,1:];wide=np.zeros_like(open_);wide[:-1,:-1]|=two;wide[1:,:-1]|=two;wide[:-1,1:]|=two;wide[1:,1:]|=two
        # Where there is sky overhead, and where something solid stands: for what lies about in the streets.
        roofs=np.array(x.roofs);bare=np.bincount(roofs-roofs.min()).argmax()+roofs.min();under=roofs[(tile//200//2)*100+(tile%200)//2]!=bare
        for a,b in ((0,1),(1,0),(0,-1),(-1,0)):under|=np.roll(under,(a,b),(0,1))
        known=np.zeros(40000,bool);known[list(busy)]=True;self.yards.append((name,lo,wide&~under,known[tile]&(best<.6)&~board[tile],float(origin[2])))
        for a,b in {(int(a),int(b)) for a,b in zip(gx[wide]//SIDE,gy[wide]//SIDE)}:
            if (a,b) not in self.order:continue
            sheet=self.free.setdefault((a,b),np.zeros((SIDE,SIDE),bool));here=wide&(gx//SIDE==a)&(gy//SIDE==b);sheet[gy[here]%SIDE,gx[here]%SIDE]=True
    def field(self,x,y,reach,full,town=3):
        """Open country round a camp or a nest, as far as nothing stands on it. ``town``: how many metres from a town it ends."""
        r=math.ceil(reach/STEP);u,v=np.meshgrid(np.arange(-r,r+1),np.arange(-r,r+1));ok=np.hypot(u,v)<=r;gx,gy=math.floor(x/STEP)+u[ok],math.floor(y/STEP)+v[ok];g=self.g
        i=np.clip(np.rint((gx*STEP+16-g.x0)/128).astype(int)+1,1,len(g.x)-2);j=np.clip(np.rint((gy*STEP+16-g.y0)/128).astype(int)+1,1,len(g.y)-2);h=g.heights;steep=np.maximum(abs(h[j,i+1]-h[j,i-1]),abs(h[j+1,i]-h[j-1,i]))*8/256.
        ok=~full[j,i]&(steep<.6)&(g.town[j,i]>town)&(h[j,i]*8>-150);gx,gy=gx[ok],gy[ok]
        for a,b in {(int(a),int(b)) for a,b in zip(gx//SIDE,gy//SIDE)}:
            if (a,b) not in self.order:continue
            sheet=self.free.setdefault((a,b),np.zeros((SIDE,SIDE),bool));here=(gx//SIDE==a)&(gy//SIDE==b);sheet[gy[here]%SIDE,gx[here]%SIDE]=True
    def lay(self):
        """Blocks to triangles. A block takes in every neighbour's corner along its rim, so all edges meet."""
        pieces={c:[(x+c[0]*SIDE,y+c[1]*SIDE,w,h) for x,y,w,h in trim(blocks(f))] for c,f in self.free.items()};corner=set()
        for x,y,w,h in (q for v in pieces.values() for q in v):corner.update(((x,y),(x+w,y),(x+w,y+h),(x,y+h)))
        if not corner:
            return
        ends=sorted(corner);xs,ys=np.array(ends).T;heights=dict(zip(ends,np.round(self.g.z(xs*float(STEP),ys*float(STEP))+4,1).tolist()))
        at=lambda p:(p[0]*STEP,p[1]*STEP,heights[p])
        for c,v in pieces.items():
            for x,y,w,h in v:
                rim=[(i,y) for i in range(x,x+w) if (i,y) in corner]+[(x+w,j) for j in range(y,y+h) if (x+w,j) in corner]+[(i,y+h) for i in range(x+w,x,-1) if (i,y+h) in corner]+[(x,j) for j in range(y+h,y,-1) if (x,j) in corner]
                if len(rim)==4:
                    a,b,d,e=map(at,rim);self.sheets[c]+=[[a,b,d],[a,d,e]];continue
                mx,my=(x+w/2)*STEP,(y+h/2)*STEP;m=(mx,my,round(float(self.g.z(mx,my))+4,1))
                self.sheets[c]+=[[m,at(p),at(q)] for p,q in zip(rim,rim[1:]+rim[:1])]
    def bake(self, entrances=()):
        """A record for each cell, and what the index needs to know."""
        self.lay();near=touching(self.sheets);out={};list_=[];ident=lambda c:self.first+self.order[c]
        gates = defaultdict(dict)
        self.door_triangles = {}
        for door, at in entrances:
            distance, cell, triangle = nearest(self.sheets, *at)
            if distance > 675:
                raise ValueError(('no street by house door', door, distance))
            gates[cell][door] = triangle
            self.door_triangles[door] = ident(cell), triangle
        for c,ts in sorted(self.sheets.items()):
            out[c], middle, beside = self.sheet(c, ts, near, ident(c), self.cells + 2*self.order[c], ident, gates[c])
            list_.append((ident(c), self.world, c, middle, beside))
        return out,list_
    def room(self,form,cell,doors):
        """One record for a whole room. ``doors``: the number and place of each door that leads out. Answers the triangle at each door too."""
        self.lay();return self.enclosed(form,cell,doors,[t for c in sorted(self.sheets) for t in self.sheets[c]])
    def enclosed(self,form,cell,doors,ts):
        """The same for triangles that are already laid."""
        middles=np.array(ts,'f8').mean(1)
        gates={door:int(np.linalg.norm(middles-spot,axis=1).argmin()) for door,spot in doors.items()}
        raw,middle,_=self.sheet(None,ts,touching({None:ts}),form,cell,None,gates);return raw,(form,cell,(0,0),middle,[]),gates
    def sheet(self,c,ts,near,form,cell,ident,gates={}):
        """The record of one cell. ``near``: whose triangle lies on each edge."""
        points={};tr=bytearray();extern=[];beside=set();marked=set(gates.values())
        for i,t in enumerate(ts):
            ids=[points.setdefault(v,len(points)) for v in t];edges=[];flags=0xc00 if i in marked else 0x800
            for e in range(3):
                other,j=near.get((t[(e+1)%3],t[e]),(c,-1))
                if other==c:edges.append(j)
                else:beside.add(ident(other));flags|=1<<e;edges.append(len(extern));extern.append(P('<IIH',0,ident(other),j))
            tr+=P('<6hI',*ids,*edges,flags)
        assert len(points)<32767 and len(ts)<32767,(c,len(ts))
        v=np.array(list(points),'f4');lo,hi=v.min(0),v.max(0);data=sub('NVER',11)+sub('DATA',P('<6I',cell,len(v),len(ts),len(extern),0,len(gates)))
        for tag,raw in (('NVVX',v.tobytes()),('NVTR',bytes(tr)),('NVDP',b''.join(P('<IHH',door,i,0) for door,i in gates.items())),('NVGD',self.grid(v,ts,lo,hi)),('NVEX',b''.join(extern))):
            if raw:data+=sub(tag,raw) if len(raw)<65536 else sub('XXXX',len(raw))+P('<4sH',tag.encode(),0)+raw
        return rec('NAVM',form,data,compress=True),[float(a) for a in v.mean(0)],sorted(beside)
    def grid(self,v,ts,lo,hi):
        """The game looks up a triangle by place: which ones touch each square of a coarse board."""
        n=max(1,min(12,math.ceil(math.sqrt(len(ts)/40))));w=np.maximum((hi-lo)[:2]/n,1);boxes=[[] for _ in range(n*n)];a=np.array(ts,'f8')[:,:,:2];low=np.clip(((a.min(1)-lo[:2])/w).astype(int),0,n-1);high=np.clip(((a.max(1)-lo[:2])/w).astype(int),0,n-1)
        for i,(p,q) in enumerate(zip(low,high)):
            for y in range(p[1],q[1]+1):
                for x in range(p[0],q[0]+1):boxes[y*n+x].append(i)
        return P('<I8f',n,float(w[0]),float(w[1]),*map(float,lo),*map(float,hi))+b''.join(P(f'<H{len(b)}H',len(b),*b) for b in boxes)
