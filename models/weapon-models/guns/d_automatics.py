# Submachine guns and rifles. Every coordinate here is in the doubled page (1280x800), so the pictures can be read off directly.
from mathutils import Vector as V3
class Lean(Gun):
    """One step of bevel on small panels; full-width bevels on plates with holes, whose short corner edges would otherwise shrink them."""
    def add(s, bm, mat, bevel=0, seg=2, smooth=True): return super().add(bm, mat, bevel, 1 if bevel <= .0012 else seg, smooth)
    def slab(s, pts, z0, z1, mat, bevel=.0012, holes=()):
        o = super().slab(pts, z0, z1, mat, bevel, holes)
        if holes and bevel: o.modifiers['b'].use_clamp_overlap = False
        return o
    def cut(s, make, only=None, piece=''):
        """Takes what make draws out of the named parts, or out of everything of one piece that it touches, before their edges are rounded."""
        k = len(s.parts); make(); new = s.parts[k:]; del s.parts[k:]; s.cutters = getattr(s, 'cutters', [])
        def room(o): return [(min(v.co[i] for v in o.data.vertices), max(v.co[i] for v in o.data.vertices)) for i in range(3)]
        for c in new:
            c.modifiers.clear(); s.cutters.append(c); a = room(c)
            for q in only or [o for o in s.parts if o['piece'] == piece and all(x[0] < y[1] and y[0] < x[1] for x, y in zip(a, room(o)))]:
                m = q.modifiers.new('cut', 'BOOLEAN'); m.object = c; m.solver = 'EXACT'; m.material_mode = 'TRANSFER'; q.modifiers.move(len(q.modifiers) - 1, 0)
    def finish(s): o = super().finish(); [bpy.data.objects.remove(c) for c in getattr(s, 'cutters', [])]; return o
    def shade(s, o):
        """What comes out of the gun is shaded by itself, not by the well it lies in; what slides in it keeps some light."""
        from mathutils.bvhtree import BVHTree
        super().shade(o); me = o.data; mark = me.attributes.get('moves')
        if not mark: return
        co = [v.co.copy() for v in me.vertices]; of = np_array(mark, len(me.polygons)); at = me.color_attributes['Color'].data; rays = [Vector((math.cos(i * 2.4) * math.sqrt(1 - z * z), math.sin(i * 2.4) * math.sqrt(1 - z * z), z)) for i in range(20) for z in [1 - (i + .5) / 20]]
        for k, name in enumerate(s.names):
            if not name: continue
            mine = [p for p in me.polygons if of[p.index] == k]; tree = BVHTree.FromPolygons(co, [p.vertices[:] for p in mine]); known = {}
            for p in mine:
                for l in p.loop_indices:
                    n = me.corner_normals[l].vector; w = me.loops[l].vertex_index; key = (w, round(n.x, 1), round(n.y, 1), round(n.z, 1))
                    if key not in known: q = n.to_track_quat('Z', 'Y'); c = co[w] + n * .0006; known[key] = 1 - .75 * sum(tree.ray_cast(c, q @ r, .05)[0] is not None for r in rays) / len(rays)
                    a = at[l].color; at[l].color = (known[key] if name in ('magazine', 'round') else max(a[0], .6 * known[key]), a[1], a[2], a[3])
def big(name, pid, real, grip, left=False, tilt=0):
    g = Lean(name, pid, real, grip, left, tilt); g.k *= 2; g.off = (g.off[0] * 2, g.off[1] * 2); g.m /= 2; return g
def rr(x0, y0, x1, y1, r=6, n=2):
    """A box with rounded corners."""
    r = min(r, abs(x1 - x0) / 2.01, abs(y1 - y0) / 2.01); return [(cx + r * math.cos(a + k * math.pi / 2 / n), cy + r * math.sin(a + k * math.pi / 2 / n)) for cx, cy, a in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, math.pi / 2), (x0 + r, y0 + r, math.pi), (x1 - r, y0 + r, math.pi * 1.5)) for k in range(n + 1)]
def loft(g, secs, mat, p=3, n=28, steps=2, soft=.0025):
    """A solid drawn through sections (edge point, opposite edge point, half thickness): grips, stocks, magazines. p 2 is oval, 6 nearly square."""
    S = [(*a, *b, h) for a, b, h in secs]; out = []
    for i in range(len(S) - 1):
        b, c = S[i], S[i + 1]; a = S[i - 1] if i else b; d = S[i + 2] if i + 2 < len(S) else c
        out += [tuple(.5 * (2 * b[j] + (c[j] - a[j]) * u + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * u * u + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * u ** 3) for j in range(5)) for u in [k / steps for k in range(steps)]]
    out.append(S[-1]); rows = [(g.at(q[0], q[1]), g.at(q[2], q[3]), q[4]) for q in out]
    def ends(e, inner):
        a, b, h = e; m, w = (a + b) / 2, (a - b) / 2; back = ((inner[0] + inner[1]) / 2 - m).normalized(); r = []
        for t in (0, .3, .65, 1): s = soft * (1 - math.sqrt(1 - (1 - t) ** 2)); f = soft * (1 - math.sqrt(1 - (1 - (1 - t)) ** 2)) ; r.append((m + back * f + w * (1 - s / w.length), m + back * f - w * (1 - s / w.length), h - s))
        return r
    if soft: first, last = ends(rows[0], rows[1]), ends(rows[-1], rows[-2]); rows = [ (a, b, h) for a, b, h in first] + rows[1:-1] + last[::-1]
    bm = bmesh.new(); loops = []; sup = lambda c: math.copysign(abs(c) ** (2 / p), c)
    for a, b, h in rows: m, w = (a + b) / 2, (a - b) / 2; loops.append([bm.verts.new(m + w * sup(math.cos(i * math.tau / n)) + V3((0, h * sup(math.sin(i * math.tau / n)), 0))) for i in range(n)])
    for u, v in zip(loops, loops[1:]): [bm.faces.new((u[i], u[(i + 1) % n], v[(i + 1) % n], v[i])) for i in range(n)]
    bm.faces.new(loops[0]); bm.faces.new(loops[-1]); o = g.add(bm, mat); m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .75; return o
def knob(g, x, y, z, rings, mat, side=0, n=20, turn=0):
    """Turned about the thickness direction; rings are (height in metres, radius). side 1 is the side shown, -1 the far one, 0 both."""
    for f in ((1, -1) if side == 0 else (side,)):
        bm = bmesh.new(); L = [[bm.verts.new(g.at(x + r * math.cos(turn + i * math.tau / n), y + r * math.sin(turn + i * math.tau / n), f * (z + h))) for i in range(n)] for h, r in [(-.001, rings[0][1]), *rings]]
        for u, v in zip(L, L[1:]): [bm.faces.new((u[i], u[(i + 1) % n], v[(i + 1) % n], v[i])) for i in range(n)]
        bm.faces.new(L[0]); bm.faces.new(L[-1]); o = g.add(bm, mat); m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .6
def pin(g, x, y, z, r=7, mat='gun_steel', side=0): knob(g, x, y, z, [(.0006, r), (.0011, r * .6)], mat, side, 10)
def bolt(g, x, y, z, r=9, mat='gun_steel', side=0): knob(g, x, y, z, [(.0011, r), (.0011, r * .5), (.0005, r * .5)], mat, side, 12); knob(g, x, y, z, [(.0007, r * .48)], 'gun_dark', side, 6)
def one(g, pts, z, high, mat, side=1, bevel=.0005, holes=()): return g.slab(pts, side * (z - .001), side * (z + high), mat, bevel, holes)
def strip(g, pts, wide, half, mat, bevel=.0008, steps=4, sharp=()):
    """A bent flat bar, as trigger guards are."""
    p = curve(pts, steps, False, sharp) if steps > 1 else pts; A, B = [], []
    for i, (x, y) in enumerate(p): a, b = p[max(i - 1, 0)], p[min(i + 1, len(p) - 1)]; d = math.hypot(b[0] - a[0], b[1] - a[1]) or 1; u, v = -(b[1] - a[1]) / d * wide / 2, (b[0] - a[0]) / d * wide / 2; A.append((x + u, y + v)); B.append((x - u, y - v))
    return g.slab(A + B[::-1], -half, half, mat, bevel)
def pipe(g, a, b, rings, inner, mat, n=32):
    """An open ring or hood: turned outside, straight bore, no lids."""
    A, B = g.at(*a), g.at(*b); d = (B - A).normalized(); side = V3((0, 1, 0)); up = d.cross(side).normalized(); bm = bmesh.new()
    L = [[bm.verts.new(A + (B - A) * t + (up * math.cos(i * math.tau / n) + side * math.sin(i * math.tau / n)) * q * g.m) for i in range(n)] for t, q in [*rings, (1, inner), (0, inner)]]
    for u, v in zip(L, L[1:] + L[:1]): [bm.faces.new((u[i], u[(i + 1) % n], v[(i + 1) % n], v[i])) for i in range(n)]
    o = g.add(bm, mat); o.modifiers.new('e', 'EDGE_SPLIT').split_angle = .7
def checker(g, a, b, c, d, z, nx, ny, mat, r=5, high=.0008, over=None):
    """Rows of little points between the corners a b (top) and d c (bottom), laid on the surface of `over` where that is given."""
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new(); tree = over and BVHTree.FromPolygons([v.co for v in over.data.vertices], [p.vertices[:] for p in over.data.polygons])
    for f in (1, -1):
        for j in range(ny):
            for i in range(nx - j % 2):
                u, v = (i + .5 + .5 * (j % 2)) / nx, (j + .5) / ny; x, y = [(a[k] * (1 - u) + b[k] * u) * (1 - v) + (d[k] * (1 - u) + c[k] * u) * v for k in (0, 1)]
                if tree: z = abs(tree.ray_cast(g.at(x, y, f * .06), g.at(0, 0, -f) - g.at(0, 0, 0))[0].y)
                L = [[bm.verts.new(g.at(x + q * p, y + q * s, f * (z + h))) for p, s in ((1, 0), (0, 1), (-1, 0), (0, -1))] for h, q in ((-.0004, r), (high, r * .35))]
                for m, n in zip(L, L[1:]): [bm.faces.new((m[k], m[(k + 1) % 4], n[(k + 1) % 4], n[k])) for k in range(4)]
                bm.faces.new(L[-1])
    g.add(bm, mat, smooth=False)
def muzzle(g, a, b, r, mat, bore=.5, lip=.12, **w):
    """A barrel end from a to b, truly hollow."""
    g.round(a, b, [(0, r), (1 - lip, r), (1, r * .88), (1, r * bore), (.1, r * bore)], mat, **w)
    g.round(a, (a[0] + (b[0] - a[0]) * .5, a[1] + (b[1] - a[1]) * .5), [(0, r * bore * .99), (1, r * bore * .99)], 'gun_dark', n=20)

def rail(g, P, a0, a1, sec, mat):
    """A bar with the cross section sec, (z, depth) in millimetres, from a0 to a1 along P."""
    bm = bmesh.new(); L = [[bm.verts.new(g.at(*P(a, d), z * .001)) for z, d in sec] for a in (a0, a1)]; n = len(sec); [bm.faces.new((L[0][i], L[0][(i + 1) % n], L[1][(i + 1) % n], L[1][i])) for i in range(n)]; bm.faces.new(L[0]); bm.faces.new(L[1]); g.add(bm, mat, smooth=False)
def head(g, box, F, B, down, half, cal, long, p=5, lip='gun_plate'):
    """The mouth of a magazine: a trough in the top of box, feed lips, the follower and the top cartridge. F and B are its front and back corners on the page, down the way into it, the rest millimetres."""
    u = .001 / g.m; L = math.hypot(B[0] - F[0], B[1] - F[1]) / u; e = [(B[i] - F[i]) / L for i in (0, 1)]; k = math.hypot(*down); n = [q / k * u for q in down]; P = lambda a, d: (F[0] + e[0] * a + n[0] * d, F[1] + e[1] * a + n[1] * d); H = half * .001
    g.cut(lambda: (loft(g, [(P(1.7, -6), P(L - 1.7, -6), H - .0014), (P(1.7, 14), P(L - 1.7, 14), H - .0014)], 'gun_dark', p, soft=0, steps=1), g.slab([P(-4, -6), P(L * .3, -6), P(L * .3, cal * .4), P(-4, cal * .4)], -H - .004, H + .004, lip, 0)), [box])
    for f in (1, -1): rail(g, P, L * .36, L - 6.5, [(f * (half - 1.2), cal * .62), (f * (half - 1.2), cal * .3), (f * cal * .45, -cal * .06), (f * cal * .4, cal * .04), (f * (half - 2.2), cal * .62)], lip)
    loft(g, [(P(2.1, cal * .74), P(L - 2.1, cal * .74), H - .0017), (P(2.1, cal * .74 + 2.4), P(L - 2.1, cal * .74 + 2.4), H - .0017)], 'gun_steel', p, soft=0, steps=1)
    with g.piece('round'):
        r = cal / 2 * u; a = L - 3; d = cal * .22; end = P(a, d); mid = P(a - long * .74, d); g.round(end, mid, [(0, r * .92), (.02, r), (.05, r), (.055, r * .84), (.09, r * .84), (.1, r * .98), (.96, r * .94), (1, r * .9)], 'gun_brass', n=24); g.round(P(a - long * .735, d), P(a - long, d), [(0, r * .88), (.3, r * .82), (.65, r * .6), (.9, r * .3), (1, r * .1)], 'gun_copper', n=24)
both = (1, -1)

# ---------------------------------------------------------------- H&K MP9, the 10mm submachine gun: black nose, ribbed jacket, big hinge disc at the back.
def make_smg_10mm():
    g = big('smg_10mm', 9, .37, (880, 510), True)
    g.round((345, 198), (668, 197), [(0, 80), (.01, 90), (.06, 92), (.075, 82), (.14, 82), (.155, 93), (.285, 93), (.3, 83), (.34, 83), (.355, 93), (.475, 93), (.49, 84), (.52, 84), (.535, 92), (.74, 91), (.75, 95), (.79, 95), (.8, 88), (.92, 88), (.93, 94), (.975, 94), (1, 88)], 'gun_grey', flat=.65, n=36)
    g.slab([(250, 48), (262, 32), (306, 32), (314, 84), (345, 104), (352, 300), (350, 408), (262, 410), (248, 394), (248, 306), (236, 288), (236, 152), (250, 130)], -.0275, .0275, 'gun_black', .004)
    g.on([(262, 122), (334, 122), (338, 286), (252, 286), (250, 160)], .0275, .0012, 'gun_black', .0008); g.on([(262, 312), (338, 312), (338, 394), (268, 396), (260, 386)], .0275, .0012, 'gun_black', .0008)
    muzzle(g, (252, 230), (210, 230), 32, 'gun_black', .52); g.round((246, 230), (232, 230), [(0, 40), (.7, 40), (1, 36)], 'gun_plate'); g.round((250, 350), (232, 350), [(0, 15), (.7, 15), (1, 11)], 'gun_plate', n=20)
    knob(g, 313, 222, .0285, [(.001, 27), (.002, 25), (.002, 20), (.0045, 19), (.0052, 15), (.0052, 8), (.003, 8)], 'gun_bright', n=32); knob(g, 292, 350, .0285, [(.0012, 17), (.0024, 14), (.003, 9), (.0032, 4)], 'gun_steel')
    for a, b in ((266, 140), (328, 270), (326, 382), (326, 326)): bolt(g, a, b, .0286, 7)
    for a, b in ((375, 394), (440, 461), (500, 517), (606, 644)): g.round((a, 198), (b, 198), [(0, 85), (1, 85)], 'gun_dark', flat=.65, n=36)
    # sights and the step on top
    g.slab([(258, 34), (300, 20), (308, 22), (310, 70), (258, 78)], -.012, -.007, 'gun_black', .0012); g.slab([(258, 34), (300, 20), (308, 22), (310, 70), (258, 78)], .007, .012, 'gun_black', .0012); g.slab([(316, 22), (330, 22), (334, 40), (368, 36), (368, 68), (340, 78), (312, 92)], -.0042, .0042, 'gun_grey', .001)
    g.slab([(306, 72), (380, 78), (390, 70), (450, 70), (482, 98), (482, 122), (310, 122)], -.0125, .0125, 'gun_grey', .003); [g.slab([(384 + i * 17, 67), (393 + i * 17, 67), (393 + i * 17, 76), (384 + i * 17, 76)], -.0115, .0115, 'gun_dark', .0006) for i in range(4)]
    g.slab([(480, 104), (662, 104), (662, 124), (480, 124)], -.009, .009, 'gun_plate', .0015); [g.slab([(532 + i * 13, 100), (539 + i * 13, 100), (539 + i * 13, 112), (532 + i * 13, 112)], -.0085, .0085, 'gun_dark', 0) for i in range(9)]
    # upper receiver with its cooling slots, over a dark core
    up = [(660, 114), (690, 118), (796, 120), (826, 144), (900, 146), (938, 196), (946, 300), (660, 300)]; g.slab(up, -.026, .026, 'gun_grey', .0014, [rr(692, 230, 792, 243, 6), rr(692, 256, 778, 269, 6), rr(704, 160, 790, 208, 5)]); g.slab([(664, 126), (790, 130), (826, 160), (920, 200), (930, 296), (664, 296)], -.0235, .0235, 'gun_dark', 0)
    g.on(rr(712, 168, 782, 200, 4), .0225, .0024, 'gun_steel', .0006); [g.line((722 + i * 9, 172), (722 + i * 9, 196), .0248, wide=3) for i in range(6)]
    g.on([(810, 200), (832, 200), (832, 250), (870, 312), (826, 312), (806, 270)], .026, .001, 'gun_black', .0005)
    knob(g, 888, 250, .026, [(.0012, 53), (.0024, 50), (.0024, 43), (.0016, 42), (.0016, 34), (.0036, 32), (.0042, 28), (.0042, 13), (.0028, 12)], 'gun_grey', n=40); knob(g, 888, 250, .0285, [(.0012, 11)], 'gun_dark', n=6); [pin(g, 888 + 38 * math.cos(a), 250 + 38 * math.sin(a), .0276, 4) for a in [i * math.tau / 6 + .3 for i in range(5)]]
    for z in (-.0095, .0095): g.slab([(872, 134), (950, 130), (968, 134), (992, 166), (984, 190), (946, 214), (876, 190)], z - .0035, z + .0035, 'gun_black', .001)
    g.slab([(846, 142), (890, 138), (960, 176), (966, 196), (930, 214), (850, 180)], -.0085, .0085, 'gun_grey', .0015); g.slab([(930, 142), (944, 140), (946, 180), (930, 182)], -.0075, .0075, 'gun_dark', .0008); knob(g, 966, 162, .013, [(.0015, 10), (.002, 7)], 'gun_steel', n=16)
    # lower receiver
    g.slab([(345, 270), (665, 270), (665, 300), (345, 300)], -.0215, .0215, 'gun_dark', 0)
    low = [(345, 292), (640, 290), (800, 296), (920, 310), (948, 322), (954, 392), (932, 402), (345, 408)]; g.slab(low, -.0265, .0265, 'gun_grey', .0014, [rr(404, 312, 494, 378, 8), rr(508, 334, 632, 356, 10)]); core = g.slab([(350, 298), (920, 316), (944, 330), (944, 390), (350, 400)], -.0238, .0238, 'gun_dark', 0)
    # behind the port: a pocket in the core with the chamber at its front, and the bolt that fills it, a rib of the core between the two sides
    g.cut(lambda: [g.slab(rr(398, 306, 500, 384, 3), f * .003, f * .03, 'gun_dark', 0) for f in both], [core]); g.round((397, 338), (411, 338), [(0, 19), (1, 19), (1, 13), (.2, 13)], 'gun_steel', n=28)
    with g.piece('bolt'):
        [g.slab(rr(405, 313, 492, 377, 4), f * .0035, f * .0236, 'gun_plate', .0006) for f in both]; g.on(rr(414, 322, 474, 350, 5), .0228, .0024, 'gun_steel', .0006); g.on(rr(414, 356, 486, 372, 4), .0228, .0016, 'gun_dark', .0005)
        one(g, rr(516, 326, 548, 364, 6), .0238, .009, 'gun_steel', 1, .0015); [one(g, rr(522 + i * 8, 328, 526 + i * 8, 362, 1), .0325, .0008, 'gun_dark', 1, 0) for i in range(3)]; g.slab(rr(520, 338, 544, 352, 3), .016, .025, 'gun_steel', 0)
    g.round((512, 345), (628, 345), [(0, 6), (1, 6)], 'gun_steel', .0245, 12); g.round((512, 345), (628, 345), [(0, 6), (1, 6)], 'gun_steel', -.0245, 12)
    g.on(rr(642, 306, 792, 382, 7), .0265, .0014, 'gun_grey', .0008); g.on(rr(650, 314, 700, 374, 4), .0279, .001, 'gun_plate', .0005); knob(g, 676, 330, .0288, [(.001, 12), (.002, 10), (.0022, 5)], 'gun_dark', n=18)
    knob(g, 744, 333, .0278, [(.0014, 17), (.0024, 14), (.0026, 6)], 'gun_steel'); one(g, [(740, 324), (776, 336), (784, 344), (780, 352), (736, 342)], .03, .0022, 'gun_dark', 1, .0008); g.disc(720, 364, 4, .0278, .0004, 'gun_white', 10); g.disc(748, 366, 4, .0278, .0004, 'gun_lamp', 10); g.disc(774, 366, 4, .0278, .0004, 'gun_lamp', 10)
    g.on([(400, 288), (600, 288), (600, 300), (400, 302)], .0265, .0022, 'gun_plate', .0006); g.on([(608, 382), (930, 382), (930, 394), (608, 396)], .0265, .0008, 'gun_plate', .0004)
    g.text('10mm AUTO', (806, 352), 13, .0265, 'gun_rubber'); g.text('H&K MP9', (806, 372), 13, .0265, 'gun_rubber'); [bolt(g, a, b, .0266, 8) for a, b in ((370, 312), (370, 390), (612, 372), (936, 380))]; pin(g, 610, 316, .0266, 7)
    # magazine well, trigger and guard
    g.slab([(398, 404), (660, 404), (664, 504), (612, 520), (442, 520), (432, 486), (400, 472)], -.0195, .0195, 'gun_grey', .0025); g.on([(446, 420), (600, 420), (600, 506), (462, 506), (452, 474)], .0195, .001, 'gun_grey', .0006); g.slab([(396, 412), (442, 412), (452, 512), (440, 516), (430, 486), (400, 470)], -.0205, .0205, 'gun_black', .002)
    [g.line((470 + i * 11, 432), (474 + i * 11, 494), .0205, wide=4) for i in range(4)]; g.slab([(654, 404), (724, 404), (728, 500), (658, 504)], -.014, .014, 'gun_grey', .0018); g.slab(rr(662, 472, 700, 508, 5), -.0165, .0165, 'gun_dark', .0014); [g.line((668, 480 + i * 8), (694, 480 + i * 8), .0165, 'gun_plate', 2.5) for i in range(3)]; bolt(g, 690, 436, .0141, 9); bolt(g, 624, 432, .0196, 8)
    strip(g, [(716, 494), (770, 494), (806, 488), (830, 470)], 12, .008, 'gun_grey', .001); g.slab([(782, 404), (838, 404), (842, 480), (812, 492), (800, 470)], -.013, .013, 'gun_black', .002)
    with g.piece('trigger'): g.slab(curve([(764, 388), (786, 388), (786, 430), (776, 452), (766, 478), (756, 478), (764, 448), (764, 424)], 3), -.0042, .0042, 'gun_dark', .001)
    g.cut(lambda: g.slab([(478, 412), (627, 412), (608, 530), (456, 530)], -.0151, .0151, 'gun_dark', 0))
    # magazine
    with g.piece('magazine'):
        box = loft(g, [((484, 430), (620, 430), .0135), ((470, 506), (606, 506), .0135), ((450, 590), (600, 582), .0135), ((414, 684), (566, 674), .0135), ((400, 742), (534, 752), .0135)], 'iron_brown', 5); loft(g, [((462, 516), (494, 516), .0146), ((440, 592), (474, 592), .0146), ((406, 684), (438, 690), .0146), ((398, 742), (426, 746), .0146)], 'gun_black', 5, 16)
        loft(g, [((582, 516), (600, 516), .0144), ((564, 590), (584, 590), .0144), ((524, 684), (544, 684), .0144), ((502, 730), (516, 732), .0144)], 'gun_black', 5, 16); loft(g, [((524, 520), (560, 520), .0146), ((504, 592), (540, 592), .0146), ((470, 680), (506, 684), .0146), ((456, 716), (482, 720), .0146)], 'gun_grey', 4, 16)
        g.slab([(396, 738), (532, 748), (528, 766), (446, 766), (396, 752)], -.0158, .0158, 'gun_plate', .0016); [knob(g, 488 - i * 11 - i * i * 1.6, 560 + i * 34, .0146, [(.0003, 5)], 'gun_dark', n=12) for i in range(5)]
        head(g, box, (484, 430), (620, 430), (-14, 76), 13.5, 10.8, 34)
    # grip
    g.slab([(830, 398), (932, 398), (922, 440), (930, 462), (800, 500), (806, 470)], -.017, .017, 'gun_plate', .003)
    loft(g, [((790, 478), (924, 446), .0145), ((802, 540), (952, 508), .0168), ((836, 620), (992, 584), .0172), ((872, 706), (1040, 652), .0172), ((894, 762), (1064, 696), .0166)], 'gun_grip', 2.9, 36); g.slab([(886, 740), (1062, 680), (1068, 702), (984, 776), (906, 770)], -.0178, .0178, 'gun_rubber', .003)
    g.on(curve([(850, 520), (920, 498), (952, 540), (1018, 656), (1006, 676), (908, 712), (890, 690), (846, 570)], 3), .0160, .0016, 'gun_rubber', .001); checker(g, (854, 522), (934, 500), (1008, 662), (904, 700), .0177, 6, 9, 'gun_plate', 6)
    bolt(g, 880, 530, .0174, 9); bolt(g, 956, 676, .0174, 9)
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(-42, 228), grab=(480, 690)), work=dict(piece='bolt', way=(78, 0), grab=(532, 345, 33), springs=True, stays=True, chambers=True), trigger=dict(pivot=(775, 404), turn=14), round=True, port=(449, 345, -26)); made.append(g)

# ---------------------------------------------------------------- M3A1: drawn along its own barrel; u from the muzzle back, v downwards.
def make_grease_gun():
    g = big('grease_gun', 332, .53, (1088, 300), True, -20); C, S_ = math.cos(math.radians(20)), math.sin(math.radians(20)); U = lambda u, v: (60 + u * C + v * S_, 500 - u * S_ + v * C); Q = lambda pts: [U(*p) for p in pts]
    muzzle(g, U(60, 3), U(-12, 3), 45, 'gun_steel', .42); g.round(U(360, 3), U(50, 3), [(0, 47), (.05, 47), (.08, 42), (.9, 42), (.94, 46), (1, 46)], 'gun_steel'); g.round(U(18, 3), U(10, 3), [(0, 47), (1, 47)], 'gun_dark')
    # barrel nut with its knurling and ratchet
    g.round(U(470, -4), U(338, -4), [(0, 92), (.08, 98), (.3, 98), (.34, 90), (.4, 90), (.44, 101), (.82, 101), (.86, 94), (.96, 90), (1, 76)], 'gun_plate', n=48)
    for i in range(30): a = i * math.tau / 30; g.round(U(410, -4 + 100 * math.cos(a)), U(364, -4 + 100 * math.cos(a)), [(0, 3), (.15, 5.5), (.85, 5.5), (1, 3)], 'gun_plate', math.sin(a) * 100 * g.m, 6)
    g.round(U(344, 1), U(326, 1), [(0, 66), (.7, 64), (1, 52)], 'gun_steel'); g.slab(Q([(396, -118), (470, -118), (474, -90), (392, -90)]), -.007, .007, 'gun_plate', .0012)
    # receiver tube with the pressed seam, ribs and end cap
    tube = g.round(U(1110, 0), U(462, 0), [(0, 64), (.012, 79), (.03, 86), (.06, 87), (.065, 91), (.09, 91), (.095, 87), (.985, 87), (1, 80)], 'gun_grey', n=48)
    g.slab(Q(rr(470, 20, 1106, 34, 4)), -.0406, .0406, 'gun_plate', .0012); g.slab(Q(rr(500, -34, 650, -22, 5)), -.0383, .0383, 'gun_plate', .001); g.slab(Q(rr(800, -34, 1050, -22, 5)), -.0383, 0, 'gun_plate', .001); g.slab(Q(rr(884, -34, 1050, -22, 5)), 0, .0383, 'gun_plate', .001)
    g.round(U(1108, 0), U(1121, 0), [(0, 40), (.6, 40), (1, 30)], 'gun_plate', n=28); g.round(U(1104, 0), U(1126, 0), [(0, 16), (.8, 16), (1, 12)], 'gun_steel', n=20)
    # hinged cover over the port on top; its port and bolt with the finger hole, on the side shown
    g.slab(Q([(552, -78), (566, -104), (734, -110), (748, -100), (752, -70)]), -.022, .022, 'gun_black', .0035); [g.slab(Q(rr(582 + i * 38, -113, 604 + i * 38, -100, 4)), -.014, .014, 'gun_plate', .001) for i in range(4)]; g.round(U(560, -84), U(746, -84), [(0, 8), (1, 8)], 'gun_steel', -.0215, 14); [g.round(U(a, -84), U(a + 34, -84), [(0, 11), (1, 11)], 'gun_plate', -.0215, 14) for a in (566, 632, 700)]
    window = rr(672, -44, 860, 6, 7); g.cut(lambda: g.slab(Q(window), 0, .06, 'gun_dark', 0), [tube]); one(g, Q(rr(660, -55, 872, 17, 10)), .03, .009, 'gun_plate', 1, .0008, [Q(window)]); g.round(U(640, 0), U(692, 0), [(0, 34), (1, 34), (1, 16), (.2, 16)], 'gun_steel', n=32)
    ring = lambda r: Q([(712 + r * math.cos(i * math.tau / 24), -19 + r * math.sin(i * math.tau / 24)) for i in range(24)])
    with g.piece('bolt'):
        b = g.round(U(655, 0), U(884, 0), [(0, 68), (.03, 74), (.97, 74), (1, 68)], 'gun_steel', n=48); g.cut(lambda: g.slab(ring(17), .019, .06, 'gun_dark', 0), [b]); g.slab(ring(21), .022, .0318, 'gun_bright', .0005, [ring(16.5)]); [g.round(U(a, 0), U(a + 5, 0), [(0, 74.6), (1, 74.6)], 'gun_dark', n=48) for a in (756, 768, 780, 840)]
    one(g, Q(rr(720, -52, 860, 10, 10)), .036, .0025, 'gun_plate', -1, .0008); [pin(g, *U(a, b), .0384, 6, side=-1) for a, b in ((738, -38), (842, -38), (738, -4), (842, -4))]
    # sights
    g.slab(Q([(1000, -76), (1006, -134), (1046, -134), (1052, -76)]), -.0115, .0115, 'gun_plate', .0012, [Q(rr(1018, -126, 1034, -110, 7))]); g.slab(Q([(980, -74), (984, -88), (1096, -84), (1100, -66)]), -.014, .014, 'gun_plate', .002); g.slab(Q([(398, -98), (406, -124), (424, -124), (440, -98)]), -.0026, .0026, 'gun_black', .0008)
    # magazine housing and magazine, set a little forward of the drawn axis
    M = lambda u, v: U(u - 18, v + 6); N = lambda pts: [M(*p) for p in pts]
    loft(g, [(M(522, 60), M(646, 60), .0165), (M(520, 120), M(650, 116), .0165), (M(532, 200), M(671, 190), .0165), (M(540, 262), M(685, 246), .0165)], 'gun_plate', 6); loft(g, [(M(530, 246), M(688, 232), .0178), (M(534, 268), M(692, 252), .0178)], 'gun_black', 6, soft=.0015); loft(g, [(M(514, 96), M(654, 96), .0178), (M(514, 116), M(656, 114), .0178)], 'gun_black', 6, soft=.0015)
    for a in (556, 588, 620): g.on(N([(a, 126), (a + 12, 126), (a + 24, 236), (a + 12, 237)]), .0162, .0014, 'gun_black', .0006)
    g.cut(lambda: loft(g, [(M(536, 134), M(645, 124), .0143), (M(543, 240), M(672, 226), .0145), (M(546, 285), M(694, 270), .0145), (M(548, 310), M(704, 294), .0145)], 'gun_dark', 8, soft=0))
    with g.piece('magazine'):
        box = loft(g, [(M(540, 158), M(644, 148), .0132), (M(546, 240), M(668, 226), .0135), (M(550, 300), M(690, 284), .0135), (M(552, 340), M(694, 322), .0135), (M(560, 466), M(708, 446), .0135)], 'gun_steel', 5.5); g.slab(N([(552, 462), (712, 440), (716, 458), (556, 484)]), -.0155, .0155, 'gun_plate', .0016); g.on(N([(585, 280), (601, 278), (616, 446), (600, 448)]), .0132, .0012, 'gun_steel', .0008); g.on(N([(647, 272), (661, 270), (680, 436), (666, 438)]), .0132, .0012, 'gun_steel', .0008); [knob(g, *M(630 + i * 2.6, 290 + i * 32), .0134, [(.0003, 6)], 'gun_dark', n=12) for i in range(5)]
        head(g, box, M(540, 158), M(644, 148), [a - b for a, b in zip(U(7, 82), U(0, 0))], 13.2, 12, 33, 5.5)
    g.slab(Q([(636, 74), (694, 74), (686, 140), (664, 150), (644, 130)]), -.009, .009, 'gun_black', .0015); [g.line(U(664, 100 + i * 10), U(682, 98 + i * 10), .009, 'gun_plate', 3) for i in range(4)]
    # trigger housing and guard
    g.slab(Q([(690, 62), (1010, 56), (1006, 132), (960, 132), (930, 106), (848, 116), (830, 166), (718, 172), (700, 128)]), -.0125, .0125, 'gun_black', .0025); g.on(Q([(724, 88), (812, 88), (806, 138), (738, 142)]), .0125, .001, 'gun_plate', .0006); [bolt(g, *U(a, b), .0126, 9) for a, b in ((708, 88), (832, 88), (986, 82))]; bolt(g, *U(772, 114), .0135, 11)
    strip(g, Q([(828, 130), (832, 176), (856, 196), (910, 196), (950, 182), (962, 150)]), 15, .0085, 'gun_black', .0012)
    with g.piece('trigger'): g.slab(curve(Q([(884, 82), (912, 82), (908, 126), (896, 148), (900, 172), (886, 172), (878, 146), (886, 122)]), 3), -.0042, .0042, 'gun_steel', .001)
    # grip: stamped, with a pale rear shell
    hold = loft(g, [(U(966, 60), U(1092, 62), .0155), (U(958, 130), U(1108, 124), .016), (U(972, 220), U(1136, 206), .0165), (U(998, 318), U(1160, 292), .0165)], 'gun_grey', 3.2, 36); loft(g, [(U(960, 90), U(1010, 90), .0172), (U(952, 140), U(1004, 134), .0174), (U(964, 220), U(1024, 212), .0178), (U(988, 326), U(1050, 312), .0176)], 'gun_black', 3.4); g.slab(Q([(988, 312), (1160, 284), (1164, 306), (1004, 340)]), -.0175, .0175, 'gun_black', .002)
    checker(g, U(1030, 110), U(1086, 108), U(1132, 272), U(1056, 284), .0157, 7, 15, 'gun_grey', 5, .0012, hold); bolt(g, *U(1040, 84), .0158, 10); bolt(g, *U(1090, 292), .0168, 9)
    # sockets of the wire stock along the lower back of the receiver, and markings
    for z in (.0245, -.0245): g.round(U(880, 60), U(1112, 60), [(0, 9), (.04, 13), (.96, 13), (1, 10), (1, 6), (.9, 6)], 'gun_plate', z, 18); [g.round(U(a, 60), U(a + 26, 60), [(0, 17), (1, 17)], 'gun_black', z, 18) for a in (900, 1062)]
    g.text('CAL .45 M3A1', U(738, 134), 10, .0135, 'gun_steel', .0004, 20); go = lambda u, v: (u * C + v * S_, -u * S_ + v * C)
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=go(20, 257), grab=M(640, 400)), work=dict(piece='bolt', way=go(95, 0), grab=(*U(712, -19), 32), springs=True, chambers=True), trigger=dict(pivot=U(898, 104), turn=14), round=True, port=(*U(712, -19), 39)); made.append(g)

# ---------------------------------------------------------------- P90c: pale side shells over a black frame, thumbhole stock, magazine lying along the top.
def make_p90c():
    g = big('p90c', 296, .5, (412, 505))
    hole1 = curve([(318, 462), (350, 450), (386, 462), (396, 490), (386, 540), (356, 600), (320, 612), (294, 594), (290, 548), (308, 492)], 4); hole2 = curve([(466, 462), (520, 456), (556, 486), (574, 540), (566, 610), (540, 648), (500, 656), (470, 620), (452, 590), (432, 566), (444, 500)], 4)
    big_hole = lambda h, k: [(sum(p[0] for p in h) / len(h) + (x - sum(p[0] for p in h) / len(h)) * k, sum(p[1] for p in h) / len(h) + (y - sum(p[1] for p in h) / len(h)) * k) for x, y in h]
    frame = [(92, 500), (118, 426), (120, 380), (140, 310), (160, 262), (180, 252), (318, 250), (320, 318), (790, 318), (798, 214), (900, 206), (940, 200), (1016, 232), (1022, 330), (1010, 346), (1002, 440), (974, 486), (958, 540), (930, 600), (898, 652), (860, 682), (834, 682), (816, 650), (812, 562), (770, 560), (722, 600), (706, 700), (684, 752), (656, 778), (490, 778), (446, 742), (360, 736), (310, 712), (262, 668), (240, 604), (150, 586), (106, 560), (94, 540)]
    core = g.slab(frame, -.0225, .0225, 'gun_black', .005, [big_hole(hole1, 1.07), big_hole(hole2, 1.06)]); g.slab([(p[0] * .96 + 13, p[1] * .96 + 21) for p in hole1], -.006, .006, 'gun_dark', 0)
    lower = curve([(108, 500), (128, 432), (230, 426), (400, 424), (640, 426), (884, 426), (890, 480), (872, 590), (850, 640), (836, 600), (816, 508), (780, 494), (690, 498), (652, 520), (640, 600), (622, 690), (596, 716), (468, 700), (446, 672), (436, 616), (408, 604), (390, 640), (350, 682), (300, 660), (258, 618), (240, 552), (190, 552), (112, 542)], 3, True, (0, 1, 5, 6, 9, 10, 12, 27))
    g.slab(lower, -.0275, .0275, 'gun_white', .0032, [big_hole(hole1, 1.0), big_hole(hole2, 1.0)])
    upper = [(132, 384), (146, 310), (166, 264), (240, 256), (300, 322), (880, 306), (884, 380), (868, 388), (232, 388)]; shell = g.slab([(130, 386), (148, 308), (168, 264), (244, 256), (320, 262), (326, 314), (760, 306), (786, 280), (796, 222), (884, 214), (892, 250), (880, 380), (866, 388), (230, 388)], -.0278, .0278, 'gun_white', .006)
    g.slab([(232, 384), (874, 384), (870, 430), (232, 430)], -.0245, .0245, 'gun_dark', .001)
    # butt pad and rear details
    g.on([(150, 300), (212, 300), (206, 372), (136, 376)], .0276, .0012, 'gun_grey', .001); g.on([(116, 442), (196, 436), (190, 536), (112, 532), (106, 500)], .0272, .0012, 'gun_grey', .001); g.on(curve([(212, 446), (238, 440), (234, 500), (214, 546), (200, 540), (204, 490)], 3), .0272, .0018, 'gun_white', .001); g.slab([(86, 486), (104, 440), (118, 440), (108, 556), (96, 548)], -.024, .024, 'gun_rubber', .003); [g.slab([(97, 484 + i * 13), (110, 484 + i * 13), (110, 488 + i * 13), (97, 488 + i * 13)], -.0246, .0246, 'gun_dark', .0004) for i in range(5)]
    knob(g, 270, 286, .027, [(.0012, 20), (.0022, 17), (.0022, 9), (.0012, 9)], 'gun_grey', n=28); g.on(curve([(258, 262), (286, 252), (294, 270), (288, 310), (262, 316), (252, 300)], 3), .0262, .0016, 'gun_grey', .0008)
    # magazine: clear, with the cartridges lying across. It comes out backwards and up, so its nose under the sight and its tail are cut slantwise;
    # what stays is the clear window ahead of the nose, the ramp behind the tail and the tray with the throat for the feed lips.
    g.cut(lambda: g.slab([(352, 290), (722, 290), (722, 319), (381, 319)], -.0235, .0235, 'gun_dark', 0), [shell]); g.cut(lambda: g.slab([(377, 300), (509, 300), (562, 361), (438, 361)], -.0136, .0136, 'gun_dark', 0), [shell, core])
    g.slab([(609, 212), (800, 208), (800, 300), (780, 312), (709, 312)], -.0225, .0225, 'gun_white', .0015); g.slab([(603.5, 213), (611, 213), (715, 317), (707.5, 317)], -.0215, .0215, 'gun_dark', 0); g.slab([(314, 252), (378.5, 318), (314, 318)], -.0225, .0225, 'gun_grey', .0015)
    [g.on(rr(x, 228, x + 12, min(298, x - 394), 5), .0223, .0012, mt, .0008) for x, mt in ((648, 'gun_white'), (666, 'gun_white'), (684, 'gun_grey'), (702, 'gun_white'), (720, 'gun_white'), (738, 'gun_white'), (756, 'gun_grey'))]; [g.slab([(322, 306), (786, 300), (782, 318), (322, 322)], f * .0236, f * .0262, 'gun_grey', .0008) for f in both]
    with g.piece('magazine'):
        g.slab([(316, 240), (520, 232), (560, 214), (601, 212), (703, 314), (701, 317), (384, 317), (316, 249)], -.0225, .0225, 'gun_white', .0025)
        for i in range(9): x = 350 + i * 17; g.on(rr(x, 252, x + 11, min(300, x - 74), 5), .0223, .0012, 'gun_white' if i % 4 else 'gun_grey', .0008)
        [g.on(rr(x, x - 370, x + 12, 298, 5), .0223, .0012, mt, .0008) for x, mt in ((612, 'gun_grey'), (630, 'gun_white'))]
        # the loop it is lifted by
        g.slab(curve([(596, 160), (560, 156), (520, 196), (508, 230), (500, 290), (510, 302), (596, 300), (604, 280), (600, 220), (622, 190)], 3, True, (0,)), -.0258, .0258, 'gun_grey', .004); g.on([(560, 212), (604, 208), (600, 294), (566, 296)], .0258, .0012, 'gun_dark', .0006); g.on([(532, 200), (560, 178), (556, 260), (520, 278), (520, 236)], .0258, .0014, 'gun_white', .001); bolt(g, 536, 289, .0259, 9)
        g.slab([(428, 226), (474, 224), (474, 238), (428, 240)], -.014, .014, 'gun_dark', .0015)
        # the feed throat below, its mouth down, a cartridge between the lips
        box = g.slab([(390, 312), (500, 312), (544, 356), (434, 356)], -.0126, .0126, 'gun_grey', .001); head(g, box, (544, 356), (434, 356), (-1, -1), 12.6, 8.4, 40, 9)
    # sight housing on the rail
    g.slab([(588, 180), (612, 166), (700, 178), (984, 176), (1000, 210), (880, 214), (600, 212)], -.0175, .0175, 'gun_black', .0025); g.slab([(604, 130), (620, 96), (680, 92), (700, 106), (960, 94), (984, 120), (1012, 180), (1016, 226), (984, 234), (930, 196), (700, 184), (640, 160), (612, 160)], -.021, .021, 'gun_white', .0045)
    g.slab([(728, 80), (750, 36), (776, 24), (920, 22), (958, 48), (976, 100), (728, 108)], -.0165, .0165, 'gun_white', .005); g.slab([(926, 26), (946, 38), (984, 82), (990, 120), (960, 124), (948, 60)], -.0175, .0175, 'gun_black', .003); g.round((968, 74), (984, 76), [(0, 34), (.7, 34), (1, 30), (1, 25), (.5, 25)], 'gun_black', flat=.9); g.round((966, 74), (978, 75), [(0, 24), (1, 24)], 'gun_glass')
    g.slab([(996, 128), (1038, 132), (1038, 182), (1026, 190), (1030, 226), (1038, 262), (1004, 258), (990, 200)], -.014, .014, 'gun_black', .003); g.slab([(604, 132), (614, 104), (626, 104), (622, 154), (608, 156)], -.012, .012, 'gun_glass', .002)
    g.line((742, 96), (962, 92), .021, 'gun_grey', 5, .0006); g.on([(720, 122), (900, 114), (900, 158), (724, 164)], .0208, .001, 'gun_white', .0008); knob(g, 836, 64, .016, [(.0014, 20), (.0042, 18), (.005, 15), (.005, 8), (.0034, 8)], 'gun_grey', n=28); [g.line((836 + 14 * math.cos(i), 64 + 14 * math.sin(i)), (836 + 18 * math.cos(i), 64 + 18 * math.sin(i)), .021, wide=2.5) for i in range(0)]; knob(g, 654, 122, .0205, [(.001, 15), (.0032, 13), (.0036, 6)], 'gun_grey'); [bolt(g, a, b, .0206, 8) for a, b in ((690, 140), (930, 116), (930, 166), (980, 196))]
    [g.slab([(700 + i * 26, 194), (712 + i * 26, 194), (712 + i * 26, 210), (700 + i * 26, 210)], -.0182, .0182, 'gun_grey', .0006) for i in range(8)]
    # trigger, selector, cocking handle, prong, screws
    with g.piece('trigger'): g.slab(curve([(486, 432), (520, 432), (522, 500), (516, 540), (524, 590), (506, 594), (490, 556), (490, 500)], 3), -.0055, .0055, 'gun_dark', .0015); g.slab([(440, 566), (546, 574), (542, 590), (446, 588)], -.013, .013, 'gun_grey', .0025); pin(g, 500, 580, .0131, 7)
    slot = rr(738, 334, 862, 352, 7); g.cut(lambda: g.slab(slot, -.05, .05, 'gun_dark', 0), [shell]); [one(g, rr(729, 326, 871, 360, 10), .0276, .0012, 'gun_grey', f, .0006, [slot]) for f in both]
    with g.piece('bolt'): [one(g, rr(824, 335, 852, 351, 6), .0236, .0118, 'gun_dark', f, .0014) for f in both]; g.slab(rr(828, 338, 848, 348, 3), -.024, .024, 'gun_dark', 0); [one(g, rr(829 + i * 7, 337, 832 + i * 7, 349, 1), .0353, .0007, 'gun_steel', f, 0) for i in range(3) for f in both]
    # empties fall out underneath
    g.cut(lambda: g.slab(rr(376, 692, 430, 770, 3), -.0125, .0125, 'gun_dark', 0), [core])
    g.on(rr(786, 442, 850, 468, 6), .0272, .0014, 'gun_white', .0008); [g.line((796 + i * 10, 446), (796 + i * 10, 464), .0286, wide=3) for i in range(5)]
    [bolt(g, a, b, .0277, 9) for a, b in ((330, 350), (610, 350), (856, 236), (170, 332))]; [bolt(g, a, b, .0274, 9) for a, b in ((610, 456), (612, 680), (330, 648), (160, 456))]; g.on([(660, 440), (752, 440), (752, 480), (672, 482)], .0274, .001, 'gun_white', .0008); g.text('P90c  5.7x28', (380, 360), 18, .0278, 'gun_rubber'); g.text('FN HERSTAL', (628, 361), 11, .0278, 'gun_rubber'); g.disc(424, 446, 6, .0274, .0006, 'gun_lamp', 12)
    g.on([(896, 226), (1004, 244), (1010, 330), (988, 340), (984, 440), (960, 480), (900, 500), (888, 420)], .0223, .0016, 'gun_black', .0012); [g.on([(912, 262 + i * 18), (1000, 264 + i * 18), (1000, 271 + i * 18), (912, 269 + i * 18)], .0239, .0008, 'gun_dark', .0003) for i in range(4)]; [g.on([(886 + 0 * i, 520 + i * 18), (936 - i * 7, 520 + i * 18), (932 - i * 7, 528 + i * 18), (884, 528 + i * 18)], .0225, .0012, 'gun_plate', .0005) for i in range(5)]
    [g.on([(664, 560 + i * 24), (704 - i * 1, 556 + i * 24), (702 - i * 1, 566 + i * 24), (662, 570 + i * 24)], .0225, .0012, 'gun_plate', .0005) for i in range(7)]
    # barrel and flash hider
    g.round((940, 386), (1000, 390), [(0, 44), (.1, 48), (.55, 48), (.7, 40), (1, 36)], 'gun_steel'); g.round((990, 392), (1100, 394), [(0, 34), (.9, 34), (1, 40)], 'gun_steel'); muzzle(g, (1080, 394), (1190, 395), 44, 'gun_plate', .45, .1); [g.round((1100 + 0, 394 + 43 * math.cos(a)), (1160, 394.6 + 43 * math.cos(a)), [(0, 4), (.1, 7), (.9, 7), (1, 4)], 'gun_dark', 43 * g.m * math.sin(a), 8) for a in [i * math.tau / 6 + .5 for i in range(6)]]; g.round((1172, 395), (1180, 395), [(0, 46), (1, 46)], 'gun_steel')
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(-190, -190), grab=(470, 232)), work=dict(piece='bolt', way=(-78, 0), grab=(838, 343, -34), springs=True, chambers=True, name='charging handle'), trigger=dict(pivot=(503, 442), turn=10), round=True, port=(403, 742, 0)); made.append(g)

# ---------------------------------------------------------------- AK-112: burled wood fore-end, an open wooden shoulder piece and a hooded foresight.
def ak(g, ext=False):
    # shoulder piece: a wooden ring round a dark steel web
    g.slab(curve([(48, 376), (110, 366), (158, 360), (164, 430), (162, 488), (122, 520), (52, 518), (22, 508), (30, 440), (40, 400)], 4, True, (0, 2, 6, 7)), -.0195, .0195, 'gun_wood', .005, [[(102 + 30 * math.cos(a) - 12 * math.sin(a), 440 - 16 * math.cos(a) - 27 * math.sin(a)) for a in [k * math.tau / 20 for k in range(20)]]]); g.slab([(62, 402), (140, 396), (142, 474), (62, 482)], -.008, .008, 'gun_dark', .001)
    g.slab([(144, 356), (172, 344), (178, 470), (150, 478)], -.0185, .0185, 'gun_plate', .0025); [bolt(g, 160, y, .0186, 7) for y in (374, 456)]; bolt(g, 56, 398, .0192, 7); bolt(g, 104, 502, .0192, 7)
    # receiver
    body = [(160, 354), (184, 340), (232, 330), (346, 328), (400, 338), (400, 436), (384, 462), (250, 458), (164, 436)]; g.slab(body, -.0215, .0215, 'gun_blue', .003, [rr(198, 356, 286, 384, 7)]); core = g.slab([(170, 350), (392, 344), (392, 440), (250, 450), (172, 430)], -.019, .019, 'gun_dark', 0)
    g.cut(lambda: [g.slab(rr(195, 353, 291, 387, 3), f * .003, f * .03, 'gun_dark', 0) for f in both], [core]); g.round((292, 370), (282, 370), [(0, 13), (1, 13), (1, 8), (.2, 8)], 'gun_steel', n=24)
    # the bolt closes the port on both sides and has a handle on each
    with g.piece('bolt'):
        [g.slab(rr(200, 357, 281, 383, 3), f * .0035, f * .0178, 'gun_steel', .0006) for f in both]; g.on(rr(258, 361, 278, 367, 2), .0177, .0006, 'gun_dark', .0002); g.on(rr(204, 373, 250, 377, 2), .0177, .0004, 'gun_dark', 0)
        [one(g, rr(254, 362, 271, 378, 5), .0177, .0153, 'gun_steel', f, .003) for f in both]
    g.slab(curve([(182, 342), (230, 324), (306, 314), (348, 314), (362, 332), (340, 346), (190, 350)], 3), -.0165, .0165, 'gun_blue', .005); [g.slab([(204 + i * 19, 334 - i * 3.6), (212 + i * 19, 332 - i * 3.6), (212 + i * 19, 346), (204 + i * 19, 346)], -.0172, .0172, 'gun_plate', .0006) for i in range(6)]
    g.slab([(308, 318), (350, 316), (354, 452), (312, 452)], -.0232, .0232, 'gun_plate', .0022); g.slab([(346, 324), (372, 330), (374, 446), (350, 450)], -.0246, .0246, 'gun_steel', .0025); g.slab([(389, 434), (424, 440), (416, 470), (391, 474)], -.0175, .0175, 'gun_plate', .0025)
    one(g, [(196, 392), (276, 386), (284, 394), (280, 402), (204, 406), (194, 400)], .0215, .0024, 'gun_steel', 1, .0008); knob(g, 276, 395, .0215, [(.003, 11), (.004, 9), (.0042, 4)], 'gun_steel'); one(g, [(276, 390), (290, 392), (292, 418), (280, 420)], .0215, .0026, 'gun_dark', 1, .0008); g.on([(180, 414), (300, 414), (300, 442), (240, 444), (182, 428)], .0215, .0009, 'gun_blue', .0006)
    g.text('AK-112', (194, 432), 13, .0224, 'gun_steel'); [pin(g, a, b, .0217, 6) for a, b in ((180, 360), (298, 352), (180, 398), (296, 440), (250, 450))]; [bolt(g, 331, y, .0233, 7) for y in (336, 436)]; [g.on(rr(318, 356 + i * 14, 344, 363 + i * 14, 3), .0232, .0008, 'gun_dark', .0003) for i in range(4)]
    # grip, trigger and guard
    g.slab([(164, 420), (218, 424), (214, 494), (196, 506), (170, 500)], -.0145, .0145, 'gun_black', .002); loft(g, [((166, 478), (214, 486), .0135), ((150, 530), (202, 540), .0148), ((132, 580), (190, 586), .0148), ((124, 616), (178, 622), .014)], 'gun_black', 3.2, soft=.003); g.on(curve([(174, 502), (190, 506), (188, 536), (168, 584), (150, 610), (138, 602), (150, 556)], 3), .0128, .0032, 'gun_wood', .0016); bolt(g, 172, 540, .0161, 6)
    with g.piece('trigger'): g.slab(curve([(220, 434), (236, 434), (238, 470), (228, 494), (232, 514), (222, 514), (216, 492), (222, 468)], 3), -.0035, .0035, 'gun_steel', .0008)
    strip(g, [(200, 520), (206, 538), (232, 540), (246, 522), (248, 468)], 8, .007, 'gun_plate', .0008); g.slab([(212, 430), (254, 434), (252, 466), (240, 476), (214, 460)], -.012, .012, 'gun_black', .0015)
    # magazine and its well
    g.slab([(244, 450), (392, 456), (388, 494), (240, 490)], -.0172, .0172, 'gun_blue', .0014); g.cut(lambda: g.slab([(250.5, 426), (387.5, 426), (381, 500), (240.5, 500)], -.0146, .0146, 'gun_dark', 0)); g.slab([(247, 425), (389, 425), (389, 433), (247, 433)], -.0152, .0152, 'gun_dark', 0)
    with g.piece('magazine'):
        if ext: box = loft(g, [((251, 440), (384, 440), .0135), ((238, 530), (374, 534), .0138), ((236, 610), (374, 612), .0138), ((236, 664), (378, 664), .0138), ((252, 692), (374, 692), .0135), ((300, 716), (346, 716), .012)], 'gun_black', 6)
        else: box = loft(g, [((251, 440), (384, 440), .0135), ((240, 520), (376, 526), .0138), ((236, 584), (364, 596), .0138), ((270, 600), (352, 610), .012)], 'gun_black', 6)
        bot = 676 if ext else 576
        for x, w, mt in ((264, 18, 'gun_plate'), (300, 12, 'gun_dark'), (322, 14, 'gun_steel'), (350, 12, 'gun_plate')): g.on([(x, 498), (x + w, 498), (x + w - 5, bot), (x - 5, bot)], .0136, .0018 if mt != 'gun_dark' else .0005, mt, .0008)
        [g.on(rr(246, y, 256, y + 5, 2), .0136, .0008, 'gun_dark', .0003) for y in range(510, bot, 22)]
        if ext: g.slab([(234, 640), (382, 640), (382, 668), (366, 688), (346, 718), (300, 718), (250, 692), (234, 664)], -.0155, .0155, 'gun_plate', .002, ()); g.on([(256, 652), (362, 652), (362, 664), (256, 664)], .0155, .001, 'gun_dark', .0004)
        else: g.slab([(234, 574), (366, 584), (364, 600), (352, 614), (284, 606), (234, 590)], -.0155, .0155, 'gun_plate', .002)
        head(g, box, (384, 440), (251, 440), (-9, 80), 13.5, 11, 72, 6)
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(-17, 160), grab=(306, 660 if ext else 585)), work=dict(piece='bolt', way=(-56, 0), grab=(262, 370, -31), springs=True, chambers=True), trigger=dict(pivot=(228, 446), turn=10), round=True, port=(264, 370, 20))
    # fore-end: burled wood swelling to the front, steel bands, cooling holes along the top
    loft(g, [((372, 330), (372, 438), .0225), ((440, 326), (440, 440), .0245), ((540, 312), (540, 440), .0265), ((640, 300), (640, 439), .028), ((700, 296), (700, 437), .0275)], 'gun_wood', 2.5, 44, 4, .002)
    loft(g, [((660, 296), (660, 440), .0288), ((674, 295), (674, 439), .0288)], 'gun_wood_dark', 2.5, 44, 1, .0012); loft(g, [((696, 292), (696, 438), .0286), ((722, 293), (722, 437), .0282), ((738, 306), (738, 424), .022)], 'gun_black', 2.5, 44, 3, .0018); loft(g, [((366, 330), (366, 440), .0238), ((382, 328), (382, 441), .024)], 'gun_plate', 2.6, 44, 1, .0012)
    for i in range(5): x = 440 + i * 44; y = 344 - i * 4; g.on(rr(x, y, x + 26, y + 11, 5), .0225 + i * .0009, .0012, 'gun_dark', .0006)
    [g.slab(rr(x, 432, x + 90, 446, 5), -.0085, .0085, 'gun_plate', .0012) for x in (430, 560)]; bolt(g, 712, 366, .0278, 8)
    # barrel, gas block and brake, slightly climbing as drawn
    b = lambda x: 362 - (x - 740) * .062
    g.round((730, b(730)), (900, b(900)), [(0, 46), (.06, 46), (.12, 34), (.2, 34), (.22, 29), (1, 29)], 'gun_steel'); g.round((880, b(880)), (1092, b(1092)), [(0, 38), (.04, 48), (.3, 49), (.32, 45), (.72, 45), (.74, 49), (.94, 48), (1, 42)], 'gun_black'); g.round((1084, b(1084)), (1214, b(1214)), [(0, 36), (.1, 36), (.13, 33), (1, 33)], 'gun_plate'); muzzle(g, (1204, b(1204)), (1256, b(1256)), 43, 'gun_steel', .55, .16); g.round((1212, b(1212)), (1222, b(1222)), [(0, 45), (1, 45)], 'gun_dark'); g.round((1246, b(1246)), (1259, b(1259)), [(0, 38), (.6, 38), (1, 34), (1, 24), (0, 24)], 'gun_copper')
    for i in range(3):
        for a in (.6, math.pi - .6, math.pi + .6, -.6): x = 1112 + i * 32; g.round((x, b(x) + 33 * math.cos(a)), (x + 20, b(x + 20) + 33 * math.cos(a)), [(0, 2), (.15, 5), (.85, 5), (1, 2)], 'gun_dark', 33 * g.m * math.sin(a), 8)
    g.slab([(936, 292), (1084, 284), (1084, 304), (936, 312)], -.009, .009, 'gun_black', .0015); g.slab([(890, 380), (962, 378), (962, 400), (892, 402)], -.009, .009, 'gun_black', .002); g.round((1044, b(1044)), (1054, b(1054)), [(0, 50.5), (1, 50.5)], 'gun_steel'); [bolt(g, x, b(x), 48 * g.m, 7) for x in (916, 1070)]
    # hooded foresight, open from end to end
    g.slab([(992, 270), (1048, 268), (1058, 296), (984, 300)], -.0065, .0065, 'gun_black', .0015); c = lambda x: 232 - (x - 1015) * .062
    pipe(g, (966, c(966)), (1066, c(1066)), [(0, 43), (.02, 46), (.1, 51), (.3, 51), (.34, 47), (.62, 47), (.66, 52), (.9, 52), (1, 46)], 39, 'gun_black', 36); g.slab([(1012, 196), (1020, 196), (1024, 276), (1008, 276)], -.0022, .0022, 'gun_bright', .0006); g.on(rr(1002, 206, 1022, 258, 8), 45 * g.m, .0018, 'gun_steel', .0008); g.slab([(1020, 176), (1046, 174), (1046, 186), (1020, 188)], -.004, .004, 'gun_plate', .001)
    # tangent rear sight
    g.slab([(362, 316), (420, 308), (424, 330), (362, 336)], -.0085, .0085, 'gun_black', .0015); [g.slab([(364, 306), (374, 304), (376, 322), (364, 322)], z - .0018, z + .0018, 'gun_black', .0006) for z in (-.0055, .0055)]; [g.line((384 + i * 9, 315 - i), (384 + i * 9, 325 - i), .0085, 'gun_white', 2) for i in range(4)]
def pair(name, pid, first, real, grip, left, tilt, draw, more, rows=0): g = big(name, pid, real, grip, left, tilt); q = big(name, first, real, grip, left, tilt); g.off = (q.off[0], q.off[1] + rows * q.k); draw(g, more); made.append(g)
def make_assault_rifle(): pair('assault_rifle', 23, 23, .86, (178, 500), False, -3.5, ak, False)
def make_assault_rifle_ext(): pair('assault_rifle_ext', 405, 23, .86, (178, 500), False, -3.5, ak, True)

# ---------------------------------------------------------------- FN FAL, and the same with a night sight in place of the carrying handle.
def fal(g, night=False):
    b = lambda x: 378 - (x - 30) * .0305
    g.round((600, b(600)), (44, b(44)), [(0, 24), (.03, 24), (.035, 20), (.35, 20), (.36, 19), (1, 19)], 'gun_grey'); muzzle(g, (76, b(76)), (20, b(20)), 24, 'gun_plate', .45, .12); g.round((92, b(92)), (76, b(76)), [(0, 20), (.3, 23), (1, 23)], 'gun_plate')
    for i in range(3):
        for a in (.8, 2.3, 3.9, 5.5): x = 72 - i * 13; g.round((x, b(x) + 22.5 * math.cos(a)), (x - 8, b(x - 8) + 22.5 * math.cos(a)), [(0, 3), (1, 3)], 'gun_dark', 22.5 * g.m * math.sin(a), 8)
    # gas tube, gas block, foresight
    g.round((640, 326), (572, 328), [(0, 13), (.7, 13), (.74, 9), (1, 9)], 'gun_steel', n=24); g.slab([(584, 318), (604, 306), (612, 380), (590, 380)], -.011, .011, 'gun_plate', .0025); g.slab([(600, 294), (632, 288), (632, 404), (626, 428), (594, 428), (598, 390)], -.0165, .0165, 'gun_plate', .003); g.round((616, 392), (616, 428), [(0, 15), (.8, 15), (1, 11)], 'gun_plate', n=20)
    pipe(g, (604, 276), (652, 274), [(0, 18), (.1, 21), (.4, 22), (.45, 19), (.6, 19), (.65, 22), (.9, 22), (1, 18)], 14.5, 'gun_plate', 28); g.slab([(610, 288), (646, 288), (648, 304), (606, 304)], -.006, .006, 'gun_plate', .0012); g.slab([(624, 262), (630, 262), (632, 290), (622, 290)], -.0014, .0014, 'gun_steel', .0004); g.round((590, 340), (590, 340.5), [(0, 1), (1, 1)], 'gun_steel'); knob(g, 616, 330, .0165, [(.0014, 11), (.0024, 9), (.0024, 4), (.001, 4)], 'gun_steel'); [bolt(g, 614, y, .0166, 6) for y in (306, 376, 410)]; [g.on(rr(602, 346 + i * 7, 628, 349 + i * 7, 1), .0165, .0006, 'gun_dark', .0002) for i in range(3)]
    # wooden handguard with vents, and the steel channel under it
    loft(g, [((630, 298), (630, 380), .0205), ((650, 294), (650, 384), .0232), ((740, 294), (740, 384), .0238), ((840, 295), (840, 378), .0238), ((900, 296), (900, 374), .023), ((928, 304), (928, 364), .0195)], 'gun_wood_olive', 2.7, 40, 4, .003)
    g.slab([(630, 380), (890, 372), (888, 384), (780, 390), (672, 397), (630, 397)], -.0115, .0115, 'gun_blue', .002); g.slab([(650, 286), (772, 286), (1002, 292), (1002, 302), (650, 300)], -.0075, .0075, 'gun_black', .0015)
    for x in (712, 764, 808): g.on(rr(x, 308, x + 28, 318, 5), .0222, .0012, 'gun_dark', .0006)
    bolt(g, 652, 340, .0228, 8); bolt(g, 892, 336, .0231, 8); g.slab([(918, 300), (934, 300), (932, 372), (914, 374)], -.0215, .0215, 'gun_plate', .0025)
    # receiver: upper, lower, magazine well
    g.slab([(924, 300), (1000, 298), (1106, 302), (1122, 322), (1120, 384), (1108, 398), (940, 400), (926, 372)], -.0205, .0205, 'gun_plate', .0022); core = g.slab([(934, 306), (1100, 310), (1112, 326), (1108, 390), (940, 392)], -.0178, .0178, 'gun_dark', 0); g.slab([(890, 384), (922, 364), (946, 310), (962, 306), (984, 330), (1002, 380), (1006, 418), (890, 420)], -.0225, .0225, 'gun_plate', .0022)
    # port, chamber, the slot of the cocking handle on the left, and the bolt
    g.cut(lambda: [g.slab(rr(1022, 316, 1084, 344, 3), f * .003, f * .03, 'gun_dark', 0) for f in both], [core]); g.cut(lambda: (g.slab(rr(957, 319, 1080, 341, 8), .010, .04, 'gun_dark', 0), g.slab(rr(1025, 319, 1080, 341, 8), -.04, -.003, 'gun_dark', 0))); g.round((1020, 330), (1036, 330), [(0, 12), (1, 12), (1, 8), (.2, 8)], 'gun_steel', n=24)
    with g.piece('bolt'):
        [g.slab(rr(1027, 320.5, 1078, 339.5, 3), f * .0035, f * .0186, 'gun_steel', .0006) for f in both]; g.on(rr(1034, 324, 1058, 328, 1), .0185, .0004, 'gun_dark', 0)
        one(g, rr(962, 321.5, 976, 336.5, 5), .0218, .013, 'gun_steel', 1, .003); g.slab(rr(963, 323, 975, 335, 3), .0125, .0225, 'gun_steel', 0); g.slab(rr(966, 325, 1032, 333, 2), .0105, .0145, 'gun_steel', .0004)
    g.slab([(1000, 346), (1112, 346), (1110, 402), (1094, 410), (1004, 414)], -.0212, .0212, 'gun_black', .0022); g.slab([(1106, 306), (1128, 318), (1132, 388), (1110, 398)], -.0175, .0175, 'gun_plate', .003)
    knob(g, 1074, 372, .0212, [(.0014, 11), (.0028, 9), (.003, 4)], 'gun_steel'); one(g, [(1078, 366), (1050, 374), (1048, 381), (1074, 380)], .0236, .0016, 'gun_steel', 1, .0006); [g.text(t, (1096, y), 7, .0212, c) for t, y, c in (('S', 358, 'gun_white'), ('R', 372, 'gun_lamp'), ('A', 386, 'gun_lamp'))]; g.text('FN FAL 7.62', (1012, 362), 8, .0212, 'gun_grey'); [pin(g, a, y, .0213, 5) for a, y in ((1014, 398), (1048, 390), (1100, 396), (1014, 376))]; [pin(g, a, y, .0226, 5) for a, y in ((902, 404), (994, 404), (950, 372))]; knob(g, 1116, 312, .0165, [(.0012, 7), (.002, 5)], 'gun_steel', n=14); g.on([(926, 392), (996, 392), (996, 402), (912, 404)], .0225, .001, 'gun_black', .0005)
    # rear sight
    g.slab([(1060, 294), (1102, 294), (1108, 306), (1056, 306)], -.009, .009, 'gun_black', .0015)
    # magazine, its well and its catch
    g.cut(lambda: g.slab([(896, 386), (1006, 372), (1006, 430), (896, 430)], -.0143, .0143, 'gun_dark', 0)); g.slab([(895, 386), (1007, 372), (1007, 375), (895, 389)], -.015, .015, 'gun_dark', 0); g.slab([(1007.5, 404), (1014, 404), (1014, 440), (1008.5, 448)], -.007, .007, 'gun_steel', .001)
    with g.piece('magazine'):
        box = loft(g, [((899, 394), (1003, 384), .0135), ((898, 420), (1004, 420), .0135), ((897, 480), (1004, 484), .0135), ((898, 556), (1006, 570), .0135)], 'gun_black', 7, 36); g.slab([(894, 550), (930, 556), (1010, 566), (1010, 578), (968, 577), (930, 568), (896, 562)], -.0152, .0152, 'gun_plate', .0012); g.on([(944, 424), (954, 424), (954, 556), (944, 555)], .0132, .0016, 'gun_plate', .0007); g.on([(964, 424), (982, 424), (984, 560), (966, 558)], .0132, .0022, 'gun_plate', .0009); g.on([(906, 430), (934, 430), (934, 540), (906, 536)], .0132, .001, 'gun_black', .0006); [knob(g, 934, 440 + i * 20, .0136, [(.0006, 3.2)], 'gun_dark', n=10) for i in range(6)]
        head(g, box, (899, 394), (1003, 384), (0, 1), 13.5, 11.8, 70, 7)
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(0, 130), grab=(952, 520)), work=dict(piece='bolt', way=(40, 0), grab=(969, 329, 33), springs=True, stays=True, chambers=True, name='charging handle'), trigger=dict(pivot=(1023, 412), turn=12), round=True, port=(1044, 330, -20))
    # trigger, guard, grip
    strip(g, [(1010, 408), (1008, 448), (1018, 466), (1036, 468)], 6, .006, 'gun_black', .0008)
    with g.piece('trigger'): g.slab(curve([(1016, 398), (1030, 398), (1028, 424), (1022, 436), (1024, 452), (1017, 452), (1014, 434), (1018, 420)], 3), -.003, .003, 'gun_steel', .0007)
    hold = loft(g, [((1030, 398), (1088, 398), .013), ((1026, 440), (1088, 436), .0148), ((1026, 486), (1096, 478), .0155), ((1034, 524), (1100, 512), .015), ((1050, 540), (1086, 536), .0125)], 'gun_plastic', 2.8, 32, 4, .003); checker(g, (1040, 440), (1076, 438), (1086, 510), (1042, 516), .0142, 5, 10, 'gun_grip', 4, .001, hold); bolt(g, 1062, 422, .0136, 6); g.slab([(1024, 396), (1096, 396), (1090, 414), (1028, 414)], -.0155, .0155, 'gun_black', .002)
    # stock
    loft(g, [((1120, 330), (1120, 388), .0155), ((1140, 326), (1140, 402), .0185), ((1180, 326), (1180, 426), .0205), ((1220, 324), (1220, 456), .021), ((1246, 326), (1246, 460), .0205)], 'gun_wood_olive', 2.7, 40, 4, .003); g.slab([(1240, 326), (1256, 332), (1260, 340), (1260, 448), (1250, 458), (1240, 460)], -.0208, .0208, 'gun_rubber', .003); [g.slab([(1243, y), (1261, y), (1261, y + 5), (1243, y + 5)], -.0202, .0202, 'gun_dark', .0005) for y in range(346, 446, 14)]
    g.slab([(1112, 392), (1136, 400), (1200, 440), (1232, 462), (1210, 464), (1170, 440), (1112, 404)], -.006, .006, 'gun_black', .0015); g.slab([(1212, 318), (1232, 318), (1234, 328), (1210, 328)], -.006, .006, 'gun_black', .0012); bolt(g, 1150, 352, .0186, 7); bolt(g, 1226, 366, .0208, 6); bolt(g, 1226, 430, .0195, 6); strip(g, [(1176, 432), (1180, 448), (1198, 458), (1206, 448)], 4, .003, 'gun_steel', .0006)
    if not night:
        # folding carrying handle: steel arm and wooden roll
        g.tube([(925, 306), (925, 252), (930, 238), (944, 236), (996, 238)], 7, 'gun_steel', n=16); g.round((938, 236), (998, 238), [(0, 9), (.04, 13), (.12, 14), (.88, 14), (.96, 13), (1, 9)], 'gun_wood_olive', n=28); [g.round((x, 236), (x + 4, 236), [(0, 14.8), (1, 14.8)], 'gun_wood_dark', n=28) for x in (952, 966, 980)]; g.round((996, 238), (1001, 238), [(0, 8), (1, 6)], 'gun_steel', n=16); g.slab([(912, 288), (940, 288), (944, 312), (908, 312)], -.0105, .0105, 'gun_plate', .0018); bolt(g, 926, 300, .0106, 7)
        g.slab([(1076, 280), (1088, 280), (1092, 298), (1072, 298)], -.0055, .0055, 'gun_black', .001)
    else:
        s = 7.5; g.slab([(728, 276), (742, 252), (760, 248), (900, 248), (918, 262), (930, 292), (928, 300), (740, 294)], -.0165, .0165, 'gun_plate', .0035); g.round((748, 268), (722, 270), [(0, 16), (.5, 16), (.6, 18), (1, 17), (1, 13), (.6, 13)], 'gun_black', n=28); g.round((740, 269), (725, 270), [(0, 13), (.7, 13), (1, 9)], 'gun_lamp', n=24)
        g.round((906, 270), (934, 272), [(0, 14), (.5, 14), (.6, 17), (1, 16), (1, 12), (.6, 12)], 'gun_black', n=28); g.round((920, 271), (929, 271.5), [(0, 11), (1, 9)], 'gun_glass', n=20); g.slab([(896, 236), (904, 234), (908, 254), (894, 254)], -.0025, .0025, 'gun_plate', .0006); g.slab([(750, 242), (756, 242), (760, 254), (746, 254)], -.002, .002, 'gun_plate', .0005)
        g.on([(752, 258), (886, 258), (900, 274), (748, 274)], .0165, .0012, 'gun_black', .0006); [g.on(rr(762 + i * 11, 261, 767 + i * 11, 271, 2), .0177, .0007, 'gun_dark', .0002) for i in range(6)]; knob(g, 852, 266, .0177, [(.0012, 9), (.004, 8), (.0046, 6)], 'gun_steel', n=20); g.disc(876, 266, 4, .0177, .001, 'gun_glow', 12); g.round((820, 252), (820, 240), [(0, 13), (.7, 13), (1, 10)], 'gun_black', n=20)
        for x in (764, 838): g.slab([(x - 6, 282), (x + 18, 282), (x + 34, 312), (x + 14, 312)], -.0195, .0195, 'gun_plate', .002); bolt(g, x + 14, 298, .0196, 6)
        g.slab([(34, 324), (49, 324), (51, 362), (34, 364)], -.0018, .0018, 'gun_plate', .0006); g.slab([(28, 346), (62, 346), (66, 362), (26, 362)], -.006, .006, 'gun_plate', .0012)
def make_fn_fal(): pair('fn_fal', 351, 351, 1.06, (1060, 446), True, -1.7, fal, False)
def make_fn_fal_night(): pair('fn_fal_night', 403, 351, 1.06, (1060, 446), True, -1.7, fal, True, 2)

# ---------------------------------------------------------------- XL70E3: the British bullpup in lilac-grey steel with its optical sight.
def make_xl70e3():
    g = big('xl70e3', 353, .84, (414, 475), False, .8)
    g.slab([(46, 290), (212, 290), (212, 382), (112, 384), (98, 402), (66, 456), (22, 454), (22, 402), (32, 346), (42, 326)], -.0185, .0185, 'gun_drum', .005, [rr(60, 326, 200, 350, 6)]); g.slab([(56, 306), (206, 306), (206, 370), (70, 372)], -.0158, .0158, 'gun_dark', 0); g.slab([(68, 333), (196, 333), (196, 343), (68, 343)], -.0172, .0172, 'gun_drum', .0008)
    g.slab([(16, 410), (28, 344), (40, 306), (48, 306), (38, 350), (34, 456), (18, 450)], -.0192, .0192, 'gun_rubber', .003); [g.slab([(16 + i * .6 + (0 if i > 5 else 0), 438 - i * 14), (36, 438 - i * 14), (36, 443 - i * 14), (15 + i * .6, 443 - i * 14)], -.0198, .0198, 'gun_dark', .0004) for i in range(5)]; g.slab([(54, 280), (88, 280), (92, 294), (50, 294)], -.0095, .0095, 'gun_black', .0015); g.slab([(66, 384), (112, 384), (92, 410), (66, 452), (48, 450), (54, 400)], -.0195, .0195, 'gun_blue', .004); bolt(g, 72, 410, .0196, 7)
    main = [(204, 292), (500, 290), (518, 316), (512, 402), (299, 406), (297, 440), (172, 440), (168, 398), (206, 390)]; g.slab(main, -.0225, .0225, 'gun_drum', .0018, [rr(306, 336, 486, 350, 6)]); g.slab([(212, 300), (496, 300), (500, 396), (212, 398)], -.0198, .0198, 'gun_dark', 0)
    with g.piece('bolt'): [one(g, rr(420, 324, 444, 362, 5), .0198, .0135, 'gun_steel', f, .003) for f in both]; [one(g, rr(425 + i * 6, 328, 427 + i * 6, 358, 1), .0333, .0006, 'gun_dark', f, 0) for i in range(3) for f in both]
    g.on([(214, 308), (296, 306), (300, 396), (216, 398)], .0225, .0014, 'gun_drum', .001); g.on([(308, 356), (500, 356), (498, 396), (308, 398)], .0225, .0009, 'gun_drum', .0008); g.on([(176, 408), (278, 408), (278, 434), (178, 434)], .0225, .0011, 'gun_drum', .0008); g.line((214, 304), (510, 303), .0225, wide=3); g.line((52, 308), (206, 308), .0185, wide=3)
    # ejection port with its bolt, far side; near side has the cover plate
    g.cut(lambda: g.slab(rr(230, 324, 284, 358, 4), -.05, -.005, 'gun_dark', 0)); one(g, rr(222, 316, 292, 366, 5), .0238, .0012, 'gun_plate', -1, .0004, [rr(230, 324, 284, 358, 4)]); g.round((286, 341), (277, 341), [(0, 12), (1, 12), (1, 7), (.2, 7)], 'gun_steel', -.006, 24)
    with g.piece('bolt'): g.slab(rr(230.5, 324.5, 283.5, 357.5, 3), -.0152, -.0055, 'gun_steel', .0006); g.slab(rr(256, 328, 280, 334, 2), -.0156, -.015, 'gun_dark', 0); g.slab(rr(234, 346, 262, 350, 2), -.0155, -.015, 'gun_dark', 0)
    one(g, rr(224, 320, 288, 352, 4), .0238, .001, 'gun_drum', 1, .0006); [one(g, rr(232 + i * 12, 326, 237 + i * 12, 346, 2), .0247, .0006, 'gun_dark', 1, .0002) for i in range(5)]
    [bolt(g, a, b, .0238, 7) for a, b in ((228, 384), (288, 384), (228, 368))]; [bolt(g, a, b, .0226, 7) for a, b in ((320, 320), (492, 324))]; pin(g, 330, 376, .0234, 8); pin(g, 440, 376, .0234, 8); knob(g, 372, 377, .0233, [(.0014, 13), (.003, 11), (.0034, 5)], 'gun_steel'); one(g, [(368, 370), (404, 368), (408, 374), (376, 386)], .026, .0016, 'gun_dark', 1, .0006); g.text('XL70E3', (184, 429), 17, .0236, 'gun_rubber'); g.text('5.56mm', (452, 390), 10, .0234, 'gun_rubber'); [bolt(g, a, 372, .0186, 7) for a in (90, 190)]
    g.slab([(288, 405), (318, 412), (328, 430), (326, 458), (302, 468), (288, 456)], -.0135, .0135, 'gun_blue', .003); knob(g, 306, 440, .0135, [(.0014, 14), (.003, 12), (.0034, 6)], 'gun_steel'); g.slab([(289, 398), (512, 396), (520, 410), (478, 424), (318, 420)], -.0165, .0165, 'gun_black', .0025)
    # magazine and its well
    g.cut(lambda: g.slab([(180, 402), (210, 394), (286, 386), (286, 450), (177, 450)], -.0135, .0135, 'gun_dark', 0)); g.slab([(179, 402), (210, 394), (287, 386), (287, 389), (210, 397), (179, 405)], -.0142, .0142, 'gun_dark', 0)
    with g.piece('magazine'):
        box = loft(g, [((183, 411), (283, 398), .0125), ((181, 444), (283, 444), .0125), ((178, 500), (290, 504), .0125), ((164, 566), (276, 570), .0125)], 'iron_brown', 7, 36); [g.on([(a, 452), (a + w, 452), (a + w - 16, 556), (a - 16, 556)], .0123, .0018, mt, .0008) for a, w, mt in ((196, 10, 'gun_dark'), (218, 14, 'gun_dark'), (242, 10, 'gun_grey'), (266, 16, 'iron_brown'))]; g.slab([(158, 556), (276, 558), (276, 572), (222, 574), (216, 586), (186, 586), (182, 578), (158, 576)], -.0148, .0148, 'gun_black', .0014)
        head(g, box, (283, 398), (183, 411), (-3, 48), 12.5, 9.6, 57, 7)
    # grip, trigger and round guard
    hold = loft(g, [((402, 408), (464, 410), .0135), ((394, 470), (462, 484), .015), ((374, 530), (450, 544), .0155), ((348, 588), (428, 604), .0155), ((336, 604), (420, 624), .015)], 'gun_grey', 2.9, 32, 4, .003); g.slab([(330, 596), (346, 598), (418, 612), (416, 638), (388, 636), (332, 612)], -.0168, .0168, 'gun_plate', .0025); checker(g, (408, 480), (446, 488), (408, 590), (362, 582), .0144, 5, 10, 'gun_grip', 5, .0012, hold); bolt(g, 430, 440, .014, 7); [strip(g, [(458 - i * 9, 496 + i * 28), (452 - i * 9, 512 + i * 28)], 9, .0095, 'gun_black', .0015, 1) for i in range(4)]
    ring = curve([(462, 416), (500, 418), (536, 440), (544, 470), (534, 508), (506, 524), (456, 516), (452, 470)], 4); inner = curve([(474, 428), (494, 432), (506, 450), (508, 476), (498, 498), (468, 502), (464, 470)], 4); g.slab(ring, -.0075, .0075, 'gun_blue', .002, [inner])
    with g.piece('trigger'): g.slab(curve([(476, 406), (492, 406), (490, 444), (482, 464), (488, 490), (478, 490), (470, 462), (478, 442)], 3), -.0038, .0038, 'gun_steel', .0009); g.on(curve([(516, 440), (534, 452), (538, 474), (526, 502), (514, 508), (520, 476)], 3), .0074, .0012, 'gun_plate', .0006)
    # handguard: turned, ribbed, with a flared collar
    g.round((506, 374), (706, 378), [(0, 50), (.03, 55), (.17, 55), (.19, 50), (.23, 50), (.25, 55), (.38, 55), (.4, 50), (.44, 50), (.46, 55), (.58, 55), (.6, 50), (.64, 50), (.66, 55), (.96, 54), (1, 50)], 'gun_blue', flat=.72, n=44); g.round((698, 380), (768, 382), [(0, 48), (.05, 53), (.3, 53), (.35, 47), (.5, 47), (.55, 53), (.85, 51), (1, 40)], 'gun_drum', flat=.8, n=40); g.slab([(520, 410), (764, 412), (766, 428), (700, 434), (524, 430)], -.0125, .0125, 'gun_black', .003); [g.on(rr(642 + i * 17, 352, 651 + i * 17, 394, 4), .0235, .0018, 'gun_dark', .0005) for i in range(3)]
    g.slab([(696, 424), (712, 424), (710, 440), (700, 440)], -.004, .004, 'gun_black', .001)
    # gas tube and foresight
    g.round((500, 304), (716, 306), [(0, 13), (.2, 13), (.22, 10), (.7, 10), (.72, 13), (1, 13), ], 'gun_black', n=22); [g.slab([(x, 300), (x + 24, 300), (x + 28, 334), (x - 4, 334)], -.007, .007, 'gun_black', .0015) for x in (546, 640, 690)]; g.slab([(666, 282), (676, 270), (722, 270), (730, 284), (758, 288), (762, 300), (716, 304), (670, 302)], -.0085, .0085, 'gun_blue', .0018); g.slab([(700, 252 + 14), (708, 266), (712, 284), (696, 284)], -.0016, .0016, 'gun_plate', .0005); bolt(g, 700, 292, .0086, 6)
    # barrel and flash hider
    b = lambda x: 378 + (x - 760) * .026
    g.round((756, b(756)), (972, b(972)), [(0, 34), (.06, 34), (.08, 28), (.94, 27), (.96, 30), (1, 30)], 'gun_plate'); g.round((962, b(962)), (1106, b(1106)), [(0, 26), (.03, 32), (.95, 32), (1, 28)], 'gun_grey'); g.round((1096, b(1096)), (1186, b(1186)), [(0, 34), (.1, 37), (.8, 37), (.9, 33), (1, 30)], 'gun_black'); muzzle(g, (1168, b(1168)), (1258, b(1258)), 42, 'gun_steel', .5, .16); g.round((1190, b(1190)), (1202, b(1202)), [(0, 44), (1, 44)], 'gun_blue')
    [g.round((1112, b(1112) + 36 * math.cos(a)), (1160, b(1160) + 36 * math.cos(a)), [(0, 2), (.1, 6), (.9, 6), (1, 2)], 'gun_dark', 36 * g.m * math.sin(a), 8) for a in [i * math.tau / 8 + .4 for i in range(8)]]; g.slab([(1212, 424), (1226, 424), (1224, 440), (1216, 440)], -.004, .004, 'gun_black', .001); [g.round((x, b(x)), (x + 5, b(x)), [(0, 30.5), (1, 30.5)], 'gun_dark') for x in (800, 940)]
    # optical sight on its pedestal
    g.slab([(338, 280), (500, 280), (502, 300), (336, 300)], -.0125, .0125, 'gun_drum', .002); g.slab([(382, 232), (478, 232), (494, 284), (366, 284)], -.0105, .0105, 'gun_grey', .0035); g.on([(392, 244), (462, 244), (474, 274), (382, 274)], .0105, .0009, 'gun_plate', .0006); knob(g, 428, 260, .0112, [(.0016, 14), (.0062, 13), (.007, 10), (.007, 4), (.005, 4)], 'gun_steel'); [bolt(g, a, 290, .0126, 6) for a in (352, 488)]; [g.slab([(344 + i * 14, 276), (351 + i * 14, 276), (351 + i * 14, 284), (344 + i * 14, 284)], -.0118, .0118, 'gun_black', .0005) for i in range(2)]
    g.round((512, 205), (318, 205), [(0, 32), (.08, 32), (.1, 29), (.5, 29), (.55, 33), (.72, 40), (.94, 41), (.98, 38), (1, 34), (1, 25), (.94, 25)], 'gun_grey', n=36); g.round((330, 205), (322, 205), [(0, 25), (1, 24)], 'gun_glass', n=24); g.round((490, 206), (562, 208), [(0, 34), (.1, 41), (.85, 43), (1, 41), (1, 34), (.35, 32)], 'gun_black', n=36); g.round((500, 207), (524, 207), [(0, 33), (.7, 33), (1, 24)], 'gun_glass', n=28)
    g.round((453, 182), (453, 158), [(0, 24), (.45, 24), (.5, 20), (.9, 20), (1, 17)], 'gun_black', n=24); g.round((453, 160), (453, 157), [(0, 10), (1, 10)], 'gun_steel', n=16); knob(g, 453, 206, 28 * g.m, [(.001, 17), (.005, 15), (.0058, 12), (.0058, 5), (.0044, 5)], 'gun_plate'); g.slab([(352, 160), (366, 158), (370, 176), (350, 176)], -.004, .004, 'gun_black', .001); [g.round((x, 205), (x + 5, 205), [(0, 42), (1, 42)], 'gun_dark', n=36) for x in (338, 350)]; g.slab([(400, 224), (480, 224), (480, 240), (396, 240)], -.0125, .0125, 'gun_plate', .002)
    g.handling = dict(feed=dict(kind='magazine', piece='magazine', way=(-8, 162), grab=(226, 530)), work=dict(piece='bolt', way=(-92, 0), grab=(432, 343, -34), springs=True, stays=True, chambers=True, name='charging handle'), trigger=dict(pivot=(484, 420), turn=12), round=True, port=(257, 341, -24)); made.append(g)

for n in ('smg_10mm', 'grease_gun', 'p90c', 'assault_rifle', 'assault_rifle_ext', 'fn_fal', 'fn_fal_night', 'xl70e3'):
    if not os.environ.get('ONLY') or n in os.environ['ONLY'].split(','): globals()['make_' + n]()
