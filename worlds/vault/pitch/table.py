"""A tabletop America: the plan for one land from coast to coast, as a scale model on a workbench.

blender -b --factory-startup -t 14 -P table.py -- still <frame> <picture.png> [width] [samples]
blender -b --factory-startup -t 14 -P table.py -- film <film.mp4> [width] [samples] [first last]
Everything is drawn here from numbers. Nothing comes from a game.
"""
import bpy, math, sys
import numpy as np
from mathutils import Vector

RATE, LAST = 24, 336
SCALE = 17.5          # how large the country lies on the table
FINE = SCALE / 26     # hills were first shaped for a larger table
random = np.random.default_rng(76)
scene = bpy.context.scene


# ------------------------------------------------------------ the country

OUTLINE = [(-124.7,48.4),(-123.0,48.3),(-122.8,49),(-95.2,49),(-94.6,48.7),(-92,48.3),(-89.6,48),(-92,46.7),(-90,46.7),(-88.4,47.4),(-87.6,46.6),
    (-85,46.7),(-84.4,46.4),(-84.7,45.8),(-87,45.8),(-87.9,44.7),(-87.6,43),(-87.7,41.8),(-86.9,41.7),(-86.3,42.6),(-86.4,43.9),(-85.5,45),(-84.7,45.7),
    (-83.4,45.1),(-83.6,43.9),(-82.5,43.8),(-82.5,42.8),(-83.2,42),(-81.5,41.6),(-79,42.7),(-79,43.3),(-76.5,43.5),(-76,44.2),(-74.8,45),(-71.5,45),
    (-70.3,45.9),(-69.2,47.4),(-68,47.2),(-67.8,45.7),(-67,44.8),(-69,44),(-70.7,43),(-70.7,42),(-70,41.8),(-71.5,41.4),(-73.7,41),(-72,41.1),(-74,40.5),
    (-74.2,39.6),(-75,38.9),(-75.5,39.4),(-75.1,38.3),(-76,37.1),(-76.2,38.6),(-76.4,37),(-75.7,35.5),(-76.6,34.7),(-78,33.9),(-79.3,33.1),(-81,31.9),
    (-81.4,30.6),(-80.5,28.3),(-80.1,26.5),(-80.5,25.2),(-81.7,25.9),(-82.8,27.8),(-82.8,29.2),(-84.1,30),(-85.4,29.7),(-87.5,30.3),(-89.4,30.3),
    (-89.2,29.2),(-91,29.2),(-93.8,29.7),(-95,29.2),(-97.2,27.7),(-97.2,25.9),(-99.2,26.5),(-100.6,28.6),(-102.5,29.7),(-103.2,29),(-104.6,29.7),
    (-106.5,31.8),(-108.2,31.8),(-108.2,31.3),(-111,31.3),(-114.8,32.5),(-117.1,32.5),(-118.4,33.8),(-120.5,34.5),(-121.9,36.6),(-122.5,37.8),
    (-123.8,39.3),(-124.4,40.4),(-124.1,41.9),(-124.5,42.8),(-124,44.8),(-124,46.2)]


def lay(lon, lat):
    """From the globe to the table: the usual equal-area view of the country, a hand's breadth to a day's drive."""
    lon, lat = np.radians(np.asarray(lon, float)), np.radians(np.asarray(lat, float))
    low, high = np.radians(29.5), np.radians(45.5)
    n = (np.sin(low) + np.sin(high)) / 2
    c = np.cos(low) ** 2 + 2 * n * np.sin(low)
    r, r0 = np.sqrt(c - 2 * n * np.sin(lat)) / n, np.sqrt(c - 2 * n * np.sin(np.radians(38))) / n
    turn = n * (lon - np.radians(-96))
    return r * np.sin(turn) * SCALE, (r0 - r * np.cos(turn)) * SCALE


def clouds(across, along, size, seed, octaves=5):
    """Smooth random hills between nought and one."""
    grid = np.random.default_rng(seed)
    total, weight, sum_ = np.zeros_like(across), 1., 0.
    for _ in range(octaves):
        field = grid.random((64, 64))
        u, v = across / size % 64, along / size % 64
        i, j = u.astype(int), v.astype(int)
        s, t = u - i, v - j
        s, t = s * s * (3 - 2 * s), t * t * (3 - 2 * t)
        a = field[j % 64, i % 64] * (1 - s) + field[j % 64, (i + 1) % 64] * s
        b = field[(j + 1) % 64, i % 64] * (1 - s) + field[(j + 1) % 64, (i + 1) % 64] * s
        total += (a * (1 - t) + b * t) * weight
        sum_ += weight
        weight *= .5
        size *= .5
    return total / sum_


def inside(x, y, ring):
    result = np.zeros(x.shape, bool)
    for (x0, y0), (x1, y1) in zip(ring, np.roll(ring, -1, 0)):
        crosses = (y0 > y) != (y1 > y)
        with np.errstate(divide='ignore', invalid='ignore'):
            result ^= crosses & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return result


def near(x, y, way):
    """How far each point lies from a line through the given places."""
    best = np.full(x.shape, 1e9)
    points = np.stack(lay(*np.array(way).T), 1)
    for a, b in zip(points[:-1], points[1:]):
        d = b - a
        t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d), 0, 1)
        best = np.minimum(best, np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]))
    return best


RANGES = [([(-122,48.8),(-121.8,45),(-122,42),(-121,40)], .38, .62), ([(-120.5,39.5),(-118.6,36.8),(-118,35.5)], .32, .78),
    ([(-115,48.5),(-113,45.5),(-110,43.5),(-107,40),(-105.8,38),(-105.7,35.8)], .85, .72), ([(-112,41),(-111.5,38)], .4, .45),
    ([(-84.5,34.8),(-82,36.5),(-80,38.5),(-77.5,40.8),(-74.5,42.5),(-71.5,44.2)], .5, .3), ([(-94.5,35.6),(-92,36.8)], .45, .13)]


def ground(x, y):
    rough = clouds(x + 40, y + 40, .7, 3)
    ridge = 1 - np.abs(2 * clouds(x + 11, y + 70, .42, 8) - 1)
    high = .07 * rough
    for way, wide, tall in RANGES:
        high = high + .72 * tall * np.exp(-(near(x, y, way) / (wide * FINE)) ** 2) * (.25 + 1.0 * ridge ** 2)
    return high + .035 * clouds(x, y, .16, 21)


SHORE = np.stack(lay(*np.array(OUTLINE).T), 1)


def high_at(lon, lat):
    x, y = lay(lon, lat)
    return float(x), float(y), float(ground(np.array([x]), np.array([y]))[0])


# ------------------------------------------------------------ paint and wood

def paint(name, colour, rough=.7, metal=0., glow=0., grain=0., scale=40.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*colour, 1)
    b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value = rough, metal
    if glow:
        b.inputs['Emission Color'].default_value = (*colour, 1)
        b.inputs['Emission Strength'].default_value = glow
    if grain:
        n, bump = nodes.new('ShaderNodeTexNoise'), nodes.new('ShaderNodeBump')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = scale, 8
        bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = grain, .02
        links.new(n.outputs[0], bump.inputs['Height'])
        links.new(bump.outputs[0], b.inputs['Normal'])
    return m


def soil():
    m = paint('Soil', (.3, .25, .18), .92, grain=.6, scale=55)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    colour = nodes.new('ShaderNodeVertexColor')
    colour.layer_name = 'Soil'
    links.new(colour.outputs[0], nodes['Principled BSDF'].inputs['Base Color'])
    return m


def planks():
    m = paint('Bench', (.09, .045, .022), .42)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    place, scale = nodes.new('ShaderNodeTexCoord'), nodes.new('ShaderNodeMapping')
    scale.inputs['Scale'].default_value = (.10, 1.5, 1)
    n, ramp, bump = nodes.new('ShaderNodeTexNoise'), nodes.new('ShaderNodeValToRGB'), nodes.new('ShaderNodeBump')
    n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Distortion'].default_value = 3, 10, .7
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (.028, .013, .007, 1), (.17, .085, .04, 1)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .3, .72
    bump.inputs['Strength'].default_value = .15
    links.new(place.outputs['Object'], scale.inputs[0])
    links.new(scale.outputs[0], n.inputs['Vector'])
    links.new(n.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], nodes['Principled BSDF'].inputs['Base Color'])
    links.new(n.outputs[0], bump.inputs['Height'])
    links.new(bump.outputs[0], nodes['Principled BSDF'].inputs['Normal'])
    return m


def thing(name, points, faces, material, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in points], [], [tuple(map(int, f)) for f in faces])
    me.materials.append(material)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


def land():
    step = .018
    xs, ys = np.arange(SHORE[:, 0].min() - .1, SHORE[:, 0].max() + .1, step), np.arange(SHORE[:, 1].min() - .1, SHORE[:, 1].max() + .1, step)
    x, y = np.meshgrid(xs, ys)
    wobble = .09
    on = inside(x + (clouds(x, y, .3, 5) - .5) * wobble, y + (clouds(x, y, .3, 6) - .5) * wobble, SHORE)
    z = np.where(on, ground(x, y) + .13, -.12)
    wide = on.copy()
    for _ in range(1):
        wide |= np.roll(wide, 1, 0) | np.roll(wide, -1, 0) | np.roll(wide, 1, 1) | np.roll(wide, -1, 1)
    number = np.full(x.shape, -1)
    number[wide] = np.arange(wide.sum())
    whole = wide[:-1, :-1] & wide[1:, :-1] & wide[:-1, 1:] & wide[1:, 1:]
    faces = np.stack([number[:-1, :-1], number[:-1, 1:], number[1:, 1:], number[1:, :-1]], -1)[whole]
    o = thing('Land', np.stack([x, y, z], -1)[wide], faces, soil(), smooth=True)
    bare = z
    x, y = x / FINE, y / FINE
    west = 1 / (1 + np.exp((x + 1.6 + 1.2 * (clouds(x, y, 1.3, 31) - .5)) / .9))
    dry = np.array([.50, .27, .13])[None, None] * (.75 + .5 * clouds(x, y, .5, 12))[..., None]
    green = np.array([.12, .165, .065])[None, None] * (.65 + .8 * clouds(x, y, .35, 14))[..., None]
    wheat = np.array([.46, .36, .15])[None, None] * (.75 + .5 * clouds(x, y, .22, 15))[..., None]
    plains = np.exp(-((x + .8) / 1.9) ** 2)[..., None]
    colour = dry * west[..., None] + green * (1 - west[..., None])
    colour = colour * (1 - .8 * plains) + wheat * .8 * plains
    north = np.clip((y - 1.6) / 2.2, 0, 1)[..., None] * west[..., None]
    colour = colour * (1 - .55 * north) + green * .55 * north
    rock = np.clip((bare - .34) / .16, 0, 1)[..., None]
    colour = colour * (1 - rock) + np.array([.17, .145, .125]) * rock
    snow = np.clip((bare - .56 + .12 * clouds(x, y, .2, 44)) / .10, 0, 1)[..., None]
    colour = colour * (1 - snow) + np.array([.72, .74, .76]) * snow
    burnt = np.clip((clouds(x, y, .7, 52) - .60) / .12, 0, 1)[..., None] * .55
    colour = colour * (1 - burnt) + np.array([.035, .03, .027]) * burnt
    layer = o.data.color_attributes.new('Soil', 'FLOAT_COLOR', 'POINT')
    layer.data.foreach_set('color', np.c_[colour[wide], np.ones(wide.sum())].astype('f').ravel())


def slab(name, size, at, material, bevel=.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    o = bpy.context.object
    o.name, o.scale = name, size
    bpy.ops.object.transform_apply(location=False, rotation=False)
    if bevel:
        b = o.modifiers.new('Edge', 'BEVEL')
        b.width, b.segments = bevel, 4
    o.data.materials.append(material)
    return o


# ------------------------------------------------------------ towns, landmarks, roads

class Kit:
    """Many small solids gathered into one object."""
    def __init__(self): self.points, self.faces = [], []

    def ring(self, at, rows, sides=12, turn=0.):
        start = len(self.points)
        for radius, height in rows:
            for k in range(sides):
                a = turn + 2 * math.pi * k / sides
                self.points.append((at[0] + radius * math.cos(a), at[1] + radius * math.sin(a), at[2] + height))
        for r in range(len(rows) - 1):
            for k in range(sides):
                a, b = start + r * sides + k, start + r * sides + (k + 1) % sides
                self.faces.append((a, b, b + sides, a + sides))
        self.faces.append(tuple(start + (len(rows) - 1) * sides + k for k in range(sides)))

    def box(self, at, size, turn=0., lean=0.):
        start = len(self.points)
        c, s = math.cos(turn), math.sin(turn)
        for h in (0, 1):
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                u, v = a * size[0] / 2 + lean * h * size[2], b * size[1] / 2
                self.points.append((at[0] + u * c - v * s, at[1] + u * s + v * c, at[2] + h * size[2]))
        i = start
        self.faces += [(i, i + 1, i + 5, i + 4), (i + 1, i + 2, i + 6, i + 5), (i + 2, i + 3, i + 7, i + 6), (i + 3, i, i + 4, i + 7), (i + 4, i + 5, i + 6, i + 7)]

    def roof(self, at, size, turn=0.):
        start = len(self.points)
        c, s = math.cos(turn), math.sin(turn)
        for a, b, h in ((-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0), (-1, 0, 1), (1, 0, 1)):
            u, v = a * size[0] / 2, b * size[1] / 2
            self.points.append((at[0] + u * c - v * s, at[1] + u * s + v * c, at[2] + h * size[2]))
        i = start
        self.faces += [(i, i + 1, i + 5, i + 4), (i + 2, i + 3, i + 4, i + 5), (i + 1, i + 2, i + 5), (i + 3, i, i + 4)]

    def done(self, name, material, smooth=False): return thing(name, self.points, self.faces, material, smooth)


def town(kits, lon, lat, count, spread, tall):
    """Ruined blocks, taller towards the middle, some of them leaning, a few windows still lit."""
    x0, y0 = map(float, lay(lon, lat))
    for _ in range(count):
        a, d = random.uniform(0, 2 * math.pi), abs(random.normal(0, spread))
        x, y = x0 + d * math.cos(a), y0 + d * math.sin(a)
        if not inside(np.array([x]), np.array([y]), SHORE)[0]:
            continue
        z = float(ground(np.array([x]), np.array([y]))[0]) + .115
        high = random.uniform(.02, .05) + tall * math.exp(-(d / spread * 1.2) ** 2) * random.uniform(.25, 1)
        wide = random.uniform(.022, .05)
        kits[random.integers(3)].box((x, y, z), (wide, wide * random.uniform(.6, 1.3), high), random.integers(4) * .2, random.choice([0, 0, 0, .12]))
        if random.random() < .3:
            kits[3].box((x, y - wide * .52, z + high * random.uniform(.3, .8)), (wide * .35, .004, .007), 0)


def curve(name, places, material, thick, lift=.155, dense=26):
    """A road that hugs the hills between its places."""
    points = np.stack(lay(*np.array(places).T), 1)
    way = []
    for i in range(len(points) - 1):
        p = [points[max(0, i - 1)], points[i], points[i + 1], points[min(len(points) - 1, i + 2)]]
        for t in np.linspace(0, 1, dense, endpoint=i == len(points) - 2):
            way.append(.5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t * t + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t ** 3))
    way = np.array(way)
    z = ground(way[:, 0], way[:, 1]) + lift
    c = bpy.data.curves.new(name, 'CURVE')
    c.dimensions, c.bevel_depth, c.bevel_resolution = '3D', thick, 2
    s = c.splines.new('POLY')
    s.points.add(len(way) - 1)
    s.points.foreach_set('co', np.c_[way, z, np.ones(len(way))].astype('f').ravel())
    c.materials.append(material)
    o = bpy.data.objects.new(name, c)
    scene.collection.objects.link(o)
    return o


def words(text, lon, lat, size, material, up=.3, shift=(0, 0), start=None):
    """A brass sign standing on the map, leaning back so that it reads from above."""
    x, y, z = high_at(lon, lat)
    c = bpy.data.curves.new(text, 'FONT')
    c.body, c.size, c.align_x, c.extrude, c.bevel_depth = text, size, 'CENTER', .012, .003
    c.font = FONT
    c.materials.append(material)
    o = bpy.data.objects.new('Sign ' + text, c)
    o.location, o.rotation_euler = (x + shift[0], y + shift[1], z + up), (math.radians(58), 0, 0)
    scene.collection.objects.link(o)
    if start:
        reveal(o, start)
    return o


def reveal(o, frame):
    whole = o.scale.copy()
    o.scale = (.001, .001, .001)
    o.keyframe_insert('scale', frame=frame)
    o.scale = whole
    o.keyframe_insert('scale', frame=frame + 14)


def fade(material, keys):
    """Lights a road up and lets it go out again."""
    glow = material.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
    for frame, value in keys:
        glow.default_value = value
        glow.keyframe_insert('default_value', frame=frame)


def landmarks(stone, iron, wood, lamp):
    s, i, w, l = Kit(), Kit(), Kit(), Kit()
    # St. Louis: the great arch, still standing.
    x, y, z = high_at(-90.2, 38.63)
    legs = [(math.cos(t) * .26, math.sin(t) ** .8 * .50) for t in np.linspace(.02, math.pi - .02, 40)]
    for (a, h), (b, k) in zip(legs[:-1], legs[1:]):
        middle, tall = (a + b) / 2, abs(k - h) + .03
        i.box((x + middle, y + .12, z + .1 + min(h, k)), (abs(b - a) + .026, .03, tall))
    # The kennel: a long low house, a yard with posts, small huts.
    x, y, z = high_at(-93.4, 37.0)
    w.box((x, y, z + .11), (.34, .12, .085)); i.roof((x, y, z + .195), (.38, .16, .07))
    for k in range(5):
        w.box((x - .16 + .08 * k, y - .17, z + .11), (.05, .05, .04)); i.roof((x - .16 + .08 * k, y - .17, z + .15), (.06, .06, .03))
    for k in range(26):
        t = k / 26 * 4
        side, along = int(t), t % 1 - .5
        px, py = ((along * .5, .13), (.25, -along * .40 - .07), (-along * .5, -.27), (-.25, along * .40 - .07))[side]
        w.box((x + px, y + py, z + .10), (.008, .008, .06))
    l.box((x, y - .062, z + .13), (.03, .004, .035))
    # Brotherhood bunkers: a blast door in a mound, a mast with a lamp.
    for lon, lat in BUNKERS:
        x, y, z = high_at(lon, lat)
        s.ring((x, y, z + .08), [(.17, 0), (.155, .05), (.11, .085), (.0001, .1)], 20)
        i.box((x, y - .135, z + .10), (.11, .05, .085)); i.ring((x + .10, y + .05, z + .1), [(.006, 0), (.004, .34)], 6)
        i.box((x + .10, y + .05, z + .36), (.09, .006, .006)); l.ring((x + .10, y + .05, z + .44), [(.011, 0), (.011, .02)], 8)
        l.box((x, y - .163, z + .12), (.05, .004, .012))
    # New Vegas: one tall tower with a crown, lit.
    x, y, z = high_at(-115.1, 36.2)
    s.ring((x, y, z + .1), [(.035, 0), (.028, .42), (.075, .46), (.085, .50), (.06, .55), (.02, .57), (.006, .70)], 20)
    l.ring((x, y, z + .572), [(.078, 0), (.078, .012)], 20)
    # The capital: an obelisk and a broken dome.
    x, y, z = high_at(-77.0, 38.9)
    s.box((x + .13, y - .08, z + .1), (.032, .032, .36)); s.roof((x + .13, y - .08, z + .46), (.032, .032, .035))
    s.box((x - .08, y, z + .1), (.26, .11, .08)); s.ring((x - .08, y, z + .18), [(.05, 0), (.05, .05), (.046, .08), (.03, .115), (.008, .13)], 18)
    # The Master's coast: a cathedral with two spires.
    x, y, z = high_at(-118.0, 34.4)
    s.box((x, y, z + .1), (.10, .2, .11)); s.roof((x, y, z + .21), (.12, .2, .06), 0)
    for k in (-1, 1): s.ring((x + .06 * k, y - .1, z + .1), [(.022, 0), (.022, .2), (.001, .34)], 8)
    # The north-west: a stone temple in steps.
    x, y, z = high_at(-121.3, 43.2)
    for k in range(4): s.box((x, y, z + .09 + .045 * k), (.30 - .065 * k, .22 - .045 * k, .047))
    # Cheyenne Mountain: a round vault door set in the slope.
    x, y, z = high_at(-104.7, 38.7)
    for k in range(14):
        a = 2 * math.pi * k / 14
        i.box((x + .115 * math.cos(a), y - .3, z + .17 + .115 * math.sin(a)), (.045, .035, .045))
    disc = Kit()
    disc.ring((0, 0, 0), [(.105, 0), (.105, .05), (.07, .06), (.03, .06)], 28)
    o = disc.done('Door', iron); o.location, o.rotation_euler = (x, y - .275, z + .19), (math.pi / 2, 0, 0)
    for kit, name, m in ((s, 'Stone', stone), (i, 'Iron', iron), (w, 'Wood', wood), (l, 'Lamps', lamp)): kit.done('Landmarks ' + name, m)


def pines(material):
    k = Kit()
    for _ in range(5200):
        lon, lat = random.uniform(-124, -68), random.uniform(30, 48.5)
        x, y = map(float, lay(lon, lat))
        wet = 1 if lon > -92 else (1 if lon < -119 and lat > 40 else .16 if lon < -103 and lat > 36 else 0)
        if random.random() > wet or not inside(np.array([x]), np.array([y]), SHORE)[0] or clouds(np.array([x]), np.array([y]), .5, 61)[0] < .47:
            continue
        z = float(ground(np.array([x]), np.array([y]))[0]) + .115
        h = random.uniform(.03, .065)
        k.ring((x, y, z), [(h * .32, 0), (h * .03, h)], 5, random.uniform(0, 1))
    k.done('Pines', material)


BUNKERS = [(-88.6, 41.2), (-91.9, 40.3), (-96.2, 38.9), (-100.2, 38.9), (-103.0, 39.6)]
FONT = bpy.data.fonts.load('C:/Windows/Fonts/bahnschrift.ttf')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

stone = paint('Stone', (.36, .33, .28), .85, grain=.5, scale=70)
iron = paint('Iron', (.23, .14, .09), .55, .6, grain=.4, scale=60)
wood = paint('Kennel wood', (.24, .12, .055), .8, grain=.5, scale=80)
lamp = paint('Lamp', (1., .52, .16), glow=9)
brass = paint('Brass', (1., .80, .46), .5, 0., glow=.75)
pale = paint('Later', (.45, .62, .72), .5, 0., glow=.45)
concrete = [paint('Block %d' % k, c, .9, grain=.4, scale=90) for k, c in enumerate([(.25, .22, .19), (.17, .14, .12), (.33, .27, .20)])]

land()
slab('Bench', (30, 22, .5), (0, 0, -.42), planks())
slab('Water', (14.2, 9.4, .1), (.2, .1, -.06), paint('Water', (.008, .060, .075), .42), .04)
frame = paint('Frame', (.05, .026, .014), .38, grain=.2, scale=20)
for size, at in (((14.7, .28, .3), (.2, 4.85, .0)), ((14.7, .28, .3), (.2, -4.65, .0)), ((.28, 9.78, .3), (-7.0, .1, .0)), ((.28, 9.78, .3), (7.4, .1, .0))):
    slab('Frame', size, at, frame, .05)
pines(paint('Pines', (.035, .055, .028), .95))

kits = [Kit(), Kit(), Kit(), Kit()]
for place in ((-118.2, 34.0, 70, .17, .10), (-122.3, 37.7, 60, .14, .09), (-119.8, 39.5, 24, .09, .05), (-121.7, 42.2, 16, .08, .03), (-117.4, 35.9, 22, .10, .03),
        (-115.1, 36.15, 46, .11, .09), (-106.65, 35.08, 18, .09, .04), (-101.83, 35.2, 14, .08, .03), (-95.99, 36.15, 22, .1, .05), (-90.35, 38.4, 60, .15, .10),
        (-94.58, 39.1, 44, .13, .10), (-89.6, 40.7, 22, .09, .05), (-89.65, 42.1, 14, .08, .03), (-97.3, 38.0, 14, .08, .03), (-81.63, 38.35, 20, .09, .04),
        (-77.2, 38.8, 80, .19, .08), (-71.1, 42.35, 50, .13, .10), (-87.75, 41.7, 60, .13, .14), (-74.1, 40.75, 60, .12, .15), (-104.9, 39.75, 26, .1, .07)):
    town(kits, *place)
for k, m in zip(kits, concrete + [lamp]): k.done('Town', m)
landmarks(stone, iron, wood, lamp)

# The road that always stays, and the ways between that are dealt anew for every run.
steady = paint('Steady road', (1., .36, .05), glow=4.5)
curve('West road', [(-122.3, 37.7), (-119.8, 36.6), (-118.2, 34.6), (-115.6, 35.8), (-114.05, 35.19)], steady, .013)
curve('East road', [(-81.63, 38.35), (-79.2, 38.5), (-77.3, 38.85)], steady, .013)
curve('North-west road', [(-122.3, 37.7), (-121.6, 40.5), (-121.4, 43)], steady, .010)
RUNS = [('Run 1: Route 66', (1., .36, .05), [[(-114.05, 35.19), (-106.65, 35.08), (-101.83, 35.2), (-95.99, 36.15), (-90.2, 38.4)], [(-90.2, 38.4), (-86, 38.1), (-81.63, 38.35)]]),
    ('Run 2: the north', (.12, .75, 1.), [[(-114.05, 35.19), (-113.2, 37.6), (-111.9, 40.8), (-111.5, 44.2), (-108.5, 45.8), (-102.5, 46.8), (-96.8, 46.7), (-93.3, 45.0), (-91.2, 42.6), (-90.2, 38.4)],
        [(-90.2, 38.4), (-88.0, 41.2), (-84.3, 41.0), (-80.2, 40.4), (-77.3, 38.85)]]),
    ('Run 3: bayou and border', (.45, 1., .25), [[(-114.05, 35.19), (-112.0, 33.4), (-106.4, 32.1), (-102.3, 31.0), (-98.5, 29.5), (-95.4, 30.0), (-90.6, 30.3), (-90.05, 35.15), (-90.2, 38.4)],
        [(-112.0, 33.4), (-111.0, 31.5)], [(-98.5, 29.5), (-99.3, 27.6)], [(-90.2, 38.4), (-86.8, 36.2), (-84.0, 36.0), (-81.63, 38.35)]])]
TURNS = [(1, 150), (150, 196), (196, 242), (242, LAST)]
for index, (name, colour, ways) in enumerate(RUNS):
    glow = paint(name, colour, glow=5.)
    roads = [curve(name, way, glow, .017) for way in ways]
    for n, (first, last) in enumerate(TURNS):
        for o in roads if n % 3 == index or n == 0 else []:
            o.hide_render = n % 3 != index
            o.keyframe_insert('hide_render', frame=first)
            o.hide_render = True
            if last < LAST: o.keyframe_insert('hide_render', frame=last)
    sign = words(name, -98.0, 33.3, .27, glow, .30)
    for n, (first, last) in enumerate(TURNS):
        for hidden, frame in ((n % 3 != index or n == 3, first),):
            sign.hide_render = hidden
            sign.keyframe_insert('hide_render', frame=frame)

words('Fallout 2', -119.0, 44.6, .36, brass, .34)
words('Fallout 1', -121.2, 32.6, .36, brass, .10, (-.1, .0))
words('New Vegas', -115.9, 38.3, .27, brass, .46)
words('The Long Haul', -105.6, 33.0, .27, brass, .30)
words('Bayou', -91.3, 31.2, .22, brass, .16)
words('Mexico', -108.6, 28.2, .30, brass, .10)
words('Tactics', -97.4, 41.9, .44, brass)
words('Kennel', -94.2, 37.4, .20, brass, .30)
words('Brotherhood', -90.4, 43.6, .22, brass)
words('Fallout 3', -76.6, 35.0, .34, brass, .12, (.45, -.1))
words('Mountains', -82.6, 40.7, .22, pale)
words('Our East Coast', -70.8, 45.2, .24, pale, .3, (-.35, .1))
words('OpenNV', -101.5, 25.2, .74, brass, .10, (-1.9, -.30))
words('by Filthy Casuals', -101.5, 25.2, .34, brass, .10, (1.55, -.30))


# ------------------------------------------------------------ light and flight

def lightbox(name, at, to, size, power, colour):
    l = bpy.data.lights.new(name, 'AREA')
    l.energy, l.color, l.size = power, colour, size
    o = bpy.data.objects.new(name, l)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(o)


lightbox('Lamp', (-7, 5, 8), (0, 0, 0), 2.6, 1500, (1., .70, .44))
lightbox('Window', (9, -4, 8), (1, 0, 0), 5, 620, (.50, .66, 1.))
lightbox('Low', (0, 11, 3.0), (0, 0, 0), 4, 230, (1., .55, .28))
world = bpy.data.worlds.new('Room')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (.010, .013, .018, 1)

lens = bpy.data.cameras.new('Camera')
lens.lens = 38
eye = bpy.data.objects.new('Camera', lens)
scene.collection.objects.link(eye)
scene.camera = eye
FLIGHT = [(1, (.2, -12.4, 12.4), (.2, -.45, 0)), (40, (.0, -11.6, 11.4), (.1, -.4, 0)), (92, (-4.4, -4.9, 3.6), (-4.3, .0, .2)), (124, (-2.9, -4.7, 3.4), (-2.8, .0, .2)),
    (150, (-1.0, -6.6, 6.2), (-1.0, -.1, .1)), (242, (-.2, -7.2, 6.4), (-.1, -.55, .1)), (288, (3.7, -4.3, 3.2), (3.7, .5, .2)), (LAST, (.2, -12.4, 12.4), (.2, -.45, 0))]
times = np.array([f for f, _, _ in FLIGHT], float)


def glide(rows, at):
    """A smooth line through the marks of the flight, still at both ends."""
    rows = np.array(rows, float)
    slope = np.zeros_like(rows)
    slope[1:-1] = (rows[2:] - rows[:-2]) / (times[2:] - times[:-2])[:, None]
    i = int(np.clip(np.searchsorted(times, at, 'right') - 1, 0, len(times) - 2))
    h = times[i + 1] - times[i]
    t = (at - times[i]) / h
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * rows[i] + (t ** 3 - 2 * t ** 2 + t) * h * slope[i] + (3 * t ** 2 - 2 * t ** 3) * rows[i + 1] + (t ** 3 - t ** 2) * h * slope[i + 1])


for f in range(1, LAST + 1, 2):
    place, target = Vector(glide([p for _, p, _ in FLIGHT], f)), Vector(glide([q for _, _, q in FLIGHT], f))
    eye.location, eye.rotation_euler = place, (target - place).to_track_quat('-Z', 'Y').to_euler()
    eye.keyframe_insert('location', frame=f)
    eye.keyframe_insert('rotation_euler', frame=f)
    lens.dof.focus_distance = (target - place).length
    lens.dof.keyframe_insert('focus_distance', frame=f)
lens.dof.use_dof, lens.dof.aperture_fstop = True, .6

order = sys.argv[sys.argv.index('--') + 1:]
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.max_bounces = 4
scene.render.use_persistent_data = True
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = .35
scene.frame_start, scene.frame_end, scene.render.fps = 1, LAST, RATE
if len(order) == 6: scene.frame_start, scene.frame_end = int(order[4]), int(order[5])
rest = order[3:] if order[0] == 'still' else order[2:]
wide = int(rest[0]) if rest else 960
scene.cycles.samples = int(rest[1]) if len(rest) > 1 else 32
scene.render.resolution_x, scene.render.resolution_y = wide, wide * 9 // 16
if order[0] == 'still':
    scene.frame_set(int(order[1]))
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = order[2]
    bpy.ops.render.render(write_still=True)
else:
    scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format, scene.render.ffmpeg.codec = 'MPEG4', 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.use_file_extension = False
    scene.render.filepath = order[1]
    bpy.ops.render.render(animation=True)
