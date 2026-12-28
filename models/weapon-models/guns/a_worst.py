# Tools of this file on top of the kit: rounded outlines, real cuts, lofts, bent pipes, straps, turned knobs, wrapping.
TAU = math.tau
few = lambda n: n if n < 16 else max(14, round(n * .7))
def smooth(P, steps=5):
    """An open smooth line through points of any number of numbers."""
    P = [tuple(p) for p in P]; out = []
    for i in range(len(P) - 1):
        b, c = P[i], P[i + 1]; a = P[i - 1] if i else tuple(2 * q - w for q, w in zip(b, c)); d = P[i + 2] if i + 2 < len(P) else tuple(2 * q - w for q, w in zip(c, b))
        for k in range(steps): u = k / steps; out.append(tuple(.5 * (2 * q + (r - p) * u + (2 * p - 5 * q + 4 * r - s) * u * u + (3 * q - p - 3 * r + s) * u ** 3) for p, q, r, s in zip(a, b, c, d)))
    return out + [P[-1]]
def fil(pts, r=6, k=3):
    """Rounds the corners of an outline; r one radius or one for each corner."""
    out = []; n = len(pts)
    for i, p in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % n]; q = r[i % len(r)] if isinstance(r, (list, tuple)) else r; la, lb = math.dist(a, p), math.dist(b, p); q = min(q, la * .48, lb * .48)
        if q < .3: out.append(tuple(p)); continue
        s = [p[j] + (a[j] - p[j]) * q / la for j in (0, 1)]; e = [p[j] + (b[j] - p[j]) * q / lb for j in (0, 1)]
        for t in range(k + 1): u = t / k; out.append(tuple((1 - u) ** 2 * s[j] + 2 * u * (1 - u) * p[j] + u * u * e[j] for j in (0, 1)))
    return out
def slot(a, b, w, k=4):
    """The outline of a slot with round ends."""
    q = math.atan2(b[1] - a[1], b[0] - a[0]); r = w / 2
    return [(b[0] + r * math.cos(q - math.pi / 2 + i * math.pi / k), b[1] + r * math.sin(q - math.pi / 2 + i * math.pi / k)) for i in range(k + 1)] + [(a[0] + r * math.cos(q + math.pi / 2 + i * math.pi / k), a[1] + r * math.sin(q + math.pi / 2 + i * math.pi / k)) for i in range(k + 1)]
def ring(x, y, r, n=24, ry=None): return [(x + r * math.cos(i * TAU / n), y + (ry or r) * math.sin(i * TAU / n)) for i in range(n)]
def box(x0, y0, x1, y1, r=3, lean=0): return fil([(x0, y0), (x1, y0 + lean), (x1, y1 + lean), (x0, y1)], r)
def soft(o, seg=5): o.modifiers['b'].segments = min(seg, 3 if seg < 5 else 4); return o
def both(g, pts, z0, z1, mat, bevel=.0008, holes=()):
    O = [g.slab(pts, f * z0, f * z1, mat, bevel, holes) for f in (1, -1)]; [soft(o, 1) for o in O if 0 < bevel <= .0009]; return O
def cut(g, o, cutters):
    """Takes the cutters out of a part for good; the walls get the cutters' material."""
    bpy.context.view_layer.update()
    for q in (o, *cutters): [q.modifiers.remove(m) for m in list(q.modifiers) if m.type == 'EDGE_SPLIT']
    for c in cutters:
        m = o.modifiers.new('x', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.solver = 'EXACT'; m.object = c
        try: m.material_mode = 'TRANSFER'
        except Exception: pass
    bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me
    for c in cutters: g.parts.remove(c); bpy.data.objects.remove(c)
    for p in me.polygons: p.use_smooth = True
    m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .62; m = o.modifiers.new('w', 'WEIGHTED_NORMAL'); m.keep_sharp = True; return o
def rows(g, L, mat, split=.7, caps=True):
    """A skin over rings of points."""
    bm = bmesh.new(); L = [[bm.verts.new(v) for v in r] for r in L]; n = len(L[0])
    for p, q in zip(L, L[1:]): [bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i])) for i in range(n)]
    if caps: bm.faces.new(L[0]); bm.faces.new(L[-1])
    o = g.add(bm, mat)
    if split: m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = split
    return o
def loft(g, st, mat, power=2.4, n=36, steps=5, dome=(0, 0), split=.7, bump=None):
    """A rounded body. Each station is (point on one outline, point on the other, half thickness, middle z); dome rounds the first and last end off by so many picture units."""
    n = max(28, few(n)); S = [(*s[0], *s[1], s[2], s[3] if len(s) > 3 else 0) for s in st]; S = smooth(S, steps) if steps > 1 else S
    def end(s, t, d):
        cx, cy, tx, ty = (s[0] + s[2]) / 2, (s[1] + s[3]) / 2, (t[0] + t[2]) / 2, (t[1] + t[3]) / 2; nx, ny = -(s[3] - s[1]), s[2] - s[0]; l = math.hypot(nx, ny) or 1; nx, ny = nx / l, ny / l
        if nx * (cx - tx) + ny * (cy - ty) < 0: nx, ny = -nx, -ny
        out = []
        for i in range(1, 8): a = i / 7 * math.pi / 2; k, h = max(math.cos(a), .03), math.sin(a) * d; mx, my = cx + nx * h, cy + ny * h; out.append((mx + (s[0] - cx) * k, my + (s[1] - cy) * k, mx + (s[2] - cx) * k, my + (s[3] - cy) * k, s[4] * k, s[5]))
        return out
    A, B = (end(S[0], S[1], dome[0])[::-1] if dome[0] else []), (end(S[-1], S[-2], dome[1]) if dome[1] else []); S = A + S + B; L = []
    for j, s in enumerate(S):
        r = []
        for i in range(n):
            # even steps of the way the surface faces, so that tight corners get as many as broad ones
            q = i * TAU / n; h_ = math.dist(s[:2], s[2:4]) / 2 * g.m; c, v = (h_ * abs(math.cos(q))) ** (1 / (power - 1)), (s[4] * abs(math.sin(q))) ** (1 / (power - 1)); l = (c ** power + v ** power) ** (1 / power); c, v = math.copysign(c / l, math.cos(q)), math.copysign(v / l, math.sin(q)); f = bump(j / (len(S) - 1), q) if bump else 1; r.append(g.at((s[0] + s[2]) / 2 + (s[0] - s[2]) / 2 * c * f, (s[1] + s[3]) / 2 + (s[1] - s[3]) / 2 * c * f, s[5] + s[4] * v * f))
        L.append(r)
    return rows(g, L, mat, split)
def pipe(g, pts, r, mat, n=11, steps=4, flat=1):
    """A bent pipe or cable through (x, y, z in metres); r one radius or one for each point."""
    n = few(n); P = [(*p, *([0] if len(p) < 3 else [])) for p in pts]; R = r if isinstance(r, (list, tuple)) else [r] * len(P); Q = [(*p, q) for p, q in zip(P, R)]; Q = smooth(Q, steps) if steps > 1 and len(Q) > 2 else Q; W = [g.at(*q[:3]) for q in Q]; L = []; up = None
    for i, w in enumerate(W):
        d = (W[min(i + 1, len(W) - 1)] - W[max(i - 1, 0)]).normalized(); up = (d.orthogonal() if up is None else up - d * up.dot(d)).normalized(); side = d.cross(up); L.append([w + (up * math.cos(k * TAU / n) + side * math.sin(k * TAU / n) * flat) * max(Q[i][3], .05) * g.m for k in range(n)])
    return rows(g, L, mat, .9)
def strap(g, pts, thick, z0, z1, mat, bevel=.0006, steps=5):
    """A bent flat bar such as a trigger guard; pts is its middle line."""
    P = smooth(pts, steps) if steps > 1 else pts; a, b = [], []
    for i, p in enumerate(P): u, v = P[max(i - 1, 0)], P[min(i + 1, len(P) - 1)]; l = math.dist(u, v); nx, ny = -(v[1] - u[1]) / l * thick / 2, (v[0] - u[0]) / l * thick / 2; a.append((p[0] + nx, p[1] + ny)); b.append((p[0] - nx, p[1] - ny))
    return g.slab(a + b[::-1], z0, z1, mat, bevel)
def lathe(g, a, b, rings, mat, z=0, n=36, teeth=0, deep=0, flat=1, wave=None, split=.6):
    """Like the kit's round, but rings are (place in picture units from a, radius), may turn back inside to make a bore, and may be fluted."""
    n = teeth * 4 if teeth else few(n)
    A, B = g.at(*a, z), g.at(*b, z); d = (B - A).normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized(); L = []
    for t, r in rings: L.append([A + d * t * g.m + (up * math.cos(i * TAU / n) + side * math.sin(i * TAU / n) * flat) * max(r - (deep if teeth and i % 4 > 1 else 0), .02) * (wave(i * TAU / n) if wave else 1) * g.m for i in range(n)])
    return rows(g, L, mat, split)
def fins(x0, x1, count, lo, hi, part=.5):
    """Rings for a row of cooling fins or windings between two places."""
    w = (x1 - x0) / count; return [q for i in range(count) for q in ((x0 + i * w + w * (1 - part) / 2, lo), (x0 + i * w + w * (1 - part) / 2 + w * .08, hi), (x0 + i * w + w * (1 + part) / 2 - w * .08, hi), (x0 + i * w + w * (1 + part) / 2, lo))] + [(x1, lo)]
def turn(g, x, y, prof, mat, sides=(1, -1), n=24, teeth=0, deep=0):
    """A knob, button or rivet standing out of the side; prof is (z in metres, radius in picture units) from the inside out."""
    n = teeth * 4 if teeth else few(n)
    for f in sides: rows(g, [[g.at(x + max(r - (deep if teeth and i % 4 > 1 else 0), .02) * math.cos(i * TAU / n), y + max(r - (deep if teeth and i % 4 > 1 else 0), .02) * math.sin(i * TAU / n), f * z) for i in range(n)] for z, r in prof], mat, .5)
def rivet(g, x, y, z, r, mat='gun_steel', high=None, sides=(1, -1)): h = high or r * g.m * .6; turn(g, x, y, [(z - .001, r), (z + h * .35, r), (z + h * .85, r * .65), (z + h, .02)], mat, sides, 12)
def bolt(g, x, y, z, r, mat='gun_steel', sides=(1, -1), high=None):
    """A socket head screw."""
    h = high or .0014; turn(g, x, y, [(z - .001, r), (z + h * .7, r), (z + h, r * .84), (z + h, r * .5), (z + h * .35, r * .5)], mat, sides, 14); [g.slab(ring(x, y, r * .52, 6), f * (z - .0005), f * (z + h * .4), 'gun_dark', 0) for f in sides]
def slotted(g, x, y, z, r, mat='gun_steel', q=.4, sides=(1, -1)):
    h = .0011; turn(g, x, y, [(z - .001, r), (z + h * .6, r), (z + h, r * .82), (z + h, .02)], mat, sides, 14); c, s = math.cos(q) * r * .78, math.sin(q) * r * .78; [g.slab(slot((x - c, y - s), (x + c, y + s), r * .26, 2), f * z, f * (z + h + .00012), 'gun_dark', 0) for f in sides]
def lamp(g, x, y, z, r, mat, rim='gun_steel', sides=(1, -1)): turn(g, x, y, [(z - .001, r * 1.45), (z + r * g.m * .3, r * 1.45), (z + r * g.m * .42, r * 1.3), (z + r * g.m * .42, r * .95), (z, r * .95)], rim, sides, 18); turn(g, x, y, [(z - .0008, r), (z + r * g.m * .3, r), (z + r * g.m * .62, r * .75), (z + r * g.m * .8, r * .35), (z + r * g.m * .82, .02)], mat, sides, 14)
def helix(g, a, b, rad, turns, wide, thick, mat, hand=1, start=0, flat=1, z=0, n=28, tilt=0):
    """A band wound round an axis; rad(t) is the radius in picture units, t from 0 to 1."""
    A, B = g.at(*a, z), g.at(*b, z); D = B - A; d = D.normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized(); N = int(abs(turns) * n) + 1; L = []; len_ = D.length / g.m
    for i in range(N + 1):
        t = i / N; q = start + hand * turns * TAU * t; r = rad(t); o = up * math.cos(q) + side * math.sin(q) * flat; c = A + D * t; w = d * wide / 2 * g.m; lo, hi = o * (r - thick * .8) * g.m, o * (r + thick) * g.m; e = o * tilt * g.m
        L.append([c - w + lo, c - w + o * (r + thick * .5) * g.m, c - w * .8 + hi, c + w * .8 + hi + e, c + w + o * (r + thick * .5) * g.m + e, c + w + lo])
    return rows(g, L, mat, .9)
def bead(g, p, r, mat, z=0, n=9, k=5):
    """A small round rivet head or grain."""
    c = g.at(*p, z); r *= g.m; rows(g, [[c + Vector((math.sin(a) * math.cos(q), math.sin(a) * math.sin(q), math.cos(a))) * r for q in [i * TAU / n for i in range(n)]] for a in [max(.06, min(math.pi - .06, j * math.pi / k)) for j in range(k + 1)]], mat, 0)
def spike(g, a, b, r, mat='gun_steel', z=0, bend=(0, 0), z1=None, n=12, k=.45):
    """A curved thorn from a to b."""
    z1 = z if z1 is None else z1; m = ((a[0] + b[0]) / 2 + bend[0], (a[1] + b[1]) / 2 + bend[1], (z + z1) / 2); return pipe(g, [(*a, z), m, (*b, z1)], [r, r * k * 1.15, .06], mat, n, 5)
def glass(g, a, b, r, at_, bulge, mat, z=0): lathe(g, a, b, [(at_, r), (at_ - bulge * .5, r * .75), (at_ - bulge * .9, r * .4), (at_ - bulge, .02)], mat, z, 32)

def bore(g, a, b, at_, r, z=0, mat='gun_dark'): lathe(g, a, b, [(at_ - 1, r), (at_, r)], mat, z, 28)
def claw(g, a, b, t0, t1, r0, r1, q0, q1, mat, bevel=.0006, k=5):
    """A piece of a ring round an axis: t along it in picture units, r inside and outside, q from angle to angle (0 up, a quarter turn towards the viewer's far side)."""
    A, B = g.at(*a), g.at(*b); d = (B - A).normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized(); at = lambda t, r, q: A + (d * t + (up * math.cos(q) + side * math.sin(q)) * r) * g.m; Q = [q0 + (q1 - q0) * i / k for i in range(k + 1)]; bm = bmesh.new(); L = [[bm.verts.new(at(t, r, q)) for r, q in [(r1, q) for q in Q] + [(r0, q) for q in Q[::-1]]] for t in (t0, t1)]; n = len(L[0]); [bm.faces.new((L[0][i], L[0][(i + 1) % n], L[1][(i + 1) % n], L[1][i])) for i in range(n)]; bm.faces.new(L[0]); bm.faces.new(L[1]); return g.add(bm, mat, bevel)

class Loaded(Gun):
    """A gun that comes apart in the hands: what moves is shaded by itself and the body without it, so that no dark patch travels or stays behind."""
    def shade(s, o):
        from mathutils.bvhtree import BVHTree
        me = o.data; me.calc_loop_triangles(); co = [v.co.copy() for v in me.vertices]; vs = [p.vertices[:] for p in me.polygons]; ek = [p.edge_keys for p in me.polygons]; mid = [p.center.copy() for p in me.polygons]; nor = [p.normal.copy() for p in me.polygons]; area = [p.area for p in me.polygons]; loops = [list(p.loop_indices) for p in me.polygons]; flat = [0.0] * (3 * len(me.loops)); me.corner_normals.foreach_get('vector', flat); lv = [0] * len(me.loops); me.loops.foreach_get('vertex_index', lv)
        mv = me.attributes.get('moves'); of = np_array(mv, len(vs)) if mv else [0] * len(vs); trees = {k: BVHTree.FromPolygons(co, [v for v, q in zip(vs, of) if q == k]) for k in set(of)}; rays = [Vector((math.cos(i * 2.4) * math.sqrt(1 - z * z), math.sin(i * 2.4) * math.sqrt(1 - z * z), z)) for i in range(20) for z in [1 - (i + .5) / 20]]; known = {}; around = {}; up = list(range(len(vs)))
        for i, k in enumerate(ek): [around.setdefault(e, []).append(i) for e in k]
        def root(i):
            while up[i] != i: up[i] = up[up[i]]; i = up[i]
            return i
        for f in around.values(): [up.__setitem__(root(f[0]), root(q)) for q in f[1:]]
        colors = [1.0] * (4 * len(lv)); mark = me.attributes.get('letter'); letter = [False] * len(vs)
        if mark: mark.data.foreach_get('value', letter)
        for i, v in enumerate(vs):
            thin = min(area[i] / max((co[v[j]] - co[v[j - 1]]).length, 1e-6) for j in range(len(v))); turn_ = max([nor[i].angle(nor[q], 0) for e in ek[i] for q in around[e] if q != i and (mid[q] - mid[i]).dot(nor[i]) < 0], default=0); edge = .5 if letter[i] else 1 if thin < .0026 and turn_ > .25 else 0; part = (root(i) * .61803) % 1
            for l in loops[i]:
                n = Vector(flat[3 * l:3 * l + 3]); key = (lv[l], round(n.x, 1), round(n.y, 1), round(n.z, 1))
                if key not in known: q = n.to_track_quat('Z', 'Y'); c = co[lv[l]] + n * .0006; known[key] = 1 - .75 * sum(trees[of[i]].ray_cast(c, q @ r, .05)[0] is not None for r in rays) / len(rays)
                colors[4 * l:4 * l + 3] = known[key], edge, part
        me.color_attributes.new('Color', 'BYTE_COLOR', 'CORNER').data.foreach_set('color', colors)

# PPK12 Gauss Pistol: a coil gun with a wooden grip behind a long battery magazine.
g = Loaded('gauss_pistol', 394, .27, (125, 205), tilt=13); M = g.m; A, B = (230, 78), (545, 160); ax = lambda t, up=0: (A[0] + .9678 * t + .2519 * up, A[1] + .2519 * t - .9678 * up)
well = lambda: g.slab([(237, 163), (300, 161), (348.4, 154), (348.6, 300), (237, 300)], -.0162, .0162, 'gun_dark', 0) # where the battery magazine goes up into the gun
body = g.slab(fil([(146, 84), (152, 68), (174, 40), (200, 29), (262, 27), (300, 52), (320, 120), (322, 188), (300, 206), (232, 242), (216, 238), (216, 154), (166, 128), (160, 110), (148, 100)], [10, 10, 14, 10, 14, 10, 10, 10, 10, 6, 6, 14, 10, 8, 8]), -.0205, .0205, 'gun_black', .005); soft(body, 4)
cut(g, body, [g.slab(slot((172 + i * 12, 74), (167 + i * 12, 110), 5.5), f * .0165, f * .03, 'gun_dark', 0) for i in range(5) for f in (1, -1)] + [g.slab(box(238, 142, 296, 168, 5, -5), f * .017, f * .03, 'gun_dark', 0) for f in (1, -1)] + [well()])
# the cap on top, the plates of the sides
soft(g.slab(fil([(180, 38), (202, 26), (256, 25), (257, 52), (170, 62)], 6), -.0222, .0222, 'gun_plate', .0025), 4); both(g, fil([(182, 45), (250, 38), (250, 47), (178, 55)], 3), .021, .0232, 'gun_grey', .0006)
for x, y in ((188, 57), (246, 51.5)): slotted(g, x, y, .0221, 3, q=x)
both(g, fil([(222, 176), (296, 170), (296, 196), (236, 230), (222, 230)], 5), .0195, .0222, 'gun_plate', .0008); both(g, fil([(228, 182), (290, 176), (290, 192), (236, 223), (228, 223)], 4), .0215, .0226, 'gun_black', .0004)
for i in range(4): both(g, slot((244 + i * 13, 146.5 - i * 1.2), (244 + i * 13, 162 - i * 1.2), 7), .0166, .0196, 'gun_copper', .0008)
g.text('PPK12', (232, 206), 9, .0226, 'gun_white', .0002, 4); [bolt(g, x, y, .0202, 3.4) for x, y in ((158, 104), (226, 162), (308, 184))]
# the barrel: flanges, copper windings between them, the bulb and its claws
lathe(g, A, B, [(0, 8), (3, 24), (9, 37), (16, 45), (20, 45), (22, 40), (28, 40), (29, 51), (31, 53), (45, 53), (47, 51), (48, 43)] + [(50, 43), (70, 43)] + [(71, 53), (73, 55), (82, 55), (84, 53), (85, 44)] + [(87, 44), (107, 44)] + [(108, 62), (110, 65), (124, 65), (126, 63), (127, 55)] + [(128, 55), (148, 55)] + [(149, 64), (151, 67), (174, 67), (177, 64), (178, 57), (206, 52), (210, 48), (212, 42), (222, 42)], 'gun_plate', n=48)
for t0, t1, r in ((50, 70, 46.2), (87, 107, 47.6), (128, 148, 58.6)): lathe(g, A, B, fins(t0, t1, 5, r - 1, r + 1.8, .8), 'gun_steel', n=44)
lathe(g, A, B, [(216, 40), (218, 56), (221, 61), (232, 62), (235, 60), (236, 54), (242, 54), (243, 61), (246, 64), (264, 64.5), (268, 62), (269, 58), (274, 58), (275, 61), (284, 58), (294, 51), (302, 42), (307, 33), (309, 26), (308, 21), (304, 19), (286, 18)], 'gun_grey', n=48); bore(g, A, B, 287, 18.5); lathe(g, A, B, [(280, 9), (300, 9), (301.5, 7.5), (301.5, 5), (292, 5)], 'gun_copper', n=20)
for i in range(4): q = math.pi / 4 + i * math.pi / 2; claw(g, A, B, 286, 326, 21, 32, q - .3, q + .3, 'gun_plate', .0012); claw(g, A, B, 322, 330, 17, 31, q - .24, q + .24, 'gun_dark', .001)
for i in range(8):
    q = math.pi / 8 + i * math.pi / 4; c = ax(275, 53.5 * math.cos(q)); d = ax(287, 50 * math.cos(q)); lathe(g, c, d, [(0, 4.6), (9, 4.6), (11, 3.6), (11, 2.2), (7, 2.2)], 'gun_steel', math.sin(q) * 53 * M, 14)
for i in range(6): q = i * math.pi / 3; p, e = ax(156, 67 * math.cos(q)), ax(170, 67 * math.cos(q)); g.round(p, e, [(0, 2.6), (1, 2.6)], 'gun_steel', math.sin(q) * 67 * M, 12)
for f in (1, -1): pipe(g, [(262, 122, f * .016), (274, 138, f * .025), (300, 150, f * .029), (328, 158, f * .032), (352, 156, f * .031), (372, 160, f * .026)], 4.2, 'gun_rubber', 14); pipe(g, [(262, 130, f * .014), (272, 146, f * .023), (300, 160, f * .026), (330, 168, f * .029), (356, 168, f * .027), (376, 170, f * .02)], 3, 'gun_steel', 12)
# the carrying handle
pipe(g, [(284, 60, 0), (290, 34, 0), (304, 16, 0), (326, 13, 0), (347, 16, 0), (360, 34, 0), (366, 58, 0)], 5, 'gun_steel', 18); pipe(g, [(306, 15.4, 0), (326, 13.2, 0), (345, 15.6, 0)], 6.6, 'gun_rubber', 18)
# the battery magazine with its clamp and foot
with g.piece('magazine'):
    mag = soft(g.slab(fil([(238, 170), (300, 168), (347, 162), (348, 296), (322, 330), (292, 366), (240, 356)], [4, 4, 4, 8, 8, 8, 8]), -.0155, .0155, 'gun_black', .0022), 4); cut(g, mag, [g.slab(slot((248, 270 + i * 13), (290, 264 + i * 13), 6), f * .0125, f * .03, 'gun_dark', 0) for i in range(4) for f in (1, -1)] + [g.slab([(290, 150), (334, 150), (334, 176), (290, 176)], -.0048, .0048, 'gun_dark', 0)])
    both(g, fil([(304, 205), (343, 187), (343, 284), (304, 306)], 5), .014, .018, 'gun_plate', .0012); [both(g, slot((x, 205), (x, 286 - (x - 314) * .5), 4), .0175, .0192, 'gun_grey', .0006) for x in (314, 323, 332)]
    for i in range(4): both(g, slot((252, 270.5 + i * 13), (286, 265.6 + i * 13), 3), .012, .0142, 'gun_copper', .0005)
    soft(g.slab(fil([(240, 344), (344, 282), (368, 298), (374, 304), (366, 326), (292, 387), (274, 380), (240, 360)], [5, 6, 4, 6, 6, 8, 6, 5]), -.0195, .0195, 'gun_black', .003), 4); both(g, fil([(250, 348), (344, 291), (354, 299), (258, 361)], 3), .0185, .0208, 'gun_plate', .0008)
    for i in range(5): both(g, slot((272 + i * 17, 368 - i * 11.5), (282 + i * 17, 376 - i * 13), 4), .019, .0204, 'gun_plate', .0005)
    # its head: three contacts for the coils and the slugs in their mouth
    for i in range(3): g.slab(box(245 + i * 14, 166.6, 254 + i * 14, 172, 1), -.0105, .0105, 'gun_copper', .0004)
    for i in range(2): lathe(g, (293, 171 + i * 6), (331, 168 + i * 6), [(0, 3.4), (22, 3.4), (30, 2.2), (37, .1)], 'gun_steel', n=16)
frame = soft(g.slab(fil([(290, 140), (353, 140), (354, 166), (236, 249), (225, 234), (290, 185)], [2, 2, 5, 5, 5, 2]), -.0200, .0200, 'gun_black', .0012), 3); cut(g, frame, [well()])
both(g, fil([(222, 234), (340, 151), (354, 166), (236, 249)], 5), .0185, .0222, 'gun_plate', .0014); [bolt(g, x, y, .0222, 4) for x, y in ((238, 235), (339, 164))]; both(g, slot((256, 222), (322, 176), 5), .0215, .0232, 'gun_dark', .0005)
# the coupling in front of it
soft(g.slab(fil([(348.8, 150), (370, 146), (389, 197), (384, 206), (354, 219), (348.8, 206)], [2, 6, 6, 6, 6, 4]), -.0135, .0135, 'gun_black', .002), 4); both(g, fil([(352, 160), (364, 158), (382, 197), (370, 205)], 3), .0125, .0158, 'gun_plate', .0008)
# the grip, its cap, trigger and guard
loft(g, [((168, 116), (222, 146), .0125), ((160, 134), (206, 166), .0128), ((144, 152), (187, 187), .0132), ((124, 173), (168, 207), .0138), ((104, 196), (156, 224), .0148), ((92, 218), (150, 240), .0156), ((91, 236), (146, 252), .0146)], 'gun_wood', 2.5, 40, 5, (0, 11))
turn(g, 118, 225, [(.0135, 10), (.0158, 10), (.0163, 9), (.0163, 7), (.0157, 7)], 'gun_brass', n=32); turn(g, 118, 225, [(.0135, 6.5), (.0162, 6), (.0168, 3), (.017, .1)], 'gun_steel', n=20); slotted(g, 168, 164, .0124, 4, 'gun_brass')
strap(g, [(182, 188), (186, 201), (198, 203), (212, 200), (220, 206)], 4.5, -.0045, .0045, 'gun_brass'); 
with g.piece('trigger'): strap(g, [(203, 146), (199, 160), (196, 172), (198, 184), (204, 193)], 5, -.0035, .0035, 'gun_steel')
# knobs at the back
lathe(g, (166, 76.6), (152, 73.3), [(0, 19), (8, 19), (10, 17), (10, 13.4)], 'gun_plate', n=36)
with g.piece('bolt'): lathe(g, (172, 78), (138, 70), [(0, 13), (18, 13), (20, 16), (30, 16), (32, 14), (32, 9), (30, 9)], 'gun_steel', teeth=14, deep=1.5); lathe(g, (240, 94), (172, 78), [(0, 9), (71, 9)], 'gun_steel', n=24)
rivet(g, 214, 42, .0228, 3.2, 'gun_lamp'); rivet(g, 226, 40.8, .0228, 3.2, 'gun_glow')
g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(1, 155), grab=(300, 330)), work=dict(piece='bolt', way=(-54, -12.7), grab=(142, 71), springs=True, chambers=True, name='charging knob'), trigger=dict(pivot=(202, 150), turn=12)); made.append(g)

# H&K G11 and G11E: a smooth case with a carrying handle for a sight. The G11E is the same rifle drawn at s of the size, with a barrel shroud, a scope and electronics.
def g11(g, s=1, ox=0, oy=0):
    X = lambda x: x * s + ox; Y = lambda y: y * s + oy; P = lambda pts: [(X(x), Y(y)) for x, y in pts]; R = lambda r: r * s
    # the fore-end: a dark core with a slotted jacket round it
    side = fil([(44, 197), (370, 178), (372, 250), (46, 283)], 5); core = soft(g.slab(P(fil([(16, 188), (30, 184), (372, 176), (372, 251), (48, 284), (20, 278), (15, 268)], [6, 8, 3, 3, 8, 6, 6])), -.0235, .0235, 'gun_black', .005), 5); trough = lambda: g.slab(P([(-10, 100), (410, 100), (410, 188), (-10, 195.5)]), -.0176, .0176, 'gun_dark', 0); cut(g, core, [trough()]) # the magazine lies in a trough along the top
    holes = [P(slot((92, 217 + i * 14.4 - 1.5), (352, 199.5 + i * 13.4 - .5), 6.2, 4)) for i in range(4)] + [P(slot((65, 215), (65, 256), 11, 5))]; both(g, P(side), .021, .0262, 'gun_black', .0009, holes)
    for i in range(4): both(g, P(slot((90, 217 + i * 14.4 - 1.5), (354, 199.5 + i * 13.4 - .5), 6, 4)), .021, .0239, 'gun_dark', 0)
    both(g, P(fil([(44, 196), (51, 195.6), (51, 282), (46, 282.6)], 2)), .0255, .0272, 'gun_grey', .0005); both(g, P(slot((65, 219), (65, 252), 5, 4)), .023, .0252, 'gun_steel', .0006); both(g, P([(74, 200), (366, 183), (366, 187), (74, 204)]), .0255, .0268, 'gun_plate', .0004)
    # the long magazine above the barrel, with the loop to draw it out by; its last rounds stand in the receiver, point down
    with g.piece('magazine'):
        m = soft(g.slab(P(fil([(88, 154), (100, 151), (368, 137), (403, 135.2), (403, 182), (368, 182.7), (92, 188), (84, 180)], [6, 5, 0, 2, 2, 0, 5, 7])), -.0165, .0165, 'gun_black', .0022), 4); cut(g, m, [g.slab(P([(393.6, 139), (410, 139), (410, 192), (393.6, 192)]), -.0052, .0052, 'gun_dark', 0)])
        both(g, P(slot((128, 178.5 - 2), (358, 164 - 1), 7, 4)), .016, .0172, 'gun_dark', .0003); both(g, P(slot((128, 176), (358, 162.5), 3, 4)), .0165, .0182, 'gun_plate', .0005)
        both(g, P(box(96, 160, 120, 184, 4, -1.4)), .016, .0186, 'gun_plate', .0008); both(g, P(box(101, 165, 115, 178, 3, -1)), .018, .0192, 'gun_dark', .0004); both(g, P([(126, 156), (360, 143.5), (360, 146), (126, 158.5)]), .015, .0172, 'gun_plate', .0004)
        for i in range(4): both(g, P(slot((372 + i * 5.6, 142 - i * .3), (372 + i * 5.6, 166 - i * .3), 1.6, 3)), .0160, .0168, 'gun_dark', 0)
        pipe(g, [(X(96), Y(171), 0), (X(76), Y(169), 0), (X(50), Y(170), 0), (X(42), Y(174), 0), (X(41), Y(186), 0)], R(4), 'gun_grey', 14); soft(g.slab(P(fil([(48, 178), (90, 175), (90, 187), (46, 189)], 3)), -.008, .008, 'gun_dark', .002), 3)
    with g.piece('round'):
        g.slab(P(box(395, 149, 402, 173.4, .8)), -.0043, .0043, 'gun_tan', .0006); lathe(g, (X(398.5), Y(172.4)), (X(398.5), Y(181.4)), [(0, R(2.4)), (R(4), R(2.3)), (R(7), R(1.5)), (R(9), .1)], 'gun_copper', n=16)
    # the receiver
    case = soft(g.slab(P(fil([(367, 134), (376, 129), (505, 119), (514, 116), (616, 113), (626, 124), (630, 150), (629, 214), (620, 223), (534, 235), (490, 243), (376, 248.5), (367, 240)], [6, 6, 3, 3, 9, 12, 20, 9, 10, 20, 20, 8, 6])), -.028, .028, 'gun_grey', .0065), 6)
    seam = [P([(374, 140), (376.4, 140), (376.4, 243), (374, 243)])] + [P([(508, 119), (510.6, 119), (514, 158), (522, 168), (519.6, 169), (511.4, 159)]), P([(520, 166.6), (630, 158.4), (630, 161), (520, 169.2)]), P([(500, 170), (502.4, 170), (505, 240), (502.6, 240)]), P([(613.6, 100), (617, 100), (617, 240), (613.6, 240)])]
    cut(g, case, [g.slab(q, f * .0268, f * .04, 'gun_dark', 0) for q in seam for f in (1, -1)] + [g.slab(P(box(524, 190, 560, 231, 5, -4)), f * .0262, f * .04, 'gun_dark', 0) for f in (1, -1)] + [g.slab(P([(355, 136.4), (407, 133.7), (407, 184.4), (355, 187)]), -.0176, .0176, 'gun_dark', 0), g.slab(P(ring(542, 209, 10.5, 28)), -.022, .04, 'gun_dark', 0)])
    both(g, P(fil([(519, 124), (602, 119.7), (609, 130), (610, 154), (526, 161), (520, 154)], 6)), .027, .0298, 'gun_grey', .0014); both(g, P(fil([(566, 205), (610, 200.7), (610, 216), (602, 220), (566, 226)], 4)), .027, .0292, 'gun_plate', .0008)
    # the cocking handle in its square well: on the left it is drawn out against its spring, on the right is only its cover
    both(g, P(box(527, 193, 557, 227, 4, -3.4)), .0262, .0274, 'gun_plate', .0005, [P(ring(542, 209, 10.5, 28))]); g.slab(P(ring(542, 209, 11, 24)), -.0264, -.0274, 'gun_plate', 0)
    for f in (1, -1):
        with g.piece('bolt' if f == 1 else ''): turn(g, X(542), Y(209), [(.0276, R(13)), (.0292, R(13)), (.0298, R(12)), (.0298, R(8.6)), (.0284, R(8.6))], 'gun_grey', (f,), teeth=18, deep=R(.9)); turn(g, X(542), Y(209), [(.027, R(6)), (.0305, R(6)), (.0312, R(5)), (.0312, .1)], 'gun_steel', (f,), n=28); g.slab(P(slot((538, 215), (546, 203), 3.4, 3)), f * .031, f * .0318, 'gun_dark', .0002)
    with g.piece('bolt'): turn(g, X(542), Y(209), [(-.0205, R(8)), (.012, R(8)), (.0135, R(6.6)), (.0165, R(6.6)), (.018, R(8)), (.0285, R(8))], 'gun_steel', (1,), n=28)
    # buttplate, top rail, lug
    soft(g.slab(P(fil([(616, 116), (626, 116), (636, 126), (636, 214), (628, 222), (616, 222)], 5)), -.0255, .0255, 'gun_rubber', .0045), 5); [g.slab(P(slot((630, 132 + i * 11), (637.2, 132 + i * 11), 3, 3)), -.018, .018, 'gun_dark', 0) for i in range(8)]
    soft(g.slab(P(fil([(376, 121), (500, 111.5), (500, 124), (376, 134)], 2)), -.0095, .0095, 'gun_black', .0012), 3); [g.slab(P([(388 + i * 10, 117 - i * .75), (393 + i * 10, 116.6 - i * .75), (393 + i * 10, 126), (388 + i * 10, 126)]), -.0125, .0125, 'gun_black', .0008) for i in range(11)]; soft(g.slab(P(box(570, 109, 600, 122, 3, -1)), -.009, .009, 'gun_plate', .0016), 3)
    for x, y in ((384, 141), (384, 234), (494, 131), (494, 228), (604, 173)): bolt(g, X(x), Y(y), .0278, R(3.6))
    slotted(g, X(576), Y(177), .0278, R(5)); pipe(g, [(X(591), Y(186), .0265), (X(591), Y(186), .034), (X(591), Y(200), .036), (X(591), Y(204), .0265)], R(2.6), 'gun_steel', 10, 4); pipe(g, [(X(591), Y(186), -.0265), (X(591), Y(186), -.034), (X(591), Y(200), -.036), (X(591), Y(204), -.0265)], R(2.6), 'gun_steel', 10, 4)
    # the grip frame, grip, trigger and guard
    soft(g.slab(P(fil([(356, 244), (460, 238), (459, 262), (430, 263), (370, 264), (358, 258)], 4)), -.0135, .0135, 'gun_black', .003), 4); strap(g, [(X(x), Y(y)) for x, y in ((362, 256), (369, 270), (379, 286), (396, 290), (420, 289.5), (434, 286), (441, 280))], R(5), -.0055, .0055, 'gun_black', .0008)
    
    with g.piece('trigger'): strap(g, [(X(x), Y(y)) for x, y in ((416, 247), (414, 256), (410, 266), (410, 274), (414, 283))], R(6), -.004, .004, 'gun_steel', .001)
    rivet(g, X(414), Y(259), .0133, R(3)); turn(g, X(440), Y(252), [(.013, R(6)), (.0155, R(6)), (.016, R(5)), (.016, .1)], 'gun_steel', n=24); both(g, P(slot((440, 252), (426, 249), 4, 3)), .0155, .0175, 'gun_steel', .0005)
    loft(g, [(*P([(424, 247), (459, 243)]), .0125), (*P([(425, 262), (461, 258)]), .0128), (*P([(428, 276), (466, 271)]), .0135), (*P([(430, 292), (470, 287)]), .0142), (*P([(433, 308), (474, 303)]), .0145), (*P([(436, 324), (479, 318)]), .0145)], 'gun_black', 3, 28, 3, (0, R(5)))
    for f in (1, -1): [g.slab(P(slot((438 + i * 8, 272 - i * 1.2), (444.5 + i * 8.4, 314 - i * 1.3), 3.6, 4)), f * .012, f * (.0147 - abs(i - 1.5) * .0004), 'gun_dark', .0004) for i in range(4)]
    soft(g.slab(P(fil([(433, 322), (480, 316), (482, 326), (436, 332)], 3)), -.0152, .0152, 'gun_rubber', .0022), 3)
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(-125 * s, 5.4 * s), grab=(X(180), Y(158))), work=dict(piece='bolt', way=(0, 0, 40), grab=(X(542), Y(209), 31), springs=True, chambers=True, name='cocking handle'), trigger=dict(pivot=(X(415), Y(254)), turn=14), round=True); g.trough = trough
    return X, Y, P, R
g = Loaded('g11', 352, .75, (1094 - 640, 262), True, -2.47); X, Y, PP, R = g11(g); a, b = (60, 210), (10, 212.7)
lathe(g, a, b, [(0, 14), (30, 14), (32, 12.5), (34, 12.5), (35, 14), (44, 14), (46, 12.5), (46, 8.4), (44, 7.6), (24, 7.6)], 'gun_steel', n=40); bore(g, a, b, 25, 8); g.text('G11', (394, 226), 18, .0281, 'gun_plate', .0003, 4); g.text('4.7 mm', (442, 222), 9, .0281, 'gun_plate', .0003, 4)
# the sight on its two posts
for x, w, y in ((366, 17, 134), (461, 15, 127)): soft(g.slab(fil([(x - w / 2, 86), (x + w / 2, 85), (x + w / 2, y), (x - w / 2, y + 1)], 1), -.0095, .0095, 'gun_grey', .002), 4); soft(g.slab(box(x - w / 2 - 4, 118 - (x - 366) * .075, x + w / 2 + 4, 131 - (x - 366) * .075, 3, -1), -.0135, .0135, 'gun_black', .0018), 3); bolt(g, x, 124.5 - (x - 366) * .075, .0133, 4)
a, b = (497, 83), (335, 88); lathe(g, a, b, [(2, 11), (0, 12.5), (0, 14.5), (2, 16), (12, 16), (14, 15), (16, 16), (30, 16), (33, 13.6), (36, 12.6), (119, 13), (121, 15), (124, 15), (125, 14), (134, 14.5), (138, 18.6), (141, 20), (159, 20), (162, 18.6), (162, 16.4), (152, 15.4)], 'gun_grey', n=40)
lathe(g, a, b, [(137, 19), (139, 20.8), (158, 20.8), (161, 19.6), (163.5, 19.6), (163.5, 16.2), (155, 15.6)], 'gun_black', n=40); glass(g, a, b, 15.8, 158, 4, 'gun_glass'); lathe(g, a, b, [(5, 11.4), (3, 11.4)], 'gun_glass', n=32); lathe(g, a, b, fins(3, 15, 5, 15.6, 16.8, .5), 'gun_black', n=40)
for t in (36, 131): lathe(g, a, b, [(t - 7, 12), (t - 7, 15.4), (t - 6, 16.4), (t + 6, 16.4), (t + 7, 15.4), (t + 7, 12)], 'gun_grey', n=40)
lathe(g, (418, 84), (417, 64), [(0, 6), (12, 6), (13, 8.4), (18, 8.4), (19.5, 7.4), (19.5, .1)], 'gun_plate', teeth=12, deep=.8); turn(g, 418, 85.5, [(.012, 5.5), (.0185, 5.5), (.019, 7), (.0225, 7), (.0232, 6), (.0232, .1)], 'gun_plate', (1, -1), teeth=12, deep=.7); made.append(g)

g = Loaded('g11e', 391, .9, (470, 252), True, -2.47); X, Y, PP, R = g11(g, .843, 99, 36); z = .0278
# the barrel shroud
a, b = (150, 214.5), (10, 223); o = lathe(g, a, b, [(28, 6), (33, 20), (34, 22.4), (36, 23.4), (41, 23.4), (43, 22), (43, 19.4), (100, 19), (104, 20.6), (126, 21.4), (136, 21.4), (140, 19.4), (140, 13), (137, 11), (110, 10.4)], 'gun_black', n=40); cut(g, o, [g.trough()]); bore(g, a, b, 111, 10.8); lathe(g, a, b, [(118, 21), (119, 22.4), (124, 22.2), (125, 21)], 'gun_grey', n=40); lathe(g, a, b, [(139, 18.5), (141.4, 17.5), (141.4, 13.4), (139, 12.6)], 'gun_steel', n=40)
for q in range(6): claw(g, a, b, 48, 94, 18, 20.2, q * TAU / 6 + .25, q * TAU / 6 + .75, 'gun_plate', .0006)
# the scope
a, b = (536, 96), (341, 111); up = lambda t, h=0: (536 - .997 * t - .0767 * h, 96 + .0767 * t - .997 * h)
lathe(g, a, b, [(6, 11), (0, 13), (-1, 15.4), (3, 17), (16, 16), (24, 14.6), (30, 13), (34, 12), (78, 12), (79, 16), (81, 17), (98, 17), (100, 16), (101, 12), (128, 12), (136, 13.4), (142, 18), (146, 19.6), (190, 20.4), (194, 19.4), (194, 16.6), (184, 15.6)], 'gun_grey', n=40); glass(g, a, b, 16, 191, 5, 'gun_glow'); lathe(g, a, b, [(8, 11.6), (5, 11.6)], 'gun_glass', n=32); lathe(g, a, b, [(-3, 13.6), (-4, 16.4), (0, 18), (8, 17.8), (14, 17), (14, 14)], 'gun_rubber', n=40); lathe(g, a, b, fins(16, 28, 5, 13, 16.4, .5), 'gun_black', n=40)
lathe(g, a, b, [(176, 19.8), (177, 21.4), (184, 21.6), (185, 20)], 'gun_plate', n=40); lathe(g, up(90, 8), up(90, 40), [(0, 9), (11, 9), (12, 7), (14, 7), (15, 9), (21, 9), (22.5, 7.8), (22.5, .1)], 'gun_steel', teeth=12, deep=.8); turn(g, *up(90), [(.018, 8), (.028, 8), (.0285, 9), (.033, 9), (.034, 7.8), (.034, .1)], 'gun_steel', teeth=12, deep=.8)
for t, x in ((128, 408), (52, 484)):
    lathe(g, a, b, [(t - 7, 12), (t - 7, 16.6), (t - 5.5, 18), (t + 5.5, 18), (t + 7, 16.6), (t + 7, 12)], 'gun_black', n=40); y = up(t)[1]; soft(g.slab(fil([(x - 8, y + 6), (x + 8, y + 5), (x + 9, 142), (x - 9, 143)], 1), -.0095, .0095, 'gun_grey', .002), 4); soft(g.slab(box(x - 12, 131 - (x - 408) * .06, x + 12, 143 - (x - 408) * .06, 3, -1), -.0135, .0135, 'gun_black', .0018), 3); bolt(g, x, 137 - (x - 408) * .06, .0133, 3.6); bolt(g, x, y + 16, .0094, 3)
# electronics: selector, dial, lamp column
both(g, slot((436, 162.5), (477, 159.5), 25, 8), z - .001, z + .0022, 'gun_plate', .0012); both(g, slot((437, 162.4), (476, 159.6), 17, 8), z + .001, z + .0026, 'gun_dark', .0005); turn(g, 443, 162, [(z, 9), (z + .006, 9), (z + .0068, 8), (z + .0068, .1)], 'gun_steel', teeth=12, deep=.9); turn(g, 473, 159.8, [(z, 7.6), (z + .0034, 7.6), (z + .0042, 6.6), (z + .0042, 4.6), (z + .0032, 4.6)], 'gun_grey', n=28); both(g, slot((443, 162), (447, 156), 2.4, 3), z + .0066, z + .0074, 'gun_white', .0001)
turn(g, 460, 210, [(z - .001, 12.5), (z + .0014, 12.5), (z + .002, 11.6), (z + .002, .1)], 'gun_plate', n=36); turn(g, 460, 210, [(z, 8.6), (z + .0055, 8.2), (z + .0064, 7.2), (z + .0064, .1)], 'gun_black', teeth=14, deep=.8); both(g, slot((460, 210), (464, 204), 2, 3), z + .0062, z + .007, 'gun_white', .0001)
for i in range(7): q = math.radians(-210 + i * 40); both(g, slot((460 + 14.6 * math.cos(q), 210 + 14.6 * math.sin(q)), (460 + 17.4 * math.cos(q), 210 + 17.4 * math.sin(q)), 1.5, 2), z - .0005, z + .0004, 'gun_dark', 0)
both(g, box(493, 149, 523, 230, 5, -2), z - .001, z + .0026, 'gun_grey', .0014); both(g, box(499, 154, 517, 224, 4, -1), z + .002, z + .0032, 'gun_dark', .0005)
for i in range(5): lamp(g, 508, 163 + i * 13, z + .003, 4.4, ('gun_lamp', 'gun_lamp', 'gun_amber', 'gun_amber', 'gun_glow')[i])
g.text('AMMO', (430, 187), 7, z, 'gun_dark', .0003, 4); g.text('G11E', (438, 236.5), 7.5, z, 'gun_plate', .0003, 4)
# the battery box under the stock
soft(g.slab(fil([(514, 232), (600, 222), (601, 252), (594, 256), (548, 261), (518, 262), (514, 254)], [2, 2, 5, 5, 5, 6, 5]), -.0165, .0165, 'gun_black', .003), 4); both(g, box(560, 232, 595, 252, 3, -2), .0155, .0184, 'gun_plate', .0008); lamp(g, 566, 246, .018, 3.4, 'gun_lamp'); lamp(g, 577, 245, .018, 3.4, 'gun_glow'); both(g, slot((563, 238), (590, 236), 3, 3), .018, .019, 'gun_dark', .0002)
for i in range(4): both(g, slot((522 + i * 9, 239 - i), (522.6 + i * 9, 254 - i), 4, 4), .016, .0178, 'gun_plate', .0007)
soft(g.slab(box(530, 228, 590, 238, 2, -4), -.0125, .0125, 'gun_plate', .001), 3); pipe(g, [(552, 256, .010), (540, 268, .011), (516, 262, .012), (506, 246, .011), (510, 234, .008)], 2.6, 'gun_rubber', 12); made.append(g)

# HN Needler Pistol: a boxy body, a fat short barrel over a gas tube and a counter block on top.
g = Loaded('needler_pistol', 388, .24, (492, 280), True); M = g.m; z = .0222
body = soft(g.slab(fil([(284, 104), (294, 88), (352, 77), (440, 68), (470, 86), (486, 102), (491, 132), (500, 166), (510, 200), (511, 228), (500, 240), (440, 250), (352, 264), (322, 275), (298, 266), (284, 236), (276, 160)], [8, 8, 8, 8, 8, 10, 10, 6, 10, 10, 8, 8, 6, 8, 10, 10, 10]), -z, z, 'gun_grey', .0045), 5)
cut(g, body, [g.slab(slot((320, 144.5 + i * 13.4), (424, 126.5 + i * 13.4), 7), f * .0175, f * .04, 'gun_dark', 0) for i in range(4) for f in (1, -1)] + [g.slab(fil([(344, 218), (434, 201), (438, 222), (346, 244)], 3), a, b, 'gun_dark', 0) for a, b in ((-.0140, .04), (-.0165, -.04))] + [g.slab(q, f * .0212, f * .04, 'gun_dark', 0) for q in ([(296, 189), (438, 166), (438, 168.4), (296, 191.4)], [(450, 164), (498, 157), (498, 160), (450, 167)], [(446, 104), (448.4, 104), (452, 232), (449.6, 232)]) for f in (1, -1)])
# the needles come in a pack that goes in from the left, by the lip under its window; the right side has only a grille of the same look
for i in range(5): g.slab(slot((352 + i * 17.5, 238 - i * 3.6), (350 + i * 17.5, 216 - i * 3.4), 4.6), -.0152, -.0186 + (i % 2) * .0004, 'gun_steel', .0006)
g.slab(fil([(352, 248), (446, 229), (455, 224), (456, 232), (446, 240), (354, 256)], 2), -z + .001, -z - .0032, 'gun_steel', .0008)
with g.piece('needles'):
    g.slab([(348, 222), (433, 205.5), (435, 217), (349.5, 237.5)], -.0122, .0160, 'gun_dark', .0004); g.slab([(346.6, 236.8), (436, 215.6), (436.8, 221), (347.6, 242.4)], -.0132, .0228, 'gun_plate', .0007); g.slab([(346, 219.6), (348.4, 219.2), (349.6, 240), (347.4, 240.6)], -.0132, .0168, 'gun_plate', .0004); g.slab([(431.4, 203.6), (433.4, 203.2), (436.6, 219), (434.4, 219.6)], -.0132, .0168, 'gun_plate', .0004); g.slab([(347, 226), (434, 208.4), (436, 219), (347.6, 240)], -.0133, -.0118, 'gun_plate', .0004)
    for i in range(5):
        g.slab(slot((351.7 + i * 17.5, 235 - i * 3.6), (350.6 + i * 17.5, 223 - i * 3.4), 4.6), .014, .0186 - (i % 2) * .0004, 'gun_steel', .0006); g.slab(slot((351 + i * 17.5, 224 - i * 3.5), (350.6 + i * 17.5, 218 - i * 3.5), 5.4, 3), .0165, .0191, 'gun_brass', .0004)
        for k in range(4): lathe(g, (355 + i * 16.6, 224 - i * 3.3), (354.4 + i * 16.6, 217.4 - i * 3.3), [(0, 3.6), (5, 3.6), (5.6, 3), (5.6, 1.5), (4, 1.4)], 'gun_brass', -.009 + k * .0068, 14)
    soft(g.slab(fil([(351, 239.6), (437, 219.6), (455, 224), (456, 232), (446, 240), (354, 256)], 2), z + .0001, z + .0032, 'gun_steel', .0008), 2); [g.slab(slot((366 + i * 9, 247.6 - i * 2), (366.6 + i * 9, 241 - i * 2), 2.4, 3), z + .003, z + .0042, 'gun_dark', .0003) for i in range(8)]
both(g, fil([(338, 212), (436, 194), (443, 197), (443, 201), (436, 199), (340, 218)], 1), z - .001, z + .0016, 'gun_plate', .0005)
# the bright front frame, the rear housing, the studs along the top
both(g, fil([(284, 104), (296, 90), (306, 92), (303, 128), (308, 170), (304, 206), (314, 240), (332, 262), (322, 273), (299, 264), (286, 236), (278, 160)], [6, 6, 5, 10, 10, 10, 10, 5, 5, 8, 10, 10]), z - .0015, z + .0026, 'gun_steel', .0014); both(g, fil([(456, 174), (500, 167), (508, 201), (508, 214), (460, 222)], 4), z - .001, z + .0018, 'gun_plate', .0008)
for i in range(5): both(g, slot((465 + i * 8.6, 181 - i * 1.3), (469 + i * 8.6, 213 - i * 1.3), 3.4, 3), z + .001, z + .0024, 'gun_dark', .0003)
for i in range(8): both(g, box(316 + i * 14.4, 97 - i * 1.9, 325 + i * 14.4, 105 - i * 1.9, 2, -1), z - .001, z + .0018, 'gun_plate', .0006)
both(g, [(312, 112), (430, 94), (430, 97), (312, 115)], z - .001, z + .0009, 'gun_steel', .0003)
soft(g.slab(fil([(418, 74), (424, 64), (448, 61), (464, 72), (484, 96), (482, 106), (430, 112)], [3, 5, 6, 6, 6, 4, 4]), -.0165, .0165, 'gun_plate', .003), 4); both(g, fil([(432, 74), (446, 67), (458, 74), (474, 95), (436, 101)], 4), .0155, .0186, 'gun_steel', .001); pipe(g, [(446, 70, -.0205), (446, 70, 0), (446, 70, .0205)], 5.5, 'gun_steel', 20, 1); turn(g, 446, 70, [(.019, 7), (.0222, 7), (.023, 6), (.023, .1)], 'gun_steel', teeth=10, deep=.9)
for x, y in ((322, 122), (440, 120), (492, 146), (338, 250), (498, 232), (468, 238)): bolt(g, x, y, z - .0002, 4.4)
# the dark collar and the barrel
soft(g.slab(fil([(240, 150), (252, 108), (290, 98), (300, 130), (300, 282), (270, 284), (262, 262), (262, 214)], [8, 10, 6, 4, 6, 8, 6, 8]), -.0178, .0178, 'gun_black', .004), 5); both(g, fil([(254, 120), (276, 112), (276, 146), (252, 152)], 4), .017, .0195, 'gun_plate', .0008); [both(g, slot((257 + i * 7, 122 - i * 2), (256 + i * 7, 145 - i), 3, 3), .019, .0201, 'gun_dark', .0002) for i in range(3)]; bolt(g, 274, 272, .0176, 4)
a, b = (276, 191), (84, 211); lathe(g, a, b, [(0, 42), (18, 42), (20, 40), (24, 40), (26, 43), (32, 43), (34, 40)] + fins(36, 60, 4, 38.4, 41.6, .62) + [(62, 40), (100, 38.6), (118, 38.4), (120, 40.4), (128, 40.4), (130, 38), (150, 38)], 'gun_steel', n=44)
lathe(g, a, b, [(146, 36), (147, 40), (150, 42), (156, 42), (158, 40.4), (160, 40.4), (162, 42), (180, 42), (188, 40), (193, 35), (193, 28), (190, 26), (170, 25)], 'gun_black', n=44); bore(g, a, b, 171, 25.6); lathe(g, a, b, [(165, 20), (186, 20), (187.5, 18.5), (187.5, 11), (185, 9.5), (172, 9.5)], 'gun_steel', n=36)
for i in range(6): q = i * TAU / 6 + .5; c, d = (276 - .9946 * 165 + 0, 191 + .1036 * 165), (0, 0); up = 14.6 * math.cos(q); lathe(g, (c[0] - .1036 * up, c[1] - .9946 * up), (c[0] - .1036 * up - 9.946, c[1] - .9946 * up + 1.036), [(0, 2), (22.6, 2), (22.6, 1.1), (18, 1.1)], 'gun_brass', math.sin(q) * 14.6 * M, 10)
for i in range(10): claw(g, a, b, 164, 178, 41, 43.2, i * TAU / 10, i * TAU / 10 + .34, 'gun_plate', .0005, 3)
soft(g.slab(fil([(158, 170), (163, 153), (175, 151), (182, 170)], 2), -.0024, .0024, 'gun_black', .0008), 3)
# the gas tube under it
a, b = (284, 249), (185, 256); lathe(g, a, b, [(0, 17), (30, 17), (32, 14.6), (72, 14.6), (74, 17), (78, 17.4), (94, 17.4), (98, 15.4), (98, 9), (94, 8)], 'gun_steel', n=40); lathe(g, a, b, [(73, 15), (75, 18.4), (95, 18.4), (99, 16.4), (99.6, 14), (99.6, 9.4), (92, 8.6)], 'gun_black', teeth=12, deep=.8); bore(g, a, b, 93, 9); lathe(g, a, b, fins(8, 30, 4, 16, 18.4, .5), 'gun_black', n=40)
# the counter block
soft(g.slab(fil([(268, 24), (354, 13), (368, 74), (282, 86)], 4), -.0148, .0148, 'gun_plate', .0025), 4)
soft(g.slab(fil([(258, 23), (274, 17), (281, 45), (294, 88), (280, 94), (268, 78)], [4, 4, 4, 4, 6, 6]), -.0172, .0172, 'gun_black', .0022), 4); soft(g.slab(fil([(346, 13), (360, 10), (374, 74), (360, 78)], 3), -.0172, .0172, 'gun_black', .0022), 4); soft(g.slab(fil([(288, 74), (366, 63), (370, 80), (400, 78), (402, 86), (290, 100)], 3), -.0125, .0125, 'gun_black', .002), 3)
both(g, fil([(284, 28), (344, 20.4), (354, 63), (296, 71)], 3), .0138, .0164, 'gun_grey', .0008); both(g, fil([(290, 32), (340, 25.6), (345, 46), (296, 53)], 2), .0158, .0168, 'gun_dark', .0003); g.text('24', (302, 49), 14, .0168, 'gun_glow', .0002, 7); [rivet(g, 304 + i * 13, 60.6 - i * 1.7, .0163, 3.2, m) for i, m in enumerate(('gun_lamp', 'gun_amber', 'gun_glow', 'gun_steel'))]
for x, y in ((270, 32), (284, 82), (362, 66)): bolt(g, x, y, .017, 3)
for i in range(4): g.slab(slot((306 + i * 12, 16 - i * 1.5), (308 + i * 12, 24 - i * 1.5), 3, 3), -.010, .010, 'gun_dark', 0)
# trigger, guard, grip
strap(g, [(352, 256), (354, 280), (362, 302), (378, 317), (398, 322), (416, 315), (428, 299), (434, 278), (434, 246)], 6, -.0052, .0052, 'gun_black', .001); 
with g.piece('trigger'): strap(g, [(396, 241), (400, 250), (405, 264), (404, 280), (397, 302)], 6.5, -.0036, .0036, 'gun_steel', .001)
soft(g.slab(fil([(424, 240), (506, 228), (512, 244), (470, 300), (456, 302), (446, 290), (426, 262)], [3, 6, 8, 6, 6, 8, 8]), -.0128, .0128, 'gun_black', .003), 4); rivet(g, 436, 256, .0126, 4)
loft(g, [((440, 252), (512, 234), .0132), ((452, 276), (522, 256), .0138), ((464, 298), (538, 280), .0148), ((472, 316), (549, 304), .0155), ((478, 334), (554, 328), .0158), ((480, 352), (550, 350), .0155), ((482, 370), (536, 370), .0145)], 'gun_wood_pale', 2.5, 40, 5, (0, 14))
loft(g, [((447, 268), (470, 262), .0118), ((461, 296), (484, 290), .013), ((468.5, 316), (490, 312), .0136), ((474, 334), (494, 332), .0138), ((476.5, 352), (496, 350), .0134), ((479, 370), (498, 370), .0125)], 'gun_rubber', 2.6, 28, 5, (0, 8))
turn(g, 518, 318, [(.0145, 11), (.0166, 11), (.0172, 10), (.0172, 8), (.0165, 8)], 'gun_steel', n=32); turn(g, 518, 318, [(.0145, 7.6), (.0172, 7), (.0178, 3.6), (.018, .1)], 'gun_brass', n=24); slotted(g, 492, 264, .0133, 5); slotted(g, 516, 362, .0142, 5); g.text('HN-7', (455, 126), 7, z, 'gun_dark', .0003, 8)
g.handling = dict(feed=dict(kind='magazine', piece='needles', way=(0, 0, 90), grab=(400, 236, 26), pull=True), trigger=dict(pivot=(398, 247), turn=14)); made.append(g)

# Shiv: a ground down rod in a broom handle, bound on with a rag and string.
g = Gun('shiv', 383, .24, (450, 95), True, -37, True); M = g.m; a, b = (557, 31), (363, 171); L = math.dist(a, b)
lathe(g, a, b, [(32 - 32 * math.cos(i * math.pi / 16), max(1, 31.6 * math.sin(i * math.pi / 16))) for i in range(9)] + [(33, 31.6), (60, 32), (150, 31.4), (L, 30.5)], 'gun_wood', n=48, wave=lambda q: 1 + .012 * math.sin(5 * q + 1) + .008 * math.sin(11 * q))
u = lambda t, h=0: (a[0] + (b[0] - a[0]) * t / L - (b[1] - a[1]) / L * h, a[1] + (b[1] - a[1]) * t / L + (b[0] - a[0]) / L * h)
for q, t0, t1 in ((.5, 60, 150), (1.7, 40, 120), (2.6, 90, 190), (4.0, 50, 170), (5.2, 70, 140)): p = [(*u(t0 + (t1 - t0) * i / 4, 31.6 * math.cos(q + .05 * math.sin(i * 2))), 31.6 * M * math.sin(q + .05 * math.sin(i * 2))) for i in range(5)]; pipe(g, p, [.05, .9, 1.1, .8, .05], 'gun_dark', 6, 4) # cracks in the grain
# five carved tally marks
for i in range(5):
    q = [(*u(34 + i * 5.5 + (6 if i == 4 else 0) * 0, 31.7 * math.cos(w)), 31.7 * M * math.sin(w)) for w in (1.25, 1.5, 1.75)]; pipe(g, q, 1, 'gun_wood_dark', 6, 3); pipe(g, [(x, y, -z) for x, y, z in q], 1, 'gun_wood_dark', 6, 3)
# the rag
c, d = (372, 164), (250, 259); prof = [(0, 31), (.12, 37), (.3, 38), (.5, 36), (.66, 29), (.8, 21), (.92, 13), (1, 8)]
def rad(t):
    for (p, r), (q, s) in zip(prof, prof[1:]):
        if p <= t <= q: return r + (s - r) * (t - p) / (q - p)
    return prof[-1][1]
W = math.dist(c, d); lathe(g, c, d, [(t * W, rad(t) - 3) for t in [i / 24 for i in range(25)]], 'gun_tape', n=40, wave=lambda q: 1 + .02 * math.sin(3 * q))
helix(g, (381, 156.8), d, lambda t: rad(max(0, t * 1.07 - .07)) - 1.5 + 1.1 * math.sin(t * 31) + .6 * math.sin(t * 53 + 1), 6.2, 25, 1.9, 'gun_tape', 1, .4, n=32, tilt=1.6); helix(g, (360, 173.4), (276, 238.8), lambda t: rad(.07 + t * .68) + 1.6 + .8 * math.sin(t * 23), 2.3, 19, 1.7, 'gun_tape', -1, 2.1, n=36, tilt=1.8)
# string round it, a knot and loose ends
for t0, t1, k in ((.14, .24, 3.2), (.52, .62, 3.2), (.84, .97, 4.2)): e, f = [(c[0] + (d[0] - c[0]) * t, c[1] + (d[1] - c[1]) * t) for t in (t0, t1)]; N = int(k * 16); A_, B_ = g.at(*e), g.at(*f); D = (B_ - A_).normalized(); side = Vector((0, 1, 0)); up = D.cross(side).normalized(); pts = []; [pts.append(A_ + (B_ - A_) * (i / N) + (up * math.cos(i / 16 * TAU) + side * math.sin(i / 16 * TAU)) * (rad(t0 + (t1 - t0) * i / N) + 2.6) * M) for i in range(N + 1)]; r_ = 1.5 * M; ls = [[p + ((p - (A_ + (B_ - A_) * (i / N))).normalized() * math.cos(w * TAU / 6) + D * math.sin(w * TAU / 6)) * r_ for w in range(6)] for i, p in enumerate(pts)]; rows(g, ls, 'gun_leather', 0)
kn = (290, 226); [g.ball((kn[0] + x, kn[1] + y), r, 'gun_leather', zz) for x, y, r, zz in ((0, 0, 3.6, .0142), (-4, 3, 3, .0138), (3, -3, 2.8, .0142))]; pipe(g, [(290, 226, .014), (296, 238, .0165), (293, 252, .015), (299, 264, .0135)], [1.6, 1.5, 1.4, 1.2], 'gun_leather', 8); pipe(g, [(288, 226, .014), (281, 240, .017), (284, 252, .0165)], [1.6, 1.4, 1.1], 'gun_leather', 8)
strapend = [(262, 236, .008), (258, 250, .012), (264, 262, .011), (260, 274, .009)]; pipe(g, strapend, [7, 7.6, 6.4, 3], 'gun_tape', 14, 5, .22)
# the rod: round where it is held, ground to four flats and a needle point
c, d = (262, 249), (66, 387); L = math.dist(c, d); lathe(g, c, d, [(0, 5.6), (62, 5.4), (66, 5)], 'gun_steel', n=20)
o = lathe(g, c, d, [(60, 5.8), (110, 4.8), (170, 3.2), (215, 1.7), (L, .15)], 'gun_bright', n=4, split=.3)
for t in (20, 27, 34, 41): lathe(g, c, d, [(t, 5.2), (t + 1, 6.1), (t + 2.4, 6.1), (t + 3.4, 5.2)], 'gun_rust', n=20)
made.append(g)

# Pancor Jackhammer: the drum sits behind the grip, a long slant cut barrel shroud in front.
g = Loaded('jackhammer', 354, .79, (455, 262), True, -.5); M = g.m
# shroud: steel above, blackened below, hollow at the slanted mouth
o = loft(g, [((340, 169), (340, 214), .0185), ((200, 170), (200, 214), .0185), ((80, 171.4), (84, 214), .0185), ((44, 172), (58, 214), .0185), ((14, 172), (46, 214), .0178), ((11.5, 172.6), (45, 213.4), .0168), ((14.5, 175), (45, 211), .0142), ((60, 175), (90, 211), .0142)], 'gun_steel', 3, 44, 1); cut(g, o, [g.slab([(38 + i * 22, 166), (47 + i * 22, 166), (62 + i * 22, 189), (53 + i * 22, 189)], -.03, .03, 'gun_dark', 0) for i in range(4)] + [g.slab(slot((140 + i * 20, 184), (150 + i * 20, 184), 5), f * .0165, f * .03, 'gun_dark', 0) for i in range(7) for f in (1, -1)])
loft(g, [((330, 200), (330, 228), .0172), ((230, 200), (230, 229), .0172), ((90, 201), (90, 229.5), .0172), ((40, 201), (59, 229.5), .0168), ((37, 202), (57, 228.6), .0156), ((40, 205), (57, 226), .0125), ((80, 205), (90, 226), .0125)], 'gun_black', 3, 44, 1)
a, b = (140, 190), (20, 190); lathe(g, a, b, [(0, 11.5), (104, 11.5), (106, 12.6), (115, 12.6), (117, 11.6), (117, 8.6), (80, 8.2)], 'gun_grey', n=36); bore(g, a, b, 81, 8.6); a, b = (140, 216), (30, 216); lathe(g, a, b, [(0, 6), (78, 6), (79, 5), (79, 3.4), (60, 3)], 'gun_steel', n=24); bore(g, a, b, 61, 3.4)
both(g, [(56, 200), (330, 200), (330, 204), (60, 204)], .0165, .0186, 'gun_dark', .0004); [both(g, box(x, 171, x + 8, 226, 2, 0), .0165, .0202, 'gun_grey', .001) for x in (106, 312)]; soft(g.slab(fil([(158, 169), (330, 164), (330, 174), (158, 174)], 2), -.0042, .0042, 'gun_black', .0009), 3)
soft(g.slab(fil([(96, 170), (100, 157), (106, 156), (112, 170), (112, 176), (96, 176)], 2), -.0026, .0026, 'gun_black', .0008), 3); [rivet(g, x, y, .0183, 3) for x, y in ((92, 206), (128, 222), (300, 222), (200, 222))]
# the wooden fore-end with slanted finger cuts
wood = loft(g, [((236, 210), (240, 230), .0195), ((254, 203), (256, 234), .0225), ((300, 197), (300, 233), .0235), ((360, 192), (360, 228), .024), ((430, 187), (430, 223), .024), ((500, 183), (498, 216.6), .0235), ((512, 182.2), (510, 213.4), .0231), ((517.4, 182), (516, 211.6), .0228)], 'gun_wood', 3, 32, 4, (5, 1))
cut(g, wood, [g.slab([(254 + i * 13, 204), (259 + i * 13, 204), (269 + i * 13, 231), (264 + i * 13, 231)], f * .0205, f * .035, 'gun_wood_dark', 0) for i in range(6) for f in (1, -1)]); [slotted(g, x, y, .0236, 4.6, 'gun_steel', q) for x, y, q in ((350, 210, .3), (470, 203, 1.1))]; both(g, slot((372, 222), (506, 210.2), 2, 2), .0205, .0232, 'gun_wood_dark', 0)
# receiver, its rails, the carrying handle that holds the sights
rec = soft(g.slab(fil([(322, 167), (346, 160), (546, 152), (620, 144), (628, 147), (627, 158), (612, 166.8), (519, 168.2), (519, 183), (330, 194)], [3, 5, 3, 4, 4, 4, 4, 1, 2, 3]), -.0162, .0162, 'gun_olive', .0025), 4); soft(g.slab(fil([(606, 146), (625, 145), (624, 165.4), (608, 167)], 3), -.0145, .0145, 'gun_black', .002), 3); g.slab(box(556, 160, 584, 168, 1), -.0058, .0058, 'gun_steel', .0008)
cut(g, rec, [g.slab([(396, 168.6), (494, 164.8), (494, 177.4), (396, 181.2)], .0035, .0147, 'gun_dark', 0), g.slab(slot((409, 173.8), (446, 172.4), 8.4), .0136, .03, 'gun_dark', 0)])
with g.piece('bolt'): g.slab([(400, 169.6), (455, 167.6), (455, 178), (400, 180)], .0045, .0141, 'gun_steel', .0006); pipe(g, [(409, 173.8, .012), (409, 173.8, .027)], 3.4, 'gun_steel', 16, 1); turn(g, 409, 173.8, [(.0235, 5), (.0325, 5.6), (.0336, 4.6), (.0338, .1)], 'gun_black', (1,), teeth=10, deep=.6)
hand = soft(g.slab(fil([(322, 166), (344, 126), (366, 88), (376, 85.5), (402, 86), (484, 93), (540, 102), (547, 112), (550, 140), (550, 164)], [3, 10, 8, 4, 4, 6, 8, 8, 4, 2]), -.0128, .0128, 'gun_olive', .0028, [fil([(386, 107), (440, 109), (440, 139), (384, 138)], 5), fil([(472, 112), (516, 115), (520, 139), (472, 139)], 5), fil([(352, 134), (367, 104), (373, 104), (362, 136), (344, 150)], 3)]), 4)
cut(g, hand, [g.slab(box(x0, 151, x1, 161, 2), f * .0095, f * .03, 'gun_dark', 0) for x0, x1 in ((390, 412), (430, 453), (484, 527)) for f in (1, -1)])
both(g, fil([(372, 92), (400, 92), (482, 99), (538, 108), (538, 112), (482, 103.4), (400, 96.4), (372, 97)], 1), .012, .0142, 'gun_grey', .0005); both(g, fil([(366, 142), (546, 144), (546, 148), (364, 147)], 1), .012, .0142, 'gun_grey', .0005); both(g, fil([(336, 160), (374, 98), (378, 98), (344, 162)], 1), .012, .0144, 'gun_grey', .0006)
for x in (446, 462): soft(g.slab(box(x - 4, 106, x + 4, 142, 2), -.0095, .0095, 'gun_grey', .0014), 3)
lathe(g, (432, 124), (482, 124), [(0, 7), (2, 9), (48, 9), (50, 7), (50, 4.6), (46, 4.4)], 'gun_black', n=28); lathe(g, (432, 124), (482, 124), [(1.4, 6.6), (-.4, 5), (-1, .1)], 'gun_glass', n=24); pipe(g, [(456, 124, -.0175), (456, 124, .0175)], 4.4, 'gun_steel', 18, 1); turn(g, 456, 124, [(.0125, 6.6), (.0172, 6.6), (.018, 5.6), (.018, .1)], 'gun_steel', teeth=10, deep=.7)
soft(g.slab(fil([(510, 118), (521, 119), (523, 141), (512, 141)], 2), -.0058, .0058, 'gun_dark', .0009), 3); soft(g.slab(fil([(380, 88), (384, 76), (390, 76), (396, 88)], 2), -.0026, .0026, 'gun_black', .0008), 3); [soft(g.slab(fil([(518, 98), (522, 88), (532, 89), (536, 102)], 2), f * .003, f * .0075, 'gun_black', .0008), 3) for f in (1, -1)]
for i in range(9): g.slab(slot((404 + i * 11, 86 + i * 1.0), (406 + i * 11, 92 + i * 1.0), 3, 3), -.0085, .0085, 'gun_dark', 0)
for x, y in ((336, 176), (374, 172), (508, 168), (604, 156)): bolt(g, x, y, .0161, 4)
for x, y in ((354, 146), (420, 144.8), (540, 132)): bolt(g, x, y, .0127, 3.4)
g.slab(box(398, 168, 440, 180, 3, -1.4), -.0152, -.0172, 'gun_dark', .0005); g.text('MK3-A1', (548, 160), 9, .0162, 'gun_white', .0002, 5)
# the drum: ten chambers in a blue steel cylinder, black end caps
a, b = (516, 219), (624, 216); wave = lambda q: 1 - .05 * abs(math.sin(5 * q)) ** .7
with g.piece('drum'):
    lathe(g, a, b, [(4.4, 9), (4.6, 43), (6.6, 47.6), (12, 50.5), (40, 50.5), (43, 48), (43, 40)], 'gun_black', n=44); lathe(g, a, b, [(40, 44), (43, 47.5), (50, 48.5), (64, 49.6), (66, 47.4), (71, 47.4), (73, 49.8), (92, 49), (99, 46), (103, 40), (104, 30), (104, .1)], 'gun_drum', n=80, wave=wave)
    lathe(g, a, b, [(100, 24), (106, 24), (108, 21), (108, 12), (105, 11)], 'gun_black', n=32); lathe(g, a, b, [(100, 9), (110, 9), (111.5, 7), (111.5, .1)], 'gun_steel', teeth=8, deep=1.4)
    for i in range(10): q = (i + .5) * TAU / 10; up = 36 * math.cos(q); lathe(g, (616, 216.4 - up), (626, 216.2 - up), [(0, 8), (5, 8), (6, 7), (6, 5), (5, 4.8)], 'gun_brass', math.sin(q) * 36 * M, 18); up = 47.5 * math.cos(i * TAU / 10); lathe(g, (524, 218.8 - up), (532, 218.6 - up), [(0, 2.4), (1, 3.4), (8, 3.4)], 'gun_steel', math.sin(i * TAU / 10) * 47.5 * M, 12)
    for i in range(10): q = (i + .5) * TAU / 10; up = 34 * math.cos(q); lathe(g, (526, 218.7 - up), (520, 218.9 - up), [(0, 8.6), (5.6, 8.6), (6.2, 7.8), (6.2, 7), (3, 6.8)], 'gun_steel', math.sin(q) * 34 * M, 18); bore(g, (526, 218.7 - up), (520, 218.9 - up), 5.75, 7.1, math.sin(q) * 34 * M)
    lathe(g, (530, 218.6), (520, 218.9), [(0, 14), (9.8, 14), (10.4, 13), (10.4, 7), (5, 6.6)], 'gun_steel', n=32); bore(g, (530, 218.6), (520, 218.9), 9.95, 7.1)
# what it turns against: the breech, and a stud in the middle
lathe(g, (500, 184.4), (520, 183.8), [(0, 10), (18, 10), (19.4, 9), (19.4, 7.2), (12, 7)], 'gun_steel', n=28); bore(g, (500, 184.4), (520, 183.8), 19.2, 7.3); lathe(g, (512, 219.1), (522, 218.8), [(0, 5.6), (8, 5.6), (10.4, 3)], 'gun_steel', n=20)
# the lower frame, trigger, guard, grip and the brace behind it
soft(g.slab(fil([(402, 220), (512, 206.8), (519, 210), (519, 238), (512, 250), (440, 250), (418, 240)], [4, 3, 3, 6, 6, 8, 10]), -.0148, .0148, 'gun_olive', .003), 4); both(g, fil([(424, 226), (506, 217), (504, 232), (436, 238)], 4), .0138, .016, 'gun_grey', .0008); [bolt(g, x, y, .0159, 3.6) for x, y in ((436, 231), (496, 225))]
turn(g, 466, 228, [(.015, 6), (.018, 6), (.0186, 5), (.0186, .1)], 'gun_steel', n=24); both(g, slot((466, 228), (480, 225), 4, 3), .0178, .0198, 'gun_steel', .0005); rivet(g, 484, 233, .0158, 1.8, 'gun_lamp')
strap(g, [(424, 236), (425, 250), (428, 262), (437, 268), (450, 268), (460, 264)], 6, -.0062, .0062, 'gun_olive', .001); 
with g.piece('trigger'): strap(g, [(444, 236), (441, 244), (437, 252), (437, 258), (441, 265)], 5, -.0036, .0036, 'gun_steel', .0009)
loft(g, [((444, 242), (490, 238), .0128), ((447, 256), (488, 254), .0135), ((451, 272), (487, 270), .0145), ((453, 288), (488, 286), .0152), ((455, 302), (490, 300), .0155)], 'gun_olive', 2.8, 32, 4, (0, 9))
for f in (1, -1): [g.slab(slot((456 + i * .9, 262 + i * 8), (482 + i * .5, 260 + i * 8), 3, 3), f * .0118, f * (.0145 + min(i, 3) * .0004), 'gun_dark', .0003) for i in range(6)]
soft(g.slab(fil([(456, 300), (491, 298), (491, 308), (458, 313)], 3), -.0155, .0155, 'gun_black', .002), 3); strap(g, [(510, 238), (514, 252), (514, 272), (511, 290), (504, 302), (484, 304)], 10, -.0085, .0085, 'gun_black', .0018); [rivet(g, x, y, .0083, 2.6) for x, y in ((513, 252), (512, 288))]
g.handling = dict(feed=dict(kind='magazine', piece='drum', way=(0, 105), grab=(576, 258)), work=dict(piece='bolt', way=(36, -1.35), grab=(409, 173.8, 32), springs=True, chambers=True, name='charging handle'), trigger=dict(pivot=(443, 241), turn=12))
made.append(g)

# Tommy Gun: the gangster's gun of 1921 with the big round magazine.
g = Loaded('tommy_gun', 283, .85, (195, 180)); M = g.m; cx, cy, rx, ry = 276, 222, 73, 82; el = lambda k, n=64: ring(cx, cy, rx * k, n, ry * k); room = lambda mat='gun_dark': g.slab(el(1.006), -.05, .05, mat, 0) # the drum goes in from the left, as on the real one, so nothing may stand beside it
rec = soft(g.slab(fil([(109, 108), (113, 106), (336, 107), (336, 138), (326, 142), (112, 142), (109, 138)], [2, 3, 3, 6, 6, 3, 3]), -.0185, .0185, 'gun_black', .0032), 4); cut(g, rec, [g.slab(box(236, 112, 280, 124, 3), a, b, 'gun_dark', 0) for a, b in ((.011, .04), (-.0158, -.04))] + [g.slab(slot((178, 104.5), (296, 104.5), 17, 4), -.0036, .0036, 'gun_dark', 0), g.slab(box(160, 111, 283, 126, 1), -.0135, .0135, 'gun_dark', 0), g.slab([(248, 127.4), (308, 127.4), (308, 150), (248, 150)], -.04, .0140, 'gun_dark', 0), room()] + [g.slab([(112, 128.6), (300, 128.6), (300, 130), (112, 130)], f * .0178, f * .04, 'gun_dark', 0) for f in (1, -1)])
g.slab(box(238, 114, 278, 122, 2), -.0150, -.0172, 'gun_steel', .0006)
with g.piece('bolt'): g.slab(box(196, 112, 281.6, 125, 1.4), -.013, .013, 'gun_steel', .0008); g.slab(box(262, 116.6, 281.8, 119.6, .6), .0125, .0134, 'gun_plate', .0002)
lathe(g, (292, 118.4), (282.4, 118.4), [(0, 6), (9, 6), (9.8, 5.4), (9.8, 4.4), (6, 4.2)], 'gun_steel', n=20); bore(g, (292, 118.4), (282.4, 118.4), 7, 4.4)
g.text('AUTO-ORDNANCE', (118, 118), 5.4, .0185, 'gun_white', .0002); g.text('MODEL 1921', (118, 126), 5, .0185, 'gun_white', .0002); g.text('No 283', (196, 137), 5, .0185, 'gun_white', .0002)
# rear sight, cocking knob in its slot
soft(g.slab(fil([(120, 108), (124, 98), (128, 91), (134, 90), (161, 90), (165, 98), (168, 108)], 3), -.0125, .0125, 'gun_black', .002), 4); [soft(g.slab(fil([(128, 96), (132, 85), (152, 85), (158, 96)], 3), f * .0085, f * .0125, 'gun_black', .001), 3) for f in (1, -1)]; soft(g.slab(fil([(140, 94), (142, 82), (148, 82), (150, 94)], 2), -.0062, .0062, 'gun_steel', .0008), 3); g.slab(ring(145, 86, 1.6, 12), -.0066, .0066, 'gun_dark', 0); turn(g, 156, 100, [(.012, 5), (.017, 5), (.0176, 4), (.0176, .1)], 'gun_steel', teeth=10, deep=.6)
with g.piece('bolt'): lathe(g, (206, 114), (206, 92), [(0, 2.5), (9, 2.5), (11, 9), (14, 10.5), (19, 10.5), (21.5, 8), (22, .1)], 'gun_steel', teeth=14, deep=.6)
both(g, box(303, 107, 319, 141, 2), .0175, .0212, 'gun_steel', .001); soft(g.slab(fil([(298, 104.4), (336, 104.4), (336, 110), (298, 110)], 1), -.012, .012, 'gun_black', .001), 3)
# selector, safety, pins
for x, q in ((150, .3), (180, -.5)): turn(g, x, 134, [(.0178, 5.4), (.0208, 5.4), (.0214, 4.4), (.0214, .1)], 'gun_steel', n=24); both(g, slot((x, 134), (x + 14 * math.cos(q), 134 + 14 * math.sin(q)), 4.4, 4), .0196, .0216, 'gun_steel', .0006); rivet(g, x + 14 * math.cos(q), 134 + 14 * math.sin(q), .0214, 2.6)
for x, y in ((118, 135), (222, 136), (290, 135), (328, 113), (328, 133)): slotted(g, x, y, .0184, 3.6, q=x * .7, sides=(1,) if x == 290 else (1, -1))
# barrel: finned at the back, compensator with cuts, blade sight
a, b = (326, 127), (630, 128.6); lathe(g, a, b, [(0, 17), (10, 17), (12, 15), (16, 15)] + fins(17, 110, 15, 12.4, 15.2, .62) + [(114, 11.8), (170, 11.4), (232, 11)], 'gun_black', n=36)
o = lathe(g, a, b, [(216, 11), (218, 14), (226, 14.6), (232, 17.4), (238, 18), (292, 17.6), (300, 16), (304, 13), (304, 8), (300, 7.4), (276, 7.4)], 'gun_steel', n=56); cut(g, o, [g.slab(box(x, 106, x + 6, 121, 1), -.013, .013, 'gun_dark', 0) for x in (586, 597, 608)]); bore(g, a, b, 277, 7.8); lathe(g, a, b, [(219, 14.4), (220, 15.6), (225, 15.6), (226, 14.6)], 'gun_plate', teeth=14, deep=.7)
soft(g.slab(fil([(556, 117), (560, 101), (566, 98), (574, 98), (578, 112), (584, 117)], 2), -.0034, .0034, 'gun_black', .001), 3); soft(g.slab(fil([(552, 108), (580, 108), (586, 114), (586, 118), (552, 118)], 3), -.0075, .0075, 'gun_black', .0014), 3)
# the fore-end iron and the wood
soft(g.slab(fil([(318, 138), (394, 139), (394, 146), (318, 148)], 2), -.0098, .0098, 'gun_black', .0012), 3)
wood = loft(g, [((324, 144), (396, 145), .0125), ((326, 153), (389, 153), .0148), ((325, 166), (377, 165), .0152), ((321, 178), (375, 178), .0156), ((317, 189), (370, 190), .016), ((314, 200), (371, 200), .0164), ((313, 211), (365, 212), .0166), ((315, 221), (367, 222), .0166), ((322, 232), (360, 234), .0162), ((332, 241), (363, 243), .015)], 'gun_wood', 2.5, 30, 3, (0, 7)); cut(g, wood, [room('gun_wood')])
soft(g.slab(fil([(170, 138), (244, 138), (244, 146), (172, 147)], 2), -.0125, .0125, 'gun_black', .0014), 3)
wood = loft(g, [((174, 143), (229, 142), .0135), ((177, 153), (223, 152), .0145), ((178, 164), (223, 164), .015), ((174, 176), (218, 178), .0156), ((167, 188), (214, 190), .0162), ((164, 201), (212, 201), .0166), ((168, 213), (211, 213), .0166), ((178, 223), (212, 224), .0158)], 'gun_wood', 2.5, 30, 3, (0, 11)); cut(g, wood, [room('gun_wood')])
# the stock on its iron
soft(g.slab(fil([(112, 138), (170, 138), (170, 145), (112, 146)], 2), -.0112, .0112, 'gun_black', .0014), 3)
loft(g, [((157, 141.5), (156, 160), .0138), ((140, 140.5), (142, 173), .0152), ((116, 141), (126, 178), .0158), ((90, 144), (108, 196), .0162), ((66, 152), (92, 216), .0168), ((44, 160), (78, 238), .0175), ((27, 165), (56, 256), .018), ((13, 170), (38, 267), .0182)], 'gun_wood', 2.7, 32, 4, (9, 0))
loft(g, [((14.6, 169), (39.6, 267.6), .0188), ((11.4, 170.2), (36.4, 268.6), .0188)], 'gun_plate', 2.7, 36, 1, (0, 3)); [slotted(g, x, y, z, 4.6, q=x) for x, y, z in ((148, 152, .0138), (122, 158, .0157), (194, 152, .0142), (352, 153, .0146))]
pipe(g, [(50, 246, .006), (56, 260, .010), (52, 268, .011), (46, 268, 0), (52, 268, -.011), (56, 260, -.010), (50, 246, -.006)], 2.2, 'gun_steel', 10)
turn(g, 192, 190, [(.0145, 9), (.0172, 9), (.0178, 8), (.0178, 6.4), (.0171, 6.4)], 'gun_steel', n=32); turn(g, 192, 190, [(.0145, 6), (.0174, 5.4), (.0182, 2.6), (.0184, .1)], 'gun_brass', n=24)
# trigger and guard
strap(g, [(cx - rx * 1.045 * math.sqrt(1 - ((y - cy) / ry / 1.045) ** 2), y) for y in (142.8, 146, 150, 156, 162, 168)], 2.8, -.0058, .0058, 'gun_black', .0007) # the guard follows the drum
with g.piece('trigger'): strap(g, [(232, 134), (231.6, 142), (230, 147.4), (226.8, 152.6)], 4, -.0034, .0034, 'gun_steel', .0009)
# the drum
with g.piece('drum'):
    soft(g.slab(el(1), -.0285, .0285, 'gun_black', .003), 4)
    for k in (.985,): both(g, el(k), .0275, .0312, 'gun_black', .0016)
    both(g, el(.93), .0305, .0322, 'gun_plate', .0008, [el(.885)]); both(g, el(.8), .0305, .0328, 'gun_black', .0014); both(g, el(.52), .032, .0336, 'gun_plate', .0008, [el(.475)])
    for i in range(8): q = i * TAU / 8 + .2; both(g, slot((cx + rx * .54 * math.cos(q), cy + ry * .54 * math.sin(q)), (cx + rx * .76 * math.cos(q), cy + ry * .76 * math.sin(q)), 5, 4), .0318, .0339, 'gun_black', .0009)
    for i in range(12): q = i * TAU / 12; rivet(g, cx + rx * .908 * math.cos(q), cy + ry * .908 * math.sin(q), .032, 2.4, 'gun_steel')
    for i in range(4): q = i * TAU / 4 + .5; rivet(g, cx + rx * .4 * math.cos(q), cy + ry * .4 * math.sin(q), .0326, 2.6, 'gun_steel')
    turn(g, cx, cy, [(.032, 18), (.035, 18), (.0358, 16.8), (.0358, 12), (.035, 11)], 'gun_steel', n=40); turn(g, cx, cy, [(.034, 9), (.0385, 8.6), (.0394, 7.4), (.0394, .1)], 'gun_steel', teeth=10, deep=.9); both(g, slot((cx - 6, cy), (cx + 6, cy), 2.4, 3), .039, .0397, 'gun_dark', 0)
    g.text('50', (307, 257), 11, .0327, 'gun_white', .0002); [g.text(w, (229 - i * 2, 189 + i * 6), 4, .0327, 'gun_white', .0002) for i, w in enumerate(('WIND', 'TO 9', 'CLICKS'))]
    # its throat, which slides into the receiver from the side, with the next cartridge between the lips
    top = soft(g.slab(box(249, 127.7, 307, 152, 1.2), -.0184, .0134, 'gun_black', .0008), 3); cut(g, top, [g.slab([(261, 120), (294, 120), (294, 138), (261, 138)], -.0050, .0050, 'gun_dark', 0)]); lathe(g, (263, 132.6), (292, 132.6), [(0, 4.2), (1.2, 4.2), (1.6, 3.7), (2.4, 4.2), (17, 4.1)], 'gun_brass', n=18); lathe(g, (263, 132.6), (292, 132.6), [(16.6, 4), (20, 3.8), (25, 2.6), (27.4, .1)], 'gun_copper', n=18)
g.handling = dict(feed=dict(kind='magazine', piece='drum', way=(0, 0, -110), grab=(276, 268, -30)), work=dict(piece='bolt', way=(-27, 0), grab=(206, 96), springs=True, stays=True, chambers=True), trigger=dict(pivot=(233, 140), turn=12), port=(268, 118, 18)); made.append(g)

# Plant Spike: a dried thorn as long as a forearm, ribbed along its length, with a torn root end.
g = Gun('plant_spike', 365, .3, (430, 178)); M = g.m
import random; rnd = random.Random(7); W = [(k, rnd.uniform(0, TAU), rnd.uniform(-2.5, 2.5), am) for k, am in ((3, .012), (5, .014), (8, .012), (13, .013), (21, .011), (34, .006))]
prof = [(12, 155, 156.6), (30, 151, 162), (62, 146, 175), (110, 141, 190), (170, 138.5, 205), (240, 137.8, 219), (310, 138, 233), (380, 139, 246), (440, 140.5, 257), (500, 142.5, 269), (545, 146, 271), (585, 158, 263), (608, 172, 250)]
def grain(t, q):
    e = min(1, 3 * t) * (1 if t < .9 else 1); r = sum(am * math.sin(k * q + ph + dr * t * 6 + .5 * math.sin(t * 9 + k)) for k, ph, dr, am in W); knob = .012 * math.sin(t * 46 + 2 * math.sin(q)) * (t > .15); return 1 + e * (1.7 * r + knob)
loft(g, [((x + (a_ - 155) * 0, a_), (x + (6 if x > 40 else 0) * 0, b_), (b_ - a_) / 2 * M * .94) for x, a_, b_ in prof], 'spike_hide', 2, 116, 4, (0, 22), .0, grain)
def top(x):
    for (p, a_, b_), (q, c_, d_) in zip(prof, prof[1:]):
        if p <= x <= q: u = (x - p) / (q - p); return a_ + (c_ - a_) * u, b_ + (d_ - b_) * u
# thorns: a swollen foot and a curved black tipped hook lying back to the root; place along, angle round (0 up, + towards the viewer), length
for x, q, l in ((214, .5, 24), (296, .08, 19), (396, .62, 27), (446, 2.0, 30), (228, 2.75, 19), (312, 2.9, 25), (150, 1.6, 15), (340, 1.45, 20), (520, 1.0, 25), (556, 2.3, 23), (270, -1.2, 21), (180, -.7, 17), (372, -2.1, 26), (450, -.9, 28), (530, -1.8, 26), (246, -2.4, 20), (330, -.2, 20), (408, -2.9, 24), (120, 2.6, 12), (112, -1.6, 12), (480, .15, 21), (300, 1.9, 17)):
    a_, b_ = top(x); c, r = (a_ + b_) / 2, (b_ - a_) / 2; up, z = math.cos(q), math.sin(q); at_ = lambda d, k: (x + d, c - up * r * k, z * r * .94 * k * M); s_ = l / 31; p0, p1, p2, p3 = at_(-3 * s_, .9), at_(0, 1.0 + 4 * s_ / r), at_(4 * s_, 1 + 12 * s_ / r), at_(12 * s_, 1 + 17 * s_ / r)
    pipe(g, [p0, p1, p2, p3], [13 * s_, 7.6 * s_, 3.8 * s_, 1.6 * s_], 'spike_hide', 15, 4); m_ = [u + (v - u) * .12 for u, v in zip(p3, p2)]; pipe(g, [m_, p3, at_(17 * s_, 1 + 17.6 * s_ / r)], [1.7 * s_, 1.4 * s_, .06], 'gun_dark', 8, 3)
# the root: a rough collar and broken fibres
lathe(g, (600, 211), (632, 212), [(0, 24), (18, 27), (24, 25), (25, 20), (21, 15), (20, .1)], 'gun_wood_dark', n=40, flat=.94, wave=lambda q: 1 + .05 * math.sin(5 * q) + .035 * math.sin(11 * q + 1))
for i in range(20): q, r, l = rnd.uniform(0, TAU), 17 * math.sqrt(rnd.random()), rnd.uniform(3, 11); y, z = 212 - r * math.cos(q), r * math.sin(q) * M * .94; x = 620; pipe(g, [(x - 14, y, z), (x, y, z), (x + l * .6, y + rnd.uniform(-2, 2), z), (min(x + l, 631), y + rnd.uniform(-4, 4), z)], [4.4, 3.6, 2.4, .3], 'gun_wood_dark' if i % 3 else 'spike_hide', 8, 3)
made.append(g)

# Wrench: a forged open jaw, an I shaped handle and a ring at the end.
g = Gun('wrench', 384, .3, (520, 88), True, -25, True)
out = curve([(24, 246), (38, 202), (60, 165), (95, 138), (130, 124), (165, 121), (205, 130), (245, 152), (265, 164), (300, 153), (420, 98), (520, 42), (548, 20), (575, 11), (594, 18), (607, 48), (614, 70), (592, 86), (560, 101), (500, 122), (400, 168), (318, 214), (303, 236), (302, 262), (296, 300), (280, 332), (250, 360), (215, 380), (170, 388), (118, 386), (92, 374), (112, 366), (150, 350), (184, 326), (206, 294), (216, 262), (214, 236), (202, 215), (180, 206), (150, 205), (110, 217), (60, 238)], 5, True, (0, 30))
hole = [(580 + 13 * math.cos(-i * TAU / 28), 48 + 13 * math.sin(-i * TAU / 28)) for i in range(28)]; body = soft(g.slab(out, -.0062, .0062, 'gun_bright', .0021, (hole,)), 4)
# the sunk panel of the handle with the maker's name
panel = slot((340, 181), (522, 87), 27, 8); cut(g, body, [g.slab(panel, f * .0048, f * .02, 'gun_steel', 0) for f in (1, -1)])
both(g, slot((340, 181), (522, 87), 22, 8), .004, .0052, 'gun_steel', .0004)
for i, w in enumerate('Craftsman'): g.text(w, (341 + i * 19.4, 189 - i * 10.02), 14.5, .0051, 'gun_dark', .0012, 27.3)
# jaw: polished lips, a raised web, size stamp, ring lip
q = lambda P: both(g, curve(P, 4), .0055, .0069, 'gun_bright', .0009); q([(72, 184), (100, 158), (140, 142), (180, 142), (222, 158), (250, 184), (266, 214), (270, 252), (262, 296), (240, 330), (208, 352), (176, 362), (206, 334), (228, 300), (238, 262), (234, 226), (216, 200), (188, 187), (150, 186), (108, 197), (76, 211)])
g.text('1 5/8', (110, 178), 15, .0068, 'gun_dark', .0004, 12); g.text('DROP FORGED', (232, 312), 8, .0068, 'gun_dark', .0004, 68); g.text('USA', (276, 200), 11, .0061, 'gun_dark', .0004, 27); both(g, ring(580, 48, 20.5, 36), .0055, .0074, 'gun_bright', .0009, [ring(580, 48, 14, 36)])
made.append(g)

# Bozar: a long barrel with a brake, a steel collar, a ribbed fore-end, a scope and a wooden grip.
g = Loaded('bozar', 350, 1.15, (560, 236), True, -4.87); M = g.m; a, b = (330, 208.5), (0, 236.6); L = math.dist(a, b)
# brake: an arrow head with ports cut through it
soft(g.slab(fil([(10, 213), (16, 209), (92, 209), (106, 214), (110, 221), (110, 241), (106, 247), (92, 252), (66, 257), (16, 257), (10, 252)], 4), -.0245, .0245, 'gun_black', .003, [fil([(x, 217), (x + 9, 217), (x + 15, 248), (x + 6, 248)], 2) for x in (24, 74)]), 4); soft(g.slab(box(14, 213, 100, 249, 4), -.013, .013, 'gun_dark', .002), 3)
both(g, fil([(46, 212), (62, 212), (66, 254), (50, 255)], 2), .0235, .0262, 'gun_steel', .001); both(g, fil([(97, 215), (102, 216), (102, 246), (97, 248)], 1), .0235, .0256, 'gun_plate', .0008); [rivet(g, x, y, .0258, 2, 'gun_dark') for x, y in ((55, 218), (57, 248))]
lathe(g, (30, 233.8), (4, 236), [(0, 11), (19, 11), (22.6, 9.4), (22.6, 6.6), (6, 6)], 'gun_steel', n=36); bore(g, (30, 233.8), (4, 236), 7, 6.4); g.slab([(20, 208.4), (88, 208.4), (88, 211), (20, 211)], -.006, .006, 'gun_plate', .0008)
# barrel with stepped profile and flutes
lathe(g, a, b, [(0, 15), (18, 15), (21, 13.4), (60, 13.2), (63, 12)], 'gun_black', n=40); lathe(g, a, b, [(62, 11), (66, 12.4), (160, 11.8), (164, 11)], 'gun_black', teeth=12, deep=1.7); lathe(g, a, b, [(160, 9.8), (164, 11.6), (200, 11.6), (204, 12.8), (212, 12.8), (214, 14.6), (226, 14.6), (229, 13)], 'gun_black', n=40); lathe(g, a, b, [(213, 13.6), (215, 15.4), (223, 15.4), (225, 13.6)], 'gun_plate', teeth=14, deep=.8)
# collar
a, b = (360, 198.6), (298, 202.6); lathe(g, a, b, [(0, 33), (6, 35), (12, 38), (24, 38), (27, 35), (28, 31), (31, 31), (32, 34.6), (40, 35.4), (48, 34.6), (56, 30), (60, 26), (61, 21), (58, 17), (44, 16)], 'gun_steel', n=44, flat=.84); bore(g, a, b, 46, 17); lathe(g, a, b, [(13, 37.6), (14, 38.8), (22, 38.8), (23, 37.6)], 'gun_plate', teeth=30, deep=.7, flat=.84)
for i in range(8): q = (i + .5) * TAU / 8; up = 28 * math.cos(q); lathe(g, (308, 202 - up), (298, 202.7 - up), [(0, 2.8), (4, 2.8), (5, 2.2), (5, 1.3), (3, 1.3)], 'gun_plate', math.sin(q) * 28 * .84 * M, 12)
soft(g.slab(fil([(316, 172), (322, 163), (330, 163), (336, 170), (336, 176), (316, 178)], 2), -.0052, .0052, 'gun_steel', .0012), 3)
# upper receiver, ribbed, with a row of holes and a rail
up = soft(g.slab(fil([(346, 177), (372, 174.5), (460, 172), (497, 175), (497, 226), (420, 234), (346, 238)], [4, 4, 5, 3, 3, 8, 6]), -.0265, .0265, 'gun_black', .0055), 5); cut(g, up, [g.slab(ring(357 + i * 10, 187.4 - i * .28, 3, 14), f * .022, f * .04, 'gun_dark', 0) for i in range(11) for f in (1, -1)] + [g.slab(slot((354, y), (486, y - 5), w), f * .0245, f * .04, 'gun_dark', 0) for y, w in ((200, 3), (219, 3)) for f in (1, -1)])
both(g, slot((354, 209.6), (488, 204.4), 8, 4), .0255, .0285, 'gun_plate', .0012); [turn(g, 357 + i * 10, 187.4 - i * .28, [(.0255, 4), (.0272, 4), (.0275, 3.5), (.0275, 2.7), (.0265, 2.7)], 'gun_steel', n=12) for i in range(11)]
soft(g.slab(fil([(384, 170), (458, 168), (458, 175), (384, 177)], 1), -.0085, .0085, 'gun_black', .001), 3); [g.slab(box(387 + i * 9, 167.4 - i * .25, 391.6 + i * 9, 174, 1), -.0112, .0112, 'gun_black', .0007) for i in range(8)]
# rear receiver / stock body
rear = soft(g.slab(fil([(494, 173), (566, 172), (569, 168), (626, 168), (630, 172), (630, 198), (626, 201), (548, 207), (494, 214)], 3), -.0245, .0245, 'gun_black', .0035), 4); cut(g, rear, [g.slab(slot((506, y), (622, y - 5), 2.6), f * .0228, f * .04, 'gun_dark', 0) for y in (186.6, 196) for f in (1, -1)] + [g.slab(box(506.4, 176.4, 592, 194, 1), -.0186, .0186, 'gun_dark', 0), g.slab(slot((545, 189.3), (577.4, 188), 7.8), .017, .04, 'gun_dark', 0), g.slab(box(509.4, 177.2, 537, 185, 1.4), -.04, -.017, 'gun_dark', 0)])
lathe(g, (498, 185), (507.6, 185), [(0, 7.4), (9, 7.4), (9.6, 6.8), (9.6, 3.4), (6, 3.2)], 'gun_steel', n=24); bore(g, (498, 185), (507.6, 185), 7, 3.4)
both(g, slot((576, 175), (622, 174), 6, 4), .0235, .026, 'gun_plate', .0009); [both(g, slot((582 + i * 7, 176), (582 + i * 7, 173), 2.4, 3), .0255, .0266, 'gun_dark', .0002) for i in range(6)]
soft(g.slab(fil([(484, 164), (505, 163), (506, 236), (488, 238)], 3), -.0278, .0278, 'gun_steel', .0024), 4); both(g, box(488, 170, 502, 202, 2), .027, .0288, 'gun_plate', .0006); [bolt(g, 495, y, .0277, 3.4) for y in (209, 229)]; bolt(g, 495, 175, .0287, 2.6)
# carry handle/bolt handle on the near side and its slot
with g.piece('bolt'): soft(g.slab(box(508, 178, 552, 192.6, 1.6), -.0176, .0176, 'gun_steel', .001), 2); [g.slab(slot((540 + i * 3.4, 180.6), (540 + i * 3.4, 190), 1.2, 2), -.0172, -.0179, 'gun_dark', 0) for i in range(3)]; pipe(g, [(545, 189.3, .014), (545, 189.3, .022), (545, 190.3, .036), (549, 196.3, .044)], [3.4, 3.4, 3.2, 3], 'gun_steel', 16); g.ball((550, 198.3), 5.4, 'gun_steel', .047)
# ribbed fore-end and its foot
fore = soft(g.slab(fil([(354, 230), (478, 224), (478, 257), (424, 264), (400, 270), (395, 282), (390, 284), (358, 284), (354, 278)], [2, 2, 4, 6, 8, 5, 3, 4, 4]), -.0185, .0185, 'gun_black', .0038), 4); [soft(g.slab(fil([(399 + i * 10, 233 - i * .7), (404.4 + i * 10, 233 - i * .7), (404.4 + i * 10, 265 - i * .9), (399 + i * 10, 266.6 - i * .9)], 1.6), -.0222, .0222, 'gun_plate', .0016), 3) for i in range(8)]
both(g, box(359, 238, 390, 268, 3), .0175, .0205, 'gun_plate', .0012); [both(g, slot((364 + i * 7, 243), (364 + i * 7, 263), 3, 3), .02, .0214, 'gun_dark', .0003) for i in range(4)]; both(g, fil([(360, 271), (390, 271), (390, 281), (360, 281)], 2), .0175, .0202, 'gun_steel', .0012); [bolt(g, x, 276, .02, 2.8) for x in (366, 384)]; rivet(g, 375, 276, .02, 1.6, 'gun_dark')
# lower receiver, magazines, grip, trigger
low = soft(g.slab(fil([(492, 210), (556, 204), (556, 246), (552, 249), (498, 249)], 3), -.0205, .0205, 'gun_black', .0025), 4); both(g, box(507, 215, 544, 241, 4, -1), .0195, .0222, 'gun_plate', .001); cut(g, low, [g.slab([(506, 217), (540.4, 217), (540.4, 262), (506, 262)], -.0169, .0169, 'gun_dark', 0)]); g.text('BOZAR', (511, 227), 7, .0221, 'gun_white', .0002); g.text('.223', (511, 237), 6, .0221, 'gun_white', .0002); slotted(g, 538, 233, .022, 2.8)
soft(g.slab(fil([(475, 240), (506.2, 240), (506.2, 277), (478, 277), (475, 272)], 3), -.0172, .0172, 'gun_steel', .0024), 4); [both(g, slot((481 + i * 8, 247), (481 + i * 8, 270), 3.4, 3), .0165, .0184, 'gun_plate', .0007) for i in range(3)]
with g.piece('magazine'):
    m = soft(g.slab(fil([(506.7, 221), (539.2, 221), (539.4, 281), (507, 281)], [1.4, 1.4, 3, 3]), -.0162, .0162, 'gun_black', .0018), 4); cut(g, m, [g.slab([(507.6, 210), (537.6, 210), (537.6, 227), (507.6, 227)], -.0054, .0054, 'gun_dark', 0)]); [both(g, slot((511 + i * 7.6, 253), (511 + i * 7.6, 274), 3.2, 3), .0155, .0176, 'gun_plate', .0007) for i in range(4)]; soft(g.slab(box(503, 275, 543, 283, 2), -.0178, .0178, 'gun_black', .0014), 3)
with g.piece('round'): lathe(g, (537.2, 222.6), (508, 222.6), [(0, 2.5), (.8, 2.5), (1.1, 2.2), (1.6, 2.6), (18, 2.5), (20.6, 1.7), (23, 1.7)], 'gun_brass', n=18); lathe(g, (537.2, 222.6), (508, 222.6), [(22.6, 1.6), (25, 1.4), (27.6, .8), (29, .1)], 'gun_copper', n=16)
loft(g, [((549, 203), (568, 201), .0135), ((549, 214), (570, 213), .0142), ((548.5, 228), (571.5, 227), .0148), ((548, 243), (573, 242), .0154), ((547.6, 258), (575, 257), .0158), ((547.6, 270), (575, 270), .0158), ((549, 280), (572, 281), .015)], 'gun_wood', 2.6, 30, 3, (0, 7)); slotted(g, 560, 218, .014, 3); slotted(g, 562, 268, .0155, 3); [both(g, slot((553, 236 + i * 6), (569, 234 + i * 6), 1.5, 2), .0135, .0157, 'gun_wood_dark', 0) for i in range(4)]
strap(g, [(541, 246), (541, 256), (544, 264), (551, 266)], 3, -.0048, .0048, 'gun_black', .0008); 
with g.piece('trigger'): strap(g, [(546.6, 238), (545.8, 244), (544.4, 250), (544.6, 255), (546.2, 259)], 2.8, -.003, .003, 'gun_steel', .0006)
# butt
butt = soft(g.slab(fil([(564, 200), (627, 196), (627, 252), (622, 254), (590, 252), (578, 246), (570, 232)], [2, 2, 3, 3, 4, 10, 10]), -.0205, .0205, 'gun_black', .0032), 4); cut(g, butt, [g.slab(box(602, 208, 619, 244, 3), f * .0165, f * .04, 'gun_dark', 0) for f in (1, -1)]); both(g, box(587, 203, 593, 249, 1.6), .0195, .0225, 'gun_steel', .001); [both(g, slot((606, 214 + i * 8), (615, 214 + i * 8), 3, 3), .0155, .0182, 'gun_plate', .0006) for i in range(4)]
soft(g.slab(fil([(622, 169), (632, 169), (634, 176), (632, 252), (622, 254)], 3), -.0232, .0232, 'gun_rubber', .003), 4)
# scope tower and scope
soft(g.slab(fil([(491, 174), (493, 160), (501, 149), (541, 149), (548, 158), (551, 174)], 4), -.0135, .0135, 'gun_plate', .0024), 4); [both(g, slot((499, 157 + i * 6), (543, 157 + i * 6), 2.8, 3), .0128, .0142, 'gun_dark', .0002) for i in range(3)]
a, b = (571, 129), (456, 128); lathe(g, a, b, [(5, 8.6), (0, 9.4), (-1, 11), (1, 12.4), (16, 12.4), (19, 11.4), (22, 9.8), (78, 9.8), (86, 12), (92, 12.8), (113, 13), (115.6, 12), (115.6, 10.4), (109, 9.6)], 'gun_black', n=44); lathe(g, a, b, [(94, 12.4), (95, 13.8), (111, 13.8), (112, 12.6)], 'gun_steel', n=44); glass(g, a, b, 10, 113, 3, 'gun_glass'); lathe(g, a, b, [(6, 8.8), (4, 8.8)], 'gun_glass', n=28); lathe(g, a, b, fins(3, 14, 4, 12, 13, .5), 'gun_black', n=40)
for x in (507, 532): t = 571 - x; lathe(g, a, b, [(t - 6, 9), (t - 6, 11.8), (t - 5, 12.8), (t + 5, 12.8), (t + 6, 11.8), (t + 6, 9)], 'gun_steel', n=36); soft(g.slab(box(x - 6, 136, x + 6, 153, 1.4), -.0088, .0088, 'gun_steel', .0016), 3); bolt(g, x, 145, .0086, 2.6); soft(g.slab(box(x - 4, 113, x + 4, 119, 1.4), -.006, .006, 'gun_steel', .001), 3)
lathe(g, (520, 124), (520, 104), [(0, 6), (6, 6), (7, 5), (8, 5), (9, 7), (14, 7), (15.4, 6), (15.4, .1)], 'gun_steel', teeth=10, deep=.6); turn(g, 520, 128.5, [(.016, 5), (.0235, 5), (.024, 6.4), (.0285, 6.4), (.0292, 5.4), (.0292, .1)], 'gun_steel', (1, -1), teeth=10, deep=.6)
for x, y, z in ((352, 226, .0262), (478, 214, .0262), (612, 190, .0243), (556, 180, .0243), (580, 208, .0203)): bolt(g, x, y, z, 3)
g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(0, 64), grab=(523, 274)), work=dict(piece='bolt', way=(32, -1.3), grab=(550, 198.3, 47), springs=True, stays=True, chambers=True), trigger=dict(pivot=(546, 243), turn=10), round=True, port=(523, 181, -25))
made.append(g)

# Wakizashi: dark red cord over cream ray skin, gold fittings, a ridged and tempered blade.
g = Gun('wakizashi', 522, .56, (110, 88), False, 31.8, True); M = g.m; A, B = (50, 34), (178, 133); L = math.dist(A, B); ux, uy = (B[0] - A[0]) / L, (B[1] - A[1]) / L; at_ = lambda t, h=0: (A[0] + ux * t + uy * h, A[1] + uy * t - ux * h); F = .7
hr = lambda t: 26.5 + 2.2 * math.cos(t * TAU) * .8; lathe(g, A, B, [(L * i / 20, hr(i / 20) - 1) for i in range(21)], 'hilt_cream', n=36, flat=F)
for i in range(13):
    for j in range(13): # ray skin grain in the gaps
        t = 20 + i * 10.4; q = (j + (i % 2) * .5) * TAU / 13; c = at_(t, (hr(t / L) - .8) * math.cos(q)); bead(g, c, 1.8, 'hilt_cream', (hr(t / L) - .8) * F * math.sin(q) * M, 6, 4) if abs(math.sin(q)) > .55 else None
c, d = at_(12), at_(L - 4)
for h, s_ in ((1, 0), (1, math.pi), (-1, 0), (-1, math.pi)): helix(g, c, d, lambda t, h=h: hr(.07 + .88 * t) + .7 + .9 * h * math.cos(t * TAU * 6.5), 3.25, 13.5, 1.5, 'hilt_red', h, s_ + math.pi / 2, F, n=32)
for h in (1, -1): [helix(g, at_(t0), at_(t0 + 10), lambda t: hr(t0 / L) + 2.2, 2, 5.4, 1.6, 'hilt_red', h, 1, F, n=28) for t0 in (8, L - 12)]
for k, (t0, t1) in enumerate(((46, 74), (92, 118))): f = 1 if k == 0 else -1; pipe(g, [(*at_(t0, -3), f * .0202), (*at_(t0 + 7, 3), f * .0212), (*at_((t0 + t1) / 2, -2), f * .0215), (*at_(t1 - 7, 4), f * .0212), (*at_(t1, -1), f * .0202)], [.6, 3.4, 4.4, 3.6, .6], 'gun_gold', 12)
for f in (1, -1): turn(g, *at_(L - 26), [(.018, 3.4), (.0208, 3.2), (.0212, 2), (.0213, .1)], 'gun_wood_dark', (f,), n=16)
# pommel cap and collar
lathe(g, A, B, [(-9, 3), (-8.4, 12), (-6, 20), (-2, 26), (4, 29), (11, 30), (14, 30), (15.4, 28.6), (15.4, 26)], 'gold_old', n=36, flat=F + .02); lathe(g, A, B, [(9, 29.6), (10, 31.4), (12.6, 31.4), (13.6, 29.6)], 'gun_gold', n=36, flat=F + .02); pipe(g, [(*at_(5, 0), -.0245), (*at_(5, 0), .0245)], 3.2, 'gun_dark', 14, 1); turn(g, *at_(5), [(.0195, 5.4), (.0222, 5.4), (.0228, 4.6), (.0228, 3)], 'gun_gold', n=20)
lathe(g, A, B, [(L - 8, 27), (L - 8, 31), (L - 6, 32), (L + 3, 32.6), (L + 5, 31.6), (L + 5, 28)], 'gold_old', n=36, flat=F + .02); lathe(g, A, B, [(L - 4, 32), (L - 3, 33.4), (L - 1, 33.4), (L, 32)], 'gun_gold', n=36, flat=F + .02)
# the guard: four lobes, a rolled rim, relief and two openings beside the blade
lob = lambda q: 1.05 + .075 * math.cos(4 * q); T = L + 6
lathe(g, A, B, [(T - 1, 26), (T - 1, 36), (T, 37), (T + 1.6, 37), (T + 1.6, 57), (T, 59), (T, 63), (T + 2, 66), (T + 8, 66), (T + 10, 63), (T + 10, 59), (T + 8.4, 57), (T + 8.4, 37), (T + 10, 36), (T + 11, 34), (T + 11, 26)], 'gold_old', n=64, flat=.86, wave=lob); lathe(g, A, B, [(T + 3.6, 65), (T + 4.2, 67.4), (T + 5.8, 67.4), (T + 6.4, 65)], 'gun_gold', n=64, flat=.86, wave=lob)
for f in (1, -1): [pipe(g, [(*at_(T + (9 if e else 1), 20 * math.cos(q)), f * (.0375 + .006 * math.sin(q))) for q in [i * TAU / 10 for i in range(11)]], 1.7, 'gun_gold', 10, 3) for e in (0, 1)]
for i in range(16):
    q = (i + .5) * TAU / 16; r = 49 * lob(q)
    for t in (T + 1.8, T + 8.2): bead(g, at_(t, r * math.cos(q)), 2.9, 'gun_gold', r * .86 * math.sin(q) * M, 8, 4) if abs(math.sin(q)) < .93 else None
for i in range(4): q = i * TAU / 4 + math.pi / 4; [pipe(g, [(*at_(t, r * math.cos(w)), r * .86 * math.sin(w) * M) for r, w in ((42, q - .24), (47, q - .1), (53, q + .02), (47, q + .12), (43, q + .06), (45, q - .02))], [.8, 1.8, 2, 1.7, 1.4, .6], 'gun_gold', 10, 4) for t in (T + 1.6, T + 8.4)]
# habaki
K = T + 11; loft(g, [((*at_(K - 2, 24),), (*at_(K - 2, -25),), .0072), ((*at_(K + 10, 23.4),), (*at_(K + 10, -24.4),), .0068), ((*at_(K + 23, 22.6),), (*at_(K + 23, -23.4),), .006)], 'gun_gold', 5, 40, 2, (0, 1)); 
for t in (6, 9, 18): loft(g, [((*at_(K + t, 24.4 - t * .06),), (*at_(K + t, -25.6 + t * .05),), .0076 - t * .00004), ((*at_(K + t + 1.6, 24.3 - t * .06),), (*at_(K + t + 1.6, -25.5 + t * .05),), .0075 - t * .00004)], 'gun_brass', 5, 40, 1)
# the blade: back, groove, ridge, polished flat and the wavy tempered edge
sp = smooth([(212, 130), (235, 145), (262, 161.6), (300, 185), (350, 217), (400, 248), (450, 279.6), (500, 311), (548, 341.4), (576, 359), (591, 370), (598.8, 386)], 8); ed = smooth([(186, 162), (206, 175), (244, 200), (290, 230), (340, 262), (390, 293.6), (440, 325), (500, 361), (534, 381), (558, 389.6), (582, 391), (599.2, 387.4)], 8); n = len(sp); H = .0034
def sec(i, a, z, f):
    s, e = sp[i], ed[i]; return g.at(s[0] + (e[0] - s[0]) * a, s[1] + (e[1] - s[1]) * a, f * z * (1 if i < n - 26 else max(.05, 1 - ((i - n + 26) / 26) ** 2 * .9)))
def strip(cols, mat, f):
    bm = bmesh.new(); V_ = [[bm.verts.new(sec(i, *c(i), f)) for c in cols] for i in range(n)]
    for p, q in zip(V_, V_[1:]): [bm.faces.new((p[k], p[k + 1], q[k + 1], q[k]) if f > 0 else (p[k], q[k], q[k + 1], p[k + 1])) for k in range(len(cols) - 1)]
    return bm, mat
k_ = lambda a, z: (lambda i: (a, z)); on_ = lambda i: max(0, min(1, (i - 14) / 5, (n - 32 - i) / 5)); ham = lambda i: .7 + .035 * math.sin(i * .62) + .02 * math.sin(i * 1.37 + 1) - (0 if i < n - 22 else (i - n + 22) / 22 * .22); zz = lambda a: H * (1 - (a - .36) / .64)
def keep(cols, mat, f, split=.12):
    bm, m = strip(cols, mat, f); me = bpy.data.meshes.new('part'); bm.to_mesh(me); bm.free(); me.materials.append(material(m)); o = bpy.data.objects.new('part', me); bpy.context.collection.objects.link(o)
    want = sum((p.normal.y * -f for p in me.polygons)); (want < 0) and me.flip_normals(); [setattr(p, 'use_smooth', True) for p in me.polygons]; e = o.modifiers.new('e', 'EDGE_SPLIT'); e.split_angle = split; g.parts.append(o)
for f in (1, -1):
    keep([k_(0, 0), k_(.035, H * .74), k_(.1, H * .8), lambda i: (.115, H * (.815 - .395 * on_(i))), lambda i: (.235, H * (.905 - .465 * on_(i))), k_(.25, H * .92), k_(.36, H)], 'blade', f); keep([k_(.36, H), k_(.5, zz(.5)), lambda i: (ham(i), zz(ham(i)))], 'blade', f); keep([lambda i: (ham(i), zz(ham(i))), lambda i: (.93, zz(.93)), k_(1, 0)], 'gun_bright', f)
made.append(g)

# Holy Hand Grenade: a brown egg in riveted steel straps with a cross on top.
g = Gun('holy_grenade', 421, .098, (330, 250), False, -23); M = g.m; A, B = (268, 106), (386, 379); L = math.dist(A, B); ux, uy = (B[0] - A[0]) / L, (B[1] - A[1]) / L; at_ = lambda t, h=0: (A[0] + ux * t + uy * h, A[1] + uy * t - ux * h)
egg = smooth([(0, 14), (.03, 42), (.09, 72), (.19, 99), (.32, 117), (.46, 126), (.6, 126), (.73, 116), (.85, 93), (.94, 62), (.985, 32), (1, 3)], 3)
def rad(t):
    for (p, r), (q, s) in zip(egg, egg[1:]):
        if p <= t <= q: return r + (s - r) * (t - p) / max(q - p, 1e-6)
    return 3
lathe(g, A, B, [(t * L, r) for t, r in egg], 'iron_brown', n=84, wave=lambda q: 1 + .004 * math.sin(7 * q) + .003 * math.sin(16 * q + 2))
def strapped(q, wide, up0, up1, mat, t0=.03, t1=.97, n=32):
    """A bent iron strap lying on the egg from end to end, with rolled edges."""
    a, b = g.at(*A), g.at(*B); d = (b - a).normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized(); R_ = []
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n; r = rad(t); c = a + (b - a) * t; w = min(1.1, wide / max(r, 8)); e = min(.02, t, 1 - t) or .01; sl = (rad(t + .01) - rad(t - .01)) / (.02 * L); nl = math.hypot(1, sl); row = []
        for x, h in ((-1, -2), (-1, up0), (-.94, up1), (-.8, up1), (-.72, up0), (.72, up0), (.8, up1), (.94, up1), (1, up0), (1, -2)): o = up * math.cos(q + w * x) + side * math.sin(q + w * x); row.append(c + (o * (r + h / nl) - d * (h * sl / nl)) * M)
        R_.append(row)
    return rows(g, R_, mat, .5)
for i in range(4): q = .75 + i * math.pi / 2; strapped(q, 15, 3.6, 5.6, 'gun_steel')
# the belt, rolled at both edges, with bosses where it meets the straps
tb = .64; belt = [(tb - .052, -1), (tb - .05, 4.4), (tb - .046, 7), (tb - .036, 7), (tb - .032, 4.8), (tb + .032, 4.8), (tb + .036, 7), (tb + .046, 7), (tb + .05, 4.4), (tb + .052, 0)]; lathe(g, A, B, [(t * L, rad(t) + h) for t, h in belt], 'gun_steel', n=64)
def stud(t, q, r, mat, h=1, lift=0, n=10):
    c = g.at(*at_(t * L)); a, b = g.at(*A), g.at(*B); d = (b - a).normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized(); sl = (rad(min(t + .01, 1)) - rad(max(t - .01, 0))) / (.02 * L); o = ((up * math.cos(q) + side * math.sin(q)) - d * sl).normalized(); e = o.cross(d).normalized(); u = e.cross(o); p = c + (up * math.cos(q) + side * math.sin(q)) * (rad(t) + lift) * M; rows(g, [[p + (o * z * h + (e * math.cos(k * TAU / n) + u * math.sin(k * TAU / n)) * w) * r * M for k in range(n)] for z, w in ((-.6, 1), (.12, 1), (.35, .92), (.6, .7), (.76, .4), (.82, .02))], mat, .7)
for i in range(4):
    q = .75 + i * math.pi / 2; stud(tb, q, 14, 'gun_plate', .7, 4.6, 28); stud(tb, q, 8, 'gun_steel', 1, 11, 24)
    for t in (.07, .16, .25, .34, .43, .52, .76, .85, .92): stud(t, q, 4.6, 'gun_plate', 1, 3.2)
    for k in range(1, 7): stud(tb, q + k * math.pi / 2 / 7, 4.6, 'gun_plate', 1, 4.4)
# foot plate and neck
lathe(g, A, B, [(L * .955, 40), (L * .966, 50), (L * .98, 45), (L * .994, 35), (L * 1.008, 22), (L * 1.012, 10), (L * 1.012, .1)], 'gun_steel', n=48); lathe(g, A, B, [(L, 9), (L + 7, 9), (L + 9, 7), (L + 9.6, .1)], 'gun_plate', n=24)
lathe(g, A, B, [(-20, 12), (-20, 19), (-17, 21), (-14, 19), (-12, 17), (-8, 18), (-5, 27), (-2, 32), (1, 33), (4, 40), (8, 45), (12, 45), (14, 42)], 'gun_steel', n=48); [stud(.02 + 0, i * TAU / 12, 3.4, 'gun_plate', 1, 9) for i in range(12)]
# the cross: arms with flared ends and knobs, a red stone in the middle
C, D = at_(-66), at_(-10);
def arm(p, q, r):
    l = math.dist(p, q); u = lambda t: (p[0] + (q[0] - p[0]) * t / l, p[1] + (q[1] - p[1]) * t / l); lathe(g, p, q, [(0, r), (l * .55, r * .92), (l * .72, r), (l * .86, r * 1.5), (l * .92, r * 1.55), (l * .93, r * 1.2)], 'iron_brown', n=8, split=.3); lathe(g, p, q, [(l * .5, r * .9), (l * .53, r * 1.28), (l * .58, r * 1.28), (l * .61, r * .9)], 'gun_steel', n=24)
    dx, dy = (q[0] - p[0]) / l, (q[1] - p[1]) / l; bead(g, u(l * .985), r * .82, 'gun_steel', 0, 14, 8); [bead(g, (u(l * .9)[0] - dy * s_ * r * 1.45, u(l * .9)[1] + dx * s_ * r * 1.45), r * .62, 'gun_steel', 0, 12, 7) for s_ in (1, -1)]
arm(C, at_(-126), 10.5); arm(C, at_(-66, 56), 10.5); arm(C, at_(-66, -56), 10.5); lathe(g, C, D, [(0, 10.5), (18, 10), (30, 11.5), (44, 15), (56, 17)], 'iron_brown', n=8, split=.3)
turn(g, *C, [(.001, 13), (.0048, 13), (.0055, 12), (.0055, 8.6), (.005, 8)], 'gun_steel', n=28); turn(g, *C, [(.003, 7.6), (.0058, 7.4), (.0071, 5.4), (.0078, 2.6), (.0079, .1)], 'gun_lamp', n=20); made.append(g)

# Mega Power Fist: an armoured cuff, a spiked back of the hand in overlapping plates, four jointed fingers with green coils, a power pack under the wrist and a thumb with its cell.
g = Gun('mega_power_fist', 407, .38, (270, 170)); M = g.m
# cuff, open at the back
a, b = (332, 124), (150, 119); lathe(g, a, b, [(0, 50), (4, 58), (30, 66), (60, 71), (76, 73), (78, 70), (82, 70), (84, 74), (128, 73.5), (150, 69), (164, 64), (168, 66.5), (176, 66), (180, 62), (180, 55), (174, 52), (120, 56), (60, 50)], 'gun_black', n=44, flat=.84); lathe(g, a, b, [(178, 56), (182.5, 58), (183, 61.5), (178, 64)], 'gun_steel', n=44, flat=.84); bore(g, a, b, 62, 50.5)
lathe(g, a, b, [(172, 53), (174, 50), (150, 49), (120, 52), (80, 48), (62, 44)], 'gun_leather', n=32, flat=.84)
def lame(t0, t1, r, q0, q1, mat, n=9, thick=4, bev=.0009):
    """An armour plate lying on the cuff."""
    A_, B_ = g.at(*a), g.at(*b); d = (B_ - A_).normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized(); bm = bmesh.new(); Q = [q0 + (q1 - q0) * i / n for i in range(n + 1)]; L_ = [[bm.verts.new(A_ + (d * t + (up * math.cos(q) + side * math.sin(q) * .84) * rr) * M) for rr, q in [(r_ + thick, q) for q in Q] + [(r_ - 3, q) for q in Q[::-1]]] for t, r_ in ((t0, r[0]), ((t0 + t1) / 2, r[1]), (t1, r[2]))]; k = len(L_[0])
    for p, w in zip(L_, L_[1:]): [bm.faces.new((p[i], p[(i + 1) % k], w[(i + 1) % k], w[i])) for i in range(k)]
    bm.faces.new(L_[0]); bm.faces.new(L_[-1]); return g.add(bm, mat, bev)
def at3(t, q, r): x, y = a[0] + (b[0] - a[0]) * t / math.dist(a, b), a[1] + (b[1] - a[1]) * t / math.dist(a, b); return (x, y - r * math.cos(q), r * .84 * math.sin(q) * M)
for f in (1, -1): lame(88, 146, (74, 73.4, 70), f * .12, f * .92, 'gun_plate'); lame(88, 150, (74, 73.4, 69), f * 1.02, f * 2.2, 'gun_black'); lame(8, 72, (60, 67, 72.6), f * .1, f * 1.0, 'gun_plate'); lame(12, 72, (61, 67.4, 72.6), f * 1.1, f * 1.9, 'gun_black')
lame(92, 142, (77, 76.6, 74), -.09, .09, 'gun_steel', 4); lame(14, 68, (63, 69.6, 75), -.075, .075, 'gun_steel', 4)
for q in [i * TAU / 14 + .1 for i in range(14)]: p = at3(172, q, 64); bead(g, p[:2], 4, 'gun_steel', p[2])
for f in (1, -1):
    for t, q, r in ((93, .22, 77.6), (93, .82, 77.6), (140, .22, 74.4), (140, .82, 74.4), (66, .2, 75.4), (66, .9, 75.4), (18, .25, 66), (18, .88, 66), (93, 1.12, 77.6), (140, 1.12, 75)): p = at3(t, f * q, r); bead(g, p[:2], 3.6, 'gun_steel', p[2])
for t, q, l, bx in ((112, 0, 50, 16), (112, .62, 40, 13), (112, -.62, 40, 13), (40, .5, 24, 8), (40, -.5, 24, 8)): r = 73 if t > 80 else 68; p, m, e = at3(t, q, r - 2), at3(t + bx * .15, q, r + l * .5), at3(t + bx, q, r + l * .72 if q else r + l * .76); lathe(g, p[:2], m[:2], [(0, 12), (5, 11.4), (8, 9.4)], 'gun_plate', p[2], 20) if not q else None; pipe(g, [p, m, e], [9.5, 6, .1], 'gun_steel', 16, 6)
for f in (1, -1): spike(g, (166, 172), (119, 165), 9, 'gun_steel', f * .02, (0, 5), f * .022)
# the back of the hand: a dark frame and four overlapping plates with a keel
loft(g, [((292, 100), (292, 212), .044), ((330, 98), (330, 222), .049), ((390, 100), (392, 214), .051), ((440, 103), (446, 200), .051), ((478, 112), (484, 180), .049)], 'gun_black', 3.6, 32, 3, (0, 6))
for i, (x0, x1, y0, y1, l0, l1) in enumerate(((318, 370, 93, 91, 150, 148), (358, 412, 91.5, 90.5, 146, 142), (400, 454, 91.5, 92.5, 140, 138), (442, 494, 94, 108, 137, 140))): w = .0535 + .0014 * (i % 2); loft(g, [((x0, y0 + 5), (x0 + 3, l0 - 5), w - .006), ((x0 + 3, y0 + 1), (x0 + 6, l0 - 1), w - .001), ((x0 + 10, y0), (x0 + 12, l0), w), ((x1 - 8, y1), (x1 - 4, l1), w + .0012), ((x1 - 2, y1 + 1), (x1 + 1, l1 - 1), w), ((x1, y1 + 5), (x1 + 3, l1 - 5), w - .006)], ('gun_plate', 'gun_grey')[i % 2], 4.2, 36, 1)
for f in (1, -1): [rivet(g, x, y, z, 3.8, 'gun_steel', None, (f,)) for x, y, z in ((334, 120, .0528), (378, 118, .054), (420, 117, .0528), (462, 120, .054), (334, 138, .0522), (378, 134, .0535), (420, 131, .0526), (462, 131, .0538))]
for x, h, lean, z in ((398, 62, -3, .022), (398, 62, -3, -.022), (443, 58, -2, .024), (443, 58, -2, -.024), (484, 50, 18, .022), (484, 50, 18, -.022), (355, 26, -3, .024), (355, 26, -3, -.024)): y = 94 if x < 460 else 104; lathe(g, (x, y + 4), (x + lean * .1, y - 6), [(0, 12), (6, 11), (9, 8.4), (10, 7)], 'gun_black', z, 20); spike(g, (x, y), (x + lean, y - h * .42 if x < 380 else y - h * .5), 7.4, 'gun_bright', z, (-2, 0))
# side of the hand: a lower plate, a piston from cuff to knuckles, hoses
for f in (1, -1):
    s_ = (f,); q = lambda pts, z0, z1, m, bv=.0012: soft(g.slab(pts, f * z0, f * z1, m, bv), 3)
    q(fil([(338, 160), (398, 152), (404, 168), (398, 206), (346, 214), (336, 200)], 8), .046, .0545, 'gun_plate', .002); q(fil([(410, 150), (452, 148), (458, 162), (450, 192), (414, 200), (406, 184)], 8), .046, .0545, 'gun_grey', .002)
    [bolt(g, x, y, .0543, 3.8, 'gun_steel', s_) for x, y in ((346, 168), (392, 160), (390, 200), (350, 206), (418, 157), (446, 156), (443, 188), (419, 192))]
    lathe(g, (300, 150), (420, 172), [(0, 7), (2, 9), (46, 9), (48, 11), (56, 11), (58, 8), (58, 5), (112, 5)], 'gun_steel', f * .0605, 24); lathe(g, (300, 150), (420, 172), [(8, 9.2), (10, 10.4), (14, 10.4), (16, 9.2)], 'gun_copper', f * .0605, 24)
    for x, y in ((300, 150), (418, 171.6)): turn(g, x, y, [(.046, 11), (.066, 11), (.0675, 9.6), (.0675, 5), (.0665, 4.6)], 'gun_plate', s_, n=24)
    for x, y, z in ((230, 140, .0568), (318, 222, .0445)): turn(g, x, y, [(z - .012, 19), (z, 19), (z + .003, 17.6), (z + .003, 15), (z + .001, 14)], 'gun_steel', s_, n=36); turn(g, x, y, [(z - .002, 14), (z + .004, 13), (z + .0085, 9.6), (z + .011, 5), (z + .0117, .1)], 'gun_glow', s_, n=20); [pipe(g, [(x + 17 * math.cos(w), y + 17 * math.sin(w), f * (z + .001)), (x + 9.5 * math.cos(w), y + 9.5 * math.sin(w), f * (z + .0118)), (x + 1 * math.cos(w), y + 1 * math.sin(w), f * (z + .0138))], 2, 'gun_steel', 8, 3) for w in (.5, .5 + TAU / 3, .5 + 2 * TAU / 3)]
    pipe(g, [(176, 97, f * .042), (188, 105, f * .058), (204, 116, f * .063), (216, 128, f * .062)], 3.6, 'gun_steel', 14); pipe(g, [(243, 151, f * .061), (262, 166, f * .062), (282, 186, f * .057), (306, 209, f * .048)], 3.6, 'gun_steel', 14); pipe(g, [(331, 232, f * .047), (348, 246, f * .049), (362, 260, f * .040), (372, 272, f * .02)], 3.6, 'gun_steel', 14)
    pipe(g, [(248, 176, f * .053), (250, 200, f * .055), (260, 222, f * .052), (276, 238, f * .046), (284, 248, f * .030)], 5, 'gun_rubber', 14); pipe(g, [(262, 172, f * .053), (266, 196, f * .056), (276, 214, f * .053), (292, 226, f * .046), (300, 236, f * .030)], 5, 'gun_rubber', 14)
g.ball((302, 88), 11, 'gun_plate', 0, 1); g.ball((303, 84), 9, 'gun_glow', 0, 1); lathe(g, (302, 92), (303, 80), [(0, 13), (6, 13), (8, 11.6), (8, 8)], 'gun_steel', n=28)
# the power pack under the wrist
loft(g, [((236, 180), (332, 184), .040), ((237, 206), (328, 210), .0435), ((240, 236), (322, 238), .0445), ((243, 266), (322, 268), .0435), ((248, 292), (330, 300), .040), ((266, 316), (324, 324), .034)], 'gun_black', 4, 32, 3, (0, 12))
for i in range(4): y = 252 + i * 13; loft(g, [((240 + i * 2, y), (324 + i, y + 2), .0452), ((241 + i * 2, y + 6), (325 + i, y + 8), .0452)], 'gun_plate', 4, 32, 1)
for f in (1, -1): both(g, fil([(246, 206), (290, 210), (296, 240), (250, 240)], 5), .0415, .046, 'gun_plate', .0012); [both(g, slot((254 + i * 9, 214 + i * .6), (256 + i * 9, 234), 4, 3), .0452, .0468, 'gun_dark', .0003) for i in range(4)] if f > 0 else None
for y, h in ((300, 0), (330, 10)): pipe(g, [(300, y + 2, 0), (326, y + 6, 0), (356, y + 14 + h, 0)], 9, 'gun_steel', 20, 5, 1.2); [turn(g, 302, y + 2, [(.012, 13), (.0225, 13), (.024, 11), (.024, 5)], 'gun_plate', (1, -1), n=24)]
# the thumb: a jointed link holding a coil and the power cell
loft(g, [((330, 226), (352, 206), .017), ((346, 246), (374, 230), .018), ((356, 266), (392, 256), .018), ((360, 284), (404, 278), .0175)], 'gun_plate', 3, 36, 4, (0, 5)); pipe(g, [(382, 282, -.022), (382, 282, .022)], 13, 'gun_steel', 24, 1); bolt(g, 382, 282, .0218, 8, 'gun_plate')
lathe(g, (384, 284), (378, 330), [(0, 17), (3, 20), (8, 20), (10, 15), (13, 15), (13, 17), (17, 17), (17, 14), (20, 14), (20, 18), (28, 20), (36, 20)], 'gun_black', n=36); lathe(g, (384, 284), (378, 330), [(9, 15.6), (10, 17.6), (13, 17.6), (14, 15.6)], 'gun_glow', n=36); lathe(g, (384, 284), (378, 330), [(17, 14.6), (17.6, 17), (20, 17), (20.6, 14.6)], 'gun_glow', n=36)
a_, b_ = (344, 364), (412, 346); lathe(g, a_, b_, [(0, 12), (1, 24), (4, 29), (12, 30), (14, 26), (54, 26), (56, 30), (64, 29), (68, 24), (69, 14), (66, 12)], 'gun_steel', n=32); [lathe(g, a_, b_, [(14 + i * 14, 27), (15 + i * 14, 29.4), (23 + i * 14, 29.4), (24 + i * 14, 27)], 'gun_glow', n=32) for i in range(3)]; [lathe(g, a_, b_, [(25 + i * 14, 27), (25.6 + i * 14, 30.6), (27.6 + i * 14, 30.6), (28.4 + i * 14, 27)], 'gun_bright', n=32) for i in range(2)]
for i in range(5): claw(g, a_, b_, 8, 60, 29.6, 33, i * TAU / 5 + .5, i * TAU / 5 + .72, 'gun_black', .0006, 2)
# four fingers, fanned as the knuckles of a hand are
def seg(p, q, w0, w1, z, hz, mat, ends=4):
    l = math.dist(p, q); dx, dy = (q[0] - p[0]) / l, (q[1] - p[1]) / l; s_ = lambda t, w, h: ((p[0] + dx * t + dy * w, p[1] + dy * t - dx * w), (p[0] + dx * t - dy * w, p[1] + dy * t + dx * w), h, z); return loft(g, [s_(0, w0 * .8, hz * .8), s_(3, w0, hz), s_(l * .5, (w0 + w1) / 2 * 1.04, hz * 1.03), s_(l - 3, w1, hz), s_(l, w1 * .8, hz * .8)], mat, 3.4, 20, 1)
for i, (z, dx, k) in enumerate(((-.0385, 0, 1), (-.013, -8, 1.03), (.013, -22, 1.0), (.0385, -40, .93))):
    J = [(474 + dx, 128), (506 + dx, 190), (500 + dx, 252), (462 + dx * .9, 304)]; J = [(J[0][0] + (x - J[0][0]) * k, J[0][1] + (y - J[0][1]) * k) for x, y in J]; hz = .0112
    for j, (p, q) in enumerate(zip(J, J[1:])):
        l = math.dist(p, q); ux_, uy_ = (q[0] - p[0]) / l, (q[1] - p[1]) / l; e = lambda t, w: (p[0] + ux_ * t + uy_ * w, p[1] + uy_ * t - ux_ * w); seg(e(6, 0), e(l - 4, 0), 14.5 - j, 13.5 - j, z, hz * .86, 'gun_black'); seg(e(11, 5), e(l - 9, 5), 13 - j, 12 - j, z, hz, ('gun_grey', 'gun_plate', 'gun_plate')[j])
        [bead(g, e(t, 8), 2.8, 'gun_steel', z + s_ * hz, 7, 4) for t in (18, l - 16) for s_ in (1, -1)]; g.slab([e(16, 17.6 - j), e(l - 14, 16.6 - j), e(l - 14, 19.2 - j), e(16, 20 - j)], z - .0024, z + .0024, 'gun_steel', .0007)
        if j == 0: c, d = e(l * .62, 15), e(l * .62 + 1, 33); lathe(g, c, d, [(0, 9), (4, 8), (6, 6)], 'gun_black', z, 18); spike(g, e(l * .62, 17), d, 6, 'gun_bright', z)
    for j, p in enumerate(J): r = 14.5 - j; pipe(g, [(*p, z - hz * .97), (*p, z + hz * .97)], r, 'gun_steel', 20, 1); [rows(g, [[g.at(p[0] + w * math.cos(k_ * TAU / 16), p[1] + w * math.sin(k_ * TAU / 16), z + s_ * h) for k_ in range(16)] for h, w in ((hz * .9, r * .72), (hz * 1.1, r * .72), (hz * 1.16, r * .58), (hz * 1.16, r * .3), (hz * 1.04, r * .28))], 'gun_plate', .5) for s_ in (1, -1)]
    # the striking end: a black sleeve with lit slits and a steel cap
    p = J[3]; q = (p[0] - 14, p[1] + 44); lathe(g, p, q, [(0, 10), (3, 14), (6, 16.4), (34, 15.6), (36, 13)], 'gun_black', z, 20, flat=.76); lathe(g, p, q, [(33, 13), (35, 16), (39, 15), (42, 11), (43, 6), (43, .1)], 'gun_steel', z, 20, flat=.76)
    A_, B_ = g.at(*p, z), g.at(*q, z); d = (B_ - A_).normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized()
    for w in range(6):
        w_ = (w + .5) * TAU / 6; o = up * math.cos(w_) + side * math.sin(w_) * .76; t_ = (up * -math.sin(w_) + side * math.cos(w_) * .76); rows(g, [[A_ + (d * t + o * r + t_ * s_) * M for r, s_ in ((13, -2.6), (17, -2.2), (17, 2.2), (13, 2.6))] for t in (9, 31)], 'gun_glow', .5)
made.append(g)

