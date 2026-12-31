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
from .nif import P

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
    twists: float = 0.                    # and turn about itself. 0: half as much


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


# What part of a body a bone is, in the game's own count. Parts that lie side by side do not push each other away when the animal goes limp.
# The game knows no second neck and no third pair of legs: they count as something that dangles, as a ponytail does.
PARTS = {'Pelvis': 2, 'Spine': 2, 'Spine1': 3, 'Spine2': 4, 'Head': 1, 'L UpperArm': 5, 'L Forearm': 6, 'L Hand': 7, 'L Thigh': 8, 'L Calf': 9, 'L Shank': 10, 'L Foot': 10,
         'R UpperArm': 11, 'R Forearm': 12, 'R Hand': 13, 'R Thigh': 14, 'R Calf': 15, 'R Shank': 16, 'R Foot': 16}
TAIL, DANGLES = 17, 21


def part(name):
    short = name.removeprefix('Bip01 ')
    return TAIL if short.startswith('Tail') else PARTS.get(short, DANGLES)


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
    for layer in (b.havok_col_filter, b.havok_col_filter_copy): layer.layer, layer.flags_and_part_number = 8, part(bone.name)      # biped
    b.collision_response, b.process_contact_callback_delay = 1, 0xffff
    vector(b.translation, bone.at, HAVOK)
    b.rotation.w = 1.
    length = np.linalg.norm(along) * HAVOK
    for axis in ('m_11', 'm_22', 'm_33'): setattr(b.inertia, axis, float(mass * max(1., length ** 2 / 6)))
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
    twists, aside = bone.twists or bone.loose / 2, min(bone.loose, 1.5)
    r.cone_max_angle, r.plane_min_angle, r.plane_max_angle = bone.loose, -aside, aside
    r.twist_min_angle, r.twist_max_angle, r.max_friction = -twists, twists, 20.
    child.num_constraints = 1
    child.constraints.update_size()
    child.constraints[0] = tie


LOOKS, ROOM_LEFT = 25, .12                # moments of each movement that are looked at; radians a joint may go beyond them


def limber(bones, motions):
    """The same bones, with joints that allow every pose of the movements. A joint that is bent farther than it may be when the animal
    dies is thrown back by force, and the skin tears."""
    named, most = {b.name: b for b in bones}, {b.name: (0., 0.) for b in bones if b.to}
    still = np.array((1., 0, 0, 0))
    for motion in motions:
        for t in np.linspace(0, motion.seconds, LOOKS):
            pose = {name: np.array(turn, float) / np.linalg.norm(turn) for name, (turn, *_) in motion.pose(t).items()}
            for name in most:
                bone, turn = named[name], pose.get(name, still)
                above = bone.parent
                while above and not named[above].to: turn, above = after(pose.get(above, still), turn), named[above].parent
                along = np.subtract(bone.to, bone.at)
                along = along / np.linalg.norm(along)
                w, v = turn[0], turn[1:]
                swung = along + 2 * np.cross(v, np.cross(v, along) + w * along)
                swing, twist = np.arccos(np.clip(swung @ along, -1, 1)), 2 * np.arctan2(abs(v @ along), abs(w))
                most[name] = max(most[name][0], swing), max(most[name][1], twist)
    return [replace(b, loose=min(3., max(b.loose, most[b.name][0] + ROOM_LEFT)), twists=min(3., max(b.loose / 2, most[b.name][1] + ROOM_LEFT))) if b.to else b for b in bones]


def after(a, b):
    """One turn (w x y z) after another."""
    return np.array((a[0] * b[0] - a[1:] @ b[1:], *(a[0] * b[1:] + b[0] * a[1:] + np.cross(a[1:], b[1:]))))


def bone_nodes(bones):
    """The bones as nodes, each hung on its parent."""
    made, places = {}, {None: (0, 0, 0)}
    for b in bones:
        made[b.name] = node(N.NiNode, b.name, np.subtract(b.at, places[b.parent]))
        places[b.name] = b.at
        if b.parent: made[b.parent].add_child(made[b.name])
    return made


def skeleton(bones, middle, size, mass=5.):
    """``middle`` and ``size``: the box in which the animal moves about, from its middle to each side. ``mass``: of each bone."""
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
    for b in solid: bodies[b.name] = body(nodes[b.name], b, mass)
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


# Which movement wins when two want the same bone, as in the animals of the game. A special one must beat standing still.
RANKS = {'Idle': 20, 'Aim': 25, 'Attack': 55, 'Equip': 55, 'Unequip': 55, 'Special': 70}
GOING = 30                                # walks, runs, turns
NOTHING = -1                              # a word or a block that is not there


def rank(group): return next((much for word, much in RANKS.items() if group.startswith(word)), GOING)


def movement(motion, bones, act=''):
    """One .kf file. ``act``: the name of a movement that is asked for by name. The game tells such movements apart by it."""
    times = np.linspace(0, motion.seconds, max(2, round(motion.seconds * FRAMES) + 1))
    poses, rest = [motion.pose(t) for t in times], rests(bones)
    still = (1, 0, 0, 0), (0, 0, 0)
    file, rows = nif.File(), []
    words = [(0., 'start'), *sorted(motion.marks.items()), (motion.seconds, 'end')]
    # The root says only what it does: turning, or going somewhere, or nothing. The game reads the speed of a walk from it.
    ends, turns = [0., motion.seconds], np.array([still[0], about((0, 0, 1), motion.turn)])
    rows.append((ACCUMULATES, keys(ends, turns if motion.turn else [], [np.zeros(3), np.multiply(motion.speed, motion.seconds)] if any(motion.speed) else [])))
    for bone in bones:
        if not any(bone.name in pose for pose in poses): continue
        turns, shifts = zip(*(pose.get(bone.name, still) for pose in poses))
        rows.append((bone.name, keys(times, unbroken(turns), np.add(rest[bone.name], shifts))))

    # Blocks: the movement, its words, and for every bone where it begins and its way.
    name, kind = file.text(f'{motion.group}_{act}' if act else motion.group), file.text('NiTransformController')
    told = b''.join(P('<iiBiiiii', 2 + 2 * n, NOTHING, rank(motion.group), file.text(bone), NOTHING, kind, NOTHING, NOTHING) for n, (bone, _) in enumerate(rows))
    told = P('<iII', name, len(rows), 1) + told + P('<fiIfffii', 1., 1, 0 if motion.loops else 2, 1., 0., motion.seconds, NOTHING, file.text(ACCUMULATES))
    file.add('NiControllerSequence', told + P('<H', 0))
    file.add('NiTextKeyExtraData', P('<iI', NOTHING, len(words)) + b''.join(P('<fi', at, file.text(word)) for at, word in words))
    for n, (_, (start, way)) in enumerate(rows):
        file.add('NiTransformInterpolator', start + P('<fi', 1., 3 + 2 * n)), file.add('NiTransformData', way)
    return file.bytes()


def keys(times, turns, places):
    """Where a bone begins, and all it does: its turns and places at the given times, as the file wants them."""
    table = lambda rows: P('<I', len(rows)) + (P('<I', 1) + np.column_stack([times, rows]).astype('<f4').tobytes() if len(rows) else b'')
    start = np.r_[places[0] if len(places) else np.zeros(3), turns[0] if len(turns) else (1, 0, 0, 0)]
    return start.astype('<f4').tobytes(), table(turns) + table(places) + P('<I', 0)


def rests(bones):
    """Where each bone sits on its parent."""
    places = {b.name: b.at for b in bones}
    return {b.name: np.subtract(b.at, places.get(b.parent, (0, 0, 0))) for b in bones}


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
