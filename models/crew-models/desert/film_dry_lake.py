"""The dry lake that the hero of the first game walks away over: its flaking crust, dead shrubs, and the rock towers far behind.

    blender -b -P film_dry_lake.py [-- look [name,...]]

The crust is only a square that lends its surface to the ground of the film. Shrubs stand on the ground at their origin.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from desert_kit import *

NAME = 'film_dry_lake'
r = np.random.default_rng(29)


# ------------------------------------------------------------------------------------------------ the crust
def crust_tile(n=2048, metres=2.6):
    """Mud that dried in thin sheets: the sheets broke, curled up at their edges and flaked away one above the other."""
    y, x = np.mgrid[:n, :n] / n; w1, w2 = layers(n, 5, 1, 5), layers(n, 5, 21, 5); wx, wy = (x + .016 * w1) % 1, (y + .016 * w2) % 1; h, tone, dark = np.zeros((n, n)), np.zeros((n, n)), np.zeros((n, n))
    for count, deep, seed in ((6, .012, 3), (13, .006, 4)):
        a, b, who, dx, dy = shards(n, count, seed, wx, wy); gap = (b - a) / count * metres; g = who * 44; edge = step(.0, .010, gap - .0045 * np.clip(layers(n, 24, seed + 70, 3), -.8, 1.5)); lean = (dx * np.cos(g) + dy * np.sin(g)) * .55
        h += deep * ((who - .5) * .9 + lean + .45 * np.exp(-gap / .020)) * edge - deep * .75 * (1 - edge); tone += (who - .5) * .3; dark = np.maximum(dark, (1 - edge) * (.8 if count < 10 else .5))
    flakes = layers(n, 8, 51, 6, .6, wide=.7); terrace = flakes * 1.1; k = np.floor(terrace); f = terrace - k; h += .0040 * (k + step(.78, 1., f)); lip = step(.70, .80, f) * step(1., .86, f)
    fine, grit, big, mid = layers(n, 40, 61, 6), layers(n, 280, 62, 3), layers(n, 3, 63, 5), layers(n, 13, 64, 5); a, b, who, _, _ = shards(n, 62, 65); stone = step(.34, .20, a) * (who > .80); h += .0030 * mid + .0006 * fine + .0004 * grit + .0065 * stone * np.sqrt(np.clip(1 - (a / .34) ** 2, 0, 1)); h = soften(h, 1.6)
    c = np.ones((n, n, 3)) * srgb('c09a78'); c = mix(c, np.array(srgb('a07452')), .30 + .30 * big + .35 * tone + .10 * fine); c = mix(c, np.array(srgb('dcc0a0')), step(.2, 1.5, mid) * .45 + lip * .25); c = mix(c, np.array(srgb('5f4029')), dark * .6); c = mix(c, np.array(srgb('97806a')) * (.6 + .5 * who[..., None]), stone * .8); c *= (1 + .08 * grit + .07 * fine)[..., None]
    return tile('dry_crust', n, metres, h, c, .93 + .03 * grit, small=1024)


# ------------------------------------------------------------------------------------------------ shrubs that died long ago
def bark_tile(n=1024, metres=.5):
    """Weathered grey wood; the grain runs up the picture and winds a little."""
    y, x = np.mgrid[:n, :n] / n; long = dict(high=9.); a, b = layers(n, 11, 3, 5, .6, **long), layers(n, 50, 7, 4, .6, **long); split = step(.07, 0, np.abs(layers(n, 9, 21, 4, .5, high=14.))) * step(-.2, .8, spots(n, 5, 25)); h = .0026 * a + .0009 * b - .0045 * split; big = layers(n, 3, 9, 4)
    c = np.ones((n, n, 3)) * srgb('57452f'); c = mix(c, np.array(srgb('41301f')), .4 + .3 * a + .2 * big); c = mix(c, np.array(srgb('7c684e')), step(.5, 1.6, a + .5 * b) * .5); c = mix(c, np.array(srgb('17100a')), split * .85)
    return tile('dead_bark', n, metres, h, c, .9 + .05 * b)


class Shrub:
    def __init__(s, seed, twist):
        s.r, s.twist, s.v, s.f, s.uv, s.count, s.twigs = np.random.default_rng(seed), twist, [], [], [], 0, []

    def limb(s, path, radius, sides):
        t, a, b = frames(path); n = len(path); g = np.arange(sides + 1) / sides * 2 * math.pi; run = np.r_[0, np.cumsum(length(np.diff(path, axis=0)))]; lump = 1 + (.16 * np.sin(3 * g + run[:, None] * 9 + s.r.random() * 6) + .10 * np.sin(5 * g - run[:, None] * 14)) * (radius[:, None] > .012)
        s.v.append((path[:, None] + radius[:, None, None] * lump[..., None] * (np.cos(g)[..., None] * a[:, None] + np.sin(g)[..., None] * b[:, None])).reshape(-1, 3)); round_ = max(.25, round(2 * math.pi * radius[0] / .5 * 4) / 4)
        s.uv.append(np.stack([np.tile(g / (2 * math.pi) * round_, n), np.repeat(run / .5, sides + 1)], 1) + s.r.random(2)); s.f.append(grid_faces(n, sides + 1) + s.count); s.count += n * (sides + 1)

    def grow(s, at, way, radius, age):
        """One branch, crooked and drawn to the light, and those that spring from it."""
        long = [.62, .52, .44, .34, .24, .15][age] * s.r.uniform(.7, 1.25); steps = [11, 9, 8, 6, 5, 4][age]; path = [np.array(at, float)]; w = np.array(way, float); bend = s.r.normal(0, .30, 3)
        for i in range(steps):
            w = w + bend * s.twist / steps * 2.6 + s.r.normal(0, .26, 3) * s.twist + (0, 0, .05 if age < 2 else .02); w /= length(w); w[2] = max(w[2], -.35 if path[-1][2] > .25 else .10); path.append(path[-1] + w * long / steps)
            if s.r.random() < .22: bend = s.r.normal(0, .42, 3)
        path = smooth_path(path, steps * 2 if age < 3 else steps); t = np.linspace(0, 1, len(path)); r_ = radius * (1 - .42 * t) if age < 5 else radius * (1 - .85 * t); s.limb(path, r_, [10, 8, 6, 5, 4, 3][age])
        if age >= 4: s.twigs.append(path)
        if age == 5: return
        for k in range([3, 3, 3, 3, 3][age] - (s.r.random() < .35)):
            d = path[-1] - path[-2]; d /= length(d); side = np.cross(d, s.r.normal(0, 1, 3)); side /= length(side); s.grow(path[-1], d * .75 + side * s.r.uniform(.45, 1.0), r_[-1] * s.r.uniform(.60, .80), age + 1)
        for k in range([2, 2, 2, 3, 2][age]):
            i = s.r.integers(len(path) // 3, len(path) - 1); d = path[i + 1] - path[i]; d /= length(d); side = np.cross(d, s.r.normal(0, 1, 3)); side /= length(side)
            s.grow(path[i], d * .4 + side, r_[i] * s.r.uniform(.30, .5), min(5, age + 2))


def shrub(name, seed, lean, mat, trunks=1, twist=1.):
    s = Shrub(seed, twist)
    for k in range(trunks):
        g = 2.4 * k + seed; s.grow((.05 * math.cos(g) * (trunks > 1), .05 * math.sin(g) * (trunks > 1), -.10), np.array(lean, float) if trunks == 1 else (math.cos(g) * .8, math.sin(g) * .8, .7), .062 if trunks == 1 else .042, 0)
    for k in range(5):                                       # roots that the wind has laid bare
        g = k * 1.26 + seed; d = np.array([math.cos(g), math.sin(g), 0]); q = smooth_path([(0, 0, .03), d * .10 + (0, 0, .012), d * .20 + (0, 0, -.004), d * .34 + (0, 0, -.05)], 9) + s.r.normal(0, .012, 3); s.limb(q, np.linspace(.030, .009, 9), 6)
    o = solid(name, np.concatenate(s.v), np.concatenate(s.f), np.concatenate(s.uv), mat); print(name, len(o.data.polygons) * 2, 'triangles, spans', np.ptp(np.concatenate(s.v), 0).round(2), flush=True); return o


def scrub(name, seed, mat, leaf, tall):
    """A thorny bush that still holds its small dark leaves: from afar one ragged mass."""
    s = Shrub(seed, 1.3); r = s.r
    for k in range(5): g = 1.3 * k + seed; s.grow((.09 * math.cos(g), .09 * math.sin(g), -.08), np.array([math.cos(g) * 1.1, math.sin(g) * 1.1, tall]), .040, 1)
    wood = solid(name, np.concatenate(s.v), np.concatenate(s.f), np.concatenate(s.uv), mat); at = np.concatenate(s.twigs); at = at[r.integers(0, len(at), 3800)] + r.normal(0, .022, (3800, 3)); way, side = r.normal(0, 1, (2, len(at), 3)); way /= length(way)[:, None]; side = np.cross(way, side); side /= length(side)[:, None]; size = r.uniform(.012, .030, len(at))[:, None]
    v = np.stack([at, at + way * size + side * size * .42, at + way * size * 2, at + way * size - side * size * .42], 1).reshape(-1, 3); green = solid(name + '_leaves', v, np.arange(len(v)).reshape(-1, 4), np.tile([(0, 0), (1, 0), (1, 1), (0, 1)], (len(at), 1)), leaf)
    bpy.ops.object.select_all(action='DESELECT'); wood.select_set(True); green.select_set(True); bpy.context.view_layer.objects.active = wood; bpy.ops.object.join(); return wood


# ------------------------------------------------------------------------------------------------ rock towers
def tower(name, columns, mat, seed):
    """Columns that stand close together on one skirt of fallen rock, cut by the same beds. In metres."""
    V, F, U, at = [], [], [], 0; rows, sides = 84, 128
    for i, (x, y, wide, tall, taper) in enumerate(columns):
        g = np.arange(sides + 1) / sides * 2 * math.pi; t = np.linspace(0, 1, rows); A, T = np.meshgrid(g, t); d = np.stack([np.cos(A), np.sin(A)], -1); z = T * tall; beds = np.sin(z * .55 + 1.3 * np.sin(z * .13 + seed)) + .6 * np.sin(z * 1.7 + seed)
        q = np.stack([d[..., 0] * 1.6 + seed * 3 + i, d[..., 1] * 1.6, z * .012], -1).reshape(-1, 3).astype(np.float32); flute = fbm(q, 4, seed + i).reshape(A.shape); q2 = np.stack([d[..., 0] * 7 + i, d[..., 1] * 7, z * .05], -1).reshape(-1, 3).astype(np.float32); small = fbm(q2, 4, seed + 9).reshape(A.shape)
        body = 1 - taper * T ** 1.6; cap = np.sqrt(np.clip(1 - np.clip((T - .90) / .10, 0, 1) ** 2.4, 0, 1)); skirt = 1.5 * np.exp(-T * 6.5); R = wide * (body * (1 + .75 * flute + .22 * small) + .035 * beds + skirt) * cap
        top = z * (1 + .05 * flute); V.append(np.stack([x + d[..., 0] * R, y + d[..., 1] * R, top], -1).reshape(-1, 3)); U.append(np.stack([A / (2 * math.pi) * 12, z / 14.], -1).reshape(-1, 2)); F.append(grid_faces(rows, sides + 1) + at); at += rows * (sides + 1)
    return solid(name, np.concatenate(V), np.concatenate(F), np.concatenate(U), mat)


# ------------------------------------------------------------------------------------------------ what lies and stands on the crust
def stone(name, seed, flat, mat):
    """A broken stone, about one metre across, half in the ground."""
    rows, sides = 14, 22; g = np.arange(sides + 1) / sides * 2 * math.pi; t = np.linspace(0, math.pi, rows); A, T = np.meshgrid(g, t); d = np.stack([np.sin(T) * np.cos(A), np.sin(T) * np.sin(A), np.cos(T)], -1).reshape(-1, 3)
    cuts = np.random.default_rng(seed).normal(0, 1, (11, 3)); cuts /= length(cuts)[:, None]; near = np.min(np.where(d @ cuts.T > .05, .40 / np.maximum(d @ cuts.T, .05), .56), 1); near = np.minimum(near, .56) * (1 + .10 * fbm((d * 3 + seed).astype(np.float32), 4, seed))
    v = d * near[:, None] * np.array([1, .8, flat]) + (0, 0, .10 * flat); return solid(name, v, grid_faces(rows, sides + 1)[:, ::-1], np.stack([A.ravel() / math.pi, T.ravel() / math.pi], 1), mat, smooth=False)


def tuft(name, seed, mat, blades=90):
    """Grass that dried out where it stood: thin blades that lean outward and hang over at their ends."""
    r = np.random.default_rng(seed); V, F, U = [], [], []; t = np.linspace(0, 1, 5)
    for k in range(blades):
        g, tall, lean = r.random() * 2 * math.pi, r.uniform(.12, .36), r.uniform(.15, .95); out = np.array([math.cos(g), math.sin(g), 0]); side = np.array([-out[1], out[0], 0]); foot = r.normal(0, .035, 3) * (1, 1, 0) - (0, 0, .02)
        line = foot + out * (tall * lean * t ** 1.6)[:, None] + np.array([0, 0, 1.]) * (tall * (t - .38 * lean * t ** 3))[:, None]; wide = .0042 * (1 - t * .92)[:, None]; V.append(np.stack([line - side * wide, line + side * wide], 1).reshape(-1, 3)); F.append(grid_faces(5, 2) + k * 10); U.append(np.stack([np.tile([0, 1], 5), np.repeat(t, 2)], 1))
    return solid(name, np.concatenate(V), np.concatenate(F), np.concatenate(U), mat)


def dry(name, colour):
    """One colour is enough for leaves and blades this small."""
    m = bpy.data.materials.new(name); m.use_nodes = True; m.use_backface_culling = False; p = m.node_tree.nodes['Principled BSDF']; p.inputs['Base Color'].default_value = (*srgb(colour), 1); p.inputs['Roughness'].default_value = .95; return m


LIGHTS = [('SUN', (0, 0, 9), (6, 3.5, 7.2), 5, (1, .86, .66), 0)]
if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True); crust, bark, rock_ = crust_tile(), bark_tile(), rock_tile('tower_rock', 1024, 14.); bark.use_backface_culling = False
    square = solid('crust', [(-1.3, -1.3, 0), (1.3, -1.3, 0), (1.3, 1.3, 0), (-1.3, 1.3, 0)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], crust)
    made = [square, shrub('shrub_low', 4, (.9, .2, .45), bark, twist=1.25), shrub('shrub_broad', 11, (-.7, .1, .7), bark, trunks=3), shrub('shrub_tall', 23, (.25, -.2, 1), bark, twist=1.1)]
    made += [tower('tower_spire', [(0, 0, 16, 120, .62), (24, 8, 13, 74, .55), (-24, -4, 15, 52, .4), (44, 2, 12, 34, .3)], rock_, 3), tower('tower_table', [(0, 0, 40, 62, .18), (52, 10, 24, 48, .2), (-56, 6, 18, 30, .3)], rock_, 8), tower('tower_pair', [(-20, 0, 18, 78, .35), (22, 6, 21, 64, .28), (58, 0, 14, 26, .3)], rock_, 14)]
    made += [stone('stone_flat', 5, .42, rock_), stone('stone_sharp', 17, .75, rock_), stone('stone_round', 31, .60, rock_), tuft('tuft', 7, dry('dry_straw', 'a88d62')), scrub('scrub_round', 41, bark, leaf := dry('dry_leaf', '3b3524'), 1.0), scrub('scrub_low', 58, bark, leaf, .45)]
    made += [tower('hill_long', [(-105, 0, 46, 24, .55), (-40, 10, 60, 36, .5), (45, -6, 66, 29, .55), (120, 8, 44, 17, .5)], rock_, 22), tower('hill_round', [(0, 0, 58, 44, .5), (62, 6, 42, 26, .55)], rock_, 27)]
    export(NAME, made, 88)
only = set(ARGS[1].split(',')) if len(ARGS) > 1 else None
VIEWS = {'crust': ((0, 0, 0), (0, -1.8, .9), 35, (1300, 800)), 'low': ((6, 0, .45), (6, -3.2, 1.0), 45, (1200, 900)), 'broad': ((10, 0, .45), (10, -3.2, 1.0), 45, (1200, 900)), 'tall': ((14, 0, .55), (14, -3.2, 1.0), 40, (1200, 900)), 'bits': ((20.8, 0, .2), (20.8, -3.6, 1.5), 45, (1300, 700)), 'scrub': ((28, 0, .5), (28, -4.2, 1.2), 45, (1300, 800)), 'towers': ((0, 400, 40), (0, -60, 3), 40, (1500, 700))}


def apart():
    for name, x, y in (('crust', 0, 0), ('shrub_low', 6, 0), ('shrub_broad', 10, 0), ('shrub_tall', 14, 0), ('stone_flat', 19, 0), ('stone_sharp', 20.2, 0), ('stone_round', 21.4, 0), ('tuft', 22.4, 0), ('scrub_round', 27, 0), ('scrub_low', 29.2, 0), ('hill_long', -40, 700), ('hill_round', 260, 700), ('tower_spire', -130, 400), ('tower_table', 40, 480), ('tower_pair', 200, 420)):
        o = next(o for o in bpy.data.objects if o.name == name); o.location = (x, y, .02 if name == 'crust' else 0)


look(NAME, VIEWS, LIGHTS, world=(.40, .50, .66), power=.45, samples=40, ground=(.36, .24, .14), only=only, adapt=apart)
