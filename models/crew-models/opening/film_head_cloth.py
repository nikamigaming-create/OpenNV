"""blender -b --python film_head_cloth.py -- <out.glb> [look.jpg]   A cloth laid over a child's head: it stands off the brow and falls to the shoulders. Its middle is that of the head, y up, the face to -z."""
import bpy, sys, math, random
from mathutils import Vector, noise
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
ROWS, COLS = 34, 72; pts, faces = [], []
for r in range(ROWS + 1):
    v = r / ROWS
    for c in range(COLS + 1):
        u = c / COLS * 2 - 1; open_ = min(1, max(0, (v - .22) / .20)); round_ = u * math.radians(187 - 69 * open_ * open_ * (3 - 2 * open_))                         # 0 is the back of the head, the edges frame the face
        if v < .5:                                                                   # over the skull, from the brow at the front to the nape
            tilt = v / .5 * math.pi / 2; wide, high = math.sin(tilt), math.cos(tilt)
        else: wide, high = 1 + .10 * math.sin((v - .5) * 7), -(v - .5) * 3.0
        p = Vector((math.sin(round_) * wide * .100, high * .125 + .012, math.cos(round_) * wide * .122))
        if v >= .5: p.x *= 1 + (v - .5) * 1.3; p.z = p.z * (1 - (v - .5) * .35) + (v - .5) * .02; p.y = -(v - .5) * (.42 + .16 * abs(u) ** 2)
        fall = max(0, v - .35); fold = math.sin(round_ * 9 + 3 * noise.noise(Vector((u * 2, v * 2, 1)))) * .010 * fall * 2
        out = Vector((math.sin(round_), 0, math.cos(round_))); p += out * (fold + .006) + noise.noise_vector(p * 14) * .007
        pts.append((p.x, -p.z, p.y))
for r in range(ROWS):
    for c in range(COLS):
        a = r * (COLS + 1) + c; faces.append((a, a + COLS + 1, a + COLS + 2, a + 1))
me = bpy.data.meshes.new('cloth'); me.from_pydata(pts, [], faces); me.polygons.foreach_set('use_smooth', [True] * len(faces)); o = bpy.data.objects.new('cloth', me); bpy.context.collection.objects.link(o)
m = bpy.data.materials.new('head_cloth'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.62, .60, .56, 1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .95; me.materials.append(m)
bpy.context.view_layer.objects.active = o; o.select_set(True)
k = o.modifiers.new('thick', 'SOLIDIFY'); k.thickness = .004; k = o.modifiers.new('soft', 'SUBSURF'); k.levels = 1
bpy.ops.export_scene.gltf(filepath=A[0], export_format='GLB', export_apply=True, export_yup=True)
