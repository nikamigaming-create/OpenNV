"""blender -b --python peek.py -- <glb> <out.jpg> ex ey ez ax ay az fov   (Godot's directions)"""
import sys, bpy, math
from mathutils import Vector
a = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a[0])
g = lambda x, y, z: Vector((x, -z, y))
v = [float(x) for x in a[2:9]]
eye, aim = g(*v[:3]), g(*v[3:6])
c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); bpy.context.collection.objects.link(c)
c.location = eye; c.rotation_euler = (aim - eye).to_track_quat('-Z', 'Y').to_euler(); c.data.sensor_fit = 'VERTICAL'; c.data.angle = math.radians(v[6]); c.data.clip_start = .02
l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'POINT')); bpy.context.collection.objects.link(l); l.location = eye + Vector((.6, 0, .8)); l.data.energy = 250; u = bpy.data.objects.new('u', bpy.data.lights.new('u', 'SUN')); bpy.context.collection.objects.link(u); u.rotation_euler = (.8, -.6, 0); u.data.energy = 3
s = bpy.context.scene; s.camera = c; s.world = bpy.data.worlds.new('w'); s.world.use_nodes = True; s.world.node_tree.nodes['Background'].inputs[0].default_value = (.5, .5, .5, 1)
s.render.engine = 'CYCLES'; s.cycles.samples = 16; s.render.resolution_x, s.render.resolution_y = 800, 450; s.render.image_settings.file_format = 'JPEG'; s.render.filepath = a[1]
bpy.ops.render.render(write_still=True)
