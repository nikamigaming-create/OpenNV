"""Writes an animal of ours the way New Vegas wants one: a skeleton, a skin that hangs on it, and one file for every movement.

Units are the game's (70 to a metre). The animal looks along +Y and stands on z = 0. At rest no bone is turned, so a
movement only has to say how far each bone turns away from the pose it was modelled in.
"""
import io
import time
from dataclasses import dataclass, field, replace

import numpy as np

time.clock = time.perf_counter            # PyFFI asks for the old name
from pyffi.formats.nif import NifFormat as N

from . import nif

HAVOK = 1 / 6.9991                        # the physics counts in these
FRAMES = 30                               # samples of a movement in a second
ACCUMULATES, STILL = 'Bip01', 'Bip01 NonAccum'      # the game moves the animal by the first and draws it from the second


@dataclass
class Bone:
    name: str
    parent: str | None
    at: tuple                             # where it begins, seen from the ground under the animal
    to: tuple | None = None               # where it ends, for the bones that something can hit
    thick: float = 0.                     # radius of what can be hit
    loose: float = .5                     # radians it may swing when the animal is dead


@dataclass
class Skin:
    """One mesh. ``weights``: a row for each point, a column for each name in ``bones``."""
    name: str
    points: np.ndarray
    normals: np.ndarray
    places: np.ndarray
    triangles: np.ndarray
    bones: list
    weights: np.ndarray
    picture: str
    relief: str
    shine: float = .3
    gloss: float = 20.
    cut: int = 0                          # above 0: what is more transparent than this is not drawn (feathers)
    two_sided: bool = False
    veil: bool = False                    # light goes through it, as much as the fourth channel of its picture says
    light: str = ''                       # a picture of what shines by itself
    slopes: tuple = ()                    # for each point the two ways along its picture, when they are known already


@dataclass
class Motion:
    """``pose(t)`` gives, for a time in seconds, {bone: (quaternion w x y z, (x, y, z) added to its place)}."""
    group: str                            # what the game calls it: Idle, Forward, AttackLeft...
    seconds: float
    pose: callable
    speed: tuple = (0., 0., 0.)           # units in a second that the animal travels
    turn: float = 0.                      # degrees it turns while it lasts
    loops: bool = True
    marks: dict = field(default_factory=dict)      # time: word, such as 'Hit' or 'Sound: ...'


def data():
    d = N.Data(version=0x14020007, user_version=11, user_version_2=34)
    d.header.endian_type = 1
    return d


def written(d):
    stream = io.BytesIO()
    d.write(stream)
    return stream.getvalue()


def node(kind, name, at=(0, 0, 0)):
    n = kind()
    n.name, n.flags, n.scale = name.encode(), 14, 1.
    n.rotation.set_identity()
    n.translation.x, n.translation.y, n.translation.z = map(float, at)
    return n


def controller(kind, target):
    c = kind()
    c.flags, c.frequency, c.phase = 0x4c, 1., 0.
    c.start_time, c.stop_time = 3.4028234663852886e38, -3.4028234663852886e38
    c.target = target
    return c


def vector(v, numbers, scale=1.):
    v.x, v.y, v.z = (float(n) * scale for n in numbers)


def body(n, bone, mass):
    """What bullets and the ground feel of a bone."""
    along = np.subtract(bone.to, bone.at)
    capsule = N.bhkCapsuleShape()
    capsule.material.material = 7         # skin
    capsule.radius = capsule.radius_1 = capsule.radius_2 = bone.thick * HAVOK
    inset = min(bone.thick, np.linalg.norm(along) * .45) * along / np.linalg.norm(along)
    vector(capsule.first_point, inset, HAVOK)
    vector(capsule.second_point, along - inset, HAVOK)
    b = N.bhkRigidBody()
    b.shape = capsule
    for layer in (b.havok_col_filter, b.havok_col_filter_copy): layer.layer = 8      # biped
    b.collision_response, b.process_contact_callback_delay = 1, 0xffff
    vector(b.translation, bone.at, HAVOK)
    b.rotation.w = 1.
    length = np.linalg.norm(along) * HAVOK
    for axis in ('m_11', 'm_22', 'm_33'): setattr(b.inertia, axis, float(max(.2, mass * length ** 2 / 6)))
    vector(b.center, along / 2, HAVOK)
    b.mass, b.linear_damping, b.angular_damping, b.friction, b.restitution = mass, .1, .05, .6, .2
    b.max_linear_velocity, b.max_angular_velocity, b.penetration_depth = 1068., 31.57, .15
    b.motion_system, b.deactivator_type, b.solver_deactivation, b.quality_type = 6, 2, 2, 2
    held = N.bhkBlendCollisionObject()
    held.target, held.flags, held.body = n, 0x29, b
    held.unknown_float_1 = held.unknown_float_2 = 1.
    n.collision_object = held
    blend = controller(N.bhkBlendController, n)
    n.controller.next_controller = blend
    return b


def joint(child, parent, bone, above):
    """Ties two bodies together where the bone begins, so that a dead animal falls like one."""
    tie = N.bhkRagdollConstraint()
    tie.num_entities = 2
    tie.entities.update_size()
    tie.entities[0], tie.entities[1], tie.priority = child, parent, 1
    along = np.subtract(bone.to, bone.at)
    along = along / np.linalg.norm(along)
    beside = np.cross(along, (1., 0, 0) if abs(along[0]) < .9 else (0, 1., 0))
    beside /= np.linalg.norm(beside)
    r = tie.ragdoll
    vector(r.pivot_b, np.subtract(bone.at, above.at), HAVOK)
    for end in 'ab':
        vector(getattr(r, f'twist_{end}'), along)
        vector(getattr(r, f'plane_{end}'), beside)
        vector(getattr(r, f'motor_{end}'), np.cross(along, beside))
    r.cone_max_angle, r.plane_min_angle, r.plane_max_angle = bone.loose, -bone.loose, bone.loose
    r.twist_min_angle, r.twist_max_angle, r.max_friction = -bone.loose / 2, bone.loose / 2, 20.
    child.num_constraints = 1
    child.constraints.update_size()
    child.constraints[0] = tie


def bone_nodes(bones):
    """The bones as nodes, each hung on its parent."""
    made, places = {}, {None: (0, 0, 0)}
    for b in bones:
        made[b.name] = node(N.NiNode, b.name, np.subtract(b.at, places[b.parent]))
        places[b.name] = b.at
        if b.parent: made[b.parent].add_child(made[b.name])
    return made


def skeleton(bones, middle, size, mass=60.):
    """``middle`` and ``size``: the box in which the animal moves about, from its middle to each side."""
    d, root = data(), node(N.BSFadeNode, 'Scene Root')
    d.roots = [root]
    bound = N.BSBound()
    bound.name = b'BBX'
    vector(bound.center, middle)
    vector(bound.dimensions, size)
    marks = N.BSXFlags()
    marks.name, marks.integer_data = b'BSX', 198
    root.add_extra_data(bound)
    root.add_extra_data(marks)
    nodes = bone_nodes(bones)
    root.add_child(nodes[bones[0].name])
    solid = [b for b in bones if b.to]
    named, bodies = {b.name: b for b in bones}, {}
    for b in bones: nodes[b.name].controller = controller(N.NiTransformController, nodes[b.name])
    for b in solid: bodies[b.name] = body(nodes[b.name], b, mass / len(solid))
    for b in solid:
        above = b.parent
        while above and above not in bodies: above = named[above].parent
        if above: joint(bodies[b.name], bodies[above], b, named[above])
    return written(d)


def skin(bones, meshes):
    """The model that the skeleton moves."""
    d, root = data(), node(N.NiNode, 'Scene Root')
    d.roots = [root]
    nodes = bone_nodes(bones)
    root.add_child(nodes[bones[0].name])
    for m in (part for whole in meshes for part in parted(whole)):
        shape = node(N.NiTriShape, m.name)
        root.add_child(shape)
        shape.data = N.NiTriShapeData()
        fill(shape.data, m)
        dress(shape, m)
        hang(shape, m, root, nodes)
    return written(d)


MOST = 60000                              # triangles in one shape: the game counts them in 16 bits


def parted(m):
    """A large skin as several, cut across from nose to tail. Points on a cut keep the slopes of the whole skin, so no seam shows."""
    if len(m.triangles) <= MOST: return [m]
    m = replace(m, slopes=slopes(m))
    order = np.argsort(m.points[m.triangles[:, 0], 1], kind='stable')
    parts = []
    for n, rows in enumerate(np.array_split(m.triangles[order], -(-len(order) // MOST))):
        kept, back = np.unique(rows, return_inverse=True)
        parts.append(replace(m, name=f'{m.name}{n}', points=m.points[kept], normals=m.normals[kept], places=m.places[kept], weights=m.weights[kept], triangles=back.reshape(-1, 3), slopes=tuple(s[kept] for s in m.slopes)))
    return parts


def slopes(m): return nif.tangents(nif.Mesh(None, np.asarray(m.points, 'f4'), np.asarray(m.normals, 'f4'), m.places, None, m.triangles))


def fill(s, m):
    s.num_vertices, s.has_vertices, s.has_normals = len(m.points), True, True
    s.num_uv_sets = 1
    s.vertices.update_size(), s.normals.update_size(), s.uv_sets.update_size()
    for n in range(len(m.points)):
        vector(s.vertices[n], m.points[n])
        vector(s.normals[n], m.normals[n])
        s.uv_sets[0][n].u, s.uv_sets[0][n].v = map(float, m.places[n])
    s.set_triangles([tuple(map(int, t)) for t in m.triangles])
    s.update_center_radius()


def dress(shape, m):
    """Pictures, shine and holes."""
    pictures = N.BSShaderTextureSet()
    pictures.num_textures = 6
    pictures.textures.update_size()
    pictures.textures[0], pictures.textures[1] = m.picture.encode(), m.relief.encode()
    pictures.textures[2] = m.light.encode()
    look = N.BSShaderPPLightingProperty()
    look.smooth, look.shader_type, look.texture_set, look.texture_clamp_mode = True, 1, pictures, 3
    look.environment_map_scale, look.shader_flags_2.sf_2_z_buffer_write = 1., 1
    flags = look.shader_flags
    flags.sf_specular = flags.sf_skinned = flags.sf_shadow_map = flags.sf_shadow_frustum = flags.sf_z_buffer_test = flags.sf_remappable_textures = 1
    stuff = N.NiMaterialProperty()
    for channel in ('r', 'g', 'b'): setattr(stuff.specular_color, channel, m.shine)
    stuff.glossiness, stuff.alpha, stuff.emit_multi = m.gloss, 1., 1.
    if m.light: stuff.emissive_color.r = stuff.emissive_color.g = stuff.emissive_color.b = 1.
    for p in (look, stuff): shape.add_property(p)
    if m.cut:
        holes = N.NiAlphaProperty()
        holes.flags, holes.threshold = 4844, m.cut
        shape.add_property(holes)
    if m.veil:
        through = N.NiAlphaProperty()
        through.flags, through.threshold = 4845, 0
        shape.add_property(through)
    if m.two_sided:
        both = N.NiStencilProperty()
        both.flags = 19840
        shape.add_property(both)


def hang(shape, m, root, nodes):
    """Ties each point to the bones that move it, at most four."""
    weights = m.weights.copy()
    weakest = np.sort(weights, axis=1)[:, -4:-3] if weights.shape[1] > 4 else 0
    weights[weights < weakest] = 0
    weights /= weights.sum(1, keepdims=True)
    shape.skin_instance = s = N.BSDismemberSkinInstance()
    s.skeleton_root, s.data = root, N.NiSkinData()
    s.data.has_vertex_weights = 1
    s.data.skin_transform.rotation.set_identity()
    s.data.skin_transform.scale = 1.
    for column, name in enumerate(m.bones):
        held = np.nonzero(weights[:, column] > .001)[0]
        if len(held): shape.add_bone(nodes[name], {int(n): float(weights[n, column]) for n in held})
    shape.update_bind_position()
    shape.update_tangent_space(as_extra=False)
    aside, below = m.slopes or slopes(m)
    for kept, way in ((shape.data.tangents, below), (shape.data.bitangents, aside)):        # in the order the game wants
        for n, row in enumerate(way): vector(kept[n], row)
    shape.update_skin_partition(maxbonesperpartition=18, maxbonespervertex=4, stripify=False, padbones=False, verbose=0)
    shape.update_skin_center_radius()     # without a size for its bones the game does not know when the animal is in sight
    for part in s.partitions: part.part_flag.pf_editor_visible = part.part_flag.pf_start_net_boneset = 1       # a part without the first of them is not drawn


def movement(motion, bones, act=''):
    """One .kf file. ``act``: the name of a movement that is asked for by name. The game tells such movements apart by it."""
    d, s = data(), N.NiControllerSequence()
    d.roots = [s]
    s.name, s.target_name, s.weight, s.frequency = (f'{motion.group}_{act}' if act else motion.group).encode(), ACCUMULATES.encode(), 1., 1.
    s.unknown_int_1 = 1
    s.start_time, s.stop_time, s.cycle_type = 0., motion.seconds, 0 if motion.loops else 2
    words = N.NiTextKeyExtraData()
    rows = sorted([(0., 'start'), *motion.marks.items(), (motion.seconds, 'end')], key=lambda r: r[0])
    words.num_text_keys = len(rows)
    words.text_keys.update_size()
    for key, (at, word) in zip(words.text_keys, rows): key.time, key.value = at, word.encode()
    s.text_keys = words

    times = np.linspace(0, motion.seconds, max(2, round(motion.seconds * FRAMES) + 1))
    poses = [motion.pose(t) for t in times]
    rest = rests(bones)
    moved = [b.name for b in bones if any(b.name in p for p in poses)]
    s.num_controlled_blocks = len(moved) + 1
    s.controlled_blocks.update_size()
    root = keys([0., motion.seconds], [(1, 0, 0, 0), about((0, 0, 1), motion.turn)], [np.zeros(3), np.multiply(motion.speed, motion.seconds)])
    # The root says only what it does: turning, or going somewhere, or nothing. The game reads the speed of a walk from it.
    if not motion.turn: root.data.num_rotation_keys = 0; root.data.quaternion_keys.update_size()
    if not any(motion.speed): root.data.translations.num_keys = 0; root.data.translations.keys.update_size()
    block(s.controlled_blocks[0], ACCUMULATES, root)
    for row, name in zip(list(s.controlled_blocks)[1:], moved):
        turns, shifts = zip(*(p.get(name, ((1, 0, 0, 0), (0, 0, 0))) for p in poses))
        block(row, name, keys(times, unbroken(turns), np.add(rest[name], shifts)))
    return written(d)


def rests(bones):
    """Where each bone sits on its parent."""
    places = {b.name: b.at for b in bones}
    return {b.name: np.subtract(b.at, places.get(b.parent, (0, 0, 0))) for b in bones}


def block(row, name, moves):
    row.node_name, row.controller_type, row.interpolator, row.priority = name.encode(), b'NiTransformController', moves, 30


def keys(times, turns, places):
    moves, t = N.NiTransformInterpolator(), N.NiTransformData()
    vector(moves.translation, places[0])
    for axis, value in zip('wxyz', turns[0]): setattr(moves.rotation, axis, float(value))
    moves.scale, moves.data = 1., t
    t.num_rotation_keys, t.rotation_type = len(times), 1
    t.quaternion_keys.update_size()
    t.translations.num_keys, t.translations.interpolation = len(times), 1
    t.translations.keys.update_size()
    for n, at in enumerate(times):
        turn, place = t.quaternion_keys[n], t.translations.keys[n]
        turn.time = place.time = float(at)
        for axis, value in zip('wxyz', turns[n]): setattr(turn.value, axis, float(value))
        vector(place.value, places[n])
    return moves


# ---- turning -------------------------------------------------------------------------------------------------------

def about(axis, degrees):
    """The quaternion of a turn about an axis."""
    half = np.radians(degrees) / 2
    axis = np.asarray(axis, float)
    return (np.cos(half), *(np.sin(half) * axis / np.linalg.norm(axis)))


def times(a, b):
    """First b, then a."""
    w, x, y, z = a
    p, q, r, s = b
    return (w*p - x*q - y*r - z*s, w*q + x*p + y*s - z*r, w*r - x*s + y*p + z*q, w*s + x*r - y*q + z*p)


def between(a, b):
    """The shortest turn that brings direction a onto direction b."""
    a, b = (np.asarray(v, float) / np.linalg.norm(v) for v in (a, b))
    q = np.array([1 + a @ b, *np.cross(a, b)])
    return tuple(q / np.linalg.norm(q))


def turned(q, v):
    w, u = q[0], np.asarray(q[1:])
    return np.asarray(v) + 2 * np.cross(u, np.cross(u, v) + w * np.asarray(v))


def unbroken(turns):
    """q and -q are the same turn. Neighbours must not jump from one to the other."""
    turns = np.array(turns, float)
    for n in range(1, len(turns)):
        if turns[n] @ turns[n - 1] < 0: turns[n] *= -1
    return turns
