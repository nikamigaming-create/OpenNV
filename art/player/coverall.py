"""A first-party, footed play suit for the toddler presentation.

Run in a blank background Blender session. The pattern and armature are
authored here, without accessing game files. Dimensions are in local rig
units before the actor's scale. Godot owns live retargeting to the player.
"""
import bpy
import bmesh
from math import pi, tau, cos, sin, sqrt
from mathutils import Vector
from pathlib import Path

studio = Path(__file__).resolve().parent
out = studio.parents[1] / 'runtime/assets/player/play_suit.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

# Work in the game's local axes. The GLTF export maps Blender Z to up.
def xyz(p):
    return Vector((p[0], -p[2], p[1]))


def paint(name, rgba, rough=.78, metal=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgba, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = m.diffuse_color
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    return m


main = paint('Washed indigo twill', (.039, .102, .188), .82)
light = paint('Sky knit', (.075, .219, .333))
dark = paint('Ink knitted rib', (.014, .044, .095))
gold = paint('Ochre binding', (.68, .347, .039))
cream = paint('Embroidered cotton', (.89, .734, .47))
sole = paint('Soft gum rubber', (.114, .064, .037), .67)
brass = paint('Brushed snap', (.57, .302, .073), .35, .62)

# The rig's rest translations are also the suit's tailoring landmarks.
landmarks = {}
def add_joint(name, p, parent):
    landmarks[name] = (Vector(p), parent)


add_joint('Hip', (0, .719, .006), None)
add_joint('Waist', (0, .882, -.005), 'Hip')
add_joint('Chest', (0, 1.126, -.011), 'Waist')
add_joint('Collar', (0, 1.437, .005), 'Chest')
for s, side in [(-1, 'L'), (1, 'R')]:
    add_joint('Thigh'+side, (.139*s, .719, .006), 'Hip')
    add_joint('Knee'+side, (.157*s, .396, -.04), 'Thigh'+side)
    add_joint('Foot'+side, (.16*s, .103, .011), 'Knee'+side)
    add_joint('Upper'+side, (.237*s, 1.335, .009), 'Chest')
    add_joint('Elbow'+side, (.448*s, 1.217, .013), 'Upper'+side)
    add_joint('Wrist'+side, (.635*s, 1.105, -.034), 'Elbow'+side)


def blend(a, b, k):
    if k <= 0:
        return {a: 1.}
    if k >= 1:
        return {b: 1.}
    k = k*k*(3-2*k)
    return {a: 1-k, b: k}


def trunk(p):
    y = p[1]
    if y < 1:
        return blend('Hip', 'Waist', (y - .766) / .217)
    if y < 1.32:
        return blend('Waist', 'Chest', (y - 1.0) / .191)
    return blend('Chest', 'Collar', (y - 1.32) / .149)


def loft(name, mat, rings, weight, closed=False, smooth=True):
    size = len(rings[0])
    points = [Vector(p) for row in rings for p in row]
    faces = []
    for i in range(len(rings) if closed else len(rings) - 1):
        a = i * size
        b = ((i + 1) % len(rings)) * size
        for j in range(size):
            k = (j + 1) % size
            faces.append((a+j, a+k, b+k, b+j))
    if not closed:
        faces += [tuple(reversed(range(size))), tuple(range(len(points)-size, len(points)))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([xyz(p) for p in points], [], faces)
    mesh.materials.append(mat)
    # Fixed garment coordinates for the procedural weave. Pick the dominant
    # face plane so even rolled cuffs have a stable pattern when skinned.
    uv = mesh.uv_layers.new(name='Grain')
    mesh.update()
    for face in mesh.polygons:
        normal = [abs(v) for v in face.normal]
        plane = normal.index(max(normal))
        a,b = ((1,2),(0,2),(0,1))[plane]
        for idx in face.loop_indices:
            p = mesh.vertices[mesh.loops[idx].vertex_index].co
            uv.data[idx].uv = (p[a],p[b])
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = smooth
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for i, point in enumerate(points):
        for group, strength in weight(point).items():
            g = obj.vertex_groups.get(group) or obj.vertex_groups.new(name=group)
            g.add([i], strength, 'REPLACE')
    return obj


def cable(name, mat, line, radius, weight=trunk, closed=False, n=6):
    line = [Vector(p) for p in line]
    v = None
    rings = []
    for i, p in enumerate(line):
        before = (i-1) % len(line) if closed else max(i-1, 0)
        after = (i+1) % len(line) if closed else min(i+1, len(line)-1)
        axis = (line[after]-line[before]).normalized()
        if v is None:
            v = axis.orthogonal()
        v = (v-v.dot(axis)*axis).normalized()
        w = v.cross(axis)
        rings.append([p + radius * (v*cos(j*tau/n) + w*sin(j*tau/n)) for j in range(n)])
    return loft(name, mat, rings, weight, closed)


def oval(name, mat, center, radius, weight=trunk, n=14):
    x, y, z = center
    rx, ry, rz = radius
    rings = []
    for i in range(9):
        b = .006 + (pi-.012)*i/8
        rings.append([(x+rx*sin(b)*cos(j*tau/n), y+ry*cos(b), z+rz*sin(b)*sin(j*tau/n)) for j in range(n)])
    return loft(name, mat, rings, weight)


def row(x, y, z, w, d, wrinkle=0, n=28):
    ring = []
    for i in range(n):
        a = tau*i/n
        f = wrinkle*(cos(5*a + y*23) + .57*sin(7*a-4*y))
        ring.append((x+(w+f)*cos(a), y+.72*f, z+(d+f)*sin(a)))
    return ring


# Domed seat, soft belly, rolled seams and a two-tone shoulder yoke.
pattern = [
    (.589, .054, .079, .022), (.605, .153, .145, .019),
    (.647, .218, .181, .023), (.706, .247, .198, .014),
    (.766, .248, .203, .008), (.805, .24, .194, .003),
    (.821, .248, .206, .001), (.85, .249, .208, -.004),
    (.887, .241, .195, -.012), (.93, .245, .201, -.021),
    (1.003, .24, .205, -.026), (1.092, .235, .194, -.023),
    (1.167, .229, .18, -.016), (1.222, .227, .172, -.012),
    (1.282, .24, .164, -.01), (1.346, .244, .148, -.001),
    (1.392, .206, .136, 0), (1.42, .142, .116, .004)]
jacket = loft('Raglan play suit', main, [row(0, y, z, w, d, .004) for y, w, d, z in pattern], trunk)
loft('Quilted shoulders', light, [row(0, y, z, w+.006, d+.006) for y,w,d,z in pattern[-4:]], trunk)
cable('Chest piping', gold, row(0, 1.28, -.01, .245, .17), .012, closed=True)
loft('Collar', dark, [row(0, y, .003, w, w*.9) for y, w in [
    (1.394,.158), (1.43,.148), (1.471,.145), (1.49,.124)]], trunk)
for y, w in [(1.411,.154),(1.427,.151),(1.449,.147),(1.47,.144)]:
    cable('Bound collar rib', gold if y == 1.449 else dark, row(0,y,.003,w,.9*w), .007, closed=True)

# The folded hood bridges both raglan seams and rests on the upper back.
def hood(i, offset, phase):
    a = i*tau/40
    fold = max(0, sin(a))
    return ((.179+offset)*cos(a), 1.412+phase-.112*fold+.006*cos(4*a),
            .012 + (.137+.068*fold+offset)*sin(a))
loft('Folded hood', main, [[hood(i,s,y) for i in range(40)] for s,y in
     [(-.036,-.007),(.006,-.013),(.025,-.007),(.026,.013),(.014,.028),
      (.004,.041),(-.013,.028),(-.041,.014)]],trunk,True)
cable('Hood binding', gold,[hood(i,.013,.033) for i in range(40)],.007,trunk,True)
cable('Hood lining', dark,[hood(i,.026,.007) for i in range(40)],.008,trunk,True)

zipper = [(0,y,z-d-.005) for y,w,d,z in pattern[6:]]
cable('Fly', dark, zipper, .021)
cable('Zip', gold, [(x,y,z-.015) for x,y,z in zipper], .011)
oval('Popper', brass, (0,1.364,-.171), (.018,.018,.012))
oval('Pull', brass, (0,1.331,-.185), (.011,.021,.008))
# A little sun appliqué. Visible on the back in overhead play, repeated on the breast.
for x,y,z,r,front in [(0,1.115,.166,.079,1),(.114,1.172,-.172,.04,-1)]:
    oval('Roundel', dark,(x,y,z), (r*1.27,r*1.27,.014))
    oval('Sun', gold,(x,y,z+.015*front), (r*.59,r*.59,.011))
    for i in range(8):
        a = i*tau/8
        cable('Ray',cream,[(x+cos(a)*r*k,y+sin(a)*r*k,z+front*.012) for k in [.77,1.01]],r*.092)

for s, side in [(-1,'L'),(1,'R')]:
    def leg(p):
        if p.y > .58:
            return blend('Thigh'+side, 'Hip', (p.y-.58)/.195)
        if p.y < .235:
            return blend('Foot'+side, 'Knee'+side, (p.y-.085)/.115)
        return blend('Knee'+side, 'Thigh'+side, (p.y-.316)/.174)

    rows = [(.094,.081,.088,.011), (.143,.084,.094,.011), (.183,.085,.1,0),
            (.196,.096,.105,0), (.225,.106,.105,-.004), (.249,.109,.114,-.01),
            (.28,.103,.109,-.019), (.323,.119,.122,-.029), (.367,.119,.127,-.036),
            (.413,.126,.135,-.038), (.475,.121,.136,-.027), (.513,.129,.143,-.014),
            (.559,.137,.144,-.006), (.602,.139,.148,.003), (.644,.14,.152,.005),
            (.701,.124,.138,.009), (.744,.097,.123,.011)]
    def mid(y):
        return s*(.16-max(0,y-.35)*.099)
    loft('Gathered leg', main, [row(mid(y),y,z,w,d,.004,20) for y,w,d,z in rows], leg)
    # A welt pocket and double seam across the hip.
    for k in [1, -1]:
        cable('Pocket welt',dark if k < 0 else light,
              [(s*(.122+i*.015),.871+i*.013+k*.005,-.013-.204*sqrt(max(.1,1-((.122+i*.015)/.247)**2)))
               for i in range(7)],.008)
    # Reinforced knees with two lines of top stitching.
    oval('Knee patch', light,(s*.154,.381,-.151),(.093,.096,.034),leg)
    for k in [-1,1]:
        cable('Knee stitch', gold, [(s*.154+k*.065, .327+i*.018, -.17-.004*sin(i*pi/6)) for i in range(7)],.003,leg)
    cable('Outer leg seam', dark, [(mid(y)+s*(w-.003),y,z) for y,w,d,z in rows[3:15]],.007,leg)
    loft('Knitted ankle',dark,[row(.16*s,y,.004,w,w*1.08,0,20)
         for y,w in [(.082,.096),(.125,.099),(.172,.098),(.19,.095)]],leg)
    for i in range(4):
        cable('Sock rib', gold if i == 2 else dark, row(.16*s,.125+.017*i,.004,.1,.109,0,20),.006,leg,True)
    foot = lambda p: {'Foot'+side: 1.}
    def shoe(y,w,d,z=-.067):
        return [(x,yy,zz) for x,yy,zz in row(.16*s,y,z,w,d,0,20)]
    loft('Soft sole', sole, [shoe(.004,.091,.161),shoe(.012,.101,.173),shoe(.038,.104,.173)],foot)
    loft('Bootie',dark,[shoe(.032,.103,.17),shoe(.063,.106,.169),shoe(.098,.101,.155),
                       shoe(.118,.092,.124,-.036),shoe(.14,.08,.097,-.01)],foot)
    cable('Welt', cream, shoe(.049,.105,.173),.006,foot,True)
    oval('Toe', light,(s*.16,.069,-.188),(.084,.044,.057),foot)
    for i in range(4):
        cable('Tread',sole,[(.16*s+d,.004,-.164+i*.063) for d in [-.063,.063]],.004,foot)

    shoulder, elbow, wrist = (landmarks[id+side][0] for id in ('Upper','Elbow','Wrist'))
    along = (wrist - shoulder).normalized()
    axis = along.cross(Vector((0,0,1))).normalized()
    width = axis.cross(along)
    length = (wrist-shoulder).length
    def sleeve(p):
        t = (p-shoulder).dot(along)/length
        if t < .25:
            return blend('Chest','Upper'+side,(t+.129)/.3)
        if t < .8:
            return blend('Upper'+side,'Elbow'+side,(t-.36)/.32)
        return blend('Elbow'+side,'Wrist'+side,(t-.862)/.199)

    def arm(t,w):
        c = shoulder.lerp(elbow, t*2) if t<.5 else elbow.lerp(wrist,(t-.5)*2)
        return [c+w*(axis*cos(j*tau/20)+width*sin(j*tau/20)) for j in range(20)]
    loft('Padded sleeve',main,[arm(t,w) for t,w in [
        (-.157,.053),(-.11,.084),(0,.111),(.105,.116),(.224,.106),(.301,.105),
        (.364,.1),(.419,.098),(.452,.106),(.501,.099),(.559,.098),
        (.625,.093),(.68,.096),(.762,.088),(.823,.093),(.878,.084),(.94,.07)]],sleeve)
    loft('Raglan', light,[arm(t,w) for t,w in [(-.155,.06),(-.08,.098),
        (0,.117),(.113,.121),(.19,.114),(.244,.11)]],sleeve)
    cable('Upper arm binding',gold,arm(.235,.113),.011,sleeve,True)
    loft('Cuff',dark,[arm(.875,.082),arm(.929,.082),arm(1.017,.067)],sleeve)
    for i in range(4):
        cable('Sleeve rib',gold if i==1 else dark,arm(.9+.031*i,.081-i*.0034),.006,sleeve,True)

bpy.ops.object.select_all(action='SELECT')
bpy.context.view_layer.objects.active = jacket
bpy.ops.object.join()
jacket.name = 'Daybreak'
jacket.data.name = 'Knitted romper and soft shoes'
if jacket.data.validate(verbose=True):
    raise ValueError('Invalid mesh')
if any(len(v.groups) > 4 or abs(sum(g.weight for g in v.groups)-1) > .0001 for v in jacket.data.vertices):
    raise ValueError('Invalid binding')
bpy.ops.object.select_all(action='DESELECT')
rig = bpy.data.armatures.new('Tailor')
armature = bpy.data.objects.new('PlaySuit', rig)
bpy.context.collection.objects.link(armature)
bpy.context.view_layer.objects.active = armature
armature.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for name,(p,parent) in landmarks.items():
    b = rig.edit_bones.new(name)
    b.head = xyz(p)
    b.tail = xyz(p)+Vector((0,0,.065))
    if parent:
        b.parent = rig.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
jacket.parent = armature
jacket.modifiers.new('Bind','ARMATURE').object = armature
bpy.ops.object.select_all(action='SELECT')
bpy.ops.wm.save_as_mainfile(filepath=str(studio / 'coverall.blend'), compress=True)
bpy.ops.export_scene.gltf(filepath=str(out), export_format='GLB', use_selection=True, export_yup=True,
                          export_materials='EXPORT', export_skins=True)
print('Daybreak',len(jacket.data.vertices),len(jacket.data.polygons),len(rig.bones),len(jacket.data.materials))
