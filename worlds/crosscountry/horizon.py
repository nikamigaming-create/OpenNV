"""Cook original distant terrain for TTW directly from our regional LAND.

One topological template for the entire job, authored with PyFFI. Replacing
the fixed-size data arrays in our own template keeps a rebuild of a thousand
tiles fast and doesn't depend on or distribute a source game's NIF data.
"""
from __future__ import annotations
from functools import lru_cache
import io
import math
import struct
import argparse
import time
from pathlib import Path
import numpy as np
from PIL import Image
from .atlas import Surface,REGIONS,CELL,landforms
from .records import DATA,P
from .signs import N,dds
from . import distant_water

INTERVALS=32
# The nearest tiles lie under the real ground round the traveller, and take its shape twice as finely.
NEAR=64

def settings(r):return DATA/'LODSettings'/(r.key+'.DLODSettings')
def tiles(r):
    # Always whole families of four. Where one of the four is missing the game goes on drawing the coarse tile above them,
    # through the near ground as well.
    for level,hx,hy in ((4,16,32),(8,32,32),(16,32,32)):
        for y in range(-hy,hy,level):
            for x in range(-hx,hx,level):yield level,x,y

def filenames(r,level,x,y):
    key=r.key
    tail=f'.Level{level}.X{x}.Y{y}'
    yield DATA/f'meshes/landscape/lod/{key}/{key}{tail}.nif'
    for kind in ('Diffuse','Normals'):
        yield DATA/f'textures/landscape/lod/{key}/{kind}/{key}.n{tail}.dds'
def paths(r):
    yield settings(r)
    for args in tiles(r):yield from filenames(r,*args)

def topology(intervals=INTERVALS):
    grid=intervals+1
    uv=[(x/intervals,y/intervals) for y in range(grid) for x in range(grid)]
    tris=[]
    for j in range(intervals):
        for i in range(intervals):
            k=j*grid+i
            if (i^j)&1:
                tris.extend(((k,k+1,k+grid),(k+1,k+grid+1,k+grid)))
            else:tris.extend(((k,k+1,k+grid+1),(k,k+grid+1,k+grid)))
    rim=[]
    for start,step in ((0,1),(intervals,grid),(grid**2-1,-1),(intervals*grid,-grid)):
        rim.extend(start+step*j for j in range(intervals))
    return skirts(uv,tris,rim)

def skirts(uv,tris,rim):
    base=len(uv)
    uv.extend(uv[i] for i in rim)
    for i,k in enumerate(rim):
        nxt=(i+1)%len(rim)
        tris.extend(((k,base+i,base+nxt),(k,base+nxt,rim[nxt])))
    if len(uv) >= 65536 or len(tris) >= 65536:
        raise ValueError('Distant terrain exceeds one native triangle block')
    return np.array(uv,dtype='<f4'),tris,base


def corridor(level, west):
    """Keep full LAND resolution along the carriageway at every distance.

    Where the height field no longer carries asphalt, double the pitch in
    steps until it agrees with the regular outer tiles. Connect every edge
    sample on the fine side to the coarse side without T junctions.
    """
    extent = level * CELL
    outer = extent // INTERVALS
    columns = []
    step, x = 128, 0
    while x <= extent:
        columns.append((extent - x if west else x, step))
        if x >= 32 * step and step < outer:
            step *= 2
        x += step
    if west:
        columns.reverse()
    uv, tris, rows = [], [], []
    for x, stride in columns:
        row = list(range(len(uv), len(uv) + extent // stride + 1))
        rows.append(row)
        uv.extend((x / extent, y / extent) for y in range(0, extent + 1, stride))
        if len(rows) == 1:
            continue
        left, right = rows[-2:]
        i = j = 0
        while i < len(left) - 1 or j < len(right) - 1:
            a, b = left[i], right[j]
            ay = uv[left[i + 1]][1] if i + 1 < len(left) else 2
            by = uv[right[j + 1]][1] if j + 1 < len(right) else 2
            if ay == by:
                c, d = left[i + 1], right[j + 1]
                if (x // stride - 1 + j) % 2:
                    tris.extend(((a, b, c), (b, d, c)))
                else:
                    tris.extend(((a, b, d), (a, d, c)))
                i += 1
                j += 1
            elif ay < by:
                tris.append((a, b, left[i + 1]))
                i += 1
            else:
                tris.append((a, b, right[j + 1]))
                j += 1
    rim = ([row[0] for row in rows[:-1]] + rows[-1][:-1]
           + [row[-1] for row in rows[:0:-1]] + rows[0][:0:-1])
    return skirts(uv, tris, rim)

def savev(dest,p):dest.x,dest.y,dest.z=map(float,p)
def write(d):
    stream=io.BytesIO()
    d.write(stream)
    return stream.getvalue()

def nodes():
    d=N.Data(version=0x14020007,user_version=11,user_version_2=34)
    d.header.endian_type=1
    d.header.export_info.creator=b'Filthy Casuals'
    root=N.BSMultiBoundNode()
    d.roots=[root]
    root.flags=2062
    root.unknown_short_1=8
    root.scale=1
    root.rotation.set_identity()
    root.multi_bound=N.BSMultiBound()
    root.multi_bound.data=N.BSMultiBoundAABB()
    return d,root

def lighting(paths,terrain=True):
    prop=N.BSShaderPPLightingProperty()
    prop.smooth=1
    prop.shader_type=1
    prop.shader_flags.sf_unknown_3=int(terrain)
    prop.shader_flags.sf_non_projective_shadows=1
    prop.shader_flags_2.sf_2_lod_landscape=int(terrain)
    prop.texture_clamp_mode=0
    prop.unknown_float_4=8
    prop.unknown_float_5=1
    prop.texture_set=N.BSShaderTextureSet()
    tex=prop.texture_set
    tex.num_textures=6
    tex.textures.update_size()
    for i,path in enumerate(paths):
        name=str(path.relative_to(DATA)).replace('/','\\')
        tex.textures[i]=('Data\\'+name).encode('ascii')
    return prop

def morph(geometry,count):
    extra=N.NiAdditionalGeometryData()
    geometry.additional_data=extra
    extra.num_vertices=count
    extra.num_block_infos=1
    extra.block_infos.update_size()
    attr=extra.block_infos[0]
    attr.data_type=1
    attr.num_channel_bytes_per_element=4
    attr.num_channel_bytes=count*4
    attr.num_total_bytes_per_element=4
    attr.unknown_byte_1=2
    extra.num_blocks=1
    extra.blocks.update_size()
    payload=extra.blocks[0]
    payload.has_data=True
    payload.block_size=count*4
    payload.num_blocks=1
    payload.block_offsets.update_size()
    payload.num_data=1
    payload.data_sizes.update_size()
    payload.data_sizes[0]=4
    payload.data.update_size()
    return payload

def shape_for(d,root,uv,tris,paths):
    o=N.NiTriShape()
    root.add_child(o)
    o.flags=14
    o.unknown_short_1=8
    o.rotation.set_identity()
    o.scale=1
    o.add_property(lighting(paths))
    a=N.NiTriShapeData()
    o.data=a
    a.num_vertices=len(uv)
    a.has_vertices=True
    a.vertices.update_size()
    a.num_uv_sets=1
    a.uv_sets.update_size()
    a.consistency_flags=0
    for pos,st,(x,y) in zip(a.vertices,a.uv_sets[0],uv):
        savev(pos,(x,y,-111111.5))
        st.u,st.v=float(1-x),float(y)
    a.vertices[0].x=-333371.
    a.set_triangles(tris)
    block=morph(a,len(uv))
    for pos,b in enumerate(P('<f',-222222.5)):block.data[0][pos]=b
    savev(root.translation,(-333331.,-333332.,0))
    savev(root.multi_bound.data.position,(-333341.,-333342.,-333343.))
    savev(root.multi_bound.data.extent,(333351.,333352.,333353.))
    savev(a.center,(-333361.,-333362.,-333363.))
    a.radius=333364.
    return a

@lru_cache(None)
def template(length, detail=0, water=(), intervals=INTERVALS):
    uv,tris,base=corridor(abs(detail), detail < 0) if detail else topology(intervals)
    d,root=nodes()
    names=[DATA/('a'*length),DATA/('b'*length)]
    shape_for(d,root,uv,tris,names)
    sheets = distant_water.sheets(water)
    for sheet in sheets:
        sheet.attach(root)
    data=write(d)
    for sheet in sheets:
        data = sheet.segments(data)
    def offset(b):
        if data.count(b)!=1:raise ValueError((b[:30],data.count(b)))
        return data.index(b)
    positions=[offset(P('<f',v)) for v in (-333331.,-333341.,333351.,-333361.,-222222.5)]
    positions.append(offset(P('<3f',-333371.,0,-111111.5)))
    positions+=[offset(c*length) for c in (b'a',b'b')]
    if sheets:
        key = P('<3f', *distant_water.ORIGIN)
        if data.count(key) != len(sheets):
            raise ValueError('Wrong number of terrain water origins')
        start = 0
        for _ in sheets:
            at = data.index(key, start)
            positions.append(at)
            start = at + len(key)
    return uv,data,positions,base

# Muted albedos for the distant material mix. The diffuse map contains only
# procedural gradients and noise with the authored vertex colours.
PIGMENT={
 0x1545f:(85,83,73),0x15455:(103,100,91),0x1356b2:(85,69,54),
 0x3a764:(99,106,98),0x2fae3:(98,92,79),0x103ff7:(124,118,101),
 0x15457:(94,88,76),0x20524:(134,132,121),0x9565c:(73,60,46),
 0x357ba:(114,101,84),0x357b8:(174,166,145),0x1f958:(68,67,61),
 0x1545a:(73,70,60),0x15459:(76,74,68),0x1f95c:(71,74,69),
 0x38a26:(66,65,54),0x357b6:(96,90,68),0x103ff4:(139,134,121),
 0x38a28:(86,83,69),0xbc119:(57,61,59),0x14c70:(102,97,87),0x2fae4:(73,70,61),
}
PIGMENT.update(zip(landforms.BRUSH,((96,87,66),(119,102,80),(104,94,70),(136,128,96),
                                   (93,97,61),(78,79,56),(95,83,62),(91,94,79)),strict=True))
def albedo(t):
    r=t.r
    rgb=np.array(PIGMENT[r.soil],dtype='f')
    for k,weight in ((r.hill,t.hills),(landforms.BRUSH[r.number-1],t.grass),
                     (r.trail,t.dirt),(0x1f95c,t.asphalt)):
        rgb=rgb+(np.array(PIGMENT[k],dtype='f')-rgb)*weight[:,:,None]
    return np.clip(rgb*t.color/255,10,235).astype('u1')

def heights(t,x,y):
    ix=np.rint((x-t.x0)/128).astype(int)+1
    iy=np.rint((y-t.y0)/128).astype(int)+1
    ix=np.clip(ix,1,t.heights.shape[1]-2)
    iy=np.clip(iy,1,t.heights.shape[0]-2)
    z=t.heights[iy,ix].astype('f')*8
    # Above the playable boundary the relief rolls into distant ridgelines,
    # with every shared edge sampling the same function at any tile level.
    dist=np.hypot(x-(ix-1)*128-t.x0,y-(iy-1)*128-t.y0)
    far=landforms.fade(dist/11000)
    seed=t.r.seed
    peaks=.96+.3*np.sin(x/4350+y/6601+seed)+.32*np.sin(x/5917-y/3704)+.1*np.cos(x/1648+y/1907)
    # Low rises first, then hills, and the mountains only far out: three lines behind each other, and not one wall behind the border.
    beyond=230+t.r.peak*peaks*(.16+.3*landforms.fade((dist-9000)/16000)+.95*landforms.fade((dist-34000)/42000))
    if hasattr(t, 'coast_north'):
        weight = np.clip((t.coast_north - y) / 18000, 0, 1)
        # Low dunes to the west give way to open sea south of the last
        # port. Continue the offshore floor around the southern corner.
        mainland = landforms.fade((y - t.y0) / (3 * CELL))
        shore = np.where(x > 0, -860., -860. + mainland * (190 * peaks + 790))
        beyond = beyond * (1 - weight) + shore * weight
    return z+(beyond-z)*far,ix,iy

def under(t,x,y,pitch):
    """Heights for corners ``pitch`` apart, sunk where the ground dips between two of them. So the far ground never comes through the real one."""
    z=heights(t,x,y)[0]
    sink=np.zeros_like(z)
    half=pitch/2
    for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
        for way in (-half,half):
            between=heights(t,x+dx*way,y+dy*way)[0]
            other=heights(t,x+2*dx*way,y+2*dy*way)[0]
            sink=np.maximum(sink,(z+other)/2-between)
    return z-sink-UNDER
UNDER=16

def layer(t,level,x,y):
    mesh,day,normal=filenames(t.r,level,x,y)
    paths=[str(k.relative_to(DATA)).replace('/','\\').encode('ascii') for k in (day,normal)]
    length=len(paths[0])
    assert length==len(paths[1])
    detail = getattr(t, 'detail', lambda *_: 0)(level, x, y)
    water = distant_water.table(t, level, x, y)
    near=level==4 and not detail
    uv,raw,addresses,base=template(length, detail, water, NEAR if near else INTERVALS)
    size=level*CELL
    x0,y0=x*CELL,y*CELL
    vx,vy=uv[:,0]*size,uv[:,1]*size
    vz=under(t,x0+vx,y0+vy,size/NEAR) if near else heights(t,x0+vx,y0+vy)[0]
    if not np.isfinite(vz).all():raise ValueError(mesh)
    points=np.empty((len(vz),3),dtype='<f4')
    points[:,0],points[:,1],points[:,2]=vx,vy,vz
    # Vertices under the rim close any cracks at the lower resolution edge.
    points[base:,2]-=1600+level*54
    zmin=points[:,2].min()
    zmax=points[:,2].max()
    if water:
        heights_here = [z for column in water for z in column if z is not None]
        zmin = min(zmin, min(heights_here))
        zmax = max(zmax, max(heights_here))
    half=size/2
    dz=(zmax-zmin)/2
    zc=(zmax+zmin)/2
    sample=bytearray(raw)
    offset,mid,ext,center,extra,verts,diff,norm,*water_origins=addresses
    def insert(idx,data):
        sample[idx:idx+len(data)]=data
    insert(offset,P('<3f',x0,y0,0))
    for address in water_origins:
        insert(address, P('<3f', x0, y0, 0))
    insert(mid,P('<3f',x0+half,y0+half,zc))
    radius_xy = half + (distant_water.APRON if water and level == 4 else 0)
    insert(ext,P('<3f',radius_xy,radius_xy,dz+4))
    insert(center,P('<4f',half,half,zc,math.sqrt(half**2*2+dz**2)+3))
    insert(verts,points.tobytes())
    insert(extra,points[:,2].tobytes())
    insert(diff,paths[0])
    insert(norm,paths[1])
    if len(sample)!=len(raw):raise ValueError(mesh)
    return sample

def images(t,rgb,level,x,y):
    size=level*CELL
    count=128 if level<=8 else 64
    step=size/count
    dx=np.arange(-1,count+1,dtype='f')*step
    ax=x*CELL+dx[None,:]
    ay=y*CELL+dx[:,None]
    h,ix,iy=heights(t,ax,ay)
    g=rgb[iy,ix].astype('f')
    f=np.sin(ax/348+ay/604)*2+np.cos(ay/1144-ax/941)*2+np.sin(ax/105+ay/270)
    g+=f[:,:,None]
    gy,gx=np.gradient(h,step)
    nz=127/np.sqrt(gx**2+gy**2+1)
    normal=np.stack((-gx*nz+128,-gy*nz+128,nz+128),axis=2)
    for a in (g,normal):
        yield Image.fromarray(np.clip(a[1:-1,-2:0:-1],0,255).astype('u1'))

def prepare(t):
    r=t.r
    conf=settings(r)
    conf.parent.mkdir(exist_ok=True,parents=True)
    conf.write_bytes(P('<3I4hI',4,16,64,-32,-32,31,31,4))
    rgb=albedo(t)
    for count,key in enumerate(tiles(r),1):
        mesh,day,normal=filenames(r,*key)
        for p in (mesh,day,normal):p.parent.mkdir(parents=True,exist_ok=True)
        raw=layer(t,*key)
        mesh.write_bytes(raw)
        for path,im in zip((day,normal),images(t,rgb,*key)):
            dds(im,path.stem,path.parent)
    print(r.key,count,'terrain tiles',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('regions',nargs='*',type=int)
    a=p.parse_args()
    for r in REGIONS:
        if not a.regions or r.number in a.regions:began=time.time();prepare(Surface(r));print(round(time.time()-began),'s',flush=True)
