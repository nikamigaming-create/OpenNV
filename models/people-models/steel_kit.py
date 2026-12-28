"""Steelwork for the vaults and the vat hall: things are drawn on a wall, a floor or a ceiling as if it lay flat before
you, bolted together from pressed panels, pipes, gratings and lamps, and shown in the colours the game gives them.

Metres, Z up, the front looks along -Y, which the export turns into +Z. This program keeps to the twelve small cores.
"""
import ctypes
import json

from nave_kit import *                                                        # noqa: F403
import nave_kit

if os.name == 'nt':
    _kernel = ctypes.WinDLL('kernel32')
    _kernel.GetCurrentProcess.restype = ctypes.c_void_p
    _kernel.SetProcessAffinityMask.argtypes = (ctypes.c_void_p, ctypes.c_size_t)
    _kernel.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint)
    _kernel.SetProcessAffinityMask(_kernel.GetCurrentProcess(), 0x0FFF0000)
    _kernel.SetPriorityClass(_kernel.GetCurrentProcess(), 0x4000)

with open(os.path.join(ROOT, 'runtime', 'config', 'classic-prop-models-v1.json'), encoding='utf-8') as _file:
    _recipe = json.load(_file)
FINISHES = _recipe.get('Finishes') or _recipe['finishes']
linear = lambda c: tuple((v / 255 / 12.92 if v <= 10 else ((v / 255 + .055) / 1.055) ** 2.4) for v in c)
COLOURS.update({name: linear(q['Colour']) for name, q in FINISHES.items()})
CHANCE = np.random.default_rng(13)


# ---------------------------------------------------------------------------------------------------------------------
# Where things are put.
# ---------------------------------------------------------------------------------------------------------------------

class On:
    """Everything put inside this block is drawn in the frame of a surface: x along it, y up it, z out of it."""

    def __init__(self, origin, along=(1, 0, 0), up=(0, 0, 1)):
        u, v = np.asarray(along, float), np.asarray(up, float)
        self.turn, self.origin = np.stack([u / np.linalg.norm(u), v / np.linalg.norm(v), np.cross(u, v) / np.linalg.norm(np.cross(u, v))], 1), np.asarray(origin, float)

    def __enter__(self):
        self.mark = len(PARTS)

    def __exit__(self, *_):
        for i in range(self.mark, len(PARTS)):
            p, *rest = PARTS[i]
            PARTS[i] = (p @ self.turn.T + self.origin, *rest)


LEVEL = [0]                                                                   # 0 for what the camera comes near, 1 in the middle, 2 far away, 3 too far for small bolts
_box = box


def box(centre, half, material, turn=None, chamfer=.03, floor=True):          # noqa: F811
    if LEVEL[0] < 2:
        return _box(centre, half, material, turn, chamfer, floor)
    p = np.array([(x, y, z) for z in (-1, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], float) * half
    if turn is not None:
        p = p @ np.asarray(turn, float).T
    put(p + np.asarray(centre, float), [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], material, crease=20)


FLOOR = dict(along=(1, 0, 0), up=(0, 1, 0))


def rounded(wide, high, r, steps=3, at=(0, 0)):
    """The corners of a rounded rectangle, counter-clockwise."""
    r = min(r, wide / 2 - 1e-4, high / 2 - 1e-4)
    out = []
    for cx, cy, a in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for t in np.radians(np.linspace(a, a + 90, steps + 1)):
            out.append((at[0] + cx * (wide / 2 - r) + r * math.cos(t), at[1] + cy * (high / 2 - r) + r * math.sin(t)))
    return np.array(out)


def pressed(at, wide, high, steps, material, corner=.03, segments=3, crease=40, back=False):
    """A pressed plate: steps are how far in from the outline and how far out of the wall."""
    segments = max(1, segments - LEVEL[0])
    loft([np.c_[rounded(wide - 2 * i, high - 2 * i, max(corner - i * .6, .004), segments, at), np.full(4 * (segments + 1), z)] for i, z in steps], material, back, True, crease=crease)


def sheet(loops, low, high, material, crease=30):
    """A flat piece with a drawn outline and holes, lying on the surface."""
    mark = len(PARTS)
    plate(loops, -high, -low, material, crease)
    for i in range(mark, len(PARTS)):
        p, *rest = PARTS[i]
        PARTS[i] = (np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1), *rest)


def ribbon(points, wide):
    """The outline of a stroke of paint along a line."""
    p = np.asarray(points, float)
    way = np.gradient(p, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    side = np.stack([-way[:, 1], way[:, 0]], 1) * wide / 2
    return np.concatenate([p + side, (p - side)[::-1]])


def numeral(digit, high):
    """Our own broad painted figures, one high and centred: only those that are needed. Gives the strokes."""
    if digit == '1':
        shapes = [np.array([(-.02, -.5), (.16, -.5), (.16, .5), (.0, .5), (-.2, .36), (-.2, .2), (-.02, .29)])]
    elif digit == '3':
        upper = [(math.cos(a) * .17, .235 + math.sin(a) * .175) for a in np.radians(np.linspace(150, -90, 17))] + [(-.07, .06)]
        lower = [(-.07, .0)] + [(math.cos(a) * .195, -.215 + math.sin(a) * .215) for a in np.radians(np.linspace(90, -152, 18))]
        shapes = [ribbon(upper, .165), ribbon(lower, .165)]
    return [shape * high for shape in shapes]


def bolt(at, r=.012, high=.008, material='steel', sides=6, base=0.):
    if LEVEL[0] == 3 and r < .012:
        return
    x, y = at
    profile = [(r, base - .001), (r, base + high * .7), (r * .78, base + high)] if LEVEL[0] == 0 else [(r, base - .001), (r * .86, base + high)]
    turned_shaft((x, y), profile, sides if LEVEL[0] < 2 else 4, material, turn=CHANCE.uniform(0, 1), crease=25)


def rivets(points, r=.007, material='steel', base=0.):
    for q in points:
        turned_shaft(q, [(r, base - .001), (r * .75, base + r * .5), (r * .2, base + r * .66)], 6, material, turn=CHANCE.uniform(0, 1), crease=70)


def pipe(points, r, material, sides=10, bend=.12, steps=5, crease=60, up=(0, 0, 1)):
    """A pipe through points, its corners bent in an arc."""
    p = [np.asarray(q, float) for q in points]
    out = [p[0]]
    for a, b, c in zip(p[:-2], p[1:-1], p[2:]):
        u, v = (a - b), (c - b)
        t = min(bend, np.linalg.norm(u) * .49, np.linalg.norm(v) * .49)
        u, v = b + u / np.linalg.norm(u) * t, b + v / np.linalg.norm(v) * t
        out += [(1 - s) ** 2 * u + 2 * s * (1 - s) * b + s * s * v for s in np.linspace(0, 1, steps + 1)]
    out.append(p[-1])
    tube(np.array(out), r, material, sides, up)
    return np.array(out)


def ring_on(centre, way, r_in, r_out, long, material, sides=12, bolts=0):
    """A collar round a pipe."""
    way = np.asarray(way, float) / np.linalg.norm(way)
    u = np.cross(way, (0, 0, 1.) if abs(way[2]) < .9 else (1., 0, 0))
    v = np.cross(way, u / np.linalg.norm(u))
    with On(np.asarray(centre) - way * long / 2, np.cross(v, way), v):
        e = min(.006, long * .25)
        turned_shaft((0, 0), [(r_in, 0), (r_out - e, 0), (r_out, e), (r_out, long - e), (r_out - e, long), (r_in, long)], sides, material, end=False, crease=30)
        for k in range(bolts):
            a = 2 * math.pi * (k + .5) / bolts
            bolt(((r_in + r_out) / 2 * math.cos(a), (r_in + r_out) / 2 * math.sin(a)), (r_out - r_in) * .22, .010, 'steel', 6, long)


def wheel(at, r, material, thick=.011, spokes=4, base=.0, high=.07):
    """A hand wheel on a stem that sticks out of the surface."""
    x, y = at
    turned_shaft((x, y), [(thick * 1.6, base), (thick * 1.2, base + .012), (thick * .8, base + .015), (thick * .8, base + high), (thick * 1.9, base + high + .002), (thick * 1.9, base + high + .02), (thick * .9, base + high + .028)], 8, 'steel')
    a = np.linspace(0, 2 * math.pi, 20, endpoint=False)
    tube(np.c_[x + r * np.cos(a), y + r * np.sin(a), np.full(20, base + high)], thick, material, 7, closed=True)
    for k in range(spokes):
        t = 2 * math.pi * (k + .3) / spokes
        tube([(x, y, base + high + .008), (x + r * math.cos(t), y + r * math.sin(t), base + high)], thick * .62, material, 5)


def chips(count, low, high, out, material='steel', size=.02, edges=True, seed=0):
    """Where the paint has gone: small ragged spots, most of them along the edges of a plate."""
    count = (count, count // 2, 0, 0)[LEVEL[0]]
    pick = np.random.default_rng(abs(seed) + int(1000 * abs(low[0] + 3 * low[1] + 7 * high[0])))
    low, high = np.asarray(low, float), np.asarray(high, float)
    for _ in range(count):
        t = pick.uniform(0, 1, 2)
        if edges:
            t[pick.integers(2)] = pick.choice((0., 1.)) + pick.normal(0, .012)
        c = low + (high - low) * np.clip(t, 0, 1)
        n, a0 = pick.integers(5, 8), pick.uniform(0, 6.28)
        a = a0 + 2 * math.pi * (np.arange(n) + pick.uniform(-.3, .3, n)) / n
        r = size * pick.uniform(.25, 1) ** 1.5 * pick.uniform(.45, 1.1, n)
        lean = pick.uniform(0, 3.14)
        q = np.c_[np.cos(a) * r * 1.6, np.sin(a) * r * .6] @ np.array([[math.cos(lean), math.sin(lean)], [-math.sin(lean), math.cos(lean)]])
        q = np.clip(c + q, low, high)
        put(np.c_[q, np.full(n, out + .0014)], [tuple(range(n))], material, toward=(c[0], c[1], out + 50))


def scratches(count, low, high, out, material='steel', long=.25, slope=.12, seed=0):
    count = (count, count // 2, 0, 0)[LEVEL[0]]
    pick = np.random.default_rng(abs(seed) + int(1000 * abs(low[0] + 5 * high[1])))
    for _ in range(count):
        x, y = pick.uniform(low[0], high[0]), pick.uniform(low[1], high[1])
        d, k, w = long * pick.uniform(.2, 1) ** 2, pick.normal(0, slope), pick.uniform(.0007, .0022)
        x1 = min(x + d, high[0])
        y1, m = np.clip(y + k * d, low[1], high[1]), pick.uniform(-.01, .01)
        z = out + .0014
        xm = (x + x1) / 2
        put([(x, y, z), (xm, (y + y1) / 2 + m - w, z), (x1, y1, z), (xm, (y + y1) / 2 + m + w, z)], [(0, 1, 2, 3)], material, toward=(xm, y, out + 50))


def corrugated(x0, x1, y0, y1, depth, ribs, material, rows=3, base=0.):
    """A sheet with upright pressed ribs, rounded at their shoulders, closed at its ends."""
    pitch = (x1 - x0) / ribs
    section = [(x0, base)]
    for i in range(ribs):
        s = x0 + i * pitch
        section += [(s + pitch * a, base + depth * b) for a, b in ((.19, 0), (.32, 1), (.68, 1), (.81, 0)) if LEVEL[0]] or [(s + pitch * a, base + depth * b) for a, b in ((.18, 0), (.235, .12), (.30, .88), (.36, 1), (.64, 1), (.70, .88), (.765, .12), (.82, 0))]
    section.append((x1, base))
    section = np.array(section)
    n, ys = len(section), np.linspace(y0, y1, max(1 if LEVEL[0] == 3 else 2, rows - 2 * LEVEL[0]) + 1)
    lip = .007
    levels = [(y0, 0), (y0 + lip, 1), *((y, 1) for y in ys[1:-1]), (y1 - lip, 1), (y1, 0)]
    p = [(x, y, base + (z - base) * k) for y, k in levels for x, z in section]
    f = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(len(levels) - 1) for j in range(n - 1)]
    put(p, f, material, crease=50)


# Upright stencil letters, drawn with straight strokes on a field three wide and five high.
LETTERS = {
    'A': '00-04-15-24-20 02-22', 'B': '00-05-15-24-13-22-11-10-00 03-13', 'C': '24-15-05-00-10-21', 'D': '00-05-15-24-21-10-00', 'E': '25-05-00-20 03-13', 'F': '25-05-00 03-13',
    'G': '24-15-05-00-10-21-22-12', 'H': '00-05 20-25 03-23', 'I': '10-15', 'J': '25-20-00-01', 'K': '00-05 25-03-20', 'L': '05-00-20', 'M': '00-05-13-25-20', 'N': '00-05-20-25', 'O': '00-05-25-20-00',
    'P': '00-05-15-24-13-03', 'R': '00-05-15-24-13-03 13-20', 'S': '25-05-03-23-20-00', 'T': '05-25 15-10', 'U': '05-00-20-25', 'V': '05-10-25', 'W': '05-00-12-20-25', 'X': '00-25 05-20', 'Y': '05-13-25 13-10',
    '0': '00-05-25-20-00', '1': '04-15-10', '2': '05-25-23-03-00-20', '3': '05-25-20-00 03-23', '4': '05-03-23 25-20', '5': '25-05-03-23-20-00', '6': '25-05-00-20-23-03', '7': '05-25-10', '8': '00-05-25-20-00 03-23',
    '9': '23-03-05-25-20-00', '-': '03-23', '.': '10-10', ' ': ''}


def lettering(words, at, high, base, material='ad_black', weight=.13, middle=False, thick=0.):
    """Painted or raised words, starting at a place."""
    pitch, t = high * .62, high * weight
    x0, y0 = at
    if middle:
        x0 -= pitch * len(words) / 2
    z = base + max(thick, .0016 * min(1, high / .05))
    for i, letter in enumerate(words):
        for line in LETTERS[letter].split():
            p = [np.array([x0 + i * pitch + int(q[0]) * high * .21, y0 + int(q[1]) * high * .2]) for q in line.split('-')]
            for a, b in zip(p[:-1], p[1:]):
                way = (b - a) / max(np.linalg.norm(b - a), 1e-9)
                side = np.array([-way[1], way[0]]) * t / 2
                a, b = a - way * t * .42, b + way * t * .42
                q = [a - side, b - side, b + side, a + side]
                if thick:
                    put([(*c, z) for c in q] + [(*c, base) for c in q], [(0, 1, 2, 3), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3)], material, crease=20)
                else:
                    put([(*c, z) for c in q], [(0, 1, 2, 3)], material, toward=(*a, z + 50))


def grating(x0, x1, y0, y1, each=.0335, cross=.10, deep=.030, top=0.):
    """A steel grating: flat bars along the way, thin rods across, a rim round it."""
    m = (y0 + y1) / 2
    for x in np.arange(x0 + .016, x1, each):
        a = .0022
        p = [(x - a, v, top + z) for v in (y0 + .02, y1 - .02) for z in (0, -deep)] + [(x + a, v, top + z) for v in (y0 + .02, y1 - .02) for z in (0, -deep)]
        put(p, [(0, 4, 6, 2), (0, 2, 3, 1), (4, 5, 7, 6)], 'steel_dark', away=(x, m, top - deep * .7), crease=20)
    for v in np.arange(y0 + .07, y1 - .03, cross):
        put([(x0, v - .003, top - .002), (x1, v - .003, top - .002), (x1, v + .003, top - .002), (x0, v + .003, top - .002), (x0, v - .003, top - .012), (x1, v - .003, top - .012)], [(0, 1, 2, 3), (4, 5, 1, 0)], 'steel_dark', away=((x0 + x1) / 2, v, top - .05), crease=20)
    for v in (y0 + .012, y1 - .012):
        box(((x0 + x1) / 2, v, top - deep * .6), ((x1 - x0) / 2, .010, deep * .6), 'steel_dark', chamfer=.003)
    for x in (x0 + .004, x1 - .004):
        box((x, m, top - deep * .6), (.006, (y1 - y0) / 2, deep * .6), 'steel_dark', chamfer=.002)


def inset(loop, d):
    """A closed outline drawn in by a distance."""
    p = np.asarray(loop, float)
    a, b = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
    a, b = (q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9) for q in (a, b))
    na, nb = np.stack([-a[:, 1], a[:, 0]], 1), np.stack([-b[:, 1], b[:, 0]], 1)
    return p + (na + nb) / np.maximum(1 + (na * nb).sum(1), .3)[:, None] * d


def skin(rings, material, toward=None, away=None, around=True, crease=40):
    """Joins rings to an open surface that is seen from the given side."""
    rings = np.asarray(rings, float)
    n, m = rings.shape[:2]
    put(rings.reshape(-1, 3), [(i * m + k, i * m + (k + 1) % m, (i + 1) * m + (k + 1) % m, (i + 1) * m + k) for i in range(n - 1) for k in range(m if around else m - 1)], material, away, toward, crease)


def ragged(p, size, high, seed=0.):
    """Natural roughness in several sizes."""
    return sum(ruinkit.noise3(np.asarray(p) + seed + 7. * k, size / 2 ** k) / 1.8 ** k for k in range(4)) * high


# ---------------------------------------------------------------------------------------------------------------------
# Pictures in the game's colours.
# ---------------------------------------------------------------------------------------------------------------------

CLEAR_GLASS = {}                                                              # what one can look through, for the pictures
GLOWS = {}                                                                    # what else shines, for the pictures: colour and strength


def dress():
    for m in bpy.data.materials:
        if not m.use_nodes or 'Principled BSDF' not in m.node_tree.nodes or m.name in ('ground',):
            continue
        tree = m.node_tree
        new, link, surface = tree.nodes.new, tree.links.new, tree.nodes['Principled BSDF']
        if m.name in CLEAR_GLASS:
            surface.inputs['Alpha'].default_value, surface.inputs['Roughness'].default_value = CLEAR_GLASS[m.name], .04
            m.surface_render_method = 'BLENDED'
            continue
        if m.name in GLOWS:
            colour, power = GLOWS[m.name]
            surface.inputs['Emission Color'].default_value, surface.inputs['Emission Strength'].default_value = (*colour, 1), power
            continue
        plain_name = m.name.split('.')[0]                                     # what follows the point only tells parts apart, as in the game
        if plain_name not in FINISHES:
            continue
        q = FINISHES[plain_name]
        paint, split = new('ShaderNodeVertexColor'), new('ShaderNodeSeparateColor')
        link(paint.outputs[0], split.inputs[0])
        spot = new('ShaderNodeNewGeometry').outputs['Position']

        def grain(size, detail=6.):
            node = new('ShaderNodeTexNoise')
            node.inputs['Scale'].default_value, node.inputs['Detail'].default_value = size, detail
            link(spot, node.inputs['Vector'])
            return node.outputs[0]

        def sums(kind, a, b=0.):
            node = new('ShaderNodeMath')
            node.operation = kind
            for i, value in enumerate((a, b)):
                if isinstance(value, (int, float)):
                    node.inputs[i].default_value = value
                else:
                    link(value, node.inputs[i])
            return node.outputs[0]

        def mix(t, a, b):
            node = new('ShaderNodeMix')
            node.data_type = 'RGBA'
            link(t, node.inputs[0]) if not isinstance(t, float) else None
            for i, value in ((6, a), (7, b)):
                if isinstance(value, tuple):
                    node.inputs[i].default_value = (*value, 1)
                else:
                    link(value, node.inputs[i])
            return node.outputs[2]
        fine, broad = grain(38), grain(3.1)
        base = COLOURS[m.name]
        ramp = lambda v, a, b: sums('MINIMUM', sums('MAXIMUM', sums('DIVIDE', sums('SUBTRACT', v, a), b - a), 0.), 1.)
        body = mix(ramp(broad, .35, .7), tuple(c * .74 for c in base), tuple(min(1, c * 1.12) for c in base))
        worn = sums('MULTIPLY', ramp(sums('ADD', split.outputs[1], sums('MULTIPLY', sums('SUBTRACT', fine, .5), 1.1)), .62, .8), float(q.get('Wear', 0)))
        bare = tuple(min(1, .55 * c + .20) for c in base)
        body = mix(worn, body, bare)
        dark = new('ShaderNodeVectorMath')
        dark.operation = 'SCALE'
        link(body, dark.inputs[0])
        link(sums('ADD', .42, sums('MULTIPLY', split.outputs[0], .58)), dark.inputs['Scale'])
        link(dark.outputs[0], surface.inputs['Base Color'])
        surface.inputs['Metallic'].default_value = float(q.get('Metallic', 0))
        link(sums('ADD', float(q.get('Roughness', .8)) - .08, sums('MULTIPLY', fine, .2)), surface.inputs['Roughness'])
        bump = new('ShaderNodeBump')
        bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .18, .006
        link(fine, bump.inputs['Height'])
        link(bump.outputs[0], surface.inputs['Normal'])


def photograph(title, views, lamps=(), sky=(.5, .55, .6), power=.05, exposure=0., samples=32):
    """A view: eye and aim in the game's own directions (Y up, Z to the front), upright angle of view, size. Lamps: place, watts, colour, size."""
    if 'renders' not in ARGUMENTS:
        return
    asked = ARGUMENTS[ARGUMENTS.index('renders') + 1:]
    asked = asked[0].split(',') if asked else list(views)
    dress()
    scene = bpy.context.scene
    scene.render.engine, scene.eevee.taa_render_samples, scene.eevee.use_raytracing = 'BLENDER_EEVEE', samples, True
    if 'cycles' in ARGUMENTS:                                                 # slower, but free of the quick engine's faults in shadows
        scene.render.engine, scene.cycles.samples, scene.cycles.device, scene.cycles.use_denoising = 'CYCLES', 48, 'CPU', True
        scene.render.resolution_percentage = 50
    scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = 'AgX', 'AgX - Medium High Contrast', exposure
    scene.render.image_settings.file_format, scene.render.image_settings.quality = 'JPEG', 90
    scene.world = bpy.data.worlds.new('sky')
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes['Background']
    background.inputs[0].default_value, background.inputs[1].default_value = (*sky, 1), power
    game = lambda p: Vector((p[0], -p[2], p[1]))
    for place, watts, colour, size in lamps:
        lamp = bpy.data.lights.new('lamp', 'POINT')
        lamp.energy, lamp.color, lamp.shadow_soft_size = watts, colour, size
        thing = bpy.data.objects.new('lamp', lamp)
        thing.location = game(place)
        bpy.context.collection.objects.link(thing)
    camera = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    camera.data.sensor_fit, camera.data.clip_start = 'VERTICAL', .01
    for name in asked:
        eye, look, angle, size = views[name]
        camera.data.angle, camera.location = math.radians(angle), game(eye)
        camera.rotation_euler = (game(look) - game(eye)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = os.path.join(PICTURES, f'{title}_{name}.jpg')
        bpy.ops.render.render(write_still=True)
