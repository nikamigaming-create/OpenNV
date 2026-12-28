"""The Elder's hood: one long shawl of coarse wool, drawn up over the head and closed over the breast with a bone pin.

    blender -b -t 3 -P elder_hood.py -- look    pictures of it on the Elder in out/
    blender -b -t 3 -P elder_hood.py -- write   the file for the game and its source

The shawl is laid over the head as a smooth sheet first and then falls into its folds as cloth.
Metres, Z up, people face +Y and their right hand is at +X.
"""
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tailor import *
from mathutils import Vector
from stage import Person, clear, shoot, studio

ROOT = 'D:/code/OpenNV'
HERE = os.path.dirname(os.path.abspath(__file__))
FALLEN = HERE + '/work/hood_fallen.pkl'
ACROSS, ALONG = 97, 61           # points along the opening, and from the opening to the hem at the back
WIDE, LONG = 1.30, .92            # the sheet as it was woven
LOOSE = .012                     # how much more cloth there is than the way it has to go
ROUND = [0, .14, .27, .39, .5]    # places along the right half of the opening: breast, throat, cheek, temple, crown
SHEET = {                         # from the opening to the hem, for each of those places
    0: [(.016, .232, 1.360), (.034, .234, 1.348), (.054, .236, 1.335), (.078, .234, 1.318), (.102, .230, 1.298)],
    1: [(.104, .176, 1.500), (.140, .160, 1.485), (.180, .135, 1.470), (.222, .108, 1.440), (.266, .094, 1.385)],
    2: [(.126, .150, 1.640), (.152, .070, 1.640), (.172, .000, 1.600), (.236, -.030, 1.560), (.298, -.040, 1.505)],
    3: [(.098, .160, 1.730), (.110, .122, 1.850), (.092, .020, 1.915), (.112, -.110, 1.810), (.176, -.165, 1.610), (.236, -.185, 1.400)],
    4: [(.000, .184, 1.742), (.000, .166, 1.855), (.000, .075, 1.985), (.000, -.110, 1.935), (.000, -.215, 1.680), (.000, -.210, 1.350)],
}


def laid():
    """The sheet as somebody would lay it over the head: rows from the opening to the hem, columns round the opening."""
    along = np.linspace(0, 1, ALONG)
    lines = [spline(SHEET[k], ALONG)[0] for k in range(5)]
    places = ROUND + [1 - r for r in ROUND[-2::-1]]
    lines += [line * [-1, 1, 1] for line in lines[-2::-1]]
    around = np.linspace(0, 1, ACROSS)
    sheet = np.stack([curve(np.c_[places, [line[j] for line in lines]], around) for j in range(len(along))])
    # The right side lies over the left on the breast.
    over = smooth(.12, 0, around)
    sheet[:, :, 1] += .010 * over
    return sheet


def solid(name, points, faces):
    made = bpy.data.meshes.new(name)
    made.from_pydata(points.tolist(), [], [list(map(int, f)) for f in faces])
    thing = bpy.data.objects.new(name, made)
    bpy.context.collection.objects.link(thing)
    return thing


def fallen():
    """The sheet after it has fallen into folds over the Elder's head, shoulders and cape."""
    if os.path.exists(FALLEN):
        with open(FALLEN, 'rb') as file: return pickle.load(file)
    bpy.ops.import_scene.gltf(filepath=ROOT + '/runtime/assets/classic/people/elder.glb')
    under = [thing for thing in bpy.data.objects if thing.type == 'MESH' and thing.name == 'elder_cape']
    # Head and neck as one smooth lump, broad enough for any head that is put on her and high enough for the cloth to stand up over it.
    for at, size in (((0, -.004, 1.735), (.126, .150, .186)), ((0, -.030, 1.56), (.075, .080, .14))):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, location=at, scale=size)
        under.append(bpy.context.object)
    for thing in under:
        for old in list(thing.modifiers): thing.modifiers.remove(old)
        thing.modifiers.new('stops', 'COLLISION')
        thing.collision.thickness_outer = .006
        thing.collision.cloth_friction = 8
    P = laid()
    i = np.arange(ACROSS * ALONG).reshape(ALONG, ACROSS)
    quads = np.c_[i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()]
    sheet = solid('shawl', P.reshape(-1, 3), quads)
    # The opening keeps its shape by its thick hem, and the pin holds the breast.
    held = sheet.vertex_groups.new(name='held')
    around = np.linspace(0, 1, ACROSS)
    for column in range(ACROSS):
        held.add([int(i[0, column])], .75 if .2 < around[column] < .8 else .95, 'REPLACE')
        held.add([int(i[1, column])], .35, 'REPLACE')
        if around[column] < .03 or around[column] > .97: held.add([int(v) for v in i[:6, column]], 1, 'REPLACE')
    falls = sheet.modifiers.new('falls', 'CLOTH')
    cloth = falls.settings
    cloth.quality, cloth.mass, cloth.air_damping = 8, .9, 4
    cloth.tension_stiffness = cloth.compression_stiffness = 30
    cloth.shear_stiffness, cloth.bending_stiffness = 25, 40
    cloth.shrink_min = cloth.shrink_max = -LOOSE
    cloth.vertex_group_mass, cloth.pin_stiffness = 'held', 6
    falls.collision_settings.distance_min = .004
    falls.collision_settings.collision_quality = 3
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 50
    falls.point_cache.frame_end = 50
    for frame in range(1, 51):
        scene.frame_set(frame)
        if frame % 10 == 0: print('falls', frame, flush=True)
    seen = sheet.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    out = np.empty(len(seen.vertices) * 3)
    seen.vertices.foreach_get('co', out)
    out = out.reshape(ALONG, ACROSS, 3)
    clear()
    os.makedirs(os.path.dirname(FALLEN), exist_ok=True)
    with open(FALLEN, 'wb') as file: pickle.dump(out, file)
    return out


def finer(P, times=2):
    """The same sheet with more points, on a smooth line through the old ones."""
    for axis in (0, 1):
        P = np.moveaxis(P, axis, 0)
        old = np.arange(len(P))
        new = np.linspace(0, len(P) - 1, (len(P) - 1) * times + 1)
        P = np.moveaxis(curve(np.c_[old, P.reshape(len(P), -1)], new).reshape(len(new), *P.shape[1:]), 0, axis)
    return P


# ------------------------------------------------------------------------------------------------ the felt
def felt(c):
    """Coarse wool, fulled until no thread can be told from the next: short fibres that lie every way, most of them along the cloth, and small creases that wander."""
    fibres = sum(noise(c.shape, .0022 / c.px, 20 + k, way, 7) * share for k, (way, share) in enumerate(((4, .6), (-14, .5), (23, .4), (71, .25), (-58, .25))))
    creases = 1 - np.abs(noise(c.shape, .0095 / c.px, 31, 3, 5)).clip(0, 1)
    return fibres, creases ** 3 * (noise(c.shape, .09 / c.px, 32) > -.6)


def wool_chart():
    c = Chart(LONG, WIDE, WIDE / 2020, 1)
    fibres, creases = felt(c)
    fluff = noise(c.shape, 2.4, 13, 35, 3)
    worn = fbm(c.shape, .09 / c.px, 14, 5)
    dust = fbm(c.shape, .24 / c.px, 15, 4)
    folds = noise(c.shape, .030 / c.px, 16, 0, 5)
    c.height += .00055 * fibres - .0011 * creases + .0022 * folds + .00012 * fluff
    tone = np.broadcast_to(srgb('917d5e'), c.colour.shape) * np.clip(.92 + .07 * fibres + .12 * worn, .3, 1.4)[..., None]
    tone = mix(tone, tone * .45, np.clip(creases * .8, 0, 1))
    tone = mix(tone, np.broadcast_to(srgb('4c3b29'), tone.shape), np.clip(.14 + .16 * dust, 0, .5))
    # Hands have taken hold of the rim for a lifetime.
    tone = mix(tone, np.broadcast_to(srgb('3a2c1e'), tone.shape), .45 * smooth(.035, .0, c.y))
    c.colour[:] = np.clip(tone * (1 + .06 * fluff)[..., None], .004, .8)
    c.rough[:] = .95
    return c


def lining_chart():
    """The inside, black with the smoke of a lifetime."""
    c = Chart(.10, .10, .10 / 200, 50)
    c.colour[:] = np.broadcast_to(srgb('0e0b08'), c.colour.shape) * np.clip(1 + .2 * noise(c.shape, 5, 51), .5, 1.5)[..., None]
    c.rough[:] = 1
    return c


def bone_chart():
    c = Chart(.02, .30, .30 / 1000, 40)
    grain = noise(c.shape, .0012 / c.px, 41, 0, 12)
    old = fbm(c.shape, .012 / c.px, 42, 4)
    c.height += .0002 * grain
    c.colour[:] = mix(np.broadcast_to(srgb('c9b793'), c.colour.shape), np.broadcast_to(srgb('6d5236'), c.colour.shape), np.clip(.25 + .2 * old + .12 * grain, 0, .9))
    c.rough[:] = .5
    return c


def pictures():
    a = Atlas(2048)
    wool, bone, lining = wool_chart(), bone_chart(), lining_chart()
    a.put(wool, gap=3)
    a.put(bone, gap=3)
    a.put(lining, gap=3)
    return a, {'wool': wool, 'bone': bone, 'lining': lining}


# ------------------------------------------------------------------------------------------------ on the body
def follows(p):
    """The hood goes with the head, the shawl with the breast and the shoulders, and the throat lies between."""
    x, y, z = p.T
    head = smooth(1.47, 1.62, z)
    neck = (1 - head) * smooth(1.42, 1.53, z) * .7
    rest = 1 - head - neck
    out = {'Bip01 Head': head, 'Bip01 Neck1': neck}
    side = smooth(.10, .24, np.abs(x)) * .75
    arm = smooth(.22, .33, np.abs(x)) * .5
    out['Bip01 Spine2'] = rest * (1 - side)
    for S, mine in (('R', x > 0), ('L', x <= 0)):
        out[f'Bip01 {S} Clavicle'] = rest * side * (1 - arm) * mine
        out[f'Bip01 {S}UpArmTwistBone'] = rest * side * arm * mine
    return out


def breast(p): return {'Bip01 Spine2': 1.}


def hood():
    P = finer(fallen())
    atlas, charts = kept('hood', pictures, wool_chart, felt, bone_chart, lining_chart)
    shawl = Piece('hood', 'wool')
    shawl.sheet(P, atlas, charts['wool'], follows, rolled=('top', 'bottom', 'left', 'right'), thick=.009)
    # The rim is a hand's thumb wide. Behind it the lining begins, a little inside the wool.
    inside = P[5:] - grid_normals(P)[5:] * .0085
    shawl.sheet(inside, atlas, charts['lining'], follows, flip=True)
    pin = Piece('hood_pin', 'wool')
    at = (P[8, 4] + P[8, -5]) / 2 + [0, .014, 0]
    pin.turned(at + [-.052, .001, .016], at + [.060, .002, -.018], [(0, .0008), (.04, .0022), (.5, .0034), (.86, .0044), (.91, .0074), (.96, .0070), (1, .001)], atlas, charts['bone'], breast, 12)
    return [shawl, pin], atlas


def look(pieces, atlas):
    studio((900, 1100), samples=48)
    bpy.context.scene.world.node_tree.nodes['Background'].inputs[1].default_value = .35
    who = Person('elder')
    # The importer has to run before our own materials are made.
    others = dress()
    wool = {'wool': surface('elder_hood', atlas)}
    for n, pose in enumerate((None, 'sit')):
        offset = (n * 3, 0, 0)
        _, world = who.show(pose, offset=offset)
        for piece in pieces: wear(piece, who, world, wool, offset)
        for piece in others: wear(piece, who, world, piece.materials, offset)
        head = (world['Bip01 Head'] @ np.array([0, 0, 0, 1]))[:3] * .0142875 + offset
        up = Vector(head) + Vector((0, 0, .06))
        shots = {'front': (0, 1.5, .02), 'side': (1.3, .7, .1), 'back': (.6, -1.4, .4)}
        for name, way in shots.items(): shoot(f'{HERE}/out/hood_{pose or "stand"}_{name}.png', up - Vector((0, 0, .08)), up + Vector(way), 70, (700, 800))


def dress():
    """The rest of what the Elder wears, read back from the finished file."""
    bpy.ops.import_scene.gltf(filepath=ROOT + '/runtime/assets/classic/people/elder.glb')
    out = []
    for thing in [t for t in bpy.context.selected_objects if t.type == 'MESH' and t.name.split('.')[0] in ('elder_dress', 'elder_cape', 'elder_beads')]:
        p = Piece(thing.name, thing.name)
        mesh = thing.data
        v = np.array([w.co[:] for w in mesh.vertices])
        uv = np.zeros((len(v), 2))
        for loop in mesh.loops: uv[loop.vertex_index] = mesh.uv_layers[0].data[loop.index].uv
        w = {g.name: np.zeros(len(v)) for g in thing.vertex_groups}
        for vertex in mesh.vertices:
            for g in vertex.groups: w[thing.vertex_groups[g.group].name][vertex.index] = g.weight
        p.add(v, [tuple(q.vertices) for q in mesh.polygons], uv, w)
        p.materials = {p.skin: mesh.materials[0]}
        out.append(p)
    for thing in list(bpy.context.selected_objects): thing.hide_render = True
    return out


if __name__ == '__main__':
    clear()
    pieces, atlas = hood()
    if 'write' in sys.argv:
        clear()
        for piece in pieces: piece.name = 'elder_' + piece.name
        save(pieces, {'wool': surface('elder_hood', atlas)}, ROOT + '/runtime/assets/classic/people/elder_hood.glb', ROOT + '/art/classic/people/elder_hood.blend')
    else: look(pieces, atlas)
