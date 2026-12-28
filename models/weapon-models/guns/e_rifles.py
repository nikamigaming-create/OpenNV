# The long guns and shotguns: hunting rifles, BB guns, DKS-501, pipe rifle, Widowmaker, sawed-off, City-Killer and CAWS.
ONLY = [n for n in os.environ.get('ONLY', '').split(',') if n]; want = lambda n: not ONLY or n in ONLY
SG = lambda v, p: math.copysign(abs(v) ** p, v)
def spline(rows, steps, closed=False):
    """A smooth way through rows of numbers."""
    n = len(rows); out = []
    for i in range(n if closed else n - 1):
        b, c = rows[i], rows[(i + 1) % n]; a = rows[i - 1] if closed or i else b; d = rows[(i + 2) % n] if closed or i < n - 2 else c
        for k in range(steps): u = k / steps; out.append([.5 * (2 * b[j] + (c[j] - a[j]) * u + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * u * u + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * u ** 3) for j in range(len(b))])
    if not closed: out.append(list(rows[-1]))
    return out
def loft(g, secs, mat, e=2.6, n=28, steps=4, ends=(4, 4), bevel=0):
    """A rounded body through cross-sections, each (one edge on the page, the other edge, half its thickness in metres). Gives back how thick it is at a page point."""
    rows = spline([(*a, *b, z) for a, b, z in secs], steps); mids = [((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) for r in rows]
    def cap(m, q, r, size): return [[r[0] + (m[0] - r[0]) * (1 - k) + (m[0] - q[0]) / (math.dist(m, q) or 1) * size * o, r[1] + (m[1] - r[1]) * (1 - k) + (m[1] - q[1]) / (math.dist(m, q) or 1) * size * o, r[2] + (m[0] - r[2]) * (1 - k) + (m[0] - q[0]) / (math.dist(m, q) or 1) * size * o, r[3] + (m[1] - r[3]) * (1 - k) + (m[1] - q[1]) / (math.dist(m, q) or 1) * size * o, r[4] * k] for k, o in ((.97, .35), (.9, .75), (.8, .95), (.5, 1))]
    full = (cap(mids[0], mids[1], rows[0], ends[0])[::-1] if ends[0] else []) + rows + (cap(mids[-1], mids[-2], rows[-1], ends[1]) if ends[1] else [])
    bm = bmesh.new(); loops = []
    for r in full:
        l = []
        for i in range(n): q = i * math.tau / n; h = SG(math.cos(q), 2 / e); l.append(bm.verts.new(g.at((r[0] + r[2]) / 2 + (r[0] - r[2]) / 2 * h, (r[1] + r[3]) / 2 + (r[1] - r[3]) / 2 * h, r[4] * SG(math.sin(q), 2 / e))))
        loops.append(l)
    for p, q in zip(loops, loops[1:]): [bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i])) for i in range(n)]
    bm.faces.new(loops[0]); bm.faces.new(loops[-1]); o = g.add(bm, mat, bevel); m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .8
    def thick(x, y):
        side = [((r[2] - r[0]) * (y - r[1]) - (r[3] - r[1]) * (x - r[0])) / (math.hypot(r[2] - r[0], r[3] - r[1]) or 1) for r in rows]; best = None
        for i in range(len(rows)):
            if i + 1 < len(rows) and side[i] * side[i + 1] <= 0: u = side[i] / ((side[i] - side[i + 1]) or 1); r = [a + (b - a) * u for a, b in zip(rows[i], rows[i + 1])]; far = 0
            elif i in (0, len(rows) - 1): r = rows[i]; far = 10 + abs(side[i])
            else: continue
            L = math.hypot(r[2] - r[0], r[3] - r[1]) or 1; v = abs(2 * ((x - r[0]) * (r[2] - r[0]) + (y - r[1]) * (r[3] - r[1])) / L / L - 1)
            if best is None or v + far < best[0]: best = (v + far, min(1, v), r[4])
        return best[2] * (1 - best[1] ** e) ** (1 / e)
    thick.o = o; return thick
def tube_at(g, a, b, ra, rb, flat=1):
    """How far out the side of a round part lies at a page point."""
    def z(x, y): dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy); u = ((x - a[0]) * dx + (y - a[1]) * dy) / L / L; d = ((x - a[0]) * dy - (y - a[1]) * dx) / L; r = ra + (rb - ra) * u; return math.sqrt(max(0, r * r - d * d)) * g.m * flat
    return z
def page(g, v):
    u, w = (-v.x if g.left else v.x) / g.m, v.z / g.m; c, q = math.cos(-g.tilt), math.sin(-g.tilt); return u * c - w * q + g.grip[0], -(u * q + w * c) + g.grip[1]
def drape(g, S, draw):
    """Lays what draw(z) puts on both sides onto a curved surface."""
    n = len(g.parts); draw(.2)
    for o in g.parts[n:]:
        for v in o.data.vertices: f = 1 if v.co.y > 0 else -1; v.co.y -= f * (.2 - S(*page(g, v.co)))
def cling(g, S, pts, wide, high, mat='gun_rubber', step=6, sides=(1, -1)):
    """A line that follows a curved surface on both sides."""
    path = []
    for a, b in zip(pts, pts[1:]): n = max(1, int(math.dist(a, b) / step)); path += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    path.append(pts[-1])
    for f in sides:
        bm = bmesh.new(); rows = []
        for i, p in enumerate(path):
            a, b = path[max(0, i - 1)], path[min(len(path) - 1, i + 1)]; d = math.dist(a, b); u, w = -(b[1] - a[1]) / d * wide / 2, (b[0] - a[0]) / d * wide / 2; l, r = (p[0] + u, p[1] + w), (p[0] - u, p[1] - w); zl, zr = S(*l), S(*r); rows.append([bm.verts.new(g.at(*q, f * z)) for q, z in ((l, zl - .0012), (l, zl + high), (r, zr + high), (r, zr - .0012))])
        if high < .001: [bm.faces.new((p[1], p[2], q[2], q[1])) for p, q in zip(rows, rows[1:])]; bmesh.ops.delete(bm, geom=[v for w in rows for v in (w[0], w[3])], context='VERTS')
        else: [bm.faces.new((p[i], p[(i + 1) % 4], q[(i + 1) % 4], q[i])) for p, q in zip(rows, rows[1:]) for i in range(4)]; bm.faces.new(rows[0]); bm.faces.new(rows[-1])
        o = g.add(bm, mat, 0, smooth=False)
        if high < .001 and len(o.data.polygons) and sum(q.normal.y for q in o.data.polygons) * f * (-1 if g.left else 1) > 0: o.data.flip_normals()
def checker(g, S, quad, n, m, mat='gun_rubber', wide=1.0, high=.0003):
    """Cut chequering: two sets of slanting lines inside a four-cornered field, with a border."""
    a, b, c, d = quad; at = lambda u, v: tuple((a[i] * (1 - u) + b[i] * u) * (1 - v) + (d[i] * (1 - u) + c[i] * u) * v for i in (0, 1)); r = m / n
    for k in range(1, n + m):
        t = k / n; u0, u1 = max(0, t - r), min(1, t)
        if u1 - u0 > .02: cling(g, S, [at(u0, (t - u0) / r), at(u1, (t - u1) / r)], wide, high, mat, 6); cling(g, S, [at(u0, 1 - (t - u0) / r), at(u1, 1 - (t - u1) / r)], wide, high + .00006, mat, 6)
    cling(g, S, [a, b, c, d, a], wide * 1.7, high + .00012, mat, 6)
def strap(g, pts, wide, hz, mat, bevel=.0008, steps=5, smooth=True):
    """A bent strip, such as a trigger guard: wide in the page, hz half its depth."""
    p = curve(pts, steps, False) if smooth else pts; l, r = [], []
    for i, c in enumerate(p): a, b = p[max(0, i - 1)], p[min(len(p) - 1, i + 1)]; d = math.dist(a, b) or 1; u, w = -(b[1] - a[1]) / d * wide / 2, (b[0] - a[0]) / d * wide / 2; l.append((c[0] + u, c[1] + w)); r.append((c[0] - u, c[1] - w))
    return g.slab(l + r[::-1], -hz, hz, mat, bevel)
def wire(g, pts, r, mat, n=10, steps=4, closed=False, r2=None):
    """One unbroken round wire through page points with depth (x, y, z)."""
    q = [g.at(*p) for p in pts]; path = [Vector(p) for p in spline([tuple(v) for v in q], steps, closed)]; bm = bmesh.new(); loops = []; k = len(path); up = None
    for i, c in enumerate(path):
        d = (path[(i + 1) % k if closed else min(k - 1, i + 1)] - path[i - 1 if closed or i else 0]).normalized(); up = (d.orthogonal() if up is None else up - d * up.dot(d)).normalized(); s = d.cross(up); R = (r + ((r2 or r) - r) * i / (k - 1)) * g.m; loops.append([bm.verts.new(c + (up * math.cos(j * math.tau / n) + s * math.sin(j * math.tau / n)) * R) for j in range(n)])
    for p, s in zip(loops, loops[1:] + (loops[:1] if closed else [])): [bm.faces.new((p[i], p[(i + 1) % n], s[(i + 1) % n], s[i])) for i in range(n)]
    if not closed: bm.faces.new(loops[0]); bm.faces.new(loops[-1])
    return g.add(bm, mat)
def cord(g, a, b, hz, r, mat, e=3.5, skew=0, n=14):
    """A cord tied round a body between two page points; skew slants the far side."""
    c = [(a[i] + b[i]) / 2 for i in (0, 1)]; pts = []
    for i in range(n): q = i * math.tau / n; h = SG(math.cos(q), 2 / e); v = SG(math.sin(q), 2 / e); pts.append((c[0] + (a[0] - b[0]) / 2 * h - skew * (v < 0) * (1 - abs(h)), c[1] + (a[1] - b[1]) / 2 * h, hz * v))
    wire(g, pts, r, mat, 6, 2, True)
def cut(g, o, make, dark=False, last=False):
    """Takes real holes out of a part: make() draws the cutters, which are joined into one. dark: the walls of the hole are dark; last: the hole is made after the edges are rounded."""
    n = len(g.parts); make(); tools = g.parts[n:]; del g.parts[n:]; bm = bmesh.new(); [bm.from_mesh(t.data) for t in tools]; me = bpy.data.meshes.new('cutter'); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); t = bpy.data.objects.new('cutter', me); bpy.context.collection.objects.link(t); [bpy.data.objects.remove(q) for q in tools]
    m = o.modifiers.new('cut', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.solver = 'EXACT'; m.object = t
    if dark: me.materials.append(material('gun_dark')); m.material_mode = 'TRANSFER'
    if not last: o.modifiers.move(len(o.modifiers) - 1, 0)
def dense(rings, step=.07):
    """More rings along a plain stretch, so that shade in a corner does not run the whole length."""
    out = [rings[0]]
    for (t, r), (u, q) in zip(rings, rings[1:]): n = max(1, math.ceil((u - t) / step)) if u > t else 1; out += [(t + (u - t) * k / n, r + (q - r) * k / n) for k in range(1, n + 1)]
    return out
def bore(g, a, b, rings, mat, inner, deep=.12, n=40, z=0, dark='gun_dark', flat=1):
    """A barrel that is really hollow at its end b."""
    R = dense(rings) + [(1, inner), (1 - deep, inner)]; o = g.round(a, b, R, mat, z, n, flat); t = 1 - deep * .55; p = [a[i] + (b[i] - a[i]) * (1 - deep) for i in (0, 1)]; q = [a[i] + (b[i] - a[i]) * t for i in (0, 1)]; g.round(p, q, [(0, inner * 1.02), (1, inner * 1.02)], dark, z, 24, flat); return o
along = lambda a, b, t, d=0: (a[0] + (b[0] - a[0]) * t - (b[1] - a[1]) / math.dist(a, b) * d, a[1] + (b[1] - a[1]) * t + (b[0] - a[0]) / math.dist(a, b) * d)
def dsc(g, x, y, r, z, high, mat, n=14):
    for f in (1, -1): out(g, x, y, f * (z - .001), f * (z + high), [(0, r), (.7, r), (1, r * .86)], mat, n)
def scr(g, x, y, z, r=3.4): dsc(g, x, y, r, z, .0009, 'gun_steel', 14); g.on([(x - r * .62, y - r * .13), (x + r * .62, y - r * .28), (x + r * .62, y + r * .08), (x - r * .62, y + r * .23)], z, .00098, 'gun_rubber', 0)
def pin(g, x, y, z, r=3, mat='gun_steel'): dsc(g, x, y, r, z, .0008, mat, 14)
def allen(g, x, y, z, r=4, mat='gun_black'): dsc(g, x, y, r, z, .0016, mat, 16); dsc(g, x, y, r * .5, z + .0016, .0001, 'gun_dark', 6)
def knob(g, a, b, r, mat, z=0, ribs=10):
    """A knurled turning knob."""
    g.round(a, b, [(0, r * .9), (.12, r), (.85, r), (1, r * .85)], mat, z, 24)
    A, B = g.at(*a, z), g.at(*b, z)
    for i in range(ribs):
        q = i * math.tau / ribs; d = math.dist(a, b); u = (-(b[1] - a[1]) / d * r * math.cos(q), (b[0] - a[0]) / d * r * math.cos(q)); g.round((a[0] + (b[0] - a[0]) * .15 + u[0], a[1] + (b[1] - a[1]) * .15 + u[1]), (a[0] + (b[0] - a[0]) * .82 + u[0], a[1] + (b[1] - a[1]) * .82 + u[1]), [(0, r * .13), (1, r * .13)], mat, z + math.sin(q) * r * g.m, 5)
def out(g, x, y, z0, z1, rings, mat, n=20):
    """Something turned that sticks out sideways, from depth z0 to z1; rings are (how far along, radius)."""
    A, B = g.at(x, y, z0), g.at(x, y, z1); bm = bmesh.new(); loops = [[bm.verts.new(A + (B - A) * t + Vector((math.cos(i * math.tau / n), 0, math.sin(i * math.tau / n))) * r * g.m) for i in range(n)] for t, r in rings]
    for p, q in zip(loops, loops[1:]): [bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i])) for i in range(n)]
    bm.faces.new(loops[0]); bm.faces.new(loops[-1]); o = g.add(bm, mat); m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .7; return o

class Rifle(Gun):
    """A gun with loose pieces: each is shaded for itself, and what is only ever seen in the hand does not count in the outline."""
    def loose(s): h = getattr(s, 'handling', None); return s.names.index(h['feed']['piece']) if h and h['feed']['kind'] == 'rounds' else -1
    def shade(s, o):
        import mathutils.bvhtree as T
        me = o.data; mv = me.attributes.get('moves')
        if not mv: return super().shade(o)
        kind = np_array(mv, len(me.polygons)); real = T.BVHTree; mag = [i for i, n in enumerate(s.names) if n in ('magazine', 'round')]; round_ = s.names.index('round') if 'round' in s.names and 'magazine' in s.names else -1
        co = [v.co.copy() for v in me.vertices]; vs = [p.vertices[:] for p in me.polygons]; near = {k: real.FromPolygons(co, [v for v, q in zip(vs, kind) if q == k or (k == round_ and q in mag)]) for k in set(kind)}; of = {}
        for v, k in zip(vs, kind): [of.__setitem__(i, k) for i in v]
        # The kit asks one tree about every corner. Ours looks up which piece the corner nearest to the ray's foot belongs to.
        from mathutils.kdtree import KDTree
        kd = KDTree(len(co)); [kd.insert(c, i) for i, c in enumerate(co)]; kd.balance()
        class Tree:
            last = None
            @staticmethod
            def FromPolygons(a, b): return Tree()
            def ray_cast(t, c, d, far):
                if t.last is not c: t.last = c; t.own = near[of.get(kd.find(c)[1], 0)]
                return t.own.ray_cast(c, d, far)
        T.BVHTree = Tree
        try: super().shade(o)
        finally: T.BVHTree = real
    def score(s, o):
        import io, contextlib
        k = s.loose()
        if k < 0: return super().score(o)
        with contextlib.redirect_stdout(io.StringIO()): super().score(o)
        kind = np_array(o.data.attributes['moves'], len(o.data.polygons)); me = o.data.copy(); bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if kind[f.index] == k], context='FACES'); bm.to_mesh(me); bm.free(); q = bpy.data.objects.new('rest', me); super().score(q); bpy.data.objects.remove(q)
def turned(g, a, b, rings, mat, n=20):
    """Turned on a lathe between any two points (x, y, z in metres); radii in metres."""
    A, B = g.at(*a), g.at(*b); d = (B - A).normalized(); u = d.orthogonal().normalized(); w = d.cross(u); bm = bmesh.new(); L = [[bm.verts.new(A + (B - A) * t + (u * math.cos(i * math.tau / n) + w * math.sin(i * math.tau / n)) * r) for i in range(n)] for t, r in rings]
    for p, q in zip(L, L[1:]): [bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i])) for i in range(n)]
    bm.faces.new(L[0]); bm.faces.new(L[-1]); o = g.add(bm, mat); o.modifiers.new('e', 'EDGE_SPLIT').split_angle = .7; return o
def cradle(g, a, b, r, thick, q0, q1, mat, n=14):
    """Part of a tube round the line from a to b, between two angles in degrees (0 up, 90 towards the viewer)."""
    A, B = g.at(*a), g.at(*b); d = (B - A).normalized(); side = g.at(0, 0, 1) - g.at(0, 0, 0); up = d.cross(side); up = up if up.z > 0 else -up; bm = bmesh.new(); L = []
    for c in (A, B):
        for R in (r, r - thick): L.append([bm.verts.new(c + (up * math.cos(math.radians(q0 + (q1 - q0) * i / n)) + side * math.sin(math.radians(q0 + (q1 - q0) * i / n))) * R * g.m) for i in range(n + 1)])
    for p, q in ((0, 1), (1, 3), (3, 2), (2, 0)): [bm.faces.new((L[p][i], L[p][i + 1], L[q][i + 1], L[q][i])) for i in range(n)]
    for i in (0, n): bm.faces.new((L[0][i], L[1][i], L[3][i], L[2][i]))
    o = g.add(bm, mat); o.modifiers.new('e', 'EDGE_SPLIT').split_angle = .7; return o
def cartridge(g, a, b, r, z=0, neck=.72, n=16):
    """A rifle or pistol cartridge from its base at a to its tip at b; r in picture units."""
    p = along(a, b, neck); k = .8 if neck < .7 else 1; g.round(a, p, [(0, r * .9), (.02, r), (.05, r), (.07, r * .8), (.1, r * .96), (.8, r * .93), (.9, r * (.68 if k == 1 else .93)), (1, r * (.66 if k == 1 else .93))], 'gun_brass', z, n); q = r * (.62 if k == 1 else .88); g.round(along(a, b, neck - .02), b, [(0, q), (.35, q * .97), (.7, q * .7), (.92, q * .32), (1, q * .1)], 'gun_copper', z, n)
def shotshell(g, a, b, r, z=0, n=22):
    """A twelve-bore shell from its base at a to its crimp at b; r in picture units."""
    g.round(a, along(a, b, .25), [(0, r * 1.13), (.1, r * 1.16), (.14, r * 1.16), (.17, r * 1.01), (1, r * 1.01)], 'gun_brass', z, n); g.round(along(a, b, -.004), along(a, b, .01), [(0, r * .32), (1, r * .32)], 'gun_copper', z, 14); g.round(along(a, b, .24), b, [(0, r * .97), (.95, r * .97), (1, r * .86), (1, r * .6), (.96, r * .5)], 'gun_red', z, n)
def knuckle(g, o, r, q0, q1, hz, mat, n=30):
    """The round front of a frame at its hinge, which the end of the fore-end turns against."""
    p = [(o[0] + r * math.cos(math.radians(q0 + (q1 - q0) * i / n)), o[1] + r * math.sin(math.radians(q0 + (q1 - q0) * i / n))) for i in range(n + 1)]; g.slab(p + [(o[0] + (x - o[0]) * .5, o[1] + (y - o[1]) * .5) for x, y in p[::-1]], -hz, hz, mat, 0)
def neck(g, q, hz, mat, deep=9):
    """The top of a magazine: an open mouth between two lips. q: rear and front end above, then below."""
    (ax, ay), (bx, by), _, _ = q; w = 2 if bx > ax else -2; o = g.slab(q, -hz, hz, mat, .001); cut(g, o, lambda: g.slab([(ax + w, ay - 8), (bx - w, by - 8), (bx - w, by + deep), (ax + w, ay + deep)], -hz + .0016, hz - .0016, 'gun_dark', 0), True)
    for f in (1, -1): g.slab([(ax + w * 2, ay - .1), (bx - w * 5, by - .1), (bx - w * 5, by + 1.6), (ax + w * 2, ay + 1.6)], f * hz * .62, f * (hz - .0004), mat, .0004)
def swing(p, o, q): c, s = math.cos(math.radians(q)), math.sin(math.radians(q)); x, y = p[0] - o[0], p[1] - o[1]; return o[0] + x * c - y * s, o[1] + x * s + y * c

# ---- Hunting rifle: a bolt gun put back together with cord, a ribbed wooden fore-end and a very stout barrel.
def hunting(g, scope):
    stock = loft(g, [((100, 164), (102, 233), .0185), ((84, 171), (90, 236), .019), ((56, 181), (76, 258), .021), ((34, 193), (50, 272), .0225), ((17, 204), (12, 272), .0225)], 'gun_wood_dark', 2.7, 32)
    body = g.slab(curve([(88, 176), (106, 152), (152, 145), (190, 139), (194, 232), (154, 236), (104, 236), (92, 222)], 4, sharp=(3, 4)), -.0225, .0225, 'gun_plate', .0035)
    ax = lambda x, d=0: (x, 189.8 - .0873 * x + d); X0, X1 = 110, 149.4
    cut(g, body, lambda: [g.slab([(102, 207), (140, 206), (140, 221), (102, 222)], .0195, .05, 'gun_dark', 0), g.slab([(102, 207), (140, 206), (140, 221), (102, 222)], -.05, -.0195, 'gun_dark', 0)])
    g.slab([(101, 206), (141, 205), (141, 222), (101, 223)], -.0197, .0197, 'gun_dark', 0)
    # The bolt lies on the line of the barrel. Its handle is on the left, where the free hand is; empties leave on the right and clips go in from above.
    cut(g, body, lambda: [g.slab([ax(X0, -d0), ax(X1, -d0), ax(X1, d1), ax(X0, d1)], *z, 'gun_dark', 0) for d0, d1, z in ((9, 9, (.0045, .05)), (7.8, 7.8, (-.05, -.0045)))], True); cut(g, body, lambda: g.slab([(112, 130), (X1, 130), (X1, 198), (112, 201)], -.0062, .0062, 'gun_dark', 0), True)
    g.round(ax(152), ax(148.7), [(0, 9.2), (1, 9.2)], 'gun_steel', n=32); g.round(ax(150), ax(148.5), [(0, 3.8), (1, 3.8)], 'gun_dark', n=20); g.slab([ax(119, 14), ax(148, 14), ax(148, 16), ax(119, 16)], -.0058, .0058, 'gun_steel', .0004)
    with g.piece('bolt'):
        g.round(ax(106), ax(148.8), [(0, 4.6), (.02, 5.6), (.07, 5.6), (.1, 8.6), (1, 8.6)], 'gun_steel', n=32); g.round(ax(121), ax(123.4), [(0, 8.75), (1, 8.75)], 'gun_dark', n=32); g.slab([ax(126, -2.2), ax(148.2, -2.2), ax(148.2, 2.2), ax(126, 2.2)], .010, .0132, 'gun_plate', .0005)
        cradle(g, ax(143.5), ax(181), 9.4, 1.1, -192, -68, 'gun_grey')
        wire(g, [(*ax(143), -.009), (*ax(143, 1.6), -.0195), (*ax(141.6, 9), -.029), (*ax(138, 22), -.0385)], 3.2, 'gun_steel', 12); g.ball(ax(137.4, 24.5), 6.5, 'gun_steel', -.0405)
    with g.piece('clip'):
        for i in range(5): cartridge(g, ax(119.6 - i * .6, -11.4 - i * 7), ax(148 - i * .6, -11.4 - i * 7), 3.35)
        g.slab([ax(117.4, -8.4), ax(120.4, -8.4), ax(116.8, -46.5), ax(114, -46.5)], -.0056, .0056, 'gun_steel', .0004); [g.slab([ax(117.4, -8.4), ax(123, -8.4), ax(119.6, -46.5), ax(114, -46.5)], f * .0052, f * .0062, 'gun_steel', .0002) for f in (1, -1)]
    g.handling = dict(feed=dict(kind='rounds', piece='clip', way=(-6, -68), grab=ax(130, -41), open=True, each=5), work=dict(piece='bolt', way=(-30, 2.62), grab=(*ax(137.4, 24.5), -40.5), lift=40, pivot=(*ax(130), 0), chambers=True), trigger=dict(pivot=(134, 240), turn=13), port=(*ax(134), 22))
    g.on([(108, 190), (180, 184), (180, 200), (108, 203)], .0225, .0009, 'gun_black', .0003); g.on([(150, 158), (178, 154), (179, 176), (151, 179)], .0225, .0014, 'gun_grey', .0005); g.line((92, 228), (190, 226), .0225, wide=2); g.on([(183, 138), (193, 137), (196, 233), (185, 234)], .0225, .0022, 'gun_black', .0008)
    for a, b in ((112, 158), (174, 167), (178, 218), (110, 229), (160.4, 167)): scr(g, a, b, .0227 + (.0014 if (a, b) in ((174, 167), (160.4, 167)) else 0), 3.6)
    pin(g, 148, 212, .0225, 3); pin(g, 165, 214, .0225, 2.4)
    # The metal grip, the guard and the trigger.
    grip = loft(g, [((101, 226), (134, 226), .0135), ((102, 246), (126, 247), .0125), ((94, 272), (119, 274), .0125), ((85, 298), (112, 300), .013), ((78, 312), (107, 322), .0125)], 'gun_plate', 3.2, 24, ends=(0, 3))
    cling(g, grip, [(104, 246), (97, 270), (88, 296), (83, 310)], 6, .0014, 'gun_dark'); [cling(g, grip, [(104 - i * 3.4, 256 + i * 9), (117 - i * 3.6, 257 + i * 9)], 2.2, .0008) for i in range(6)]; drape(g, grip, lambda z: scr(g, 109, 262, z, 3.2)); drape(g, grip, lambda z: scr(g, 97, 303, z, 3.2)); g.slab([(75, 306), (82, 306), (109, 318), (106, 327), (88, 327), (75, 314)], -.0145, .0145, 'gun_steel', .0014)
    strap(g, [(154, 232), (153, 256), (149, 281), (140, 285), (124, 283), (117, 270)], 7, .0075, 'gun_black', .001);
    with g.piece('trigger'): g.slab(curve([(126, 232), (138, 232), (140, 252), (136, 268), (129, 270), (131, 254)], 4), -.0042, .0042, 'gun_steel', .001)
    g.slab([(118, 230), (156, 230), (155, 244), (118, 246)], -.0105, .0105, 'gun_grey', .0015)
    # Fore-end: ribs of wood over a dark bed, black rail above and black cap in front.
    fore = loft(g, [((192, 146), (192, 231), .0275), ((230, 143), (232, 230), .028), ((300, 134), (302, 222), .028), ((362, 127), (362, 211), .027), ((396, 124), (392, 202), .025)], 'gun_wood_dark', 3.4, 36, ends=(0, 0))
    edge = lambda x: 185 - (x - 192) * .16; low = lambda x: 224 - (x - 192) * .135; loft(g, [((193, 150), (193, 229), .0225), ((230, 147), (230, 228), .0228), ((300, 138), (300, 220), .0228), ((358, 131), (358, 210), .0222)], 'gun_dark', 8, 24, 2, ends=(0, 0)); cut(g, fore.o, lambda: [g.slab([(199 + i * 9.2, edge(199 + i * 9.2) + 2), (201.2 + i * 9.2, edge(199 + i * 9.2)), (203.6 + i * 9.2, edge(203 + i * 9.2) + 2), (203.6 + i * 9.2, low(199 + i * 9.2) - 1), (201.2 + i * 9.2, low(199 + i * 9.2) + 1), (199 + i * 9.2, low(199 + i * 9.2) - 1)], *z, 'gun_dark', 0) for i in range(17) for z in ((.0195, .05), (-.05, -.0195))])
    g.slab([(191, 141), (396, 117), (398, 140), (300, 149), (191, 163)], -.0285, .0285, 'gun_black', .0045); cling(g, lambda x, y: .0285, [(200, 153), (350, 134)], 2, .0004); [dsc(g, 212 + i * 32, 150 - i * 3.9, 4, .0285, .0004, 'gun_dark', 14) for i in range(5)]
    g.slab([(196, 137), (352, 118), (353, 124), (197, 144)], -.0085, .0085, 'gun_black', .0008); [g.slab([(204 + i * 9, 134.4 - i * 1.1), (208.5 + i * 9, 133.9 - i * 1.1), (209 + i * 9, 141 - i * 1.1), (204.5 + i * 9, 141.5 - i * 1.1)], -.0088, .0088, 'gun_plate', .0005) for i in range(16)]
    cap = g.slab(curve([(354, 124), (398, 117), (402, 128), (402, 184), (392, 202), (376, 206), (364, 180), (357, 158)], 3, sharp=(0,)), -.030, .030, 'gun_black', .0055); g.line((372, 126), (380, 200), .03, 'gun_plate', 2); scr(g, 386, 188, .0302, 4); scr(g, 364, 134, .0302, 4)
    a, b = (398, 155), (627, 135); g.round((392, 155.5), (414, 153.6), [(0, 23), (.55, 23), (.65, 20), (1, 19)], 'gun_steel'); bore(g, a, b, [(0, 17.5), (.6, 16.5), (.915, 16.5), (.92, 20.5), (.935, 21.5), (.985, 21.5), (1, 19.5)], 'gun_blue', 10.5, .06)
    for t in (.12, .15): g.round(along(a, b, t), along(a, b, t + .008), [(0, 18), (1, 18)], 'gun_steel')
    p = along(a, b, .93, -18); g.slab([(p[0] - 13, p[1] + 4), (p[0] - 8, p[1] - 5), (p[0] - 2, p[1] - 6), (p[0] + 1, p[1] + 3)], -.0022, .0022, 'gun_black', .0006)
    # Cord round the broken places.
    T = 'gun_cloth'
    for d in (0, 3.2): cord(g, (106 + d, 150), (101 + d, 236.5), .0236, 1.9, T); cord(g, (152.6 + d, 143.6), (154 + d, 236.5), .0236, 1.9, T); cord(g, (160.4 + d, 142.8), (174 + d, 236.5), .0239, 1.9, T, skew=12)
    cord(g, (56, 180), (92, 236.5), .0212, 2, T, 2.7); cord(g, (60, 178.5), (95, 237), .021, 2, T, 2.7); cord(g, (82, 171), (82, 242), .0208, 1.9, T, 2.7)
    g.ball((166, 190), 4, T, .0245); wire(g, [(166, 190, .0255), (171, 198, .029), (170, 209, .0265)], 1.5, T, 6); wire(g, [(166, 190, .0255), (160, 199, .0285), (162, 212, .0262)], 1.5, T, 6); g.ball((75, 212), 4, T, .0215)
    if not scope:
        a, b = (360, 93), (397, 90); o = g.round(a, b, [(0, 15), (.04, 19), (.18, 19.5), (.22, 17), (.74, 17), (.78, 20), (.97, 20), (1, 17), (1, 13), (.03, 13)], 'gun_grey', n=36); g.round((377, 91.5), (379, 91.4), [(0, 13.3), (1, 13.3)], 'gun_glass', n=28); g.slab([(372, 104), (386, 103), (392, 124), (366, 127)], -.008, .008, 'gun_black', .0016); g.slab([(362, 116), (394, 112), (397, 122), (362, 126)], -.0145, .0145, 'gun_black', .002); g.round((378, 78), (377.5, 70), [(0, 6), (.4, 7), (1, 6)], 'gun_steel', n=16)
        out(g, 378, 91.5, .022, .031, [(0, 5), (.3, 6.5), (.9, 6.5), (1, 5.5)], 'gun_steel'); g.slab([(200, 128), (212, 127), (215, 140), (199, 142)], -.007, .007, 'gun_black', .001); g.slab([(203, 120), (209, 119), (210, 130), (203, 130)], .002, .0065, 'gun_steel', .0006); g.slab([(203, 120), (209, 119), (210, 130), (203, 130)], -.0065, -.002, 'gun_steel', .0006); scr(g, 384, 118, .0146, 3)
    else:
        a, b = (212, 106), (397, 90); at = lambda t, d=0: along(a, b, t, d); g.round(a, b, [(0, 17), (.015, 21), (.1, 21), (.13, 19), (.2, 12.5), (.44, 11.5), (.45, 14), (.56, 14), (.57, 11.5), (.72, 12), (.82, 16), (.9, 16.5), (.92, 18), (.985, 18), (1, 16), (1, 14), (.97, 14)], 'gun_black'); g.round(at(-.002), at(.012), [(0, 13), (1, 13)], 'gun_glass', n=28); g.round(at(.968), at(.978), [(0, 14.3), (1, 14.3)], 'gun_glass', n=28)
        knob(g, at(.505, -13), at(.505, -23), 7, 'gun_plate'); out(g, *at(.505), .018, .033, [(0, 6), (.4, 6), (.42, 7.5), (.95, 7.5), (1, 6.5)], 'gun_plate')
        [g.round(at(.03 + i * .02), at(.038 + i * .02), [(0, 21.6), (1, 21.6)], 'gun_dark') for i in range(4)]
        for t in (.245, .755):
            x, y = at(t); g.round(at(t - .035), at(t + .035), [(0, 14), (.1, 15.5), (.9, 15.5), (1, 14)], 'gun_plate', n=28); base = 141 - (x - 192) * .117; g.slab([(x - 8, y + 8), (x + 8, y + 7), (x + 9, base - 1), (x - 9, base + 1)], -.007, .007, 'gun_black', .0014); g.slab([(x - 11, base - 7), (x + 11, base - 9), (x + 12, base + 1), (x - 12, base + 3)], -.0125, .0125, 'gun_black', .0016); allen(g, x, base - 4, .0125, 3.6, 'gun_steel'); g.slab([(x - 5, y - 19), (x + 5, y - 19.8), (x + 5, y - 13), (x - 5, y - 13)], -.005, .005, 'gun_plate', .001)
if want('hunting_rifle'): g = Rifle('hunting_rifle', 10, .88, (108, 260), tilt=-5); hunting(g, False); made.append(g)
if want('hunting_rifle_scoped'): g = Rifle('hunting_rifle_scoped', 287, .88, (108, 260), tilt=-5); hunting(g, True); made.append(g)

# ---- The Red Ryder and its two cousins.
def bbgun(g, le=False, name=False):
    a, b = (478, 164), (12, 226); at = lambda t, d=0: along(a, b, t, d); T = 'bronze_old' if le else 'rust_brown'; tube = tube_at(g, a, b, 13.5, 19)
    g.round(a, b, dense([(0, 13.5), (.665, 16.5), (.67, 18), (.685, 18.4), (.7, 18), (.72, 17.6), (.955, 18.3)]), T, n=44)
    [g.round(at(.71 + i * .024), at(.722 + i * .024), [(0, 17.8), (.1, 18.8), (.9, 18.8), (1, 17.8)], 'bronze_old', n=48) for i in range(4)]
    bore(g, at(.952), at(1), [(0, 18.2), (.04, 19.4), (.8, 19.4), (.93, 18.4), (1, 16.5)], 'gun_red', 6.5, .5, 48); g.round(at(.985), at(1.0035), [(0, 11), (.5, 11), (1, 10), (1, 6.6), (.2, 6.6)], 'gun_red', n=36)
    g.slab([(26, 204), (31, 189), (38, 189), (43, 203)], -.0024, .0024, 'gun_steel', .0006); g.slab([(20, 202.5), (48, 199), (49, 205), (20, 208)], -.006, .006, T, .001)
    body = g.slab(curve([(440, 158), (468, 153), (496, 155), (506, 166), (507, 212), (500, 217), (452, 221), (440, 217)], 4, sharp=(0, 7)), -.0200, .0200, T, .006)
    g.on(curve([(454, 172), (494, 166), (499, 172), (499, 205), (456, 211)], 3), .0200, .0010, 'rust_brown', .0004); [scr(g, x, y, .0211, 3.4) for x, y in ((460, 180), (493, 175), (461, 204), (494, 200))]; pin(g, 478, 212, .0198, 2.6)
    if le: g.text('RED RYDER', (463, 192), 4.6, .0211, 'gun_gold', .0003, 6)
    # Loading port and shot-tube lines on the barrel.
    cling(g, tube, [at(.12, -2), at(.64, -2)], 1.2, .0006); drape(g, tube, lambda z: dsc(g, *at(.5, 4), 4.6, z, .0012, 'gun_steel', 20)); drape(g, tube, lambda z: dsc(g, *at(.5, 4), 2.9, z + .0012, .0002, 'gun_dark', 16))
    # A paper tube of BBs, poured in at that port on the left.
    p, z0 = at(.5, 4), tube(*at(.5, 4)); d = (4, -26, 50); L = math.sqrt(sum(c * c for c in d)); far = lambda t: (p[0] + d[0] / L * t / g.m / 1e3, p[1] + d[1] / L * t / g.m / 1e3, z0 + d[2] / L * t / 1e3)
    with g.piece('loader'):
        turned(g, far(1), far(20), [(0, .0026), (0, .0036), (.45, .0040), (.5, .0066), (1, .0118)], 'gun_brass'); turned(g, far(19), far(88), [(0, .0118), (.02, .0122), (.98, .0122), (1, .0116)], 'gun_red', 28); turned(g, far(30), far(36), [(0, .01235), (1, .01235)], 'gun_yellow', 28); turned(g, far(70), far(76), [(0, .01235), (1, .01235)], 'gun_yellow', 28); turned(g, far(84), far(91), [(0, .0128), (.1, .0132), (.9, .0132), (1, .0124)], 'gun_steel', 28); turned(g, far(-1.4), far(2.6), [(0, .0008), (.2, .0018), (.5, .0022), (.8, .0018), (1, .0008)], 'gun_copper', 12)
        turned(g, far(41), far(65), [(0, .01228), (1, .01228)], 'gun_white', 28)
    # Rear sight.
    g.slab([(440, 154), (482, 150), (482, 158), (440, 160)], -.006, .006, 'bronze_old', .001); g.slab([(459, 146), (475, 144), (476, 154), (459, 156)], -.0085, .0085, 'bronze_old', .0008); [g.slab([(462, 145), (474, 145), (474, 150), (462, 150)], *z, 'bronze_old', .0005) for z in ((-.0085, -.002), (.002, .0085))]; out(g, 468, 150, .008, .012, [(0, 3.5), (.8, 3.5), (1, 3)], 'gun_steel', 14)
    # Trigger guard running on into the cocking lever.
    # Both are one casting that swings down about a pin in front of the trigger, with a curved rack that runs up into the action.
    with g.piece('lever'):
        strap(g, [(441, 214), (446, 228), (454, 240), (464, 244), (476, 243), (482, 232), (484, 212)], 4.6, .0052, 'bronze_old'); strap(g, [(481, 212), (481, 236), (490, 243), (506, 247), (518, 249.5), (525, 244), (527, 232), (525, 212)], 4.8, .0052, 'bronze_old'); g.slab([(478, 209.4), (527.2, 208.4), (527.2, 213), (478, 214)], -.0052, .0052, 'bronze_old', .0008); out(g, 445, 216, -.0052, .0052, [(0, 5.6), (1, 5.6)], 'bronze_old', 20)
        strap(g, [(445 + 45 * math.cos(math.radians(q)), 216 + 45 * math.sin(math.radians(q))) for q in range(0, -49, -8)], 6, .0032, 'gun_steel', .0006); [g.slab([(445 + r * math.cos(math.radians(q + e)), 216 + r * math.sin(math.radians(q + e))) for r, e in ((41.6, 0), (45.6, 0), (45.6, 2.2), (41.6, 2.2))], -.0034, .0034, 'gun_dark', 0) for q in range(-42, -4, 6)]
    with g.piece('trigger'): g.slab(curve([(464, 207), (474, 207), (473, 226), (468, 237), (464, 236), (468, 226)], 4), -.0032, .0032, 'gun_steel', .0008)
    g.handling = dict(feed=dict(kind='rounds', piece='loader', way=tuple(c * k for c, k in zip(d, (80 / L / g.m / 1e3, 80 / L / g.m / 1e3, 80 / L))), grab=(*far(62)[:2], far(62)[2] * 1e3), each=99), work=dict(piece='lever', way=tuple(a - b for a, b in zip(swing((508, 247), (445, 216), 42), (508, 247))), grab=(508, 247, 0), pivot=(445, 216, 0), axis=(0, 0, 1), degrees=42, chambers=True), trigger=dict(pivot=(470, 215), turn=14)); g.slab([(486, 216), (505, 214.6), (505, 219.7), (486, 220.6)], -.0056, .0056, 'gun_dark', 0); g.slab([(438, 213), (506, 208), (506, 219), (440, 221)], -.0085, .0085, 'bronze_old', .0014); out(g, 445, 216, -.0096, .0096, [(0, 3.6), (.06, 4.2), (.94, 4.2), (1, 3.6)], 'gun_steel', 18)
    stock = loft(g, [((502, 157), (502, 215), .0155), ((522, 163), (520, 217), .0155), ((533, 171), (531, 230), .0145), ((542, 176), (541, 239), .014), ((552, 170), (552, 236), .0148), ((564, 165), (564, 231), .0165), ((582, 163), (582, 238), .018), ((604, 161), (603, 243), .019), ((623, 160), (622, 244), .0192)], 'gun_wood_dark', 2.7, 32, 3, ends=(0, 0)); loft(g, [((622.5, 159.6), (621.5, 244.6), .0197), ((628, 159.6), (627, 244.6), .0197)], 'bronze_old', 2.7, 32, 1, ends=(0, 1.2)); [drape(g, stock, lambda z, p=p: scr(g, *p, z, 3)) for p in ((514, 178), (514, 203))]
    if not le:
        fore = g.slab(curve([(198, 212), (199, 224), (207, 231), (245, 230), (383, 208), (386, 221), (399, 226), (452, 217), (452, 176), (300, 190)], 4, sharp=(8, 9, 0, 4)), -.0128, .0128, 'rust_brown', .0055); g.line((214, 218), (380, 196), .0128, wide=1.6); [scr(g, x, y, .013, 3.4) for x, y in ((214, 224), (300, 212), (398, 216), (440, 208))]; g.on([(228, 219), (290, 210), (290, 214), (228, 223)], .0128, .0005, 'gun_dark', 0); g.slab([(384, 198), (396, 196), (396, 219), (385, 217)], -.0142, .0142, 'rust_brown', .0014)
        if name: [cling(g, stock, [(541 + (x + 1.25 * k) * 12.7, 211 - (x + 1.25 * k) * 4.4 - y * 18) for x, y in (curve(line, 4, False) if k < 2 else line)], 2.3, .0004, 'gun_wood_pale', 3, (1,)) for k, line in zip((0, 1, 2, 3, 4, 4), ([(.15, .98), (.85, 1.03), (.62, .98), (.6, .2), (.4, -.04), (.1, .02), (-.05, .28)], [(.5, 1), (.12, .8), (0, .45), (.2, .06), (.52, -.02), (.82, .22), (.88, .62), (.7, .93), (.42, 1.02)], [(.05, -.04), (.1, 1), (.78, .05), (.82, 1.04)], [(0, .02), (.06, .95), (.8, -.03), (.78, .98)], [(.02, 1.02), (.42, .5)], [(.86, 1.06), (.42, .5), (.3, -.12)]))]
    else:
        fore = loft(g, [((285, 200), (283, 224), .0125), ((297, 198), (293, 230), .017), ((340, 192), (340, 231), .0185), ((400, 184), (400, 225), .019), ((452, 177), (452, 219), .0178)], 'gun_wood_dark', 2.8, 30, ends=(3, 0))
        for x, t, u in ((341, 190, 232.5), (420, 180, 225)): loft(g, [((x - 5.5, t + .8), (x - 5.5, u + .7), .0196), ((x + 5.5, t - .8), (x + 5.5, u - .7), .0197)], 'gun_chrome', 2.8, 30, 1, ends=(.6, .6)); drape(g, lambda a, b: .0193, lambda z, x=x: scr(g, x, (t + u) / 2, z + .0003, 3))
        checker(g, fore, ((352, 203), (408, 195), (408, 216), (352, 224)), 11, 4)
        r0, r1 = (112, 241), (290, 215); g.round(r0, r1, [(0, 3.4), (1, 3.4)], 'gun_chrome', n=20); [g.round(along(r0, r1, .1 + i * .027), along(r0, r1, .112 + i * .027), [(0, 4.5), (1, 4.5)], 'gun_chrome', n=16) for i in range(30)]; g.slab(curve([(108, 226), (122, 224), (124, 238), (121, 249), (112, 250), (107, 240)], 3), -.0062, .0062, 'bronze_old', .0014); g.round((104, 242), (113, 240.8), [(0, 4), (.3, 5.2), (1, 5.2)], 'gun_steel', n=18)
        egg = [(602 + 13 * math.cos(i * math.tau / 32), 202 + 25 * math.sin(i * math.tau / 32)) for i in range(32)]; inn = [(602 + 11 * math.cos(i * math.tau / 32), 202 + 22.5 * math.sin(i * math.tau / 32)) for i in range(32)]; drape(g, stock, lambda z: g.on(egg, z, .0008, 'gun_white', .0002)); drape(g, stock, lambda z: g.on(inn, z, .0011, 'gun_red', .0002)); drape(g, stock, lambda z: g.text('RED', (592.8, 199), 6.2, z + .0011, 'gun_white', .0002)); drape(g, stock, lambda z: g.text('RYDER', (592.4, 210), 4.1, z + .0011, 'gun_white', .0002))
if want('red_ryder'): g = Rifle('red_ryder', 161, .87, (532, 200), True, -7.4); bbgun(g); made.append(g)
if want('red_ryder_le'): g = Rifle('red_ryder_le', 162, .87, (532, 200), True, -7.4); bbgun(g, True); made.append(g)
if want('jonnys_bb_gun'): g = Rifle('jonnys_bb_gun', 261, .87, (532, 200), True, -7.4); bbgun(g, name=True); made.append(g)

# ---- DKS-501 sniper rifle: slotted barrel jacket, camouflage bands, a big scope.
def sniper_rifle():
    g = Rifle('sniper_rifle', 143, 1.08, (552, 226), True, -3.4)
    a, b = (352, 193), (11, 213.5); at = lambda t, d=0: along(a, b, t, d); bore(g, a, b, [(0, 12), (.99, 12.5)], 'gun_dark', 7.5, .05)
    j = g.round(a, at(.875), [(0, 15), (.1, 14.6), (.985, 15.6), (1, 14.6), (1, 11), (0, 11)], 'olive_camo', n=32); cut(g, j, lambda: [g.slab([at(t, 3.5), at(t + .1, 3.5), at(t + .112, 0), at(t + .1, -3.5), at(t, -3.5), at(t - .012, 0)], -.06, .06, 'gun_dark', 0) for t in (.17, .31, .45, .59, .73)] + [g.slab([at(t, -30), at(t + .1, -30), at(t + .1, 30), at(t, 30)], -.0045, .0045, 'gun_dark', 0) for t in (.17, .31, .45, .59, .73)])
    for t in (.13, .286, .426, .566, .706, .85): g.round(at(t), at(t + .016), [(0, 15), (.15, 16.4), (.85, 16.4), (1, 15)], 'olive_camo', n=30)
    o = bore(g, at(.865), at(1.003), [(0, 14), (.05, 17), (.25, 17.5), (.3, 15.5), (.62, 15.8), (.66, 18), (.95, 18), (1, 16.8)], 'olive_camo', 10.5, .2); cut(g, o, lambda: [g.slab([at(t, 5), at(t + .02, 5), at(t + .02, -5), at(t, -5)], -.06, .06, 'gun_dark', 0) for t in (.91, .938)]); g.round(at(.993), at(1.0045), [(0, 18), (.3, 18.5), (1, 17), (1, 11), (0, 11)], 'gun_copper', n=30); g.round(at(.873), at(.88), [(0, 17.8), (1, 17.8)], 'gun_copper', n=30)
    g.slab([at(.955, -17), at(.95, -25), at(.935, -25), at(.92, -17)], -.0022, .0022, 'gun_black', .0006)
    # Fore-end with the bands wound round it and the magazine under it.
    fe = loft(g, [((345, 178), (347, 206), .021), ((368, 176), (368, 228), .0245), ((384, 175), (384, 238), .0265), ((430, 174), (430, 250), .0275), ((474, 174), (474, 251), .0275)], 'olive_camo', 3.6, 24, ends=(5, 0))
    # The magazine hangs under a flat seat with the well in it.
    def seat(o, well=True):
        cut(g, o, lambda: g.slab([(376, 230), (441.4, 226.4), (441.4, 280), (376, 280)], -.06, .06, 'gun_dark', 0))
        if well: cut(g, o, lambda: g.slab([(390, 203), (436, 200.4), (436, 236), (390, 236)], -.0176, .0176, 'gun_dark', 0), True)
    seat(fe.o)
    for x0, x1, s, m in ((418, 429, -5, 'gun_yellow'), (433, 440, -5, 'olive_camo'), (444, 456, -5, 'gun_yellow'), (468, 474, 0, 'gun_yellow')):
        w = loft(g, [((x0, 173.4), (x0 + s, 250.6), .0282), ((x1, 173.4), (x1 + s, 250.8), .0282)], m, 3.6, 24, 1, ends=(.4, .4))
        if x0 < 450: seat(w.o, x0 < 440)
    with g.piece('magazine'):
        g.slab(curve([(382, 229.8), (438, 226.7), (440, 260), (432, 263), (398, 263), (386, 252)], 3, sharp=(0, 1)), -.0285, .0285, 'gun_black', .004); [g.line((392 + i * 9, 234), (394 + i * 9, 257), .0285, 'olive_camo', 3, .0012) for i in range(5)]; g.slab([(394, 258), (438, 258), (440, 266), (396, 266)], -.0265, .0265, 'olive_camo', .0016)
        neck(g, [(392, 206), (434, 203.4), (434, 234), (392, 234)], .0162, 'gun_plate')
    with g.piece('round'): cartridge(g, (431, 205), (398, 207), 2.8)
    g.line((444, 217), (460, 217), .0278, wide=3)
    g.slab(curve([(352, 204), (372, 206), (384, 230), (368, 230), (356, 220)], 3), -.0165, .0165, 'gun_black', .003)
    out(g, 403, 197, .024, .0345, [(0, 9.5), (.3, 9.5), (.35, 8), (1, 8)], 'olive_camo', 24); g.ball((403, 197), 7, 'gun_amber', .0335, .5); out(g, 403, 197, -.0325, -.024, [(0, 7.5), (.7, 8), (1, 8)], 'olive_camo', 24)
    for i in range(3): g.line((388 + i * 6, 212), (391 + i * 6, 226), .0268, wide=2)
    # Receiver.
    rc = g.slab([(472, 178), (480, 164), (548, 160), (554, 168), (554, 214), (544, 245), (482, 251), (472, 246)], -.0235, .0235, 'olive_camo', .0035); cut(g, rc, lambda: [g.slab([(488, 184), (518, 182), (518, 200), (488, 202)], *z, 'gun_dark', 0) for z in ((.006, .06), (-.06, -.006))], True); cut(g, rc, lambda: g.slab([(488, 185.8), (518, 184), (518, 199.1), (488, 200.9)], -.018, .018, 'gun_dark', 0), True)
    # The bolt: its handle is on the left, where the free hand is, and a half tube before its face keeps that side shut when it is drawn.
    ax = lambda x, d=0: (x, 193.6 - .06 * (x - 484) + d); g.round(ax(487), ax(488.5), [(0, 6), (1, 6)], 'gun_grey', n=24); g.round(ax(487), ax(488.8), [(0, 3), (1, 3)], 'gun_dark', n=20)
    with g.piece('bolt'):
        g.round(ax(524.5), ax(488.9), [(0, 5), (.03, 6), (.15, 7.9), (.975, 7.9), (.98, 6.4), (1, 6.2)], 'gun_steel', n=32); g.round(ax(507), ax(509), [(0, 8.05), (1, 8.05)], 'gun_dark', n=32); cradle(g, ax(494), ax(463), 8.6, 1, 68, 192, 'gun_grey'); g.slab([ax(489.4, -2), ax(506, -2), ax(506, 2), ax(489.4, 2)], -.0148, -.012, 'gun_plate', .0005)
        wire(g, [(*ax(492.6), .009), (*ax(492.6, 1), .0205), (*ax(494, 6), .031), (*ax(498, 14.5), .0395)], 3, 'gun_steel', 12); g.ball(ax(499, 17), 6.5, 'gun_black', .0415)
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(0, 60), grab=(412, 262)), work=dict(piece='bolt', way=(22, -1.32), grab=(*ax(499, 17), 41.5), lift=36, pivot=(*ax(500), 0), chambers=True), trigger=dict(pivot=(517, 250), turn=13), round=True, port=(503, 192, -24))
    g.on([(524, 170), (549, 168), (549, 206), (524, 208)], .0235, .0014, 'gun_black', .0005); g.line((478, 210), (548, 206), .0235, wide=2); g.on([(484, 216), (516, 214), (516, 226), (484, 228)], .0235, .0008, 'olive_camo', .0003); g.text('DKS-501', (487, 224.5), 5, .0243, 'gun_white', .0002, 3)
    for x, y in ((480, 172), (480, 240), (538, 238), (530, 176), (544, 201)): scr(g, x, y, .0236 + (.0014 if x in (530, 544) else 0), 3.2)
    out(g, 535, 218, -.0275, .0275, [(0, 6), (.1, 6.4), (.9, 6.4), (1, 6)], 'gun_steel', 22); g.on([(534, 214), (522, 220), (522, 224), (537, 221)], .0268, .002, 'gun_steel', .0006); pin(g, 500, 236, .0235, 3); pin(g, 520, 234, .0235, 3); dsc(g, 541, 226, 2, .0235, .0006, 'gun_lamp', 12)
    strap(g, [(487, 247), (491, 268), (498, 284), (507, 290), (520, 288), (532, 283), (533, 266), (532, 242)], 6, .0085, 'gun_black', .0012)
    with g.piece('trigger'): g.slab(curve([(511, 244), (523, 244), (521, 256), (513, 272), (508, 272), (512, 258)], 4), -.0036, .0036, 'gun_steel', .001)
    g.slab([(478, 246), (546, 240), (544, 250), (482, 256)], -.0145, .0145, 'gun_black', .002)
    # Stock with a cheek pad and a rubber butt.
    st = loft(g, [((550, 201), (548, 243), .0195), ((562, 194), (556, 255), .0185), ((574, 191), (566, 264), .019), ((590, 191.5), (584, 270), .0205), ((606, 193), (600, 286), .0215), ((622, 199), (620, 290), .022)], 'olive_camo', 3, 34, ends=(2, 0)); loft(g, [((621, 198), (619, 290.5), .0228), ((629, 200), (626, 291), .0228)], 'gun_rubber', 3, 34, 1, ends=(0, 1.5)); [cling(g, lambda x, y: .0226, [(624, 210 + i * 9), (628, 210 + i * 9)], 2, .0006) for i in range(8)]
    loft(g, [((563, 191), (563, 206), .0195), ((572, 188), (572, 210), .0225), ((596, 188), (596, 210), .0232), ((608, 192), (608, 207), .0218)], 'gun_plastic', 3.2, 28, ends=(2, 2)); [drape(g, st, lambda z, p=p: scr(g, *p, z, 3)) for p in ((558, 214), (612, 224), (612, 272))]; drape(g, lambda x, y: .0232, lambda z: [allen(g, x, 200, z, 3) for x in (577, 595)]); checker(g, st, ((556, 219), (572, 222), (574, 252), (562, 246)), 5, 8, 'gun_dark')
    strap(g, [(596, 280), (598, 290), (606, 292), (609, 286)], 2.5, .003, 'gun_steel')
    # Scope, level with the barrel.
    a, b = (578, 130.5), (398, 141.5); at2 = lambda t, d=0: along(a, b, t, d); g.round(a, b, [(0, 15), (.03, 18), (.16, 18), (.19, 16.5), (.27, 12.5), (.6, 12.5), (.68, 16), (.8, 21), (.94, 22), (.95, 23.5), (.99, 23.5), (1, 22), (1, 19.5), (.95, 19.5)], 'olive_camo', n=32); g.round(at2(.96), at2(.972), [(0, 19.8), (1, 19.8)], 'gun_red', n=30); g.round(at2(.948), at2(1.003), [(0, 22), (.1, 24), (.9, 24), (1, 22.5), (1, 20), (0, 20)], 'gun_copper', n=30) ; g.round(at2(-.006), at2(.01), [(0, 14), (1, 14)], 'gun_glass', n=28)
    [g.round(at2(.04 + i * .025), at2(.052 + i * .025), [(0, 18.6), (1, 18.6)], 'gun_dark', n=28) for i in range(4)]; g.round(at2(.39), at2(.5), [(0, 13), (.1, 15.5), (.9, 15.5), (1, 13)], 'olive_camo', n=30)
    p = at2(.445); knob(g, (p[0], p[1] - 13), (p[0] - 1, p[1] - 25), 8.5, 'gun_black', 0, 14); g.round((p[0], p[1] - 24), (p[0], p[1] - 26.5), [(0, 5), (1, 4.6)], 'gun_steel', n=18); out(g, *p, -.045, -.018, [(0, 7), (.05, 8), (.5, 8), (.52, 6), (1, 6)], 'gun_black', 22)
    for t in (.3, .585):
        x, y = at2(t); g.round(at2(t - .035), at2(t + .035), [(0, 13), (.1, 15.4), (.9, 15.4), (1, 13)], 'gun_black', n=32); g.slab([(x - 7, y + 9), (x + 7, y + 8), (x + 9, 165), (x - 9, 168)], -.0075, .0075, 'gun_black', .0016); allen(g, x, y + 19, .0075, 3.6, 'gun_steel'); [out(g, x + d, y, f * .02, f * .0285, [(0, 2.6), (1, 2.6)], 'gun_steel', 10) for d in (-3.5, 3.5) for f in (1, -1)]
    g.slab([(446, 168), (452, 160), (524, 157), (530, 164), (530, 172), (446, 180)], -.0125, .0125, 'gun_black', .002); [g.slab([(454 + i * 8, 157.6 - i * .4), (458.5 + i * 8, 157.4 - i * .4), (458.5 + i * 8, 164), (454 + i * 8, 164)], -.0128, .0128, 'olive_camo', .0005) for i in range(9)]
    made.append(g)
if want('sniper_rifle'): sniper_rifle()

# ---- Pipe rifle: a water pipe, two boards and three hose clamps.
def pipe_rifle():
    g = Rifle('pipe_rifle', 299, 1.02, (152, 204)); a, b = (126, 184), (627, 184); at = lambda t, d=0: along(a, b, t, d)
    a2 = (153, 184); bore(g, a2, b, [(.03, 3.9), (0, 3.9), (0, 12.6), (.8943, 12.6), (.8996, 12.2), (1, 12.2)], 'gun_white', 9, .1, 44); g.round((155, 184), (160, 184), [(0, 3.95), (1, 3.95)], 'gun_dark', n=20); [g.round(at(.915 + i * .011), at(.921 + i * .011), [(0, 12.2), (.5, 13), (1, 12.2)], 'gun_steel', n=36) for i in range(7)]
    # The breech end, bent up out of the way and squashed shut, is also the cocking handle.
    # It slides straight back over a tray cut from the inside of the pipe, and a single round is laid in the tray.
    tray = g.round((124, 184), (154, 184), [(0, 9.4), (1, 9.4)], 'gun_grey', n=36); cut(g, tray, lambda: g.slab([(120, 165), (153, 165), (153, 183.4), (120, 183.4)], -.03, .03, 'gun_grey', 0)); cut(g, tray, lambda: g.round((120, 184), (153, 184), [(0, 3.7), (1, 3.7)], 'gun_dark', n=20), True)
    with g.piece('bolt'):
        under = lambda o: cut(g, o, lambda: g.slab([(90, 190.3), (160, 190.3), (160, 215), (90, 215)], -.05, .05, 'gun_dark', 0))
        under(g.round((126, 184), (152.8, 184), [(0, 11.5), (.12, 12.6), (1, 12.6), (1, 9.9), (.05, 9.9)], 'gun_white', n=44)); g.round((127.6, 183), (128.4, 183), [(0, 6.6), (1, 6.6)], 'gun_dark', n=24); under(wire(g, [(128, 183.6, 0), (125, 182, 0), (119, 178, 0), (112, 166, 0), (107, 153, 0), (104, 143, 0)], 11.6, 'gun_white', 24, 5, r2=8.8)); g.round((106, 148), (101.5, 139), [(0, 9.4), (.1, 10.6), (.9, 10.6), (1, 9.6), (1, 6.4), (.3, 6.4)], 'gun_plate', n=28); g.round((104.5, 145), (103.6, 143.2), [(0, 7), (1, 7)], 'gun_dark', n=20)
        g.round((136, 168), (152, 168), [(0, 5), (.1, 6), (.9, 6), (1, 5)], 'gun_steel', n=20); g.round((132, 168), (137, 168), [(0, 7.5), (.3, 8.5), (1, 8)], 'gun_steel', n=20) ; g.slab([(142, 166), (148, 166), (150, 176), (140, 176)], -.006, .006, 'gun_steel', .001)
    with g.piece('round'): cartridge(g, (130, 184), (150, 184), 3.4, neck=.66)
    g.handling = dict(feed=dict(kind='rounds', piece='round', way=(0, -52), grab=(139, 181), open=True), work=dict(piece='bolt', way=(-44, 0), grab=(105, 150), chambers=True, name='bent pipe'), trigger=dict(pivot=(191, 188), turn=15), port=(140, 180, 0))
    stock = loft(g, [((160, 190), (160, 211), .0165), ((140, 190), (140, 219), .0175), ((100, 190), (106, 235), .019), ((62, 190), (74, 249), .0205), ((30, 190), (52, 259), .021), ((11, 201), (47, 259.5), .021)], 'gun_wood_olive', 5, 36, 3, ends=(1.5, 1.5)); cling(g, stock, [(24, 200), (70, 203), (150, 196)], .9, .00015); cling(g, stock, [(44, 226), (90, 219), (128, 208)], .9, .00015); cling(g, stock, [(56, 246), (84, 236)], .9, .00015)
    front = loft(g, [((158, 190), (158, 209), .0165), ((178, 190), (178, 207), .0165), ((187, 191), (184, 205), .0155)], 'gun_wood_olive', 4.5, 32, ends=(0, 1.5))
    fore = loft(g, [((197, 190), (203, 198), .0135), ((206, 189), (211, 211), .0165), ((224, 189), (224, 212), .017), ((300, 190), (300, 212), .017), ((334, 190), (331, 211), .0165), ((343, 192), (339, 200), .0135)], 'gun_wood_olive', 4.5, 34, ends=(1.5, 1.5)); cling(g, fore, [(212, 198), (290, 201), (332, 197)], .9, .00015); cling(g, fore, [(232, 207), (286, 206)], .9, .00015)
    [drape(g, S, lambda z, p=p: dsc(g, *p, 2.6, z, .0009, 'gun_steel', 14)) for S, p in ((stock, (40, 212)), (stock, (54, 240)), (stock, (134, 203)), (front, (176, 199)), (fore, (324, 201)), (fore, (212, 203)))]
    # Hose clamps: a slotted band, a worm housing and its screw.
    for x, low, hz in ((160, 210, .0223), (226, 212, .0223), (303, 212, .0223)):
        y = 184; o = loft(g, [((x - 7, y - 14.6), (x - 7, low + 1.6), hz), ((x + 7, y - 14.5), (x + 7, low + 1.6), hz)], 'gun_grey', 3, 40, 1, ends=(.5, .5)); [cling(g, lambda a, b: o(x, b), [(x - 3.5, y - 6 + i * 4.6), (x + 3.5, y - 5 + i * 4.6)], 1.7, .0005, 'gun_rubber', 2) for i in range(8)]
        for d in (-6, 6): cling(g, lambda a, b: o(x, b), [(x + d, y - 11), (x + d, low - 2)], 1.6, .0005, 'gun_grey', 3)
        g.slab([(x - 7.5, y - 20.5), (x + 7.5, y - 20.4), (x + 8, y - 12), (x - 8, y - 12)], -.0095, .0095, 'gun_plate', .0016)
        for z0, z1, r, m in ((.008, .016, 5, 'gun_steel'), (-.0125, -.008, 3, 'gun_steel')):
            g.slab([(x + r * math.cos(i * math.tau / 6), y - 16.4 + r * math.sin(i * math.tau / 6)) for i in range(6)], z0, z1, m, .0006)
        g.slab([(x - 4, y - 17), (x + 4, y - 17), (x + 4, y - 15.8), (x - 4, y - 15.8)], .0155, .0162, 'gun_dark', 0)
    # A bent nail for a trigger, a wire guard, a filed sight.
    with g.piece('trigger'): wire(g, [(190.5, 183, 0), (191, 188, 0), (192, 196, 0), (190.5, 204, 0), (186.5, 211, 0)], 1.9, 'gun_steel', 10)
    g.slab([(182, 186), (200, 186), (200, 193), (182, 193)], -.0065, .0065, 'gun_plate', .001); wire(g, [(172, 205, 0), (174, 214, 0), (184, 219, 0), (196, 217, 0), (204, 209, 0)], 1.5, 'gun_grey', 8)
    p = at(.975, -12); g.slab([(p[0] - 5, p[1] + 2), (p[0] - 2, p[1] - 6), (p[0] + 1, p[1] - 6), (p[0] + 3, p[1] + 2)], -.0016, .0016, 'gun_steel', .0004)
    tb = tube_at(g, a, b, 12.6, 12.4); [cling(g, tb, [p, q], 1, .0005) for p, q in ((at(.36, -5), at(.38, 2)), (at(.63, 3), at(.64, -6)), (at(.8, -4), at(.815, 1)), (at(.813, 1), at(.823, -6)))]
    made.append(g)
if want('pipe_rifle'): pipe_rifle()

# ---- Two side by side shotguns share their barrels.
def pair(g, a, b, r, dz, mat, c):
    d = 24 / math.dist(a, b)
    for f in (1, -1): g.round(along(a, b, d * .5), along(a, b, d * .8), [(0, c * 1.02), (1, c * 1.02)], 'gun_dark', f * dz, 28)
    for f in (1, -1): bore(g, a, b, [(d, c), (0, c), (0, r * 1.1), (.05, r * 1.1), (.12, r), (.97, r * .97), (1, r * .94)], mat, r * .73, .1, 44, f * dz)
    n = math.dist(a, b); u = lambda t, d: along(a, b, t, d); s = 1 if g.left else -1
    g.slab([u(.0, s * r * .45), u(.0, s * r * 1.12), u(.985, s * r * 1.02), u(.985, s * r * .4)], -dz * .32, dz * .32, mat, .0008); g.slab([u(.0, -s * r * .5), u(0, -s * r * .85), u(.975, -s * r * .85), u(.975, -s * r * .4)], -dz * .4, dz * .4, mat, .0008)
    p = u(.955, s * r * 1.05); g.round(p, (p[0], p[1] - 4.5), [(0, 1.6), (.5, 1.6), (.6, 2.6), (.85, 2.4), (1, 1)], 'gun_brass', n=16)
    [g.slab([u(t, s * r * 1.05), u(t, s * r * 1.16), u(t + .006, s * r * 1.16), u(t + .006, s * r * 1.05)], -dz * .3, dz * .3, 'gun_dark', 0) for t in [.03 + i * .02 for i in range(46)]]
def shotgun():
    g = Rifle('shotgun', 94, .74, (92, 160), tilt=11.25); m = .0192; a, b = (172, 148.09), (619, 237); H = (249, 214.5); Q = 40; e = lambda s, d=0: along(a, b, s / math.dist(a, b), d)   # e: along the barrels from the breech, and down from their middle
    hinge = lambda r: out(g, *H, -.06, .06, [(0, r), (1, r)], 'gun_dark', 64)
    with g.piece('barrel'):
        pair(g, e(.45), b, 17.4, m, 'barrel_brown', 8.4); g.slab([e(6, 12), e(56, 12), e(52, 29), e(38, 32), e(10, 30)], -.0068, .0068, 'gun_steel', .001); g.slab([e(.2, 9), e(4, 9), e(4, 16), e(.2, 16)], -.0125, .0125, 'gun_steel', .0006)
    with g.piece('shell'): shotshell(g, swing(e(0), H, Q), swing(e(54), H, Q), 8.05, -m)
    out_ = tuple(q - p for p, q in zip(swing(e(0), H, Q), swing(e(-66), H, Q))); g.handling = dict(feed=dict(kind='rounds', piece='shell', way=out_, grab=(*swing(e(3), H, Q), -19.2), open=True), work=dict(piece='barrel', way=tuple(q - p for p, q in zip((380, 226), swing((380, 226), H, Q))), grab=(380, 226, 0), pivot=(*H, 0), axis=(0, 0, 1), degrees=-Q), trigger=dict(pivot=(157, 200), turn=14))
    knuckle(g, H, 28.7, -72, 45, .0292, 'gun_white')
    # The standing breech: a flat steel face with two firing pins.
    g.slab([e(-1.8, -17), e(.3, -17), e(.3, 17), e(-1.8, 17)], -.0335, .0335, 'gun_steel', .0006); [g.round(e(-1), e(.55), [(0, 2), (1, 2)], 'gun_dark', f * m, 16) for f in (1, -1)]
    g.slab(curve([(140, 150), (142, 132), (150, 126), (166, 126.6), e(0, -19.4), e(0, 31), (150, 178)], 3, sharp=(4, 5, 6, 0)), -.0365, .0365, 'gun_plate', .005); [out(g, 152, 150, f * .033, f * .039, [(0, 9), (.7, 9), (1, 7.5)], 'barrel_brown', 24) for f in (1, -1)]
    rec = g.slab(curve([(148, 160), (210, 172), (260, 183.2), (272, 197.4), (276.4, 217), (269, 234), (258, 239), (212, 229), (176, 217), (150, 207)], 4, sharp=(0, 9)), -.0305, .0305, 'gun_white', .005); cut(g, rec, lambda: g.slab([(170, 140), (258, 150), (258, 194), (176, 191)], -.0078, .0078, 'gun_dark', 0), True, True); g.on(curve([(158, 180), (208, 190), (250, 199), (261, 211), (262, 227), (212, 219), (178, 209), (158, 200)], 4, sharp=(0, 7)), .0305, .0009, 'gun_white', .0004)
    out(g, 249, 214.5, -.0335, .0335, [(0, 6.5), (.05, 7.5), (.95, 7.5), (1, 6.5)], 'barrel_brown', 24); out(g, 249, 214.5, -.0338, .0338, [(0, 3), (1, 3)], 'gun_dark', 12)
    for x, y in ((166, 188), (176, 204), (236, 203), (216, 217)): scr(g, x, y, .031, 3.2)
    scroll = [(182 + i * 4.6, 193 + i * 1.05 + (4.4 - i * .16) * math.sin(i * 1.15)) for i in range(12)]; cling(g, lambda x, y: .0315, curve(scroll, 4, False), 1, .0002, step=30); cling(g, lambda x, y: .0315, curve([(x, 2 * (193 + (x - 182) * .228) - y) for x, y in scroll], 4, False), 1, .0002, step=30)
    st = loft(g, [((151, 130), (151, 207), .0275), ((137, 127), (138, 206), .0255), ((120, 126), (125, 200), .0225), ((101, 127), (106, 186), .0205), ((78, 130), (87, 184), .0202), ((54, 135), (78, 188), .021), ((32, 146), (75, 195), .0215), ((19, 158), (73, 204), .0215), ((12, 174), (71, 213), .0212), ((10.5, 193), (64, 220), .0205)], 'gun_wood_red', 2.6, 36, 3, ends=(0, 2)); loft(g, [((10.5, 193.5), (64.5, 220.5), .0208), ((9.5, 197), (62.5, 223.6), .0208)], 'gun_black', 2.6, 36, 1, ends=(0, 1)); checker(g, st, ((86, 140), (120, 137), (124, 182), (96, 176)), 9, 9); drape(g, st, lambda z: scr(g, 36, 180, z, 3.4)); drape(g, st, lambda z: scr(g, 137, 190, z, 3.4))
    # Tang, top lever, hammers, triggers and guard.
    g.slab(curve([(92, 128), (120, 122.5), (146, 124), (146, 134), (118, 132)], 4, sharp=(2, 3)), -.0085, .0085, 'barrel_brown', .0014); g.slab(curve([(150, 131), (128, 132), (112, 127), (103, 117), (97, 112), (89, 113), (90, 109), (99, 108), (108, 111), (117, 121), (130, 124), (150, 124)], 4, sharp=(0, 11)), -.0066, .0066, 'barrel_brown', .002); [g.slab([(92 + i * 3, 108.2), (93.4 + i * 3, 108.1), (93.4 + i * 3, 111), (92 + i * 3, 111)], -.0068, .0068, 'gun_dark', .0002) for i in range(4)]
    strap(g, [(121, 197), (125, 212), (138, 223), (156, 229), (170, 228), (177, 221), (178, 210)], 5.2, .007, 'barrel_brown', .0014); g.slab([(116, 192), (184, 211), (182, 219), (118, 201)], -.0125, .0125, 'barrel_brown', .002)
    for x, z in ((138, .004), (153, -.004)):
        with g.piece('trigger' if x == 153 else ''): g.slab(curve([(x, 194), (x + 8, 195), (x + 7, 211), (x + 2, 219), (x - 2, 218), (x + 2, 210)], 4), z - .003, z + .003, 'barrel_brown', .0009)
    with g.piece('barrel'): wood(g, hinge)
    made.append(g)
def wood(g, hinge):
    fe = loft(g, [((264, 176), (256, 236), .0295), ((275, 178), (266, 238), .0295), ((297, 183), (287, 248), .031), ((321, 188), (311, 249), .031), ((337, 192), (328, 244), .0295), ((367, 198), (357, 250), .0305)], 'gun_wood_red', 2.8, 36, ends=(0, 0)); fd = loft(g, [((348, 194), (338, 245.6), .0302), ((367, 198), (357, 250), .0309), ((463, 218), (453, 269), .0309), ((564, 239), (553, 288), .030), ((577, 243), (566, 289), .0285)], 'gun_wood_red', 2.8, 36, ends=(1, 2)); cut(g, fe.o, lambda: hinge(28.8)); checker(g, fd, ((370, 219), (552, 256), (546, 279), (366, 242)), 28, 4)
    drape(g, fe, lambda z: scr(g, 300, 226, z, 3.6)); [out(g, 449, 247, f * (fd(449, 247) - .005), f * (fd(449, 247) + .0012), [(0, 8), (.85, 8), (1, 6.8)], 'barrel_brown', 24) for f in (1, -1)]; scr(g, 449, 247, fd(449, 247) + .0012, 3.4); loft(g, [((572, 241), (562.5, 290), .0302), ((579, 242.5), (569, 291), .0302)], 'gun_black', 2.8, 36, 1, ends=(.6, 1.2))
if want('shotgun'): shotgun()

def sawed_off():
    g = Rifle('sawed_off', 385, .62, (448, 194), True, 6.3); m = .0152; a, b = (356, 166.33), (11, 128); at = lambda t, d=0: along(a, b, t, d); H = (322, 200); Q = -45; e = lambda s, d=0: along(a, b, s / math.dist(a, b), -d)
    hinge = lambda r: out(g, *H, -.06, .06, [(0, r), (1, r)], 'gun_dark', 64); B = g.piece('barrel')
    with g.piece('barrel'):
        pair(g, e(.45), b, 15.6, m, 'gun_steel', 9.7); g.slab([e(5, 10), e(25, 10), e(21, 25), e(8, 25)], -.0058, .0058, 'gun_steel', .001); g.slab([e(.2, 9), e(4, 9), e(4, 15), e(.2, 15)], -.0105, .0105, 'gun_chrome', .0006); cut(g, g.slab([(298, 168), (330, 172), (330, 184), (298, 200)], -.0232, .0232, 'gun_chrome', .001), lambda: hinge(21.2))
    with g.piece('shell'): shotshell(g, swing(e(0), H, Q), swing(e(64), H, Q), 9.3, m)
    g.handling = dict(feed=dict(kind='rounds', piece='shell', way=tuple(q - p for p, q in zip(swing(e(0), H, Q), swing(e(-78), H, Q))), grab=(*swing(e(3), H, Q), 15.2), open=True), work=dict(piece='barrel', way=tuple(q - p for p, q in zip((200, 182), swing((200, 182), H, Q))), grab=(200, 182, 0), pivot=(*H, 0), axis=(0, 0, 1), degrees=Q), trigger=dict(pivot=(437, 217), turn=14))
    knuckle(g, H, 21.1, 152, 268, .0228, 'gun_chrome')
    g.slab([e(-1.8, -14.5), e(.3, -14.5), e(.3, 15), e(-1.8, 15)], -.0275, .0275, 'gun_steel', .0006); [g.round(e(-1), e(.55), [(0, 2.2), (1, 2.2)], 'gun_dark', f * m, 16) for f in (1, -1)]
    # Saw marks: bright raw steel at the cut ends.
    with g.piece('barrel'): [g.round(at(.994), at(1.003), [(0, 14.4), (1, 14), (1, 11), (0, 11)], 'gun_bright', f * m, 40) for f in (1, -1)]
    g.slab(curve([e(0, -17.6), (366, 141), (380, 141), (392, 152), (398, 162), (398, 214), (386, 221), (354, 216.5), e(0, 20)], 3, sharp=(0, 5, 6, 7, 8)), -.0285, .0285, 'gun_chrome', .0045); [g.slab(curve([(360, 160), (371, 158), (375, 172), (372, 190), (360, 192), (357.4, 176)], 4), *z, 'gun_chrome', .002) for z in ((.024, .0325), (-.0325, -.024))]
    fr = g.slab([(354, 183.8), (392, 186), (393, 217), (386, 221), (350, 216)] + [(322 + 20.4 * math.cos(math.radians(q)), 200 + 20.4 * math.sin(math.radians(q))) for q in range(150, 276, 9)], -.0235, .0235, 'gun_chrome', .0016); cut(g, fr, lambda: g.slab([(306, 160), (353.6, 160), (353.6, 194), (330, 192.6), (306, 190)], -.0068, .0068, 'gun_dark', 0), True, True); g.on([(306, 191), (350, 196), (350, 212), (306, 206)], .0235, .0008, 'gun_steel', .0004); out(g, 322, 200, -.0262, .0262, [(0, 5.5), (.05, 6.5), (.95, 6.5), (1, 5.5)], 'gun_steel', 24); out(g, 322, 200, -.0265, .0265, [(0, 2.6), (1, 2.6)], 'gun_dark', 12); [scr(g, x, y, .024, 3) for x, y in ((342, 206), (368, 209))]; scr(g, 384, 206, .0287, 3.4); scr(g, 382, 170, .0287, 3.4)
    cling(g, lambda x, y: .0285, curve([(366, 200), (372, 196), (380, 197), (388, 192), (390, 184)], 4, False), 1, .0002, step=30)
    with g.piece('barrel'): sawn_wood(g, hinge)
    sawn_rest(g); made.append(g)
def sawn_wood(g, hinge):
    fe = loft(g, [((302, 168), (301, 209), .0245), ((270, 165), (270, 207), .0268), ((200, 157), (200, 199), .0272), ((120, 149), (120, 186), .026), ((66, 144), (62, 174), .0242), ((48, 151), (47, 161), .0205)], 'gun_wood', 2.6, 36, ends=(0, 2)); fb = loft(g, [((303, 168), (302, 210), .0252), ((288, 167), (287, 209), .0266)], 'gun_black', 2.6, 36, 1, ends=(.5, .8)); [cut(g, w.o, lambda: hinge(21.2)) for w in (fe, fb)]; checker(g, fe, ((82, 162), (252, 180), (252, 199), (84, 178)), 25, 4); [out(g, 267, 190, f * (fe(267, 190) - .005), f * (fe(267, 190) + .0012), [(0, 7.5), (.85, 7.5), (1, 6.4)], 'gun_steel', 24) for f in (1, -1)]; scr(g, 267, 190, fe(267, 190) + .0012, 3.2)
def sawn_rest(g):
    st = loft(g, [((390, 164), (388, 217), .0255), ((408, 163), (404, 218), .0245), ((432, 164), (426, 219), .0215), ((462, 167), (450, 223), .0195), ((496, 174), (482, 233), .019), ((532, 184), (516, 249), .020), ((566, 197), (546, 264), .0212), ((598, 211), (570, 289), .0222), ((629, 228), (619, 298), .0225)], 'gun_wood', 2.6, 36, ends=(0, .8)); checker(g, st, ((440, 176), (498, 187), (488, 222), (436, 208)), 12, 8); [drape(g, st, lambda z, p=p: scr(g, *p, z, 3.2)) for p in ((403, 205), (402, 176))]
    g.slab(curve([(392, 160), (432, 160), (478, 166), (532, 183), (534, 188), (478, 172), (430, 167), (392, 168)], 4, sharp=(0, 7, 3)), -.0088, .0088, 'gun_chrome', .0014); [g.round((x, y), (x + .8, y - 4), [(0, 4), (.7, 4), (1, 3.4)], 'gun_steel', n=16) for x, y in ((494, 171), (521, 179))]
    g.slab(curve([(368, 154), (372, 147), (400, 150.5), (436, 141), (450, 137.5), (469, 138.5), (469, 154), (450, 156), (430, 159), (400, 160), (372, 160)], 4, sharp=(5, 6)), -.0052, .0052, 'gun_black', .0016); [g.slab([(452 + i * 4, 137.2), (454 + i * 4, 137.2), (454 + i * 4, 155), (452 + i * 4, 155)], -.0056, .0056, 'gun_rubber', 0) for i in range(4)]; g.round((384, 158), (384.4, 146), [(0, 9), (.9, 9), (1, 8)], 'gun_steel', n=24); g.slab([(428, 156), (438, 155), (440, 166), (428, 165)], -.0028, .0028, 'gun_black', .0006)
    strap(g, [(394, 215), (394.5, 228), (403, 239), (418, 246), (434, 250.5), (460, 251.5), (480, 250), (487, 243), (488, 232)], 3.8, .006, 'gun_black', .001); g.slab([(390, 214), (440, 217), (496, 232), (494, 239), (440, 224), (390, 221)], -.0095, .0095, 'gun_black', .0012)
    for x, z in ((452, -.0038), (431, .0038)):
        with g.piece('trigger' if x == 431 else ''): g.slab(curve([(x, 211), (x + 9, 212), (x + 6, 231), (x + 7, 243), (x + 2, 243), (x, 232)], 4), z - .003, z + .003, 'gun_steel', .0008)
if want('sawed_off'): sawed_off()

# ---- Winchester City-Killer: a bullpup pump gun with a pierced barrel jacket.
def combat_shotgun():
    g = Rifle('combat_shotgun', 242, .80, (170, 244), tilt=8.7); a, b = (196, 141), (629, 207.5); at = lambda t, d=0: along(a, b, t, d); F = .88
    jk = g.round(at(0), at(.695), [(0, 28), (.03, 30), (.06, 30), (.97, 34), (1, 32), (1, 26), (0, 24)], 'gun_bright', n=48, flat=F); H = ((.172, 7), (.255, 8), (.352, 9), (.463, 10), (.593, 11)); cut(g, jk, lambda: [g.slab([(at(t, -13)[0] + r * math.cos(i * math.tau / 22), at(t, -13)[1] + r * math.sin(i * math.tau / 22)) for i in range(22)], -.08, .08, 'gun_dark', 0) for t, r in H] + [g.slab([at(t - .018, -60), at(t + .018, -60), at(t + .018, 0), at(t - .018, 0)], -.0075, .0075, 'gun_dark', 0) for t, r in H]); g.round(at(.02), at(.68), [(0, 21), (1, 23.5)], 'gun_dark', n=32, flat=F)
    for t in (.0, .68): g.round(at(t), at(t + .02), [(0, 31 if t < .1 else 35), (.3, 32 if t < .1 else 36.4), (.7, 32 if t < .1 else 36.4), (1, 31 if t < .1 else 35)], 'gun_black', n=44, flat=F)
    bore(g, at(.68), at(.93), [(0, 27), (.97, 26.5)], 'gun_bright', 20, .1, 44); bore(g, at(.92), at(1), [(0, 26.6), (.08, 28.4), (.86, 28.4), (1, 26.5)], 'gun_black', 21, .97, 44); cling(g, tube_at(g, at(.68), at(.93), 27, 26.5), [at(.72, 14), at(.9, 14)], 1.2, .0002); [g.round(at(.905 + i * .009), at(.909 + i * .009), [(0, 27), (1, 27)], 'gun_dark', n=48) for i in range(2)]
    g.slab(curve([at(.695, -26), at(.7, -37), at(.74, -37), at(.775, -33), at(.8, -25)], 4, sharp=(0, 4)), -.0085, .0085, 'gun_black', .002); p = at(.885, -26); g.slab([(p[0] - 8, p[1] + 2), (p[0] - 2, p[1] - 7), (p[0] + 3, p[1] - 6), (p[0] + 6, p[1] + 3)], -.003, .003, 'gun_black', .0008); g.ball((p[0] + 1, p[1] - 5.5), 2, 'gun_whitelight')
    # Top rail and rear sight.
    [g.slab([at(t, -28), at(t, -36.5 - 3 * t), at(t + .055, -36.5 - 3 * t), at(t + .055, -28)], -.0062, .0062, 'gun_black', .001) for t in (.06, .205, .285, .385, .5, .62)]
    g.slab([at(.03, -28), at(.035, -42), at(.09, -42), at(.12, -35), at(.13, -28)], -.0105, .0105, 'gun_black', .0016); [out(g, *at(.065, -38), f * .009, f * .0145, [(0, 4), (.2, 5), (.9, 5), (1, 4)], 'gun_steel', 16) for f in (1, -1)]
    # Stock: a steel tube, a black collar, a rubber butt.
    tb = loft(g, [((42, 94), (40, 143), .0215), ((90, 98), (88, 149), .022), ((140, 104), (136, 158), .0225)], 'gun_steel', 3, 40, ends=(0, 0)); cling(g, tb, [(50, 122), (136, 133)], 3, .0003); drape(g, tb, lambda z: g.on([(66, 104), (78, 105.5), (78, 111), (66, 109.5)], z, .0004, 'gun_dark', .0002)); drape(g, tb, lambda z: [dsc(g, x, y, 3, z, .0006, 'gun_dark', 14) for x, y in ((56, 106), (120, 114), (120, 142))]); g.slab([(100, 99), (134, 103), (134, 109), (100, 105)], -.0065, .0065, 'gun_black', .001)
    g.round((134, 129), (212, 142), [(0, 25), (.04, 27.5), (.86, 28.5), (.88, 27), (.92, 27), (.94, 30), (1, 29)], 'gun_black', n=32, flat=.95); cs = tube_at(g, (134, 129), (212, 142), 27.5, 28.6, .95); cut(g, g.parts[-1], lambda: [g.slab([(147, 123.4), (191, 130.8), (191, 139.6), (147, 132.2)], *z, 'gun_dark', 0) for z in ((.0225, .07), (-.07, -.0225))], True)
    # Self-loading: a tab on each side runs in a slot, the left one with a hook for the free hand, and takes the cover of the port with it.
    with g.piece('bolt'):
        [g.slab([(164, 126.6), (190.6, 131.1), (190.6, 139.2), (164, 134.7)], *z, 'gun_plate', .0006) for z in ((.0228, .0296), (-.0296, -.0228))]; drape(g, cs, lambda z: g.on([(174, 125.5), (184, 127), (184, 142), (174, 140.5)], z + .0005, .004, 'gun_steel', .001))
        g.slab([(175.5, 129.4), (182.5, 130.6), (182.5, 139.4), (175.5, 138.2)], -.058, -.034, 'gun_steel', .0016); [g.slab([(175, 131 + i * 2.6), (183, 132.3 + i * 2.6), (183, 133.4 + i * 2.6), (175, 132.1 + i * 2.6)], -.0566, -.043, 'gun_dark', 0) for i in range(3)]
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(2, 84), grab=(105, 250)), work=dict(piece='bolt', way=(-25, -4.17), grab=(179, 134.5, -52), springs=True, stays=True, chambers=True, name='charging handle'), trigger=dict(pivot=(200, 238), turn=13), round=True, port=(180, 134, 32))
    cut(g, tb.o, lambda: g.slab([(76, 122), (132.6, 129), (132.6, 170), (76, 170)], -.0142, .0142, 'gun_dark', 0), True)
    g.round((203, 140.5), (206.5, 141), [(0, 29.6), (1, 29.6)], 'gun_steel', n=32, flat=.95)
    bt = loft(g, [((66, 95), (69, 172), .0185), ((52, 91), (53, 203), .0225), ((34, 89), (34, 206), .024), ((18, 90), (18, 196), .0245), ((11.5, 94), (11.5, 134), .023)], 'gun_rubber', 3.6, 28, 3, ends=(1, 1.5)); checker(g, bt, ((20, 100), (44, 103), (44, 160), (20, 160)), 7, 16, 'gun_plastic', 1.2, .0004); [cling(g, bt, [(19, 170 + i * 7), (50, 170 + i * 7)], 2, .0005, 'gun_black') for i in range(4)]; drape(g, bt, lambda z: allen(g, 57, 112, z, 3.6, 'gun_steel'))
    # Lower body.
    low = g.slab(curve([(98, 145), (140, 152), (214, 158), (268, 172), (268, 220), (244, 231), (212, 240), (178, 238), (158, 226), (156, 194), (146, 182), (100, 176)], 3, sharp=(0, 3, 4, 11, 10, 9)), -.0205, .0205, 'gun_plate', .0032); cut(g, low, lambda: g.slab([(90, 130), (136.4, 130), (136.4, 195), (90, 195)], -.0158, .0158, 'gun_dark', 0), True, True); g.on([(200, 160), (264, 170), (264, 178), (200, 168)], .0205, .0012, 'gun_steel', .0004); g.on([(162, 164), (194, 168), (196, 206), (164, 206)], .0205, .001, 'gun_plate', .0004); g.on([(198, 201), (222, 206), (222, 216), (198, 211)], .0205, .0004, 'gun_dark', 0); g.on([(200, 184), (232, 192), (232, 197), (200, 189)], .0205, .0004, 'gun_dark', 0); [g.line((108 + i * 7, 158), (112 + i * 7, 168), .0205, wide=2.6) for i in range(4)]
    for x, y in ((150, 160), (172, 226), (258, 214), (240, 224), (188, 198)): scr(g, x, y, .0207 + (.001 if x == 188 else 0), 3.2)
    out(g, 172, 213, -.0255, .0255, [(0, 4), (.08, 5), (.92, 5), (1, 4)], 'gun_steel', 18); g.on([(170, 210), (186, 214), (185, 218), (170, 217)], .023, .0022, 'gun_steel', .0006); pin(g, 214, 226, .0205, 3); dsc(g, 242, 210, 4.5, .0205, .0022, 'gun_black', 18); dsc(g, 242, 210, 2.4, .0227, .0004, 'gun_lamp', 12)
    with g.piece('magazine'):
        mag = g.slab([(72, 140), (134, 150), (134, 180), (130, 255), (103, 254.5), (81, 241), (76, 200)], -.0135, .0135, 'gun_black', .0026); g.slab([(70.5, 144), (100, 148), (102, 251), (80, 238), (75, 200)], -.0148, .0148, 'gun_grey', .002); [g.line((108 + i * 7, 186), (108 + i * 6.4, 236), .0135, 'gun_plate', 2.6, .001) for i in range(3)]; g.slab([(79, 236), (103, 248), (132, 248), (131, 257), (101, 257.5), (78, 243)], -.0158, .0158, 'gun_black', .0018); [g.line((78, 160 + i * 20), (96, 163 + i * 20), .0148, wide=1.6) for i in range(4)]
        neck(g, [(79, 128), (131, 134.4), (131, 156), (79, 150)], .0128, 'gun_plate')
    with g.piece('round'): shotshell(g, (81.5, 131), (129, 136.8), 7.2)
    grip = loft(g, [((156, 220), (192, 226), .0165), ((154, 238), (189, 244), .0152), ((143, 262), (181, 270), .0155), ((143, 282), (175, 292), .0155), ((149, 300), (168, 305), .0145)], 'gun_rubber', 2.8, 32, ends=(0, 2)); checker(g, grip, ((157, 244), (182, 249), (168, 286), (149, 279)), 6, 9, 'gun_plastic', 1.2, .0004); drape(g, grip, lambda z: allen(g, 170, 236, z, 3.4, 'gun_steel'))
    strap(g, [(185, 256), (190, 268), (199, 272.5), (216, 272.5), (218.5, 262), (221, 236)], 5.2, .0065, 'gun_black', .001, smooth=False)
    with g.piece('trigger'): g.slab(curve([(194, 229), (204, 229), (203, 246), (199, 259), (194, 259), (197, 247)], 4), -.0034, .0034, 'gun_steel', .0009)
    # Pump.
    pu = loft(g, [((266, 158), (264, 226), .0335), ((290, 160), (288, 230), .0385), ((330, 165), (328, 243), .040), ((380, 172), (376, 260), .0405), ((412, 178), (406, 270), .038)], 'gun_black', 4, 32, ends=(1, 2)); [cling(g, pu, [(300 + i * 13, 178 + i * 2), (297 + i * 13, 228 + i * 4.4)], 6.5, .0017, 'gun_plastic', 5) for i in range(8)]; [cling(g, pu, [(293.5 + i * 13, 178 + i * 2), (290.5 + i * 13, 226 + i * 4.4)], 5, .0003, 'gun_dark', 6) for i in range(9)]; drape(g, pu, lambda z: [scr(g, x, y, z, 3.4) for x, y in ((276, 178), (275, 212), (401, 190), (396, 252))])
    a2, b2 = (398, 226), (504, 242); g.round(a2, b2, [(0, 21), (.72, 21), (.73, 23), (.96, 23), (1, 20)], 'gun_black', n=32); at2 = lambda t, d=0: along(a2, b2, t, d); g.round(at2(1), at2(1.04), [(0, 11), (.6, 11), (1, 9)], 'gun_steel', n=6); g.slab([at2(.2, 14), at2(.2, -28), at2(.7, -28), at2(.7, 14)], -.017, .017, 'gun_black', .003); S2 = tube_at(g, a2, b2, 21, 21); drape(g, S2, lambda z: g.on([at2(.36, -9), at2(.67, -9), at2(.67, 1), at2(.36, 1)], z, .0022, 'gun_bright', .0008)); [g.round(at2(.76 + i * .05), at2(.78 + i * .05), [(0, 23.6), (1, 23.6)], 'gun_dark', n=32) for i in range(4)]; g.slab([at(.675, 10), at(.7, 10), (500, 232), (488, 230)], -.012, .012, 'gun_black', .002); g.slab([(505, 222), (513, 224), (512, 233), (503, 234)], -.006, .006, 'gun_black', .001)
    made.append(g)
if want('combat_shotgun'): combat_shotgun()

# ---- H&K CAWS: a round-shouldered bullpup under a carrying handle.
def hk_caws():
    g = Rifle('hk_caws', 268, .84, (502, 254), True, -3.7); a, b = (262, 214.5), (12, 230.5); at = lambda t, d=0: along(a, b, t, d)
    g.round(a, at(.86), dense([(0, 16), (.75, 18.6), (.76, 20.5), (.79, 20.5), (.8, 21), (1, 21.5)]), 'gun_bright', n=40); bore(g, at(.84), b, [(0, 21), (.06, 23), (.55, 24), (.6, 26.5), (.92, 27), (1, 24.5)], 'gun_bright', 13, .4, 40); g.round(at(.925), at(1.002), [(0, 26), (.1, 28), (.85, 28), (1, 25), (1, 16), (.7, 13.4)], 'gun_black', n=40); g.round(at(.78), at(.788), [(0, 20.9), (1, 20.9)], 'gun_dark', n=40)
    cut(g, g.parts[-3], lambda: [g.slab([at(t, 4), at(t + .012, 4), at(t + .012, -4), at(t, -4)], -.06, .06, 'gun_dark', 0) for t in (.86, .885)]); g.round(at(.0), at(.03), [(0, 21), (.8, 21), (1, 18)], 'gun_black', n=40); g.slab([at(.94, -26), at(.93, -33), at(.915, -33), at(.89, -25)], -.0025, .0025, 'gun_black', .0006)
    # Bright front housing in three rings over a dark core.
    loft(g, [((262, 170), (274, 268), .0275), ((410, 166), (404, 248), .0275)], 'gun_dark', 4, 40, ends=(0, 0)); so = lambda secs, en: loft(g, secs, 'gun_bright', 4.2, 36, 3, ends=en)
    so([((245, 171), (262, 269), .0265), ((254, 166.5), (269, 274.5), .0295), ((275, 165), (282, 273.5), .0302)], (2.5, .8)); so([((280, 165), (287, 273), .0302), ((290, 165), (299, 272), .0302)], (.8, .8)); hs = so([((295.5, 164.6), (304.5, 271.4), .0302), ((340, 164), (340, 265), .0302), ((414, 163), (408, 252), .0302)], (.8, 0))
    cut(g, hs.o, lambda: [g.slab([(324, 204), (400, 200), (396, 243), (322, 249)], *z, 'gun_dark', 0) for z in ((.0275, .06), (-.06, -.0275))]); g.slab([(322, 202), (402, 198), (398, 245), (320, 251)], -.0279, .0279, 'gun_steel', 0); [g.line((330, 210 + i * 7), (394, 206.5 + i * 7 - .5), .0279, wide=2.2) for i in range(6)]; [scr(g, x, y, .0302, 3.4) for x, y in ((314, 212), (314, 256), (311, 186))]; g.text('H&K CAWS', (328, 190), 8, .0302, 'gun_dark', .0002, 2.5)
    g.slab([(222, 226), (258, 222), (266, 280), (257, 278), (244, 268), (224, 254)], -.0215, .0215, 'gun_black', .0035); out(g, 240, 247, -.0235, .0235, [(0, 5), (.04, 6), (.96, 6), (1, 5)], 'gun_steel', 20)
    under = g.slab([(300, 258), (408, 242), (510, 214), (592, 202), (586, 226), (548, 238), (500, 244), (456, 262), (440, 256), (390, 256), (306, 270)], -.0215, .0215, 'gun_black', .0035); cut(g, under, lambda: g.slab([(514.4, 190), (580, 180), (580, 250), (514.4, 256)], -.0168, .0168, 'gun_dark', 0), True, True); g.slab([(514, 214), (580.4, 204), (580.4, 207), (514, 217.6)], -.0169, .0169, 'gun_dark', 0); [g.line((330 + i * 12, 262 - i * 1.3), (334 + i * 12, 256 - i * 1.6), .0215, 'gun_plate', 2) for i in range(8)]
    # Rear housing.
    rear = g.slab(curve([(371, 157), (374, 144), (382, 138), (402, 138), (432, 144), (610, 148), (629, 160), (617, 192), (600, 223), (584, 224), (576, 207), (500, 219), (424, 237), (409, 233), (412, 212), (414, 194), (408, 180), (396, 173), (376, 167)], 3, sharp=(5, 6, 8, 9, 10, 12, 13)), -.0315, .0315, 'gun_grey', .0085)
    for o in g.parts[-1:]: o.modifiers['b'].segments = 4
    cut(g, rear, lambda: [g.slab([(520, 164), (560, 163), (560, 177), (520, 179)], -.06, -.0265, 'gun_dark', 0)]); g.slab([(518, 162), (562, 161), (562, 179), (518, 181)], -.0268, -.02, 'gun_dark', 0)
    # The cocking handle lies on top under the carrying handle and reaches out to the left; the bolt behind the port goes with it.
    g.slab([(488, 145.7), (551, 145.7), (551, 149), (488, 149)], -.0036, .0036, 'gun_dark', 0)
    with g.piece('bolt'):
        g.slab([(519.6, 163.6), (560.4, 162.8), (560.4, 177.4), (519.6, 179)], -.0292, -.0262, 'gun_steel', .0006); [g.slab([(525 + i * 5, 166), (526.6 + i * 5, 166), (526.6 + i * 5, 175), (525 + i * 5, 175)], -.0295, -.028, 'gun_dark', 0) for i in range(3)]
        g.slab(curve([(489, 156), (489.5, 142), (492, 136.4), (498, 136), (500, 141), (501.5, 156)], 3, sharp=(0, 5)), -.0031, .0031, 'gun_steel', .0008); g.slab(curve([(489.6, 143), (490, 137), (494, 134.6), (499, 136), (500.4, 143)], 3), -.012, .040, 'gun_black', .0018); [g.slab([(489, 135.4 + i * 2.3), (501, 135.4 + i * 2.3), (501, 136.3 + i * 2.3), (489, 136.3 + i * 2.3)], .024, .0385, 'gun_plate', 0) for i in range(3)] if 0 else None
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(6, 82), grab=(530, 290)), work=dict(piece='bolt', way=(44, 1), grab=(495, 139, 32), springs=True, stays=True, chambers=True, name='charging handle'), trigger=dict(pivot=(461, 254), turn=13), round=True, port=(540, 170, -31))
    g.on([(460, 178), (602, 172), (612, 180), (598, 198), (466, 212)], .0315, .0012, 'gun_grey', .0006); g.line((444, 158), (618, 160), .0315, wide=2.4); cling(g, lambda x, y: .0315, [(425, 152), (437, 166), (440, 224)], 2.6, .0003)
    g.on([(478, 184), (512, 182), (512, 192), (478, 194)], .0327, .001, 'gun_plate', .0004); g.text('CAL 12', (481, 191), 5, .0337, 'gun_white', .0002, 2); [g.line((566 + i * 7, 180), (563 + i * 7, 194), .0327, wide=2.6) for i in range(4)]; [scr(g, x, y, .0317, 3.4) for x, y in ((428, 216), (428, 188), (608, 168), (590, 212), (450, 166))]; out(g, 540, 188, .031, .037, [(0, 7), (.5, 7), (.6, 6), (1, 6)], 'gun_plate', 22); out(g, 540, 188, -.031, -.037, [(0, 7), (.5, 7), (.6, 6), (1, 6)], 'gun_plate', 22); g.on([(538, 182), (542, 182), (543, 190), (537, 190)], .0365, .0012, 'gun_steel', .0004); g.on([(496, 200), (520, 196), (520, 203), (496, 207)], .0327, .0014, 'gun_black', .0005); g.ball((514, 200), 2.2, 'gun_lamp', .034); g.ball((503, 202), 2.2, 'gun_glow', .034)
    g.slab([(616, 149), (631, 160), (619, 193), (602, 225), (591, 224), (608, 190), (618, 163), (609, 151)], -.0312, .0312, 'gun_rubber', .006); [g.slab([(622.5 - i * 5.2, 170 + i * 11), (627 - i * 5.2, 171 + i * 11), (625.5 - i * 5.2, 174 + i * 11), (621 - i * 5.2, 173 + i * 11)], -.0318, .0318, 'gun_plastic', .0006) for i in range(5)]
    # Carrying handle, which is the sight as well.
    g.slab(curve([(440, 152), (445, 124), (449, 104), (462, 91), (478, 88), (500, 92), (500, 124), (486, 126), (474, 133), (466, 152)], 4, sharp=(0, 9, 5, 6)), -.0135, .0135, 'gun_black', .004); g.slab([(452, 130), (468, 128), (462, 150), (447, 150)], -.0145, .0145, 'gun_grey', .002)
    a, b = (594, 116), (474, 108); at = lambda t, d=0: along(a, b, t, d); g.round(a, b, [(0, 9), (.02, 11.5), (.12, 11.5), (.14, 10.4), (.78, 10.8), (.82, 14.5), (.98, 14.5), (1, 13)], 'gun_plate', n=40); g.round(at(-.004), at(.01), [(0, 8), (1, 8)], 'gun_glass', n=24); [g.round(at(.2 + i * .05), at(.215 + i * .05), [(0, 11.2), (1, 11.2)], 'gun_dark', n=40) for i in range(9)]; g.slab([(560, 122), (586, 122), (590, 142), (596, 152), (550, 152), (558, 140)], -.0125, .0125, 'gun_black', .0028); g.slab([(476, 146), (556, 146), (556, 151), (476, 151)], -.0105, .0105, 'gun_black', .001); g.round((474, 107), (447, 105.2), [(0, 14), (.9, 13), (1, 11), (1, 9), (.8, 9)], 'gun_black', n=36); g.round((451, 105.5), (450, 105.4), [(0, 9.4), (1, 9.4)], 'gun_glass', n=24); [scr(g, x, y, .0137, 3.2) for x, y in ((458, 118), (573, 134))]; knob(g, (530, 101), (531, 92), 5.5, 'gun_black')
    # Grip, trigger, guard and the magazine behind the grip.
    gr = loft(g, [((490, 230), (514, 226), .0165), ((486, 250), (512.4, 256), .0165), ((466, 263), (508, 276), .017), ((454, 279), (503, 292), .017), ((454, 297), (499, 303), .0165), ((467, 311), (491, 311), .0145)], 'gun_bright', 2.6, 36, ends=(0, 2)); [cling(g, gr, [(470 - i * 3.4, 270 + i * 7), (497 - i * 1.6, 277 + i * 6)], 2, .0003) for i in range(5)]; drape(g, gr, lambda z: scr(g, 499, 262, z, 3.2)); g.slab([(478, 240), (513.6, 233.2), (513.6, 247.6), (482, 256)], -.0195, .0195, 'gun_black', .0025)
    strap(g, [(436, 254), (437, 272), (443, 281), (456, 284), (464, 280)], 4.4, .006, 'gun_black', .001)
    with g.piece('trigger'): g.slab(curve([(456, 247), (466, 245), (462, 264), (454, 272), (450, 270), (456, 263)], 4), -.0034, .0034, 'gun_steel', .0009)
    with g.piece('magazine'):
        mg = g.slab(curve([(516.4, 217.4), (577, 209), (577.6, 227), (570, 246), (556, 262), (548, 286), (528, 299), (512, 296), (507.6, 286), (513.6, 260), (516, 244)], 3, sharp=(0, 1)), -.0155, .0155, 'gun_black', .0035); [g.line((526 + i * 11, 236 - i * 3), (520 + i * 9, 284 - i * 7), .0155, 'gun_plate', 3, .0011) for i in range(3)]; g.slab(curve([(504, 283), (510, 299), (529, 302), (550, 288), (548, 281), (527, 293), (513, 291)], 3), -.0172, .0172, 'gun_plate', .0016)
        cut(g, mg, lambda: g.slab([(519, 200), (574.4, 196), (574.4, 219), (519, 227)], -.0128, .0128, 'gun_dark', 0), True, True); [g.slab([(570, 209.8), (530, 215.2), (530, 217), (570, 211.6)], f * .0088, f * .0146, 'gun_black', .0004) for f in (1, -1)]
    with g.piece('round'): shotshell(g, (572, 212.6), (524, 219.2), 7)
    [g.slab([(515, 214), (533, 211), (533, 225), (517, 226)], f * .0205, f * .0225, 'gun_white', .0006) for f in (1, -1)]; dsc(g, 524, 218, 3, .0225, .0006, 'gun_dark', 12)
    made.append(g)
if want('hk_caws'): hk_caws()
