"""Shows where the shots of a vat film stand, in Blender, long before the game does: blender -b -t 3 --python cuts.py -- <ClassicVatFilm|ClassicVatBlastFilm>"""
import bpy, re, sys, math, os
from mathutils import Vector, Matrix
ROOT = 'D:/code/OpenNV/'
name = sys.argv[-1]
text = open(ROOT + f'runtime/src/Campaigns/Classic/Films/{name}.cs', encoding='utf-8').read()
num = r'\s*(-?[\d.]+)f?\s*'
vec = r'new\(' + num + ',' + num + ',' + num + r'\)'
shots = [[float(v) for v in m.groups()] for m in re.finditer(r'new\(' + num + r', Hall, ' + ', '.join([vec] * 4) + ',' + num + r'\)', text)]
bpy.ops.wm.read_factory_settings(use_empty=True)
P = ROOT + 'runtime/assets/classic/props/'
g = lambda x, y, z: Vector((x, -z, y))
def load(file, at=(0, 0, 0), turn=0.):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=P + file + '.glb')
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.parent is None:
            o.matrix_world = Matrix.Translation(g(*at)) @ Matrix.Rotation(turn, 4, 'Z') @ o.matrix_world
    return {o.name.split('.')[0]: o for o in new}
hall = load('film_vat_hall')
bound = load('film_vat_bound', (2.55, 4.03, 12), math.pi) if name == 'ClassicVatFilm' else {}
for x in (-5.3, 5.3):
    for end in (-1, 1):
        for o in load('film_vat_gallery', (x, 4.3, end * 19.8), 0 if end < 0 else math.pi).items():
            if o[0] == 'truss': o[1].hide_render = True
for o in bpy.data.objects:
    if o.name.startswith('Icosphere'): o.hide_render = True
def glow(m, c, p):
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    for l in list(m.node_tree.links):
        if l.to_node == b and l.to_socket.name.startswith('Emission'): m.node_tree.links.remove(l)
    b.inputs['Emission Color'].default_value = (*c, 1); b.inputs['Emission Strength'].default_value = p
for m in bpy.data.materials:
    if m.name.startswith('vat_fluid'): glow(m, (.05, .5, .02), 1.5)
    if m.name.startswith('window_glow'): glow(m, (.8, .5, .25), 1)
    if m.name.startswith('lamp_glow'): glow(m, (1, .8, .5), 4)
def lamp(at, e, c, r=.3):
    l = bpy.data.lights.new('l', 'POINT'); l.energy = e; l.color = c; l.shadow_soft_size = r
    o = bpy.data.objects.new('l', l); o.location = g(*at); bpy.context.scene.collection.objects.link(o)
for x in (-6.2, 6.2):
    for z in (-12, 0, 12): lamp((x, 3.4, z), 160, (.3, 1, .12), .8)
for x in (-9, 9):
    for z in (-15, -5, 5, 15): lamp((x, 8, z), 120, (1, .9, .7))
lamp((3.9, 9.2, 9.4), 500, (1, .9, .75)); lamp((3, 3.2, 12), 90, (1, .05, .03))
s = bpy.context.scene
w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.01, .014, .011, 1); s.world = w
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(cam); s.camera = cam; cam.data.clip_start = .04; cam.data.sensor_fit = 'VERTICAL'
s.render.engine = 'BLENDER_EEVEE'; s.render.resolution_x, s.render.resolution_y = 640, 360
def smooth(a, b, t):
    k = min(1, max(0, (t - a) / (b - a))); return k * k * (3 - 2 * k)
def crane(t):                                                                 # where the film has it while it travels
    along = 3.5 + 8.5 * smooth(3, 13.4, t)
    for part in ('claw_rail', 'claw_trolley', 'claw_cable', 'claw_head', 'claw_1', 'claw_2', 'claw_3'):
        o = hall[part]
        if part not in home: home[part] = o.location.copy()
        o.location = home[part] + Vector((0 if part == 'claw_rail' else 2.55, -along, 3.1 if part.split('_')[1] in ('head', '1', '2', '3') else 0))
home = {}
n = 0
ends = [row[0] for row in shots[1:]] + [99]
for (t, *v, fov), end in zip(shots, ends):
    for k in (0, 1):
        crane(end - .1 if k else t)
        eye, aim = g(*v[6 * k:6 * k + 3]), g(*v[6 * k + 3:6 * k + 6])
        if t == 9.5: eye.y = -(3.5 + 8.5 * smooth(3, 13.4, end - .1 if k else t) - .97)     # this shot rides on the crane
        cam.location = eye; cam.rotation_euler = (aim - eye).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(fov)
        s.render.filepath = f'{ROOT}local/crew-models/vats/cuts_{n}.png'; bpy.ops.render.render(write_still=True); n += 1
print('SHOTS', len(shots))
