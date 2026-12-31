"""The Elder's blanket: one rough plain cloth over her lap and knees that hangs to her shins. It falls on her as she sits.

    blender -b -t 4 -P lap_blanket.py [-- look]

Metres, Z up. It lies as it does on the chair of film_bone_chair, whose front is at -Y.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import clear
from props_base import *
from kit import *
from surfaces import *

NAME = 'film_lap_blanket'
FALLEN = os.path.join(HERE, 'work', 'blanket.npz')
WIDE, LONG, GAP = .92, 1.06, .020        # how big it was woven, and how close its points lie
LAPS_FROM, TUCKED, LAST = -.16, .30, 100   # its upper edge lies against her belly and is tucked in there, so far to each side


def wool():
    """Undyed wool, grey with age: short fibres, no pattern, a few worn places."""
    def build(t):
        fibre_ = t.noise(520, 3, .65, t.stretch(t.rest, (.35, 1, 1)))
        lump, big = t.noise(70, 4, .6), t.noise(6, 5)
        c = t.mix(srgb('7a715c'), srgb('665e4c'), t.step(big, .30, .74))
        c = t.mix(c, srgb('453d31'), t.step(lump, .58, .80) * .22)
        t.done(t.times(c, .74 + fibre_ * .5), .95, 0., fibre_ * .0007 + lump * .0016)
    return surface('blanket_wool', build)


def lap(p):
    """Her lap in its skirt, and her shins below it, as one smooth solid a little larger than they are."""
    d = block(p, (0, -.25, .37), (.35, .22, .37), .09)
    for x in (-.24, 0, .24): d = blend(d, limb(p, (x, -.42, .630), (x, -.585, .500), .105, .105), .06)
    return d


def fallen():
    """Points of the blanket at rest and after it has fallen over her lap."""
    v, q = field_quads(lap, (-.5, -.85, -.1), (.5, .1, .85), .014)
    knees = bpy.data.meshes.new('lap')
    knees.from_pydata(v.tolist(), [], q.tolist())
    bpy.context.collection.objects.link(bpy.data.objects.new('lap', knees))
    bpy.ops.mesh.primitive_plane_add(size=4)
    for thing in list(bpy.data.objects):
        thing.modifiers.new('stops', 'COLLISION')
        thing.collision.thickness_outer = .010
        thing.collision.cloth_friction = 40
    nx, ny = int(WIDE / GAP) + 1, int(LONG / GAP) + 1
    x, y = np.meshgrid(np.linspace(-WIDE / 2, WIDE / 2, nx), LAPS_FROM - np.linspace(0, LONG, ny))
    rest = np.stack([x.ravel(), y.ravel(), 0 * x.ravel()], 1).astype(np.float32)
    v = rest.copy()
    v[:, 2] = .775 + .012 * np.sin(rest[:, 0] * 21 + rest[:, 1] * 5)
    me = bpy.data.meshes.new('blanket')
    me.from_pydata(v.tolist(), [], grid_faces(ny, nx).tolist())
    o = bpy.data.objects.new('blanket', me)
    bpy.context.collection.objects.link(o)
    tucked = o.vertex_groups.new(name='tucked')
    tucked.add(np.nonzero((rest[:, 1] > LAPS_FROM - GAP / 2) & (np.abs(rest[:, 0]) < TUCKED))[0].tolist(), 1, 'REPLACE')
    m = o.modifiers.new('falls', 'CLOTH')
    s, c = m.settings, m.collision_settings
    s.quality, s.mass, s.air_damping, s.bending_model = 8, .5, 3, 'ANGULAR'
    s.tension_stiffness = s.compression_stiffness = 40
    s.shear_stiffness, s.bending_stiffness = 15, 60
    s.vertex_group_mass, s.pin_stiffness = 'tucked', 1
    c.distance_min, c.collision_quality, c.use_self_collision, c.self_distance_min = .006, 4, True, .010
    m.point_cache.frame_end = LAST
    for frame in range(1, LAST + 1):
        bpy.context.scene.frame_set(frame)
        if frame % 20 == 0: print('falls', frame, flush=True)
    hung = arrays(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())[0]
    clear()
    np.savez(FALLEN, rest=rest, hung=hung, shape=(ny, nx))


def finer(p):
    """The same cloth without its smallest wrinkles, which wool as thick as this does not make, and with twice as many points along either side."""
    for _ in range(3):
        for axis in (0, 1):
            p = np.moveaxis(p, axis, 0)
            p = np.concatenate([p[:1], (p[:-2] + 2 * p[1:-1] + p[2:]) / 4, p[-1:]])
            p = np.moveaxis(p, 0, axis)
    for axis in (0, 1):
        p = np.moveaxis(p, axis, 0)
        between = (p[:-1] + p[1:]) / 2
        between[1:-1] = (9 * (p[1:-2] + p[2:-1]) - p[:-3] - p[3:]) / 16
        both = np.empty((2 * len(p) - 1, *p.shape[1:]))
        both[::2], both[1::2] = p, between
        p = np.moveaxis(both, 0, axis)
    return p


def blanket():
    d = np.load(FALLEN)
    ny, nx = d['shape']
    v, rest = finer(d['hung'].reshape(ny, nx, 3)), finer(d['rest'].reshape(ny, nx, 3))
    ny, nx = v.shape[:2]
    v, rest = v.reshape(-1, 3).astype(np.float32), rest.reshape(-1, 3).astype(np.float32)
    quads = grid_faces(ny, nx)
    if np.cross(v[quads[:, 2]] - v[quads[:, 0]], v[quads[:, 3]] - v[quads[:, 1]])[:, 2].sum() < 0: quads = quads[:, ::-1]
    i = np.arange(ny * nx).reshape(ny, nx)
    rim = np.r_[i[0], i[1:, -1], i[-1, -2::-1], i[-2:0:-1, 0], i[0, 0]]
    # A thick rolled hem goes all the way round it.
    return [Part(v, quads, wool(), rest), tube(v[rim], .0065, 7, wool())]


VIEWS = {'front': ((0, -.35, .4), (.3, -2.6, 1.1), 50, (1100, 900))}
LIGHTS = [('AREA', (-2.0, -2.0, 2.4), (0, -.3, .5), 160, (1, .9, .78), .5), ('AREA', (2.2, -1, 1.6), (0, -.3, .5), 30, (.7, .8, 1), 1)]
if not ARGS or ARGS[0] != 'look':
    clear()
    if 'again' in ARGS or not os.path.exists(FALLEN): fallen()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    made = together(NAME, blanket())
    unwrap(made, 70, .003)
    bake(made, 'lap_blanket', 2048, small={'orm': 1024}, two_sided=True)
    made.data.polygons.foreach_set('use_smooth', [True] * len(made.data.polygons))
    export(NAME, [made], 86)
look(NAME, VIEWS, LIGHTS, samples=40)
