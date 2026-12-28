"""Looks at the little world in Blender, by the light of the hall: look_map.py <pictures' width> [names of views]"""
import bpy, math, os, sys, numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.getcwd())
import mini
from mathutils import Vector
args = sys.argv[sys.argv.index('--') + 1:]; wide = int(args[0]); M = 70.
bpy.ops.wm.read_factory_settings(use_empty=True); scene = bpy.context.scene; d = np.load('out/map.npz')
def add(name, v, n, t, uv=None, c=None, picture=None, light=0.):
    me = bpy.data.meshes.new(name); me.from_pydata((v / M).tolist(), [], t.tolist()); me.normals_split_custom_set_from_vertices(n.tolist()); o = bpy.data.objects.new(name, me); scene.collection.objects.link(o); m = bpy.data.materials.new(name); m.use_nodes = True; me.materials.append(m); b = m.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = .75
    if picture:
        k = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', k); me.uv_layers.new(name='UV').data.foreach_set('uv', uv[k].ravel().astype('f4')); i = m.node_tree.nodes.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(os.path.abspath(picture)); m.node_tree.links.new(i.outputs[0], b.inputs['Base Color'])
    else:
        a = me.color_attributes.new('tint', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.c_[c, np.ones(len(c))].ravel().astype('f4')); i = m.node_tree.nodes.new('ShaderNodeAttribute'); i.attribute_name = 'tint'; m.node_tree.links.new(i.outputs[0], b.inputs['Base Color'])
        if light: m.node_tree.links.new(i.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = light; m.cycles.emission_sampling = 'NONE' if light < 4 else 'AUTO'
for k in ('land', 'sea'): r = d[k + '|v'].astype(float); add(k, r[:, :3], r[:, 3:6], d[k + '|t'], uv=r[:, 6:8], picture=f'out/{k}_d.png')
for k, light in (('label plate', 0), ('label text', .8), ('town Pines', 0)): r = d[k + '|v'].astype(float); add(k, r[:, :3], r[:, 3:6], d[k + '|t'], c=r[:, 8:11] if k.startswith('label') else r[:, 6:9], light=light)
small, runs, rails = mini.world(d)
for name, kit in (('small', small), *runs.items()):
    for light in (0, 1): v, n, u, c, t = kit.out(light); add(f'{name}{light}', v, n, t, c=c, light=3. * light)
train = []
for i, kind in enumerate(('engine', 'coal', 'people', 'people', 'box', 'tank', 'box', 'coal')):
    kit = mini.Kit(); mini.engine(kit) if kind == 'engine' else mini.wagon(kit, kind); long = mini.ride(rails, 150, 0)[3]; _, p, q, _ = mini.ride(rails + (0, 0, .1), 150, .56 + (-i * 6.25 - (.4 if i else 0)) / long)
    for light in (0, 1):
        if light and not kit.shining: continue
        v, n, u, c, t = kit.out(light); from_ = mini.np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)] if 0 else [0, 0, 0] for w, x, y, z in q[:1]]); w, x, y, z = q[0]; R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]); add(f'{kind}{i}{light}', v @ R.T + p[0], n @ R.T, t, c=c, light=3. * light)
    if i == 3: at_train = p[0] / M
for x, y, z, power, colour, size in ((-2.1, 0, 2.9, 130, (1, .82, .60), .5), (2.1, 0, 2.9, 130, (1, .82, .60), .5), (0, -3.5, 3., 40, (.7, .82, 1), 1.)):
    l = bpy.data.lights.new('l', 'AREA'); l.energy, l.color, l.size = power, colour, size; o = bpy.data.objects.new('l', l); o.location = (x, y, z); scene.collection.objects.link(o)
w = bpy.data.worlds.new('w'); scene.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.05, .055, .065, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .6
city = lambda lon, lat: Vector((*(c / M for c in mini.on_map(lon, lat)), .62))
VIEWS = {'stand': ((0, -6.0, 2.05), (0, -.2, .45), 24), 'mojave': (None, city(-115.2, 36.1), 50), 'capital': (None, city(-77, 39.2), 50), 'florida': (None, city(-81.2, 28.), 50), 'train': (None, Vector(at_train), 50), 'west': (None, city(-119.5, 36.4), 40), 'midwest': (None, city(-88.6, 40.6), 45), 'bayou': (None, city(-90.3, 30.6), 50)}
scene.render.engine = 'CYCLES'; scene.cycles.samples = 40; scene.cycles.use_denoising = True; scene.cycles.max_bounces = 4; scene.view_settings.view_transform = 'AgX'; scene.view_settings.exposure = .5; scene.render.resolution_x, scene.render.resolution_y = wide, wide * 9 // 16; scene.render.threads_mode = 'FIXED'; scene.render.threads = 8; scene.render.use_persistent_data = True; scene.render.image_settings.file_format = 'JPEG'
for name in args[1:] or VIEWS:
    eye, at, lens = VIEWS[name]; c = bpy.data.cameras.new(name); c.lens = lens; o = bpy.data.objects.new(name, c); scene.collection.objects.link(o); at = Vector(at); o.location = eye or at + Vector((.12, -.85, .42)); o.rotation_euler = (at - o.location).to_track_quat('-Z', 'Y').to_euler(); c.clip_start = .01
    if not eye: c.dof.use_dof = True; c.dof.focus_distance = (at - o.location).length; c.dof.aperture_fstop = 5.6
    scene.camera = o; scene.render.filepath = os.path.abspath(f'out/look-{name}.jpg'); bpy.ops.render.render(write_still=True); print('looked', name, flush=True)
