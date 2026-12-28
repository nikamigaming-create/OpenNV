"""Looking at a head as the talking heads were lit: one hard key, a dark fill; and once in plain daylight."""
from kit import *
from mathutils import Vector

def lamp(name, at, to, power, size, colour):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = power; l.size = size; l.color = colour
    o = bpy.data.objects.new(name, l); bpy.context.scene.collection.objects.link(o); o.location = at
    o.rotation_euler = (Vector(to) - o.location).to_track_quat('-Z', 'Y').to_euler(); return o

def set_light(kind, at):
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']: bpy.data.objects.remove(o)
    w = bpy.data.worlds.get('w') or bpy.data.worlds.new('w'); bpy.context.scene.world = w; w.use_nodes = True
    bg = w.node_tree.nodes['Background']; a = Vector(at)
    if kind == 'key':
        bg.inputs[0].default_value = (.10, .10, .13, 1); bg.inputs[1].default_value = .55
        lamp('key', a + Vector((1.0, 1.25, .95)), at, 34, .16, (1, .87, .68)); lamp('rim', a + Vector((-1.2, -.9, .6)), at, 7, .4, (.55, .7, 1))
    else:
        bg.inputs[0].default_value = (.50, .58, .70, 1); bg.inputs[1].default_value = .75
        lamp('sun', a + Vector((.9, 1.3, 1.6)), at, 46, .25, (1, .93, .82))

def shot(path, at, angle, size, dist=1.35, lens=85, spp=24, height=.0):
    """``angle`` goes round the head: 0 is from the front, positive shows their right side."""
    sc = bpy.context.scene; sc.cycles.samples = spp; sc.cycles.use_denoising = True; sc.cycles.transparent_max_bounces = 96      # hair lies many cards deep
    sc.render.resolution_x, sc.render.resolution_y = size; sc.view_settings.view_transform = 'Standard'
    cam = bpy.data.objects.get('cam') or bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    if cam.name not in sc.collection.objects: sc.collection.objects.link(cam)
    cam.data.lens = lens; cam.data.sensor_width = 36; cam.data.sensor_fit = 'VERTICAL'; cam.data.sensor_height = 24; sc.camera = cam
    r = math.radians(angle); cam.location = (at[0] + math.sin(r) * dist, at[1] + math.cos(r) * dist, at[2] + height)
    cam.rotation_euler = (Vector(at) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.image_settings.file_format = 'PNG'; sc.render.filepath = path; bpy.ops.render.render(write_still=True)

def sheet(name, at, views, size, spp=24, dist=1.35, height=0.):
    """``views`` are (light, angle) pairs; the pictures stand side by side."""
    parts = []; now = None
    for kind, angle in views:
        if kind != now: set_light(kind, at); now = kind
        f = str(OUT / f'_{name}.png'); shot(f, at, angle, size, dist, spp=spp, height=height)
        im = bpy.data.images.load(f); a = np.empty(size[0] * size[1] * 4, F); im.pixels.foreach_get(a)
        parts.append(a.reshape(size[1], size[0], 4)); bpy.data.images.remove(im); Path(f).unlink()
    a = np.concatenate(parts, 1); im = bpy.data.images.new('s', a.shape[1], a.shape[0]); im.pixels.foreach_set(a.ravel())
    im.filepath_raw = str(OUT / f'{name}.png'); im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im); log('looked', name)

def show_sculpt(person, step, how, size, spp=16):
    s = person.sculpt(step)
    if how == 'clay':
        m = Mat('clay'); m.done((.42, .30, .23), .55); mat = m.m
    else: mat = person.skin_material()
    put('head', s.p, s.q, mat, s.m)
    person.show_parts(how, s)
    if how == 'close':
        sheet(f'{person.name}_close', (.005, .06, -.022), [('key', 10), ('day', -32)], (760, 640), spp=20, dist=.62); return
    sheet(f'{person.name}_{how}', (0, .012, -.012), [('key', 0), ('key', 40), ('day', -90), ('day', -28)], (size, int(size * 1.25)), spp=spp, dist=1.12)
