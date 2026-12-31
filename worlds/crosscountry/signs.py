"""What the road signs of the Long Haul say, and the plain mesh kit its own few pieces share.

The boards themselves are the game's own: see boards.py. Faces look toward -Y.
"""
import time
time.clock=getattr(time,'clock',time.perf_counter)
import io
from pathlib import Path
from functools import lru_cache
import struct

import numpy as np
from PIL import Image,ImageDraw,ImageFont
from pyffi.formats.nif import NifFormat as N

from .records import sub,rec,P,DATA,SELF,WORK
from .atlas import REGIONS

FOLDER='FCTheLongHaul'
HAVOK=6.999125                           # game units to one of the physics
MESH=DATA/'meshes'/FOLDER
TEX=DATA/'textures'/FOLDER
LOT_SUBS=('OPEN TIL DUSK','CASH ONLY','PARTS & WATER','NO TRESPASSING',
          'WATCH YOUR STEP','KEEP MOVING','SALVAGE YARD','CHECK TIRES')

def catalog():
    for k,(a,b) in enumerate([('WEST PASS','Freight Yard'),('JEAN','Quarry Road'),
                               ('SPRINGVALE','Motor Pool'),('FAIRFAX','Valley Road')]):
        yield 0x1100+k,'US ROUTE 66',a,b,'mile',0
    from .lots import lots,board,through
    for r in REGIONS:
        for p in lots(r):
            tag='SERVICE ROAD' if through(r,p) else 'NO OUTLET'
            sub_line=LOT_SUBS[(r.number*3+p.number)%len(LOT_SUBS)]
            yield board(r,p),tag,p.title.upper(),sub_line,'west' if through(r,p) else 'quiet',0
    yield 0x1104,'CASH ONLY','TOLL AHEAD','KILL YOUR LIGHTS','war',0
    yield 0x1105,'ROAD OUT','TURN BACK','NO THROUGH TRAFFIC','war',0
    yield 0x1106,'ROAD CREW','SERVICE','PARTS · WATER · BEDS','quiet',0
    yield 0x1107,'BACK ROAD','ROUGH GRADE','WATCH FOR TRUCKS','spur',0
    yield 0x1108,'ROAD RADIO','DISPATCH','PARK FIRST','west',0
    yield 0x1109,'ROAD CLOSED','WASHOUT','FOLLOW DETOUR','war',0
    yield 0x110a,'THRU TRAFFIC','DETOUR','FOLLOW THE BARRELS','spur',-1
    yield 0x110b,'THRU TRAFFIC','DETOUR','FOLLOW THE BARRELS','spur',1
    yield 0x110c,'OLD TRAIL','KEEP RIGHT','DEAD END AHEAD','spur',1
    yield 0x110d,'OLD TRAIL','KEEP LEFT','DEAD END AHEAD','spur',-1
    yield 0x110e,'WHEEL RUTS','CROSSING','KEEP IN LOW GEAR','quiet',2
    yield 0x110f,'HAUL ROAD','STEEP GRADE','SLOW FOR TRAFFIC','spur',2
    yield 0x1411,'UNDERPASS','Lower Beltway','VALLEY ROAD', 'west',2
    yield 0x1412,'WEST LOOP','Lower Beltway','FIVE CORNERS','mile',1
    yield 0x1413,'WEST LOOP','Lower Beltway','FIVE CORNERS','mile',-1
    yield 0x1414,'OLD ROUTE 66','Five Corners','SERVICE & FUEL','mile',2
    yield 0x1415,'NEXT JUNCTION','Valley Road','FAIRFAX & D.C.','west',2
    for r in REGIONS:
        n=0x1200+16*r.number
        serial=f'MILE {r.number*28}'
        for i,d in enumerate((1,-1)):
            yield n+i,'BYPASS',r.town,r.low,'mile',r.side*d
            yield n+2+i,'DEAD END',r.end,'NO OUTLET','spur',r.side*d
            name='WESTBOUND' if d==1 else 'EASTBOUND'
            if 1<=r.number-d<=8:dest=REGIONS[r.number-d-1].name
            else:dest='Mojave' if d==1 else 'D.C.'
            yield n+4+i,name,dest,'THRU TRAFFIC','west',2
        yield n+6,serial,r.name,r.high,'mile',0
        yield n+7,'POP. ---',r.town,'LOCAL TRAFFIC','quiet',0
        yield n+8,'DANGER',r.cut,'RAIDER TERRITORY','war',0
        yield n+9,'END OF LINE',r.end,'KEEP ROAD CLEAR','quiet',0
        yield n+10,'FRONTAGE',r.low,'LOCAL SERVICES','mile',0
        yield n+11,'EXPRESS',r.high,'HIGH ROAD','west',0
        yield n+12,'BYPASS',r.town,r.low,'mile',2
        yield n+13,'HIGH ROAD',r.high,'THROUGH ROUTE','west',2

@lru_cache(None)
def font(size):return ImageFont.truetype('C:/Windows/Fonts/arialnb.ttf',size)

def dds(im,name,folder=TEX,*,cutout=False):
    # Populate the complete mip chain for distant oblique text in both eyes.
    stream=bytearray()
    n=0
    while True:
        f=io.BytesIO()
        im.save(f,format='DDS',pixel_format='DXT5' if cutout else 'DXT1')
        stream.extend(f.getvalue()[128 if n else 0:])
        n+=1
        if im.width==1 and im.height==1:break
        im=im.resize((max(1,im.width//2),max(1,im.height//2)),Image.Resampling.LANCZOS)
    for pos,bits in ((8,0x20000),(108,0x400008)):
        struct.pack_into('<I',stream,pos,struct.unpack_from('<I',stream,pos)[0]|bits)
    struct.pack_into('<I',stream,28,n)
    (folder/(name+'.dds')).write_bytes(stream)

def geometry(nm,v,n,t,uv,tex,reflect=0,*,folder=FOLDER):
    obj=N.NiTriShape()
    obj.name=nm.encode()
    obj.flags=14
    obj.scale=1
    obj.rotation.set_identity()
    a=N.NiTriShapeData()
    obj.data=a
    a.num_vertices=len(v)
    a.has_vertices=True
    a.vertices.update_size()
    a.has_normals=True
    a.normals.update_size()
    a.num_uv_sets=1
    a.uv_sets.update_size()
    for dst,p,normal,vec,st,coords in zip(a.vertices,v,a.normals,n,a.uv_sets[0],uv):
        dst.x,dst.y,dst.z=p
        normal.x,normal.y,normal.z=vec
        st.u,st.v=coords
    a.set_triangles(t)
    a.update_center_radius()
    obj.update_tangent_space()
    mat=N.NiMaterialProperty()
    mat.alpha=1
    mat.glossiness=7
    for color in (mat.diffuse_color,mat.ambient_color):color.r=color.g=color.b=1
    if reflect:
        mat.emissive_color.r,mat.emissive_color.g,mat.emissive_color.b=reflect,reflect*.94,reflect*.82
    sh=N.BSShaderPPLightingProperty()
    sh.shader_type=1
    sh.smooth=1
    sh.shader_flags.sf_z_buffer_test=1
    sh.shader_flags_2.sf_2_z_buffer_write=1
    ts=N.BSShaderTextureSet()
    ts.num_textures=6
    ts.textures.update_size()
    for i,part in enumerate([tex,'road_n']):
        ts.textures[i]=f'textures\\{folder}\\{part}.dds'.encode()
    sh.texture_set=ts
    obj.add_property(mat)
    obj.add_property(sh)
    return obj

def frames(name,boxes,tex='steel',*,folder=FOLDER):
    v,n,t,uv=[],[],[],[]
    for lo,hi in boxes:
        for axis in range(3):
            for sign in (-1,1):
                ids=[j for j in range(3) if j!=axis]
                face=[]
                vec=np.zeros(3)
                vec[axis]=sign
                for a,b in ((0,0),(1,0),(1,1),(0,1)):
                    p=list(lo)
                    p[axis]=(hi if sign==1 else lo)[axis]
                    p[ids[0]]=(hi if a else lo)[ids[0]]
                    p[ids[1]]=(hi if b else lo)[ids[1]]
                    face.append(p)
                if np.dot(np.cross(np.subtract(face[1],face[0]),np.subtract(face[2],face[0])),vec)<0:face.reverse()
                i=len(v)
                t.extend(((i,i+1,i+2),(i,i+2,i+3)))
                v.extend(face)
                n.extend([vec]*4)
                uv.extend(((0,1),(1,1),(1,0),(0,0)))
    return geometry(name,v,n,t,uv,tex,folder=folder)

def mesh():
    data=N.Data(version=0x14020007,user_version=11,user_version_2=34)
    data.header.endian_type=1
    data.header.export_info.creator=b'Filthy Casuals'
    root=N.BSFadeNode()
    root.flags=14
    root.scale=1
    root.rotation.set_identity()
    root.name=b'FCTheLongHaul'
    data.roots=[root]
    return data,root

def solid(root,boxes):
    """What one bumps into: a body that never moves, made of plain boxes."""
    shapes=N.bhkListShape()
    shapes.material.material=5
    shapes.num_sub_shapes=shapes.num_unknown_ints=len(boxes)
    shapes.sub_shapes.update_size()
    shapes.unknown_ints.update_size()
    for i,(low,high) in enumerate(boxes):
        low,high=np.divide(low,HAVOK),np.divide(high,HAVOK)
        box=N.bhkConvexVerticesShape()
        box.material.material=5
        box.radius=.02
        box.num_vertices,box.num_normals=8,6
        box.vertices.update_size()
        box.normals.update_size()
        for k,corner in enumerate(box.vertices):
            corner.x,corner.y,corner.z=((high if k>>axis&1 else low)[axis] for axis in range(3))
        for k,side in enumerate(box.normals):
            way=[0,0,0]
            way[k//2]=1 if k%2 else -1
            side.x,side.y,side.z=way
            side.w=-(high if k%2 else low)[k//2]*way[k//2]
        shapes.sub_shapes[i]=box
    marks=N.BSXFlags()
    marks.name,marks.integer_data=b'BSX',2
    root.add_extra_data(marks)
    hit=N.bhkCollisionObject()
    hit.target,hit.flags=root,1
    root.collision_object=hit
    body=hit.body=N.bhkRigidBody()
    body.shape=shapes
    body.havok_col_filter.layer=body.havok_col_filter_copy.layer=1
    body.collision_response=body.collision_response_2=1
    body.process_contact_callback_delay=body.process_contact_callback_delay_2=0xffff
    body.linear_damping,body.angular_damping,body.friction,body.restitution=.1,.05,.5,.4
    body.max_linear_velocity,body.max_angular_velocity,body.penetration_depth=104.4,31.57,.15
    body.motion_system,body.deactivator_type,body.solver_deactivation,body.quality_type=7,1,1,1
    body.rotation.w=1

PAINT=0x700                                # a sign's own paint is this far from it

def definitions():
    """The signs and the paint they wear."""
    from .boards import PLAIN,CREAM,GREEN,records
    signs=paints=b''
    for idx,*_,sort,arrow in catalog():
        name=f'road{idx:04x}'
        assert (TEX/f'FCW{name}.dds').exists()
        sign,paint=records(SELF+idx,SELF+idx+PAINT,'FCW'+name,CREAM if sort in PLAIN else GREEN,FOLDER)
        signs+=sign
        paints+=paint
    return signs,paints

def steel(directory=TEX):
    noise=np.random.default_rng(434).normal(0,11,(128,128,1))
    noise+=np.sin(np.arange(128)[None,:,None]/9)*8
    dds(Image.fromarray(np.clip([72,66,56]+noise,0,255).astype('u1')),'steel',directory)
    dds(Image.new('RGB',(64,64),(128,128,254)),'road_n',directory)

def generate():
    from .boards import board
    TEX.mkdir(parents=True,exist_ok=True)
    MESH.mkdir(parents=True,exist_ok=True)
    steel()
    for i,*words in catalog():dds(board(i,*words)[1],f'FCWroad{i:04x}')
    # The boards we once drew and modelled ourselves.
    for old in (*TEX.glob('road????.dds'),*MESH.glob('road????.nif'),TEX/'creosote.dds',MESH/'track.nif',MESH/'joint.nif'):
        old.unlink(missing_ok=True)
    print(len(list(catalog())),'signs on the boards of the game')

if __name__=='__main__':generate()
