"""Model the shared mechanical control deck. Original geometry, no game files.

Coordinates are hundredths of a metre on a 1280 x 200 design grid. The two
cases have different castings, fasteners, guards and type. Each named switch
is a separate part so Godot can depress it in the same lit 3D scene.
"""
import bpy
from math import pi, sin, cos, tau
from mathutils import Vector
from pathlib import Path
from random import Random

studio = Path(__file__).resolve().parent
dest = studio.parents[1] / "runtime/assets/interface"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene

def material(name, color, rough, metallic, wear=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1)
    p = mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Base Color'].default_value = (*color,1)
    return mat

black = material('Vulcanized gasket',(.012,.012,.012),.61,.18)
shadow = material('Dark recess',(.003,.004,.004),.92,.0)
steel = material('Blued steel',(.071,.082,.084),.45,.71,.33)
pewter = material('Polished bevel',(.34,.32,.29),.34,.84,.22)
copper = material('Antique brass',(.442,.216,.06),.46,.73,.23)
rust = material('Burnt umber',(.235,.105,.048),.52,.5,.34)
red = material('Red enamel',(.32,.025,.014),.42,.38,.23)
yellow = material('Faded yellow',(.547,.255,.043),.54,.29,.23)

# Geometry is built directly in final size so each bevel has a consistent
# physical radius, including the smallest slot-head screws.
def object_mesh(name, verts, faces, pos, mat, bevel, angle=0):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name,mesh)
    group.objects.link(obj)
    obj.location = (pos[0]/100,-pos[1]/100,pos[2]/100)
    obj.rotation_euler.z = angle
    if bevel:
        modifier = obj.modifiers.new('Rounded','BEVEL')
        modifier.segments = 2
        modifier.width = bevel/100
        modifier.harden_normals = True
        modifier.limit_method = 'ANGLE'
        obj.modifiers.new('Corner normals','WEIGHTED_NORMAL')
    parts.setdefault(part, []).append(obj)
    return obj


def solid(name, mat, x,y,z,d,shape,bevel=0,angle=0):
    n = len(shape)
    vertices = [(a/100,b/100,h/100) for h in [-d,0] for a,b in shape]
    faces = [tuple(reversed(range(n))),tuple(range(n,n*2))]
    for i in range(n):
        k = (i+1)%n
        faces.append((i,k,k+n,i+n))
    return object_mesh(name,vertices,faces,(x,y,z),mat,bevel,angle)


def block(mat,x,y,w,h,z,d=5,r=1,ch=0,angle=0,name='Housing'):
    a,b = w/2,h/2
    shape = [(-a,-b),(a,-b),(a,b),(-a,b)]
    if ch:
        t = min(ch,a*.9,b*.9)
        shape = [(-a+t,-b),(a-t,-b),(a,-b+t),(a,b-t),
                 (a-t,b),(-a+t,b),(-a,b-t),(-a,-b+t)]
    return solid(name,mat,x+a,y+b,z,d,shape,r,angle)


def bolt(mat,x,y,r,z,angle=0,n=24,slot=True):
    shape = [(r*cos(tau*i/n),r*sin(tau*i/n)) for i in range(n)]
    solid('Fastener',mat,x,y,z,3.5,shape,min(.87,r/5),angle)
    if slot:
        block(shadow,x-r*.73,y-r*.15,1.46*r,r*.3,z+.12,.5,.14,angle=angle,name='Slot')
        block(pewter,x-r*.69,y-r*.22,1.38*r,.34,z+.14,.21,.02,angle=angle,name='Wear')


def screw(x,y,z,r=4.3):
    bolt(shadow,x,y,r+1.13,z,slot=False)
    bolt(trim,x,y,r,z+.56,rng.uniform(-1,1))


def ring(mat,x,y,r,th,z):
    for radius,at,m in [(r,z,mat),(r-th,z+.25,shadow)]:
        bolt(m,x,y,radius,at,n=48,slot=False)



# Nested contour loops give the glass a proper lip and a recessed seat.
def surround(name, x, y, w, h, r, rings, mats, barrel=0):
    verts, faces = [], []
    res = 8
    for inset,z in rings:
        sx,sy,cr = w/2-inset,h/2-inset,max(1,r-inset)
        for q in range(4):
            for i in range(res+1):
                a=(q+i/res)*pi/2
                dx=(1 if q in [0,3] else -1)*(sx-cr) + cr*cos(a)
                dy=(1 if q in [0,1] else -1)*(sy-cr) + cr*sin(a)
                verts.append((dx/100,dy/100,(z+barrel*(1-(dx/sx)**2))/100))
    n=4*(res+1)
    for j in range(len(rings)-1):
        for i in range(n):
            a,b=n*j+i,n*j+(i+1)%n
            faces.append((a,b,b+n,a+n))
    ob=object_mesh(name,verts,faces,(x,y,0),mats[0],0)
    for mat in mats[1:]:
        ob.data.materials.append(mat)
    for face in ob.data.polygons:
        face.material_index=face.index//n
        face.use_smooth = True


def text_mesh(label, x, y, z, w, h, mat, italic=0):
    data = bpy.data.curves.new('Stamp','FONT')
    data.body = label
    data.align_x, data.align_y = 'CENTER','CENTER'
    data.resolution_u = 4
    data.space_character = 1.10
    data.extrude = .004
    data.bevel_depth = .002
    data.bevel_resolution = 0
    data.shear = italic
    obj = bpy.data.objects.new('Lettering',data)
    group.objects.link(obj)
    data.materials.append(mat)
    obj.location = (x/100,-y/100,z/100)
    bpy.context.view_layer.update()
    obj.scale = (w*.01/obj.dimensions.x, h*.01/obj.dimensions.y,1)
    parts.setdefault(part,[]).append(obj)

def cap(name,label,x,y,w,h,tone,letter,italic=0):
    global part
    block(shadow,x-3,y-3,w+6,h+6,8,9,2,3)
    surround('Switch well',x+w/2,y+h/2,w+10,h+10,6,
        [(0,4),(2,11),(4,11),(6,3)], [steel,trim,black])
    part = name
    block(black,x+2,y+2,w-4,h-4,14,13,2.1,2)
    block(tone,x+3,y+3,w-6,h-6,19,9,3.4,3)
    block(tone,x+7,y+6,w-14,h-12,19.7,3,.9,2)
    if label:
        text_mesh(label,x+w/2,y+h/2+1,20.25,w*.67,min(h*.49,22),letter,italic)
    part = 'Frame'


def knob(name,x,y):
    global part
    bolt(black,x,y,38,9,n=40,slot=False)
    surround('Collar',x,y,73,73,36.5,[(0,8),(3,12),(6,14),(9,13),(11,5)],
             [steel,trim,pewter,black])
    part=name
    bolt(ruby,x,y,25,17,n=44,slot=False)
    surround('Enamel',x,y,50,50,25,[(0,15),(2,20),(8,22),(18,23),(24,23.2)],
             [ruby,ruby,ruby,ruby])
    part='Frame'


def join_parts():
    for name, members in parts.items():
        bpy.ops.object.select_all(action='DESELECT')
        for obj in members:
            obj.select_set(True)
        bpy.context.view_layer.objects.active=members[0]
        bpy.ops.object.convert(target='MESH')
        bpy.ops.object.join()
        merged=bpy.context.object
        merged.name=name
        merged.data.name=name+' surface'
        bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
        print('FIELD UNIT',name,len(merged.data.vertices),len(merged.data.materials))

ruby=material('Carmine enamel',(.255,.005,.002),.23,.115)
paint=material('Ivory paint',(.69,.599,.416),.72,.135)
oxide=material('Black oxide',(.021,.019,.016),.66,.38)
lens=material('Unlit glass',(.008,.011,.009),.42,.21)
paper=material('Zinc',(.242,.231,.187),.61,.38)
for i,prefix in enumerate(['capital','mojave']):
    vegas = i == 1
    part,parts='Frame',{}
    group=bpy.data.collections.new(prefix)
    scene.collection.children.link(group)
    rng=Random(246+i)
    body=material(prefix+' shell',(.094,.072,.047) if vegas else (.08,.089,.082),.58,.39)
    trim=material(prefix+' nickel',(.271,.204,.108) if vegas else (.32,.324,.302),.43,.47)
    switch=material(prefix+' bakelite',(.096,.061,.036) if vegas else (.064,.061,.055),.55,.27)
    glass=material(prefix+' glass',(.013,.009,.004) if vegas else (.004,.015,.008),.37,.052)
    # One continuous casting, held between a dark gasket and a crimped edge.
    block(shadow,1,7,1278,191,-1,30,6,9)
    block(steel,1,4,1277,191,2,20,7,6)
    block(body,5,5,1269,187,6,15,5,7)
    for y in [4,187]:
        block(steel,23,y,1227,8,9,7,2)
        block(trim,38,y,1187,1.8,9.7,1,.4)
    # CRT casing with a rolled, rounded edge and soft black grommet.
    block(black,11,18,408,166,8,11,5,19)
    block(glass,32,41,365,125,10,5,1,13)
    surround('Curved visor',214,100,405,171,32,
        [(0,7),(3,13),(7,20),(13,26),(19,28),(25,26),(30,22),(32,15),(33,9)],
        [black,body,trim,trim,trim,pewter,black,black],2)
    if vegas:
        for x in [16,377]:
            block(body,x,17,35,11,23,14,2.7,4)
        for x in [133,245]:
            block(steel,x,12,50,15,30,17,3,3)
        for x in [135,247]:
            block(trim,x,13,45,6,32,5,2)
    else:
        for x in [7,389]:
            block(body,x,96,31,55,29,24,7,12)
            screw(x+15,119,30,8.3)
    for x in [17,410]:
        for y in [17,179]:
            screw(x,y,12,6)
    knob('Center',459,44)
    cap('Inventory','INV',431,87,56,36,switch,paint)
    cap('Options','',431,137,56,42,steel,trim)
    part='Options'
    ring(trim,459,158,16,3,21)
    for j in range(-2,3):
        m=20-abs(j)*3
        block(switch,459-m/2,157+j*4,m,2,22,1,.5)
    part='Frame'
    # Long press bar and ten jewel sockets.
    block(steel,505,9,411,174,8,10,4,5)
    block(oxide,512,14,397,159,10,9,4,5)
    block(switch,552,15,315,25,13,6,2.4,2)
    for x in [580,846]:
        screw(x,27,14,6)
    for j in range(10):
        x=628+j*19
        ring(trim,x,28,9,2,14)
        bolt(lens,x,28,6,16,slot=False)
    block(black,521,42,376,128,13,8,2,4)
    surround('Press bar rim',709,105,389,139,8,
        [(0,10),(3,13),(8,18),(12,20),(16,8)],[steel,trim,trim,black])
    part='Use'
    block(steel,534,55,350,99,21,12,6,6)
    block(body,536,55,346,97,23,8,4,5)
    for x in [562,667,771,864]:
        for y in (55,148):
            block(oxide,x,y,5,7,23.2,1,.3,angle=-.5)
    part='Frame'
    # Recessed number wheels with separate labels.
    for y,caption in [(85,'HP'),(151,'AP')]:
        text_mesh(caption,965,y-32,6.5,46,16,trim)
        block(oxide,916,y-20,99,40,9,7,2,9)
        block(shadow,927,y-16,77,32,10,4,1,3)
        for x in [919,1011]:
            screw(x,y,11,3.3)
        for j in range(3):
            x=934+21*j
            block(black,x,y-14,20,28,11,5,1)
            block(oxide,x,y-9,20,19,11.5,3,.3)
    knob('Grid',1066,44)
    for key,lab,y in [('Data','MAP',85),('Stats','CHA',121),('Pip','PIP',157)]:
        cap(key,lab,1034,y,71,28,switch,paint)
    cap('Vats','V.A.T.S.',1117,16,139,46,oxide,paint,.26 if vegas else 0)
    # Guarded mode rocker with diagonal painted stripes.
    cap('Eye','',1126,84,124,96,switch,paint)
    part='Eye'
    block(oxide,1133,106,110,36,21,5,1.3)
    for j in range(4):
        block(yellow,1145+j*24,103,12,39,21.6,1,.2,angle=-.64)
    text_mesh('F6',1188,158,21,35,16,paint)
    part='Frame'
    for x in [1116,1257]:
        for y in [77,184]:
            if vegas:
                bolt(trim,x,y,6.3,12,.4,6,False)
                bolt(black,x,y,3.7,12.3,.4,6,False)
            else:
                screw(x,y,9,5.5)
    for x in [495,1022]:
        for y in [18,179]:
            screw(x,y,10,4)
    for j in range(6):
        block(black,923,9+j*4,84,2,7,3,.46,angle=(-.02 if vegas else 0))
    join_parts()
    bpy.ops.object.select_all(action='DESELECT')
    for obj in group.objects:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(dest/(prefix+'.glb')),export_format='GLB',
        use_selection=True,export_apply=True,export_yup=True,export_cameras=False,
        export_lights=False,export_extras=False,export_texcoords=False)
    for obj in group.objects:
        obj.name=prefix+'_'+obj.name
    group.hide_viewport=group.hide_render=True

for child in scene.collection.children:
    child.hide_viewport=child.hide_render=child.name!='capital'
bpy.ops.wm.save_as_mainfile(filepath=str(studio/'instruments.blend'),compress=True)
