"""Stand a town, or the hand-made roadside places, on the land."""
import hashlib,math
from collections import defaultdict
import numpy as np
from PIL import Image
from . import nif
from .doors import CLIMB,kind_of
from .paint import Look,linear,gamma
from .nif import Skin
from .thin import thin,walls,soften
from .shape import tidy,Pile,lay
from .source import M,TURN,FRAME
CELL=4096
# Helpers of the other engine: painted shadows, loose pebbles by the thousand, sky and the far copy of the land.
LEFT={'TownShadows','ClassicSurfaceRelief','ClassicFlames','ExitGrids'}
SOFT=('plant','grass','flag','banner','curtain','cloth','rope','wire','cable','pebble','litter','paper')

JOINED=('_floor_','_cell_','_growth_')              # grouped models change with the place or the generation recipe

def matrix(row):return np.array(row,'f8').reshape(4,3)
def yaw_of(m):
    """Yaw and scale of a turn about the vertical, or None for anything else."""
    s=np.linalg.norm(m,axis=1)
    if s.max()-s.min()>.004*s.max() or abs(m[2,2]/s[2]-1)>1e-4 or np.linalg.det(m)<0:return None
    # The game turns clockwise seen from above.
    return math.degrees(math.atan2(-m[0,1],m[0,0]))%360,float(s.mean())

class Stand:
    """Models and where they go, ready for the plugin writer."""
    def __init__(self,key,painter,data,kept=None):
        self.kept=kept # A folder whose finished meshes are still good. Then only the places are worked out again.
        self.key,self.painter,self.data=key,painter,data;self.jobs={};self.refs=[];self.hung={};self.skipped=defaultdict(int)
    def model(self,name,pile,hard=True,origin=(0,0,0)):
        meshes=pile.meshes()
        if not meshes:return None
        kept=self.kept and not any(part in name for part in JOINED) and (self.kept/(name+'.nif')).is_file();solid=pile.solid() if hard and not kept else None
        lo=np.min([m.v.min(0) for m in meshes],0);hi=np.max([m.v.max(0) for m in meshes],0)
        self.jobs[name]=(None if kept else meshes,solid,tuple(np.clip(np.concatenate((np.floor(lo),np.ceil(hi))),-32000,32000).astype(int)));return name

    def surfaces(self,x,shape,at,turn,local,pile,said,fused=None):
        """Lay every part of a shape into a pile. Large merged shapes go to one pile for each cell."""
        for part in x.shapes[shape]:
            points,normals,uvs,tones,order=x.piece(part['piece'])
            size=np.ptp(points,axis=0);w=max(.1,float(np.hypot(size[0],size[2]))),max(.1,float(size[1]))
            if len(uvs)==len(points):
                r=np.ptp(uvs,axis=0);w=w[0]/max(.05,float(r[0])),w[1]/max(.05,float(r[1]))
            look=self.painter.look(x,part['material'],w)
            if look.skip or look.lay=='ground':continue
            rows=[matrix(part['at'])] if part['at'] else None
            if rows is None:
                many=part['many']
                if many['count']>150 and len(order)>30:self.skipped['loose pieces']+=many['count'];continue
                rows=list(x.raw[many['rows'][0]:many['rows'][0]+many['count']*48].view('<f4').reshape(-1,4,3).astype('f8'))
            for row in rows:
                whole=np.vstack((row[:3]@at[:3],row[3]@at[:3]+at[3]))
                made=lay(points,normals,uvs,tones,order,look,local,whole,turn)
                if made is None:continue
                soft=look.skin.blend or any(k in (said.get('model') or said.get('owned_model') or said.get('authored_model') or '').lower() for k in SOFT)
                if fused is None:pile.add(look.skin,made,look.both,not soft)
                else:
                    v,n,uv,c,t=made;mid=v[t].mean(1)+fused.origin
                    cells=np.floor(mid[:,:2]/fused.side).astype(int);keys,back=np.unique(cells,axis=0,return_inverse=True);back=back.reshape(-1)
                    for i,k in enumerate(keys):
                        q=t[back==i];keep,again=np.unique(q,return_inverse=True);k=tuple(int(a) for a in k);shift=fused.origin-fused.corner(k)
                        fused.piles[k].add(look.skin,((v[keep]+shift).astype('f4'),n[keep],uv[keep],c[keep],again.reshape(-1,3)),look.both,not soft)

    def put(self,x,origins,special={},swing=(),climbs=(),side=CELL):
        """``origins`` gives the game position and height of the export's middle for each thing. ``side``: how large a square of joined things may be."""
        use=defaultdict(int)
        for t in x.things:use[t['shape']]+=1
        fused={};models={}
        for t in x.things:
            if t.get('name') in LEFT:continue
            if t.get('source_serial') in swing:self.door(x,t,origins(t),models);continue
            climb=t.get('source_serial') in climbs
            origin,middle=origins(t);at=matrix(t['at']);still=np.allclose(at[:3],np.eye(3),atol=1e-5) and np.allclose(at[3],0,atol=1e-5)
            single=still or 'model' not in t and 'source_serial' not in t
            if single:
                key=tuple(np.round(origin,1));f=fused.setdefault(key,Fused(np.asarray(origin,'f8'),side));whole=at.copy();whole[3]-=middle
                self.surfaces(x,t['shape'],whole,TURN,False,None,t,f);continue
            # The place of a model: its own axes first, then the turn of the map.
            m=(FRAME@at[:3].T@FRAME.T).T;turn=TURN@FRAME.T;world=(turn@m.T).T;flat=yaw_of(world)
            if flat:key,base,(yaw,scale)=(t['shape'],'climb' if climb else None),np.eye(3),flat
            else:key,base,(yaw,scale)=(t['shape'],tuple(np.round(world,3).ravel())),None,(0.,1.)
            if key not in models:
                pile=Pile();own=np.zeros((4,3));own[:3]=np.eye(3) if base is not None else at[:3]
                self.surfaces(x,t['shape'],own,FRAME if base is not None else TURN,True,pile,t)
                name=f"{self.key}_{x.name}_{sum(k[1]!='door' for k in models):04}".replace('-','_');models[key]=self.model(name,pile,self.hard(x,t))
            # Another engine's still figure of somebody who now really stands there.
            if not models[key] or (t.get('name') or '').startswith('SourceCreature'):continue
            if climb:self.hung[models[key]]=CLIMB
            spot=TURN@(at[3]-middle)*M+origin;self.refs.append((models[key],tuple(spot),yaw,scale,('door',t['source_serial']) if climb else special.get(t.get('source_serial'))))
        for number,f in enumerate(fused.values()):
            for k,pile in sorted(f.piles.items()):
                name=f'{self.key}_{x.name}_cell_{number}_{k[0]}_{k[1]}'.replace('-','m')
                if self.model(name,pile):self.refs.append((name,tuple(f.corner(k)),0.,1.,None))
    def door(self,x,t,where,models):
        """A door gets its own model with the hinge in the middle, and the movement that suits it."""
        origin,middle=where;at=matrix(t['at']);lo,hi=x.bounds(t['shape'])
        wide=0 if hi[0]-lo[0]>=hi[2]-lo[2] else 2;hinge=(lo+hi)/2;hinge[1]=0;hinge[wide]=lo[wide]
        m=(FRAME@at[:3].T@FRAME.T).T;world=((TURN@FRAME.T)@m.T).T;flat=yaw_of(world);key=(t['shape'],'door')
        if not flat:self.skipped['odd doors']+=1;return
        if key not in models:
            pile=Pile();own=np.zeros((4,3));own[:3]=np.eye(3);own[3]=-hinge;self.surfaces(x,t['shape'],own,FRAME,True,pile,t)
            name=f'{self.key}_{x.name}_door_{sum(1 for k in models if k[1]=="door"):02}'.replace('-','_');models[key]=self.model(name,pile,hard=False)
            if models[key]:
                meshes,_,box=self.jobs[name];kind=self.hung[name]=kind_of(t.get('source_art') or '')
                self.jobs[name]=meshes,kind.swing(FRAME@np.eye(3)[wide]*(hi-lo)[wide]*M,(hi-lo)[1]*M),box
        if models[key]:self.refs.append((models[key],tuple(TURN@(at[3]+hinge@at[:3]-middle)*M+origin),*flat,('door',t['source_serial'])))
    def hard(self,x,t):
        label=(t.get('model') or t.get('owned_model') or t.get('authored_model') or '').lower()
        if any(k in label for k in ('plants/','grass','flags/','yucca','sagebrush','cactus')):return False
        lo,hi=x.bounds(t['shape']);return bool((hi-lo).max()>.45)

    def floors(self,x,g,origin,middle,only=None):
        """Made floors get their own picture, bare ground tints the land. Works in squares of the old map. Without a land (``g``) all ground is made. ``only``: the squares that are wanted."""
        squares={};shape=None
        for t in x.things:
            for part in x.shapes[t['shape']]:
                m=x.materials[part['material']] if part['material']>=0 else {'values':{}};v=m.get('values') or {}
                if 'source_tiles' not in v or not part['many'] or not t.get('name','').startswith(('Floor_','Recess_')):continue
                many=part['many'];rows=x.raw[many['rows'][0]:many['rows'][0]+many['count']*48].view('<f4').reshape(-1,4,3);tones=x.raw[many['tones'][0]:many['tones'][0]+many['count']*16].view('<f4').reshape(-1,4);shape=x.piece(part['piece'])
                for row,tone in zip(rows,tones):squares[int(round(float(tone[0])*100))+100*int(round(float(tone[1])*100))]=(row,v,t.get('name',''))
        if not squares:return
        tiles=self.painter.pixels(x,next(iter(squares.values()))[1]['source_tiles'])[...,:3];side=tiles.shape[0]//100;wild=self._wild(x)
        if not side:raise ValueError('the picture of the floors is empty: the exporter ran without a window')
        squares={k:r for k,r in squares.items() if 0<=k<10000 and (only is None or k in only) and (r[0][:3]**2).sum()>.5}
        low={k:float((shape[0]@r[0][:3]+r[0][3])[:,1].min()) for k,r in squares.items()};sunk={k for k,h in low.items() if h<-.15}
        near={k+a+100*b for k in sunk for a in (-1,0,1) for b in (-1,0,1)}
        chunks=defaultdict(list)
        for k,(row,v,name) in squares.items():
            px,py=k%100,k//100;patch=tiles[py*side:(py+1)*side,px*side:(px+1)*side].reshape(-1,3).mean(0);spot=TURN@(np.array(row[3],'f8')-middle)*M+origin
            if g and wild[k] and k not in near:g.tread(spot[0],spot[1],np.clip(gamma(linear(patch)*2.1)*255,70,250),.55);continue
            chunks[(px//10,py//10)].append((k,row,v))
        made={k for r in chunks.values() for k,_,_ in r}
        for (cx,cy),rows in sorted(chunks.items()):
            pile=Pile();path=self._floor(x,tiles,side,cx,cy,rows);skin=Skin(path,self.painter.flat())
            grit=Skin(self.painter.grit(),self.painter.flat(),blend=True);soft=Skin(path,self.painter.flat(),blend=True);points,normals,uvs,_,order=shape;corner=TURN@(np.mean([r[1][3] for r in rows],0).astype('f8')-middle)*M+origin
            for k,row,v in rows:
                p=points@row[:3]+row[3];px,py=k%100-cx*10,k//100-cy*10;uv=(uvs+[px,py])/10
                w=((p-middle)@TURN.T)*M+origin-corner+[0,0,3];o=order.reshape(-1,3)[:,::-1];n=np.broadcast_to([0,0,1.],w.shape)
                pile.add(skin,(w.astype('f4'),n.astype('f4'),uv.astype('f4'),np.ones((len(w),4),'f4'),o.astype('i4')))
                pile.add(grit,((w+[0,0,1.1]).astype('f4'),n.astype('f4'),((w+corner)[:,:2]/340).astype('f4'),np.ones((len(w),4),'f4'),o.astype('i4')),hard=False)
                # A floor that ends in the open breaks up into the dirt instead of stopping at a ruler's edge.
                for a,b,ends in ((1,0,uvs[:,0]>.5),(-1,0,uvs[:,0]<.5),(0,1,uvs[:,1]>.5),(0,-1,uvs[:,1]<.5)):
                    if k+a+100*b in made or not 0<=px+cx*10+a<100:continue
                    e=np.nonzero(ends)[0];q=w[e];away=w[e].mean(0)-w.mean(0);away[2]=0;away/=np.linalg.norm(away);far=np.array([96+62*math.sin(p[0]*.011+p[1]*.017)+34*math.sin(p[0]*.037-p[1]*.029) for p in q+corner])
                    v2=np.concatenate((q+[0,0,.4],q+away*np.maximum(14,far)[:,None]-[0,0,1.4]));u2=np.concatenate((uv[e],uv[e]-np.array([a,b])*(np.maximum(14,far)/1400)[:,None]));c2=np.ones((4,4),'f4');c2[2:,3]=0;f=np.array([[0,1,3],[0,3,2]])
                    if np.cross(v2[1]-v2[0],v2[3]-v2[0])[2]<0:f=f[:,::-1]
                    pile.add(soft,(v2.astype('f4'),np.broadcast_to([0,0,1.],v2.shape).astype('f4'),u2.astype('f4'),c2,f.astype('i4')),hard=False)
            name=f'{self.key}_{x.name}_floor_{cx}_{cy}'.replace('-','_')
            if self.model(name,pile):self.refs.append((name,tuple(corner),0.,1.,None))
        if not g:return
        # The land drops away under cellars and pits.
        for k in sunk:
            row=squares[k][0];spot=TURN@(np.array(row[3],'f8')-middle)*M+origin;i=int(round((spot[0]-g.x0)/128))+1;j=int(round((spot[1]-g.y0)/128))+1;deep=int(math.floor((origin[2]+low[k]*M-20)/8));g.heights[j,i]=min(g.heights[j,i],deep)
    def _wild(self,x):
        ids=x.floors;grounds=x.grounds;return [i<0 or (str(i) in grounds and grounds[str(i)]['wild']) for i in ids]
    def _floor(self,x,tiles,side,cx,cy,rows):
        """The old floor picture with real grain in it, ten squares to a side."""
        n=512;key=('floor','light',x.name,cx,cy,hashlib.sha1(tiles[cy*10*side:(cy+1)*10*side,cx*10*side:(cx+1)*10*side].tobytes()).hexdigest())
        def make():
            a=tiles[cy*10*side:(cy+1)*10*side,cx*10*side:(cx+1)*10*side];im=Image.fromarray((a*255).astype('u1'));soft=im.resize((a.shape[1]*3//5,a.shape[0]*3//5),Image.Resampling.BOX) if side>24 else im
            old=linear(np.asarray(soft.resize((n,n),Image.Resampling.BICUBIC),'f4')/255);v=rows[0][2]
            if self.painter.usable(v.get('soil_color')):
                s=linear(self.painter.pixels(x,v['soil_color'])[...,:3]);h,w=s.shape[:2];rep=v.get('repeat_meters',2.) or 2.
                u=(np.arange(n)/n*20/rep*w).astype(int);soil=s[u[:,None]%h,u[None]%w];grit=s[(u*3)[:,None]%h,(u*3)[None]%w]
                detail=np.maximum(.14,soil*3.9+grit*1.2);g=v.get('grain_strength',.65);dressed=old*(1+(detail-1)*g);weather=(soil*.84+grit*.16)*np.array(v.get('material_tint',(1,1,1,1))[:3],'f4')
                light=old@np.array([.213,.715,.072],'f4');t=np.clip(light/.15,0,1);t=t*t*(3-2*t);old=(dressed+(weather-dressed)*min(.92,v.get('finish_weight',.28)))*(.76+.65*t)[...,None]
            return gamma(np.minimum(old*1.8,.8))
        return self.painter._put(key,make)

class Fused:
    """What cannot be told apart is joined cell by cell."""
    def __init__(self,origin,side):self.origin,self.side=origin,side;self.piles=defaultdict(Pile)
    def corner(self,k):return np.array([(k[0]+.5)*self.side,(k[1]+.5)*self.side,self.origin[2]])

def write(job):
    """Runs in a worker: one mesh file."""
    name,path,meshes,solid=job
    if '_floor_' not in name:
        rows=thin([(m.v,m.n,m.uv,m.c,m.t) for m in meshes]);meshes=[nif.Mesh(m.skin,*tidy(*soften(*r))) for m,r in zip(meshes,rows) if r]
        if isinstance(solid,tuple) and len(solid[1])>200:solid=walls(solid)
    try:raw=nif.door(name,meshes,solid) if isinstance(solid,nif.Swing) else nif.static(name,meshes,solid);fault=''
    except RuntimeError as e:raw=nif.static(name,meshes);fault=str(e)
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);return name,len(raw),fault,sum(len(m.t) for m in meshes),len(meshes)
