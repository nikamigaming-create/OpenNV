# Energy rifles and flamers: Wattz 2000 (plain and extended), P94 plasma (plain and turbo), YK42B pulse, M72 gauss, Flambe 450 (plain and improved).
class Rifle(Gun):
    """A Gun whose small raised pieces have one chamfer and no back, which nobody can see, so that the triangles go where they show."""
    sides = (1, -1)
    def on(s, pts, z, high, mat, bevel=.0003):
        q = [p for i, p in enumerate(pts) if math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) > .05]; n = len(q); turn = math.copysign(1, sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(n))); b = min(bevel, high * .7) / s.m; inner = []
        for i in range(n):
            a, c, d = q[i - 1], q[i], q[(i + 1) % n]; u, v = [((k[1] - h[1]) / math.hypot(k[0] - h[0], k[1] - h[1]), -(k[0] - h[0]) / math.hypot(k[0] - h[0], k[1] - h[1])) for h, k in ((a, c), (c, d))]; w = max(1 + u[0] * v[0] + u[1] * v[1], .5); inner.append((c[0] - (u[0] + v[0]) / w * b * turn, c[1] - (u[1] + v[1]) / w * b * turn))
        for f in s.sides:
            bm = bmesh.new(); rows = [[bm.verts.new(s.at(x, y, f * h)) for x, y in ring] for ring, h in ([(q, z - .0008), (q, z + high - b * s.m), (inner, z + high)] if b else [(q, z - .0008), (q, z + high)])]
            for r, t in zip(rows, rows[1:]): [bm.faces.new((r[i], r[(i + 1) % n], t[(i + 1) % n], t[i])) for i in range(n)]
            top = bm.faces.new(rows[-1]); bm.normal_update()
            if top.normal.y * f * (-1 if s.left else 1) > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
            me = bpy.data.meshes.new('part'); bm.to_mesh(me); bm.free(); me.materials.append(material(mat)); o = bpy.data.objects.new('part', me); bpy.context.collection.objects.link(o); [setattr(k, 'use_smooth', bool(b)) for k in me.polygons]
            if b: m = o.modifiers.new('w', 'WEIGHTED_NORMAL'); m.weight = 100
            o['piece'] = s.now or ''; s.parts.append(o)
    def disc(s, x, y, r, z, high, mat, n=28):
        n = min(n, 10 if r < 4.5 else 16 if r < 8 else 22); s.on([(x + r * math.cos(i * math.tau / n), y + r * math.sin(i * math.tau / n)) for i in range(n)], z, high, mat, .0004)
    def ball(s, p, r, mat, z=0, flat=1):
        bm = bmesh.new(); u, v = (8, 5) if r < 3.5 else (12, 7); bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r * s.m); bmesh.ops.scale(bm, vec=(1, flat, 1), verts=bm.verts); bmesh.ops.translate(bm, vec=s.at(*p, z), verts=bm.verts); return s.add(bm, mat)
    def round(s, a, b, rings, mat, z=0, n=40, flat=1, bevel=0):
        R = max(r for t, r in rings); return super().round(a, b, rings, mat, z, min(n, 10 if R < 4.5 else 14 if R < 8 else 18 if R < 11 else 24 if R < 17 else 30 if R < 26 else 36), flat, bevel)
    def cut(s, parts, make):
        """Takes what make draws out of the parts, before their edges are rounded."""
        k = len(s.parts); make(); new = s.parts[k:]; del s.parts[k:]; s.cutters = getattr(s, 'cutters', []) + new
        for c in new:
            for q in parts: m = q.modifiers.new('cut', 'BOOLEAN'); m.object = c; m.solver = 'EXACT'; m.material_mode = 'TRANSFER'; q.modifiers.move(len(q.modifiers) - 1, sum(x.type == 'BOOLEAN' for x in q.modifiers) - 1)
    def finish(s):
        o = super().finish(); [bpy.data.objects.remove(c) for c in getattr(s, 'cutters', [])]; return o
    def shade(s, o):
        """The kit's shading, but what comes off the gun is shaded by itself, and the gun as if it were gone: neither may keep the other's shadow."""
        from mathutils.bvhtree import BVHTree
        me = o.data; me.calc_loop_triangles(); co = [v.co.copy() for v in me.vertices]; vs = [p.vertices[:] for p in me.polygons]; ek = [p.edge_keys for p in me.polygons]; mid = [p.center.copy() for p in me.polygons]; nor = [p.normal.copy() for p in me.polygons]; area = [p.area for p in me.polygons]; loops = [list(p.loop_indices) for p in me.polygons]; flat = [0.0] * (3 * len(me.loops)); me.corner_normals.foreach_get('vector', flat); lv = [0] * len(me.loops); me.loops.foreach_get('vertex_index', lv)
        kind = [0] * len(vs); mv = me.attributes.get('moves')
        if mv: mv.data.foreach_get('value', kind)
        fixed = {k for k, n in enumerate(s.names) if n in ('', 'trigger')}; trees = {k: BVHTree.FromPolygons(co, [f for f, q in zip(vs, kind) if (q in fixed if k in fixed else q == k)]) for k in range(len(s.names))}
        rays = [Vector((math.cos(i * 2.4) * math.sqrt(1 - z * z), math.sin(i * 2.4) * math.sqrt(1 - z * z), z)) for i in range(20) for z in [1 - (i + .5) / 20]]; known = {}; around = {}; up = list(range(len(vs)))
        for i, k in enumerate(ek): [around.setdefault(e, []).append(i) for e in k]
        def root(i):
            while up[i] != i: up[i] = up[up[i]]; i = up[i]
            return i
        for f in around.values(): [up.__setitem__(root(f[0]), root(q)) for q in f[1:]]
        colors = [1.0] * (4 * len(lv)); mark = me.attributes.get('letter'); letter = [False] * len(vs)
        if mark: mark.data.foreach_get('value', letter)
        for i, v in enumerate(vs):
            thin = min(area[i] / max((co[v[j]] - co[v[j - 1]]).length, 1e-6) for j in range(len(v))); turn = max([nor[i].angle(nor[q], 0) for e in ek[i] for q in around[e] if q != i and (mid[q] - mid[i]).dot(nor[i]) < 0], default=0); edge = .5 if letter[i] else 1 if thin < .0026 and turn > .25 else 0; piece = (root(i) * .61803) % 1
            for l in loops[i]:
                n = Vector(flat[3 * l:3 * l + 3]); key = (lv[l], kind[i], round(n.x, 1), round(n.y, 1), round(n.z, 1))
                if key not in known: q = n.to_track_quat('Z', 'Y'); c = co[lv[l]] + n * .0006; known[key] = 1 - .75 * sum(trees[kind[i]].ray_cast(c, q @ r, .05)[0] is not None for r in rays) / len(rays)
                colors[4 * l:4 * l + 3] = known[key], edge, piece
        me.color_attributes.new('Color', 'BYTE_COLOR', 'CORNER').data.foreach_set('color', colors)
def spline(rows, steps):
    """A smooth way through rows of numbers of any length."""
    if steps < 2: return [tuple(r) for r in rows]
    out = []; n = len(rows)
    for i in range(n - 1):
        b, c = rows[i], rows[i + 1]; a = rows[i - 1] if i else b; d = rows[i + 2] if i + 2 < n else c
        for k in range(steps): u = k / steps; out.append(tuple(.5 * (2 * b[j] + (c[j] - a[j]) * u + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * u * u + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * u ** 3) for j in range(len(b))))
    return out + [tuple(rows[-1])]
def split(o, a=.7): m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = a; return o
def loft(g, secs, mat, z=0, p=2.5, n=28, steps=3):
    """A body through sections (x top, y top, x bottom, y bottom, half width in metres); p 2 is an ellipse, 5 nearly a box, 1 a diamond."""
    bm = bmesh.new(); rows = []; sg = lambda v: math.copysign(abs(v) ** (2 / p), v)
    for xt, yt, xb, yb, w in spline(secs, min(steps, 3)):
        row = []
        for i in range(n): a = (i + .5) * math.tau / n; h = (1 - sg(math.cos(a))) / 2; row.append(bm.verts.new(g.at(xt + (xb - xt) * h, yt + (yb - yt) * h, z + max(w, .0002) * sg(math.sin(a)))))
        rows.append(row)
    for q, r in zip(rows, rows[1:]): [bm.faces.new((q[i], q[(i + 1) % n], r[(i + 1) % n], r[i])) for i in range(n)]
    bm.faces.new(rows[0]); bm.faces.new(rows[-1]); return split(g.add(bm, mat))
def hose(g, pts, r, mat, n=10, steps=6, ribs=0):
    """One bent pipe through points (x, y, z in metres); r in picture units; ribs gives it rings."""
    c = [g.at(*q) for q in spline([(*q, 0)[:3] for q in pts], steps)]; bm = bmesh.new(); rows = []; up = None
    if not ribs and len(c) > 2: # a straight stretch needs no steps
        keep = [c[0]]; [keep.append(q) for i, q in enumerate(c[1:-1], 1) if (q - keep[-1]).angle(c[i + 1] - q, 0) > .13]; c = keep + [c[-1]]
    if ribs:
        fine = []
        for a, b in zip(c, c[1:]): fine += [a + (b - a) * k / ribs for k in range(ribs)]
        c = fine + [c[-1]]
    for i, q in enumerate(c):
        d = (c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]).normalized()
        up = (up - d * up.dot(d)).normalized() if up else d.orthogonal().normalized()
        side = d.cross(up); R = r * g.m * (.86 if ribs and i % 2 else 1); rows.append([bm.verts.new(q + (up * math.cos(k * math.tau / n) + side * math.sin(k * math.tau / n)) * R) for k in range(n)])
    for q, w in zip(rows, rows[1:]): [bm.faces.new((q[i], q[(i + 1) % n], w[(i + 1) % n], w[i])) for i in range(n)]
    bm.faces.new(rows[0]); bm.faces.new(rows[-1]); return split(g.add(bm, mat), 1)
def helix(g, a, b, R, r, turns, mat, z=0, n=7, per=12, start=0):
    """Wire wound round the line from a to b; R may be a pair for a cone."""
    R0, R1 = R if isinstance(R, tuple) else (R, R); L = math.hypot(b[0] - a[0], b[1] - a[1]); ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L; pts = []
    for i in range(int(turns * per) + 1):
        t = i / (turns * per); q = start + i * math.tau / per; q_r = R0 + (R1 - R0) * t; pts.append((a[0] + ux * L * t - uy * q_r * math.cos(q), a[1] + uy * L * t + ux * q_r * math.cos(q), z + q_r * math.sin(q) * g.m))
    return hose(g, pts, r, mat, n, 1)
def skin(g, fn, nu, nv, mat, thick, wrap=False):
    """A bent sheet: fn(u, v) gives x, y and z, u and v from 0 to 1."""
    bm = bmesh.new(); c = nv if wrap else nv + 1; v = [[bm.verts.new(g.at(*fn(i / nu, j / nv))) for j in range(c)] for i in range(nu + 1)]
    for i in range(nu): [bm.faces.new((v[i][j], v[i][(j + 1) % c], v[i + 1][(j + 1) % c], v[i + 1][j])) for j in range(nv)]
    o = g.add(bm, mat); m = o.modifiers.new('s', 'SOLIDIFY'); m.thickness = thick; m.offset = 0; return split(o)
def bolts(g, a, b, R, n, r, mat='gun_steel', z=0, start=0):
    """A ring of small bolt heads on a flange, from a to b."""
    L = math.hypot(b[0] - a[0], b[1] - a[1]); ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    for i in range(n): q = start + i * math.tau / n; d = R * math.cos(q); g.round((a[0] - uy * d, a[1] + ux * d), (b[0] - uy * d, b[1] + ux * d), [(0, r * .8), (.3, r), (1, r)], mat, z + R * math.sin(q) * g.m, 6)
def box(x0, y0, x1, y1, slope=0): return [(x0, y0), (x1, y0 + slope * (x1 - x0)), (x1, y1 + slope * (x1 - x0)), (x0, y1)]
def cross(g, x0, y0, x1, y1, z, step, mat='gun_dark', wide=1.1, slope=0):
    """Chequering cut both ways, kept inside a box."""
    w, h = x1 - x0, y1 - y0; k = -h
    while k < w:
        a, b = max(k, 0), min(k + h, w)
        if b - a > 2: g.line((x0 + a, y0 + a - k + slope * a), (x0 + b, y0 + b - k + slope * b), z, mat, wide, .0003); g.line((x0 + a, y1 - a + k + slope * a), (x0 + b, y1 - b + k + slope * b), z, mat, wide, .00055)
        k += step

# Things that go into a gun, given in millimetres from the mouth of their socket inwards, so that they are the same size in every gun.
def inward(g, A, I):
    """A is the middle of the mouth on the page (x, y, z in metres), I which way is in (x, y on the page, z towards the viewer)."""
    a = g.at(*A); return a, (g.at(A[0] + I[0], A[1] + I[1], A[2] + I[2] * g.m) - a).normalized()
def lathe(g, A, I, rows, mat, n=28, hollow=False):
    """Turned about the line inwards; rows are (how far in, radius). Hollow: the rows go once round the section of a ring or a cup."""
    a, d = inward(g, A, I); u = d.orthogonal().normalized(); v = d.cross(u); bm = bmesh.new(); R = [[bm.verts.new(a + (d * s + (u * math.cos(i * math.tau / n) + v * math.sin(i * math.tau / n)) * r) * .001) for i in range(n)] for s, r in rows]
    for p, q in zip(R, R[1:] + R[:1] if hollow else R[1:]): [bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i])) for i in range(n)]
    if not hollow: bm.faces.new(R[0]); bm.faces.new(R[-1])
    return split(g.add(bm, mat), .6)
def bar(g, A, I, across, s0, s1, w, t, mat, bevel=.0012):
    """A block over the mouth: from s0 to s1 along the way in, w to either side along across, t to either side along the third."""
    a, d = inward(g, A, I); u = inward(g, A, across)[1]; v = d.cross(u); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2)
    for k in bm.verts: k.co = a + (d * ((s0 + s1) / 2 + k.co.x * (s1 - s0) / 2) + u * k.co.y * w + v * k.co.z * t) * .001
    bm.normal_update(); return g.add(bm, mat, bevel)
def microcell(g, A, I, across=(0, 0, 1)):
    """A microfusion cell: a yellow can with black bands, a window that glows, contacts on its inner end and a bar to pull it by."""
    with g.piece('cell'):
        L = lambda rows, mat, n=28: lathe(g, A, I, rows, mat, n)
        L([(2, 15.6), (3, 16.6), (62, 16.6), (63, 15.6)], 'gun_yellow'); [L([(a, 16.7), (a + .4, 17.2), (b - .4, 17.2), (b, 16.7)], 'gun_black') for a, b in ((5, 12), (24, 27), (31, 34), (46, 54))]; L([(26.5, 17), (31.5, 17)], 'gun_glow')
        L([(62, 16.2), (69, 16.2), (70, 15)], 'gun_black'); L([(69.5, 12.5), (72, 12.5)], 'gun_brass', 24); L([(69.5, 9.4), (72.6, 9.4)], 'gun_dark', 20); L([(72, 4.6), (76.6, 4.6), (77.4, 3.6)], 'copper_bright', 14)
        L([(-8.6, 17), (-7.6, 19.4), (-3.2, 19.4), (-3.1, 17.2), (3, 17.2)], 'gun_black', 32); L([(-6.6, 19.8), (-4.8, 19.8)], 'gun_steel', 32); L([(-9, 13.5), (-8, 13.5)], 'gun_yellow'); bar(g, A, I, across, -14.5, -8, 12, 3.6, 'gun_steel')
def socket(g, A, I, parts, deep=8):
    """What the cell goes into: a hole in the parts, a dark cup with its contacts, and a steel collar round the mouth."""
    L = lambda rows, mat, hollow=False, n=28: lathe(g, A, I, rows, mat, n, hollow); g.cut(parts, lambda: L([(-14, 19.4), (81.4, 19.4)], 'gun_dark'))
    L([(-1, 18.9), (81, 18.9), (81, .05), (79.4, .05), (79.4, 17.9), (-1, 17.9)], 'gun_dark', True); L([(-3, 17.7), (-3, 21.4), (-2, 22.4), (deep, 22.4), (deep, 17.7)], 'gun_plate', True, 32)
    L([(78.4, 12.5), (80, 12.5)], 'gun_brass', n=24); L([(78.1, 9.4), (80, 9.4)], 'gun_black', n=20); L([(77.8, 4.6), (80, 4.6)], 'copper_bright', n=14)
def cell_way(g, I, far=96): L = math.sqrt(sum(q * q for q in I)); return (-I[0] / L * far * .001 / g.m, -I[1] / L * far * .001 / g.m, -I[2] / L * far)

def laser(g, dy=0, ext=False):
    P = lambda *q: [(x, y + dy, *r) for x, y, *r in q]; S = lambda *q: [(a, b + dy, c, d + dy, w) for a, b, c, d, w in q]; m = g.m
    cy = lambda x: 197 + dy - (x - 50) * .0542; rad = lambda x: 23.5 - (x - 50) * .0145
    def shell(k, front, e):
        def fn(u, v):
            h = lambda q: (1 - math.cos(q)) / 2; q0 = (v * 2 - 1) * (e or math.pi); x0 = 10 + 41 * h(q0) ** .6 + front; x = x0 + (352 - x0) * u; q = (v * 2 - 1) * (edge(x) if e else math.pi); R = rad(x) * k; return x, cy(x) - R * math.cos(q), R * math.sin(q) * m
        return fn
    holes = ((64, 93), (108, 159), (172, 213), (228, 265), (277, 311), (321, 349))
    def edge(x):
        for a, b in holes:
            if a < x < b: s = min(x - a, b - x) / 8; return math.radians(112 - 48 * (math.sqrt(max(0, 1 - (1 - min(s, 1)) ** 2))))
        return math.radians(112)
    grid = [58] + [x for a, b in holes for x in (a, a + .8, a + 2.5, a + 5, a + 8, b - 8, b - 5, b - 2.5, b - .8, b)] + [352]
    def shroud(u, v):
        i, j = round(u * (len(grid) + 2)), round(v * 10); f = lambda e: math.radians((-1 if j < 5 else 1) * (e if j in (0, 10) else (e + 62) / 2 if j in (1, 9) else abs(j - 5) * 20.7)); x0 = grid[i - 3] if i > 3 else 55; e = math.degrees(edge(x0)); q = f(e); c = 10 + 41 * ((1 - math.cos(q)) / 2) ** .6; x = c + (55 - c) * i / 3 if i < 3 else x0
        return x, cy(x) - rad(x) * math.cos(q), rad(x) * math.sin(q) * m
    skin(g, shell(.9, 2, 0), 3, 24, 'gun_black', .0032, True); skin(g, shroud, len(grid) + 2, 10, 'ivory_metal', .0024)
    g.round((70, cy(70)), (350, cy(350)), [(0, 11), (.01, 13), (.05, 13), (.06, 9), (1, 9)], 'gun_steel', n=24); g.round((67, cy(67)), (71, cy(71)), [(0, 9), (1, 9)], 'gun_lamp', n=20)
    for x in (100, 166, 220, 270, 316): # clamps that hold the bright shroud on the dark tube
        g.round((x - 3, cy(x - 3)), (x + 3, cy(x + 3)), [(0, rad(x) * .925), (.2, rad(x) * .95), (.8, rad(x) * .95), (1, rad(x) * .925)], 'gun_plate', n=36); g.disc(x, cy(x) + 3, 2.6, rad(x) * m * .99, .0016, 'gun_steel', 10)
    g.slab(P((60, 216), (344, 197), (344, 203), (62, 223)), -.006, .006, 'gun_black', .0015); [g.slab(P((74 + i * 27, 217 - i * 1.8), (86 + i * 27, 216.2 - i * 1.8), (86 + i * 27, 222 - i * 1.8), (74 + i * 27, 222.8 - i * 1.8)), -.0066, .0066, 'gun_dark', .0004) for i in range(10)]
    # receiver
    A, I = (447, 246 + dy, 0), (0, -1, 0); body = [loft(g, S((340, 163, 340, 200, .024), (352, 161.5, 352, 206, .0275), (410, 160.5, 410, 214, .0285), (468, 160, 468, 216, .0285)), 'gun_steel', p=4, steps=2), loft(g, S((343, 184, 343, 208, .017), (352, 186, 358, 226, .022), (372, 190, 372, 240, .0245), (400, 194, 400, 245, .025), (472, 198, 472, 245, .025)), 'gun_black', p=4), g.slab(P(*box(433, 214, 467, 246.4)), -.0246, .0246, 'gun_black', .001)]; socket(g, A, I, body, 12); microcell(g, A, I)
    g.handling = dict(feed=dict(kind='magazine', piece='cell', way=cell_way(g, I), grab=(447, 252 + dy), pull=True), trigger=dict(pivot=(505, 221 + dy), turn=14))
    g.round(*P((342, 181), (351, 181)), [(0, 20), (.15, 22), (.85, 22), (1, 20)], 'gun_plate'); bolts(g, *P((341, 181), (339, 181)), 19.6, 10, 1.8)
    for x0, x1, t in ((384, 404, 200), (408, 434, 208), (440, 465, 205)): g.on(P(*curve([(x0, 176), (x1, 174.5), (x1 + .5, t), ((x0 + x1) / 2 + 3, t + (16 if x0 == 408 else 3)), (x0, t - 4)], 4, True, (0, 1, 2, 4))), .0278, .0022, 'gun_yellow', .0008)
    if not ext: g.on(P(*box(362, 184, 380, 213, -.03)), .0268, .003, 'gun_steel', .0012); g.disc(371, 192 + dy, 4, .0295, .0012, 'gun_dark', 14); g.disc(371, 205 + dy, 3, .0295, .002, 'gun_lamp', 12)
    g.on(P(*box(434, 173, 441, 217)), .0275, .004, 'gun_black', .0012); g.on(P(*box(402, 173, 409, 208)), .0275, .003, 'gun_black', .001)
    [g.line((388 + i * 17, 168 + dy), (399 + i * 17, 167.6 + dy), .0272, wide=2.4, high=.0008) for i in range(5)]; g.on(P(*box(390, 183, 400, 195)), .0298, .001, 'gun_dark', .0003); ext or g.text('W-2000', (411.5, 190 + dy), 3.9, .0303, 'gun_dark', .0006, 1)
    g.on(P(*box(432, 212, 468, 247)), .0235, .005, 'gun_plate', .0016); [g.line((439 + i * 7, 218 + dy), (439 + i * 7, 240 + dy), .0284, wide=2.5, high=.0006) for i in range(4)]; g.slab(P((400, 240), (428, 240), (426, 248), (402, 247)), -.016, .016, 'gun_plate', .0015); g.on(P(*box(378, 220, 402, 234, .05)), .0243, .0015, 'gun_dark', .0005); [g.ball((384 + i * 6, 227 + dy), 1.8, ('gun_glow', 'gun_amber', 'gun_lamp')[i], z) for i in range(3) for z in (.0258, -.0258)]
    for a, b in ((358, 170), (358, 214), (462, 168), (425, 238), (412, 238)): g.screw(a, b + dy, .0276 if b < 200 else .0246 if b > 230 else .023, 3)
    # front hand hook
    hose(g, P((368, 214, 0), (354, 219, 0), (348, 232, 0), (346, 247, 0), (345, 252, 0)), 5.2, 'gun_black', 12); g.ball((344, 251 + dy), 5.8, 'gun_rubber'); hose(g, P((352, 240, 0), (362, 239, 0), (369, 230, 0)), 3.2, 'gun_plate', 8)
    # drum at the back of the receiver and the works behind it
    g.round(*P((464, 198), (503, 197)), [(0, 30), (.04, 34), (.25, 34.5), (.28, 31), (.38, 31), (.41, 34.5), (.62, 34.5), (.65, 31), (.74, 31), (.77, 33), (.94, 32), (1, 28)], 'gun_black', n=44, flat=.86); bolts(g, *P((502, 197), (506, 197)), 23, 8, 2.4, z=0)
    loft(g, S((498, 174, 498, 224, .023), (530, 175, 530, 226, .021), (560, 184, 560, 230, .017)), 'gun_grey', p=4, steps=2); g.round(*P((500, 199), (562, 198)), [(0, 9), (1, 8)], 'gun_dark', .017, 16); g.round(*P((500, 199), (562, 198)), [(0, 9), (1, 8)], 'gun_dark', -.017, 16)
    [g.round(P((512 + i * 9, 199 - i * .2))[0], P((516 + i * 9, 199 - i * .2))[0], [(0, 9.8), (1, 9.8)], 'gun_steel', z, 16) for i in range(5) for z in (.017, -.017)]
    g.disc(528, 215 + dy, 8.5, .0205, .005, 'gun_plate', 20); g.disc(528, 215 + dy, 4.5, .0255, .0014, 'gun_dark', 14); g.disc(509, 213 + dy, 5, .022, .004, 'gun_steel', 14); g.on(P(*box(506, 179, 546, 188, .04)), .0212, .0025, 'gun_plate', .0008); [g.screw(512 + i * 14, 184 + i * .6 + dy, .0237, 2.6) for i in range(3)]; g.disc(547, 217 + dy, 5, .019, .003, 'gun_brass', 14)
    # grip and trigger inside the big loop
    loft(g, S((513, 222, 529, 222, .012), (514, 238, 530, 238, .0135), (515, 252, 529, 253, .0135), (516, 262, 528, 263, .012)), 'gun_rubber', p=3); [g.on(P(*box(514.5, 232 + i * 6, 529, 234.5 + i * 6)), .0125, .0016, 'gun_plate', .0004) for i in range(4)]
    with g.piece('trigger'): loft(g, S((500, 211, 509, 211, .0036), (501, 222, 508, 222, .004), (504, 236, 509, 236, .004), (502, 250, 506, 251, .0035)), 'gun_steel', p=3)
    # scope
    g.round(*P((450, 131), (488, 130)), [(0, 14), (.03, 17), (.5, 17.5), (.55, 16), (.62, 16), (.66, 17.5), (.95, 17), (1, 14)], 'gun_black', n=32); g.round(*P((449.6, 131), (452, 131)), [(0, 12.5), (1, 12.5)], 'gun_glass', n=24)
    if not ext: g.round(*P((486, 126), (546, 127.5)), [(0, 12), (.06, 13), (.3, 13), (.33, 11.5), (.45, 11.5), (.48, 13), (.9, 13), (.95, 14.5), (1, 13)], 'gun_steel', n=30); g.round(*P((545, 127.5), (548, 127.6)), [(0, 10), (1, 9)], 'gun_glass', n=20); g.round(*P((515, 113), (515, 121)), [(0, 6), (.7, 6.5), (1, 6.5)], 'gun_plate', n=16)
    g.slab(P((452, 143), (484, 143), (488, 172), (456, 172)), -.011, .011, 'gun_black', .002); g.on(P(*box(459, 147, 478, 160)), .011, .002, 'gun_plate', .0006); g.screw(468, 153 + dy, .013, 3.4)
    g.slab(P((486, 132), (544, 134), (542, 143), (488, 142)), -.012, .012, 'gun_dark', .0016)
    for z in (.0095, -.0095): hose(g, P((516, 140, z), (512, 158, z), (508, 178, z)), 3, 'gun_black', 8, 3); hose(g, P((541, 140, z), (549, 160, z), (553, 188, z)), 4, 'gun_black', 8, 3); hose(g, P((511, 160, z), (530, 156, z), (549, 162, z)), 2.6, 'gun_plate', 8, 3); hose(g, P((526, 140, z), (531, 158, z), (528, 180, z)), 2.8, 'gun_steel', 8, 3)
    # stock
    loft(g, S((548, 191, 548, 226, .013), (560, 181, 562, 232, .0175), (573, 177, 577, 246, .0205), (590, 178.5, 594, 264, .021), (604, 181, 606, 274, .021), (626, 186, 624, 275, .021)), 'gun_grip', p=4.5, n=36); g.slab(P((621, 185), (628, 187), (628, 222), (626, 276), (620, 275.5)), -.0225, .0225, 'gun_rubber', .003); cross(g, 580, 187 + dy, 616, 238 + dy, .0209, 7, 'gun_rubber', 1.5, slope=.12); g.screw(568, 200 + dy, .0185, 3.6); g.screw(607, 256 + dy, .0208, 3.6); g.on(P(*box(560, 188, 566, 234)), .0178, .0025, 'gun_plate', .0007)
    # cables
    hose(g, P((474, 126, .014), (490, 146, .026), (512, 163, .034), (538, 180, .037), (556, 204, .034), (568, 232, .024), (567, 258, .01), (552, 277, 0), (532, 282.5, 0), (510, 277, 0), (492, 262, .006), (478, 242, .016), (466, 226, .025)), 5.6, 'gun_rubber', 9, 5, 0 if ext else 2)
    hose(g, P((474, 126, -.014), (495, 150, -.03), (520, 172, -.032), (540, 192, -.028), (550, 212, -.018)), 4.6, 'gun_rubber', 10, 5)
    hose(g, P((411, 166, 0), (415, 152, 0), (426, 138, 0), (440, 128, 0), (455, 124, 0)), 6, 'gun_rubber', 10, 4, 0 if ext else 2); g.round(*P((411, 168), (411.5, 157)), [(0, 9), (.4, 9), (.45, 7.5), (1, 7.5)], 'gun_steel', n=18)
    for q, z in (((467, 226), .025), ((474, 127), .0145)): g.ball((q[0], q[1] + dy), 7.4, 'gun_steel', z)
    if ext:
        # the bank of extra cells round the front of the receiver, its leads and the yellow regulator on the scope
        a, b = P((341, 176), (420, 186)); g.round(a, b, [(0, 22), (.02, 33), (.06, 36), (.26, 36), (.3, 32), (.95, 29), (1, 24)], 'gun_black', n=28, flat=.95)
        for i in range(5): t = .34 + i * .13; q = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t); R = 35 - i * 1.2; g.round(q(t), q(t + .085), [(0, R - 2), (.25, R), (.75, R), (1, R - 2)], 'gun_rust' if i % 2 else 'gun_plate', n=28, flat=.95)
        [g.slab(P((352, y), (416, y + 9), (416, y + 13), (352, y + 4)), -z, z, 'gun_black', .0015) for y, z in ((160, .055), (190, .058))]
        g.round((338, 175.5 + dy), (342, 176 + dy), [(0, 24), (1, 25)], 'gun_plate', n=36); bolts(g, (339, 175.6 + dy), (336, 175.3 + dy), 21, 8, 2.6)
        for z, k in ((.008, 0), (-.008, 6)): hose(g, P((371 + k, 152, z), (374 + k, 135, z), (386 + k, 117, z), (406 + k, 96, z), (430, 80.5, z), (452, 80, z), (470, 91, z), (482, 107, z), (492, 124, z)), 3, 'gun_rust', 8, 5)
        hose(g, P((388, 112, .012), (402, 108, .014), (416, 112, .014), (427, 100, .012), (440, 86, .01), (455, 84, .01), (468, 100, .012), (478, 124, .012)), 2.5, 'gun_copper', 8, 5); [g.round(*P((371 + k, 158), (372 + k, 146)), [(0, 6), (.5, 6), (.6, 4.6), (1, 4.6)], 'gun_steel', z, 14) for z, k in ((.008, 0), (-.008, 6))]
        g.round(*P((486, 122), (504, 122)), [(0, 15), (.4, 15), (.5, 13), (1, 13)], 'gun_steel', n=28); g.slab(P((499, 99), (546, 98.5), (555, 104), (555, 133), (500, 132)), -.018, .018, 'gun_yellow', .003); g.disc(547, 119 + dy, 6.5, .018, .002, 'gun_steel', 20); g.disc(547, 119 + dy, 4.6, .02, .001, 'gun_dark', 16); g.on(P(*box(504, 116, 536, 131)), .018, .003, 'gun_plate', .0008); [g.line((509 + i * 6, 119 + dy), (509 + i * 6, 129 + dy), .021, wide=2.6) for i in range(5)]; g.on(P(*box(506, 103, 534, 110)), .018, .0012, 'gun_dark', .0003); [g.screw(x, y + dy, .0181, 2.6) for x, y in ((503, 102), (540, 103), (551, 128))]; g.slab(P((512, 94), (536, 94), (536, 101), (512, 101)), -.008, .008, 'gun_dark', .0012)
        hose(g, P((530, 127, .012), (548, 146, .024), (556, 168, .03), (555, 200, .034), (546, 225, .034), (522, 240, .034), (498, 239, .034), (478, 230, .031), (464, 224, .022)), 4.2, 'gun_rust', 9, 6); hose(g, P((490, 136, .006), (505, 152, .03), (528, 160, .035), (548, 178, .036), (552, 196, .034)), 3.4, 'gun_steel', 8, 6); hose(g, P((466, 154, .004), (476, 163, .042), (486, 180, .055), (500, 203, .055), (512, 222, .042), (520, 233, .008)), 3.2, 'gun_copper', 8, 6)
        [hose(g, P((470 + i * 16, 140 + i, .006), (482 + i * 17, 176, .034 - i * .003), (476 + i * 22, 208, .036 - i * .004), (474 + i * 22, 214, .012)), 2.6, 'gun_plate', 7, 5) for i in (2, 3)]
def make_laser_rifle():
    g = Rifle('laser_rifle', 118, 1.05, (522, 238), True, -3.1); laser(g); made.append(g)
def make_laser_rifle_ext():
    g = Rifle('laser_rifle_ext', 401, 1.05, (522, 255), True, -3.1); laser(g, 17, True); made.append(g)

def tank(g, a, b, r, z, valve=True):
    """A bronze flask with black straps: the domed end at a."""
    q = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t); g.round(a, b, [(0, r * .3), (.02, r * .52), (.06, r * .76), (.12, r * .93), (.18, r), (.9, r), (.95, r * .92), (1, r * .7)], 'gun_brass', z, 32)
    for t, w in ((.33, .075), (.47, .03), (.68, .03), (.86, .1)): g.round(q(t), q(t + w), [(0, r * 1.02), (.12, r * 1.1), (.88, r * 1.1), (1, r * 1.02)], 'gun_black', z, 28)
    for t in (.36, .9): p = q(t); g.slab(box(p[0] - 4, p[1] - r * 1.22, p[0] + 4, p[1] - r * .9), z - .004, z + .004, 'gun_steel', .0008)
    if valve: g.round(q(-.07), q(.03), [(0, r * .26), (.3, r * .26), (.35, r * .36), (1, r * .36)], 'gun_steel', z, 14)
def claw(g, tops, bots, w, mat, z=0, teeth=(), tmat=None):
    """A curved blade with a ridge along its flat, thin at the rims."""
    loft(g, [(*a, *b, w * (.12 + .88 * min(1, i / 2))) for i, (a, b) in enumerate(zip(tops, bots))], mat, z, 1.25, 12, 3)
    for a, b in teeth: L = math.hypot(b[0] - a[0], b[1] - a[1]); g.round(a, b, [(0, 2.6), (1, .3)], tmat or mat, z, 6)

# Winchester P94 plasma rifle.
def make_plasma_rifle():
    g = Rifle('plasma_rifle', 15, 1.0, (586, 254), True, 5)
    claw(g, [(11, 148), (40, 139), (80, 132), (125, 128), (165, 126), (181, 126)], [(12, 152), (40, 148), (80, 146), (125, 146), (150, 157), (186, 160)], .0075, 'gun_green', 0); g.slab([(150, 132), (178, 128), (176, 142), (190, 150), (198, 160), (168, 168), (152, 154)], -.011, .011, 'gun_plate', .003)
    for z in (.016, -.016):
        claw(g, [(11, 159), (40, 166), (75, 173), (115, 179), (150, 182), (170, 180)], [(13, 166), (40, 184), (75, 196), (115, 208), (150, 217), (168, 219)], .007, 'gun_bright', z); claw(g, [(11, 158), (40, 163), (75, 169), (115, 176), (150, 180)], [(12, 163), (40, 171), (75, 178), (115, 185), (150, 190)], .009, 'gun_green', z)
        g.slab(curve([(150, 180), (194, 183), (194, 197), (176, 199), (168, 219), (146, 217)], 4, True, (0, 1, 2, 5)), z - .006, z + .006, 'gun_bright', .0022); g.slab([(168, 172), (196, 176), (194, 192), (166, 190)], z - .0045 - (.004 if z > 0 else 0), z + .0045 + (.004 if z < 0 else 0), 'gun_plate', .001)
    g.round((146, 169), (163, 170.4), [(0, 4), (.05, 8), (.3, 9), (.36, 6), (.5, 6), (.56, 9.5), (.85, 9.5), (1, 7)], 'gun_copper', n=24); g.round((143, 168.8), (147, 169), [(0, 4), (1, 5)], 'gun_glow', n=16); g.round((160, 170), (300, 182), [(0, 10), (.02, 13), (.2, 13), (.22, 9), (.6, 9), (.62, 10.5), (.72, 10.5), (.74, 9), (1, 11)], 'gun_chrome', n=30); g.round((190, 182), (300, 193), [(0, 4), (.05, 6), (1, 7)], 'gun_black', n=18); [g.round((x, 176 + (x - 200) * .086), (x + 5, 176.4 + (x - 200) * .086), [(0, 13.5), (1, 13.5)], 'gun_plate', n=26) for x in (200, 234, 268)]
    hull = [(276, 185, 282, 206, .013), (300, 185, 302, 222, .02), (330, 186, 334, 233, .026), (350, 188, 356, 246, .03), (382, 190, 386, 259, .033), (430, 194, 430, 262, .034), (470, 197, 470, 270, .034), (502, 199, 502, 276, .034), (560, 203, 566, 276, .033), (596, 206, 594, 254, .028), (612, 208, 608, 234, .02), (627, 211, 624, 217, .008)]
    A, I = (428, 262.5, 0), (.13, -1, 0); [g.slab(q, -w, w, 'gun_black', 0) for q, w in (([(447, 240), (493, 248), (493, 263), (447, 255)], .0335), ([(503, 255), (559, 256), (559, 271), (503, 270)], .0325))]; socket(g, A, I, [loft(g, hull, 'gun_green', p=4, steps=3)], 10); microcell(g, A, I)
    g.handling = dict(feed=dict(kind='magazine', piece='cell', way=cell_way(g, I), grab=(427, 268), pull=True), trigger=dict(pivot=(558, 271), turn=14))
    loft(g, [(276, 167, 278, 189, .010), (300, 166, 300, 191, .015), (325, 157, 325, 192, .021), (355, 151, 355, 193, .026), (395, 151, 395, 195, .029), (425, 160, 425, 197, .029), (450, 176, 452, 199, .022), (458, 187, 458, 199, .012)], 'gun_bright', p=2.6, steps=4)
    g.slab([(315, 144), (327, 150), (340, 154), (338, 170), (322, 168)], -.0035, .0035, 'gun_chrome', .0012); g.slab([(392, 154), (382, 149), (400, 146), (414, 154), (412, 162)], -.006, .006, 'gun_chrome', .0015)
    for f in (1, -1): hose(g, [(330, 184, f * .024), (360, 178, f * .029), (400, 180, f * .032), (430, 188, f * .032), (455, 196, f * .032)], 2.6, 'gun_dark', 8, 5); hose(g, [(350, 190, f * .031), (400, 193, f * .0345), (480, 200, f * .035), (560, 206, f * .034), (606, 210, f * .024)], 4.4, 'gun_tan', 8, 5)
    loft(g, [(440, 186, 440, 204, .03), (480, 186, 480, 206, .031), (560, 192, 560, 210, .031), (600, 199, 600, 212, .026)], 'gun_plate', p=4, steps=2)
    for z in (.021, -.021): tank(g, (454, 157), (598, 172), 23, z)
    g.round((470, 146), (584, 158), [(0, 6), (.1, 10), (.9, 10), (1, 6)], 'gun_black', 0, 18); [g.slab(box(x, y, x + 12, y + 14), -.03, .03, 'gun_black', .003) for x, y in ((502, 142), (528, 134), (570, 142))]
    [g.slab(box(x, 172, x + 12, 206), -.041, .041, 'gun_black', .002) for x in (506, 582)]
    # side dressing
    g.on([(356, 200), (398, 202), (398, 232), (360, 230)], .031, .0035, 'gun_plate', .0012); g.disc(377, 216, 9.5, .0345, .004, 'gun_steel', 22); g.disc(377, 216, 6, .0385, .0012, 'gun_glass', 18); g.on([(404, 206), (440, 209), (440, 250), (406, 247)], .0335, .002, 'gun_olive', .001); [g.line((410, 214 + i * 7), (434, 216 + i * 7), .0355, wide=3, high=.0008) for i in range(5)]
    g.on([(446, 210), (494, 214), (494, 264), (446, 256)], .0335, .0022, 'gun_green', .001); [g.on(box(451, 219 + i * 12, 489, 224 + i * 12, .1), .0355, .0018, 'gun_copper', .0006) for i in range(3)]; g.on([(502, 240), (560, 243), (560, 272), (502, 271)], .0325, .0025, 'gun_plate', .001); cross(g, 505, 243, 557, 269, .035, 6, 'gun_steel', 1.3, .03); g.on([(505, 212), (548, 215), (548, 234), (505, 232)], .0335, .0025, 'gun_black', .001); [g.ball((513 + i * 9, 222 + i * .7), 2.4, c, z) for i, c in enumerate(('gun_glow', 'gun_glow', 'gun_amber', 'gun_lamp')) for z in (.036, -.036)]; g.on([(553, 215), (586, 218), (584, 240), (553, 238)], .032, .002, 'gun_plate', .001); g.text('P94', (556, 232), 9, .034, 'gun_tan', .0004, -4)
    for a, b, z in ((362, 206, .0345), (392, 208, .0345), (362, 225, .0345), (392, 227, .0345), (450, 252, .0355), (490, 258, .0355), (556, 218, .034), (582, 236, .034), (346, 214, .028), (310, 208, .021)): g.screw(a, b, z, 2.8)
    g.round((366, 251), (404, 257), [(0, 8), (.08, 11), (.4, 11), (.45, 9.5), (.6, 9.5), (.65, 11), (.94, 11), (1, 8)], 'gun_steel', .012, 22); g.round((366, 251), (404, 257), [(0, 8), (.08, 11), (.4, 11), (.45, 9.5), (.6, 9.5), (.65, 11), (.94, 11), (1, 8)], 'gun_steel', -.012, 22); g.slab([(278, 198), (296, 200), (296, 214), (284, 212)], -.009, .009, 'gun_black', .002); g.slab([(310, 226), (350, 228), (350, 236), (312, 234)], -.014, .014, 'gun_plate', .002); g.slab([(470, 264), (560, 270), (556, 278), (500, 278)], -.02, .02, 'gun_black', .003)
    # grip, trigger, guard
    loft(g, [(574, 232, 606, 232, .015), (573, 250, 605, 250, .0165), (572, 270, 602, 272, .0165), (566, 288, 600, 290, .0165), (562, 297, 600, 296, .0165), (566, 302, 594, 300, .012)], 'gun_rubber', p=3); [g.on([(577, 252 + i * 8), (600, 254 + i * 8), (600, 257 + i * 8), (576, 255 + i * 8)], .0155, .0022, 'gun_plate', .0005) for i in range(5)]; hose(g, [(546, 272, 0), (546, 288, 0), (556, 294, 0), (568, 288, 0)], 2.6, 'gun_black', 8, 5)
    with g.piece('trigger'): loft(g, [(553, 260, 563, 260, .0036), (554, 270, 562, 272, .004), (557, 280, 562, 281, .004), (553, 288, 556, 289, .0035)], 'gun_steel', p=3, steps=2)
    # carrying handle and the silver leads
    hose(g, [(398, 156, 0), (412, 150, 0), (414, 136, 0), (404, 124, 0), (414, 112, 0), (430, 105, 0), (452, 103, 0)], 3.8, 'gun_steel', 10, 7); g.ball((397, 126), 6, 'gun_plate'); g.round((404, 126), (390, 126), [(0, 5), (.6, 5), (1, 3)], 'gun_plate', n=14); loft(g, [(442, 98, 444, 112, .009), (456, 95, 455, 118, .014), (474, 100, 464, 124, .0145), (492, 110, 480, 132, .014), (503, 124, 494, 138, .010)], 'gun_rubber', p=2.4, steps=4)
    [loft(g, [(452 + i * 9, 94 + i * i * .9, 449 + i * 7, 119 + i * 3.4, .0152), (455 + i * 9, 95 + i * i, 452 + i * 7, 120 + i * 3.6, .0152)], 'gun_dark', p=2.4, steps=1) for i in range(5)]
    for f in (1, -1): hose(g, [(500, 128, f * .004), (509, 134, f * .02), (510, 150, f * .036), (502, 170, f * .043), (494, 180, f * .042)], 2.6, 'gun_bright', 8, 6); hose(g, [(422, 218, f * .034), (440, 218, f * .04), (454, 208, f * .042), (453, 190, f * .04), (462, 172, f * .044), (478, 165, f * .046), (490, 172, f * .045)], 2.8, 'gun_bright', 8, 6); g.ball((422, 218), 4.6, 'gun_steel', f * .0345); hose(g, [(556, 178, f * .044), (566, 186, f * .046), (566, 200, f * .036)], 2.6, 'gun_bright', 8, 5)
    made.append(g)

# The turbo plasma rifle: the same gun from its other side, with a quicker feed and three rings at the mouth.
def make_turbo_plasma_rifle():
    g = Rifle('turbo_plasma_rifle', 233, 1.0, (34, 222), False, 9)
    hull = [(11, 158, 14, 164, .008), (24, 158, 24, 196, .022), (50, 163, 52, 240, .031), (90, 170, 90, 254, .034), (140, 178, 140, 262, .034), (190, 186, 190, 264, .034), (225, 193, 225, 264, .033), (262, 200, 262, 262, .031), (290, 208, 290, 256, .026), (320, 218, 322, 252, .02), (356, 228, 354, 246, .013)]
    A, I = (209, 264.5, 0), (0, -1, 0); [g.slab(q, -w, w, 'gun_black', 0) for q, w in (([(127, 240), (185, 248), (185, 257), (127, 253)], .0335), ([(59, 228), (119, 240), (119, 251), (59, 239)], .031))]; socket(g, A, I, [loft(g, hull, 'gun_green', p=4), g.slab([(191, 241), (239, 247), (239, 261), (191, 257)], -.0325, .0325, 'gun_black', 0)], 10); microcell(g, A, I)
    g.handling = dict(feed=dict(kind='magazine', piece='cell', way=cell_way(g, I), grab=(209, 270), pull=True), trigger=dict(pivot=(62, 240), turn=14)); loft(g, [(180, 176, 180, 198, .012), (196, 175, 196, 202, .022), (230, 175, 230, 208, .029), (270, 178, 268, 214, .029), (305, 185, 300, 221, .025), (330, 199, 326, 228, .02), (352, 211, 346, 236, .015), (366, 219, 362, 241, .0115)], 'gun_bright', p=2.6, steps=4)
    g.slab([(296, 181), (337, 183), (329, 192), (326, 202), (306, 204)], -.0035, .0035, 'gun_chrome', .0012); g.slab([(196, 164), (208, 161), (214, 176), (196, 182)], -.008, .008, 'gun_chrome', .002)
    for f in (1, -1): hose(g, [(186, 192, f * .031), (215, 195, f * .034), (250, 203, f * .033), (290, 215, f * .028), (330, 226, f * .02)], 2.6, 'gun_dark', 8, 5); hose(g, [(18, 163, f * .018), (52, 172, f * .032), (100, 179, f * .0355), (180, 191, f * .0355), (240, 203, f * .034), (292, 215, f * .028)], 4.4, 'gun_tan', 8, 5)
    loft(g, [(30, 156, 30, 174, .02), (60, 158, 60, 182, .031), (130, 166, 130, 190, .031), (184, 178, 184, 196, .028)], 'gun_plate', p=4, steps=2)
    for z in (.0215, -.0215): tank(g, (160, 172), (50, 159), 16, z)
    tank(g, (175, 136), (62, 128), 15, 0); [g.slab([(x, 122), (x + 11, 123), (x + 12, 186), (x + 1, 184)], -.036, .036, 'gun_black', .002) for x in (62, 118)]; [g.slab([(x + 1.5, 130), (x + 9, 131), (x + 10, 176), (x + 2.5, 175)], -.0375, .0375, 'gun_plate', .0008) for x in (62, 118)]
    [hose(g, q, 3, 'gun_bright', 8, 6) for q in ([(166, 172, .0215), (175, 180, .026), (172, 190, .031)], [(166, 172, -.0215), (175, 180, -.026), (172, 190, -.031)], [(177, 137, 0), (188, 148, 0), (198, 164, 0), (208, 172, 0)])]
    # side dressing
    g.on([(58, 205), (120, 212), (120, 252), (58, 240)], .031, .0045, 'gun_plate', .001); cross(g, 62, 209, 116, 238, .0355, 6, 'gun_steel', 1.3, .11); g.on([(126, 196), (186, 205), (186, 258), (126, 254)], .0335, .0018, 'gun_olive', .001); [g.on(box(130, 200 + i * 17, 182, 207 + i * 17, .15), .0353, .0024, 'gun_brass', .0008) for i in range(3)]; [g.line((132, 210.5 + i * 17), (181, 217.5 + i * 17), .0353, wide=2.6) for i in range(2)]
    g.disc(215, 222, 11, .033, .0045, 'gun_plate', 24); g.disc(215, 222, 8, .0375, .002, 'gun_brass', 20); g.disc(215, 222, 3, .0395, .001, 'gun_dark', 12); g.on([(248, 219), (270, 222), (269, 243), (248, 240)], .031, .0035, 'gun_steel', .001); [g.line((252, 226 + i * 6), (266, 228 + i * 6), .0345, wide=2.4) for i in range(3)]; g.on([(276, 220), (300, 226), (300, 246), (276, 244)], .0265, .002, 'gun_black', .001); g.on([(190, 240), (240, 246), (240, 262), (190, 258)], .0325, .002, 'gun_plate', .001); g.text('TURBO', (194, 253), 6.5, .0345, 'gun_tan', .0004, -6)
    g.on([(24, 176), (54, 181), (54, 198), (24, 196)], .0255, .008, 'gun_plate', .0012); [g.ball((31 + i * 8, 186 + i), 2.3, c, z) for i, c in enumerate(('gun_lamp', 'gun_amber', 'gun_glow')) for z in (.034, -.034)]
    for a, b, z in ((62, 210, .0355), (116, 217, .0355), (116, 246, .0355), (130, 249, .0353), (182, 253, .0353), (235, 210, .033), (236, 253, .0345), (296, 241, .0285), (100, 192, .034)): g.screw(a, b, z, 2.8)
    for z in (.012, -.012): g.round((224, 262), (262, 266), [(0, 7), (.08, 10.5), (.4, 10.5), (.45, 9), (.6, 9), (.65, 10.5), (.94, 10.5), (1, 7)], 'gun_steel', z, 22)
    g.slab([(282, 250), (312, 252), (316, 272), (306, 270), (296, 264), (280, 262)], -.008, .008, 'gun_plate', .002); g.slab([(330, 240), (364, 244), (352, 254), (344, 260), (336, 252)], -.007, .007, 'gun_black', .002); g.slab([(62, 243), (130, 256), (180, 260), (191, 266.6), (150, 264), (70, 252)], -.02, .02, 'gun_black', .002)
    # grip
    loft(g, [(17, 196, 51, 196, .0155), (17, 212, 51, 212, .0165), (18, 230, 51, 234, .0165), (14, 246, 50, 254, .0165), (22, 256, 50, 262, .013)], 'gun_rubber', p=3); [g.on([(21, 208 + i * 8), (46, 209 + i * 8), (46, 212 + i * 8), (21, 211 + i * 8)], .0155, .0022, 'gun_plate', .0005) for i in range(5)]; hose(g, [(50, 252, 0), (62, 258, 0), (74, 256, 0), (78, 246, 0)], 2.6, 'gun_black', 8, 5)
    with g.piece('trigger'): loft(g, [(57, 230, 67, 230, .0036), (58, 240, 66, 240, .004), (59, 248, 64, 248, .004), (62, 254, 65, 254, .0035)], 'gun_steel', p=3, steps=2)
    # handle
    loft(g, [(157, 104, 163, 120, .010), (166, 98, 172, 125, .0145), (190, 95, 192, 124, .0155), (214, 95, 213, 121, .0145), (226, 101, 222, 116, .010)], 'gun_rubber', p=2.4, steps=4); [g.round((172 + i * 9, 110 - i * .4), (175 + i * 9, 110 - i * .4), [(0, 15.2), (1, 15.2)], 'gun_dark', flat=.6, n=26) for i in range(5)]; hose(g, [(222, 107, 0), (238, 110, 0), (249, 121, 0), (257, 138, 0), (266, 158, 0), (277, 180, 0)], 4.6, 'gun_plate', 10, 6); hose(g, [(222, 107, .007), (237, 113, .007), (246, 124, .007), (253, 140, .007), (262, 160, .007), (272, 181, .007)], 1.8, 'gun_steel', 8, 5); g.round((273, 172), (281, 188), [(0, 7), (.5, 9), (1, 9)], 'gun_steel', n=18)
    # barrel, rings, claws
    g.round((344, 226), (484, 256), [(0, 13), (.12, 12), (.14, 9.5), (.5, 9), (.52, 10.5), (.6, 10.5), (.62, 9), (.88, 9), (.9, 12), (.98, 12), (1, 9)], 'gun_chrome', n=30); g.round((350, 236), (446, 257), [(0, 6), (.95, 5), (1, 3)], 'gun_black', n=16)
    g.round((478, 255), (538, 267), [(0, 8), (1, 8)], 'gun_dark', n=22); [g.round((x, 255 + (x - 480) * .19), (x + 14, 257.6 + (x - 480) * .19), [(0, 10), (.15, 13), (.85, 13), (1, 10)], 'gun_rust', n=30) for x in (486, 503, 521)]; g.round((537, 266.5), (541, 267.3), [(0, 7), (1, 5)], 'gun_glow', n=18)
    g.round((452, 249), (476, 254), [(0, 13), (.1, 16), (.9, 16), (1, 13)], 'gun_plate', n=30); bolts(g, (476, 254), (479, 254.6), 13, 8, 2)
    claw(g, [(628, 275), (598, 253), (565, 235), (530, 222), (500, 214), (473, 208)], [(622, 278), (596, 265), (562, 250), (528, 242), (500, 240), (478, 244)], .0075, 'gun_green', 0); g.slab([(445, 232), (474, 226), (476, 210), (500, 218), (492, 242), (476, 248), (448, 244)], -.011, .011, 'gun_plate', .003)
    for z in (.016, -.016):
        claw(g, [(630, 288), (600, 285), (565, 282), (530, 280), (500, 278), (480, 270)], [(626, 297), (600, 301), (565, 304), (530, 304.5), (500, 304), (470, 299)], .007, 'gun_bright', z); claw(g, [(630, 286), (600, 281), (570, 277), (545, 275), (520, 274)], [(628, 291), (600, 289), (570, 287), (545, 286), (520, 284)], .009, 'gun_green', z)
        g.slab(curve([(440, 260), (470, 258), (482, 266), (502, 278), (502, 303), (480, 303), (468, 298), (458, 298), (465, 284), (458, 274), (446, 272)], 3, True, (0, 1, 4, 7, 10)), z - .006, z + .006, 'gun_bright', .0022); g.slab([(450, 252), (476, 256), (474, 272), (450, 268)], z - .0045 - (.004 if z > 0 else 0), z + .0045 + (.004 if z < 0 else 0), 'gun_plate', .001)
    made.append(g)

# YK42B pulse rifle: a finned barrel, insulators above and below, a stock of bent rod.
def make_pulse_rifle():
    g = Rifle('pulse_rifle', 397, 1.1, (246, 250), False, 9.6); ax = lambda x: 178 + (x - 100) * .1745; A = lambda x, d=0: (x + d * .17, ax(x) + d)
    g.round(A(98), A(205), [(0, 11), (.02, 16), (.08, 19), (.16, 19), (.17, 17.5), (.2, 17.5), (.21, 19.5), (.3, 19.5), (.31, 18), (.34, 18), (.35, 20), (.5, 20.5), (.51, 18.5), (.54, 18.5), (.55, 21), (.72, 22), (.73, 19.5), (.77, 19.5), (.78, 23), (1, 25)], 'gun_chrome', n=36); g.round(A(96), A(100), [(0, 9), (1, 12)], 'gun_dark', n=24); bolts(g, A(100), A(97), 12.5, 6, 2)
    M, I = (*A(228, 2), -.0505), (0, 0, 1); core = g.round(A(200), A(254), [(0, 24), (.05, 29), (.45, 30), (.48, 28), (.54, 28), (.57, 30), (.95, 28), (1, 24)], 'gun_plate', n=40); socket(g, M, I, [core], 10); microcell(g, M, I, (-.17, 1, 0)); g.round(A(252), A(308), [(0, 21), (.05, 24), (.16, 24), (.18, 22.5), (.24, 22.5), (.26, 24), (.92, 23), (1, 19)], 'gun_chrome', n=36); g.round(A(304), A(340), [(0, 17), (.05, 18.5), (.95, 17.5), (1, 15)], 'gun_yellow', n=36); [g.round(A(x), A(x + 3), [(0, 18.8), (1, 18.6)], 'gun_dark', n=36) for x in (312, 321, 330)]
    g.round(A(336), A(480), [(0, 14.5), (.35, 13), (.36, 11.5), (.95, 9.5), (1, 8)], 'gun_grey', n=30); [g.round(A(388 + i * 6.1), A(391 + i * 6.1), [(0, 15.4 - i * .12), (.25, 16.6 - i * .12), (.75, 16.6 - i * .12), (1, 15.4 - i * .12)], 'gun_black', n=28) for i in range(14)]
    g.round(A(466), A(618), [(0, 7.5), (.05, 9), (.08, 9), (.09, 7.5), (.14, 9), (.25, 14), (.36, 17.5), (.48, 19), (.62, 19), (.76, 17.5), (.88, 15.5), (.95, 14), (.96, 12.5), (1, 12)], 'gun_grey', n=36); g.round(A(612), A(629), [(0, 10), (.45, 9.5), (.75, 7), (1, 1)], 'gun_lamp', n=26); g.round(A(610), A(617), [(0, 14.2), (.8, 13.4), (1, 11)], 'gun_steel', n=30)
    for f in (1, -1): hose(g, [(*A(505, 8), f * .0265), (*A(540, 9), f * .032), (*A(580, 8), f * .0292), (*A(606, 6), f * .0245)], 2, 'gun_steel', 8, 4)
    # insulators
    def insulator(a, b):
        q = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t); g.round(q(-.12), q(.95), [(0, 17), (1, 4)], 'gun_dark', n=24); g.round(q(-.1), q(.02), [(0, 23), (.8, 23), (1, 20)], 'gun_steel', n=30)
        for i in range(7): t = .04 + i * .112; r = 22.5 - i * 2.35; g.round(q(t), q(t + .1), [(0, r * .86), (.2, r * .97), (.45, r), (.75, r * .95), (1, r * .8)], 'hilt_cream' if i % 2 else 'gun_white', n=28)
        g.round(q(.82), q(1), [(0, 6), (.2, 6), (.25, 4), (.55, 4), (.6, 5.5), (.9, 5.5), (1, 3)], 'gun_steel', n=16)
    insulator((208, 176), (205.5, 114)); insulator((197, 218), (180, 277))
    # rail under the receiver
    loft(g, [(72, 187, 70, 192, .006), (110, 193, 108, 201, .010), (170, 204, 168, 219, .013), (230, 218, 228, 235, .0135), (300, 230, 298, 242, .012), (392, 238, 390, 246, .009)], 'gun_rust', p=4, steps=2); g.slab([(290, 231), (370, 234), (394, 240), (368, 244), (300, 240)], -.0135, .0135, 'gun_steel', .002); g.slab([(228, 214), (300, 226), (298, 238), (228, 234)], -.0175, .0175, 'gun_plate', .0025)
    [g.screw(x, y, .0175, 3) for x, y in ((236, 225), (290, 232))]; [g.screw(x, y, .0118, 2.6) for x, y in ((128, 204), (160, 211))]
    # knobs on top, a dial, a readout
    for x, h in ((273, 26), (297, 25), (313, 21)): g.round(A(x + 2, -14), A(x + 2, -h - 1), [(0, 4), (1, 4)], 'gun_steel', n=14); g.round(A(x + 1.5, -h + 2), A(x + 1, -h - 8), [(0, 5), (.15, 6.2), (.85, 6.2), (1, 5)], 'gun_black', n=18)
    for f in (1, -1): hose(g, [(*A(232, -20), f * .034), (*A(240, -20), f * .0405), (*A(256, -18), f * .041), (*A(272, -14), f * .037), (*A(292, -9), f * .041), (*A(306, -5), f * .037), (*A(314, -4), f * .029)], 2.4, 'gun_copper', 8, 5); hose(g, [(*A(112, 10), f * .031), (*A(150, 13), f * .033), (*A(190, 14), f * .038), (*(A(222, 8) if f > 0 else A(207, 14)), f * (.05 if f > 0 else .036))], 2.2, 'gun_rubber', 8, 5)
    g.sides = (1,); g.disc(*A(228, 2), 10.5, .047, .008, 'gun_steel', 24); g.disc(*A(228, 2), 8, .055, .001, 'gun_glass', 20); g.line(A(228, 2), A(233, -3), .0559, 'gun_lamp', 1.6); g.sides = (1, -1) # the cell has the other side
    g.on([A(262, -7), A(294, -7), A(294, 7), A(262, 7)], .038, .006, 'gun_black', .001); [g.ball(A(268 + i * 7, 0), 2.3, c, z) for i, c in enumerate(('gun_glow', 'gun_glow', 'gun_amber', 'gun_lamp')) for z in (.0443, -.0443)]; g.text('YK42B', (*A(346, 4),), 7, .0222, 'gun_white', .0008, -10)
    # grip, trigger, guard
    loft(g, [(224, 226, 256, 232, .0145), (226, 240, 252, 238, .0165), (229, 256, 258, 250, .0175), (237, 272, 267, 261, .0175), (246, 281, 277, 271, .017), (266, 285, 279, 275, .014)], 'gun_grip', p=2.8, n=32); [hose(g, [(231 + i * 7, 246 + i * .5, f * .0172), (238 + i * 7, 260 - i, f * .0182), (248 + i * 6.5, 273 - i * 2, f * .0175)], 1.3, 'gun_dark', 6, 4) for i in range(4) for f in (1, -1)]
    with g.piece('trigger'): loft(g, [(266, 224, 277, 225, .0036), (267, 232, 276, 233, .004), (270, 243, 276, 243, .0045), (275, 254, 280, 253, .0035)], 'gun_steel', p=3, steps=3)
    hose(g, [(262, 252, 0), (272, 264, 0), (284, 262, 0), (285, 248, 0), (282, 234, 0)], 2.6, 'gun_black', 8, 6)
    g.handling = dict(feed=dict(kind='magazine', piece='cell', way=cell_way(g, I), grab=(*A(228, 2), -58), pull=True), trigger=dict(pivot=(271, 232), turn=14))
    # stock of bent rod with a canvas pad
    W = .021
    hose(g, [(176, 176, 0), (164, 164, 0), (150, 158, 0), (110, 151, 0), (72, 147.5, 0), (61, 147.5, 0), (57.5, 151, 0), (58, 166, 0), (62, 182, 0), (65, 200, 0), (65.5, 214, 0), (60, 222, 0), (46, 235, 0), (35, 245, 0), (31, 244, 0), (29, 232, 0), (26, 214, 0), (18, 198, 0), (12.5, 184, 0), (15, 179.5, 0), (30, 179.5, 0), (70, 184, 0), (110, 194, 0), (170, 207, 0)], 3.4, 'gun_rust', 10, 4)
    for f in (1, -1): hose(g, [(178, 178, f * .012), (168, 168, f * .012), (154, 162, f * .014), (110, 158, f * W), (72, 160, f * W), (61, 170, f * W), (62, 186, f * W), (76, 189, f * W), (112, 194, f * .018), (160, 204, f * .010)], 2.8, 'gun_rust', 9, 4)
    [g.round((x, y), (x, y + .1), [(0, .1), (1, .1)], 'gun_rust') for x, y in ()]; [hose(g, [(x, y, -W), (x, y, W)], 2.8, 'gun_rust', 9, 1) for x, y in ((62, 184), (63, 168))]
    loft(g, [(12, 182, 24, 216, .013), (22, 183, 32, 211, .021), (36, 180, 42, 205, .0225), (50, 170, 54, 194, .0225), (59, 160, 66, 188, .02)], 'gun_yellow', p=2.6, steps=4, n=32); [hose(g, [(x, y, -w), (x + 1, y - 1, -w * .6), (x + 1, y - 1, w * .6), (x, y, w)], 1.2, 'gun_leather', 6, 3) for x, y, w in ((25, 184, .017), (52, 170, .019))]
    [g.line((26 + i * 11, 188 - i * 4), (32 + i * 11, 206 - i * 5), .0222, 'gun_leather', 1.4, .0009) for i in range(4)]
    made.append(g)

# M72 gauss rifle: seven coils, three prongs, wood at the butt, grip and fore-end.
def make_m72_gauss_rifle():
    g = Rifle('m72_gauss_rifle', 392, 1.1, (113, 226), False, .6)
    loft(g, [(37, 168, 10, 233, .017), (44, 167, 24, 234, .0215), (62, 169, 52, 227, .0225), (84, 171, 80, 217, .021), (104, 174, 103, 208, .018), (116, 176, 116, 204, .016)], 'gun_wood', p=3, steps=5, n=36); loft(g, [(35, 169, 9, 233, .0195), (39, 168, 14, 234, .0195)], 'gun_rubber', p=3.4, steps=1, n=36); g.screw(92, 192, .0193, 3.4)
    loft(g, [(114, 208, 130, 219, .0125), (106, 222, 125, 229, .015), (96, 236, 117, 243, .0165), (87, 249, 111, 258, .0165), (82, 259, 107, 270, .0155), (85, 268, 101, 274, .011)], 'gun_wood', p=2.6, steps=4, n=32); g.screw(108, 232, .0149, 3); g.screw(97, 256, .0162, 3)
    g.round((106, 188), (140, 185), [(0, 21), (.05, 27), (.3, 30), (.34, 27), (.5, 27), (.54, 31), (.95, 32), (1, 28)], 'gun_black', n=36, flat=.8); bolts(g, (108, 188), (105, 188.2), 21, 8, 2.2, start=.39)
    body = [loft(g, [(133, 146, 133, 216, .021), (150, 142, 150, 222, .026), (200, 146, 200, 218, .026), (226, 152, 226, 212, .024)], 'gun_steel', p=4, steps=2)]
    for x, t, b in ((141, 131, 226), (165, 126, 224), (187, 133, 216)): body.append(g.slab(curve([(x - 5 + 7, t), (x + 5 + 7, t), (x + 5, (t + b) / 2), (x + 5, b), (x - 5, b), (x - 5, (t + b) / 2)], 3, True, (0, 1, 3, 4)), -.030, .030, 'gun_black', .003)); g.on([(x - 1.5 + 5, t + 8), (x + 1.5 + 5, t + 8), (x + 2, (t + b) / 2), (x + 2, b - 8), (x - 2, b - 8), (x - 2, (t + b) / 2)], .03, .0018, 'gun_steel', .0006)
    for x in (155, 178): [g.round((x + 5, 136), (x - 1, 208), [(0, 5), (.05, 6.5), (.95, 6.5), (1, 5)], 'gun_chrome', z, 18) for z in (.022, -.022)]
    g.slab([(148, 126), (205, 127), (216, 140), (222, 152), (146, 150)], -.017, .017, 'gun_plate', .003); g.slab([(128, 197), (206, 192), (206, 202), (128, 207)], -.0325, .0325, 'gun_steel', .002); [g.screw(x, 201 - (x - 135) * .06, .0325, 3) for x in (135, 154, 176, 198)]
    g.round((172, 128), (195, 109), [(0, 11), (.1, 12), (.5, 11), (.55, 9), (.7, 9), (.75, 10.5), (.95, 10), (1, 7)], 'gun_chrome', n=26); g.round((192, 111), (197, 107), [(0, 6), (1, 5)], 'gun_glass', n=18); hose(g, [(180, 122, 0), (198, 127, 0), (212, 134, 0), (221, 146, 0), (222, 156, 0)], 4.6, 'gun_rubber', 10, 6); g.round((220, 137), (237, 137), [(0, 7), (.1, 9), (.8, 9), (1, 7)], 'gun_chrome', n=22); g.slab([(218, 142), (232, 142), (232, 156), (218, 154)], -.007, .007, 'gun_plate', .0015); g.round((236, 137), (239, 137), [(0, 6), (1, 5.4)], 'gun_glass', n=18)
    g.round((200, 182), (556, 179), [(0, 24), (1, 26)], 'gun_black', n=32)
    for x0, x1, r in ((203, 228, 23), (226, 262, 31), (262, 302, 32), (303, 344, 34), (346, 390, 35), (391, 438, 37), (444, 498, 39.5), (503, 556, 40.5)): # coils: a bright toothed rim, then a dark dome
        y = lambda x: 181.7 - (x - 200) * .0085; w = x1 - x0; g.round((x0, y(x0)), (x0 + w * .3, y(x0)), [(0, r * .8), (.1, r * .93), (.35, r * .98), (.9, r * .98), (1, r * .9)], 'gun_bright', n=44); g.round((x0 + w * .27, y(x0)), (x1, y(x1)), [(0, r * .9), (.05, r * .985), (.2, r), (.45, r * .985), (.68, r * .93), (.85, r * .85), (.96, r * .74), (1, r * .66)], 'gun_grey', n=44)
        if x0 > 210: [g.round((x0 + w * .05, y(x0) + r * .945 * math.cos(d)), (x0 + w * .25, y(x0) + r * .945 * math.cos(d)), [(0, 2), (1, 2)], 'gun_dark', r * .945 * math.sin(d) * g.m, 5) for d in [i * math.tau / 18 for i in range(18)]]; g.round((x0 + w * .52, y(x0)), (x0 + w * .57, y(x0)), [(0, r * .985), (.5, r * 1.0), (1, r * .985)], 'gun_dark', n=44)
    [hose(g, [(236, 181 + math.cos(q) * 27, math.sin(q) * 27 * g.m), (540, 179 + math.cos(q) * 31, math.sin(q) * 31 * g.m)], 2.6, 'gun_copper', 8, 1) for q in (.9, 2.24, 4.04, 5.38)]
    # muzzle: a hollow mouth and three prongs
    g.round((552, 179), (566, 179), [(0, 29), (.5, 27), (.6, 24), (1, 22)], 'gun_plate', n=36); g.round((560, 179), (567, 179), [(0, 14), (1, 14)], 'gun_dark', n=26); g.round((560, 180), (590, 180.5), [(0, 5), (.6, 5), (.65, 7), (.85, 7), (1, 4)], 'gun_steel', n=18); g.round((589, 180.5), (592, 180.5), [(0, 4), (1, 3)], 'gun_glass', n=14)
    for (c, s), y in (((1, 0), 0),): loft(g, [(546, 154, 546, 172, .013), (580, 154, 580, 173, .011), (606, 156, 606, 172, .008), (626, 162, 626, 167, .003)], 'gun_bright', p=2.6, steps=4)
    for f in (1, -1): loft(g, [(546, 184, 546, 202, .010), (585, 185, 585, 203, .009), (612, 186, 612, 200, .006), (629, 183, 629, 190, .002)], 'gun_steel', f * .021, 2.6, 24, 4); g.screw(560, 192, .031, 2.8)
    # fore-end, magazine, bits
    loft(g, [(188, 183, 188, 214, .030), (198, 177, 198, 220, .044), (214, 175, 214, 221, .047), (227, 180, 227, 221, .045), (242, 198, 240, 218, .036), (253, 208, 250, 215, .018)], 'gun_wood', p=3, steps=4, n=34); g.screw(212, 200, .0468, 3.2)
    g.slab([(210, 216), (228, 218), (227, 237), (214, 234)], -.007, .007, 'gun_black', .0018); g.screw(220, 228, .007, 3)
    body.append(g.slab([(134, 206), (190, 206), (186, 224), (172, 238), (158, 250), (146, 246), (138, 226)], -.023, .023, 'gun_steel', .0018)); g.on([(146, 212), (176, 212), (166, 230), (150, 236)], .023, .002, 'gun_chrome', .0012); g.text('M72', (151, 234), 6, .0255, 'gun_dark', .0007, 0)
    # the magazine leans forward a little; its foot is the big black shoe
    g.cut(body, lambda: g.slab([(140.8, 209), (173.6, 209), (186.2, 272), (153.4, 272)], -.0184, .0184, 'gun_dark', 0))
    with g.piece('magazine'):
        m = g.slab([(142, 212.6), (173, 212.6), (183.4, 264.6), (152.8, 267.4)], -.017, .017, 'gun_plate', .0012); g.cut([m], lambda: g.slab([(144.5, 205), (169.5, 205), (171, 217), (146, 217)], -.0056, .0056, 'gun_dark', 0)); [g.slab([(145, 210), (163, 210), (163.6, 213.4), (145.6, 213.4)], z - .0014, z + .0014, 'gun_steel', .0004) for z in (.0053, -.0053)]
        [g.line((145 + i * 8, 217), (154 + i * 8, 262), .017, wide=2.4) for i in range(4)]; g.slab([(125, 264), (152, 253), (187, 268), (187, 273), (150, 294), (125, 283)], -.021, .021, 'gun_black', .003); g.on([(134, 268), (152, 261), (176, 270), (150, 284), (134, 278)], .021, .0016, 'gun_plate', .0008); g.slab([(176, 240), (200, 243), (196, 250), (184, 256), (176, 254)], -.01, .01, 'gun_chrome', .002); g.screw(150, 272, .0226, 3.4)
    with g.piece('round'): g.round((146.4, 212.4), (161, 212.4), [(0, 1.9), (.04, 2.2), (.1, 2.2), (.14, 1.8), (.2, 2.2), (1, 2.1)], 'gun_brass', n=14); g.round((160.6, 212.4), (169, 212.4), [(0, 1.7), (.3, 1.7), (.4, .9), (.8, .8), (1, .1)], 'gun_steel', n=12)
    # the charging handle: a cross bar behind the receiver, above the butt, on a rod that runs into the works
    with g.piece('bolt'):
        g.round((101, 163.6), (152, 163.6), [(0, 3), (1, 3)], 'gun_steel', n=16); g.slab([(97.4, 160.4), (103.6, 160), (105, 162), (105, 166), (103, 167.2), (98.4, 167)], -.024, .024, 'gun_black', .0016); [bar(g, (97.6, 163.8, z), (1, 0, 0), (0, 1, 0), -.8, 1.5, 4.6, 1, 'gun_plate', .0003) for z in (-.021, -.0175, -.014, .014, .0175, .021)]
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(16.4, 82), grab=(156, 278)), work=dict(piece='bolt', name='charging handle', way=(-26, 0), grab=(101, 163.6, -20), springs=True, chambers=True), trigger=dict(pivot=(134, 221), turn=14), round=True)
    hose(g, [(126, 224, 0), (124, 240, 0), (133, 249.5, 0), (144, 242, 0)], 2.5, 'gun_black', 8, 6)
    with g.piece('trigger'): loft(g, [(130, 208, 138, 208, .0036), (130, 220, 138, 222, .004), (130, 231, 136, 232, .004), (127, 240, 131, 241, .0035)], 'gun_steel', p=3, steps=2);
    for f in (1, -1): hose(g, [(132, 170, f * .024), (142, 160, f * .035), (168, 158, f * .036), (196, 164, f * .034), (214, 170, f * .03)], 2.4, 'gun_rubber', 8, 5)
    made.append(g)

def trough(g, a, b, r, way):
    """What a round thing from a to b sweeps through as it is taken out along way (x, y on the page, z in millimetres)."""
    d = math.hypot(b[0] - a[0], b[1] - a[1]); nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d; h, z = way[0] * nx + way[1] * ny, way[2] * .001 / g.m; k = math.atan2(z, h); n = 18; ring_ = [(r * math.cos(k + math.pi / 2 + i * math.pi / n), r * math.sin(k + math.pi / 2 + i * math.pi / n)) for i in range(n + 1)]; ring_ += [(h - u, z - v) for u, v in ring_]
    bm = bmesh.new(); R = [[bm.verts.new(g.at(p[0] + nx * u, p[1] + ny * u, v * g.m)) for u, v in ring_] for p in (a, b)]; c = len(ring_); [bm.faces.new((R[0][i], R[0][(i + 1) % c], R[1][(i + 1) % c], R[1][i])) for i in range(c)]; bm.faces.new(R[0]); bm.faces.new(R[1]); return g.add(bm, 'gun_dark')
def flamer(g, better):
    """The rear two thirds are the same on both flamers."""
    m = g.m; hump = 8 if better else 0
    loft(g, [(350, 180, 350, 243, .022), (374, 180, 374, 248, .027), (404, 184, 404, 251, .031), (440, 186, 440, 257, .032), (500, 190, 500, 261, .032), (556, 197, 556, 262, .03), (570, 200, 570, 258, .024)], 'flamer_brown', p=5, steps=2)
    top = g.slab([(372, 158), (412, 152), (470, 158), (562, 178), (562, 200), (420, 190), (372, 190)], -.018, .018, 'gun_black', .004); g.round((466, 188), (564, 195), [(0, 6), (.05, 8), (1, 8)], 'gun_black', .022, 20); g.round((466, 188), (564, 195), [(0, 6), (.05, 8), (1, 8)], 'gun_black', -.022, 20)
    # fuel flask: it lies in a trough and is lifted out up and to the left, valve and all; the pipe with its coupling stays
    a, b = (452, 160), (570, 176); q = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t); out = (5.6, -41.5, 58); g.cut([top], lambda: trough(g, q(-.065), q(1.2), 14.7, out))
    with g.piece('tank'):
        g.round(a, b, [(0, 6), (.03, 10.5), (.06, 12.5), (.94, 12.5), (.98, 9), (1, 5)], 'copper_bright', n=34)
        for t in (.05, .33, .78): g.round(q(t), q(t + .04), [(0, 13.2), (.2, 14), (.8, 14), (1, 13.2)], 'gun_steel', n=34)
        g.round(q(-.05), q(.03), [(0, 5), (.3, 7), (1, 7)], 'gun_black', n=20); g.round(q(.97), q(1.03), [(0, 6), (1, 6)], 'gun_steel', n=16)
        hose(g, [(550, 170, 0), (558, 164, 0), (570, 162, 0), (581, 161, 0)], 4.6, 'gun_plate', 10, 5); g.ball((581, 161), 5.4, 'gun_steel'); g.round((561, 163), (561, 176), [(0, 4), (1, 4)], 'gun_steel', n=12)
    g.round(q(1.035), q(1.13), [(0, 6.6), (.1, 7.8), (.45, 7.8), (.5, 6.4), (1, 6)], 'gun_chrome', n=22); g.round(q(1.03), q(1.04), [(0, 4.6), (1, 4.6)], 'gun_dark', n=16)
    g.handling = dict(feed=dict(kind='magazine', piece='tank', way=out, grab=(512, 160, 14), pull=True), trigger=dict(pivot=(551, 265), turn=14))
    # the copper hose behind
    hose(g, [(578, 177, 0), (589, 177.5, 0), (603, 175.5, 0), (618, 180, 0), (625.5, 192, 0), (626, 210, 0), (624, 228, 0), (614, 239.5, 0), (600, 239, .004), (586, 229, .01), (574, 221, .012)], 4.6, 'copper_bright', 12, 6); g.round((552, 217), (578, 222), [(0, 8), (.1, 9.5), (.45, 9.5), (.5, 7.5), (.6, 7.5), (.65, 8.8), (.95, 8.4), (1, 6)], 'gun_chrome', .012, 22); g.slab([(548, 208), (562, 208), (562, 230), (548, 228)], -.026, .026, 'gun_black', .002)
    for f in (1, -1): hose(g, [(498, 177, f * .0186), (495, 184, f * .031), (496, 196, f * .0345), (501, 210, f * .034)], 3, 'gun_chrome', 9, 5); hose(g, [(546, 183.4, f * .0186), (543, 190, f * .031), (546, 202, f * .034), (552, 214, f * .033)], 3, 'gun_chrome', 9, 5); [g.ball(p, 4.6, 'gun_steel', f * .033) for p in ((501, 211), (552, 215))]; [g.ball(p, 3.5, 'gun_chrome', f * .0186) for p in ((498, 177), (546, 183.4))]
    # louvres, mesh, plates
    g.on([(412, 193), (482, 197), (480, 250), (410, 246)], .031, .0024, 'iron_brown', .0012); [g.on([(434 + i * 14, 199 + i), (440 + i * 14, 199.4 + i), (438 + i * 14, 229 + i), (431 + i * 14, 228.6 + i)], .0334, .0024, 'copper_bright', .0009) for i in range(4)]; [g.on([(441.5 + i * 14, 200 + i), (444.5 + i * 14, 200.2 + i), (442 + i * 14, 230 + i), (439 + i * 14, 229.8 + i)], .0333, .0008, 'gun_dark', .0002) for i in range(4)]
    g.on([(486, 221), (546, 226), (546, 253), (484, 250)], .0315, .003, 'gun_plate', .001); cross(g, 488, 225, 543, 248, .0345, 6, 'gun_steel', 1.3, .05); g.on([(504, 204), (540, 207), (540, 217), (504, 214)], .0315, .002, 'gun_black', .0008); [g.ball((511 + i * 11, 210 + i * .8), 2.4, c, z) for i, c in enumerate(('gun_glow', 'gun_amber', 'gun_lamp')) for z in (.0337, -.0337)]
    for a, b, z in ((416, 198, .0334), (417, 241, .0334), (474, 245, .0334), (490, 226, .0345), (541, 230, .0345), (560, 240, .0295), (560, 203, .0290)): g.screw(a, b, z, 2.8)
    # the slanting lever, rail and clutter on top
    for f in (1, -1): g.slab([(420, 156), (430, 154), (434, 160), (404, 202), (388, 204), (386, 198)], f * .024, f * .0335, 'gun_plate', .0022); g.screw(395, 199, .0335, 3.2); g.screw(425, 160, .0335, 3); hose(g, [(428, 160, f * .027), (435, 163, f * .018), (438, 162, f * .004)], 3, 'gun_chrome', 8, 4)
    g.slab([(376, 158), (408, 158), (408, 180), (374, 184)], -.024, .024, 'gun_black', .003); g.slab([(382, 196), (402, 200), (400, 244), (378, 244)], -.0305, .0305, 'gun_black', .002)
    g.round((358, 148), (384, 151), [(0, 6), (.1, 8.5), (.9, 8.5), (1, 6)], 'gun_black', n=20); g.round((410, 148.6), (450, 151.2), [(0, 5), (.08, 7.5), (.92, 7.5), (1, 5)], 'gun_black', n=20); g.slab([(356, 150), (386, 153), (386, 164), (356, 162)], -.009, .009, 'gun_black', .002); g.slab([(410, 152), (445, 154), (445, 166), (410, 164)], -.009, .009, 'gun_plate', .002); g.round((400, 160), (418, 157), [(0, 4), (1, 4)], 'gun_steel', n=14)
    g.slab([(554, 199), (612, 205), (611, 214), (600, 230), (556, 226)], -.012, .012, 'gun_plate', .003); g.screw(604, 211, .012, 2.8)
    g.slab([(424, 254), (460, 256), (562, 256), (562, 267), (540, 270), (464, 270), (448, 262), (426, 259)], -.02, .02, 'gun_black', .003); [g.on(box(470 + i * 14, 261, 478 + i * 14, 267), .02, .0012, 'gun_plate', .0004) for i in range(5)]
    # carrying handle
    g.round((440, 101), (500, 108), [(0, 7), (.04, 10.5), (.94, 10.5), (1, 7)], 'gun_rubber', n=28); [g.round((446 + i * 7, 101.7 + i * .82), (449 + i * 7, 102 + i * .82), [(0, 11.2), (1, 11.2)], 'gun_dark', n=28) for i in range(8)]; hose(g, [(442, 101, 0), (430, 105, 0), (412, 114, 0), (393, 124, 0), (391, 130, 0), (394, 138, 0), (386, 145, 0), (370, 151, 0)], 4, 'gun_chrome', 10, 6); hose(g, [(496, 107, 0), (504, 110, 0), (506, 117, 0), (498, 125, -.002), (480, 138, -.009), (466, 150, -.020), (457, 163, -.0262), (453, 178, -.0245), (453, 194, -.022)], 4.3, 'gun_chrome', 10, 6); g.round((489, 107), (502, 109), [(0, 11), (.2, 11.5), (.9, 11.5), (1, 9)], 'gun_plate', n=26)
    # grip, trigger, guard
    loft(g, [(562, 240, 597, 240, .0145), (563, 256, 598, 256, .0165), (565, 274, 598, 276, .017), (560, 288, 598, 292, .017), (554, 297, 595, 300, .0165), (562, 303, 586, 304, .012)], 'gun_rubber', p=3); [hose(g, [(574 + i * 8, 250, f * .0163), (573 + i * 8, 275, f * .0172), (567 + i * 9, 297, f * .0165)], 1.5, 'gun_steel' if i == 1 else 'gun_plate', 6, 4) for i in range(3) for f in (1, -1)]
    hose(g, [(538, 266, 0), (536, 280, 0), (545, 289, 0), (562, 286, 0)], 2.4, 'gun_black', 8, 6)
    with g.piece('trigger'): loft(g, [(545, 255, 556, 255, .0036), (546, 264, 555, 265, .004), (549, 274, 555, 275, .0045), (545, 283, 549, 284, .0035)], 'gun_steel', p=3, steps=2)
def mouth(g, secs, mat, p=6):
    """An open hood of sheet metal through sections like those of a loft."""
    sg = lambda v: math.copysign(abs(v) ** (2 / p), v)
    def fn(u, v): t, y, b, d, w = secs[round(u * (len(secs) - 1))]; a = (v + .5 / 32) * math.tau; h = (1 - sg(math.cos(a))) / 2; return t + (b - t) * h, y + (d - y) * h, w * sg(math.sin(a))
    skin(g, fn, len(secs) - 1, 32, mat, .0035, True)
def burner(g, a, b, r):
    """The nozzle inside the hood, open at a."""
    q = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t); g.round(a, b, [(0, r * .72), (.04, r), (.3, r), (.34, r * .8), (.6, r * .8), (.64, r * 1.15), (1, r * 1.15)], 'gun_steel', n=28); g.round(q(-.03), q(.05), [(0, r * .6), (1, r * .6)], 'gun_dark', n=20); g.round(q(.36), q(.56), [(0, r * .9), (1, r * .9)], 'copper_bright', n=24)
def louvred(g, tops, bots, w, slots, mat='gun_grey'):
    loft(g, [(*a, *b, w) for a, b in zip(tops, bots)], mat, p=6, steps=1, n=36)

# Flambe 450.
def make_flamer():
    g = Rifle('flamer', 11, 1.0, (581, 262), True, 4); flamer(g, False)
    louvred(g, [(24, 130), (90, 137), (161, 146)], [(46, 188), (100, 190), (161, 197)], .03, 4); g.slab([(20, 127), (100, 134), (154, 143), (161, 150), (160, 158), (24, 141)], -.026, .026, 'gun_black', .003); mouth(g, [(10, 128, 36, 188, .0305), (27, 127, 52, 188.5, .0315)], 'gun_black'); g.on([(28, 140), (78, 146), (82, 187), (52, 185)], .0295, .0016, 'iron_brown', .0008)
    [g.on([(87 + i * 16, 153 + i * 1.6), (96 + i * 16, 154 + i * 1.6), (96 + i * 16, 183 + i * 1.3), (87 + i * 16, 182 + i * 1.3)], .0295, .0009, 'gun_dark', .0002) for i in range(4)]; [g.on([(96 + i * 16, 153.5 + i * 1.6), (99 + i * 16, 154 + i * 1.6), (99 + i * 16, 184 + i * 1.3), (96 + i * 16, 183 + i * 1.3)], .0293, .0036, 'gun_steel', .0008) for i in range(4)]
    g.on([(152, 150), (162, 152), (162, 198), (152, 197)], .0295, .003, 'gun_steel', .001); [g.screw(x, y, .0325, 2.6) for x, y in ((157, 157), (157, 191))]; [g.screw(x, y, .031, 2.6) for x, y in ((36, 146), (74, 150), (58, 181), (78, 182))]
    g.slab([(20, 131), (25, 131), (47, 186), (43, 186)], -.027, .027, 'gun_dark', .001); burner(g, (26, 158), (42, 159.5), 10); [hose(g, [(x, y, -.03), (x, y, .03)], 2.4, 'gun_steel', 8, 1) for x, y in ((22, 144), (34, 173))]
    g.round((160, 168), (292, 174), [(0, 13), (.05, 13), (.06, 9), (.3, 9), (.31, 12), (.36, 12), (.37, 9), (1, 9)], 'gun_chrome', n=28); g.round((160, 178), (288, 184), [(0, 5), (1, 5)], 'gun_black', n=16); g.round((198, 160), (222, 162), [(0, 5), (.1, 7), (.9, 7), (1, 5)], 'gun_black', n=18)
    helix(g, (212, 170.5), (276, 173.5), 13.5, 2.6, 1.6, 'copper_bright', per=16, n=8, start=2.6); hose(g, [(160, 176, .012), (168, 184, .014), (178, 184, .012), (190, 176, .013), (206, 164, .016), (214, 160, .012)], 2.6, 'copper_bright', 8, 5); hose(g, [(276, 164, .02), (284, 168, .024), (292, 172, .02)], 2.6, 'copper_bright', 8, 4)
    g.round((224, 151), (290, 156), [(0, 7), (.04, 9.5), (.2, 9.5), (.22, 8.5), (1, 8.5)], 'gun_chrome', n=28); g.round((222, 151), (237, 152), [(0, 6), (.1, 10), (.9, 10), (1, 8)], 'gun_black', n=26)
    g.slab([(276, 160), (284, 154), (292, 156), (292, 211), (300, 214), (352, 226), (352, 240), (300, 218), (280, 216), (277, 208)], -.03, .03, 'gun_black', .003); g.slab([(290, 194), (352, 186), (352, 244), (338, 238), (300, 218), (282, 214)], -.026, .026, 'gun_black', .004)
    g.round((286, 170), (376, 178), [(0, 14), (.03, 16), (.12, 16), (.14, 14.5), (.72, 14.5), (.73, 15.5), (.78, 15.5), (.8, 14.5), (1, 14.5)], 'gun_chrome', n=36); g.round((352, 176), (368, 177.4), [(0, 14.8), (.1, 15.6), (.9, 15.6), (1, 14.8)], 'copper_bright', n=36)
    for z in (.02, -.02): g.round((286, 199), (330, 203), [(0, 8), (.05, 10), (.2, 10), (.22, 8.8), (.7, 8.8), (.72, 9.6), (.95, 9.6), (1, 6)], 'gun_steel', z, 26); g.round((314, 201.5), (329, 203), [(0, 9.8), (.9, 9.8), (1, 7)], 'copper_bright', z, 26)
    g.slab([(347, 188), (374, 189), (374, 249), (350, 247)], -.031, .031, 'flamer_brown', .003); g.on([(352, 196), (357, 196), (358, 242), (353, 242)], .031, .002, 'gun_steel', .0006); [g.screw(366, y, .031, 2.8) for y in (196, 241)]; [g.line((361, 208 + i * 8), (371, 208.6 + i * 8), .031, wide=2.6, high=.0007) for i in range(4)]
    bolts(g, (278, 170), (274, 169.6), 11.5, 6, 2); g.text('FLAMBE 450', (424, 243), 5.5, .0337, 'gun_dark', .0006, -3); made.append(g)

# The improved flamer: a longer hood, a white mixing chamber and thick fuel lines.
def make_improved_flamer():
    g = Rifle('improved_flamer', 400, 1.0, (579, 262), True, 4); flamer(g, True)
    loft(g, [(32, 127, 34, 189, .0315), (60, 130, 60, 189.5, .032), (182, 146, 182, 191, .031)], 'gun_grey', p=5, steps=1, n=36); g.slab([(20, 124), (52, 124), (52, 130), (120, 133), (176, 138), (182, 144), (182, 152), (30, 136)], -.028, .028, 'gun_black', .003); mouth(g, [(11, 141, 11, 169, .020), (14, 133, 17, 179, .026), (22, 127, 25, 186, .030), (36, 127, 38, 189.3, .0325)], 'gun_black', 5); g.slab([(28, 130), (33, 130), (35, 187), (30, 187)], -.028, .028, 'gun_dark', .001); burner(g, (14, 156), (31, 157.5), 9); [hose(g, [(18, y, -.027), (18, y, .027)], 2.2, 'gun_steel', 8, 1) for y in (142, 171)]
    g.on([(34, 138), (90, 143), (92, 188), (36, 187)], .0317, .0014, 'iron_brown', .0008); [g.on([(107 + i * 17, 149 + i * 1.6), (117 + i * 17, 150 + i * 1.6), (117 + i * 17, 177 + i * 1.6), (107 + i * 17, 176 + i * 1.6)], .0312, .0012, 'gun_dark', .0002) for i in range(4)]; [g.on([(117 + i * 17, 149.5 + i * 1.6), (120 + i * 17, 150 + i * 1.6), (120 + i * 17, 178 + i * 1.6), (117 + i * 17, 177 + i * 1.6)], .031, .0042, 'gun_steel', .0008) for i in range(4)]
    g.on([(173, 146), (183, 147), (183, 193), (173, 192)], .031, .003, 'gun_steel', .001); [g.screw(x, y, .0331, 2.6) for x, y in ((40, 143), (84, 148), (42, 182), (86, 183))]; [g.screw(178, y, .034, 2.6) for y in (153, 187)]; g.on([(100, 145), (168, 152), (168, 155), (100, 148)], .031, .0016, 'gun_steel', .0005)
    g.round((180, 170), (222, 173), [(0, 13), (.12, 13), (.14, 9), (.7, 9), (.72, 12), (1, 12)], 'gun_chrome', n=28); g.round((180, 160), (222, 160), [(0, 5), (1, 5)], 'gun_black', n=16)
    loft(g, [(200, 146, 206, 170, .016), (208, 142, 214, 178, .023), (218, 142, 224, 184, .025), (228, 143, 230, 184, .025), (290, 148, 290, 184, .025), (330, 153, 330, 184, .024), (356, 158, 356, 183, .0215)], 'gun_white', p=3.2, steps=2, n=36); loft(g, [(199, 147, 205, 171, .017), (207, 141.5, 213, 179, .0245), (217, 141.5, 223, 184.5, .0262), (219, 141.5, 225, 184.5, .0262)], 'gun_black', p=3.2, steps=1, n=36); loft(g, [(306, 149, 306, 185, .0255), (360, 156.5, 360, 184.5, .0222)], 'copper_bright', p=3.2, steps=1, n=36); loft(g, [(296, 148, 296, 185, .0262), (303, 149, 303, 185.6, .026)], 'gun_steel', p=3.2, steps=1, n=36)
    [g.on([(236 + i * 11, 152 + i * .8), (240 + i * 11, 152.3 + i * .8), (246 + i * 11, 163 + i * .8), (242 + i * 11, 162.7 + i * .8)], .0238, .0016, 'gun_dark', .0003) for i in range(4)]; g.on([(236, 169), (286, 171), (286, 178), (236, 176)], .0238, .002, 'gun_steel', .0006); [g.screw(x, 174, .0258, 2.2) for x in (241, 281)]
    g.slab([(276, 184), (366, 184), (366, 262), (344, 268), (324, 258), (312, 240), (290, 226), (290, 212), (270, 206), (270, 194)], -.026, .026, 'gun_black', .004)
    for z in (.02, -.02): g.round((280, 199), (326, 201), [(0, 7), (.05, 10), (.2, 10), (.22, 9), (.7, 9), (.72, 10), (.95, 10), (1, 6)], 'gun_chrome', z, 26); g.round((304, 200), (322, 201), [(0, 10.2), (.9, 10.2), (1, 7)], 'copper_bright', z, 26)
    hose(g, [(184, 180, .01), (191, 200, .012), (206, 226, .014), (222, 244, .016), (240, 248, .018), (258, 244, .021), (275, 232, .023), (294, 224, .023), (324, 224, .02)], 5, 'copper_bright', 12, 6); hose(g, [(212, 180, .012), (220, 193, .014), (236, 205, .017), (252, 206, .02), (264, 199, .021), (276, 192, .02), (290, 192, .016)], 5, 'copper_bright', 12, 6); hose(g, [(272, 238, .016), (284, 244, .018), (304, 248, .02), (326, 246, .02)], 4.8, 'copper_bright', 12, 6); hose(g, [(184, 180, -.01), (194, 206, -.014), (214, 232, -.018), (240, 240, -.02), (270, 234, -.022), (300, 236, -.022), (326, 238, -.02)], 5, 'copper_bright', 12, 6)
    [g.round((322, y), (334, y), [(0, 7), (.5, 7), (.55, 8.5), (1, 8.5)], 'gun_steel', z, 16) for y, z in ((224, .02), (246, .02), (238, -.02))]; g.round((184, 174), (184.6, 184), [(0, 7), (1, 6.5)], 'gun_steel', .01, 16); g.round((184, 174), (184.6, 184), [(0, 7), (1, 6.5)], 'gun_steel', -.01, 16)
    loft(g, [(336, 190, 332, 266, .025), (344, 188, 342, 272, .031), (374, 187, 372, 283, .033), (410, 196, 410, 283, .033), (448, 200, 448, 273, .0325), (462, 206, 460, 262, .028)], 'flamer_brown', p=4.5, steps=3, n=36); g.on([(341, 196), (346, 196), (344, 262), (339, 258)], .0275, .0035, 'gun_steel', .0008); g.on([(396, 250), (424, 250), (420, 264), (400, 264)], .0322, .0025, 'gun_plate', .0008); g.on([(401, 253), (419, 253), (416, 261), (404, 261)], .0347, .001, 'gun_dark', .0003)
    [g.screw(x, y, .0325, 3) for x, y in ((358, 200), (358, 266), (440, 264))]; [g.line((360, 214 + i * 9), (380, 215 + i * 9), .0325, wide=3, high=.0008) for i in range(4)]; g.text('FLAMBE 450 XL', (424, 243), 4, .0337, 'gun_dark', .0006, -3); made.append(g)
# Only what was asked for is built, the rest would cost minutes.
for n in ('laser_rifle', 'laser_rifle_ext', 'plasma_rifle', 'turbo_plasma_rifle', 'pulse_rifle', 'm72_gauss_rifle', 'flamer', 'improved_flamer'):
    if not os.environ.get('ONLY') or n in os.environ['ONLY'].split(','): globals()['make_' + n]()
