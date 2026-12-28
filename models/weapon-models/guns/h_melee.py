# The melee weapons: clubs, prods, hammers, knives and spears. Coordinates are those of the enlarged picture (see BRIEF.md).
import random
def smooth(rows, steps=5):
    """A smooth open line through rows of any numbers (position and radii together)."""
    out = []; n = len(rows)
    for i in range(n - 1):
        b, c = rows[i], rows[i + 1]; a = rows[i - 1] if i else b; d = rows[i + 2] if i + 2 < n else c
        for k in range(steps): u = k / steps; out.append(tuple(.5 * (2 * b[j] + (c[j] - a[j]) * u + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * u * u + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * u ** 3) for j in range(len(b))))
    return out + [tuple(rows[-1])]
def split(o, angle=.7): m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = angle; return o
def loft(g, rows, mat, n=20, p=2, shape=None, crisp=.7):
    """A body swept along rows of (x, y, z in metres, half width on the page, half width towards the viewer, both in picture units). p squares the section off; shape(i, angle) dents it."""
    c = [g.at(r[0], r[1], r[2]) for r in rows]; bm = bmesh.new(); loops = []; up = None
    for i, r in enumerate(rows):
        T = (c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]).normalized()
        if up is None: up = T.cross(Vector((0, 1, 0))) if abs(T.y) < .9 else Vector((0, 0, 1))
        up = (up - T * up.dot(T)).normalized(); side = up.cross(T).normalized(); loop = []
        for k in range(n):
            q = k * math.tau / n; co, si = math.cos(q), math.sin(q); f = (abs(co) ** p + abs(si) ** p) ** (-1 / p) * (shape(i, q) if shape else 1)
            loop.append(bm.verts.new(c[i] + (up * co * f * r[3] + side * si * f * r[4]) * g.m))
        loops.append(loop)
    for a, b in zip(loops, loops[1:]): [bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])) for k in range(n)]
    bm.faces.new(loops[0]); bm.faces.new(loops[-1]); return split(g.add(bm, mat), crisp)
def carve_out(o, pts, g):
    """Cuts an outline right through a part."""
    c = g.slab(pts, -.05, .05, 'gun_steel', 0); g.parts.remove(c); o.modifiers.clear(); m = o.modifiers.new('cut', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = c; m.solver = 'EXACT'; b = o.modifiers.new('b', 'BEVEL'); b.width = .0011; b.segments = 2; b.limit_method = 'ANGLE'; b.angle_limit = .8; b.harden_normals = True
    bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me; bpy.data.objects.remove(c); split(o)
def cable(g, pts, r, mat, steps=6, n=10): return loft(g, smooth([(*p[:2], (p[2] if len(p) > 2 else 0), r, r) for p in pts], steps), mat, n)
def along(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
def wrap(g, a, b, r, turns, wide, high, mat, kind='tape', way=1, flat=1, seg=22, start=0, sink=1.5, rough=.0):
    """Tape or cord wound round a handle from a to b. r is a number or a function of how far along."""
    R = r if callable(r) else (lambda t: r); A, B = g.at(*a), g.at(*b); L = (B - A).length; d = (B - A) / L; side = Vector((0, 1, 0)); up = d.cross(side).normalized(); bm = bmesh.new(); last = None; N = int(abs(turns) * seg); rnd = random.Random(7)
    sec = {'tape': [(-.5, -sink), (-.5, high), (-.3, high * 1.08), (.5, high * .3), (.5, -sink)], 'cord': [(-.5, -sink), (-.42, high * .5), (-.2, high * .93), (0, high), (.2, high * .93), (.42, high * .5), (.5, -sink)], 'flat': [(-.5, -sink), (-.46, high * .8), (-.36, high), (.36, high), (.46, high * .8), (.5, -sink)]}[kind]; first = None; wob = [rnd.uniform(-rough, rough) for _ in range(int(abs(turns)) + 3)]
    for i in range(N + 1):
        t = i / N; q = start + way * i / seg * math.tau; row = []; w = wob[i // seg] * (1 - i % seg / seg) + wob[i // seg + 1] * (i % seg / seg)
        for x, h in sec:
            u = t + (x * wide * (1 + w * .3) + w * 2) * g.m / L; k = R(max(0, min(1, u))) + h; row.append(bm.verts.new(A + d * (u * L) + (up * math.cos(q) + side * math.sin(q) * flat) * k * g.m))
        if last: [bm.faces.new((last[j], last[(j + 1) % len(sec)], row[(j + 1) % len(sec)], row[j])) for j in range(len(sec))]
        else: first = row
        last = row
    bm.faces.new(first); bm.faces.new(last); return split(g.add(bm, mat), .9)
def blade(g, top, bot, thick, mat, edge=None, prof=None, taper=.55, marks=(), steps=5, nick=0, seed=1):
    """A knife blade between two outlines with the same number of points, tip first. prof lists (how far from top to bottom, share of the half thickness, is it a crisp line); faces past the crisp line that is named by edge get the edge's material."""
    prof = prof or [(0, .7, 1), (.035, 1, 1), (.62, 1, 1), (.965, .1, 1), (1, .012, 1)]; T, B = smooth(top, steps), smooth(bot, steps); rnd = random.Random(seed); bm = bmesh.new(); loops = []; n = len(T); m = len(prof)
    for i, (a, b) in enumerate(zip(T, B)):
        f = 1 - (1 - taper) * (1 - i / (n - 1)) ** 1.5; w = math.hypot(b[0] - a[0], b[1] - a[1]) * g.m; f = min(f, .12 + w / thick * .5); e = max(0, rnd.random() - .72) * nick; loop = []
        for sgn, ps in ((1, prof), (-1, prof[::-1])):
            for s, z, _ in ps: z = z(i / (n - 1)) if callable(z) else z; s = s - (e if s > .9 else 0); loop.append(bm.verts.new(g.at(a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s, sgn * z * f * thick / 2)))
        loops.append(loop)
    k = 2 * m; crisp = {i for i, q in enumerate(prof) if q[2]}; crisp |= {k - 1 - i for i in crisp}; cut = edge[1] if edge else 9
    for a, b in zip(loops, loops[1:]):
        for j in range(k):
            fc = bm.faces.new((a[j], a[(j + 1) % k], b[(j + 1) % k], b[j])); s = (j + .5) if j < m else (k - 1 - j - .5)
            if edge and (s > cut if cut >= 0 else s < -cut): fc.material_index = 1
            if j in crisp: bm.edges.get((a[j], b[j])).smooth = False
    for q in (loops[0], loops[-1]):
        fc = bm.faces.new(q); [setattr(e, 'smooth', False) for e in fc.edges]
    o = g.add(bm, mat)
    if edge: o.data.materials.append(material(edge[0]))
    return o
def pillow(g, top, bot, thick, mat, steps=5, p=1.5, n=9, taper=1):
    """A body between two outlines, rounded over from top to bottom like something whittled or cast."""
    prof = [(.5 - .5 * math.cos(i * math.pi / (n - 1)), max(.03, math.sin(i * math.pi / (n - 1)) ** (1 / p)), 0) for i in range(n)]; return blade(g, top, bot, thick, mat, None, prof, taper, steps=steps)
def edged(g, pts, thick, inset, mat, edge, z=0):
    """A plate cut to any outline and ground sharp all round."""
    parts = []; bm = bmesh.new(); area = sum(pts[i - 1][0] * p[1] - p[0] * pts[i - 1][1] for i, p in enumerate(pts)); sg = 1 if area > 0 else -1; n = len(pts); inner = []
    for i, p in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % n]; u = Vector((p[0] - a[0], p[1] - a[1])).normalized(); v = Vector((b[0] - p[0], b[1] - p[1])).normalized(); nu, nv = Vector((-u.y, u.x)) * sg, Vector((-v.y, v.x)) * sg; h = nu + nv; h = h.normalized() if h.length > .05 else nu; k = min(2.4, 1 / max(.2, h.dot(nu))); inner.append((p[0] + h.x * inset * k, p[1] + h.y * inset * k))
    rim = [bm.verts.new(g.at(*p, z)) for p in pts]
    for f in (1, -1):
        r = [bm.verts.new(g.at(*p, z + f * thick / 2)) for p in inner]
        for i in range(n): fc = bm.faces.new((rim[i], rim[(i + 1) % n], r[(i + 1) % n], r[i])); fc.material_index = 1; bm.edges.get((r[i], r[(i + 1) % n])).smooth = False; bm.edges.get((rim[i], r[i])).smooth = False; bm.edges.get((rim[i], rim[(i + 1) % n])).smooth = False
        bm.faces.new(r)
    o = g.add(bm, mat); o.data.materials.append(material(edge)); return o
def prism(g, a, b, rows, mat, bevel=.002, seg=2):
    """A block along a to b; rows are (how far, half width on the page, half width towards the viewer, cut corner), all in picture units."""
    A, B = g.at(*a), g.at(*b); d = (B - A).normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized(); bm = bmesh.new(); L = []
    for t, h, w, c in rows: L.append([bm.verts.new(A + (B - A) * t + (up * x + side * y) * g.m) for x, y in ((h, w - c), (h - c, w), (c - h, w), (-h, w - c), (-h, c - w), (c - h, -w), (h - c, -w), (h, c - w))])
    for p, q in zip(L, L[1:]): [bm.faces.new((p[i], p[(i + 1) % 8], q[(i + 1) % 8], q[i])) for i in range(8)]
    bm.faces.new(L[0]); bm.faces.new(L[-1]); return g.add(bm, mat, bevel, seg)
def roundtext(g, words, a, b, r, t, size, mat, lift=.0005, up_=0, spin=(0,), wide=None):
    """Lettering bent round a turned body. t is where it starts, up_ how far above the middle line the letters stand."""
    A, B = g.at(*a), g.at(*b); L = (B - A).length; d = (B - A) / L; side = Vector((0, 1, 0)); up = d.cross(side).normalized(); R = r if callable(r) else (lambda q: r)
    if up.z < 0: up = -up
    if words == 'O':
        me = None
    for f in (-1, 1):
        c = bpy.data.curves.new('t', 'FONT'); c.body = words; c.size = size * 1.4; c.resolution_u = 3; o = bpy.data.objects.new('t', c); bpy.context.collection.objects.link(o); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > size * .35], cuts=1); bmesh.ops.triangulate(bm, faces=bm.faces[:]); W = max(v.co.x for v in bm.verts); k = (wide / W) if wide else 1
        right = (f == -1) != (d.x < 0) # which way the words run on this side
        if g.left: right = right
        for v in bm.verts:
            x, y = v.co.x * k, v.co.y + up_; x = x if right else W * k - x; u = t + x * g.m / L; q = y / R(u); v.co = A + d * (u * L) + (up * math.sin(q) + side * f * math.cos(q)) * (R(u) * g.m - .0002)
        e = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
        for v in e['geom']:
            if isinstance(v, bmesh.types.BMVert): p = A + d * (v.co - A).dot(d); v.co += (v.co - p).normalized() * (lift + .0002)
        g.add(bm, mat, 0, smooth=False)
def hoop(g, c, rx, ry, r, mat, z=0, n=28, a0=0, a1=math.tau, tilt=0, rz=None):
    """A ring standing in the page."""
    full = a1 - a0 > 6.28; rows = []
    for i in range(n + 1): q = a0 + (a1 - a0) * i / n; x, y = rx * math.cos(q), ry * math.sin(q); rows.append((c[0] + x * math.cos(tilt) - y * math.sin(tilt), c[1] + x * math.sin(tilt) + y * math.cos(tilt), z, r, rz or r))
    return loft(g, rows, mat, 12)
def spring(g, a, b, r, wire, turns, mat, seg=26):
    A, B = Vector(a), Vector(b); d = (B - A).normalized(); nrm = Vector((-d.y, d.x)); R = r if callable(r) else (lambda t: r); rows = []; N = int(turns * seg)
    for i in range(N + 1):
        t = i / N; q = i / seg * math.tau; e = min(1, t * turns * 1.0, (1 - t) * turns * 1.0); p = A + (B - A) * t + nrm * R(t) * math.cos(q); rows.append((p.x, p.y, R(t) * math.sin(q) * g.m, wire, wire))
    return loft(g, rows, mat, 10)
def turn(g, F, us, mat, v=0, **k):
    """Lathe along a frame's axis from rows of (u, radius)."""
    u0, u1 = us[0][0], us[-1][0]; k.setdefault('n', 30); return g.round(F(u0, v), F(u1, v), [((u - u0) / (u1 - u0), r) for u, r in us], mat, **k)
def frame(angle, v0=0):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle)); return lambda u, v=0: (u * c + (v + v0) * s, -u * s + (v + v0) * c)
def bolt(g, x, y, z, r, mat='gun_steel', high=.002):
    """A six sided bolt head on a washer, on both sides."""
    ring = lambda R, n, a=0: [(x + R * math.cos(a + i * math.tau / n), y + R * math.sin(a + i * math.tau / n)) for i in range(n)]; g.on(ring(r * 1.45, 14), z, high * .35, 'gun_plate', 0)
    for f in (1, -1): g.slab(ring(r, 6, .3), f * (z - .0005), f * (z + high * .8), mat, 0); g.slab(ring(r * .82, 6, .3), f * (z + high * .7), f * (z + high), mat, 0)
def rivet(g, x, y, z, r, mat='gun_steel', flat=.45, n=12):
    for f in (1, -1): bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=n, v_segments=6, radius=r * g.m); bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, 'X'), verts=bm.verts); bmesh.ops.scale(bm, vec=(1, flat, 1), verts=bm.verts); bmesh.ops.translate(bm, vec=g.at(x, y, f * z), verts=bm.verts); g.add(bm, mat)

WANT = [n for n in os.environ.get('ONLY', '').split(',') if n]
def wanted(*names): return not WANT or any(n in WANT for n in names)
# ---- police baton: a side handled truncheon
def police_baton():
    g = Gun('police_baton', 5, .58, (548, 107), True, -22.7, True); F = frame(22.7, 310.8)
    turn(g, F, [(-128, 3), (-126, 10), (-121, 16), (-113, 19.6), (-102, 20.6), (380, 20.6)], 'gun_steel', n=36)
    turn(g, F, [(452, 20.6), (454, 20.6), (538, 20.6)], 'gun_steel', n=36)
    turn(g, F, [(376, 20.6), (377, 22.6), (396, 22.6), (398, 21.2), (432, 21.2), (434, 22.6), (453, 22.6), (454, 20.6)], 'gun_black', n=36)
    turn(g, F, [(533, 20.6), (534, 22), (546, 22), (549, 20.4), (552, 14), (553, 5)], 'gun_rubber', n=32)
    for u in (464, 472, 480, 488, 496, 504, 512, 520): turn(g, F, [(u, 20.4), (u + 1, 21.7), (u + 4.4, 21.7), (u + 5.4, 20.4)], 'gun_black', n=32)
    for u in (-92, -86, 356, 362): turn(g, F, [(u, 20.4), (u + .8, 21.3), (u + 2.6, 21.3), (u + 3.4, 20.4)], 'gun_steel', n=32)
    a, b = (471, 158), (524, 326); g.round(along(a, b, -.07), b, [(0, 15), (.075, 15), (.08, 23), (.12, 22.7), (.145, 20), (.175, 17.4), (.21, 16.3), (.26, 16), (.42, 18), (.51, 18.4), (.6, 18), (.74, 15.6), (.8, 14.2), (.84, 14), (.875, 15), (.9, 17.2), (.925, 19.8), (.945, 20.8), (.965, 20.8), (.982, 19.6), (.994, 16.5), (1, 12)], 'gun_steel', n=36)
    for i in range(9): t = .29 + i * .05; c = along(a, b, t); R = 18.9 - abs(i - 4.4) * .28; g.round(c, along(a, b, t + .03), [(0, R - 1.6), (.2, R), (.8, R), (1, R - 1.6)], 'gun_rubber', n=28)
    c = along(a, b, .94); g.round(along(a, b, .995), along(a, b, 1.012), [(0, 8), (.7, 8), (1, 6.5)], 'gun_steel', n=6)
    roundtext(g, 'POLICE', F(-60), F(340), 21, .28, 15, 'gun_rubber', .0008, up_=-7); roundtext(g, 'PR-24', F(-60), F(340), 21, .72, 8, 'gun_rubber', .0008, up_=-3)
    x, y = F(414); rivet(g, x, y, 21 * g.m, 5, 'gun_steel'); made.append(g)

if wanted('police_baton'): police_baton()
# ---- cattle prod
def cattle_prod():
    g = Gun('cattle_prod', 160, .62, (534, 57), True, -33.8, True); F = frame(33.8, 341)
    spring(g, F(-152), F(4), lambda t: 32 if t < .86 else 32 - (t - .86) * 75, 5.2, 7.4, 'gun_steel'); turn(g, F, [(-160, 1), (-156, 7), (-140, 9), (-138, 6), (0, 6)], 'gun_copper', n=18)
    turn(g, F, [(-8, 14), (-7, 24), (-2, 27.5), (30, 29), (33, 27)], 'gun_black'); [turn(g, F, [(u, 28), (u + 1, 30.5), (u + 5, 30.5), (u + 6, 28)], 'gun_dark') for u in (4, 13, 22)]
    turn(g, F, [(30, 26.5), (270, 26.5)], 'iron_brown'); turn(g, F, [(32, 26), (33, 27.6), (92, 27.6), (93, 26)], 'gun_yellow'); turn(g, F, [(158, 26), (159, 27.6), (176, 27.6), (177, 26)], 'gun_yellow'); turn(g, F, [(188, 26), (189, 27.6), (204, 27.6), (205, 26)], 'gun_yellow')
    wrap(g, F(177), F(188), 27, 1, 13, 1.2, 'gun_tape', 'flat')
    turn(g, F, [(118, 9), (119, 11), (126, 11), (127, 8.5), (258, 8.5), (270, 8.5)], 'gun_steel', v=-33, n=20); turn(g, F, [(96, 2), (99, 5), (112, 5), (113, 8), (119, 8)], 'gun_copper', v=-33, n=16)
    for u in (108, 232): turn(g, F, [(u, 26), (u + 1, 29.4), (u + 9, 29.4), (u + 10, 26)], 'gun_steel'); x0, y0 = F(u, -28); x1, y1 = F(u + 10, -28); x2, y2 = F(u + 10, -14); x3, y3 = F(u, -14); g.slab([(x0, y0), (x1, y1), (x2, y2), (x3, y3)], -.008, .008, 'gun_steel', .0008)
    for u in (140, 218): rivet(g, *F(u, 0), 26.3 * g.m, 4)
    g.slab([F(210, -7), F(226, -7), F(226, 7), F(210, 7)], 24 * g.m, 28.5 * g.m, 'gun_black', .001); g.round(F(218), F(218.01), [(0, 1), (1, 1)], 'gun_black'); g.disc(*F(214, 0), 4.4, 28 * g.m, .0024, 'gun_red', 18)
    # the power pack: a coil drum round the body and a battery riding on it
    turn(g, F, [(262, 26), (264, 37), (270, 40), (288, 40), (290, 44)], 'gun_grey', v=4); turn(g, F, [(288, 40), (290, 49), (302, 50), (304, 45)], 'gun_copper', v=4); turn(g, F, [(302, 44), (346, 44)], 'gun_rust', v=4); [turn(g, F, [(u, 43), (u + 1, 46.6), (u + 4, 46.6), (u + 5, 43)], 'gun_copper', v=4) for u in (306, 313, 320, 327, 334)]; turn(g, F, [(342, 43), (343, 50), (355, 49), (362, 42), (366, 30), (368, 22)], 'gun_rust', v=4)
    box = curve([F(262, -30), F(262, -52), F(270, -63), F(322, -66), F(336, -60), F(341, -46), F(341, -30)], 4); g.slab(box, -.029, .029, 'iron_brown', .005)
    for z in (.0291,): g.on(curve([F(270, -36), F(270, -52), F(277, -58), F(292, -59), F(292, -36)], 3), z, .0012, 'gun_plate', .0004)
    for u in (300, 326): g.slab([F(u, -28), F(u, -68), F(u + 9, -68), F(u + 9, -28)], -.0305, .0305, 'gun_rust', .0025)
    for u in (281, 316): bolt(g, *F(u, -47), .0295, 3.6)
    for z in (-.014, .014): g.round(F(268, -50), F(252, -50), [(0, 7), (.5, 7), (.55, 4.5), (1, 4.5)], 'gun_copper', z, 14)
    for i in range(8): q = i * math.tau / 8 + .2; g.round(F(361, 4 + 34 * math.cos(q)), F(368, 4 + 34 * math.cos(q)), [(0, 4), (.8, 4), (1, 3)], 'gun_steel', 34 * math.sin(q) * g.m, 6)
    turn(g, F, [(364, 27), (372, 27), (374, 21), (470, 20), (474, 23), (482, 23), (486, 18), (487, 8)], 'gun_black', v=3); wrap(g, F(376, 3), F(472, 3), 20.4, 10, 10.5, 2.6, 'gun_grip', 'tape', flat=.94, rough=.12)
    cable(g, [(222, 255, 0), (201, 245, 0), (183, 215, .004), (176, 185, .008), (186, 154, .008), (212, 143, .004), (258, 153, 0), (300, 159, .004), (322, 146, .01), (342, 124, .012), (378, 112, .012), (412, 96, .01)], 5, 'gun_rubber'); g.round(F(20, -20), F(20, -34), [(0, 9), (.7, 9), (1, 6)], 'gun_steel', 0, 14)
    cable(g, [F(96, -33), F(80, -36), F(62, -30), F(48, -22)], 3, 'gun_copper'); made.append(g)

if wanted('cattle_prod'): cattle_prod()
# ---- super cattle prod
def super_cattle_prod():
    g = Gun('super_cattle_prod', 399, .68, (577, 183), True, -7.9, True); F = frame(7.9, 256)
    spring(g, F(-6), F(152), lambda t: 41 - 5 * t - max(0, t - .86) * 110, 6.6, 5.2, 'iron_brown', 30); turn(g, F, [(-26, 1), (-24, 8), (-16, 11), (-10, 11), (-9, 7), (150, 7)], 'gun_copper', n=20)
    turn(g, F, [(142, 12), (143, 27), (150, 30), (160, 30), (162, 26)], 'gun_dark')
    turn(g, F, [(154, 18), (156, 24), (190, 24), (193, 21), (204, 21), (206, 17)], 'gold_old', v=8); [turn(g, F, [(u, 23), (u + 1, 25.5), (u + 5, 25.5), (u + 6, 23)], 'gun_dark', v=8) for u in (161, 171, 181)]
    turn(g, F, [(200, 17), (478, 17)], 'gun_plate', v=11); wrap(g, F(212, 11), F(462, 11), 17, 3.6, 36, 1.0, 'gun_yellow', 'flat', seg=30)
    turn(g, F, [(152, 13), (154, 16), (208, 16), (210, 14)], 'gun_copper', v=-24); wrap(g, F(156, -24), F(206, -24), 15.6, 11, 4.4, 1.8, 'gun_copper', 'cord', seg=20)
    turn(g, F, [(206, 13), (208, 14), (300, 14), (301, 12.6), (478, 12.6)], 'gun_grey', v=-24); [turn(g, F, [(u, 13), (u + .8, 16.4), (u + 5, 16.4), (u + 6, 13)], 'gun_chrome', v=-24) for u in (214, 262)]
    turn(g, F, [(268, 7), (470, 7)], 'gun_steel', v=-24, z=.017, n=14); turn(g, F, [(268, 7), (470, 7)], 'gun_steel', v=-24, z=-.017, n=14)
    for u in (268, 372, 452):
        g.slab(curve([F(u, -39), F(u, 28), F(u + 9, 28), F(u + 9, -39)], 1), -.0245, .0245, 'gun_steel', .002); [bolt(g, *F(u + 4.5, v), .0245, 3) for v in (-30, 0, 20)]
    turn(g, F, [(456, 17), (458, 26), (478, 26), (480, 18)], 'gun_yellow', v=6)
    cable(g, [(196, 206, 0), (197, 185, 0), (200, 168, 0), (212, 164, .003), (232, 172, .006), (258, 180, .006), (284, 177, .002), (310, 158, 0), (342, 147, 0), (380, 150, .002), (408, 163, 0), (430, 178, 0)], 6.6, 'gold_old', n=14); g.round((196, 214), (196, 196), [(0, 10), (.7, 10), (1, 7.5)], 'gun_dark', 0, 14); g.round((428, 176), (418, 166), [(0, 10), (.7, 10), (1, 7.5)], 'gun_dark', 0, 14)
    cable(g, [(486, 158, .02), (478, 172, .024), (480, 186, .022), (492, 194, .016)], 3, 'gun_rubber'); cable(g, [(486, 158, -.02), (478, 172, -.024), (480, 186, -.022), (492, 194, -.016)], 3, 'gun_rubber')
    # the battery: a red case, a grey end plate with its terminals, black straps round it
    case = [(508, 103), (582, 100), (618, 128), (615, 152), (598, 163), (532, 184), (498, 172)]; g.slab(case, -.044, .044, 'gun_red', .003); g.slab([(494, 170), (504, 101), (515, 101), (506, 176)], -.0465, .0465, 'gun_grey', .002)
    band = [(546, 97), (566, 96), (592, 169), (573, 175)]; g.slab(band, -.0462, .0462, 'gun_black', .0015); g.slab([(556, 184), (560, 160), (598, 158), (606, 172), (596, 176)], -.018, .018, 'gun_black', .002)
    g.on([(521, 112), (541, 111), (548, 132), (520, 134)], .0441, .0008, 'gun_yellow', .0003); g.text('12V', (523, 128), 9, .0448, 'gun_dark', .0006, 2)
    for x, y in ((511, 170), (558, 162), (606, 134), (576, 108)): g.screw(x, y, .0441, 4)
    for z in (-.026, .026): g.round((502, 128), (483, 126), [(0, 9), (.35, 9), (.4, 6), (1, 5.4)], 'gun_brass', z, 16); g.round((500, 152), (489, 151), [(0, 6), (1, 6)], 'gun_steel', z, 6)
    for i in range(3): g.on([(522 + i * 7, 142), (525.5 + i * 7, 142), (527.5 + i * 7, 162), (524 + i * 7, 162)], .0441, .0012, 'gun_dark', .0003)
    turn(g, F, [(476, 20), (478, 23), (500, 23), (504, 17), (532, 15.5), (600, 15.5), (602, 18), (606, 18), (608, 12)], 'gun_black', v=9); wrap(g, F(530, 9), F(600, 9), 15.4, 9, 7.8, 1.6, 'gun_rubber', 'cord', seg=20); turn(g, F, [(604, 9), (606, 12), (616, 11), (622, 7), (624, 2)], 'gun_gold', v=9, n=18)
    made.append(g)

if wanted('super_cattle_prod'): super_cattle_prod()
# ---- crowbar
def crowbar():
    g = Gun('crowbar', 20, .5, (150, 310), False, -42, True); dent = random.Random(3)
    loft(g, smooth([(74, 378, 0, 11, 1.6), (90, 363, 0, 20, 7.5), (104, 350, 0, 23, 12.5), (118, 337, 0, 23.6, 15)], 5), 'gun_steel', 28, 3.2)
    loft(g, smooth([(112, 342, 0, 23.6, 14.4), (118, 337, 0, 24.2, 15.4), (150, 309, 0, 25.4, 18), (225, 247, 0, 28, 20), (300, 180, 0, 30, 21), (350, 137, 0, 31, 22), (400, 96, 0, 32, 23), (445, 61, 0, 32, 23), (485, 41, 0, 30.4, 23), (505, 40, 0, 30, 23), (516, 43, 0, 30, 22.8)], 12), 'gun_rust', 48, 2.9)
    claw = loft(g, smooth([(505, 40, 0, 29.4, 22.4), (522, 46, 0, 29.8, 22), (537, 64, 0, 30, 22), (546, 92, 0, 31, 23), (548, 125, 0, 33.5, 25), (543, 160, 0, 39, 27), (531, 192, 0, 45, 27), (516, 228, 0, 47, 24.5), (497, 270, 0, 48, 19), (476, 309, 0, 49, 13), (455, 342, 0, 50, 7), (435, 371, 0, 50, 1.2)], 7), 'gun_steel', 44, 3)
    carve_out(claw, [(522, 203), (507, 238), (493, 270), (469, 307), (446, 339), (421, 365), (400, 398), (436, 412), (449, 376), (468, 343), (486, 308), (502, 271), (514, 239), (525, 206)], g)
    made.append(g)

if wanted('crowbar'): crowbar()
# ---- Louisville Slugger
def louisville_slugger():
    g = Gun('louisville_slugger', 386, .72, (152, 314), False, -34.7, True); a, b = (68, 374), (577, 21); L = math.hypot(b[0] - a[0], b[1] - a[1])
    prof = [(0, 5), (.8, 14), (3, 21), (7, 26), (12, 28.4), (18, 28.8), (24, 27), (31, 23), (39, 19.6), (54, 17.5), (90, 16.6), (150, 17), (200, 18.6), (250, 21), (300, 24), (350, 27), (400, 29.6), (450, 31.6), (500, 33), (550, 33.6), (578, 33.2), (590, 32.2), (600, 30.2), (607, 27.4), (613, 23.2), (617, 18), (619, 11), (L, 4)]
    def rad(t):
        x = t * L
        for p, q in zip(prof, prof[1:]):
            if p[0] <= x <= q[0]: u = (x - p[0]) / (q[0] - p[0]); return p[1] + (q[1] - p[1]) * u
        return prof[-1][1]
    rnd = random.Random(5); hits = [(rnd.uniform(400, 590), rnd.choice((0, math.pi)) + rnd.uniform(-.6, .6), rnd.uniform(.03, .055), rnd.uniform(8, 16)) for _ in range(11)]; us = []; [us.extend([p[0], (p[0] + q[0]) / 2]) for p, q in zip(prof, prof[1:])]; us = sorted(set(us + [400 + i * 9 for i in range(22)] + [L]))
    def dents(i, q):
        f = 1.0
        for u, w, deep, big in hits: d = math.hypot(us[i] - u, (math.atan2(math.sin(q - w), math.cos(q - w))) * 33) / big; f -= deep * max(0, 1 - d * d) ** 2
        return f
    loft(g, [(*along(a, b, u / L), 0, rad(u / L), rad(u / L)) for u in us], 'gun_wood_pale', 40, shape=dents)
    R = lambda t: rad(t); T = 432 / L; ink = 'gun_rubber'
    roundtext(g, 'Louisville', a, b, R, T - 21 / L, 8, ink, .0004, 4.6, wide=80); roundtext(g, 'SLUGGER', a, b, R, T - 29 / L, 11.5, ink, .0004, -10, wide=96); roundtext(g, '125', a, b, R, T + 7 / L, 6, ink, .0004, 16.5); roundtext(g, 'HILLERICH & BRADSBY', a, b, R, T - 16 / L, 3.6, ink, .0004, -18.5, wide=70)
    for k_ in (1, .93):
        A, B = g.at(*a), g.at(*b); d = (B - A).normalized(); up = d.cross(Vector((0, 1, 0))).normalized(); up = up if up.z > 0 else -up
        for f in (1, -1):
            bm = bmesh.new(); prev = None; n = 64; loops = []
            for i in range(n):
                q = i * math.tau / n; pair = []
                for w in (0, 1.1 if k_ == 1 else .6):
                    for h in (-.0003, .00045): x, y = 432 + 19.5 + (62 * k_ - w) * math.cos(q), (25 * k_ - w) * math.sin(q); r = rad(x / L); s_ = y / r; pair.append(bm.verts.new(A + d * (x * g.m) + (up * math.sin(s_) + Vector((0, f, 0)) * math.cos(s_)) * (r * g.m + h)))
                loops.append(pair)
            for i in range(n): p, q = loops[i], loops[(i + 1) % n]; [bm.faces.new((p[u], p[v], q[v], q[u])) for u, v in ((0, 1), (1, 3), (3, 2), (2, 0))]
            g.add(bm, ink, 0, smooth=False)
    roundtext(g, 'POWERIZED', a, b, R, 528 / L, 5.4, ink, .0004, 5, wide=44); made.append(g)

if wanted('louisville_slugger'): louisville_slugger()
# ---- sledgehammer
def sledgehammer():
    g = Gun('sledgehammer', 6, .72, (556, 148), True, -5.3, True); a, b = (632, 142), (6, 200); H = lambda x: (x, 142 + (632 - x) * .0927)
    g.round(H(520), H(96), [(0, 21), (.3, 22), (.56, 23.5), (.6, 25), (1, 25)], 'gun_wood_pale', flat=.86, n=36)
    # the old picture looks at the striking face; the head is a plain long block of steel, a little burred at both faces
    c0, c1 = (160, 82), (182, 318); w = 60; prism(g, c0, c1, [(0, w - 9, 45, 12), (.025, w - 1, 53, 14), (.07, w + 1, 55, 15), (.13, w - 1, 53, 14), (.87, w - 1, 53, 14), (.93, w + 1, 55, 15), (.975, w - 1, 53, 14), (1, w - 9, 45, 12)], 'gun_black', .0035, 3)
    g.round(H(240), H(210), [(0, 27), (.15, 32), (1, 34)], 'gun_plate', n=36, flat=.9); g.round(H(104), H(90), [(0, 24), (.6, 24), (1, 20)], 'gun_wood_pale', n=30, flat=.86)
    for f in (1, -1): g.slab([(95, 191.6 + f * 10 - 1.6), (95, 191.6 + f * 10 + 1.6), (88, 192.2 + f * 10 + 1.6), (88, 192.2 + f * 10 - 1.6)], -.014, .014, 'gun_steel', .0004)
    for f in (1, -1): # iron straps down the haft, bolted through
        g.slab([H(292)[:1] + (H(292)[1] - 7,), H(292)[:1] + (H(292)[1] + 7,), (215, H(215)[1] + 10), (215, H(215)[1] - 10)], f * 17 * g.m, f * 24.5 * g.m, 'gun_black', .0012)
    for x in (250, 266, 282): rivet(g, *H(x), 24 * g.m, 4.6, 'gun_steel')
    wrap(g, H(486), H(624), 21.5, 13, 13, 2.6, 'gun_grip', 'tape', flat=.88, rough=.16); g.round(H(622), H(634), [(0, 24), (.2, 27), (.75, 27), (1, 22)], 'gun_black', n=32, flat=.9); g.round(H(490), H(480), [(0, 24), (.2, 25), (.8, 25), (1, 22)], 'gun_black', n=32, flat=.88); made.append(g)

if wanted('sledgehammer'): sledgehammer()
# ---- super sledge
def super_sledge():
    g = Gun('super_sledge', 115, .86, (578, 105), True, -10.8, True); H = lambda x, v=0: (x + v * .187, 142.3 - (x - 379) * .191 + v * .982); a, b = (112, 66), (176, 333); D = 92; W = lambda t: along(a, b, t)
    def drum(t0, t1, rows, mat, **k): return g.round(W(t0), W(t1), rows, mat, n=k.pop('n', 48), **k)
    drum(0, .40, [(0, D - 16), (.02, D - 13), (.05, D - 13), (.06, D - 4), (.09, D), (.2, D), (.21, D - 3), (.26, D - 3), (.27, D - 1), (.86, D - 1), (.87, D + 3), (.97, D + 3), (1, D - 2)], 'gun_grey'); drum(.55, 1, [(0, D - 2), (.03, D + 3), (.12, D + 3), (.13, D - 1), (.74, D - 1), (.75, D - 4), (.79, D - 4), (.8, D), (.92, D + 1), (.955, D - 3), (.96, D - 12), (.985, D - 12), (1, D - 15)], 'gun_grey')
    drum(.39, .56, [(0, 62), (1, 62)], 'gun_dark'); drum(.455, .495, [(0, 72), (.1, 77), (.9, 77), (1, 72)], 'gun_plate')
    for i in range(10):
        q = i * math.tau / 10 + .3; s_ = Vector(W(1)) - Vector(W(0)); n_ = Vector((-s_.y, s_.x)).normalized() * 77 * math.cos(q); p0, p1 = W(.385), W(.565); g.round((p0[0] + n_.x, p0[1] + n_.y), (p1[0] + n_.x, p1[1] + n_.y), [(0, 9), (.18, 9), (.2, 5.4), (.8, 5.4), (.82, 9), (1, 9)], 'gun_steel', 77 * math.sin(q) * g.m, 14)
    for t, s in ((0, -1), (1, 1)): # ribs and bolts on the striking faces
        for v in (-54, -36, -18, 0, 18, 36, 54):
            w = math.sqrt(72 ** 2 - v * v); p = Vector(W(t)); ax = (Vector(b) - Vector(a)).normalized(); n_ = Vector((-ax.y, ax.x)); q = p + n_ * v; g.slab([tuple(q - n_ * 5 - ax * s * 3), tuple(q + n_ * 5 - ax * s * 3), tuple(q + n_ * 3.4 + ax * s * 4), tuple(q - n_ * 3.4 + ax * s * 4)], -w * g.m, w * g.m, 'gun_black', .0008)
    for t in (.075, .925):
        for i in range(14): q = i * math.tau / 14; s_ = (Vector(b) - Vector(a)).normalized(); n_ = Vector((-s_.y, s_.x)); c = Vector(W(t)) + n_ * (D - 2.5) * math.cos(q); e = c + n_ * 5 * math.cos(q); A = g.at(c.x, c.y, (D - 2.5) * math.sin(q) * g.m); g.ball((c.x + n_.x * 2 * math.cos(q), c.y + n_.y * 2 * math.cos(q)), 3.6, 'gun_steel', (D - .5) * math.sin(q) * g.m)
    for i in range(24): # worn yellow warning marks round the rear drum
        q = i * math.tau / 24; g.band(W(.215), W(.315), [(0, D - 1), (1, D - 1)], 'gun_yellow', q, 7.4, 1.002)
    # socket, haft, the pressure pipe above it, and the wound grip
    g.round(H(222), H(306), [(0, 46), (.35, 46), (.4, 42), (.86, 38), (.9, 42), (1, 42)], 'gun_plate', n=36); g.round(H(300), H(470), [(0, 30), (1, 28)], 'gun_steel', n=36); g.round(H(324), H(350), [(0, 30), (.04, 31.6), (.96, 31.6), (1, 30)], 'gun_yellow', n=36); g.round(H(306), H(316), [(0, 30), (.1, 35), (.9, 35), (1, 30)], 'gun_steel', n=36)
    [g.round(H(x), H(x + 9), [(0, 28), (.12, 32.5), (.88, 32.5), (1, 28)], 'gun_steel', n=36) for x in (404, 416, 456)]
    for i in range(8): q = i * math.tau / 8 + .4; g.round(H(302, 36 * math.cos(q)), H(311, 36 * math.cos(q)), [(0, 4.6), (.8, 4.6), (1, 3.4)], 'gun_steel', 36 * math.sin(q) * g.m, 6)
    cable(g, [H(278, -45), H(262, -44), H(252, -36), H(250, -20)], 5, 'gun_steel'); g.round(H(270, -45), H(462, -38), [(0, 9), (.08, 9), (.09, 5.2), (.92, 5.2), (.93, 8), (1, 8)], 'gun_steel', n=16); cable(g, [H(456, -38), H(470, -37), H(477, -30), H(478, -16)], 5, 'gun_steel'); [g.slab([H(x, -45), H(x + 8, -45), H(x + 8, -20), H(x, -20)], -.009, .009, 'gun_steel', .001) for x in (406, 340)]
    for z in (-.034, .034): cable(g, [H(250, -26) + (z * .9,), H(262, -30) + (z * 1.35,), H(290, -32) + (z * 1.3,), H(312, -30) + (z * 1.2,), H(336, -22) + (z * 1.08,), H(372, -18) + (z * 1.02,), H(398, -16) + (z,), H(412, -16) + (z * .8,)], 4, 'gun_rubber')
    g.round(H(464), H(494), [(0, 28), (.1, 29.5), (.6, 29.5), (.8, 25), (1, 23)], 'gun_black', n=32); g.round(H(490), H(628), [(0, 21), (1, 20)], 'gun_black', n=30); wrap(g, H(492), H(620), 21, 12, 13, 2.8, 'gun_rubber', 'tape', rough=.14); g.round(H(618), H(633), [(0, 23), (.15, 26), (.75, 26), (1, 19)], 'gun_black', n=32); g.round(H(632), H(636), [(0, 10), (1, 9)], 'gun_steel', n=6); g.screw(*H(337), 31.4 * g.m, 5); made.append(g)

if wanted('super_sledge'): super_sledge()
# ---- the big clip pointed knife: Little Jesus in red cord, the combat knife in black rings
TOP = [(14, 268), (40, 266.5), (80, 260), (110, 251), (140, 238), (170, 221), (200, 204), (230, 188), (260, 174), (290, 165), (325, 157), (362, 148), (395, 139), (422, 133)]
BOT = [(15, 272), (38, 291), (62, 306), (90, 317), (120, 321), (152, 321), (184, 317), (215, 308), (245, 299), (275, 287), (312, 274), (352, 257), (396, 242), (425, 206)]
FULL = [(0, .55, 1), (.025, 1, 1), (.15, 1, 1), (.18, .72, 0), (.24, .5, 0), (.30, .72, 0), (.33, 1, 1), (.55, 1, 1), (.955, .14, 1), (1, .012, 1)]
def bowie(name, pid):
    g = Gun(name, pid, .335, (516, 148), True, -16.5, True); red = name == 'little_jesus'; blade(g, TOP, BOT, .0062, 'blade', ('gun_bright', 8), FULL, .5, nick=.02, seed=pid)
    a, b = (420, 178), (612, 118); R = lambda t: 30.5 + 2.2 * math.sin(t * math.pi) - 1.5 * t; fl = .68
    # guard: a plate, a curled horn above, a finger ring below
    loft(g, smooth([(408, 96, 0, 1.4, 2), (410, 106, 0, 5, 7), (414, 120, 0, 9, 13), (419, 137, 0, 11.5, 19), (426, 160, 0, 12.5, 24), (431, 182, 0, 12.5, 24), (431, 200, 0, 11.5, 20), (428, 213, 0, 9.5, 13), (427, 218, 0, 7, 10)], 5), 'gun_gold' if red else 'gun_brass', 24, 2.6)
    hoop(g, (428, 245), 25, 33, 5.6, 'gun_brass', tilt=.08, rz=8); g.ball((428, 212), 9, 'gun_brass', 0, 1.4)
    g.round(along(a, b, .02), along(a, b, .058), [(0, 30), (.1, 33), (.9, 33), (1, 30)], 'gun_brass', flat=fl, n=36)
    if red:
        g.round(a, b, [(i / 14, R(i / 14) - 1.6) for i in range(15)], 'hilt_red', flat=fl, n=32)
        for w in (1, -1):
            for st in (0, math.pi): wrap(g, along(a, b, .055), along(a, b, .93), lambda t: R(.055 + .875 * t) - 1.6, 7.5, 6.6, 2.4 if w == 1 else 3.2, 'hilt_red', 'cord', w, fl, 20, st)
        g.text('LITTLE JESUS', (298, 216), 8.6, .0029, 'gun_rubber', .0006, 16.5)
    else:
        rows = []; N = 7
        for i in range(N): t0, t1 = .05 + i * .88 / N, .05 + (i + 1) * .88 / N; rows += [(t0 + (t1 - t0) * k, R(t0) - 4 + 5.3 * math.sin(math.pi * min(1, max(0, k / .95))) ** .42) for k in (0, .03, .08, .16, .3, .48, .66, .8, .88, .93, .96)]
        o = loft(g, [(*along(a, b, t), 0, r, r * fl) for t, r in rows], 'gun_plastic', 44, 2.15)
        for i in range(1, N): t = .05 + i * .88 / N; g.round(along(a, b, t - .010), along(a, b, t + .004), [(0, R(t) - 2.4), (1, R(t) - 2.4)], 'gun_dark', flat=fl, n=30)
        g.text('U.S.', (350, 199), 11, .003, 'gun_dark', .00042, 16.5)
    # butt cap with its lanyard ring
    g.round(along(a, b, .925), along(a, b, 1.045), [(0, 30), (.08, 33.5), (.45, 34), (.75, 32), (.92, 25), (1, 14)], 'gun_brass', flat=fl * 1.02, n=36); g.round(along(a, b, 1.03), along(a, b, 1.075), [(0, 9), (.6, 9), (1, 6)], 'gun_steel', n=16)
    if red: [rivet(g, *along(a, b, t), 23.6 * g.m, 5.5, 'gun_gold') for t in (.985,)]
    for i in range(6): # thumb notches on the spine ahead of the guard
        x = 392 - i * 6.5; y = 141.6 + i * 1.75; g.slab([(x - 1.5, y - 2.6), (x + 2.5, y - 3.6), (x + 3.4, y + 1.2), (x - .6, y + 2)], -.0024, .0024, 'gun_steel', .0002)
    made.append(g)

for n_, i_ in (('little_jesus', 517), ('combat_knife', 236)):
    if wanted(n_): bowie(n_, i_)
# ---- the plain old knife
def knife():
    g = Gun('knife', 4, .3, (532, 160), True, -13.5, True)
    groove = lambda t: 1 - .62 * min(1, max(0, (t - .62) / .02), 1) * min(1, max(0, (.93 - t) / .02))
    blade(g, [(14, 233), (40, 231.5), (75, 230), (105, 225), (140, 217), (180, 208), (220, 196), (260, 184), (300, 174), (340, 163), (385, 153), (466, 136)], [(15, 237), (38, 277), (60, 294), (85, 304), (115, 312), (150, 316), (190, 317), (225, 312), (262, 302), (305, 286), (350, 268), (464, 235)], .0052, 'gun_steel', ('blade', 6), [(0, .6, 1), (.03, 1, 1), (.27, 1, 1), (.30, groove, 0), (.35, groove, 0), (.38, 1, 1), (.57, .97, 1), (.955, .14, 1), (1, .012, 1)], .5, nick=.02, seed=11, steps=6)
    loft(g, smooth([(425, 119, 0, 3, 3), (429, 114, 0, 8, 9), (437, 113, 0, 12, 13), (447, 115, 0, 13, 14), (457, 124, 0, 12, 14), (463, 142, 0, 9.5, 14), (467, 165, 0, 9.5, 19), (468, 190, 0, 9.5, 19), (466, 215, 0, 9.5, 15), (460, 235, 0, 11, 14), (450, 249, 0, 13, 14), (439, 252, 0, 12, 13), (431, 250, 0, 8, 9), (427, 246, 0, 3, 3)], 8), 'gun_rust', 28, 2.2)
    pillow(g, [(466, 137), (474, 136), (481, 136)], [(466, 212), (474, 212), (481, 211)], .0268, 'iron_brown', 3, 1.9, 13)
    top = [(464, 141), (485, 138), (510, 134), (540, 126), (570, 115), (606, 100)]; bot = [(466, 208), (488, 208), (516, 214), (540, 197), (562, 191), (606, 172)]
    pillow(g, top, bot, .0245, 'gun_wood_dark', 8, 1.9, 13); g.slab(smooth([(x, y - 2.6) for x, y in top], 6) + smooth([(x, y + 2.2) for x, y in bot], 6)[::-1], -.0023, .0023, 'gun_plate', .0004)
    for x, y in ((494, 172), (538, 160), (580, 143)): rivet(g, x, y, .0113, 7.5, 'gun_brass', .35); g.disc(x, y, 3.2, .0122, .0012, 'gun_dark', 14)
    loft(g, smooth([(618, 80, 0, 3, 5), (616, 87, 0, 8, 11), (612, 97, 0, 11.5, 18), (610, 112, 0, 13, 27), (611, 130, 0, 14, 30), (612, 150, 0, 14, 30), (611, 168, 0, 13, 27), (609, 179, 0, 10, 20), (608, 184, 0, 5, 11)], 7), 'gun_steel', 28, 2.4); g.round((620, 136), (631, 134), [(0, 9), (.6, 8.4), (1, 5)], 'gun_steel', n=18)
    made.append(g)

if wanted('knife'): knife()
# ---- throwing knife: two ground blades on an open iron frame
def throwing_knife():
    g = Gun('throwing_knife', 45, .3, (456, 130), True, -27, True)
    fr = [(112, 350), (153, 317), (212, 280), (265, 233), (307, 201), (341, 172), (353, 156), (372, 141), (390, 127), (410, 112), (436, 92), (462, 86), (482, 70), (506, 50), (532, 31), (556, 17), (580, 11), (600, 14), (604, 34), (604, 99), (580, 101), (553, 101), (530, 120), (504, 150), (478, 158), (462, 168), (438, 188), (410, 206), (384, 228), (377, 246), (339, 280), (296, 311), (254, 332), (201, 352), (150, 354)]
    hole1 = curve([(490, 91), (506, 76), (530, 59), (553, 45), (558, 48), (548, 58), (522, 78), (500, 95)], 4); hole2 = curve([(322, 214), (327, 224), (312, 250), (278, 277), (242, 296), (220, 294), (232, 273), (274, 248), (300, 231)], 4); eye = [(590 + 6.5 * math.cos(i * math.tau / 20), 74 + 6.5 * math.sin(i * math.tau / 20)) for i in range(20)]
    g.slab(curve(fr, 3, True, (0, 6, 17, 19, 21)), -.0042, .0042, 'gun_rust', .0014, (hole1, hole2))
    hollow = [(0, 1, 1), (.18, 1, 1), (.4, .62, 0), (.7, .3, 0), (.93, .13, 1), (1, .012, 1)]
    blade(g, [(41, 350), (84, 350), (128, 349), (166, 324), (214, 282), (266, 236), (308, 204), (336, 180), (351, 166)], [(40, 348), (68, 327), (104, 303), (150, 274), (196, 241), (242, 206), (290, 162), (322, 132), (348, 107)], .0056, 'blade', ('gun_bright', 4), hollow, .6, nick=.03, seed=4)
    blade(g, [(41, 349), (76, 345), (120, 338), (156, 346), (202, 348), (254, 328), (296, 307), (338, 277), (368, 250)], [(41, 351), (66, 373), (102, 389), (152, 391), (204, 390), (256, 376), (300, 354), (342, 318), (379, 268)], .0056, 'gun_bright', ('blade', 4), hollow, .6, nick=.05, seed=6)
    for x, y in ((174, 332), (346, 232), (470, 122)): rivet(g, x, y, .0041, 6, 'gun_steel', .4)
    pillow(g, [(362, 172), (378, 152), (402, 132), (430, 112), (456, 99), (478, 92)], [(364, 180), (386, 203), (412, 191), (440, 173), (464, 156), (482, 128)], .0165, 'gun_wood_dark', 6, 2.6, 11)
    for x, y in ((390, 166), (424, 148), (456, 126)): rivet(g, x, y, .0078, 6, 'gun_brass', .45)
    g.disc(590, 74, 9, .0041, .0009, 'gun_steel', 24); g.disc(590, 74, 6, .0047, .0006, 'gun_dark', 24)
    for x, y in ((572, 34), (578, 88)): g.disc(x, y, 5, .0041, .0008, 'gun_steel', 18)
    made.append(g)

if wanted('throwing_knife'): throwing_knife()
# ---- switchblade
def switchblade():
    g = Gun('switchblade', 319, .215, (226, 128), False, 36, True); F = frame(-36, -25)
    blade(g, [F(690, 1), F(672, -11), F(640, -18), F(600, -22), (F(550, -24)), F(500, -25), F(450, -25), F(400, -22)], [F(690, 2), F(672, 13), F(640, 20), F(600, 23), F(550, 25), F(500, 26), F(450, 26), F(400, 22)], .0046, 'blade', None, [(0, .03, 1), (.05, .2, 1), (.46, .96, 0), (.5, 1, 1), (.54, .96, 0), (.95, .2, 1), (1, .03, 1)], .5)
    body = curve([F(134, -26), F(150, -33), F(200, -37), (F(270, -38)), F(340, -36), F(396, -30), F(402, 0), F(396, 30), F(340, 36), F(270, 38), F(200, 37), F(150, 32), F(132, 20)], 4); lin_ = curve([F(130, -28), F(150, -35), F(200, -39), (F(270, -40)), F(340, -38), F(398, -32), F(404, 0), F(398, 32), F(340, 38), F(270, 40), F(200, 39), F(150, 34), F(128, 22)], 4)
    for f in (1, -1): g.slab(lin_, f * .0024, f * .0038, 'gun_steel', .0003)
    pillow(g, [F(u, v) for u, v in ((134, -26), (165, -34.5), (215, -37.5), (270, -38), (340, -36), (398, -30))], [F(u, v) for u, v in ((134, 21), (165, 34), (215, 37.5), (270, 38), (340, 36), (398, 30))], .0215, 'gun_plastic', 6, 2.6, 15)
    g.slab([F(150, -36), F(396, -30), F(396, -22), F(150, -28)], -.0025, .0025, 'gun_plate', .0002); g.slab([F(150, 28), F(396, 24), F(396, 33), F(150, 34)], -.0025, .0025, 'gun_plate', .0002)
    for u, v in ((160, 0), (222, 17), (372, 6), (300, 18)): rivet(g, *F(u, v), .0102, 5.4, 'gun_steel', .5)
    g.disc(*F(330, -8), 11, .0100, .0014, 'gun_steel', 24); g.disc(*F(330, -8), 7.4, .0100, .0030, 'gun_chrome', 24)
    g.on(curve([F(288, -13), F(306, -13), F(306, -3), F(288, -3)], 3), .0100, .0020, 'gun_steel', .0005); [g.on([F(u, -12), F(u + 2, -12), F(u + 2, -4), F(u, -4)], .0116, .0009, 'gun_dark', 0) for u in (292, 297, 302)]
    g.on(curve([F(196, -14), F(206, -18), F(236, -8), F(206, 2), F(196, -2)], 3), .0104, .0008, 'gun_steel', .0002)
    # bolster with its two horns, and the butt cap with a ring
    B = lambda u, ru, rz, v=0: (*F(u, v), 0, ru, rz)
    loft(g, smooth([B(384, 33, 24), B(388, 38, 29), B(396, 39, 30), B(401, 36, 28), B(404, 31, 25), B(410, 31, 26), B(418, 33, 27), B(430, 32, 26), B(438, 29, 22), B(446, 25, 16), B(450, 20, 10)], 4), 'gun_chrome', 36, 3)
    loft(g, smooth([(*F(430, -60), 0, 2, 3), (*F(427, -56), 0, 6, 8), (*F(422, -49), 0, 9, 13), (*F(418, -36), 0, 9, 18), (*F(416, -18), 0, 9, 28), (*F(416, 0), 0, 9, 30), (*F(416, 18), 0, 9, 28), (*F(418, 38), 0, 9, 18), (*F(422, 51), 0, 9, 13), (*F(427, 58), 0, 6, 8), (*F(430, 62), 0, 2, 3)], 5), 'gun_chrome', 22, 2.6)
    loft(g, smooth([B(144, 32, 27, -3), B(140, 34, 29, -3), B(133, 34, 29, -3), B(129, 30, 26, -3), B(124, 30, 26, -3), B(114, 27, 23, -2), B(105, 21, 18), B(99, 14, 13), B(96, 8, 8)], 4), 'gun_steel', 32, 2.6); g.round(F(102), F(88), [(0, 13), (.5, 13), (1, 9)], 'gun_steel', n=18); hoop(g, F(78), 14, 14, 3.4, 'gun_steel'); made.append(g)

if wanted('switchblade'): switchblade()
# ---- ripper
def ripper():
    g = Gun('ripper', 116, .52, (565, 193), True, -13.5, True)
    plate = [(16, 231), (120, 205), (280, 164), (430, 128), (470, 122), (470, 236), (418, 238), (370, 251), (296, 264), (212, 281), (111, 281), (63, 268), (30, 254)]; g.slab(plate, -.0085, .0085, 'gun_grey', .002)
    g.slab([(17, 226), (430, 124), (470, 116), (470, 130), (430, 137), (20, 240)], -.0125, .0125, 'gun_steel', .002)
    for f in (1, -1): # riveted side plates, rusted towards the motor
        g.slab([(44, 240), (240, 191), (372, 158), (372, 236), (296, 250), (212, 266), (116, 266), (70, 256)], f * .008, f * .0108, 'gun_plate', .0008); g.slab([(366, 156), (462, 133), (462, 230), (418, 230), (366, 240)], f * .008, f * .0122, 'gun_rust', .001)
        g.slab([(124, 232), (330, 184), (334, 196), (128, 246)], f * .0105, f * .0114, 'gun_grey', .0004)
    for x, y in ((160, 238), (402, 188), (442, 151), (442, 200), (386, 168), (384, 224), (90, 246), (300, 236), (230, 250)): bolt(g, x, y, .0106 if x < 370 else .012, 4.6)
    low = smooth([(14, 238), (24, 252), (45, 264), (74, 275), (112, 286), (160, 288), (212, 286), (254, 277), (296, 268), (333, 261), (370, 254), (400, 246), (428, 240), (452, 236)], 6); pos = [0]; [pos.append(pos[-1] + math.hypot(q[0] - p[0], q[1] - p[1])) for p, q in zip(low, low[1:])]
    def on_chain(s):
        s = max(0, min(pos[-1] - .01, s)); i = max(j for j, p in enumerate(pos) if p <= s); i = min(i, len(low) - 2); u = (s - pos[i]) / (pos[i + 1] - pos[i]); p, q = low[i], low[i + 1]; d = Vector((q[0] - p[0], q[1] - p[1])).normalized(); return p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u, d
    links = 26; pitch = pos[-1] / links; tips = [(17, 275), (66, 304), (115, 318), (166, 318), (206, 311), (242, 304), (276, 298), (304, 291), (333, 278), (359, 275), (384, 262), (411, 257), (440, 249)]
    for i in range(links): # the chain: side links in turn on the outside and the inside, pinned, with a cutter on every other one
        x, y, d = on_chain((i + .5) * pitch); n_ = Vector((-d.y, d.x)); n_ = n_ if n_.y > 0 else -n_; spot = lambda u, v: (x + d.x * u + n_.x * v, y + d.y * u + n_.y * v); o_ = curve([spot(-pitch * .62, -5), spot(0, -3.6), spot(pitch * .62, -5), spot(pitch * .62, 5), spot(0, 3.6), spot(-pitch * .62, 5)], 1); z = .0078 if i % 2 else .0056
        for f in (1, -1): g.slab(o_, f * (z - .0021), f * z, 'gun_black' if i % 2 else 'gun_steel', 0)
        rivet(g, *spot(-pitch / 2, 0), .0076, 3.2, 'gun_steel', .4, 7)
    for i, (x, y) in enumerate(tips):
        s = min(range(len(low)), key=lambda j: abs(low[j][0] - x - 3)); p = low[s]; q = low[max(0, s - 1)]; w = 9 if i in (0, 9, 10, 11, 12) else 11; g.slab([(p[0] - w * .62, p[1] - 6), (p[0] + w * .8, p[1] - 6), (p[0] + w * .55, p[1] + 5), (x + 2.6, y), (x - 2.6, y - 1), (p[0] - w * .55, p[1] + 5)], -.0036, .0036, 'gun_steel', .0011)
    # the clamp, the motor housing and the closed handle
    g.slab([(452, 106), (460, 100), (495, 94), (503, 99), (503, 252), (497, 262), (466, 262), (456, 251)], -.027, .027, 'gun_black', .004); [g.slab([(454, y), (505, y - 3), (505, y + 4), (454, y + 7)], -.0285, .0285, 'gun_plate', .0012) for y in (122, 178, 234)]
    for y in (147, 206): bolt(g, 479, y, .027, 6.5, 'gun_steel', .003)
    g.slab([(430, 128), (430, 113), (450, 102), (478, 96), (512, 88), (546, 82), (612, 82), (630, 89), (630, 103), (600, 110), (503, 134), (452, 140)], -.0215, .0215, 'gun_olive', .0045)
    g.slab(curve([(500, 134), (560, 120), (628, 102), (632, 112), (630, 140), (624, 164), (606, 160), (584, 158), (560, 164), (536, 178), (516, 198), (500, 206)], 3, True, (0, 2, 11)), -.0195, .0195, 'gun_grey', .0045)
    g.slab([(602, 150), (628, 138), (624, 176), (619, 204), (606, 211), (598, 206)], -.0125, .0125, 'gun_grey', .003); g.slab(curve([(500, 196), (516, 196), (530, 206), (528, 219), (512, 236), (500, 246)], 3), -.0125, .0125, 'gun_grey', .003)
    g.round((514, 214), (612, 191), [(0, 13), (.12, 14.5), (.5, 16), (.88, 14.5), (1, 13)], 'gun_red', n=28); wrap(g, (526, 211), (602, 193.4), 15.3, 9, 8, 1.4, 'hilt_red', 'cord', seg=20)
    g.slab(curve([(532, 186), (542, 180), (548, 190), (546, 203), (536, 206), (532, 198)], 3), -.0045, .0045, 'gun_dark', .0015)
    for x, y in ((520, 172), (616, 130)): bolt(g, x, y, .0194, 5)
    for i in range(5): g.on([(546 + i * 11, 136 - i * 2.6), (551 + i * 11, 135 - i * 2.6), (547 + i * 11, 152 - i * 2.6), (542 + i * 11, 153 - i * 2.6)], .0194, .0006, 'gun_dark', .0002)
    for i in range(6): g.slab([(520 + i * 15, 92 - i * 1.6), (526 + i * 15, 91 - i * 1.6), (526 + i * 15, 80 - i * .2), (520 + i * 15, 81 - i * .2)], -.017, .017, 'gun_dark', .0012)
    g.disc(606, 94, 6, .0214, .0024, 'gun_red', 18); g.on([(538, 100), (582, 92), (582, 102), (538, 111)], .0214, .0008, 'gun_plate', .0003); g.text('RIPPER', (541, 108), 6, .0221, 'gun_white', .0003, 11)
    cable(g, [(500, 246, .008), (482, 262, .012), (452, 252, .013), (440, 238, .010)], 4, 'gun_rubber'); g.round((628, 116), (636, 114), [(0, 8), (.7, 8), (1, 6)], 'gun_steel', n=16); made.append(g)

if wanted('ripper'): ripper()
# ---- the spears: a scrap iron head lashed to a painted shaft; the sharpened one is ground bright all round
def spear(name, pid, sharp):
    g = Gun(name, pid, 1.55, (452, 172), True, -13.2, True); F = frame(13.2, 270); S = lambda x, v=0: F(x * 1.027 - 63, v); rag = 'gun_cloth' if sharp else 'gun_tape'
    R = lambda t: 13.5 - 5.5 * min(1, t * 1.6); loft(g, smooth([(*F(u, .8 * math.sin(u * .021)), .0012 * math.sin(u * .033), R((u - 200) / 400), R((u - 200) / 400)) for u in range(196, 566, 23)] + [(*F(574), 0, 5, 5), (*F(584), 0, 1.5, 1.5)], 2), 'gun_wood', 20, shape=lambda i, q: 1 + .03 * math.sin(3 * q + i * .4))
    jag = [(60, 247), (77, 229), (92, 234), (107, 213), (132, 198), (168, 179), (162, 208), (186, 194), (181, 207), (201, 193), (217, 157), (217, 196), (254, 157), (251, 201), (272, 194), (276, 218), (254, 226), (201, 235), (153, 247), (106, 256), (100, 246), (84, 261)]
    edged(g, jag, .009, 5.5 if sharp else 4, 'gun_plate' if not sharp else 'gun_steel', 'blade' if sharp else 'gun_grey')
    tip = [(12, 274), (30, 263), (52, 249), (80, 232), (112, 212), (140, 204), (176, 203), (214, 203)]; bot = [(13, 275), (32, 273), (58, 268), (86, 256), (114, 248), (144, 238), (178, 229), (216, 221)]
    dia = [(0, .05, 1), (.10, .3, 1), (.40, .8, 1), (.5, 1, 1), (.60, .8, 1), (.9, .3, 1), (1, .05, 1)]; blade(g, tip, bot, .017, 'gun_steel' if sharp else 'gun_plate', None, dia, .55, nick=0 if sharp else .05, seed=pid)
    if sharp: blade(g, tip[:5], [along(p, q, .13) for p, q in zip(tip[:5], bot[:5])], .0078, 'gun_bright', None, [(0, .04, 1), (1, 1, 1)], .5)
    for x, y in ((150, 217), (190, 210), (232, 208)): rivet(g, x, y, .0052 if x > 215 else .0066, 5, 'gun_steel', .8)
    for x, y in ((206, 222), (240, 190)): rivet(g, x, y, .0044, 4.2, 'gun_rust', .5)
    # socket, lashings, the bone ring
    turn(g, F, [(168, 5), (172, 10), (196, 14.5), (200, 17), (290, 17.5), (292, 15)], 'gun_plate', n=28); [turn(g, F, [(u, 16), (u + 1, 19.4), (u + 6, 19.4), (u + 7, 16)], 'gun_steel', n=28) for u in (214, 246, 281)]; [rivet(g, *F(u, 0), 17 * g.m, 3.6, 'gun_brass', .6) for u in (232, 264)]
    wrap(g, F(182), F(212), lambda t: 13 + 4.2 * t, 6, 5.2, 2.8, 'gun_leather', 'cord', seg=18); wrap(g, F(190), F(206), lambda t: 17 + 1.5 * t, 2, 5, 2.4, 'gun_leather', 'cord', -1, seg=18)
    wrap(g, F(291), F(331), lambda t: 14 - 1.2 * t, 8, 5.2, 3.2, 'gun_leather', 'cord', seg=20, rough=.2); turn(g, F, [(328, 13), (330, 18.5), (335, 20), (340, 18.5), (342, 13)], 'hilt_cream', n=26); wrap(g, F(343), F(356), 12.6, 3, 4.6, 2.6, rag, 'cord', seg=18)
    # bands of coloured cord
    cols = ['hilt_red', 'cloth_yellow', 'cord_blue', 'hilt_red', 'cloth_green', 'cloth_yellow', 'hilt_red', 'cord_blue', 'gun_leather', 'cloth_yellow', 'hilt_red']; u = 358
    for i, c in enumerate(cols):
        if 392 + 3 < u < 400: u = 400
        w = (17, 11, 15, 12, 17, 10)[i % 6]; t0, t1 = R((u - 200) / 400), R((u + w - 200) / 400); wrap(g, F(u), F(u + w), lambda t: t0 + (t1 - t0) * t, w / 3.4, 3.7, 1.5, c, 'cord', seg=14); u += w + (3.2 if i % 3 else 5)
    turn(g, F, [(562, 7), (563, 9.4), (570, 9), (571, 6)], 'gun_steel', n=20)
    # two rags tied under the ring
    g.ball((386, 198), 9, rag, 0, 1.1)
    for w in ([(388, 200, .004, 5, 3), (366, 206, .012, 8, 1.6), (338, 213, .016, 10, 1.2), (314, 224, .010, 11, 1), (309, 238, -.002, 10, 1), (326, 246, -.010, 8, 1), (354, 250, -.012, 5, .9)], [(386, 200, -.004, 5, 3), (404, 209, -.012, 8, 1.6), (424, 224, -.008, 9, 1.2), (452, 235, .004, 9, 1), (486, 240, .012, 8, 1), (520, 241, .006, 8, 1), (554, 241, -.006, 6, .9)]): loft(g, smooth(w, 6), rag, 14, 2.6, shape=lambda i, q: 1 + .09 * math.sin(i * 1.7) * math.cos(q))
    made.append(g)

for n_, i_, h_ in (('spear', 7, False), ('sharpened_spear', 280, True)):
    if wanted(n_): spear(n_, i_, h_)
# ---- sharpened pole
def sharpened_pole():
    g = Gun('sharpened_pole', 320, 1.6, (440, 210), True, 6.6, True); a, b = (12, 161), (629, 232.5); rnd = random.Random(9)
    def pr(t): return 1 + 13.6 * min(1, t / .2) ** .85 if t < .2 else 14.6 - 5.4 * (t - .2) / .8
    ts = [0, .012, .03, .055, .08, .105, .13, .155, .18, .2] + [.2 + .8 * i / 44 for i in range(1, 45)]; cuts = [(rnd.uniform(0, 6.28), rnd.uniform(.12, .235)) for _ in range(9)]; knots = [(.31, 1.9), (.47, .6), (.58, 4.4), (.74, 1.2), (.88, 1.75)]
    def carve(i, q):
        t = ts[i]; f = 1 + .025 * math.sin(2 * q + t * 9) + .018 * math.sin(5 * q - t * 21)
        if t < .235: # flats left by the knife
            s = math.tau / 7; w = q % s - s / 2; f = f * min(1, math.cos(s / 2) / math.cos(w) + .1 * max(0, t - .15) / .085)
        for k, w in knots: d = math.hypot((t - k) * 60, math.atan2(math.sin(q - w), math.cos(q - w)) * 1.6); f += .2 * math.exp(-d * d * 2.2)
        return f
    bend = lambda t: 1.6 * math.sin(t * 7.3) * min(1, t * 4)
    rows = [(along(a, b, t)[0], along(a, b, t)[1] + bend(t), .003 * math.sin(t * 6), pr(t), pr(t)) for t in ts]; cut = 11
    loft(g, rows[:cut + 1], 'gun_wood', 42, shape=carve, crisp=.2); loft(g, rows[cut:], 'gun_wood', 42, shape=lambda i, q: carve(i + cut, q))
    g.round(along(a, b, .999), along(a, b, 1.004), [(0, 9), (.6, 8.6), (1, 7)], 'gun_wood_pale', n=24); made.append(g)

if wanted('sharpened_pole'): sharpened_pole()
