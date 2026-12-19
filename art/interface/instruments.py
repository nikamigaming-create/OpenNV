"""Original hardware for the overhead controls. No data files are inputs.

The layout below uses a 1280 by 164 canvas in logical game pixels. Godot
renders the readouts and buttons at runtime, including their pressed state.
Both industrial designs and both renders come from this same recipe.
"""
import bpy
from math import pi, sin, cos, tau
from mathutils import Vector
from pathlib import Path
from random import Random
import sys

studio = Path(__file__).resolve().parent
dest = studio.parents[1] / 'runtime/assets/interface'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 14
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 3
scene.render.threads_mode = 'FIXED'
scene.render.threads = 6
scene.render.resolution_x, scene.render.resolution_y = 2560, 328
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'

camera = bpy.data.cameras.new('Ortho')
camera.type = 'ORTHO'
camera.ortho_scale = 12.8
camera_obj = bpy.data.objects.new('Camera', camera)
scene.collection.objects.link(camera_obj)
camera_obj.location = (6.4, -.82, 16)
scene.camera = camera_obj
scene.world = bpy.data.worlds.new('Overcast')
scene.world.color = (.21, .22, .24)
def light(name, p, energy, width, height, tint):
    l = bpy.data.lights.new(name, 'AREA')
    l.shape = 'RECTANGLE'
    l.energy, l.size, l.size_y = energy, width, height
    l.color = tint
    o = bpy.data.objects.new(name,l)
    scene.collection.objects.link(o)
    o.location = p
    o.rotation_euler = (Vector((6.4,-.82,0))-o.location).to_track_quat('-Z','Y').to_euler()


light('Window',(5,2.75,4.5),630,12,2.3,(1,.935,.79))
light('Bounce',(7.7,-4.5,3.1),172,12,.9,(.66,.79,1))
light('Edge',(12.4,.81,1.1),63,1,1,(1,.78,.57))

def material(name, color, rough, metallic, wear=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color,1)
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    p = nodes.get("Principled BSDF")
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Base Color'].default_value = (*color,1)
    if not wear:
        return mat
    coord = nodes.new("ShaderNodeTexCoord")
    coord.location = -1080,-121
    grain = nodes.new("ShaderNodeTexNoise")
    link(coord.outputs['Object'],grain.inputs['Vector'])
    grain.location = -812,-220
    grain.inputs['Scale'].default_value = 63
    grain.inputs['Detail'].default_value = 4
    grain.inputs['Roughness'].default_value = .73
    blemish = nodes.new('ShaderNodeTexNoise')
    blemish.location = -810,170
    link(coord.outputs['Object'],blemish.inputs['Vector'])
    blemish.inputs['Scale'].default_value = 4.7
    blemish.inputs['Detail'].default_value = 6
    blemish.inputs['Roughness'].default_value = .79
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = -483,201
    marks = ramp.color_ramp.elements
    marks[0].position = .305
    marks[0].color = (.013,.009,.008,1)
    marks[1].position = .735
    marks[1].color = (*(min(1,c*1.52+.034) for c in color),1)
    marks.new(.532).color = (*color,1)
    marks.new(.39).color = (.062,.033,.018,1)
    link(blemish.outputs['Fac'],ramp.inputs[0])
    link(ramp.outputs[0],p.inputs['Base Color'])
    bump = nodes.new('ShaderNodeBump')
    bump.location = -300,-251
    bump.inputs['Strength'].default_value = wear
    bump.inputs['Distance'].default_value = .011
    link(grain.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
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
        modifier.segments = 3
        modifier.width = bevel/100
        modifier.harden_normals = True
        modifier.limit_method = 'ANGLE'
        obj.modifiers.new('Corner normals','WEIGHTED_NORMAL')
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


def recess(x,y,w,h,z,mat=shadow,corner=5):
    block(black,x-8,y-8,w+16,h+16,z+1.3,3,.9,corner+3)
    block(trim,x-6,y-6,w+12,h+12,z+3.5,4,1.75,corner+2)
    block(steel,x-4,y-4,w+8,h+8,z+4.05,2.6,1.2,corner+1)
    block(black,x-2,y-2,w+4,h+4,z+4.75,1.9,.85,corner)
    block(mat,x,y,w,h,z+5.1,.8,.32,corner)
    block(steel,x+corner,y+h-1,w-corner*2,1,z+5.34,.54,.2)


def key(x,y,w,h,z):
    recess(x,y,w,h,z,black,4)
    block(steel,x+1,y+2,w-2,h-4,z+7.5,3,1.4,3)
    block(switch,x+3,y+3,w-6,h-7,z+10,4,1.95,2)
    for sy in [y+6,y+h-9]:
        block(trim,x+9,sy,w-18,.72,z+10.12,.32,.1)
    for sx in [x+7,x+w-10]:
        block(shadow,sx,y+11,3,h-22,z+10.16,.25,.09)


def ridge(x,y,h,brass=False):
    block(black,x-2,y-2,20,h+4,16,14,3,4)
    block(copper if brass else steel,x,y,16,h,20,11,4,4)
    for yoff in [0,h-11]:
        block(trim,x-1,y+yoff,18,11,21,7,2,2)
    for i in range(6):
        block(rust if brass else steel,x-1,y+18+i*(h-40)/5,18,5.2,21,3,1.2)


for index in range(2):
    rng = Random(4365+index)
    vegas = index == 1
    prefix = 'mojave' if vegas else 'capital'
    group = bpy.data.collections.new(prefix)
    scene.collection.children.link(group)
    body = material(prefix+' lacquer', (.204,.103,.049) if vegas else (.102,.15,.142), .54,.43,.47)
    glass = material(prefix+' cathode', (.016,.008,.003) if vegas else (.003,.013,.009), .87,.02)
    switch = material(prefix+' bakelite', (.091,.043,.022) if vegas else (.029,.058,.055), .52,.26,.17)
    trim = copper if vegas else pewter
    # Continuous backplane behind the separate readout and equipment castings.
    block(black,7,29,1266,128,0,10,4,16)
    block(steel,13,19,1254,138,4,11,4,20)
    for y in [18,146]:
        block(trim,53,y,1169,10,7,9,4,2)
        block(steel,84,y+1,1090,7,10,8,3)
    for x,w in [(25,376),(390,143),(524,306),(817,190),(998,199)]:
        block(black,x,18,w,138,10,10,4,11)
        block(body,x+2,16,w-4,137,14,10,4,12 if vegas else 8)
    # Message tube, switches, weapon card and paired counter windows.
    recess(55,32,319,105,14,glass,10 if not vegas else 6)
    key(411,34,100,39,14)
    key(411,96,100,39,14)
    block(body,532,5,283,151,16,14,5,15)
    block(trim,541,10,265,142,18,7,3,12)
    block(steel,545,14,257,134,20,5,2,10)
    recess(557,28,232,108,20,glass,6)
    for y in (33,93):
        recess(837,y,150,42,14,glass,5)
    key(1021,34,151,39,14)
    key(1021,96,151,39,14)
    for x in (39,390,527,820,1004,1186):
        for y in (31,137):
            screw(x,y,16,3.8)
    for x in [542,804]:
        for y in [18,145]:
            screw(x,y,22,3.1)
    for x in (423,450,477):
        block(shadow,x,82,20,5,14.1,1,.46,1)
        block(pewter,x,86.5,20,.61,14.2,.44,.1)
    for x in range(1028,1162,12):
        block(shadow,x,81,8,6,14.1,1,.44,1)
    # The left guard and right hand control differ by shop and era.
    if vegas:
        for i in [0,1]:
            block(copper,9+i*14,39,12,87,16,8,3,4)
        for x in [18,404,518,831,991,1192]:
            for y in [48,105]:
                bolt(trim,x,y,5,17,.75,4,False)
                bolt(black,x,y,3.2,17.2,.75,4,False)
                bolt(copper,x,y,1.6,17.7,.75,4,False)
        for i in range(6):
            block(rust,36+i*2,71+i*4,1.3,4.5,17,1,.36,angle=.41)
    else:
        ridge(7,33,102)
        for x in [31,397,1182]:
            for j in range(9):
                block(shadow,x,57+j*6,11,3.4,15,.66,.25,angle=-.26)
    block(steel,1189,19,83,135,10,12,5,18)
    block(body,1192,22,77,127,14,10,4,20)
    for y in [51,118]:
        ring(pewter if not vegas else copper,1229,y,27.3,3,16)
        ring(steel,1229,y,24,4,19)
        bolt(switch,1229,y,19,22,n=40,slot=False)
        for i in range(10):
            a = tau*i/10
            bolt(pewter,1229+22*cos(a),y+22*sin(a),.96,19.5,n=8,slot=False)
    ridge(1256,43,84,vegas)
    if vegas:
        for x in (63,357,1030,1154):
            for y in (20,146):
                for i in (-1,0,1):
                    bolt(trim,x+i*7,y,3.3 if i == 0 else 2.1,15,pi/4,4,False)
    else:
        for x in (70,321,1030,1124):
            for i in range(6):
                block(yellow if not i%2 else black,x+i*6,143,5.6,8.1,15,1,.21,angle=-.39)
    # Small abrasions on the exposed lips. Never put marks over the text.
    for x,span in [(50,322),(414,88),(561,229),(840,144),(1026,144)]:
        for i in range(int(span*.09)):
            y = rng.choice([20,146])
            block(rng.choice([pewter,black,steel]),x+rng.uniform(0,span-5),y+rng.uniform(-1.8,1.8),
                  rng.uniform(1,6),rng.uniform(.28,.82),21,.2,0,angle=rng.uniform(-.5,.5),name='Patina')

    for other in scene.collection.children:
        other.hide_render = other != group
        other.hide_viewport = other != group
    scene.render.filepath = str(dest / (prefix+'.png'))
    bpy.ops.render.render(write_still=True)

bpy.ops.wm.save_as_mainfile(filepath=str(studio / 'instruments.blend'), compress=True)
