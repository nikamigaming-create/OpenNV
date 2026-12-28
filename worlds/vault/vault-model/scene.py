"""The hall as a Blender scene: one object for every picture, lamps, and a look at it."""
import sys, os, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector
from boss_kit import rgb, put, move, turn
def meshes(parts, skins):
    made = {}
    for g in dict.fromkeys(p['g'] for p in parts):
        ps = [p for p in parts if p['g'] == g]; v = np.vstack([p['v'] for p in ps]); loc = np.vstack([p['loc'] for p in ps]); names = []; f, ids, dens, n = [], [], [], 0
        for p in ps:
            mat = p['mat']
            if mat.startswith('wood'): mat += '_' + 'xyz'[int(np.argmax(np.ptp(p['loc'], axis=0)))]
            if mat not in names: names.append(mat)
            f += [tuple(i + n for i in k) for k in p['f']]; ids += [names.index(mat)] * len(p['f']); dens += [p['dense']] * len(p['f']); n += len(p['v'])
        me = bpy.data.meshes.new(g); me.from_pydata(v.tolist(), [], f); me.polygons.foreach_set('material_index', ids); me.polygons.foreach_set('use_smooth', [True] * len(f)); me.attributes.new('dense', 'FLOAT', 'FACE').data.foreach_set('value', dens); me.attributes.new('loc', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', loc.ravel())
        for k in names: me.materials.append(bpy.data.materials.get(k) or skins(k))
        me.set_sharp_from_angle(angle=math.radians(38)); o = bpy.data.objects.new(g, me); bpy.context.collection.objects.link(o); made[g] = o
    return made
def lamp(kind, at, tone, watts, size=.1, to=None, spot=60, blend=.6, high=None):
    l = bpy.data.lights.new('l', kind); l.color = rgb(tone)[:3]; l.energy = watts
    if kind == 'AREA': l.shape = 'RECTANGLE' if high else 'DISK'; l.size = size; l.size_y = high or size
    else: l.shadow_soft_size = size
    if kind == 'SPOT': l.spot_size = math.radians(spot); l.spot_blend = blend
    o = bpy.data.objects.new('l', l); o.location = at; bpy.context.collection.objects.link(o)
    if to is not None: o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    o.visible_camera = False; return o
def lights():
    from hall import wall, W, CX, CY, N, NW, WEST, SW, S, SE, EAST, NE
    def at(k, x, y, z): return tuple(put(wall(k), [[x, y, z]])[0])
    for k in range(12): a = 2 * math.pi * (k + .5) / 12; c, s = math.cos(a), math.sin(a); lamp('SPOT', (1.22 * c, 1.22 * s, 5.14), 'ffd9a4', 95, .10, (.35 * c + CX, .3 * s, 0), 74, .7)   # headlamps on the map
    lamp('AREA', (0, 0, 8.6), '9cc4ee', 1500, 2.4, (0, 0, 0))                                                    # day through the fan
    for i in range(7): x = -1.75 + 3.5 * i / 6; lamp('POINT', (x, 5.0, 5.35 - .0), 'ffb868', 9, .22)              # what the bulbs throw
    lamp('AREA', (0, 4.98, 4.60), 'ff4a26', 26, 3.2, (0, 4.0, 3.6), high=.2); lamp('AREA', (0, 5.02, 4.45), 'ff5a30', 22, 3.2, (0, 6.7, 2.6), high=.2)
    for x in (-1.5, 1.5): lamp('SPOT', (x * 1.25, 4.6, 5.9), 'ffe4c4', 900, .07, (x * .35, 6.6, 1.9), 62, .8)         # two work lamps on the door
    lamp('POINT', (0, 6.0, 1.95), 'ffa040', 9, .12)
    for x, y, z in ((-1.9, 5.7, .35), (1.9, 5.7, .35)): lamp('POINT', (x, y, z), 'ff9a3c', 14, .08)
    for k in (1, 2, 3, 4, 5, 6): a = math.radians(45 * k + 112.5); r = 7.02; lamp('POINT', (r * math.cos(a), r * math.sin(a), 2.75), 'ffb060', 26, .06)
    for k, x, z, y in ((NE, -.55, 3.72, -.84), (NE, .55, 3.72, -.84), (NW, 0, 3.48, -.40), (EAST, 0, 3.55, -.44), (S, -.7, 3.46, -.4), (S, .7, 3.46, -.4)): lamp('SPOT', at(k, x, y, z), 'ffc684', 60, .05, at(k, x, .0, 1.8), 120, .8)
    for x, y, s in ((CX, CY + 2.62, 0), (CX, CY - 2.62, 0)): lamp('AREA', (x, y, -.62), '7fe0c8', 42, 6.6, (x, y, 5), high=.3)
    for x in (CX - 3.58, CX + 3.58): lamp('AREA', (x, CY, -.62), '7fe0c8', 26, .3, (x, CY, 5), high=3.6)
    lamp('AREA', at(NE, 0, .32, .18), 'ff9a40', 45, 2.5, at(NE, 0, -2, .0), high=.24); lamp('AREA', at(EAST, .93, .30, 1.3), 'a8d0ff', 40, .3, at(EAST, 1.2, -2, 1.), high=2.2); lamp('AREA', at(EAST, -.16, -.25, 1.84), 'a8d0ff', 24, 1.5, at(EAST, -.16, -3, 1.), high=.6); lamp('AREA', at(NW, 0, .10, 1.66), 'ffa040', 14, .55, at(NW, 0, -3, .9), high=.45); lamp('AREA', at(WEST, 0, -.2, 2.84), 'ffd08a', 14, .9, at(WEST, 0, -3, 2.), high=.25)
    lamp('POINT', at(S, 0, .8, 2.45), 'ffc684', 60, .1); lamp('POINT', at(SW, 1.60, -.43, .74), 'ffb35c', 14, .04); lamp('SPOT', at(SW, -.1, -1.0, 3.6), 'ffc684', 90, .08, at(SW, 0, -.3, .6), 95, .8)
    for k in range(8):                                                       # hidden lamps on the channel wash the vault
        a = math.radians(45 * k + 90); lamp('AREA', (6.1 * math.cos(a), 6.1 * math.sin(a), 4.45), 'ffe6cc' if k % 2 else 'dfe6ea', 58, 2.6, (2.2 * math.cos(a), 2.2 * math.sin(a), 7.0), high=.15)
    # a low even light so that nothing drowns
    w = bpy.data.worlds.new('w'); bpy.context.scene.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.30, .36, .45, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .0
    from hall import CX as cx
    for r, z, e in ((3.6, 3.2, 85),): [lamp('POINT', (r * math.cos(a), r * math.sin(a), z), 'c4c8cc', e, 1.0) for a in np.arange(8) * math.pi / 4]
def camera(eye, to, fov=85):
    sc = bpy.context.scene; c = bpy.data.cameras.new('c'); c.angle = math.radians(fov); c.clip_start = .05; o = bpy.data.objects.new('c', c); o.location = eye; o.rotation_euler = (Vector(to) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.collection.objects.link(o); sc.camera = o; return o
VIEWS = {'step': ((0, -4.3, 2.29), (0, 3.2, 1.75), 88), 'door': ((.5, 2.9, 1.75), (-.1, 6.6, 2.35), 78), 'map': ((-.6, -3.35, 2.29), (0, .4, 0), 80), 'sign': ((0, 1.6, 2.6), (0, 5.4, 5.05), 62), 'west': ((2.2, -1.2, 1.7), (-6, 1.6, 2.2), 85), 'east': ((-2.4, -1.6, 1.7), (6, 1.5, 2.2), 85), 'back': ((0, 3.6, 1.7), (0, -6, 1.7), 88), 'corner': ((-2.4, -2.9, 1.65), (-5.0, -5.6, 1.1), 78), 'up': ((0, -3, 1.7), (0, 1.8, 6.6), 90), 'console': ((.6, -4.0, 1.75), (2.35, -3.1, .95), 60)}
def device(gpu):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'
    if gpu:
        p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'OPTIX'; p.get_devices(); [setattr(d, 'use', d.type == 'OPTIX') for d in p.devices]; sc.cycles.device = 'GPU'
    else: sc.cycles.device = 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 6
    sc.cycles.use_light_tree = True; sc.cycles.max_bounces = 5; sc.cycles.diffuse_bounces = 3; sc.cycles.glossy_bounces = 2; sc.cycles.sample_clamp_indirect = 4; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .55; return sc
def shoot(name, size, samples, gpu):
    sc = device(gpu); eye, to, fov = VIEWS[name]; camera(eye, to, fov); sc.cycles.samples = samples; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .03; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = size; sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 90; sc.render.filepath = f'{os.path.dirname(os.path.abspath(__file__))}/out/{name}.jpg'; bpy.ops.render.render(write_still=True)
