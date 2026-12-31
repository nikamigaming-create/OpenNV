"""The last place of the Temple of Trials: broad steps in the dark, an altar, and over it the upper half of an old jumpsuit
that ropes hold up and spread, under a great bow of horn. Posts with bowls stand beside it, horns on rails, barrels, and roots.

    blender -b -P jacket_cloth.py               first: lets the jacket fall
    blender -b -P suit_altar.py [-- look [views]]

Metres, Z up. Whoever comes in looks along +Y. No horn is like the next: size, bend, lean and colour all differ.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from props_base import *
from kit import *
from surfaces import *
from small_things import *

NAME = 'film_suit_altar'
DECK, HIGH = .92, []                          # how high the steps lead, and the full detail of what was sculpted
HANGS = np.array([0, .16, 2.40])              # the jacket's shoulders
BOW = np.array([0, .16, 2.86])
r = CHANCE


# ------------------------------------------------------------------------------------------------ what it is made of
def horn(name, root, tip, scale):
    """Horn that is flaky and dark at its root, polished toward its tip."""
    def build(t):
        long = t.stretch(t.rest, (1, 1, .06))
        hair, flake, big = t.noise(420, 3, .6, long), t.noise(60, 4, .6, long), t.noise(6, 4)
        far = (t.extra + (flake - .5) * .30 + (big - .5) * .35).clamp()
        c = t.mix(srgb(root), srgb(scale), t.step(flake, .45, .70) * (1 - far))
        c = t.mix(c, srgb(tip), t.step(far, .45, .90))
        c = t.mix(c, srgb('1d140d'), t.step(big, .55, .72) * .5)
        t.done(t.times(c, .72 + hair * .5), (.62 - far * .28 + hair * .15).clamp(), 0., hair * .0005 + flake * .0022 * (1 - far))
    return surface(name, build)


def cloth():
    """Faded blue with a yellow collar and a broad yellow stripe down the front."""
    def build(t):
        x, y, z = t.xyz(t.rest)
        ax, front = x.abs(), t.step(y, .002, -.004)
        weave = (x * 2600).sin() * (z * 2600).sin()
        big, mid, fuzz = t.noise(4.2, 6, .6), t.noise(26, 6, .65), t.noise(420, 3, .7)
        ragged = (t.noise(60, 4) - .5) * .004
        crease = t.step(t.noise(17, 3, .5, t.stretch(t.rest, (1., 1., .45)), .7, True), .86, 1.) * t.step(t.noise(5, 3), .42, .62)
        rubbed = (t.step(t.edges() + (mid - .5) * .06, .51, .565) * .55 + t.step(big * .5 + mid * .5, .48, .64) * .40 + crease * .35).clamp()
        blue = t.mix(t.mix(srgb('2b4f8f'), srgb('193a73'), t.step(big, .38, .66)), srgb('4c6c92'), rubbed)
        yellow = t.mix(srgb('bd9a2e'), srgb('8a6718'), t.step(mid * .5 + big * .5, .4, .64))
        collar = t.step(z + ragged, .016, .018) * t.step(ax, .135, .130)
        stripe = t.step(ax + ragged, .024, .022) * front
        c = t.mix(blue, yellow, collar.max(stripe))
        def seam(v, at): return t.step((v - at).abs(), .0018, .0004)
        along = (ax - .17) * .843 + (z + .075) * -.537
        grooves = seam(ax, .024) * front + seam(z, .017) * t.step(ax, .15, .14) + seam(ax, 0.) * front * .7 + seam(along, .03) * t.step(z, -.33, -.32) + seam(y, .004) * .6
        c = t.mix(c, srgb('0b1524'), (grooves * .8).clamp())
        dirt = t.step(z, -.42, -.80) * .5 + t.step(mid * .6 + big * .4, .54, .72) * .45 + t.step(t.edges(), .492, .43) * .55
        c = t.mix(c, srgb('2b241c'), dirt.clamp() * .62)
        c = t.mix(c, srgb('8b7f68'), t.step(t.upward(), .15, .85) * t.step(mid, .3, .6) * .35)
        t.done(t.times(c, .80 + fuzz * .38), .86, 0., weave * .00011 + fuzz * .00022 - grooves * .0014 + mid * .0012 + crease * .0022)
    return surface('old_cloth', build)


STONE = lambda: rock('hewn', srgb('7f7768'), srgb('38332b'), srgb('685c49'))
PALE = lambda: rock('altar_stone', srgb('978b76'), srgb('484135'), srgb('786a53'))
PLANK = lambda: wood('old_plank', srgb('544a3c'), srgb('1e1913'))
CORD = lambda: fibre('cord', srgb('a89a78'), srgb('4e4430'))
ROOT = lambda: wood('root', srgb('6f6350'), srgb('2b241b'))


# ------------------------------------------------------------------------------------------------ stone
def hewn(centre, half, seed, tris, mat, size=.02, worn=1., taper=0.):
    """A dressed block with broken edges, cracks and pits. Taper draws its upper end in."""
    q_ = np.random.default_rng(seed)
    planes = []
    for _ in range(18):
        s = q_.choice([-1., 1.], 3)
        k = q_.integers(3)
        a = s * q_.uniform(.5, 1, 3)
        a[k] *= q_.uniform(0, .3)
        a /= np.linalg.norm(a)
        at = s * np.array(half)
        at[k] = q_.uniform(-1, 1) * half[k]
        planes.append((at, a, q_.uniform(-.7, 1.) * .035 * worn))
    def shape(p):
        q = p - vec(*centre)
        q[:, :2] *= (1 + taper * (q[:, 2] / half[2] * .5 + .5))[:, None]
        d = block(q, (0, 0, 0), half, .015)
        for at, a, k in planes: d = np.maximum(d, (q - vec(*at)) @ vec(*a) + k)
        g = p + vec(seed * 1.7, 0, seed * .3)
        a, b, who = cells(g * vec(6, 6, 8), seed)
        d = d + .010 * worn * (.9 * fbm(g * 4, 3, seed) + .8 * (who - .5) * step(0, .1, b - a)) + .003 * fbm(g * 32, 3, seed + 9)
        crack = np.abs(noise(g * 2.6 + .35 * fbm(g * 7, 3, seed + 4)[:, None], seed + 3))
        return d + .016 * worn * step(.026, 0., crack) * step(-.1, .25, noise(g * 1.9, seed + 8))
    reach = np.array(half) + .04
    a, b = sculpt(shape, tuple(np.array(centre) - reach), tuple(np.array(centre) + reach), size, tris, mat, keep=True)
    HIGH.append(b)
    return a


def steps():
    """Four courses of blocks, each broader than the one above it."""
    out, stone, tread = [], STONE(), PALE()
    seed = 0
    for low, high, half, front in ((0, .16, 1.62, -1.50), (.16, .42, 1.34, -1.10), (.42, .68, 1.18, -.78), (.68, DECK, 1.08, -.44)):
        x = -half
        while x < half - .05:
            wide = min(r.uniform(.42, .78), half - x)
            if half - x - wide < .2: wide = half - x
            seed += 1
            deep = .52 if high < DECK else .9
            top = high - .045
            out.append(hewn((x + wide / 2, front + deep / 2 + r.uniform(-.010, .010), (low + top) / 2), (wide / 2 - .003, deep / 2, (top - low) / 2), seed, 800, stone, .016, .7))
            x += wide
        # Long flat treads lie on every course and stand out over it a little.
        x = -half - .03
        while x < half:
            wide = min(r.uniform(.75, 1.25), half + .03 - x)
            if half + .03 - x - wide < .3: wide = half + .03 - x
            seed += 1
            out.append(hewn((x + wide / 2, front + deep / 2 - .045 + r.uniform(-.008, .008), high - .022 + r.uniform(-.003, .003)), (wide / 2 - .002, deep / 2 + .01, .023), seed, 700, tread, .010, .45))
            x += wide
    return out


def altar():
    stone = PALE()
    out = [hewn((0, .16, DECK + .27), (.36, .27, .27), 61, 2600, stone, .010, 1.1, .36)]
    out += [hewn((s * .17, .16, DECK + .570), (.045, .16, .030), 63 + s, 300, stone, .008, .4) for s in (-1, 1)]
    out.append(hewn((0, .16, DECK + .625), (.30, .22, .028), 66, 1200, stone, .008, .5))
    return out


def post(side):
    """Five round-shouldered stones, and an iron bowl on brackets. No stone sits quite over the one below."""
    stone, iron, out = STONE(), plain('bowl_clay', (srgb('80735f'), srgb('3c342a')), .75, grain=60, relief=.003), []
    x, y = side * 1.20, .10
    z = DECK
    for k in range(5):
        high = r.uniform(.17, .225)
        out.append(hewn((x + r.uniform(-.010, .010), y + r.uniform(-.01, .01), z + high / 2), (.098 + r.uniform(-.006, .008), .098, high / 2 - .003), 80 + k + side * 7, 420, stone, .009, .7))
        z += high
    bowl = [(.03, .0), (.09, .012), (.19, .07), (.245, .135), (.262, .150), (.252, .158), (.232, .140), (.17, .085), (.08, .045), (.001, .040)]
    out.append(lathe(bowl, 40, iron, .05).move((x, y, z + .035)))
    out.append(lathe([(.165, .098), (.09, .112), (.001, .118)], 20, plain('embers', (srgb('2a2320'), srgb('0e0b0a')), .95, grain=70, relief=.006), .2).move((x, y, z + .035)))
    for g in (.4, 2.5, 4.4): out.append(tube(smooth_path([(x + .10 * math.cos(g), y + .10 * math.sin(g), z - .09), (x + .125 * math.cos(g), y + .125 * math.sin(g), z + .02), (x + .20 * math.cos(g), y + .20 * math.sin(g), z + .105)], 10), .011, 6, iron))
    # The stones bring their own full detail to the baking. What is smooth stands for itself.
    HIGH.extend(part.copy(float(part.tone[0])) for part in out[5:])
    return out


# ------------------------------------------------------------------------------------------------ wood
def barrel(x, y, z, big, seed):
    """Lies on its side with its end to the front: staves, three hoops, and an end of boards of which one has sunk in."""
    q = np.random.default_rng(seed)
    stave, iron, out = PLANK(), metal('hoop', srgb('5a4a3a'), srgb('2b1c12'), .6, 1.2, .9), []
    turn = turned(x=90) @ turned(z=q.uniform(-60, 60))
    def put(part): return part.move((x, y, z), turned(z=q.uniform(-3, 3)) @ turn)
    long = big * 1.25
    n = 18
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n + .006, 2 * math.pi * (k + 1) / n - .006
        u = np.linspace(-1, 1, 9)
        rows = [np.stack([(big * (1 - .13 * u ** 2) + lift) * math.cos(a), (big * (1 - .13 * u ** 2) + lift) * math.sin(a), u * long * .92], 1) for a, lift in ((a0, -.03), (a0, 0), ((a0 + a1) / 2, .004), (a1, 0), (a1, -.03))]
        out.append(put(Part(np.concatenate(rows), grid_faces(5, 9)[:, ::-1], stave, None)))
    for u in (-.80, -.42, .42, .80):
        w = big * (1 - .13 * u ** 2)
        out.append(put(lathe([(w + .001, u * long * .92 - .020), (w + .009, u * long * .92 - .018), (w + .009, u * long * .92 + .018), (w + .001, u * long * .92 + .020)], 40, iron)))
    inside, edges = big * .865, np.sort(np.r_[-1, 1, np.linspace(-1, 1, 6)[1:-1] + q.uniform(-.06, .06, 4)])
    for k in range(5):
        g = np.linspace(edges[k] + .012, edges[k + 1] - .012, 6) * inside
        half = np.sqrt(np.maximum(inside ** 2 - g ** 2, 0))
        sunk = long * .92 - .045 - q.uniform(0, .012) - (.03 if k == seed % 5 else 0)
        front = np.concatenate([np.stack([g, half * s, np.full(6, sunk)], 1) for s in (-1, 1)])
        behind = front - [0, 0, .03]
        out.append(put(Part(np.concatenate([front, behind]), [[i, i + 1, i + 7, i + 6] for i in range(5)] + [[0, 6, 18, 12], [5, 17, 23, 11]], stave)))
    return out


def side_stage(side):
    """What stands beside the steps: a rail of two logs, planks under it, barrels before those, and horns on top."""
    plank, out = PLANK(), []
    curve_ = lambda u: np.array([side * (1.10 + 1.75 * math.sin(u * 1.35) / math.sin(1.35)), -.34 + 1.15 * u ** 2.4, DECK])
    path = np.array([curve_(u) for u in np.linspace(0, 1, 16)])
    for drop, thick in ((.075, .062), (.21, .055)): out.append(tube(path - [0, 0, drop] + r.normal(0, .006, (16, 3)), thick * (1 + .06 * r.normal(0, 1, 16)), 12, plank))
    for u in np.linspace(.04, .98, 11):
        a = curve_(u) + [0, .07, 0]
        way = curve_(min(u + .02, 1)) - curve_(u - .02)
        lean = r.uniform(-3, 3)
        out.append(rbox_((r.uniform(.13, .18), .028, .66), plank).move((a[0], a[1], .36 + r.uniform(-.04, .02)), turned(y=lean, z=math.degrees(math.atan2(way[1], way[0])))))
    for u in (.10, .52, .95):
        a = curve_(u)
        out.append(tube([a + [0, .02, -.02], a * [1, 1, 0] + [r.uniform(-.03, .03), .02, 0]], .058, 10, plank))
    for u, big in ((.24, .27), (.55, .24)): out += barrel(curve_(u)[0], curve_(u)[1] - .42, big + .22, big, int(u * 100) + side)
    # The horns come from many beasts and many years. Some are broken, and one has fallen out.
    red, dark = horn('horn_red', '8c5226', 'c79a5c', '43230f'), horn('horn_dark', '54402c', 'b09a72', '261a10')
    bone_ = bone('root_bone', srgb('9a8660'), srgb('4a3823'))
    places = np.cumsum([.02, .13, .11, .16, .09, .12, .15, .08, .12])
    for k, u in enumerate(places):
        if u > 1 or k == (4 if side > 0 else 6): continue
        at = curve_(u)
        tall = r.uniform(.25, .52)
        bend, lean = r.uniform(-.55, .75), r.uniform(-.16, .16)
        g = r.uniform(-.8, .8)
        ways = np.array([math.sin(g), -math.cos(g) * .5, 0])
        w = np.linspace(0, 1, 15)
        line = at + np.outer(w, [lean * tall, 0, tall]) + np.outer((w ** 2) * bend * tall * .55 + .02 * np.sin(w * 5 + k), ways)
        root = r.uniform(.027, .045)
        ends = .82 if r.random() < .25 else 1.                 # broken off below the point
        w = w * ends
        line = line[0] + (line - line[0]) * ends
        thick = root * (1 - w ** 1.5) ** .8 * (1 + .05 * np.sin(w * r.uniform(24, 46) + k) * (w < .5)) + .0025
        out.append(along(tube(line, thick, 12, red if r.random() < .6 else dark), line, w))
        out.append(lathe([(root * 1.15, -.01), (root * 1.75, .0), (root * 1.85, .035), (root * 1.35, .062), (root * .9, .066)], 14, bone_, .16, seed=k).move(at + [0, 0, -.004], turned(x=r.uniform(-8, 8), y=r.uniform(-8, 8), z=r.uniform(0, 360))))
        if r.random() < .6: out.append(bound(at + [0, 0, -.035], (1, 0, 0), .066, r.uniform(.05, .10), .0055))
    return out


def rbox_(size, mat):
    """A plank, a little out of true."""
    x, y, z = np.array(size) / 2
    v = np.array([(a * x, b * y, c * z) for c in np.linspace(-1, 1, 7) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], float)
    v[:, :2] += r.normal(0, .004, (28, 2))
    v[-4:, 2] += r.uniform(-.03, .03, 4)
    return Part(v, grid_faces(7, 4, True).tolist() + [[3, 2, 1, 0], [24, 25, 26, 27]], mat)


def along(part, path, share):
    """Grain that follows a horn from its root, and how far along it every point is."""
    path = np.asarray(path, float)
    t, a, b = frames(path)
    run = np.r_[0, np.cumsum(length(np.diff(path, axis=0)))]
    i = np.argmin(((part.v[:, None] - path[None]) ** 2).sum(-1), 1)
    q = part.v - path[i]
    part.rest = (np.stack([(q * a[i]).sum(1), (q * b[i]).sum(1), run[i]], 1) + r.random(3) * 5).astype(np.float32)
    part.extra = np.asarray(share)[i].astype(np.float32)
    return part


# ------------------------------------------------------------------------------------------------ what hangs
def jacket():
    d = np.load(os.path.join(HERE, 'work', 'jacket.npz'))
    rest, v, q = d['rest'], d['hung'].astype(np.float64), d['quads']
    part = Part(v + HANGS, q, cloth(), rest)
    o = mesh_object('suit', part)
    me = o.data
    me.vertices.foreach_set('co', rest.astype(np.float32).ravel())
    me.update()
    side = np.sign(rest[q][:, :, 1].mean(1))
    seen = {}
    for i, a in enumerate(q):
        for k in range(4): seen.setdefault(tuple(sorted((int(a[k]), int(a[(k + 1) % 4])))), []).append(side[i])
    for e in me.edges:
        s = seen.get(tuple(sorted(e.vertices)), [])
        e.use_seam = bool(len(s) == 2 and s[0] != s[1])
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='CONFORMAL', margin=.004)
    bpy.ops.object.mode_set(mode='OBJECT')
    me.vertices.foreach_set('co', part.v.ravel())
    me.update()
    o.select_set(False)
    return o, v + HANGS, rest


def bow():
    """Two great horns bound root to root. One is longer, and they do not bend alike. Lesser tines are tied in between."""
    dark, tine = horn('horn_bow', '4b3a2a', 'cfc6b2', '1f1610'), horn('horn_tine', '5d4a35', 'd6ceb9', '2a1d12')
    out = []
    for s, points, root in ((-1, [(.08, 0, -.004), (-.18, .01, -.012), (-.44, .0, .012), (-.68, -.03, .070), (-.86, -.05, .185), (-.95, -.04, .315)], .050),
                            (1, [(-.07, 0, .010), (.16, -.01, -.006), (.40, .01, -.004), (.62, .03, .060), (.78, .02, .170), (.83, -.01, .262)], .045)):
        line = smooth_path([np.array(p) + BOW for p in points], 44)
        u = np.linspace(0, 1, 44)
        thick = root * (1 - u ** 2.1) ** .85 * (1 + (.045 * np.sin(u * 95 + s) + .02 * np.sin(u * 41)) * step(.62, .30, u)) + .002
        out.append(along(tube(line, thick, 16, dark), line, u))
    for x, tall, lean, back in ((-.55, .20, -.50, .05), (-.39, .13, -.25, -.06), (-.24, .23, .12, .02), (.27, .15, .30, .06), (.45, .22, .55, -.03), (.52, .11, .10, .04)):
        at = BOW + [x, 0, .03 + .10 * abs(x) ** 2]
        line = smooth_path([at, at + np.array([lean * .35, back, .45]) * tall, at + np.array([lean, back * 1.5, 1.]) * tall], 14)
        u = np.linspace(0, 1, 14)
        out.append(along(tube(line, .017 * (1 - u ** 1.6) ** .8 * (.8 + tall) + .0015, 10, tine), line, u))
        out.append(bound(at, (1, 0, 0), .043, .045, .0040))
    out.append(bound(BOW, (1, 0, 0), .054, .26, .0062))
    return out


def cords(v, rest):
    """Six cords go up into the dark, two cross between bow and collar, and one from each cuff runs to a post."""
    cord, out = CORD(), []
    def run(points, thick, sag=0.):
        a, b = np.array(points[0], float), np.array(points[-1], float)
        if len(points) == 2: points = [a + (b - a) * k - [0, 0, sag * 4 * k * (1 - k)] for k in np.linspace(0, 1, 7)]
        out.extend(rope([np.array(p, float) for p in points], thick, cord, sides=5))
    for x, up, drift in ((-.13, 4.9, -.22), (-.085, 5.2, .10), (-.02, 4.8, -.05), (.05, 5.3, -.30), (.10, 5.0, .24), (.15, 4.7, .12)):
        at = BOW + [x, r.uniform(-.02, .02), .05]
        run([at, at + [drift, r.uniform(-.1, .1), up]], .0085, r.uniform(0, .02))
        out.append(bound(BOW + [x, 0, 0], (1, 0, 0), .058, .032, .0085, cord))
    # One has come loose at one end and hangs in a loop.
    run([BOW + [.02, -.03, 2.3], BOW + [.03, -.05, 1.05], BOW + [.16, -.06, .72], BOW + [.33, -.04, 1.10], BOW + [.42, 0, 2.4]], .0075)
    ax = np.abs(rest[:, 0])
    for s in (-1, 1):
        held = v[(np.abs(ax - .080) < .022) & (rest[:, 2] > .045) & (np.sign(rest[:, 0]) == s)].mean(0)
        run([BOW + [-s * .085, -.03 * s, -.045], held + [0, 0, .01]], .0080)
        out.append(bound(BOW + [-s * .085, 0, 0], (1, 0, 0), .057, .030, .0080, cord))
        for k in (-.012, .012): out.append(tube(held + np.stack([.020 * np.cos(np.linspace(0, 6.3, 12)), k + 0 * np.linspace(0, 1, 12), .020 * np.sin(np.linspace(0, 6.3, 12))], 1), .0070, 6, cord))
        top = v[(np.sign(rest[:, 0]) == s) & (ax > .60)]
        top = top[np.argmax(s * top[:, 0] + top[:, 2] * .35)]
        # The left one is wound low round its post, the right one goes past the back of its post to something in the dark.
        end = np.array([s * 1.12, .02, DECK + (.22 if s < 0 else .55)])
        run([top, end], .0085, .07 if s < 0 else .05)
        out.append(lathe([(.001, -.017), (.013, -.011), (.016, 0), (.012, .012), (.001, .016)], 9, cord, .2, seed=s + 3).move(top))
        out.append(bound((s * 1.20, .10, end[2]), (0, 0, 1), .128, .035 if s > 0 else .06, .0085, cord))
        if s > 0: run([(1.30, .06, end[2]), (1.62, .10, end[2] - .06), (1.98, .30, end[2] + .02), (2.5, .9, end[2] + .25)], .0085)
    return out


# ------------------------------------------------------------------------------------------------ the cave
def root_(points, thick, seed, sides=12):
    """A living root: never round, never straight, with knots where it has turned."""
    q = np.random.default_rng(seed)
    line = smooth_path([np.array(p, float) for p in points], gap=.05)
    n = len(line)
    u = np.linspace(0, 1, n)
    line = line + np.stack([np.sin(u * q.uniform(5, 11) + q.uniform(0, 6)) * .035, np.sin(u * q.uniform(5, 11) + q.uniform(0, 6)) * .035, 0 * u], 1)
    knots = sum(q.uniform(.12, .32) * np.exp(-((u - at) / .025) ** 2) for at in q.random(5))
    wide = thick * (1 - .45 * u) * (1 + knots + .10 * np.sin(u * 23 + seed))
    part = along(tube(line, wide, sides, ROOT()), line, u)
    g = np.tile(np.arange(sides), len(part.v) // sides + 1)[:len(part.v)] / sides * 2 * math.pi
    middle = line[np.argmin(((part.v[:, None] - line[None]) ** 2).sum(-1), 1)]
    part.v = (middle + (part.v - middle) * (1 + .22 * np.sin(g * 3 + part.rest[:, 2] * 4))[:, None]).astype(np.float32)
    return part


def roots():
    """Thick ones come down at the left and creep over the floor. Thin ones hang about."""
    out = [root_(p, w, i) for i, (p, w) in enumerate((
        ([(-3.2, -1.7, 5.2), (-2.85, -1.8, 3.6), (-3.0, -1.7, 2.2), (-2.55, -1.9, 1.0), (-2.05, -2.0, .22), (-1.72, -2.15, .02)], .135),
        ([(-3.6, -2.2, 5.0), (-3.35, -2.2, 3.4), (-3.15, -2.3, 2.0), (-2.8, -2.4, .9), (-2.35, -2.5, .12), (-1.9, -2.8, .0)], .105),
        ([(-2.45, -.7, 5.4), (-2.30, -.8, 3.9), (-2.62, -.8, 2.5), (-2.50, -.9, 1.3), (-2.30, -1.1, .30), (-2.36, -1.3, .0)], .070),
        ([(-3.9, -2.8, 4.6), (-3.55, -2.8, 2.6), (-3.05, -2.9, 1.1), (-2.62, -3.0, .16), (-2.2, -3.3, -.02)], .120),
        ([(-2.7, -2.0, .75), (-2.3, -2.4, .34), (-2.25, -2.8, .10), (-2.42, -3.2, .03)], .060),
    ))]
    q = np.random.default_rng(9)
    for i in range(9):
        x, y = (-1, -1, -1, -1, 1)[i % 5] * q.uniform(1.75, 3.2), q.uniform(-1.4, .9)
        low = q.uniform(.1, 2.4)
        out.append(root_([(x, y, 5.4), (x + q.uniform(-.2, .2), y, 3.8), (x + q.uniform(-.3, .3), y + .1, (3.8 + low) / 2), (x + q.uniform(-.3, .3), y, low)], q.uniform(.014, .034), 20 + i, 7))
    return out


def cave():
    """The floor, and what little can be seen of the walls at both sides. Overhead and behind the altar there is only the dark."""
    earth = rock('earth', srgb('4c463c'), srgb('1f1c17'), srgb('3d352a'))
    n, m = 90, 80
    x, y = np.meshgrid(np.linspace(-5.4, 5.4, n), np.linspace(-7.5, 3.4, m))
    p = np.stack([x.ravel(), y.ravel(), 0 * x.ravel()], 1).astype(np.float32)
    p[:, 2] = .07 * fbm(p * .9, 4, 2) + .035 * fbm(p * 4, 3, 5) - .03
    out = [Part(p, grid_faces(m, n), earth, p.copy())]
    for s in (-1, 1):
        g, y = np.meshgrid(np.linspace(-.15, 1.25, 60), np.linspace(-6.9, 3.4, 70))
        far = 4.7 - 1.5 * step(1.4, 3.4, y)
        q = np.stack([s * far * np.cos(g), y, 4.9 * np.sin(g) + .1], 2).reshape(-1, 3).astype(np.float32)
        out_ = np.stack([s * np.cos(g), 0 * g, np.sin(g)], 2).reshape(-1, 3)
        q = (q + out_ * (.38 * fbm(q * .7, 4, 11 + s) + .16 * fbm(q * 2.6, 4, 12) - .10)[:, None]).astype(np.float32)
        f = grid_faces(70, 60)
        out.append(Part(q, f if s > 0 else f[:, ::-1], earth, q.copy()))
    for k in range(34):
        side = r.choice([-1, 1])
        at = np.array([side * r.uniform(1.75, 3.1), r.uniform(-2.6, .2), 0])
        size = r.uniform(.03, .12)
        out.append(hewn(tuple(at + [0, 0, size * .4]), (size, size * r.uniform(.6, 1.1), size * r.uniform(.45, .8)), 200 + k, 90, STONE(), max(.006, size / 7), min(1, size * 6)))
    return out


VIEWS = {'far': ((0, 0, 1.45), (0, -8.2, 1.3), 34, (1280, 720)), 'near': ((0, 0, 1.95), (0, -3.9, 1.85), 34, (1280, 720)), 'suit': ((0, .1, 2.3), (.5, -2.0, 2.2), 45, (1200, 900)), 'side': ((-1.9, -.2, .85), (-1.2, -2.6, 1.2), 40, (1200, 900))}
LIGHTS = [('AREA', (-2.5, -4.5, 3.4), (0, 0, 1.6), 330, (1, .90, .76), .8), ('AREA', (2.6, -3.5, 1.4), (0, 0, 1), 90, (1, .80, .55), .8), ('AREA', (-1.5, 1.6, 5), (0, .2, 1.8), 160, (.75, .86, 1), .6)]
if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stage = steps() + altar() + post(-1) + post(1)
    carved = list(HIGH)
    print('stones', len(stage), flush=True)
    timber = side_stage(-1) + side_stage(1)
    wild, ground = roots(), cave()
    suit, v, rest = jacket()
    hanging = bow() + cords(v, rest)
    for name, ps in (('stage', stage), ('timber', timber), ('roots', wild), ('ground', ground), ('hanging', hanging)): print(name, sum(sum(len(f) - 2 for f in p.f) for p in ps), flush=True)
    made = []
    for name, ps, size in (('stage', stage, 4096), ('timber', timber, 2048), ('roots', wild, 2048), ('ground', ground, 2048), ('bow', hanging, 2048)):
        o = together(name, ps)
        unwrap(o, 62, .0015)
        fine = [together('fine', carved)] if name == 'stage' else None
        bake(o, 'altar_' + name, size, fine, .02, small={'orm': 1024, 'normal': 2048}, two_sided=True)
        made.append(o)
        print('baked', name, flush=True)
    bake(suit, 'altar_suit', 2048, small={'orm': 1024}, two_sided=True)
    for o in [suit] + made: o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
    export(NAME, [suit] + made, 80)
look(NAME, VIEWS, LIGHTS, samples=40, only=ARGS[1].split(',') if len(ARGS) > 1 else None)
