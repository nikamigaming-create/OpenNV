"""Pictures of models side by side: blender -b -P sheet.py -- out.jpg name name ..."""
import bpy, sys, math
from mathutils import Vector
out, *names = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
x = 0; top = 0
for n in names:
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'D:/code/OpenNV/runtime/assets/classic/props/{n}.glb')
    new = [o for o in bpy.data.objects if o not in before]; bpy.context.view_layer.update()
    p = [o.matrix_world @ Vector(c) for o in new if o.type == 'MESH' for c in o.bound_box]
    lo = [min(q[i] for q in p) for i in range(3)]; hi = [max(q[i] for q in p) for i in range(3)]
    print('SIZE', n, [round(a, 2) for a in lo], [round(a, 2) for a in hi], [o.name for o in new][:6], flush=True)
    for o in new:
        if not o.parent: o.location.x += x - lo[0]; o.location.z -= lo[2]
    x += hi[0] - lo[0] + .3; top = max(top, hi[2] - lo[2])
s = bpy.context.scene; s.render.engine = 'BLENDER_EEVEE'; s.render.resolution_x, s.render.resolution_y = 1800, 600; s.render.image_settings.file_format = 'JPEG'; s.render.filepath = out
w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.5, .5, .55, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .6
l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'SUN')); l.data.energy = 3; l.rotation_euler = (.9, 0, -.5); s.collection.objects.link(l)
c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(c); s.camera = c
c.location = (x / 2 - .15, -x * 1.1 - 1, top * .9 + .5); c.rotation_euler = (Vector((x / 2 - .15, 0, top * .45)) - c.location).to_track_quat('-Z', 'Y').to_euler(); c.data.lens = 40
bpy.ops.render.render(write_still=True)
