# The energy pistols of the old games. First a few tools the kit lacks, then the guns.
def facets(n, r): return max(8, min(n, 36, 2 * round((10.8 + r * .39) / 2)))
class Pistol(Gun):
    """The kit's gun, but its parts join the scene only when it is finished, else every line of lettering works out all the bevels of all the guns again."""
    def add(s, bm, mat, bevel=0, seg=2, smooth=True): o = super().add(bm, mat, bevel, seg if bevel > .0022 else 1, smooth); bpy.context.collection.objects.unlink(o); return split(o) if s.now == 'cell' and not bevel else o
    def text(s, words, p, size, z, mat='gun_dark', high=.0004, angle=0):
        q = math.radians(angle)
        for f in (1, -1):
            c = bpy.data.curves.new('t', 'FONT'); c.body = words; c.size = size * 1.4; c.resolution_u = 2; o = bpy.data.objects.new('t', c); me = bpy.data.meshes.new_from_object(o); bpy.data.objects.remove(o); wide = max(v.co.x for v in me.vertices); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            for v in bm.verts: x, y = (v.co.x if f == 1 else wide - v.co.x), v.co.y; v.co = s.at(p[0] + x * math.cos(q) - y * math.sin(q), p[1] - x * math.sin(q) - y * math.cos(q), f * (z(s, p[0] + x * math.cos(q) - y * math.sin(q), p[1] - x * math.sin(q) - y * math.cos(q)) if callable(z) else z))
            r = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:]); bmesh.ops.translate(bm, verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)], vec=s.at(0, 0, f * high) - s.at(0, 0, 0)); s.add(bm, mat, 0, smooth=False)
    def round(s, a, b, rings, mat, z=0, n=40, flat=1, bevel=0): return super().round(a, b, rings, mat, z, facets(n, max(q[1] for q in rings)), flat, bevel)
    fine = .005 # how close together, in metres, the places are from which a face is tested for being seen
    def __init__(s, *a, **k): super().__init__(*a, **k); s.cutters = []
    def shade(s, o):
        """Every piece that moves is shaded by itself, as nothing else stays near it: they are put a metre apart meanwhile."""
        def spread(f):
            me = o.data; mv = me.attributes.get('moves')
            if not mv: return
            shift = [0.0] * len(me.vertices)
            for p in me.polygons:
                k = mv.data[p.index].value
                if k: [shift.__setitem__(v, k * f) for v in p.vertices]
            for v, d in zip(me.vertices, shift): v.co.y += d
            me.update()
        spread(1); s.bare(o); super().shade(o); spread(-1)
    def bare(s, o):
        """Faces from which no line leads outside are thrown away first: nobody can see them. The lining of a well always stays."""
        from mathutils.bvhtree import BVHTree
        me = o.data; mark = me.attributes.get('keep'); keep = [False] * len(me.polygons)
        if mark: mark.data.foreach_get('value', keep); me.attributes.remove(mark)
        co = [v.co.copy() for v in me.vertices]; vs = [p.vertices[:] for p in me.polygons]; nor = [p.normal.copy() for p in me.polygons]; mid = [p.center.copy() for p in me.polygons]; tree = BVHTree.FromPolygons(co, vs)
        rays = [Vector((math.cos(i * 2.4) * math.sqrt(1 - z * z), math.sin(i * 2.4) * math.sqrt(1 - z * z), z)) for i in range(48) for z in [1 - 2 * (i + .5) / 48]]
        def buried(c, n):
            for r in rays:
                if r.dot(n) < .05: continue
                hit = tree.ray_cast(c, r, .3)
                if hit[0] is None: return False
            return True
        me.calc_loop_triangles(); spots = {}
        for t in me.loop_triangles:
            a, b, c = [co[i].lerp(mid[t.polygon_index], .02) for i in t.vertices]; k = max(2, min(round(.07 / s.fine), math.ceil(max((a - b).length, (b - c).length, (c - a).length) / s.fine))); spots.setdefault(t.polygon_index, []).extend(a + (b - a) * (i / k) + (c - a) * (j / k) for i in range(k + 1) for j in range(k + 1 - i))
        gone = [i for i in range(len(vs)) if not keep[i] and all(buried(c + nor[i] * .00005, nor[i]) for c in [mid[i]] + spots.get(i, []))]
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.faces[i] for i in gone], context='FACES'); bm.to_mesh(me); bm.free()
    def finish(s):
        [bpy.context.collection.objects.link(o) for o in s.parts + s.cutters]; box = lambda o: [f(v.co[i] for v in o.data.vertices) for i in range(3) for f in (min, max)]
        for c in s.cutters:
            q = box(c)
            for o in s.parts:
                if o['piece'] or o.get('lining'): continue
                b = box(o)
                if any(b[i] > q[i + 1] or q[i] > b[i + 1] for i in (0, 2, 4)): continue
                m = o.modifiers.new('cut', 'BOOLEAN'); m.object = c; m.solver = 'EXACT'; m.material_mode = 'TRANSFER'; k = [x.type for x in o.modifiers]; o.modifiers.move(len(k) - 1, sum(x in ('BEVEL', 'BOOLEAN') for x in k[:-1]))
                if 'BEVEL' in k and 'WEIGHTED_NORMAL' not in k: m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = 1.2; m = o.modifiers.new('w', 'WEIGHTED_NORMAL'); m.weight = 100; m.keep_sharp = True
        o = super().finish(); [bpy.data.objects.remove(c) for c in s.cutters]; return o
    def takes(s, *out):
        """These parts are not drawn: they are cut out of everything of the body that they touch."""
        for o in out: s.parts.remove(o); s.cutters.append(o)
    def lines(s, *walls):
        """These parts line a well: whole, and never thrown away as unseen."""
        for o in walls: split(o); o['lining'] = 1; o.data.attributes.new('keep', 'BOOLEAN', 'FACE').data.foreach_set('value', [True] * len(o.data.polygons))
def smooth(st, steps=5):
    """Catmull-Rom through stations of any size."""
    out = []; n = len(st)
    for i in range(n - 1):
        a, b, c, d = st[max(i - 1, 0)], st[i], st[i + 1], st[min(i + 2, n - 1)]
        for k in range(steps): u = k / steps; out.append(tuple(.5 * (2 * q + (r - p) * u + (2 * p - 5 * q + 4 * r - s) * u * u + (3 * q - p - 3 * r + s) * u ** 3) for p, q, r, s in zip(a, b, c, d)))
    return out + [tuple(st[-1])]
def split(o, angle=.6): m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = angle; return o
def skin(g, loops, mat, close=False, bevel=0, angle=.6, back=True):
    bm = bmesh.new(); L = [[bm.verts.new(p) for p in l] for l in loops]; n = len(L[0])
    for p, q in zip(L, L[1:] + ([L[0]] if close else [])): [bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i])) for i in range(n)]
    if not close: back and bm.faces.new(L[0]); bm.faces.new(L[-1])
    return split(g.add(bm, mat, bevel), angle)
def loft(g, st, mat, n=32, p=2.3, steps=5, ends=(0, 0), ribs=0, deep=.05, z=0, level=False):
    """A body whose sections (x, y, half height in page units, half thickness in metres) stand square to its middle line; ends are rounded off by so many page units."""
    n, steps = min(n, 30 if ribs else 32), min(steps, 3); n = 20 if ribs else n; s = smooth(st, steps) if steps else [tuple(q) for q in st]
    if ribs: s = smooth(st, max(2, math.ceil(ribs * 4 / (len(st) - 1))))
    def way(i):
        if level: return 1, 0
        a, b = s[max(i - 1, 0)], s[min(i + 1, len(s) - 1)]; d = math.hypot(b[0] - a[0], b[1] - a[1]) or 1; return (b[0] - a[0]) / d, (b[1] - a[1]) / d
    full = [(*q, *way(i)) for i, q in enumerate(s)]
    if ribs: full = [(x, y, h * (1 - deep * w), t * (1 - deep * w), u, v) for i, (x, y, h, t, u, v) in enumerate(full) for w in [max(0, min(1, .5 - 1.4 * math.cos(i / (len(full) - 1) * ribs * math.tau)))]]
    def end(q, r, f):
        x, y, h, t, u, v = q; return [(x + f * u * r * math.sin(a), y + f * v * r * math.sin(a), max(h - r * (1 - math.cos(a)), .5), max(t - r * g.m * (1 - math.cos(a)), .0002), u, v) for a in (.4, .8, 1.15, 1.5)]
    if ends[0]: full = end(full[0], ends[0], -1)[::-1] + full
    if ends[1]: full = full + end(full[-1], ends[1], 1)
    loops = []
    for x, y, h, t, u, v in full:
        row = []
        for i in range(n): c, q = math.cos(i * math.tau / n), math.sin(i * math.tau / n); c, q = math.copysign(abs(c) ** (2 / p), c) * h, math.copysign(abs(q) ** (2 / p), q) * t; row.append(g.at(x + v * c, y - u * c, z + q))
        loops.append(row)
    return skin(g, loops, mat)
def pipe(g, pts, r, mat, n=14, flat=1, steps=6, both=False, r2=None):
    """A hose or bent rod through points (x, y, z in metres)."""
    steps = min(steps, 4); n = n if r > 9 else min(n, 14)
    for f in ((1, -1) if both else (1,)):
        P = [g.at(x, y, f * z) for x, y, z in smooth([(*p, 0) if len(p) < 3 else p for p in pts], steps)]; loops = []; up = Vector((0, 1, 0)); L = len(P) - 1
        rows = [(P[0], .55, 0)] + [(q, 1, i) for i, q in enumerate(P)] + [(P[-1], .55, L)]
        for c, k, i in rows:
            d = (P[min(i + 1, L)] - P[max(i - 1, 0)]).normalized(); a = d.cross(up)
            if a.length < .1: a = d.cross(Vector((0, 0, 1)))
            a.normalize(); b = a.cross(d).normalized(); R = (r + ((r2 or r) - r) * i / L) * g.m * k; c = c + d * (0 if k == 1 else (-.35 if i == 0 else .35) * r * g.m); loops.append([c + (a * math.cos(j * math.tau / n) + b * math.sin(j * math.tau / n) * flat) * R for j in range(n)])
        skin(g, loops, mat, angle=1)
def turn(g, a, b, prof, mat, z=0, n=40, flat=1, arc=None, bevel=0):
    """A ring: a closed outline (how far along, radius) swept round the line a-b, wholly or from one angle to another (0 is up, a quarter turn is towards the viewer)."""
    n = facets(n, max(q[1] for q in prof)); A, B = g.at(*a, z), g.at(*b, z); D = B - A; d = D.normalized(); side = Vector((0, -1, 0)); up = d.cross(side).normalized(); up = up if up.z > 0 else -up; a0, a1 = arc or (0, math.tau); k = n if arc is None else n + 1
    loops = [[A + D * t + (up * math.cos(q) + side * math.sin(q) * flat) * r * g.m for t, r in prof] for i in range(k) for q in [a0 + (a1 - a0) * i / n]]
    return skin(g, loops, mat, arc is None, bevel, .5)
def hoop(g, a, b, t, wide, r, thick, mat, flat=1, n=40, bevel=.0005): return turn(g, a, b, [(t - wide / 2, r - thick), (t + wide / 2, r - thick), (t + wide / 2, r), (t - wide / 2, r)], mat, 0, n, flat, None, bevel)
def frames(st):
    out = []
    for i, (x, y, h, t) in enumerate(st): a, b = st[max(i - 1, 0)], st[min(i + 1, len(st) - 1)]; d = math.hypot(b[0] - a[0], b[1] - a[1]); out.append((x, y, h, t, (b[0] - a[0]) / d, (b[1] - a[1]) / d))
    return out
def wrap(g, st, u0, u1, a0, a1, grow, mat, p=2.2, n=6, skew=0, bevel=.0005):
    """A plate that follows the skin of a body: from u0 to u1 (0-1 along its stations) and between two angles, 0 being up and a quarter turn the side."""
    F = frames(st); N = len(F) - 1; k = max(1, round((u1 - u0) * N / 2)); flip = 1 if F[-1][4] > 0 else -1
    for f in (1, -1):
        loops = []
        for i in range(k + 1):
            v = (u0 + (u1 - u0) * i / k) * N; j = min(int(v), N - 1); w = v - j; x, y, h, t, dx, dy = (lerp(a, b, w) for a, b in zip(F[j], F[j + 1])); row = []
            for q, e in [(a0 + (a1 - a0) * m / n, grow) for m in range(n + 1)] + [(a1 + (a0 - a1) * m / n, -.0012) for m in range(n + 1)]:
                q += skew * i / k; c, z = math.cos(q), math.sin(q); c = math.copysign(abs(c) ** (2 / p), c) * (h + e / g.m); z = abs(z) ** (2 / p) * (t + e); row.append(g.at(x + dy * c * flip, y - dx * c * flip, f * z))
            loops.append(row)
        skin(g, loops, mat, bevel=bevel)
def skin_at(st, p=2.2, off=0):
    """How far out the skin of a body lies at a point of the page."""
    F = frames(st)
    def z(g, x, y):
        j = min(range(len(F) - 1), key=lambda i: abs((x - (F[i][0] + F[i + 1][0]) / 2) * F[i][4] + (y - (F[i][1] + F[i + 1][1]) / 2) * F[i][5])); b, c = F[j], F[j + 1]; w = max(0, min(1, ((x - b[0]) * (c[0] - b[0]) + (y - b[1]) * (c[1] - b[1])) / ((c[0] - b[0]) ** 2 + (c[1] - b[1]) ** 2))); a = [lerp(u, v, w) for u, v in zip(b, c)]; d = min(.98, abs((x - a[0]) * a[5] - (y - a[1]) * a[4]) / a[2]); return a[3] * (1 - d ** p) ** (1 / p) + off
    return z
def boss(g, x, y, z, rings, mat, n=28, wide=1, angle=0, teeth=0, one=0, p=2):
    """A knob, lens or bolt turned square to the side of the gun, on both sides; rings are (height in metres, radius in page units)."""
    c, q = math.cos(math.radians(angle)), math.sin(math.radians(angle)); n = teeth * 4 if teeth else n if n <= 8 else facets(n, max(q[1] for q in rings) * max(1, wide)); n = 6 if n == 6 else n
    for f in ((one,) if one else (1, -1)):
        loops = []
        for h, r in rings:
            row = []
            for i in range(n): w = i * math.tau / n; k = r * (.93 if teeth and i % 4 > 1 else 1); u, v = math.copysign(abs(math.cos(w)) ** (2 / p), math.cos(w)) * k * wide, math.copysign(abs(math.sin(w)) ** (2 / p), math.sin(w)) * k; row.append(g.at(x + u * c + v * q, y - u * q + v * c, f * (z + h)))
            loops.append(row)
        skin(g, loops, mat, angle=.5)
def bolt(g, x, y, z, r=4, mat='gun_steel', kind='slot', turned=25):
    """A domed screw in a sunk washer."""
    boss(g, x, y, z, [(-.001, r * 1.35), (.0003, r * 1.25)], 'gun_dark', 14); boss(g, x, y, z, [(0, r), (.0006, r), (.0011, r * .7)], mat, 14)
    if kind == 'hex': boss(g, x, y, z, [(0, r * .5), (.00125, r * .5)], 'gun_dark', 6)
    else:
        c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned)); P = lambda u, v: (x + u * c + v * s, y - u * s + v * c); g.on([P(-r * .8, -r * .14), P(r * .8, -r * .14), P(r * .8, r * .14), P(-r * .8, r * .14)], z, .00125, 'gun_dark', 0)
def lamp(g, x, y, z, r, mat, wide=1, angle=0, rim='gun_steel', high=.0022, p=2):
    """A lit lens in a turned bezel."""
    boss(g, x, y, z, [(-.002, r * 1.4), (high * .7, r * 1.4), (high, r * 1.27), (high, r * 1.1), (high * .4, r * 1.02)], rim, 28, wide, angle, p=p); boss(g, x, y, z, [(0, r), (high * .55, r), (high * .95, r * .8), (high * 1.2, r * .45), (high * 1.27, r * .1)], mat, 24, wide, angle, p=p)
def frame(g, pts, hole, z, high, mat, bevel=.0005):
    for f in (1, -1): g.slab(pts, f * (z - .001), f * (z + high), mat, bevel, (hole,))
def rect(x0, y0, x1, y1, r=0, n=4):
    if not r: return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(cx + r * math.cos(a), cy + r * math.sin(a)) for cx, cy, b in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 1), (x0 + r, y0 + r, 2), (x1 - r, y0 + r, 3)) for i in range(n + 1) for a in [(b + i / n) * math.pi / 2]]
lerp = lambda a, b, t: a + (b - a) * t
def along(a, b):
    """Page points told as (units along the line from a towards b, units above it)."""
    d = math.hypot(b[0] - a[0], b[1] - a[1]); c, s = (b[0] - a[0]) / d, (b[1] - a[1]) / d; f = 1 if c > 0 else -1; return lambda u, v=0: (a[0] + u * c + v * s * f, a[1] + u * s - v * c * f)

def lathe(g, A, B, rings, mat, n=32, ring=False, bevel=0):
    """Turned about any line in space, from A towards B; rings are (metres along it, radius in page units). With ring they are a closed outline swept round."""
    d = (B - A).normalized(); a = d.cross(Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((0, 1, 0))).normalized(); b = d.cross(a); P = lambda t, r, i: A + d * t + (a * math.cos(i * math.tau / n) + b * math.sin(i * math.tau / n)) * max(r, .02) * g.m
    return skin(g, [[P(t, r, i) for t, r in rings] for i in range(n)], mat, True, bevel, .5) if ring else skin(g, [[P(t, r, i) for i in range(n)] for t, r in rings], mat, False, bevel, .5)
def bore(g, A, B, r, out=.03, n=32):
    """A round well from its mouth A to its end B, with a dark lining and a contact at the end."""
    e = .0003 / g.m; L = (B - A).length; g.takes(lathe(g, A, B, [(-out, r + e), (L + .0003, r + e)], 'gun_dark', n)); g.lines(lathe(g, A, B, [(.0004, r), (L, r), (L, .05), (L + .0006, .05), (L + .0006, r + 2 * e), (.0004, r + 2 * e)], 'gun_dark', n, True), lathe(g, A, B, [(L - .0008, r * .45), (L + .0002, r * .45)], 'gun_brass', 16))
def slot(g, a, b, wide, half, out=60, rim=.0006):
    """A square well from the middle of its mouth a to its end b on the page: so many units wide, half its thickness in metres."""
    q = along(a, b); f = 1 if b[0] >= a[0] else -1; L = math.hypot(b[0] - a[0], b[1] - a[1]); e = .0003 / g.m; w = wide / 2; R = lambda u, v, x, y: [q(u, v), q(x, v), q(x, y), q(u, y)]
    g.takes(g.slab(R(-out, -w - e, L + e, w + e), -half - .0003, half + .0003, 'gun_dark', 0))
    g.lines(*[g.slab(R(rim / g.m, k * w, L + 2 * e, k * (w + 2 * e)), -half - .0006, half + .0006, 'gun_dark', 0) for k in (1, -1)], *[g.slab(R(rim / g.m, -w, L + 2 * e, w), k * half, k * (half + .0006), 'gun_dark', 0) for k in (1, -1)], g.slab(R(L, -w, L + 2 * e, w), -half, half, 'gun_dark', 0), *[g.slab(R(L - 2 * e, k * w * .5 - w * .2, L + e, k * w * .5 + w * .2), -half * .5, half * .5, 'gun_brass', 0) for k in (1, -1)])

# Wattz 1000 laser pistol, and the same with a magnetic field: a finned housing over a tube with a lens, a ribbed bulb below and an open steel grip.
def laser(g, magneto):
    top = lambda x: lerp(92, 43, (x - 197) / 291); low = lambda x: lerp(136, 118, (x - 197) / 291)
    # The tube and what holds it.
    g.round((98, 173), (446, 171), [(0, 15), (.01, 18), (.2, 18), (.205, 16.5), (.215, 16.5), (.22, 18), (.86, 18), (.93, 20), (1, 25)], 'gun_steel', bevel=.0004)
    g.slab([(108, 170), (400, 168), (462, 176), (492, 205), (486, 222), (470, 226), (420, 204), (300, 198), (288, 219), (116, 220), (107, 206)], -.0125, .0125, 'gun_black', .003); g.slab([(118, 188), (284, 188), (278, 214), (122, 214)], -.0138, .0138, 'gun_black', .0012)
    # The knob at its back is the end of the energy cell, which goes into the tube from behind.
    M, E = g.at(98, 173.8), g.at(182, 173.2); U = lambda *v: [(u * g.m, r) for u, r in v]; bore(g, M, E, 15.6)
    with g.piece('cell'):
      lathe(g, M, E, U((2, 15), (17, 15), (18, 14), (20, 14), (21, 15), (61, 15), (63, 13.5)), 'gun_grey'); lathe(g, M, E, U((25, 14), (25, 15.3), (43, 15.3), (43, 14)), 'gun_yellow', ring=True); lathe(g, M, E, U((46, 14), (46, 15.3), (50, 15.3), (50, 14)), 'gun_red', ring=True); [lathe(g, M, E, U((u, 14), (u, 15.45), (u + 2.5, 15.45), (u + 2.5, 14)), 'gun_dark', ring=True) for u in (30, 35.5)]
      lathe(g, M, E, U((62, 11), (68, 11), (69, 10)), 'gun_black'); lathe(g, M, E, U((68, 5.5), (75, 5.5), (77, 4)), 'gun_brass', 20); lathe(g, M, E, U((64, 9), (64, 12.4), (66.5, 12.4), (66.5, 9)), 'gun_brass', ring=True)
      g.round((104, 174), (82, 174), [(0, 17), (.2, 17), (.25, 21), (.75, 21), (.95, 18), (1, 14)], 'gun_steel', bevel=.0006); turn(g, (104, 174), (82, 174), [(.5, 20), (.6, 20), (.6, 21.6), (.5, 21.6)], 'gun_dark'); g.round((83, 174), (80.5, 174), [(0, 8), (1, 7)], 'gun_dark')
    g.handling = dict(feed=dict(kind='magazine', piece='cell', way=(-130, .8), grab=(88, 174), pull=True), trigger=dict(pivot=(169, 232), turn=14))
    for i in range(3): g.line((128 + i * 9, 193), (124 + i * 9, 209), .0138, wide=3)
    g.line((160, 201), (276, 201), .0138, 'gun_plate', 2.5); bolt(g, 268, 194.5, .0138, 3); g.text('WATTZ 1000', (166, 212), 7, .0138, 'gun_white', .0002)
    # Lens housing under the muzzle.
    if not magneto:
        g.round((430, 171), (525, 180), [(0, 20), (.2, 22), (.42, 31), (.58, 42), (.66, 45), (.94, 45), (1, 42), (1, 37), (.86, 34)], 'gun_plate', bevel=.0008); turn(g, (430, 171), (525, 180), [(.70, 44), (.74, 44), (.74, 47), (.70, 47)], 'gun_steel', bevel=.0004)
        turn(g, (430, 171), (525, 180), [(.88, 26), (1.0, 26), (1.03, 29), (1.0, 34), (.88, 34)], 'gun_copper'); g.round((510, 178.6), (532, 180.6), [(0, 26), (.4, 25), (.7, 19), (.78, 16)], 'gun_bluepaint'); g.round((526, 180), (535, 180.9), [(0, 14), (.5, 12), (.85, 7), (1, 2)], 'gun_amber')
        boss(g, 502, 177, .024, [(0, 27), (.0052, 27), (.0062, 25), (.0062, 21), (.003, 20)], 'gun_black', 32, .72); boss(g, 502, 177, .024, [(.002, 19), (.0062, 19), (.0066, 17), (.004, 15)], 'gun_copper', 32, .72); boss(g, 502, 177, .024, [(.002, 15), (.0050, 14), (.0058, 11)], 'gun_bluepaint', 24, .72); boss(g, 501, 170.5, .0275, [(0, 7.2), (.0026, 6.6), (.0040, 4), (.0043, 1.5)], 'gun_amber', 18, .95); boss(g, 503.5, 184.5, .0275, [(0, 5.2), (.0022, 4.8), (.0032, 2.6), (.0034, 1)], 'gun_bluelight', 16, 1.1); g.on(rect(508, 192, 517, 198, 1.5), .0265, .0022, 'gun_glow', .0004)
    else:
        g.round((430, 171), (522, 180), [(0, 20), (.2, 22), (.42, 31), (.54, 38), (.6, 40), (.62, 45), (.74, 45), (.76, 40), (.84, 40), (.86, 43), (.97, 43), (1, 40), (1, 30), (.86, 28)], 'gun_plate', bevel=.0008); turn(g, (430, 171), (522, 180), [(.75, 39), (.85, 39), (.85, 42), (.75, 42)], 'gun_copper')
        g.round((508, 178.6), (536, 181), [(0, 20), (.3, 20), (.32, 16), (.6, 16), (.62, 19), (.85, 19), (1, 15)], 'gun_steel', bevel=.0005); g.round((533, 180.7), (541, 181.4), [(0, 14), (.5, 12), (.9, 6), (1, 2)], 'gun_amber')
        for i in range(8): a = i * math.tau / 8; g.round((498, 178 - 42 * math.cos(a)), (514, 179.4 - 42 * math.cos(a)), [(0, 4), (.8, 4), (1, 2.5)], 'gun_steel', math.sin(a) * 42 * g.m, 10)
    turn(g, (98, 173), (446, 171), [(.865, 18), (.905, 18), (.905, 23), (.865, 23)], 'gun_bright', bevel=.0006); turn(g, (98, 173), (446, 171), [(.92, 19), (.945, 19), (.945, 24), (.92, 24)], 'gun_steel', bevel=.0006)
    # Two red lamps in a strip on the tube.
    g.slab(rect(180, 162, 262, 186, 5), -.0122, .0122, 'gun_steel', .0008); g.on(rect(186, 166, 256, 183, 4), .0122, .0004, 'gun_dark', 0); [lamp(g, x, 174.5, .0122, 5.4, 'gun_lamp') for x in (203, 240)]; g.on(rect(215, 167, 228, 182, 2), .0122, .0014, 'gun_bright', .0004)
    # Rear block, dial and sight.
    g.slab([(121, 101), (200, 98), (200, 150), (192, 160), (124, 160), (120, 150)], -.0145, .0145, 'gun_grey', .002); g.on([(166, 104), (184, 103), (184, 112), (166, 113)], .0145, .0014, 'gun_bright', .0005); g.line((126, 117), (196, 115), .0145, wide=2.5); g.on([(172, 142), (190, 142), (190, 156), (172, 156)], .0145, .0018, 'gun_bright', .0006); g.line((181, 144), (181, 154), .0163, wide=2)
    boss(g, 145, 152, .0145, [(-.001, 30), (.0014, 30), (.002, 28.5)], 'gun_dark', 40); boss(g, 145, 152, .0145, [(0, 25), (.0042, 25), (.0052, 23)], 'gun_steel', teeth=20); boss(g, 145, 152, .0145, [(0, 21), (.0058, 21), (.0063, 19.5), (.0063, 17), (.0055, 16)], 'gun_bright', 36); boss(g, 145, 152, .0145, [(0, 8), (.0068, 8), (.0076, 6)], 'gun_steel', 20); g.on([(143.6, 134), (146.4, 134), (146.4, 146), (143.6, 146)], .0195, .0007, 'gun_red', .0001)
    for i in range(6): a = math.radians(-60 + i * 59); boss(g, 145 + 27.6 * math.sin(a), 152 - 27.6 * math.cos(a), .0162, [(0, .9), (.0006, .8)], 'gun_white', 8)
    g.slab([(126, 90), (206, 88), (206, 100), (126, 103)], -.0105, .0105, 'gun_black', .0015); g.slab([(127, 80), (140, 80), (141, 94), (127, 95)], -.0075, .0075, 'gun_steel', .0014)
    for z in (-.0062, .0062): g.slab([(149, 66), (155, 61), (174, 61), (178, 66), (180, 92), (147, 92)], z - .0033, z + .0033, 'gun_bright', .0014)
    g.slab([(148, 80), (179, 80), (180, 94), (147, 94)], -.0085, .0085, 'gun_steel', .001); g.disc(163, 74, 4, .0093, .0008, 'gun_dark', 14)
    # The housing: black spine, floor and front plate round a steel cage.
    g.slab([(184, 74), (250, 74), (252, 68), (290, 67), (292, 61), (322, 60), (324, 55), (360, 54), (362, 49), (398, 48), (400, 42), (486, 36), (488, 60), (197, 104)], -.0105, .0105, 'gun_black', .0018)
    g.slab([(192, 130), (490, 112), (510, 116), (512, 132), (500, 146), (470, 152), (196, 158)], -.0125, .0125, 'gun_black', .0025); g.slab([(486, 36), (500, 30), (511, 40), (513, 60), (513, 118), (508, 134), (486, 136)], -.0185, .0185, 'gun_black', .003)
    for y in (52, 118): bolt(g, 499, y, .0185, 3.6, kind='hex')
    if not magneto:
        g.slab([(200, 92), (484, 46), (484, 118), (200, 134)], -.0112, .0112, 'gun_dark', .0005); frame(g, [(197, top(197)), (488, top(488)), (488, low(488)), (197, low(197))], [(205, 96), (461, 55), (461, 111), (205, 127)], .0102, .0056, 'gun_bright', .0011)
        for i in range(15): x = 279 + i * 12.6; g.slab([(x, top(x) + 6), (x + 6.4, top(x + 6.4) + 6), (x + 6.4, low(x + 6.4) - 6), (x, low(x) - 6)], -.0148, .0148, 'gun_steel', .0008)
        for i in range(3):
            x = 205 + i * 25; t = lambda v: top(v) + 6; g.slab([(x + 19, t(x + 19)), (x + 25, t(x + 25)), (x + 25, low(x + 25) - 5), (x + 19, low(x + 19) - 5)], -.0152, .0152, 'gun_steel', .0008); c = (x + 9.5, (top(x) + low(x)) / 2 - 1)
            boss(g, *c, .0100, [(0, 13), (.0022, 13), (.0040, 9), (.0043, 4)], 'gun_copper', 24, .62); [g.line((c[0] - 7, c[1] + k), (c[0] + 7, c[1] + k - 1), .0141 - abs(k) * .00016, 'gun_dark', 1.3, .0003) for k in (-6, 0, 6)]
        g.on([(464, 54), (482, 51), (482, 113), (464, 114)], .0150, .0016, 'gun_bright', .0005); [g.line((467, 66 + i * 9), (479, 64.5 + i * 9), .0166, wide=2.4) for i in range(5)]
        for x, y in ((202, 98), (202, 129), (485, 48.5), (485, 114)): boss(g, x, y, .0158, [(-.001, 2.6), (.0008, 2.6), (.0012, 1.6)], 'gun_steel', 14)
    else:
        g.slab([(200, 92), (484, 46), (484, 124), (200, 140)], -.0112, .0112, 'gun_dark', .0005); mid = lambda x: lerp(101, 93, (x - 250) / 200)
        g.slab([(200, top(200)), (452, top(452)), (452, mid(452)), (250, mid(250)), (240, 106), (200, 110)], -.0150, .0150, 'gun_steel', .0013)
        for i in range(6): x = 277 + i * 11; g.on([(x, top(x) + 9), (x + 5, top(x + 5) + 9), (x + 5, 92), (x, 92.5)], .0150, .0004, 'gun_dark', .0001)
        for x, y in ((376, 77), (422, 73)): boss(g, x, y, .0150, [(-.001, 18.5), (.0024, 18.5), (.0032, 17), (.0032, 15), (.0012, 14)], 'gun_copper', 32); boss(g, x, y, .0150, [(0, 14), (.0022, 13.4), (.0044, 9.5), (.0054, 3)], 'gun_amber', 28); [boss(g, x + 16.6 * math.cos(a), y + 16.6 * math.sin(a), .0175, [(0, 1.3), (.0011, 1)], 'gun_dark', 8) for a in (.8, 2.4, 3.9, 5.5)]
        # Coils and a sealed tank in the lower half.
        g.slab([(248, 105), (304, 102), (304, 141), (248, 144)], -.0142, .0142, 'gun_plate', .0015); [g.on([(251, 110 + i * 8), (300, 107 + i * 8), (300, 111 + i * 8), (251, 114 + i * 8)], .0142, .0017, 'gun_steel', .0005) for i in range(4)]
        loft(g, [(332, 122, 20, .0165), (450, 116, 21, .0165)], 'gun_plate', ends=(5, 5), p=3.2, steps=1); [loft(g, [(x, 122 - (x - 332) * .051, 21.6, .0174), (x + 7, 122 - (x - 325) * .051, 21.6, .0174)], 'gun_steel', p=3.2, steps=1, ends=(1, 1)) for x in (346, 384, 424)]; g.slab([(308, 104), (328, 102), (328, 144), (308, 146)], -.0135, .0135, 'gun_black', .001)
        pipe(g, [(300, 124, .0125), (314, 126, .0165), (334, 121, .0145)], 4, 'gun_copper', both=True); pipe(g, [(300, 134, .0125), (316, 137, .0160), (336, 129, .0145)], 3, 'gun_red', both=True)
        # Red tubes standing in steel frames.
        frame(g, [(451, 47), (488, 42), (488, 134), (455, 138)], [(471 + 13 * math.cos(-i * math.tau / 24), 93 + 34 * math.sin(-i * math.tau / 24)) for i in range(24)], .0110, .0066, 'gun_steel', .001)
        boss(g, 471, 93, .0110, [(0, 12.5), (.0030, 12.5), (.0040, 10)], 'gun_dark', 28, 2.7, 90); 
        for f in (1, -1): loft(g, [(471, 66, 7, .0040), (471, 80, 8.5, .0045), (471, 106, 8.5, .0045), (471, 120, 7, .0040)], 'gun_lamp', 14, 2, 3, (4, 4), z=f * .0150); [loft(g, [(471, y, 9.8, .0052), (471, y + 4, 9.8, .0052)], 'gun_copper', 14, 2, 1, z=f * .0150) for y in (64, 91, 118)]
        boss(g, 209, 125, .0142, [(-.002, 15.5), (.0026, 15.5), (.0034, 14)], 'gun_plate', 32, .84 * 1.75, 90); lamp(g, 209, 125, .0165, 9.5, 'gun_lamp', 1.75, 90, 'gun_copper', .0026); boss(g, 209, 125, .0165, [(0, 4.6), (.0036, 4.6), (.0042, 3.4)], 'gun_steel', 20, 1.9, 90)
        g.slab([(500, 131), (524, 130), (525, 140), (504, 143)], -.008, .008, 'gun_black', .001); g.round((512, 117.5), (526, 117), [(0, 6.5), (.5, 6.5), (.55, 5), (.9, 4), (1, 1.5)], 'gun_lamp'); turn(g, (512, 117.5), (526, 117), [(-.1, 5), (.4, 5), (.4, 8), (-.1, 8)], 'gun_steel')
        for x in (212, 236): bolt(g, x, top(x) + 9, .0150, 2.8)
    # Sighting tube, its cable, and the emitter.
    g.slab([(436, 32), (466, 30), (470, 48), (434, 52)], -.005, .005, 'gun_black', .001); g.round((430, 27), (474, 24), [(0, 11), (.05, 14), (.25, 14), (.28, 12), (.62, 12), (.65, 15), (.95, 15), (1, 13)], 'gun_steel', bevel=.0005); g.round((431, 27), (428, 27.2), [(0, 8), (1, 7)], 'gun_glass')
    pipe(g, [(470, 24), (488, 23), (503, 33), (511, 52), (512, 70)], 7, 'gun_rubber'); g.round((468, 24.5), (479, 23), [(0, 10), (1, 9)], 'gun_steel', bevel=.0005)
    g.round((510, 76), (551, 78), [(0, 24), (.1, 24), (.14, 20), (.22, 20), (.26, 23), (.34, 23), (.38, 20), (.46, 20), (.5, 29), (.55, 31), (.78, 31), (.84, 27), (.95, 27), (1, 25), (1, 16), (.8, 14)], 'gun_steel', bevel=.0005); [turn(g, (510, 76), (551, 78), [(t, 19), (t + .08, 19), (t + .08, 24), (t, 24)], 'gun_copper', bevel=.0003) for t in (.14, .38)]
    turn(g, (510, 76), (551, 78), [(.62, 30), (.7, 30), (.7, 32), (.62, 32)], 'gun_dark'); g.round((540, 77.4), (548, 78), [(0, 14), (.4, 13), (.8, 7), (1, 2)], 'gun_lamp'); turn(g, (510, 76), (551, 78), [(.95, 15), (1.03, 15), (1.03, 19), (.95, 19)], 'gun_copper', bevel=.0003)
    # The open steel grip.
    g.slab([(114, 217), (262, 217), (264, 246), (250, 262), (213, 382), (203, 389), (168, 389), (112, 378), (103, 366), (103, 345), (116, 262)], -.0085, .0085, 'gun_bright', .0032, [[(152, 243), (236, 243), (238, 249), (199, 366), (192, 370), (154, 366), (149, 360)]])
    g.on([(122, 222), (256, 222), (256, 234), (122, 234)], .0085, .0014, 'gun_grey', .0006); [bolt(g, x, 228, .0099, 3.4) for x in (134, 246)]; g.line((246, 262), (208, 374), .0085, wide=2)
    loft(g, [(118, 242, 17, .0118), (117, 262, 18, .0130), (113, 290, 17, .0136), (111, 320, 17, .0136), (112, 350, 17, .0130), (113, 362, 16, .0120)], 'gun_black', 32, 2.6, 4, (3, 3)); [g.on([(103 + i * .0, 270 + i * 9), (124, 272 + i * 9), (124, 275 + i * 9), (103, 273 + i * 9)], .0128, .0012, 'gun_rubber', .0004) for i in range(9)]; bolt(g, 114, 258, .0128, 3); bolt(g, 112, 357, .0124, 3)
    with g.piece('trigger'): g.slab(curve([(159, 225), (178, 225), (180, 240), (182, 254), (176, 266), (178, 281), (168, 283), (161, 270), (157, 256), (156, 240)], 4), -.0046, .0046, 'gun_copper', .0016); g.line((168, 246), (170, 274), .0046, wide=2)
    # The bulb under the fore-end.
    loft(g, [(289, 222, 20, .010), (300, 226, 32, .0150), (325, 231, 38, .0172), (360, 234, 40, .0180), (400, 236, 38, .0180), (435, 238, 32, .0162), (462, 238, 22, .0130), (482, 237, 12, .0080)], 'spike_hide' if magneto else 'gun_rubber', 28, 2.2, ribs=19, deep=.055, ends=(3, 4), level=True); g.slab([(292, 196), (436, 202), (460, 216), (440, 226), (300, 218)], -.0118, .0118, 'gun_plate', .003)
g = Pistol('laser_pistol', 16, .30, (116, 278), tilt=-3); laser(g, False); made.append(g)
g = Pistol('magneto_laser_pistol', 402, .30, (116, 278), tilt=-3); laser(g, True); made.append(g)

# Glock 86 plasma pistol: a round casting with a split muzzle, copper fins, a green gauge and a scope.
def plasma(g, ext):
    A, B = (250, 131), (452, 124)
    g.round((246, 131), (440, 124), [(0, 28), (.02, 34), (.05, 36), (.3, 38), (.88, 42), (.9, 44), (.94, 44), (.96, 40), (1, 40)], 'gun_plate', flat=.8, bevel=.0008); turn(g, A, B, [(.925, 38), (.955, 38), (.955, 46), (.925, 46)], 'gun_steel', flat=.8, bevel=.0006); g.round((438, 126), (458, 132), [(0, 40), (1, 48)], 'gun_dark', flat=.8)
    if not ext: [turn(g, A, B, [(t, 34), (t + .012, 34), (t + .012, r), (t, r)], 'gun_dark', flat=.8) for t, r in ((.12, 37.6), (.62, 40.8))]
    # Jaws of the muzzle.
    M, N = (450, 146), (535, 148)
    turn(g, M, N, [(0, 40), (0, 54), (.06, 66), (.12, 70), (.24, 70), (.24, 40)], 'gun_black', flat=.8, bevel=.001)
    for a in (0, math.pi): turn(g, M, N, [(.2, 44), (.2, 72), (.26, 76), (.9, 76), (1, 70), (1, 58), (.92, 54), (.6, 50)], 'gun_plate', flat=.8, arc=(a - 1.17, a + 1.17), n=26, bevel=.0014); turn(g, M, N, [(.42, 74), (.50, 74), (.50, 77.5), (.42, 77.5)], 'gun_steel', flat=.8, arc=(a - 1.13, a + 1.13), n=26, bevel=.0005); turn(g, M, N, [(.70, 74), (.74, 74), (.74, 76.6), (.70, 76.6)], 'gun_dark', flat=.8, arc=(a - 1.13, a + 1.13), n=26)
    turn(g, M, N, [(.18, 30), (.28, 30), (.28, 46), (.18, 46)], 'gun_steel', flat=.8, bevel=.0005); g.round((465, 146.4), (522, 147.6), [(0, 34), (.12, 34), (.16, 24), (.3, 24), (.34, 29), (.44, 29), (.48, 20), (.6, 20), (.66, 26), (.84, 26), (.95, 21), (1, 16), (1, 11), (.8, 9)], 'gun_chrome', flat=.9, bevel=.0005); g.round((512, 147.4), (524, 147.7), [(0, 9), (.6, 9), (.9, 6), (1, 2)], 'gun_glow')
    for a in (math.pi / 2 - .32, math.pi / 2 + .32, -math.pi / 2 - .32, -math.pi / 2 + .32): pipe(g, [(464, 146.5 - 46 * math.cos(a), math.sin(a) * 36 * g.m), (490, 147 - 42 * math.cos(a), math.sin(a) * 36 * g.m), (512, 147.4 - 26 * math.cos(a), math.sin(a) * 24 * g.m), (518, 147.5 - 18 * math.cos(a), math.sin(a) * 18 * g.m)], 3.4, 'gun_steel')
    # Frame below the casting.
    g.slab([(236, 158), (440, 154), (462, 170), (478, 196), (474, 226), (456, 238), (404, 239), (250, 240), (236, 228)], -.0185, .0185, 'gun_black', .003); g.slab([(104, 150), (112, 142), (160, 140), (244, 142), (244, 214), (160, 215), (126, 212), (104, 192)], -.0185, .0185, 'gun_plate', .0045)
    g.on([(114, 154), (148, 152), (156, 166), (148, 186), (122, 190), (112, 182)], .0185, .0012, 'gun_grey', .0006); [g.line((120 + i * 8, 161), (118 + i * 8, 180), .0197, wide=2.6) for i in range(4)]; frame(g, rect(208, 152, 240, 188, 3), rect(212, 156, 236, 184, 2)[::-1], .0185, .0012, 'gun_steel', .0003); g.line((158, 198), (238, 198), .0185, wide=2.4); g.text('GLOCK 86', (160, 194), 8, .0185, 'gun_white', .0002); [bolt(g, x, y, .0185, 3.2) for x, y in ((132, 201), (232, 206), (160, 176))]
    g.on(rect(170, 169, 198, 180, 3), .0185, .0016, 'gun_dark', .0004); g.on(rect(180, 170.5, 190, 178.5, 2), .0185, .0032, 'gun_red', .0006)
    # Copper windings on the back.
    if not ext:
        r = []
        for i in range(8): r += [(i / 8, 13), (i / 8 + .015, 16.5), (i / 8 + .085, 16.5), (i / 8 + .10, 13)]
        g.round((150, 146), (250, 142), r, 'gun_copper', flat=1.15, bevel=.0004); g.round((144, 146), (152, 146), [(0, 12), (.3, 16), (1, 16)], 'gun_plate', flat=1.15, bevel=.0008)
    else:
        for z in (-.0095, .0095):
            g.round((133, 134), (188, 131), [(0, 9), (.06, 17), (.12, 20), (.3, 20), (.33, 17), (.42, 17), (.45, 21), (.6, 21), (.63, 17), (.9, 17), (1, 12)], 'gun_copper', z, 28, bevel=.0005); g.round((180, 116), (256, 112), [(0, 8), (.04, 12), (.45, 12), (.48, 10), (.55, 10), (.58, 12), (1, 12)], 'gun_grey', z * .8, 24, bevel=.0005)
            pipe(g, [(184, 144, z), (220, 143, z * 1.5), (262, 142, z * 2.2), (300, 138, z * 2.75)], 7.5, 'gun_copper'); pipe(g, [(184, 130, z), (212, 129, z * 1.35), (246, 130, z * 1.7), (270, 130, z * 2.5), (290, 133, z * 2.65), (302, 136, z * 2.6)], 5.5, 'gun_copper'); [g.round((x, 143.4), (x + 6, 143.2), [(0, 10), (1, 10)], 'gun_steel', z * k, 18, bevel=.0004) for x, k in ((206, 1.3), (244, 1.95))]
        boss(g, 312, 136, .0225, [(-.004, 23), (.003, 23), (.0044, 21), (.0065, 16), (.0078, 9), (.0081, 3)], 'gun_copper', 32); boss(g, 312, 136, .0225, [(0, 25), (.0014, 25), (.0020, 23.5)], 'gun_dark', 32); [boss(g, 312 + 19 * math.cos(a), 136 + 19 * math.sin(a), .0265, [(-.002, 2.2), (.0008, 2.2), (.0011, 1.4)], 'gun_brass', 10) for a in [i * math.tau / 6 for i in range(6)]]
        for f in (1, -1): g.round((352, 133), (408, 130), [(0, 8), (.05, 10), (.3, 10), (.33, 8.5), (.4, 8.5), (.43, 10), (.92, 10), (1, 8)], 'gun_chrome', f * .0275, 24, bevel=.0004); g.slab([(350, 126), (408, 123), (410, 148), (352, 152)], f * .018, f * .0262, 'gun_black', .001)
        pipe(g, [(328, 137, .0270), (340, 136, .0285), (354, 133, .0275)], 5, 'gun_copper', both=True); lamp(g, 420, 138, .0255, 10, 'gun_glow', 1.25, 90, 'gun_steel', .0045); g.slab([(408, 118), (434, 118), (434, 158), (408, 158)], -.0262, .0262, 'gun_plate', .0015)
        # The lamp on top and the one in the mouth.
        g.slab([(418, 84), (424, 68), (444, 58), (466, 56), (478, 76), (478, 88)], -.009, .009, 'gun_black', .0015); g.round((428, 63), (462, 59), [(0, 5), (.06, 7), (1, 7)], 'gun_steel', bevel=.0004); g.round((468, 59), (498, 59), [(0, 13), (.06, 15), (.25, 15), (.26, 12), (.74, 12), (.75, 15), (.94, 15), (1, 13)], 'gun_steel', bevel=.0004); [boss(g, 482, 59, .0072, [(-.001, 7), (.0010, 7), (.0022, 4.5), (.0026, 1.5)], 'gun_glow', 20)]
        g.round((496, 59), (501, 59), [(0, 10), (.6, 8), (1, 3)], 'gun_glow'); boss(g, 525, 145, .0305, [(-.012, 8), (.0010, 8), (.0016, 7), (.0016, 6)], 'gun_steel', 20, 1.5, 90); boss(g, 525, 145, .0305, [(0, 6), (.0020, 5), (.0028, 2)], 'gun_glow', 20, 1.5, 90); turn(g, M, N, [(.84, 60), (.92, 60), (.92, 66), (.84, 66)], 'gun_steel', flat=.79, bevel=.0004)
    # The gauge.
    frame(g, rect(243, 174, 333, 226, 5), rect(253, 183, 323, 210, 5)[::-1], .0185, .0042, 'gun_grey', .0009); g.on(rect(250, 180, 326, 213, 5), .0185, .0008, 'gun_dark', 0); g.on(rect(258, 187, 314, 206, 8), .0185, .0030, 'gun_glow', .0012); [g.on(rect(262 + i * 9, 186, 263.6 + i * 9, 192), .0215, .0003, 'gun_dark', 0) for i in range(6)]; [boss(g, x, 218, .0227, [(-.001, 2.6), (.0008, 2.6), (.0012, 1.6)], 'gun_steel', 14) for x in (250, 326)]; [boss(g, 268 + i * 13, 218, .0227, [(-.001, 3), (.0012, 3), (.0016, 2)], m, 14) for i, m in enumerate(('gun_red', 'gun_dark', 'gun_dark', 'gun_steel'))]
    # Copper cooling fins.
    g.on([(332, 160), (434, 157), (436, 172), (332, 174)], .0185, .0062, 'gun_brass', .0009); g.line((336, 167), (432, 164.5), .0247, wide=2)
    for i in range(6): x = 336 + i * 16.5; g.on([(x, 170), (x + 9, 170), (x + 9 + 13 + i * 1.5, 212 + i * 3.4), (x + 13 + i * 1.5, 214 + i * 3.4)], .0185, .0050 if i % 2 else .0060, 'gun_brass', .0009)
    # Cell, guard, trigger, grip.
    # The cell goes up into the frame from below, between the block in front and a post that also carries the guard.
    g.slab([(246, 232), (254, 232), (254, 291), (246, 290)], -.0115, .0115, 'gun_grey', .001); slot(g, (301.2, 240), (301.2, 178), 94, .0149)
    g.handling = dict(feed=dict(kind='magazine', piece='cell', way=(0, 135), grab=(343, 310), pull=True), trigger=dict(pivot=(226, 220), turn=10))
    with g.piece('cell'):
        g.slab([(255, 190), (259, 185), (343, 185), (347.4, 190), (347.4, 292), (306, 297), (255, 290.6)], -.0145, .0145, 'gun_grey', .002); g.on(rect(255.6, 198, 346.8, 212), .0145, .0002, 'gun_yellow', 0); g.on(rect(255.6, 216, 346.8, 220), .0145, .0002, 'gun_red', 0); [g.on([(x, 198), (x + 6, 198), (x, 212), (x - 6, 212)], .0147, .0001, 'gun_dark', 0) for x in range(268, 340, 14)]
        g.slab(rect(262, 181.5, 340, 188), -.0110, .0110, 'gun_black', .0006); [g.slab(rect(x, 179.4, x + 18, 184), -.0070, .0070, 'gun_brass', .0004) for x in (268, 316)]
        [g.on([(x, 244), (x + w, 244), (x + w, 287), (x, 285)], .0145, .0010, 'gun_dark', .0004) for x, w in ((257, 14), (283, 20), (315, 20))]; [g.on([(x, 242), (x + 5, 242), (x + 5, 290), (x, 289)], .0145, .0022, 'gun_steel', .0006) for x in (274, 306)]
    g.slab([(343, 234), (384, 234), (377, 262), (370, 292), (362, 298), (343, 298)], -.0155, .0155, 'gun_black', .003); [g.line((352, 252 + i * 9), (370 - i, 252 + i * 9), .0155, wide=2.6) for i in range(4)]
    g.slab(curve([(207, 232), (216, 232), (220, 254), (232, 274), (252, 281), (252, 291), (228, 285), (212, 262)], 4, True, (0, 1, 4, 5)), -.0062, .0062, 'gun_steel', .0016)
    with g.piece('trigger'): g.slab(curve([(216, 212), (236, 212), (234, 234), (229, 246), (233, 262), (225, 263), (219, 250), (219, 234)], 4), -.0042, .0042, 'gun_steel', .0014)
    g.slab([(160, 206), (250, 206), (250, 238), (240, 240), (160, 236)], -.0140, .0140, 'gun_black', .003)
    loft(g, [(186, 218, 23, .0125), (183, 245, 23, .0138), (178, 280, 28, .0150), (173, 320, 29, .0152), (171, 350, 32, .0156), (172, 372, 34, .0150)], 'gun_rubber', 28, 2.5, 5, (0, 10)); GR = [(183, 262, 25.6, .0148), (180, 280, 28, .0152), (176, 300, 29, .0154), (173, 320, 29.6, .0155), (171.5, 340, 31, .0157), (171, 356, 33, .0158)]; [loft(g, [tuple(lerp(a, b, k) + (e if j == 2 else e * g.m if j == 3 else 0) for j, (a, b) in enumerate(zip(GR[i], GR[i + 1]))) for k, e in ((.1, -1), (.25, 1.6), (.6, 1.6), (.75, -1))], 'gun_plastic', 28, 2.5, 1) for i in range(5)]; bolt(g, 184, 250, .0136, 3.6); bolt(g, 172, 368, .0150, 3.6)
    loft(g, [(172, 376, 35, .0158), (172, 384, 34, .0158)], 'gun_plate', 36, 2.6, 1, (2, 3))
    # Scope.
    C, D = (210, 63), (404, 45); s = along(C, D); g.round(C, D, [(0, 18), (.02, 21), (.10, 22), (.20, 22), (.22, 17), (.27, 17), (.30, 21), (.33, 21), (.33, 19), (.46, 19), (.48, 14), (.62, 14), (.68, 21), (.72, 27), (.96, 28), (1, 26), (1, 22), (.95, 21)], 'gun_plate', bevel=.0006); g.round(s(3), s(-1.5), [(0, 15), (1, 13)], 'gun_glass')
    g.round(s(180), s(191), [(0, 21), (.5, 18), (.9, 8), (1, 2)], 'gun_glass'); lamp(g, *s(171, 6), .0165, 7.5, 'gun_lamp', 1.35, 82, 'gun_bright', .0026); [turn(g, C, D, [(t, 20), (t + .02, 20), (t + .02, r), (t, r)], 'gun_dark') for t, r in ((.12, 22.6), (.16, 22.6), (.76, 28.2), (.80, 28.3))]
    g.slab([s(46, 28), s(96, 28), s(100, 20), s(100, -26), s(42, -26), s(42, 20)], -.0150, .0150, 'gun_plate', .0025); g.on([s(62, 24), s(70, 24), s(70, -22), s(62, -22)], .0150, .0018, 'gun_white', .0005); g.round(s(71, 26), s(71, 36), [(0, 14), (.3, 14), (.32, 16), (.9, 16), (1, 14)], 'gun_steel', bevel=.0005); boss(g, *s(86, 0), .0150, [(0, 11), (.0030, 11), (.0038, 9.5)], 'gun_steel', teeth=14); [bolt(g, *s(52, v), .0150, 3) for v in (16, -16)]
    g.slab([s(38, -22), s(140, -22), s(142, -38), s(34, -42)], -.0085, .0085, 'gun_black', .001); [g.slab([s(44 + i * 14, -40), s(52 + i * 14, -40), s(52 + i * 14, -30), s(44 + i * 14, -30)], -.0105, .0105, 'gun_black', .0008) for i in range(7)]; g.slab([s(108, -10), s(128, -10), s(130, -26), s(106, -26)], -.0108, .0108, 'gun_steel', .001); bolt(g, *s(118, -19), .0108, 3)
g = Pistol('plasma_pistol', 24, .29, (180, 262), tilt=-3); plasma(g, False); made.append(g)
g = Pistol('plasma_pistol_ext', 406, .29, (180, 262), tilt=-3); plasma(g, True); made.append(g)

# Phazer. The old game never drew it, its picture is a card with the name: a starship crew's hand phaser, then.
class Card(Pistol):
    """Its picture is only a card with the name, so no part may take its light from the letters: all take the card's middle tone."""
    def score(s, o):
        super().score(o)
        for u in o.data.uv_layers[0].data: u.uv = (.5, .2)
g = Card('phazer', 393, .25, (212, 250))
g.slab([(70, 128), (92, 108), (420, 108), (446, 122), (452, 150), (440, 184), (300, 192), (120, 192), (76, 176), (66, 150)], -.0165, .0165, 'gun_bluepaint', .0045); g.slab([(96, 172), (420, 166), (404, 200), (300, 206), (128, 206)], -.0145, .0145, 'gun_plate', .0025)
g.on([(92, 124), (426, 124), (434, 134), (430, 146), (90, 146), (82, 136)], .0165, .0016, 'gun_grey', .0006); g.on(rect(150, 128, 300, 142, 5), .0181, .0004, 'gun_dark', 0); g.text('PHAZER', (166, 140), 9.5, .0185, 'gun_white', .0004); g.text('TYPE II', (242, 139), 7, .0185, 'gun_yellow', .0003)
# The small phaser that sits on top.
g.slab(curve([(104, 98), (112, 82), (150, 72), (300, 68), (360, 74), (384, 88), (388, 104), (380, 112), (110, 112)], 4, True, (7, 8)), -.0135, .0135, 'gun_black', .0035); g.slab([(128, 86), (300, 82), (300, 96), (128, 99)], -.0144, .0144, 'gun_plate', .0010); [g.slab([(136 + i * 13, 83.5), (142 + i * 13, 83.5), (142 + i * 13, 99), (136 + i * 13, 99)], -.0150, .0150, 'gun_black', .0006) for i in range(12)]
g.round((330, 78), (330, 60), [(0, 25), (.35, 25), (.4, 21), (.85, 21), (1, 18)], 'gun_steel', bevel=.0005); g.round((330, 61), (330, 58), [(0, 9), (.6, 8), (1, 4)], 'gun_lamp'); g.slab([(180, 58), (230, 57), (236, 74), (176, 76)], -.0058, .0058, 'gun_steel', .0012); [g.slab([(186 + i * 9, 55.5), (190 + i * 9, 55.5), (190 + i * 9, 62), (186 + i * 9, 62)], -.0050, .0050, 'gun_dark', .0004) for i in range(5)]
lamp(g, 352, 92, .0135, 4.5, 'gun_glow'); lamp(g, 368, 95, .0130, 3.4, 'gun_amber')
# Emitter.
g.round((436, 142), (618, 142), [(0, 36), (.05, 40), (.20, 40), (.21, 33), (.25, 33), (.26, 38), (.31, 38), (.32, 33), (.36, 33), (.37, 38), (.42, 38), (.43, 30), (.50, 28), (.52, 32), (.60, 32), (.63, 22), (.78, 18), (.80, 21), (.86, 21), (.88, 16), (.95, 13), (1, 12), (1, 7), (.94, 6)], 'gun_steel', bevel=.0005); [turn(g, (436, 142), (618, 142), [(t, 30), (t + .045, 30), (t + .045, r), (t, r)], 'gun_dark') for t, r in ((.208, 34), (.318, 34))]
turn(g, (436, 142), (618, 142), [(.09, 38), (.16, 38), (.16, 41.5), (.09, 41.5)], 'gun_black', bevel=.0004); turn(g, (436, 142), (618, 142), [(.53, 30), (.59, 30), (.59, 33.4), (.53, 33.4)], 'gun_bluelight', bevel=.0004); g.round((600, 142), (623, 142), [(0, 6), (.6, 6), (.9, 4), (1, 1)], 'gun_lamp')
for i in range(3): a = i * math.tau / 3 + .5; pipe(g, [(548, 142 - 24 * math.cos(a), 24 * math.sin(a) * g.m), (575, 142 - 24 * math.cos(a), 24 * math.sin(a) * g.m), (592, 142 - 19 * math.cos(a), 19 * math.sin(a) * g.m)], 2.8, 'gun_bright', 10)
# Dial, vents and seams.
boss(g, 388, 156, .0165, [(-.001, 25), (.0020, 25), (.0028, 23.5)], 'gun_plate', 36); boss(g, 388, 156, .0165, [(0, 20), (.0062, 20), (.0072, 18)], 'gun_steel', teeth=18); boss(g, 388, 156, .0165, [(0, 14), (.0078, 14), (.0083, 12.5)], 'gun_bright', 28); g.on(rect(386.4, 143, 389.6, 154), .0247, .0004, 'gun_red', 0); [boss(g, 388 + 22 * math.cos(a), 156 + 22 * math.sin(a), .0193, [(0, 1.1), (.0004, 1)], 'gun_white', 8) for a in [math.radians(130 + 35 * k) for k in range(9)]]
[g.on([(100 + i * 11, 152), (105 + i * 11, 152), (112 + i * 11, 178), (107 + i * 11, 178)], .0165, .0004, 'gun_dark', 0) for i in range(6)]; [lamp(g, 200 + i * 20, 163, .0165, 4.6, m) for i, m in enumerate(('gun_lamp', 'gun_amber', 'gun_glow', 'gun_bluelight'))]; g.on(rect(282, 153, 340, 176, 4), .0165, .0014, 'gun_steel', .0005); g.on(rect(286, 157, 336, 172, 3), .0179, .0003, 'gun_glass', 0); [g.on(rect(290 + i * 7, 168 - i * 1.6, 294 + i * 7, 170), .0182, .0003, 'gun_glow', 0) for i in range(6)]
[bolt(g, x, y, .0165, 3.8) for x, y in ((84, 140), (436, 134), (186, 182), (352, 182))]; [bolt(g, x, 197, .0145, 3.4) for x in (140, 392)]
g.round((70, 148), (50, 148), [(0, 28), (.3, 28), (.35, 24), (.8, 24), (1, 20)], 'gun_steel', flat=.95, bevel=.0006); [g.round((52, 148 + k), (48.5, 148 + k), [(0, 4), (1, 3.4)], 'gun_dark', z, 14) for k, z in ((-9, 0), (7, .004), (7, -.004))]
# Grip: a pale shell with black inlays.
loft(g, [(222, 196, 44, .0140), (213, 226, 40, .0150), (201, 262, 38, .0160), (188, 306, 39, .0162), (176, 350, 41, .0160), (172, 368, 41, .0155)], 'gun_white', 40, 2.8, 5, (0, 8)); Q = along((214, 224), (178, 346))
g.on([Q(4, 24), Q(112, 26), Q(116, 22), Q(116, -20), Q(112, -24), Q(4, -22), Q(0, -18), Q(0, 20)], .0145, .0026, 'gun_black', .0008)
for i in range(9): g.on([Q(10 + i * 11.5, 19), Q(15 + i * 11.5, 19), Q(15 + i * 11.5, -17), Q(10 + i * 11.5, -17)], .0160, .0023, 'gun_rubber', .0007)
[bolt(g, *Q(-12, v), .0140, 3.8) for v in (0,)]
# The cell slides up into the grip; the plate under the grip is its foot.
slot(g, (171, 374), (199.5, 265), 55, .0112, rim=.004); V = along((171, 374), (199.5, 265))
g.handling = dict(feed=dict(kind='magazine', piece='cell', way=(-52, 199), grab=(168, 384), pull=True), trigger=dict(pivot=(275, 194), turn=14))
with g.piece('cell'):
    loft(g, [(171, 372, 43, .0168), (168, 383, 43, .0168)], 'gun_plate', 40, 2.8, 1, (3, 3)); g.slab([V(-4, -26.6), V(94, -26.6), V(98, -22), V(98, 22), V(94, 26.6), V(-4, 26.6)], -.0108, .0108, 'gun_grey', .0015); R = lambda u, x, w: [V(u, -w), V(x, -w), V(x, w), V(u, w)]
    g.on(R(50, 72, 26), .0108, .0002, 'gun_yellow', 0); [g.on([V(50, k), V(50, k + 5), V(72, k + 10), V(72, k + 5)], .0110, .0001, 'gun_dark', 0) for k in (-22, -12, -2, 8)]; g.on(R(78, 83, 26), .0108, .0002, 'gun_red', 0); [g.on(R(8 + i * 7, 11 + i * 7, 18), .0108, .0008, 'gun_steel', .0003) for i in range(5)]
    g.slab(R(96, 102, 21), -.0085, .0085, 'gun_black', .0005); [g.slab([V(99, k - 6), V(104.5, k - 6), V(104.5, k + 6), V(99, k + 6)], -.0050, .0050, 'gun_brass', .0004) for k in (-13, 13)]
with g.piece('trigger'): g.slab(curve([(264, 184), (286, 184), (288, 200), (286, 218), (278, 232), (280, 252), (270, 254), (262, 238), (260, 218), (261, 200)], 4), -.0050, .0050, 'gun_steel', .0016)
g.slab([(250, 198), (330, 198), (346, 206), (338, 226), (318, 260), (296, 276), (232, 276), (234, 266), (290, 265), (308, 252), (326, 222), (326, 212), (250, 210)], -.0046, .0046, 'gun_plate', .0015); made.append(g)

# YK32 pulse pistol: a fat polished casting, three brass coils and a red glowing nose.
g = Pistol('pulse_pistol', 396, .28, (462, 290), True, -11); K = [(212, 221, 70), (235, 216, 78), (290, 205, 88), (345, 196, 90), (405, 183, 84), (465, 168, 70), (525, 154, 56), (575, 142, 42), (602, 135, 30)]; body = [(x, y, h, h * g.m * .82) for x, y, h in K]
loft(g, body, 'gun_bright', 40, 2.2, 6, (3, 18)); fine = smooth(body, 12)
def band(i, j, grow, mat, k=1): loft(g, [(x, y, h * k + grow, t * k + grow * g.m) for x, y, h, t in fine[i:j]], mat, 48, 2.2, 0, (1, 1))
band(0, 5, 3, 'gun_plate'); band(46, 48, .7, 'gun_dark'); band(48, 53, 1.8, 'gun_bright'); band(53, 54, .7, 'gun_dark'); band(76, 77, .6, 'gun_dark'); band(88, 93, 1.8, 'gun_plate')
E, F = (216, 221), (24, 252); q = along(E, F); L = math.hypot(192, 31)
g.round(E, q(128), [(0, 70), (.2, 66), (1, 58)], 'gun_dark', flat=.82)
for i, (u, r) in enumerate(((2, 79), (39, 81), (76, 77), (108, 70))):
    w = 14 if i < 3 else 18; turn(g, q(u), q(u + w), [(0, 52), (0, r - 5), (.18, r), (.82, r), (1, r - 5), (1, 52)], 'gun_black', n=48, flat=.82, bevel=.0005)
    if i < 3: k = 21; turn(g, q(u + 15), q(u + 15 + k), [(0, 52), (0, r - 9), (.25, r - 4), (.75, r - 4), (1, r - 9), (1, 52)], 'gun_gold', n=48, flat=.82, bevel=.0004); [turn(g, q(u + 15), q(u + 15 + k), [(v, 60), (v + .06, 60), (v + .06, r - 3.6), (v, r - 3.6)], 'gun_dark', n=48, flat=.82) for v in (.32, .60)]
g.round(q(122), q(191), [(0, 60), (.08, 60), (.25, 56), (.45, 47), (.65, 35), (.82, 22), (.94, 11), (1, 3)], 'gun_lamp', flat=.82); turn(g, q(120), q(130), [(0, 50), (0, 66), (.6, 66), (1, 62), (1, 50)], 'gun_steel', n=48, flat=.82, bevel=.0005)
# Black ridge, fin and switch block on top.
g.slab([(98, 158), (106, 138), (128, 118), (160, 100), (252, 62), (300, 53), (318, 58), (328, 82), (330, 112), (280, 126), (212, 146), (160, 152), (112, 172)], -.0105, .0105, 'gun_black', .0035); g.slab([(150, 116), (250, 78), (254, 92), (246, 108), (160, 136)], -.0125, .0125, 'gun_plate', .0015); [g.line((168 + i * 11, 114 - i * 4.2), (173 + i * 11, 126 - i * 4), .0125, wide=3) for i in range(6)]
g.on([(253, 80), (262, 77), (262, 106), (253, 108)], .0105, .0032, 'gun_bright', .0008); g.on(rect(276, 70, 312, 100, 5), .0105, .0020, 'gun_plate', .0008); g.on(rect(286, 80, 302, 93, 3), .0125, .0004, 'gun_dark', 0); g.on([(182, 106), (212, 94), (214, 101), (185, 113)], .0125, .0014, 'gun_red', .0005); [bolt(g, x, y, .0105, 3.6) for x, y in ((122, 146), (142, 134), (320, 76))]
fin = curve([(143, 116), (145, 84), (152, 62), (166, 40), (186, 22), (206, 11), (226, 18), (225, 45), (220, 72), (217, 90)], 4, True, (0, 5, 6, 9)); g.slab(fin, -.0058, .0058, 'gun_grey', .0030); g.slab([(209, 14), (227, 19), (221, 72), (217, 88), (206, 90), (207, 60)], -.0070, .0070, 'gun_bright', .0016); g.on(curve([(156, 92), (160, 70), (174, 48), (194, 32), (200, 40), (198, 66), (196, 80)], 4), .0056, .0008, 'gun_steel', .0004); [g.line((164 + i * 10, 82 - i * 3), (172 + i * 9, 54 - i * 5), .0064, wide=2.2) for i in range(3)]
g.slab([(346, 66), (362, 53), (434, 50), (446, 58), (452, 92), (450, 112), (352, 116)], -.0145, .0145, 'gun_black', .0035); g.round((371, 58), (371, 46), [(0, 7), (.5, 7), (.55, 9), (1, 8)], 'gun_steel', bevel=.0004); lamp(g, 360, 80, .0140, 7.5, 'gun_copper', 1.2, 0, 'gun_plate'); g.on(rect(382, 62, 436, 92, 4), .0145, .0012, 'gun_plate', .0006); [g.on(rect(388 + i * 12, 67, 395 + i * 12, 87, 2), .0157, .0010, 'gun_dark', .0004) for i in range(4)]; bolt(g, 442, 100, .0142, 3.4); g.slab([(400, 46), (430, 44), (434, 54), (398, 56)], -.004, .004, 'gun_steel', .001)
# The blue bulb and the capacitor behind it.
g.slab([(442, 78), (560, 74), (572, 92), (548, 116), (452, 122)], -.0095, .0095, 'gun_black', .0030); W, X = (474, 61), (616, 47); v = along(W, X)
# Bulb and capacitor are one cell: it lies in a cradle and plugs into the block in front of it.
bore(g, g.at(*v(-26)), g.at(*v(-90)), 10.6, .001, 24); g.takes(lathe(g, g.at(*v(-18)), g.at(*v(100)), [(0, 22.6), (.0050, 22.6), (.0092, 26), (.0230, 35.2), (.14, 35.2)], 'gun_dark', 48), g.ball((456, 64), 22.6, 'gun_dark'))
g.handling = dict(feed=dict(kind='magazine', piece='cell', way=(170, -16.8), grab=(592, 49.4), pull=True), trigger=dict(pivot=(384, 262), turn=14))
turn(g, (436, 66), (442, 65.5), [(0, 8), (1, 8), (1, 19), (0, 17)], 'gun_steel', bevel=.0005)
with g.piece('cell'):
  lathe(g, g.at(*v(-10)), g.at(*v(-90)), [(0, 9.6), (.0195, 9.6), (.0205, 8.4)], 'gun_steel', 24); [lathe(g, g.at(*v(-10)), g.at(*v(-90)), [(t, 8), (t, 9.9), (t + .0015, 9.9), (t + .0015, 8)], 'gun_black', 24, True) for t in (.0150, .0185)]; lathe(g, g.at(*v(-10)), g.at(*v(-90)), [(.019, 7), (.0255, 7), (.0275, 5.5), (.0300, 5.5), (.0315, 3)], 'gun_brass', 24)
  loft(g, [(*v(6), 24, .0108), (*v(26), 31, .0140), (*v(62), 34, .0152), (*v(100), 31, .0140), (*v(124), 23, .0106), (*v(137), 13, .0062)], 'gun_chrome', 40, 2, 5, (3, 6))
  g.ball((456, 64), 22, 'gun_bluelight'); [turn(g, v(-4), v(8), [(0, 14), (1, 16), (1, 25), (0, 22)], 'gun_steel', bevel=.0005)]; [turn(g, v(u), v(u + 5), [(0, 26), (1, 26), (1, r), (0, r)], 'gun_plate', bevel=.0005) for u, r in ((30, 33.6), (96, 33.2))]; g.round(v(132), v(146), [(0, 9), (.5, 9), (.6, 6), (1, 5)], 'gun_plate', bevel=.0004)
# Bolts and plates on the casting.
side = lambda x: min(fine, key=lambda s: abs(s[0] - x))
def face(x, y, sink=.0004):
    s = side(x); d = min(.97, abs(y - s[1]) / s[2]); return s[3] * (1 - d ** 2.2) ** (1 / 2.2) - sink
for x, y, r in ((427, 152, 10), (433, 200, 6), (356, 218, 6), (244, 232, 6), (570, 158, 5), (300, 160, 5), (552, 126, 5)): z = face(x, y); boss(g, x, y, z, [(-.004, r * 1.5), (.0006, r * 1.5), (.0012, r * 1.3)], 'gun_steel', 28); boss(g, x, y, z, [(0, r), (.0026, r), (.0032, r * .8)], 'gun_plate', 24); boss(g, x, y, z, [(.001, r * .5), (.0034, r * .5)], 'gun_dark', 6)
wrap(g, fine, .16, .40, 1.72, 2.12, .0010, 'gun_grey'); [wrap(g, fine, .18 + i * .035, .197 + i * .035, 1.78, 2.06, .0019, 'gun_dark', bevel=0) for i in range(6)]; wrap(g, fine, .64, .80, 1.36, 1.72, .0008, 'gun_grey'); g.text('YK-32', (481, 171), 13.5, skin_at(fine, off=.0016), 'gun_rubber', .0007, 13)
wrap(g, fine, .10, .44, 1.02, 1.06, .0007, 'gun_plate', n=1, bevel=.0002); wrap(g, fine, .56, .88, 2.2, 2.24, .0007, 'gun_plate', n=1, bevel=.0002)
# Grip and trigger.
g.slab([(376, 254), (520, 214), (516, 246), (420, 278), (380, 282)], -.0150, .0150, 'gun_plate', .0040); grip = curve([(408, 262), (512, 226), (520, 262), (530, 300), (541, 338), (534, 350), (442, 387), (428, 376), (412, 350), (404, 338), (406, 300)], 4, True, (0, 1, 5, 6)); g.slab(grip, -.0148, .0148, 'gun_black', .0065); g.on([(452, 276), (508, 258), (522, 318), (516, 334), (456, 356), (446, 340)], .0148, .0016, 'gun_grip', .0008); [g.on([(455, 288 + i * 9), (511 + i * 1.6, 269 + i * 9), (512 + i * 1.6, 273 + i * 9), (456, 292 + i * 9)], .0158, .0016, 'gun_plate', .0004) for i in range(6)]; [bolt(g, x, y, .0148, 4) for x, y in ((432, 288), (436, 362))]; g.on([(436, 294), (444, 292), (446, 356), (438, 352)], .0140, .0020, 'gun_grey', .0006)
g.slab([(430, 374), (538, 334), (544, 346), (440, 389)], -.0160, .0160, 'gun_plate', .0018)
with g.piece('trigger'): g.slab(curve([(396, 252), (396, 274), (394, 292), (372, 304), (350, 312), (338, 327), (328, 326), (330, 306), (344, 293), (362, 284), (368, 268), (374, 252)], 4), -.0048, .0048, 'gun_steel', .0018)
made.append(g)

# Solar scorcher: a revolver's grip under a light trap, fed by a tray of cells.
g = Pistol('solar_scorcher', 390, .36, (258, 268), tilt=-14.4); g.fine = .0025; A, B = (14, 243), (632, 86); q = along(A, B); T = math.hypot(618, 157); at = lambda *v: [(u / T, r) for u, r in v]; f = .84
g.round(A, B, at((0, 16), (3, 32), (9, 44), (18, 53), (30, 59), (44, 61), (62, 61), (64, 56), (72, 56), (74, 60), (100, 58), (130, 52), (160, 47), (200, 44), (330, 42), (345, 44), (375, 54), (400, 57), (440, 55), (500, 47), (556, 39)), 'gun_grey', flat=f, n=48, bevel=.0008)
turn(g, A, B, at((63, 50), (73, 50), (73, 57), (63, 57)), 'gun_dark', flat=f); [turn(g, A, B, at((u, 40), (u + w, 40), (u + w, r), (u, r)), m, flat=f, n=48, bevel=.0005) for u, w, r, m in ((22, 5, 57.5, 'gun_steel'), (84, 6, 61, 'gun_plate'), (112, 5, 57, 'gun_steel'), (205, 6, 46, 'gun_plate'), (292, 5, 46, 'gun_steel'), (297, 13, 44, 'gun_rust'), (310, 6, 46, 'gun_dark'), (326, 5, 46, 'gun_steel'), (331, 17, 45.5, 'gun_rust'), (348, 6, 48, 'gun_dark'), (430, 6, 57.5, 'gun_plate'), (478, 4, 51.5, 'gun_dark'), (520, 6, 46, 'gun_plate'))]
SH = ((74, 60), (100, 58), (130, 52), (160, 47), (200, 44), (330, 42)); SB = [(*q(u), h, h * f * g.m) for u in range(74, 331, 8) for a, b in zip(SH, SH[1:]) if a[0] <= u < b[0] or u == b[0] == 330 for h in [lerp(a[1], b[1], (u - a[0]) / (b[0] - a[0]))]]; sz = lambda u: (u - 74) / 256
# Muzzle: a lit coil, then the mouth.
turn(g, A, B, at((552, 28), (552, 42), (556, 45), (560, 45), (564, 41), (564, 28)), 'gun_plate', flat=f, n=48); g.round(q(560), q(586), [(0, 38), (.1, 40.5), (.3, 41), (.7, 38), (.9, 36), (1, 33)], 'gun_amber', flat=f, n=48); [turn(g, A, B, at((u, 30), (u + 3, 30), (u + 3, r), (u, r)), 'gun_copper', flat=f, n=48, bevel=.0003) for u, r in ((566, 42.5), (574, 41.5))]
g.round(q(582), q(637), [(0, 38), (.08, 40), (.2, 40), (.26, 35), (.6, 33), (.64, 35), (.9, 34), (1, 31), (1, 22), (.4, 19)], 'gun_grey', flat=f, n=48, bevel=.0006); g.round(q(604), q(622), [(0, 18), (.4, 16), (.8, 8), (1, 2)], 'gun_amber', flat=f); [g.on([q(592, k), q(620, k), q(620, k + 5), q(592, k + 5)], .0140, .0030, 'gun_dark', .0003) for k in (-10, 5)]
# The hot chamber.
c = q(402, -20); boss(g, *c, .0250, [(-.014, 36), (.0020, 36), (.0040, 34), (.0056, 31), (.0056, 27), (.0030, 25)], 'gun_plate', 36, 1.35, 14.4); boss(g, *c, .0250, [(0, 26), (.0042, 26), (.0048, 24), (.0034, 21)], 'gun_copper', 36, 1.35, 14.4); boss(g, *c, .0250, [(0, 21), (.0038, 19), (.0052, 15)], 'gun_amber', 32, 1.4, 14.4); boss(g, *c, .0250, [(.003, 14), (.0058, 13), (.0070, 8), (.0074, 3)], 'gun_whitelight', 28, 1.5, 14.4); [boss(g, *q(402 + 40 * math.cos(a), -20 + 29.5 * math.sin(a)), .0302, [(-.002, 2.6), (.0009, 2.6), (.0013, 1.6)], 'gun_steel', 12) for a in [i * math.tau / 8 + .39 for i in range(8)]]
# The tray of cells: a rounded case leaning over the barrel, lit on both sides and on top.
tray = [q(178, 54), q(440, 54), q(454, 62), q(454, 100), q(442, 108), q(180, 104), q(170, 96), q(168, 62)]; g.slab(tray, -.0190, .0190, 'gun_copper', .0045); g.slab([q(190, 40), q(430, 38), q(436, 58), q(184, 58)], -.0130, .0130, 'gun_grey', .0025)
frame(g, [q(178, 57), q(440, 58), q(440, 103), q(178, 100)], [q(185, 62), q(433, 63), q(433, 98), q(185, 95)][::-1], .0180, .0030, 'gun_brass', .0008); g.on([q(182, 60), q(436, 61), q(436, 100), q(182, 97)], .0190, .0004, 'gun_dark', 0)
for i in range(12):
    for j in range(2): x = 186 + i * 20.6; y = 63 + j * 17; g.on([q(x, y), q(x + 19.2, y), q(x + 19.2, y + 15.6), q(x, y + 15.6)], .0190, .0013, 'gun_amber' if (i, j) in ((1, 0), (2, 0), (2, 1), (5, 0), (6, 0), (6, 1), (9, 1), (10, 0)) else 'hilt_cream', .0004)
for i in range(12): x = 187 + i * 20.6; [g.slab([q(x, 103), q(x + 18.6, 103.2), q(x + 18.6, 107.2), q(x, 107)], z - .0062, z + .0062, 'hilt_cream', .0004) for z in (-.0070, .0070)]
g.slab([q(436, 52), q(452, 52), q(466, 64), q(466, 94), q(450, 110), q(436, 110)], -.0205, .0205, 'gun_rust', .0040); g.slab([q(164, 54), q(180, 54), q(180, 110), q(166, 106)], -.0205, .0205, 'gun_black', .0020); g.slab([q(447, 106), q(453, 106), q(453, 116), q(447, 116)], -.003, .003, 'gun_black', .0008); [bolt(g, *q(450, k), .0205, 3) for k in (66, 95)]
for u in (210, 300, 410): g.slab([q(u, 32), q(u + 14, 32), q(u + 10, 62), q(u + 4, 62)], -.0160, .0160, 'gun_steel', .0015)
# Bracket and cable at the back of the tray.
g.slab([q(98, 50), q(118, 46), q(170, 42), q(172, 98), q(158, 96), q(146, 78), q(118, 72), q(104, 64)], -.0095, .0095, 'gun_steel', .0030); bolt(g, *q(154, 68), .0095, 5, kind='hex'); bolt(g, *q(122, 58), .0095, 4); g.slab([q(112, 62), q(124, 64), q(124, 76), q(114, 76)], -.0110, .0110, 'gun_brass', .0012); pipe(g, [(*q(150, 84), .0090), (*q(128, 80), .0165), (*q(108, 60), .0225), (*q(103, 40), .0270), (*q(104, 14), .0275), (*q(112, 2), .0255)], 5.5, 'gun_rubber', both=True); boss(g, *q(112, 2), .0235, [(-.004, 9), (.0024, 9), (.0034, 7)], 'gun_steel', 20)
# Side plates, vents and marks.
wrap(g, SB, sz(150), sz(284), .92, 1.36, .0016, 'gun_plate', 2); [wrap(g, SB, sz(160 + i * 15), sz(166 + i * 15), 1.0, 1.28, .0032, 'gun_dark', 2, 4, bevel=0) for i in range(8)]; wrap(g, SB, sz(128), sz(290), 1.62, 2.28, .0014, 'gun_grey', 2); g.text('SOLAR SCORCHER', q(143, -16), 9, skin_at(SB, 2, .0024), 'gun_rubber', .0008, 14.2); [bolt(g, *q(u, w), skin_at(SB, 2, .0012)(g, *q(u, w)), 3.4) for u, w in ((134, -7), (284, -7), (134, -28), (284, -28))]
[lamp(g, *q(250 + i * 14, -23), skin_at(SB, 2, .0012)(g, *q(250 + i * 14, -23)), 3.2, m) for i, m in enumerate(('gun_amber', 'gun_lamp'))]; [bolt(g, *q(u, w), f * r * g.m * math.sqrt(max(0, 1 - (w / r) ** 2)) - .0003, 4) for u, w, r in ((46, 22, 61), (46, -26, 61), (92, 0, 60), (460, 20, 52), (500, -10, 47))]
# Grip, trigger, and the strut that closes the guard.
g.slab([(216, 236), (300, 210), (352, 198), (404, 186), (398, 214), (352, 214), (276, 232), (278, 250), (222, 256)], -.0120, .0120, 'gun_grey', .0030)
loft(g, [(246, 238, 29, .0135), (254, 262, 28, .0148), (264, 296, 27, .0156), (274, 328, 25, .0156), (280, 348, 24, .0150)], 'gun_grip', 36, 2.5, 5, (0, 7)); R = along((254, 258), (280, 346)); [g.on([R(4 + i * 10, 17), R(8 + i * 10, 17), R(8 + i * 10, -18), R(4 + i * 10, -18)], .0142, .0018, 'gun_black', .0005) for i in range(8)]; bolt(g, *R(-6, 0), .0135, 3.6)
g.slab([(350, 204), (402, 192), (398, 214), (388, 246), (386, 296), (404, 312), (406, 330), (356, 344), (302, 352), (266, 358), (264, 346), (300, 306), (344, 306), (350, 290)], -.0085, .0085, 'gun_plate', .0028); g.on([(357, 222), (384, 214), (379, 246), (378, 292), (358, 296)], .0085, .0014, 'gun_grey', .0006); g.on([(312, 316), (340, 314), (350, 310), (394, 316), (396, 324), (352, 334), (312, 340)], .0085, .0014, 'gun_grey', .0006); [bolt(g, x, y, .0099, 3.4) for x, y in ((368, 232), (368, 284), (322, 328), (386, 322))]
with g.piece('trigger'): g.slab(curve([(292, 203), (312, 198), (314, 208), (317, 224), (322, 236), (330, 250), (322, 256), (310, 250), (302, 236), (294, 226), (290, 214)], 4), -.0044, .0044, 'gun_plate', .0016)
made.append(g)

# Alien blaster: brass and copper bowls on a rod, held by a loop.
g = Pistol('alien_blaster', 120, .25, (152, 278), tilt=-5); A, B = (246, 140), (524, 112); q = along(A, B); T = math.hypot(278, 28); f = .84; at = lambda *v: [(u / T, r) for u, r in v]
loft(g, [(122, 192, 16, .008), (134, 180, 34, .0165), (158, 166, 52, .0240), (188, 155, 62, .0300), (216, 149, 67, .0330), (248, 145, 71, .0350)], 'gold_old', 44, 2.35, 6, (4, 0)); g.slab(curve([(119, 190), (126, 180), (142, 188), (160, 204)], 4, False) + [(272, 206), (274, 214), (268, 220), (134, 220), (120, 208)], -.0160, .0160, 'gold_old', .0030)
turn(g, A, B, at((-4, 58), (-4, 74), (-1, 78), (5, 79), (10, 76), (11, 58)), 'gun_copper', flat=f, n=48); turn(g, A, B, at((10, 50), (20, 50), (20, 74), (10, 74)), 'gun_dark', flat=f, n=48); g.round(A, B, smooth(at((18, 74), (28, 78), (42, 77.5), (56, 72), (70, 61), (82, 46), (90, 32), (95, 24)), 3), 'gun_copper', flat=f, n=48); turn(g, A, B, at((33, 74), (36, 74), (36, 79), (33, 79)), 'gun_brass', flat=f, n=48, bevel=.0003)
# Bowl.
g.round(q(84), q(112), [(0, 32), (.2, 34), (.5, 26), (1, 26)], 'gun_brass', flat=f, bevel=.0005); turn(g, A, B, smooth(at((90, 12), (90, 30), (97, 48), (110, 64), (128, 75), (146, 79.5)), 3) + at((151, 80), (155, 77), (154, 73)) + smooth(at((150, 71), (137, 63), (124, 50), (114, 34), (109, 14)), 3), 'gun_brass', flat=.94, n=56); turn(g, A, B, smooth(at((108, 13), (113, 34), (123, 51), (136, 64), (147, 70)), 3) + at((150, 68)) + smooth(at((140, 62), (128, 50), (119, 34), (114, 13)), 3), 'gun_copper', flat=.94, n=56); [turn(g, A, B, at((u, 56), (u + 4, 56), (u + 4, r), (u, r)), 'gun_copper', flat=.94, n=56, bevel=.0004) for u, r in ((112, 67.6), (128, 77))]; turn(g, A, B, at((146, 74), (156, 74), (156, 81), (146, 81)), 'gun_brass', flat=.94, n=56, bevel=.0008)
for i in range(10): a = i * math.tau / 10; p = q(155.5, 77.5 * math.cos(a)); g.ball(p, 2.6, 'gun_copper', 77.5 * .94 * math.sin(a) * g.m)
# Rod, insulators, bell and red tip.
g.round(q(120), q(262), [(0, 7), (1, 6)], 'gun_steel'); g.round(q(118), q(176), [(0, 16), (.25, 16), (.3, 11), (.4, 11), (.45, 14), (.6, 14), (.65, 9), (.75, 9), (.8, 11), (.95, 11), (1, 8)], 'gun_steel', bevel=.0004)
turn(g, A, B, at((192, 5), (192, 20), (195, 40), (201, 46), (212, 48), (226, 44), (240, 33), (250, 20), (253, 5)), 'gun_brass', flat=.94, n=48, bevel=.0006); [turn(g, A, B, at((u, 30), (u + 4, 30), (u + 4, r), (u, r)), 'gun_copper', flat=.94, n=48, bevel=.0004) for u, r in ((203, 49), (219, 47.6))]; g.round(q(182), q(196), [(0, 10), (.3, 14), (1, 14)], 'gun_steel', bevel=.0004); g.round(q(248), q(262), [(0, 18), (.4, 18), (.5, 14), (1, 13)], 'gun_steel', bevel=.0004)
g.round(q(258), q(279), [(0, 11), (.5, 11), (.8, 8), (.95, 4), (1, 1)], 'gun_lamp')
for i in range(6): a = i * math.tau / 6 + .26; g.ball(q(233, 38 * math.cos(a)), 3.6, 'gun_copper', 38 * .94 * math.sin(a) * g.m)
# Antenna.
g.round((289, 70), (289, 56), [(0, 12), (.4, 12), (.5, 8), (1, 7)], 'gun_brass', bevel=.0004); g.round((289, 60), (287, 26), [(0, 5), (1, 4)], 'gun_steel'); g.ball((287, 21), 11, 'gun_copper'); turn(g, (287, 26), (287, 16), [(.3, 8), (.7, 8), (.7, 12.4), (.3, 12.4)], 'gun_brass', bevel=.0003); [g.round((288.4, y), (288.3, y - 3), [(0, 7), (1, 7)], 'gun_brass', bevel=.0003) for y in (48, 41)]
# Pipes and bosses on the flanks.
pipe(g, [(203, 170, .0320), (206, 188, .0350), (218, 202, .0355), (238, 206, .0350), (258, 200, .0370), (270, 187, .0400), (278, 184, .0380)], 6, 'gun_copper'); pipe(g, [(224, 180, -.0320), (225, 192, -.0355), (231, 202, -.0358), (242, 206, -.0350), (258, 200, -.0370), (270, 187, -.0400), (278, 184, -.0380)], 6, 'gun_copper'); boss(g, 279, 184, .0335, [(-.004, 13), (.0050, 13), (.0060, 11), (.0060, 8), (.0040, 7)], 'gun_dark', 28); [boss(g, x, y, z, [(-.004, 11), (.0040, 11), (.0052, 9)], 'gun_dark', 24, one=f) for x, y, z, f in ((203, 168, .0270, 1), (224, 179, .0285, -1))]
pipe(g, [(178, 142, .0285), (168, 154, .0290), (166, 174, .0285), (174, 190, .0280), (190, 192, .0290)], 5, 'gun_brass'); boss(g, 188, 166, .0290, [(-.004, 15), (.0024, 15), (.0034, 13), (.0034, 11), (.0016, 10)], 'gun_copper', 32, one=1); boss(g, 188, 166, .0290, [(0, 10), (.0020, 10), (.0026, 9)], 'gun_dark', 20, one=1); [g.slab([(180, y), (196, y), (196, y + 2.4), (180, y + 2.4)], .0302, .0322, 'gun_brass', .0002) for y in (160.5, 165, 169.5)]
AB = smooth([(122, 192, 16, .008), (134, 180, 34, .0165), (158, 166, 52, .0240), (188, 155, 62, .0300), (216, 149, 67, .0330), (248, 145, 71, .0350)], 6); [wrap(g, AB, .60 + i * .055, .628 + i * .055, .55, 1.12, .0016, 'gun_copper', 2.35) for i in range(4)]; [boss(g, x, y, z, [(-.004, 5.4), (.0012, 5.4), (.0024, 3.6), (.0028, 1.4)], 'gun_copper', 16, one=(x == 212)) for x, y, z in ((212, 140, .0325), (232, 140, .0338), (232, 166, .0328), (150, 184, .0210), (146, 206, .0160), (246, 213, .0160), (200, 212, .0160))]
[loft(g, [(x, y, h, t), (x + 5, y - .8, h, t)], 'gun_copper', 44, 2.35, 1, (1, 1)) for x, y, h, t in ((226, 147.4, 69.6, .0346),)]
for i in range(4): x = 176 + i * 15; g.slab([(x, 108 - i * 6), (x + 6, 105 - i * 6), (x + 7, 90 - i * 3.6), (x + 2, 92 - i * 3.6)], -.0110, .0110, 'gun_copper', .0015)
# On the left, where the picture does not show it, is the port for the power cell: a fat glowing cartridge that goes in square to the skin.
S = g.at(186, 158, -.0296); I = g.at(202.4, 158, .0111); lathe(g, S, I, [(.012, 29), (-.0020, 29), (-.0034, 27.6), (-.0034, 20)], 'gun_copper', 40); lathe(g, S, I, [(-.0004, 28), (-.0004, 30.4), (.0030, 30.4), (.0030, 28)], 'gun_brass', 40, True, .0004); bore(g, S, I, 23, .012, 32)
g.handling = dict(feed=dict(kind='magazine', piece='cell', way=(-30, 0, -74.4), grab=(182.4, 158, -38.5), pull=True), trigger=dict(pivot=(177, 212), turn=12))
with g.piece('cell'):
    lathe(g, S, I, [(.0050, 22.4), (-.0040, 22.4), (-.0052, 20.6), (-.0052, 15)], 'gun_brass', 32); lathe(g, S, I, [(-.0040, 13), (-.0066, 13), (-.0084, 10), (-.0092, 6), (-.0095, 2)], 'gun_bluelight', 28); lathe(g, S, I, [(-.0045, 12.6), (-.0072, 12.6), (-.0080, 13.6), (-.0072, 15.4), (-.0045, 15.4)], 'gun_copper', 32, True)
    lathe(g, S, I, [(.004, 17.5), (.0330, 17.5)], 'gun_bluelight', 24); [lathe(g, S, I, [(t, 16), (t, 20.5), (t + .0025, 20.5), (t + .0025, 16)], 'gun_copper', 32, True, .0003) for t in (.0120, .0190, .0260)]; lathe(g, S, I, [(.0325, 21), (.0330, 22.4), (.0375, 22.4), (.0385, 19), (.0385, 12)], 'gun_brass', 32); lathe(g, S, I, [(.0380, 9), (.0405, 9), (.0412, 7)], 'gun_copper', 20)
    d = (I - S).normalized(); a = d.cross(Vector((0, 0, 1))).normalized(); b = d.cross(a)
    for i in range(6): k = (a * math.cos(i * math.tau / 6) + b * math.sin(i * math.tau / 6)) * 19.6 * g.m; lathe(g, S + k, I + k, [(.004, 2.2), (.0335, 2.2)], 'gun_brass', 10)
# The loop, its back pad and the trigger.
pipe(g, [(152, 212), (155, 250), (158, 300), (160, 340), (168, 362), (190, 372), (216, 371), (234, 358), (238, 330), (239, 290), (243, 250), (248, 212)], 19, 'gold_old', 28, .72, 6); [pipe(g, [(*P, .0) for P in pts], 21, 'gun_copper', 28, .74, 1) for pts in (((153.5, 228), (154, 234)), ((245, 228), (244.4, 234)), ((239, 306), (238.8, 312)), ((160.5, 340), (161.5, 345)), ((235, 352), (232, 358)))]
loft(g, [(141, 254, 9, .0080), (133, 272, 14, .0120), (131, 300, 15, .0130), (133, 328, 14, .0120), (141, 346, 9, .0080)], 'gold_old', 28, 2.2, 5, (4, 4), 6, .10); [g.ball((158, y), 4, 'gun_copper', z) for y in (262, 330) for z in (.0080, -.0080)]; g.ball((211, 306), 6, 'gun_brass'); g.round((212, 306), (228, 306), [(0, 4), (1, 5)], 'gun_brass')
with g.piece('trigger'): g.slab(curve([(169, 205), (187, 205), (188, 216), (190, 238), (190, 250), (202, 258), (201, 270), (186, 274), (172, 264), (166, 246), (167, 216)], 4), -.0050, .0050, 'gun_copper', .0020)
made.append(g)
