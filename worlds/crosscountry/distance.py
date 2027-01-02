"""Original low-detail silhouettes, segmented per exterior cell.

An object belongs to the same cell as its full-resolution reference. When
the grid moves, the renderer retires exactly that cell's indices. Keep the
height and the footprint in world space even on a hillside or a river bank.
"""
from __future__ import annotations
import math
from collections import defaultdict
from functools import lru_cache
import numpy as np
from PIL import Image
from .records import DATA,P
from .atlas import CELL, DECK, DECK_Z, PIER, PIER_Z
from .horizon import N,nodes,write,savev,lighting,dds

def destination(r,x,y):
    return DATA/f'meshes/landscape/lod/{r.key}/blocks/{r.key}.Level4.X{x}.Y{y}.nif'
def textures(r):
    directory=DATA/f'textures/landscape/lod/{r.key}/blocks'
    return [directory/(r.key+'.Buildings'+suffix+'.dds') for suffix in ('','_n')]

@lru_cache(None)
def shell(r,coloured=False):
    # Get the Bethesda block table, transform and shader data from PyFFI.
    # Only the vertex and triangle streams vary in size. NIF 20.2.0.7 for
    # this title stores a segment as one byte, first index, triangle count.
    d,root=nodes()
    o=N.BSSegmentedTriShape()
    root.add_child(o)
    o.flags=14
    o.unknown_short_1=8
    o.rotation.set_identity()
    o.scale=1
    prop=lighting(textures(r),False)
    prop.shader_flags_2.sf_2_lod_building=1
    o.add_property(prop)
    savev(o.translation,(-77771,-77772,0))
    box=root.multi_bound.data
    savev(box.position,(-77773,-77774,0))
    savev(box.extent,(77775,77776,77777))
    o.num_segments=16
    o.segment.update_size()
    o.segment[0].internal_index=333
    a=o.data=N.NiTriShapeData()
    a.num_vertices=3
    a.has_vertices=True
    a.vertices.update_size()
    a.has_normals=True
    a.normals.update_size()
    a.extra_vectors_flags=16
    a.tangents.update_size()
    a.bitangents.update_size()
    if coloured:
        prop.shader_flags_2.sf_2_vertex_colors=1
        a.has_vertex_colors=True
        a.vertex_colors.update_size()
    a.num_uv_sets=1
    a.uv_sets.update_size()
    a.consistency_flags=0
    a.set_triangles([(0,1,2)])
    a.vertices[0].x=-77778
    raw=write(d)
    def where(value):
        if raw.count(value)!=1:raise ValueError(value)
        return raw.index(value)
    sizes=list(d.header.block_size)
    assert sizes[4]==218+48*coloured and o.num_segments==16
    fields=[where(P('<f',n)) for n in (-77771,-77773,77775)]
    fields.append(where(P('<II',16,333))+4)
    fields.append(where(P('<7I',*sizes))+16)
    fields.append(where(P('<f',-77778))-9)
    return raw,fields

def unit(v):
    return v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-7)

def encode(r,origin,v,coords,t,parts,*,shading=(),colours=None):
    """``colours``: red, green, blue and how solid each point is, if the points have colours of their own."""
    coloured=colours is not None
    template,(base,mid,ext,seg,size,data)=shell(r,coloured)
    payload=bytearray(template)
    def paste(addr,content):payload[addr:addr+len(content)]=content
    assert len(parts)==16 and sum(parts)==len(t)
    assert 0<len(t)<65536 and 0<len(v)<65536
    cursor=0
    for i,count in enumerate(parts):
        paste(seg+9*i,P('<BII',0,cursor,count))
        cursor+=3*count
    # Triangles have outward winding. Retain the smooth surface normals
    # on the tree trunks and strata. Separate building walls are flat.
    points=np.asarray(v,dtype='<f4')-np.array(origin,dtype='<f4')
    uv=np.asarray(coords,dtype='<f4')
    tri=np.asarray(t,dtype='<u2')
    assert tri.max()<len(v) and np.isfinite(points).all()
    a,b,c=points[tri[:,0]],points[tri[:,1]],points[tri[:,2]]
    n=np.cross(b-a,c-a)
    normals=np.zeros_like(points)
    for i in range(3):np.add.at(normals,tri[:,i],n)
    normals=unit(normals)
    for start, values in shading:
        normals[start:start+len(values)] = values
    up=np.zeros_like(normals)
    up[:,2]=1
    up[abs(normals[:,2])>.97,:]=(0,1,0)
    tangent=unit(np.cross(up,normals))
    bitangent=unit(np.cross(normals,tangent))
    if shading:
        # Project texture-space derivatives onto the imported smooth normals.
        # Keep a valid fallback on collapsed UVs and untextured primitives.
        du = uv[tri[:, 1]] - uv[tri[:, 0]]
        dv = uv[tri[:, 2]] - uv[tri[:, 0]]
        determinant = du[:, 0] * dv[:, 1] - du[:, 1] * dv[:, 0]
        sign = np.sign(determinant)[:, None]
        along = ((b - a) * dv[:, 1:] - (c - a) * du[:, 1:]) * sign
        across = ((c - a) * du[:, :1] - (b - a) * dv[:, :1]) * sign
        tx, ty = np.zeros_like(points), np.zeros_like(points)
        for i in range(3):
            np.add.at(tx, tri[:, i], along)
            np.add.at(ty, tri[:, i], across)
        tx -= (tx * normals).sum(axis=1, keepdims=True) * normals
        valid = np.linalg.norm(tx, axis=1) > 1e-6
        tangent[valid] = unit(tx[valid])
        bitangent = unit(np.cross(normals, tangent))
        bitangent[(bitangent * ty).sum(axis=1) < 0] *= -1
    lo,hi=points.min(axis=0),points.max(axis=0)
    half=(hi-lo)*.5
    center=lo+half
    paste(base,P('<3f',*origin))
    paste(mid,P('<3f',*(center+origin)))
    paste(ext,P('<3f',*(half+2)))
    raw=b''.join([P('<IHBBB',0,len(v),0,0,1),points.tobytes(),P('<3B',1,16,1),
          normals.tobytes(),tangent.tobytes(),bitangent.tobytes(),
          P('<4fB',*center,float(np.linalg.norm(half))+1,coloured),
          np.asarray(colours,dtype='<f4').tobytes() if coloured else b'',uv.tobytes(),
          P('<HiHIB',0,-1,len(tri),len(tri)*3,1),tri.tobytes(),bytes(2)])
    assert len(raw)==44+(56+16*coloured)*len(v)+len(t)*6
    paste(size,P('<I',len(raw)))
    payload[data:data+218+48*coloured]=raw
    return payload

# Painted from the same palette as the far terrain. Atlas coordinates address
# separate padded swatches. Coarse variation survives the low mip levels.
TIMBER,STUCCO,CONCRETE,GLASS,IRON,OXIDE,DUST,PINE,BARK,STONE,COAL,SAND,BRICK,SALT,ROAD,WHITE=range(16)
PALETTE=[(90,73,57),(161,146,119),(115,112,105),(54,56,53),
         (91,93,86),(119,73,54),(155,128,95),(57,64,47),
         (60,51,45),(103,92,77),(71,68,60),(154,133,102),
         (114,84,63),(170,167,152),(83,83,78),(202,187,159)]

def material(r,atlas=None):
    palette=np.asarray(PALETTE,'f')
    if r.number<=3:palette[STONE]=(128,105,86)
    if r.number>=5:palette[STONE]=(87,83,77)
    rng=np.random.default_rng(551+r.number)
    squares=palette.reshape(4,4,3).repeat(64,axis=0).repeat(64,axis=1)
    squares+=rng.normal(0,8,(256,256,1))+rng.normal(0,3,(256,1,1))
    normal=Image.new('RGB',(256,256),(128,128,255))
    images = (Image.fromarray(squares.clip(5,242).astype('u1')), normal)
    if atlas is not None:
        images = atlas.images(images)
    for p,img in zip(textures(r), images, strict=True):
        p.parent.mkdir(parents=True,exist_ok=True)
        dds(img,p.stem,p.parent)

# Heights are measured above each object's footing. Deliberately omit close
# dressing, boarded windows, cables and moving traffic at this scale.
H={
 'water':432,'tower':1732,'mill':603,'silo':1032,'barn':750,'church':1319,
 'house':623,'house2':427,'burned':590,'bombed':447,'cafe':414,'pump':373,
 'clinic':308,'court':787,'intake':203,
 'gas':769,'motel':773,'shed':338,'office':619,'hall':481,'station':403,
 'signal':655,'train':347,'carriage':336,'engine':347,'freight':309,
 'truck':227,'lorry':227,'fire':261,'motor':265,'tin':97,'blue':103,
 'coach':281,'hoist':480,'boiler':347,'plant':301,'shell':287,'lamp':543,
 'pole':529,'mast':2477,'watch':1045,'tent':299,'fly':241,'tug':817,
 'boat':183,'vat':140,'rotor':604,'shelter':228,'bus':264,'awning':313,
 'booth':236,'canopy':220,'polelight':935,
}
TREES={0x7df7a:(182,956),0x7df7b:(151,484),0x155ab:(62,573),0x155a9:(74,723),
       0x15448:(79,491),0x15445:(58,352),0x5dac9:(196,221)}
# Rocks that are closed all round. The limestone cliffs and the long canyon strips of the game are open shells for hillsides.
ROCKS={0x11988a:(347,250,181),0x11987b:(271,260,247),0x11987c:(330,247,225),0x119883:(324,260,127),0x119882:(213,146,111),
       0x200a53d:(347,250,181),0x200a542:(324,260,127),0x200a543:(213,146,111),      # the same, as pale as the dry lake
       0x20094f6:(347,250,408),0x20094ef:(324,260,259),0x20094ee:(213,146,223)}      # and red, and standing on their foot
@lru_cache(None)
def catalog():
    from .towns import KIT
    from .lots import FITTINGS
    objects={i:(k,dz,w,h,H[k]) for k,(i,dz,w,h) in {**KIT,**FITTINGS}.items() if k in H}
    objects.update({i:('tree',0,w,w,h) for i,(w,h) in TREES.items()})
    objects.update({i:('rock',0,w,h,z) for i,(w,h,z) in ROCKS.items()})
    objects.update({i:('pole',-4,71,25,534) for i in range(0x22608,0x2260c)})
    objects[0x14da1]=('pole',0,26,25,423)
    from .flyovers import SPAN,CURVE,RAMP,FREEWAY,BREACH
    objects.update({SPAN:('ruin',0,2450,793,2048),CURVE:('curve',0,3460,800,2048),
                    RAMP:('ramp',0,3360,792,2250),PIER:('bridge',PIER_Z,320,512,0),
                    DECK:('deck',DECK_Z,256,417,0),FREEWAY:('belt',0,512,1010,0),
                    BREACH:('breach',0,512,1010,0),0x172563:('gantry',0,37,716,490)})
    return objects

class Drawing:
    def __init__(self,terrain):
        self.terrain=terrain
        self.v=[]
        self.uv=[]
        self.t=[]
        self.shading=[]
        self.swatch=getattr(getattr(terrain,'atlas',None),'swatch',1.)
    def point(self,x,y,z):
        return (self.x+x*self.c+y*self.s,self.y+y*self.c-x*self.s,self.z+z*self.scale)
    def face(self,points,color,close=True):
        n=len(self.v)
        self.v.extend(points)
        lu,lv=(color%4+.5)/4,(color//4+.5)/4
        self.uv.extend((self.swatch*(lu+.094*math.cos(j*math.tau/len(points))),
                        self.swatch*(lv+.094*math.sin(j*math.tau/len(points))))
                       for j in range(len(points)))
        if close:
            self.t.extend((n,n+i-1,n+i) for i in range(2,len(points)))
    def profile(self,lower,upper,paint,top=None,smooth=False):
        # Both rings run counter-clockwise when viewed from above.
        m=len(lower)
        if smooth:
            n=len(self.v)
            self.face(lower,paint,False)
            self.face(upper,paint,False)
            for j in range(m):
                a,b=n+j,n+(j+1)%m
                self.t.extend(((a,b,b+m),(a,b+m,a+m)))
        else:
            for j in range(m):
                k=(j+1)%m
                self.face([lower[j],lower[k],upper[k],upper[j]],paint)
        if top is not None:self.face(upper,top)
    def rectangle(self,x,y,z,w,h):
        return [self.point(x+i*w,y+j*h,z) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    def box(self,x,y,w,h,bottom,ceiling,paint,roof=None,slope=1):
        self.profile(self.rectangle(x,y,bottom,w,h),self.rectangle(x,y,ceiling,w*slope,h),
                     paint,paint if roof is None else roof)
    def round(self,x,y,w,h,bottom,ceiling,paint,taper=1,offset=(0,0),count=6,cap=True):
        def ring(u,v,z,r):
            return [self.point(u+math.cos(i*math.tau/count)*w*r,v+math.sin(i*math.tau/count)*h*r,z)
                    for i in range(count)]
        self.profile(ring(x,y,bottom,1),ring(x+offset[0],y+offset[1],ceiling,taper),
                     paint,paint if cap else None,True)
    def viaduct(self,k,h):
        # The torn tips, curved deck and gaps between columns remain legible
        # at distance. Each slice follows the measured crown of its span.
        if k=='curve':
            spans=[(u,0.000089*u*u,2048) for u in (-3330,-2440,-1040,0,1040,2440,3320)]
        elif k=='ramp':
            spans=[(-2390,0,2250),(-1610,0,2260),(0,0,2130),(1610,0,1872),
                   (3100,0,1512),(4120,0,1230)]
        else:spans=[(u,0,2048) for u in (-2370,-1610,0,1610,2370)]
        for j,((a,b,c),(d,e,f)) in enumerate(zip(spans,spans[1:])):
            # Narrow and stagger the exposed ends.
            a0=289 if j==0 else 0
            d1=231 if j==len(spans)-2 else 0
            def deck(offset):
                return [self.point(a+a0,b-h,c+offset),self.point(d,e-h,f+offset),
                        self.point(d-d1,e+h,f+offset),self.point(a,b+h,c+offset)]
            lower=deck(-216)
            self.profile(lower,deck(14),CONCRETE,ROAD)
            self.face(lower[::-1],STONE)
            if j!=0 and a!=3100 and not (a==0 and k=='curve'):
                self.box(a,b,193,417,-420,c-471,CONCRETE)
                self.box(a,b,277,577,c-488,c-202,CONCRETE)
    def facade(self,k,w,h,z):
        if k in ('tower','watch','mast','mill','rotor'):
            size=26 if k in ('mill','rotor') else 42
            if k in ('tower','watch'):
                for u,v in ((1,1),(1,-1),(-1,1),(-1,-1)):
                    self.round(u*w*.60,v*h*.59,size,size,-56,z*.72,IRON,.8,(-u*w*.14,-v*h*.14),4,False)
                if k=='tower':
                    self.round(0,0,w*.92,h*.91,z*.63,z*.92,IRON,1,count=9,cap=False)
                    self.round(0,0,w*.92,h*.91,z*.92,z,COAL,.08,count=9)
                else:
                    self.box(-52,48,w*.76,h*.75,z*.68,z*.80,BARK)
                    self.box(-52,48,w*.65,h*.66,z*.8,z*.97,GLASS)
                    self.box(-52,48,w*.78,h*.8,z*.97,z,IRON)
            elif k=='mast':
                for a in range(3):
                    u,v=math.sin(a*math.tau/3)*w*.66,math.cos(a*math.tau/3)*h*.66
                    self.round(u,v,23,23,-60,z,OXIDE,.46,(-u*.94,-v*.94),3,False)
                for height in (.24,.50,.71):
                    self.round(0,0,w*(1-height)*.68,h*(1-height)*.68,z*height,z*height+32,IRON,1,count=3)
            else:
                self.round(0,0,65,65,-32,z*.81,IRON,.21,count=4)
                self.box(56,0,12,120,z*.63,z*.89,IRON)
                self.box(56,0,15,41,z*.55,z,IRON)
        elif k in ('water','vat','silo','boiler'):
            self.round(0,0,w,h,-50,z*.89,IRON if k!='silo' else SALT,count=9,cap=False)
            self.round(0,0,w,h,z*.89,z,COAL,.28,count=9)
        elif k in ('house','house2','barn','shed','church','burned','bombed'):
            eaves=z*.76 if k!='church' else 512
            wall={'barn':BRICK,'church':SALT,'burned':COAL,'bombed':STONE}.get(k,STUCCO)
            self.box(0,0,w*.92,h*.91,-54,eaves,wall,COAL)
            self.box(0,0,w*.98,h*.95,eaves-9,z if k!='church' else 780,
                     OXIDE if k=='barn' else BARK,slope=.05)
            if k=='church':
                self.box(0,h*.74,117,114,190,989,SALT)
                self.round(0,h*.74,151,151,980,z,COAL,.04,count=4)
            if k!='barn':
                for side in (-1,1):
                    for v in (-.51,.32):self.box(w*.92*side,h*v,4,71,eaves*.31,eaves*.74,GLASS)
        elif k in ('truck','fire','motor','lorry','tin','blue','coach','shell','train','carriage','engine'):
            color=OXIDE if k in ('fire','train','lorry') else IRON
            self.box(0,0,w*.96,h*.95,-42,z*.67,color)
            self.box(0,0,w*.80,h*.80,z*.67,z,GLASS,color)
        elif k=='tug':
            self.box(0,0,w*.96,h*.94,-68,272,OXIDE,IRON)
            self.box(0,132,w*.72,372,268,516,SALT)
            self.box(0,234,w*.60,194,512,612,IRON)
            self.round(0,-100,67,66,500,z,BARK)
        elif k in ('tent','fly','boat'):self.box(0,0,w,h,-52,z,DUST,slope=.1)
        elif k in ('pole','lamp','polelight'):
            self.round(0,0,12,12,-76,z,BARK,count=4,cap=False)
            self.box(0,0,w,10,z-60,z-39,BARK)
        elif k in ('shelter','bus','awning','booth','canopy'):
            for side in (-1,1):self.box(side*w*.81,0,9,h*.83,-4,z*.80,BARK)
            self.box(0,0,w,h,z*.78,z,OXIDE if k in ('booth','bus') else IRON,slope=.67)
        elif k=='bridge':
            self.box(0,0,w*.66,h*.93,-1800,-291,CONCRETE)
            self.box(0,0,w,h,-299,-48,CONCRETE)
        elif k in ('deck','belt','breach'):
            self.box(0,0,w,h,-64,8,CONCRETE,ROAD)
            if k=='deck':
                for side in (-1,1):self.box(0,side*390,w,22,8,97,CONCRETE)
            else:
                self.box(0,0,w,29,8,81,CONCRETE)
                if k=='breach':
                    for side in (-1,1):self.box(0,side*1110,423,294,0,516,CONCRETE)
        elif k=='gantry':
            for side in (-1,1):self.box(0,side*703,25,23,-12,457,IRON)
            self.box(0,0,w,h,319,z,PINE)
        elif k in ('curve','ramp','ruin'):
            self.viaduct(k,h)
        else:
            if k in ('gas','hoist'):z*=.59
            if k=='motel':
                self.box(291,80,w*.4,h*.90,-68,z,BRICK,IRON)
                self.box(-396,h*.62,w*.59,h*.27,-66,z,BRICK,IRON)
                for i in (-1,1):self.box(-128,80,54,h*.91,z*(.45+.22*i),z*(.63+.22*i),GLASS)
            else:
                self.box(0,0,w*.88,h*.87,-56,z*.95,CONCRETE)
                self.box(0,0,w*.93,h*.91,z*.92,z,IRON)
                for i in (-1,1):self.box(0,i*h*.87,w*.57,14,z*.33,z*.66,GLASS)
    def sketch(self,base,x,y,z,yaw,scale):
        a=math.radians(yaw)
        self.x,self.y,self.z=x,y,z
        self.c,self.s,self.scale=math.cos(a)*scale,math.sin(a)*scale,scale
        structure = getattr(self.terrain, 'structures', {}).get(base)
        if structure is not None:
            structure.far(self)
            return
        k,dz,w,h,height=catalog()[base]
        self.z-=dz*scale
        if k=='tree':
            root=min(-50,(self.terrain.footing(x,y)-self.z-25)/scale)
            self.round(0,0,15,15,root,height*.94,BARK,.31,(w*.11,0),count=4,cap=False)
            if base in (0x7df7a,0x7df7b):
                # These are burned conifers with fine exposed branch stubs.
                # At distance, keep the branching silhouette of the NIF.
                for side in (-1,1):
                    self.round(0,0,9,9,height*.37,height*(.58+.08*side),BARK,.17,
                               (side*w*.78,-h*.27),3,False)
                    self.round(0,0,7,7,height*.61,height*(.78-.075*side),BARK,.17,
                               (side*w*.62,h*.39),3,False)
            else:
                for side in (-1,1):
                    self.round(0,0,11,11,height*.39,height*(.73+.11*side),BARK,.21,
                               (side*w,.45*h),3,False)
        elif k=='rock':
            # Irregular stepped roof line and an apron below the slope.
            seed=x*.031+y*.024
            level=[]
            for i in range(7):
                b=math.tau*i/7
                a=.85+.15*math.cos(i+seed)
                level.append((math.cos(b)*w*a,math.sin(b)*h*a))
            low=[self.point(u*1.08,v*1.08,-720) for u,v in level]
            mid=[self.point(u,v,height*(.45+.18*math.cos(u+seed))) for u,v in level]
            high=[self.point(.62*u,.71*v,height*(.90+.10*math.sin(v+seed))) for u,v in level]
            self.profile(low,mid,STONE,None,True)
            self.profile(mid,high,STONE,STONE,True)
        else:self.facade(k,w,h,height)

def sections(scene):
    bins=defaultdict(lambda:[[] for _ in range(16)])
    rows=getattr(getattr(scene,'terrain',None),'cell_rows',{})
    for ref in scene.distant:
        base,x,y,*rest=ref
        u,v=int(x//CELL),int(y//CELL)
        v=rows.get((base,x,y),v)
        bx,by=u//4*4,v//4*4
        # X is the outside loop in the engine's block segment table.
        bins[(bx,by)][(u-bx)*4+(v-by)].append(ref)
    return bins

def cook(scene):
    r=scene.r
    material(r,getattr(scene.terrain,'atlas',None))
    outputs=[]
    triangles=0
    for (x,y),items in sorted(sections(scene).items()):
        d=Drawing(scene.terrain)
        parts=[]
        for group in items:
            start=len(d.t)
            for ref in group:d.sketch(*ref)
            parts.append(len(d.t)-start)
        raw=encode(r,(x*CELL,y*CELL,0),d.v,d.uv,d.t,parts,shading=d.shading)
        file=destination(r,x,y)
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(raw)
        outputs.append([x,y])
        triangles+=len(d.t)
    # A changed tree line can retire a whole block. Only retire our own
    # generated filenames under this region in the current cook directory.
    present={destination(r,x,y) for x,y in outputs}
    for x in range(-8,8,4):
        for y in range(-28,28,4):
            path=destination(r,x,y)
            if path not in present and path.exists():path.unlink()
    print(r.key,len(outputs),'object blocks',len(scene.distant),'objects',triangles,'distant triangles',flush=True)
    return outputs
