"""Build a self-contained, original Blender cinematic study for Shattered America."""
import math, random, os, sys
from pathlib import Path
import bpy
from mathutils import Vector

root=Path(__file__).resolve().parents[2]
out=root/'local/worlds/work/cinematic'
out.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.render.engine='BLENDER_EEVEE'
scene.render.fps=24
scene.frame_end=384
scene.render.resolution_x=1920
scene.render.resolution_y=1080
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='JPEG'
scene.render.image_settings.quality=93
scene.render.filepath=str(out/'frames/f_')
scene.render.film_transparent=False
scene.view_settings.view_transform='AgX'
scene.render.use_motion_blur=True
scene.render.motion_blur_shutter=.40
rng=random.Random(2281)
P=math.pi
def mat(name,c,rough=.8,metal=0,grain=0,em=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
    t=m.node_tree; b=t.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*c,1)
    b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal
    if grain:
        tex=t.nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=grain
        tex.inputs['Detail'].default_value=3;tex.inputs['Roughness'].default_value=.72
        co=t.nodes.new('ShaderNodeTexCoord');t.links.new(co.outputs['Object'],tex.inputs[0])
        r=t.nodes.new('ShaderNodeValToRGB')
        r.color_ramp.elements[0].position=.14;r.color_ramp.elements[0].color=(*(v*.55 for v in c),1)
        r.color_ramp.elements[1].position=.84;r.color_ramp.elements[1].color=(*(v*1.40 for v in c),1)
        t.links.new(tex.outputs['Fac'],r.inputs[0]);t.links.new(r.outputs[0],b.inputs['Base Color'])
        bump=t.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.27;bump.inputs['Distance'].default_value=.06
        t.links.new(tex.outputs['Fac'],bump.inputs['Height']);t.links.new(bump.outputs[0],b.inputs['Normal'])
    if em:
        b.inputs['Emission Color'].default_value=(*c,1);b.inputs['Emission Strength'].default_value=em
    return m
sand=mat('Dry arroyo / striated sand',(.29,.135,.065),grain=.85)
grass=mat('Ozark dry prairie',(.20,.173,.067),grain=1.5)
east=mat('Potomac cool gravel',(.127,.129,.111),grain=2.0)
rock=mat('Exposed sandstone',(.26,.105,.054),grain=1.1)
ridge=mat('Cool tree ridges',(.075,.096,.064),grain=.7)
dirt=mat('Compacted shoulder',(.20,.145,.087),grain=4)
road=mat('Weathered aggregate / noise and bump',(.052,.052,.050),grain=35)
seam=mat('Tar repair',(.021,.019,.016),grain=5)
paint=mat('Worn chrome yellow',(.58,.37,.066),rough=.9,grain=21)
mark=mat('Roadside bone paint',(.52,.48,.38),rough=.83,grain=19)
iron=mat('Dark galvanized steel',(.165,.14,.118),.52,.61,grain=16)
rust=mat('Rust, old hand primer',(.23,.058,.023),.72,.22,grain=14)
wood=mat('Old split timber',(.125,.080,.046),grain=18)
roof=mat('Coal black corrugated tin',(.069,.082,.073),.65,.3,grain=14)
glass=mat('Blue-gray glass / opaque on trailer car',(.035,.060,.075),.19,.34)
rubber=mat('Sidewall rubber',(.023,.024,.019),.72,grain=22)
carcoat=mat('Faded enamel / honey rust',(.52,.232,.052),.30,.56,grain=0)
chrome=mat('Dulled bumper aluminum',(.35,.30,.25),.32,.78,grain=14)
dim=mat('Dark underside',(.041,.034,.024),.63)
amber=mat('Warm low headlamp',(.95,.61,.26),.24,.08,em=3.2)
red=mat('Oxide ruby tail light',(.52,.034,.012),.34,.13,em=2.0)
brick=mat('Coal town brick',(.235,.102,.060),.92,grain=15)
white=mat('Canvas and flaked ivory paint',(.47,.437,.331),.89,grain=9)
pine=mat('Dusky mountain fir',(.049,.092,.057),.87,grain=2)
brush=mat('Brittle scrub',(.167,.175,.084),.87)
water=mat('Drained viaduct water',(.058,.102,.099),.23,.32,grain=5)
haze=mat('Inky silhouette',(.05,.060,.055))
def put(o,name,m):
    o.name=name
    if m:o.data.materials.append(m)
    return o
def box(name,pos,dim,m, bevel=0, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
    o=put(bpy.context.object,name,m);o.dimensions=dim
    if bevel:
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        f=o.modifiers.new('Built edge rounding','BEVEL');f.width=bevel;f.segments=2
        f=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    if parent:o.parent=parent
    return o
def mesh(name,v,f,m):
    me=bpy.data.meshes.new(name);me.from_pydata(v,[],f);me.update()
    o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o);return put(o,name,m)
def cylinder(name,pos,r,depth,m,rz=0,parent=None,segments=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=segments,radius=r,depth=depth,location=pos,rotation=(0,rz,0))
    o=put(bpy.context.object,name,m)
    if parent:o.parent=parent
    return o
def cone(name,pos,r1,r2,depth,m,segments=9):
    bpy.ops.mesh.primitive_cone_add(vertices=segments,radius1=r1,radius2=r2,depth=depth,location=pos)
    return put(bpy.context.object,name,m)
def bar(name,a,b,r,m,segments=8):
    a,b=Vector(a),Vector(b);o=cylinder(name,(a+b)*.5,r,(b-a).length,m,segments=segments)
    o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
def curve(name,pts,r,m):
    d=bpy.data.curves.new(name,'CURVE');d.dimensions='3D';d.resolution_u=4;d.bevel_depth=r;d.bevel_resolution=0
    s=d.splines.new('POLY');s.points.add(len(pts)-1)
    for pt,co in zip(s.points,pts):pt.co=(*co,1)
    o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);return put(o,name,m)
def label(name,txt,pos,sz,m,rotation=(P/2,0,0),align='CENTER'):
    d=bpy.data.curves.new(name,'FONT');d.body=txt;d.size=sz;d.align_x=align;d.align_y='CENTER';d.extrude=.004
    o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=pos;o.rotation_euler=rotation
    return put(o,name,m)

def center(y): return 13*math.sin(y/99)+3.4*math.sin(y/43)
def base(y):return .25*math.sin(y/81)+.78*math.sin(y/216)+.23*math.sin(y/25)
def ground(x,y):
    off=max(abs(x-center(y))-4.5,0)
    return base(y)-.1 + min(off/23,1)*(.66*math.sin(x*.056+y*.124)+.24*math.cos(x*.238-y*.19)) + min(off/64,1)*(3.1*math.sin(x*.033+y*.004)+5.3*math.cos(y*.019+x*.015))
def xyz(y,off=0,z=0):return (center(y)+off,y,base(y)+z)
xs=list(range(-252,253,7));ys=list(range(-93,1415,4))
v=[(x,y,ground(x,y)) for y in ys for x in xs]
f=[(j*len(xs)+i,j*len(xs)+i+1,(j+1)*len(xs)+i+1,(j+1)*len(xs)+i) for j in range(len(ys)-1) for i in range(len(xs)-1)]
t=mesh('Full route hand-shaped terrain',v,f,sand);t.data.materials.append(grass);t.data.materials.append(east)
for poly in t.data.polygons:
    j=poly.index//(len(xs)-1); y=ys[j]
    poly.material_index=0 if y<365 else 1 if y<817 else 2
    poly.use_smooth=True
def ribbon(name,a,b,l,r,z,m,step=2):
    ys=[a+i*(b-a)/max(1,math.ceil((b-a)/step)) for i in range(math.ceil((b-a)/step)+1)]
    v=[xyz(y,x,z) for y in ys for x in (l,r)]
    return mesh(name,v,[(i*2,i*2+1,i*2+3,i*2+2) for i in range(len(ys)-1)],m)
ribbon('Gravel shoulder bed',-93,1410,-5.7,5.7,.018,dirt)
ribbon('Two lane main highway',-93,1410,-4.15,4.15,.043,road)
for x in (-3.90,3.90):ribbon('Worn shoulder edge',-92,1410,x-.042,x+.042,.051,mark)
for i,y in enumerate(range(-90,1410,12)):
    ribbon('Centerline chipped segment',y,y+4.4,-.055,.055,.052,paint)
    if i%4==0:
        curve('Tar snake', [xyz(y+.50*j,3.5-.43*j,.049) for j in range(13)],.025,seam)
for k in range(95):
    y=rng.uniform(-30,1390);off=rng.choice((-1,1))*rng.uniform(6,65)
    x=center(y)+off;z=ground(x,y)
    o=cone('Road scour and shale',(x,y,z+rng.uniform(.1,.37)),rng.uniform(.25,1.3),.19,rng.uniform(.31,.92),rock if y<365 else east,segments=rng.choice((5,6,7)))
    o.rotation_euler[2]=rng.random()*6.28;o.scale.y=rng.uniform(.7,2.15)
for y in range(-14,1400,30):
    off=-8.0 if y<820 else 9.0;x=center(y)+off;z=ground(x,y)
    cylinder('Road utility pole',(x,y,z+3.9),.13,7.8,wood,segments=8)
    box('Cross arm',(x,y,z+7.36),(3.1,.19,.14),wood)
    for q in (-.94,.94):cylinder('Porcelain pin insulator',(x+q,y,z+7.55),.11,.29,white,segments=8)
    if y+30<1400 and not 785<y<823:
        tx=center(y+30)+off;tz=ground(tx,y+30)+7.58
        for q in (-.94,.94):
            curve('Catenary',[((x+(tx-x)*t)+q,y+30*t,z+7.58+(tz-z-7.58)*t-4*t*(1-t)*.78) for t in (0,.25,.50,.75,1)],.014,dim)
for i in range(15):
    xx=rng.choice((-1,1))*rng.uniform(49,223); y=rng.uniform(-28,390)
    w=rng.uniform(14,58);depth=rng.uniform(17,52);h=rng.uniform(9,38);z=ground(xx,y)
    vv=[]
    for zf,scale in ((0,1),(h*.22,.77),(h*.78,.50),(h,.40)):
        for i2 in range(10):
            a=i2*2*P/10; vv.append((xx+math.cos(a)*w*scale*rng.uniform(.86,1.11),y+math.sin(a)*depth*scale,z+zf+rng.uniform(-.4,.4)))
    ff=[(a*10+i,a*10+(i+1)%10,(a+1)*10+(i+1)%10,(a+1)*10+i) for a in range(3) for i in range(10)]
    ff.append(tuple(range(30,40)));mesh('Sandstone exposed mesa',vv,ff,rock)
for k in range(90):
    y=rng.uniform(650,1370);off=rng.choice((-1,1))*rng.uniform(10,150);x=center(y)+off;z=ground(x,y);h=rng.uniform(2,9.3)
    cylinder('Pine trunk',(x,y,z+h*.33),.15,h*.66,wood,segments=6)
    for t1,g in ((.54,.42),(.71,.33),(.87,.26)):
        cone('Irregular dark fir bough',(x,y,z+h*t1),h*g*.65,.05,h*.55,pine,segments=7)
def sign(x,y,text,sub):
    z=ground(x,y)
    for a in (-1.4,1.4):box('Sign steel post',(x+a,y,z+1.45),(.09,.12,2.9),iron)
    box('Period enamel roadside sign',(x,y,z+2.78),(4.30,.11,1.43),roof,.035)
    label('Road atlas primary sign',text,(x,y-.065,z+2.98),.425,white)
    label('Road atlas secondary sign',sub,(x,y-.065,z+2.54),.21,white)
sign(center(107)+7.6,107,'SANDY VALLEY','WEST PASS / FREIGHT')
sign(center(546)+7.6,546,'TULSA EXCHANGE','OLD SERVICE ROAD')
sign(center(1095)+7.6,1095,'CAPITAL OUTBOUND','FAIRFAX MOTOR POOL')
def service(y,off,signword):
    x=center(y)+off;z=ground(x,y)
    box('Service lot slab',(x,y,z-.12),(26,20,.28),dirt)
    box('Brick shop shell',(x,y+3.9,z+1.59),(15,7,3.18),brick,.08)
    box('Low flat shop roof',(x,y+3.9,z+3.28),(15.5,7.55,.23),roof,.05)
    for n in range(-3,4):
        dx=n*1.82
        box('Painted standing frame',(x+dx,y+.35,z+1.5),(1.46,.21,2.20),white,.03)
        box('Deep shop panes',(x+dx,y+.229,z+1.52),(1.14,.05,1.78),glass,.04)
        box('Mullion divider',(x+dx,y+.194,z+1.53),(.045,.08,1.72),iron)
    for d in (-6.1,6.1):box('Service canopy support',(x+d,y-4.05,z+1.64),(.18,.21,3.28),white,.022)
    box('Chevron steel canopy',(x,y-3.8,z+3.25),(14.8,6.1,.28),iron,.045)
    box('Canopy edge red enamel',(x,y-6.8,z+3.31),(14.6,.15,.33),rust,.05)
    label('Service institution enamel',signword,(x,y-6.885,z+3.31),.285,white)
    for d in (-2.2,2.2):
        box('Original petrol pedestal',(x+d,y-4.85,z+.77),(.75,.73,1.54),rust,.095)
        box('Pump face',(x+d,y-5.23,z+1.14),(.45,.05,.42),white,.055)
        curve('Pump hose drape',[(x+d+.26,y-4.97,z+1.25),(x+d+.6,y-5.0,z+.55),(x+d+.72,y-4.94,z+.43),(x+d+.96,y-4.89,z+1.06)],.046,rubber)
    for d in (-8.5,8.4):
        for k in range(3):
            q=cylinder('Ferry storage oil drum',(x+d+(k%2)*.87,y+5.6+k*.75,z+.49),.38,.96,rust,segments=18)
service(84,23.5,'SANDY VALLEY MOTOR COURT')
service(557,29.0,'TULSA FREIGHT / PARTS AND WATER')
for i in range(8):
    y=575+rng.uniform(43,120);x=36+rng.uniform(10,65); z=ground(x,y)
    h=rng.uniform(9,19)
    cylinder('Grain silo', (x,y,z+h*.5),3.8,h,iron,segments=26)
    cone('Silo conical roof',(x,y,z+h+.98),3.87,.30,1.93,roof,segments=26)
    for level in (.23,.54,.81):
        cylinder('Silo reinforcing rim',(x,y,z+h*level),3.86,.14,rust,segments=26)
for i in range(20):
    y=1150+rng.uniform(16,170);off=rng.choice((-1,1))*rng.uniform(28,122)
    x=center(y)+off;z=ground(x,y);w=rng.uniform(7.4,15);h=rng.randrange(2,6)*3.25
    m=rng.choice((brick,white,east))
    box('Capital ruins / occupied shell',(x,y,z+h*.5),(w,8,h),m,.035)
    for a in (-1,1):
        for q in range(int(h//3)):
            for j in (-1,0,1):
                if rng.random()<.13:continue
                box('Dark recessed window well',(x+j*w*.28,y+a*4.01,z+1.7+q*3.08),(w*.186,.055,1.52),haze)
    box('Ruined roof parapet',(x,y,z+h+.26),(w+.22,8.24,.52),m)
    for a in (-1,1):
        for j in range(rng.randint(1,4)):
            box('Asymmetric rooftop damage',(x+j*.85,y+4.0*a,z+h+.58+j*.12),(.65,.38,.61+j*.13),m)
# Second-pass roadside art: actual scrub silhouettes, a regional viaduct,
# road damage, and purpose-built freight infrastructure at readable distances.
gverts=[];gfaces=[]
def shrub(x,y,h,count):
    z=ground(x,y)
    for _ in range(count):
        a=rng.uniform(0,2*P);u=math.cos(a);v=math.sin(a)
        w=rng.uniform(.025,.112)*h
        reach=rng.uniform(.13,.86)*h
        q=len(gverts)
        gverts.extend([(x-u*w,y-v*w,z),(x+u*w,y+v*w,z),(x+v*reach,y-u*reach,z+h*rng.uniform(.36,1.22))])
        gfaces.append((q,q+1,q+2))
for i in range(6700):
    zone=rng.choice(((14,131),(503,616),(1050,1161)))
    y=rng.uniform(*zone);x=center(y)+rng.choice((-1,1))*rng.uniform(5.5,75)
    if (74<y<94 or 547<y<568) and 8<x-center(y)<45:continue
    shrub(x,y,rng.uniform(.17,.82)*(1.1 if y>995 else .7),rng.randrange(4,10))
m=mesh('Joint river grass, shoulder scrub and clumps',gverts,gfaces,brush)
for i in range(170):
    y=rng.choice((rng.uniform(18,113),rng.uniform(504,609),rng.uniform(1048,1150)))
    x=rng.choice((-1,1))*rng.uniform(2.9,3.98)
    y2=y+rng.uniform(-2,2)
    curve('Alligator fracture',[xyz(y+(y2-y)*k/4,x+math.sin(k)*.070,.047) for k in range(5)],rng.uniform(.006,.018),seam)
def gantry(y,side):
    x=center(y);z=base(y)
    for off in (-6.0,6.0):
        for j in (0,1):
            bar('Lattice upright',(x+off+j*.40,y,z),(x+off+j*.40,y,z+6.28),.055,iron)
        for j in range(7):
            h=j*.90
            bar('Gantry bolted diagonal',(x+off,y,z+h),(x+off+.40,y,z+h+.91),.027,rust)
    for zz in (5.59,6.22):bar('Sign bridge steel',(x-6.04,y,z+zz),(x+6.44,y,z+zz),.065,iron)
    for j in range(16):
        xj=x-5.83+j*.75
        bar('Cross member gusset',(xj,y,z+5.64),(xj+.71,y,z+6.22),.025,rust)
    box('Highway warning destination board',(x,y-.075,z+5.66),(4.2,.11,1.08),roof,.04)
    label('Route change warning',side,(x,y-.146,z+5.68),.26,white)
gantry(1113,'CAPITAL  /  MOTOR POOL')
for y in range(1106,1150,3):
    for s1 in (-1.,1.):
        x=center(y)+s1*5.18;z=base(y)
        box('Viaduct riveted upright',(x,y,z+.79),(.16,.26,1.58),iron,.026)
        run=xyz(y+3,s1*5.18,.78)
        bar('Continuous raised guard beam',(x,y,z+.78),run,.061,rust)
for i in range(4):
    y=1116+9*i
    for off in (-12.4,12.4):
        x=center(y)+off;z=ground(x,y)
        box('Creek piers / girder ends',(x,y,z+.28),(.71,1.1,2.3),east,.11)
        bar('Riveted lower viaduct girder',xyz(y,off,-.08),xyz(y+9,off,-.08),.19,iron)

# Salvage car: steel shape, opaque glass shell, visible pillar seams, independent wheels.
car=bpy.data.objects.new('Long Haul Roadster / motion controller',None);bpy.context.collection.objects.link(car)
box('Long haul floorpan',(0,0,.56),(1.90,4.0,.34),dim,.11,car)
box('Stamped swept quarter panels',(0,-.04,.91),(1.91,4.20,.65),carcoat,.21,car)
box('Raised engine hood',(0,1.25,1.21),(1.79,1.72,.27),carcoat,.12,car)
box('Rear luggage deck',(0,-1.48,1.15),(1.79,1.03,.25),carcoat,.12,car)
verts=[(-.88,-1.09,1.12),(.88,-1.09,1.12),(.88,.75,1.12),(-.88,.75,1.12),(-.71,-.77,1.77),(.71,-.77,1.77),(.71,.32,1.77),(-.71,.32,1.77)]
o=mesh('Slant-front cabin glass',verts,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)],glass);o.parent=car
box('Fluted low roof',(0,-.23,1.78),(1.49,1.19,.13),carcoat,.10,car)
for a in (-1,1):
    for pos1,pos2 in [((a*.87,.75,1.12),(a*.71,.32,1.77)),((a*.87,-1.09,1.12),(a*.71,-.77,1.77)),((a*.88,-.20,1.15),(a*.71,-.19,1.76))]:
        o=bar('Metal window pillar',pos1,pos2,.039,chrome);o.parent=car
    box('Door handle',(a*.975,-.28,1.10),(.04,.22,.055),chrome,.02,car)
    box('Sealed beam light',(a*.59,2.084,.99),(.39,.085,.23),amber,.055,car)
    box('Tail lens',(a*.61,-2.05,.94),(.37,.08,.18),red,.041,car)
box('Dip bumper front',(0,2.085,.66),(1.84,.19,.20),chrome,.055,car)
box('Dip bumper rear',(0,-2.09,.66),(1.84,.19,.18),chrome,.055,car)
box('Recessed front grille',(0,2.079,.946),(.78,.082,.24),dim,.024,car)
for j in range(5):
    box('Horizontal grille rib',(0,2.128,.853+j*.046),(.74,.034,.021),chrome,.006,car)
tires=[]
for a in (-1,1):
    for y in (-1.32,1.32):
        o=cylinder('Roadster tire',(a*.945,y,.42),.42,.26,rubber,P/2,car,32);tires.append(o)
        cylinder('Stamped wheel hub',(a*1.079,y,.42),.235,.036,chrome,P/2,car,24)
        cylinder('Central hubcap',(a*1.107,y,.42),.095,.028,iron,P/2,car,16)
for x,y in ((-.36,-1.27),(.35,-1.39)):
    box('Future supply bundle',(x,y,1.43),(.60,.52,.32),wood,.035,car)
    for q in (-.15,.16):box('Bundle leather tie',(x+q,y,1.602),(.046,.54,.02),dim,0,car)
for y in (165,619,1166,1230):
    x=center(y)-8.9
    o=box('Rusting wreck body',(x,y,ground(x,y)+.71),(2.06,4.4,.89),rust,.19)
    o.rotation_euler.z=rng.uniform(-.75,.75)
    box('Wreck bent roof',(x-.17,y+.38,ground(x,y)+1.30),(1.55,1.54,.58),roof,.12)
    for d in (-1.36,1.36):cylinder('Wreck tire',(x+.99,y+d,ground(x,y)+.30),.36,.25,rubber,P/2,segments=24)
# Fixed layout; cameras and actual assets are animated in-scene. Cuts jump in
# geographic time, not fake continuous driving. First lane right of center.
beats=[(1,118,18,120),(119,248,503,614),(249,384,1049,1153)]
def camera(name,lens):
    d=bpy.data.cameras.new(name);d.lens=lens;d.clip_end=2600;d.sensor_width=36
    o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);return o
cameras=[camera('01 / Sandy Valley chase',36),camera('02 / Cross-country parallel tracking',35),camera('03 / Capital departure rise',34)]
for ci,(start,end,a,b) in enumerate(beats):
    cam=cameras[ci]
    for f in range(start,end+1,1):
        q=(f-start)/(end-start); y=a+(b-a)*q; x=center(y)+1.68
        car.location=(x,y,base(y)+.06+.016*math.sin(f*.38))
        car.rotation_euler=(0,.018*math.sin(f*.16),-math.atan2(center(y+.2)-center(y-.2),.4))
        car.keyframe_insert('location',frame=f);car.keyframe_insert('rotation_euler',frame=f)
        for tire in tires:
            tire.rotation_euler.y=P/2;tire.rotation_euler.x=-(y-a)/.42;tire.keyframe_insert('rotation_euler',frame=f)
        if ci==0:
            off=(-4+q*2.8,-10.2+q*2.5,3.6-q*.65); look=(x+.30,y+5.6,base(y)+1.75)
        elif ci==1:
            off=(-9.3+q*1.9,4.6-q*1.9,2.65-q*.35);look=(x+.6,y+.67,base(y)+1.20)
        else:
            off=(-4.8,-12.6-q*1.9,4.5+q*11.5);look=(x+.15,y+3.8+q*7.5,base(y)+.86)
        cam.location=(x+off[0],y+off[1],base(y)+off[2])
        cam.rotation_euler=(Vector(look)-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.keyframe_insert('location',frame=f);cam.keyframe_insert('rotation_euler',frame=f)
    marker=scene.timeline_markers.new(cam.name,frame=start);marker.camera=cam
def sun(name,power,color,euler):
    d=bpy.data.lights.new(name,'SUN');d.energy=power;d.color=color;d.angle=.13
    o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.rotation_euler=euler
    return d
light=sun('Low key sun',2.75,(1,.74,.48),(.93,-.41,-.88))
fill=sun('Blue ambient bounce',.48,(.57,.72,1),(.60,.72,2.4))
world=bpy.data.worlds.new('Road atmosphere');world.use_nodes=True;scene.world=world
nt=world.node_tree; bg=nt.nodes.get('Background')
co=nt.nodes.new('ShaderNodeTexCoord')
sep=nt.nodes.new('ShaderNodeSeparateXYZ')
ramp=nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position=.04
ramp.color_ramp.elements[0].color=(.45,.36,.28,1)
ramp.color_ramp.elements[1].position=.81
ramp.color_ramp.elements[1].color=(.064,.192,.35,1)
nt.links.new(co.outputs['Normal'],sep.inputs[0])
height=nt.nodes.new('ShaderNodeMath');height.operation='ABSOLUTE'
scale=nt.nodes.new('ShaderNodeMath');scale.operation='MULTIPLY';scale.inputs[1].default_value=3.8
nt.links.new(sep.outputs['Z'],height.inputs[0]);nt.links.new(height.outputs[0],scale.inputs[0]);nt.links.new(scale.outputs[0],ramp.inputs[0])
nt.links.new(ramp.outputs[0],bg.inputs['Color'])
bg.inputs['Strength'].default_value=.85
for frame,power,col,fillpow in [(1,2.95,(1,.73,.47),.56),(118,2.55,(1,.68,.42),.44),(119,2.65,(1,.85,.67),.43),(248,2.30,(1,.77,.59),.55),(249,1.64,(.92,.92,1),.90),(384,1.19,(.82,.88,1),1.12)]:
    light.energy=power;light.color=col;light.keyframe_insert('energy',frame=frame);light.keyframe_insert('color',frame=frame)
    fill.energy=fillpow;fill.keyframe_insert('energy',frame=frame)
scene.camera=cameras[0];scene.frame_set(48)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Shattered_America_Trailer.blend'))
print('TRAILER_SOURCE_READY',str(out),len(bpy.data.objects),flush=True)
