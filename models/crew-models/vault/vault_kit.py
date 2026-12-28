"""The steel kit of the vaults, delivering into this folder, with pictures that lie on a surface."""
import os
import sys

HERE_ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE_)), 'people-models'))
from steel_kit import *                                                       # noqa: E402,F403
import nave_kit                                                               # noqa: E402
import steel_kit                                                              # noqa: E402

OUT = os.path.join(HERE_, 'out')
os.makedirs(os.path.join(HERE_, 'renders'), exist_ok=True)
nave_kit.PROPS = nave_kit.FILMS = OUT
steel_kit.PICTURES = os.path.join(HERE_, 'renders')
HD = (1280, 720)


def begin():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    COLOURS.update(valve_glass=(.62, .72, .70), valve_glow=(1., .36, .07), note=(.7, .65, .5), screen=(.05, .50, .14))


def lay_picture(node, material, low, high):
    """Spreads a picture over a surface between two corners given in the node's own metres: x across, z up."""
    mesh = bpy.data.objects[node].data
    slot = [m.name for m in mesh.materials].index(material)
    chart = mesh.uv_layers.active.data
    for face in mesh.polygons:
        if face.material_index == slot:
            for corner in face.loop_indices:
                p = mesh.vertices[mesh.loops[corner].vertex_index].co
                chart[corner].uv = ((p.x - low[0]) / (high[0] - low[0]), (p.z - low[1]) / (high[1] - low[1]))


def deliver(title):
    if 'deliver' not in ARGUMENTS:
        return
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, title + '.blend'), compress=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, title + '.glb'), export_yup=True, export_extras=True, export_vertex_color='ACTIVE', export_all_vertex_colors=True)


def cloth_like(points, thick, material, back):
    """A thin leaf given as rows of points that are seen from the front, with its back in another material."""
    p = np.asarray(points, float)
    n, m = p.shape[:2]
    faces = [(i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k) for i in range(n - 1) for k in range(m - 1)]
    middle = p.reshape(-1, 3).mean(0)
    put(p.reshape(-1, 3), faces, material, toward=(middle[0], middle[1], 60), crease=80)
    put(p.reshape(-1, 3) - (0, 0, thick), faces, back, toward=(middle[0], middle[1], -60), crease=80)


def bulb(at, r, tall, material='valve_glass'):
    """A radio valve that stands upright on a surface seen from the front: up is y."""
    x, y, z = at
    with On((x, y, z), (1, 0, 0), (0, 0, -1)):                                # its own axis points up
        turned_shaft((0, 0), [(r * 1.15, 0), (r * 1.2, .02), (r * 1.2, .12), (r * 1.05, .14), (r * 1.0, .22)], 20, 'gun_plastic', end=False)
        turned_shaft((0, 0), [(r * 1.02, .14), (r * 1.04, .16), (r * 1.04, .24), (r, .25)], 20, 'gun_brass', end=False)
        turned_shaft((0, 0), [(r * .97, .24), (r, .28), (r, tall * .78), (r * .88, tall * .89), (r * .60, tall * .965), (r * .25, tall), (r * .06, tall * 1.05), (r * .01, tall * 1.07)], 24, material, crease=80)
        turned_shaft((0, 0), [(r * .90, tall * .80), (r * .80, tall * .88), (r * .54, tall * .945), (r * .02, tall * .975)], 20, 'gun_chrome', crease=80)
        for k in range(8):                                                    # the plate round the heater, open between its ribs
            a = 2 * math.pi * k / 8
            tube([(r * .62 * math.cos(a), r * .62 * math.sin(a), tall * v) for v in (.30, .74)], r * .06, 'gun_plate', 5)
        for v in (.30, .52, .74):
            a = np.linspace(0, 2 * math.pi, 20, endpoint=False)
            tube(np.c_[r * .62 * np.cos(a), r * .62 * np.sin(a), np.full(20, tall * v)], r * .05, 'gun_plate', 5, closed=True)
        a = np.linspace(0, 2 * math.pi * 9, 90)
        tube(np.c_[r * .26 * np.cos(a), r * .26 * np.sin(a), tall * np.linspace(.32, .72, 90)], r * .045, 'valve_glow', 5)
        turned_shaft((0, 0), [(r * .10, tall * .28), (r * .10, tall * .76)], 8, 'valve_glow')


def show_picture(material, file):
    """Puts one of our pictures on a surface, for the renders only: in the game the film does that."""
    made = bpy.data.materials[material]
    made.use_nodes = True
    node = made.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = bpy.data.images.load(os.path.join(OUT, file))
    surface = made.node_tree.nodes['Principled BSDF']
    made.node_tree.links.new(node.outputs[0], surface.inputs['Base Color'])
    made.node_tree.links.new(node.outputs[1], surface.inputs['Alpha'])


def hoop(rings, material, crease=35):
    """Joins rings that run round an opening: up its outside, over and down its inside. Each runs counter-clockwise seen from the front."""
    rings = np.asarray(rings, float)
    n, m = rings.shape[:2]
    put(rings.reshape(-1, 3), [(i * m + k, i * m + (k + 1) % m, (i + 1) * m + (k + 1) % m, (i + 1) * m + k) for i in range(n - 1) for k in range(m)], material, crease=crease)
