# The heavy weapons: two machine guns, four gatlings and the rocket launcher.
def smooth3(pts, steps):
    out = []; n = len(pts)
    for i in range(n - 1):
        b, c = pts[i], pts[i + 1]; a = pts[i - 1] if i else b; d = pts[i + 2] if i + 2 < n else c
        for k in range(steps): u = k / steps; out.append(tuple(.5 * (2 * b[j] + (c[j] - a[j]) * u + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * u * u + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * u ** 3) for j in range(3)))
    return out + [tuple(pts[-1])]
def sweep(g, pts, r, mat, n=12, steps=6):
    """A bent bar or hose through (x, y, z) points; r is a radius in page units or a function of how far along (0-1)."""
    pts = [tuple(p) if len(p) == 3 else (*p, 0) for p in pts]; pts = smooth3(pts, steps) if steps > 1 else pts; v = [g.at(*p) for p in pts]; bm = bmesh.new(); loops = []; up = None
    for i, p in enumerate(v):
        d = (v[min(i + 1, len(v) - 1)] - v[max(i - 1, 0)]).normalized()
        if up is None: up = d.orthogonal().normalized()
        up = (up - d * up.dot(d)).normalized(); side = d.cross(up); q = (r(i / (len(v) - 1)) if callable(r) else r) * g.m
        loops.append([bm.verts.new(p + (up * math.cos(a * math.tau / n) + side * math.sin(a * math.tau / n)) * q) for a in range(n)])
    for p, q in zip(loops, loops[1:]): [bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i])) for i in range(n)]
    bm.faces.new(loops[0]); bm.faces.new(loops[-1]); o = g.add(bm, mat); m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .7; return o
def loft(g, secs, mat, p=2.6, end=0, n=28, z=0):
    """A rounded body through sections (x1, y1, x2, y2, half thickness in metres); p 2 is an ellipse, 5 nearly a box; end rounds the two ends off by that many page units."""
    if end:
        def out(a, b):
            m = lambda s: ((s[0] + s[2]) / 2, (s[1] + s[3]) / 2); (ax, ay), (bx, by) = m(a), m(b); L = math.hypot(ax - bx, ay - by); ux, uy = (ax - bx) / L, (ay - by) / L; h = math.hypot(a[2] - a[0], a[3] - a[1]) / 2; r = []
            for t in (.35, .7, .92, 1): k = 1 - (1 - math.sqrt(1 - t * t * .97)) * end / h; kz = 1 - (1 - math.sqrt(1 - t * t * .97)) * min(.9, end * g.m / a[4]); x, y = ax + ux * end * t, ay + uy * end * t; r.append((x + (a[0] - ax) * k, y + (a[1] - ay) * k, x + (a[2] - ax) * k, y + (a[3] - ay) * k, a[4] * kz))
            return r
        secs = out(secs[0], secs[1])[::-1] + list(secs) + out(secs[-1], secs[-2])
    bm = bmesh.new(); loops = []; sg = lambda t: math.copysign(abs(t) ** (2 / p), t)
    for x1, y1, x2, y2, hz in secs:
        cx, cy, ux, uy = (x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) / 2, (y2 - y1) / 2
        loops.append([bm.verts.new(g.at(cx + ux * sg(math.cos(i * math.tau / n)), cy + uy * sg(math.cos(i * math.tau / n)), z + hz * sg(math.sin(i * math.tau / n)))) for i in range(n)])
    for a, b in zip(loops, loops[1:]): [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for i in range(n)]
    bm.faces.new(loops[0]); bm.faces.new(loops[-1]); o = g.add(bm, mat); m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .75; return o
def shell(g, ay, R, edge, x0, x1, mat, nx=16, nq=14, lift=0, thick=5, skew=0):
    """A curved cover over the top of something round about the line y = ay; R(x) its radius, edge(x) the page y its sides come down to."""
    bm = bmesh.new(); faces = []; at = lambda x, q, r: g.at(x, ay - r * math.cos(q), r * math.sin(q) * g.m)
    def grid(d):
        rows = []
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx; r = R(x); m = math.acos(max(-.6, min(.995, (ay - edge(x)) / r))); rows.append([bm.verts.new(at(x + k, q, R(x + k) + d)) for q in [m * (2 * j / nq - 1) for j in range(nq + 1)] for k in [skew * (math.cos(q) - math.cos(m))]])
        return rows
    a, b = grid(lift), grid(lift - thick)
    for i in range(nx):
        for j in range(nq): bm.faces.new((a[i][j], a[i + 1][j], a[i + 1][j + 1], a[i][j + 1])); bm.faces.new((b[i][j], b[i][j + 1], b[i + 1][j + 1], b[i + 1][j]))
        for j in (0, nq): bm.faces.new((a[i][j], b[i][j], b[i + 1][j], a[i + 1][j]))
    for i in (0, nx): [bm.faces.new((a[i][j], a[i][j + 1], b[i][j + 1], b[i][j])) for j in range(nq)]
    return g.add(bm, mat, .0014)
def hollow(g, a, b, rings, mat, n=38):
    """A turned ring with nothing across its opening: the last of the rings joins the first."""
    A, B = g.at(*a), g.at(*b); d = (B - A).normalized(); side = Vector((0, 1, 0)); up = d.cross(side).normalized(); bm = bmesh.new(); loops = [[bm.verts.new(A.lerp(B, t) + (up * math.cos(i * math.tau / n) + side * math.sin(i * math.tau / n)) * r * g.m) for i in range(n)] for t, r in rings]
    for x, y in zip(loops, loops[1:] + loops[:1]): [bm.faces.new((x[i], x[(i + 1) % n], y[(i + 1) % n], y[i])) for i in range(n)]
    o = g.add(bm, mat); m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .7; return o
def patch(g, ay, R, x0, x1, d0, d1, up, mat, bevel=.0008, nx=4, ny=8, deep=3):
    """A plate wrapped on both sides of something round about the line y = ay(x), d0..d1 page units above (-) or below that line."""
    for s in (1, -1):
        bm = bmesh.new(); rows = []
        for lift in (up, -deep):
            for i in range(nx + 1):
                x = x0 + (x1 - x0) * i / nx; row = []
                for j in range(ny + 1): d = d0 + (d1 - d0) * j / ny; q = math.asin(max(-.99, min(.99, d / R(x)))); r = R(x) + lift; row.append(bm.verts.new(g.at(x, ay(x) + r * math.sin(q), s * r * math.cos(q) * g.m)))
                rows.append(row)
        a, b = rows[:nx + 1], rows[nx + 1:]
        for i in range(nx):
            for j in range(ny): bm.faces.new((a[i][j], a[i + 1][j], a[i + 1][j + 1], a[i][j + 1])); bm.faces.new((b[i][j], b[i][j + 1], b[i + 1][j + 1], b[i + 1][j]))
            for j in (0, ny): bm.faces.new((a[i][j], b[i][j], b[i + 1][j], a[i + 1][j]))
        for i in (0, nx): [bm.faces.new((a[i][j], a[i][j + 1], b[i][j + 1], b[i][j])) for j in range(ny)]
        g.add(bm, mat, bevel)
def cyl(g, a, b, r, mat, z=0, n=24, bevel=.0008): return g.round(a, b, [(0, r), (1, r)], mat, z, n, 1, bevel)
def bored(g, a, b, rings, hole, mat, deep=.1, z=0, n=28, bevel=.0008):
    """A barrel with an open end at b."""
    g.round(a, b, [*rings, (1, hole), (1 - deep, hole)], mat, z, n, 1, bevel); d = 1 - deep; p = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t); g.round(p(d - .01), p(d + .004), [(0, hole * .98), (1, hole * .98)], 'gun_dark', z, n)
def ringed(g, x, y, R, count, r, long, mat, start=0, n=14, bevel=0):
    """Bolts in a circle round a level axis."""
    for i in range(count): a = start + i * math.tau / count; g.round((x, y - R * math.cos(a)), (x + long, y - R * math.cos(a)), [(0, r), (1, r)], mat, R * math.sin(a) * g.m, n, 1, bevel)
def box(x0, y0, x1, y1, s=0): return [(x0, y0), (x1, y0 + s), (x1, y1 + s), (x0, y1)]
def hexa(g, x, y, r, z, high, mat='gun_steel'): g.disc(x, y, r * 1.35, z, high * .35, mat, 20); g.disc(x, y, r, z, high, mat, 6)

# Light Support Weapon: a bullpup with a very heavy barrel, a sand-coloured fore housing, two grips and a curved magazine.
SAND = 'gun_wood_gold'
def lsw():
    g = Gun('light_support_weapon', 355, .98, (471, 214), True, 4.6); B = lambda x, d=0: (x, 113.5 + (x - 50) * .077 + d)
    bored(g, B(98), B(10), [(0, 15), (.04, 18), (.1, 20)] + [q for i in range(5) for q in ((.13 + i * .095, 20), (.145 + i * .095, 22.5), (.19 + i * .095, 22.5), (.205 + i * .095, 20))] + [(.64, 21), (.66, 19), (.7, 19), (.72, 23), (.96, 23), (1, 21.5)], 14, 'gun_plate', .3, n=36)
    for i in range(8): a = i * math.tau / 8 + .39; x = 21; g.round((x, B(x)[1] - 22.6 * math.cos(a)), (x + 8, B(x + 8)[1] - 22.6 * math.cos(a)), [(0, 2.6), (1, 2.6)], 'gun_dark', 22.6 * math.sin(a) * g.m, 10)
    g.round(B(96), B(400), [(0, 13), (.215, 13), (.22, 15.5), (.25, 15.5), (.255, 13), (.86, 12), (.87, 15), (1, 15)], 'gun_steel', n=36, bevel=.0006)
    [g.round(B(x), B(x + 3), [(0, 13.8), (1, 13.8)], 'gun_plate', n=28) for x in (104, 110)]
    S = lambda x, d=0: (x, 160.5 + (x - 290) * .02 + d)
    g.slab([S(222, -9), S(372, -10), S(372, 9), S(222, 8)], -.0095, .0095, 'gun_steel', .0016); g.slab([S(226, -13), S(366, -14), S(366, -9), S(226, -8)], -.006, .006, 'gun_plate', .0008)
    for i in range(11): x = 243 + i * 10; g.disc(x, S(x)[1], 3.6, .0095, .0003, 'gun_dark', 14)
    g.slab([S(348, -14), S(378, -14), S(378, 13), S(348, 11)], -.0135, .0135, 'gun_grey', .002); g.screw(362, 160, .0135, 4)
    # bipod: the hinge and two legs that spread
    g.slab(curve([(214, 156), (226, 149), (238, 153), (240, 172), (230, 180), (216, 174)], 4), -.016, .016, 'gun_plate', .002); cyl(g, (228, 165), (228, 165.01), .1, 'gun_steel'); g.disc(228, 165, 7, .016, .004, 'gun_steel'); g.disc(228, 165, 3, .02, .0008, 'gun_dark', 6)
    for a, b, z, foot in (((221, 170), (176, 272), 1, 32), ((231, 172), (235, 297), -1, 32)):
        PT = lambda t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z * (.012 + .085 * t)); sweep(g, [PT(-.03), PT(.55)], 7, 'gun_black', 16, 1); sweep(g, [PT(.5), PT(1)], 5.4, 'gun_plate', 14, 1); sweep(g, [PT(.5), PT(.57)], 8.4, 'gun_plate', 18, 1); sweep(g, [PT(.03), PT(.1)], 8.6, 'gun_plate', 18, 1)
        x, y, zz = PT(1); g.ball((x, y), 6, 'gun_black', zz); g.round((x, y + 1), (x + .6, y + 8), [(0, 9), (.35, 17), (1, 17)], 'gun_black', zz, 24, .75, .0008); xx, yy, zq = PT(.62); g.ball((xx - 6, yy), 2.6, 'gun_steel', zq)
    # the sand-coloured housing
    H = [(364, 119, 361, 190), (372, 117.5, 370, 191), (384, 119, 383, 187), (420, 122, 419, 188), (446, 125, 446, 190), (462, 133, 461, 191)]; loft(g, [(*s, z) for s, z in zip(H, (.031, .034, .0335, .0335, .033, .028))], SAND, 4, 3, 36); hz = lambda y, x: .0335 * (1 - min(.99, abs(y - 154 - (x - 400) * .04) / 35.5) ** 4) ** .25
    g.round(B(357), B(378), [(0, 16), (.1, 19), (1, 19)], SAND, n=32, bevel=.0012); g.slab([(356, 150), (366, 149), (366, 189), (359, 188), (355, 180)], -.022, .022, SAND, .003)
    for x0, y0, k in ((404, 134, 5), (412, 149, 4), (404, 179, 5)):
        for i in range(k): x = x0 + i * 9; y = y0 + i * .6; z = hz(y, x); g.on([(x - 3, y - 2.4), (x + 3, y - 2.2), (x + 3, y + 2.6), (x - 3, y + 2.4)], z, .0003, 'gun_dark', 0)
    g.on(curve([(398, 160), (440, 163), (445, 168), (440, 173), (398, 170), (394, 165)], 3), .0325, .0024, SAND, .001); g.line((388, 124), (387, 184), .0325, 'gun_dark', 1.6, .0006)
    [g.screw(x, y, hz(y, x), 3.6) for x, y in ((378, 132), (376, 178), (453, 144), (452, 182))]
    # receiver
    g.slab([(456, 137), (598, 146), (598, 203), (540, 200), (456, 193)], -.0225, .0225, 'gun_black', .003); g.slab([(462, 133), (576, 141), (576, 149), (462, 142)], -.012, .012, 'gun_plate', .0012)
    for i in range(13): x = 466 + i * 8.4; g.slab([(x, 130.5 + i * .62), (x + 4.4, 130.8 + i * .62), (x + 4.4, 136 + i * .62), (x, 135.8 + i * .62)], -.0115, .0115, 'gun_black', .0006)
    g.on([(462, 150), (594, 158), (594, 163), (462, 155)], .0225, .0018, 'gun_plate', .0007); g.on([(462, 165), (594, 173), (594, 176), (462, 168)], .0225, .001, 'gun_grey', .0004); g.on([(510, 176), (586, 180), (586, 199), (510, 196)], .0225, .0016, 'gun_plate', .0007)
    g.slab([(500, 152), (548, 155), (548, 170), (500, 167)], .021, .0232, 'gun_dark', .0004); g.slab([(503, 154.5), (545, 157), (545, 167), (503, 165)], .021, .0238, 'gun_steel', .0006); g.slab([(550, 153), (560, 154), (557, 170), (550, 170)], .02, .0285, 'gun_black', .001)
    sweep(g, [(478, 159, .02), (478, 159, .036)], 4, 'gun_steel', 14, 1); g.ball((478, 159), 6, 'gun_black', .0375); g.disc(470, 182, 6, .0225, .002, 'gun_plate'); g.line((470, 182), (482, 185), .0243, 'gun_steel', 3.4, .0014); g.disc(496, 186, 4.4, .0225, .003, 'gun_steel', 18); g.disc(578, 189, 5, .024, .0016, 'gun_steel', 18)
    g.text('L86 A1', (522, 192), 6.5, .0242, 'gun_white', .0003, -3); [g.screw(x, y, .0225, 3.4) for x, y in ((462, 188), (592, 153), (588, 168), (466, 145))]
    for i in range(4): g.line((560 + i * 6, 181.5 + i * .3), (560 + i * 6, 196 + i * .3), .0241, wide=1.8)
    # butt plate and the folding wire rest over it
    g.slab([(594, 145), (603, 146), (605, 160), (603, 205), (580, 205), (580, 201), (594, 201)], -.0235, .0235, 'gun_grey', .002); g.slab([(601, 148), (606, 150), (605, 203), (601, 204)], -.021, .021, 'gun_rubber', .002)
    for i in range(6): g.slab([(605, 155 + i * 8), (607, 155 + i * 8), (607, 159 + i * 8), (605, 159 + i * 8)], -.019, .019, 'gun_rubber', .0006)
    for z in (-.015, .015): sweep(g, [(579, 148, z), (588, 128, z), (600, 113, z), (603, 118, z), (622, 124, z)], 2, 'gun_steel', 10, 4); sweep(g, [(602, 150, z), (610, 137, z), (619, 125, z)], 1.8, 'gun_steel', 10, 3); g.ball((579, 147), 4, 'gun_plate', z)
    cyl(g, (622, 118), (622, 129), 5, 'gun_black', 0); sweep(g, [(622, 124, -.02), (622, 124, .02)], 4.6, 'gun_rubber', 16, 1); sweep(g, [(600, 113, -.015), (600, 113, .015)], 2, 'gun_steel', 10, 1)
    # telescopic sight
    T = lambda x, d=0: (x, 107 + (x - 485) * .075 + d); g.round(T(476), T(564), [(0, 14), (.03, 15.5), (.2, 15.5), (.27, 12), (.36, 12), (.37, 14), (.6, 14), (.61, 11.5), (.7, 11.5), (.76, 14.5), (.96, 14.5), (1, 13)], 'gun_plate', n=36, bevel=.0008)
    g.round(T(475), T(478), [(0, 12.8), (1, 12.8)], 'gun_glass', n=30); g.round(T(562), T(565.5), [(0, 11.5), (1, 11.5)], 'gun_glass', n=30); [g.round(T(x), T(x + 2.4), [(0, 15.2), (1, 15.2)], 'gun_black', n=30) for x in (548, 552, 556, 482, 486)]
    cyl(g, T(521, -12), T(520.5, -22), 7, 'gun_black'); [g.round(T(521, -14.5 - i * 2.2), T(521, -15.5 - i * 2.2), [(0, 7.6), (1, 7.6)], 'gun_steel', n=18) for i in range(3)]; sweep(g, [(521, T(521)[1], .012), (521, T(521)[1], .032)], 6.5, 'gun_black', 20, 1); sweep(g, [(521, T(521)[1], .03), (521, T(521)[1], .0335)], 5, 'gun_steel', 20, 1)
    for x in (502, 534): g.round(T(x), T(x + 9), [(0, 15), (1, 15)], 'gun_black', n=28, bevel=.0008); g.slab([(x - 1, 118), (x + 11, 119), (x + 13, 139), (x - 3, 138)], -.009, .009, 'gun_black', .0015); g.screw(x + 5, 130, .009, 3.4)
    # grips, trigger, magazine
    g.slab([(452, 186), (496, 189), (493, 200), (484, 204), (456, 200)], -.0175, .0175, SAND, .003); loft(g, [(460, 196, 487, 197, .0155), (460, 212, 484.5, 213, .0165), (459, 230, 484, 230, .0158), (458, 246, 485, 247, .0165), (457, 256, 485, 257, .0165)], SAND, 2.8, 3)
    g.slab([(456, 255), (486, 256), (485, 261), (457, 260)], -.0155, .0155, 'gun_wood_dark', .002); [g.on([(466, 208 + i * 5), (481, 208.6 + i * 5), (481, 210.6 + i * 5), (466, 210 + i * 5)], .0172, .0005, 'gun_wood_dark', .0003) for i in range(8)]; g.screw(473, 203, .0168, 3.2)
    sweep(g, [(453, 196), (446, 201), (444, 215), (449, 225), (461, 225)], 2.2, 'gun_black', 12); sweep(g, [(455, 196), (453, 204), (455, 211), (452, 215)], lambda t: 3 - t, 'gun_steel', 12)
    M = [(501, 190, 542, 193), (499, 210, 540, 214), (495, 232, 536, 238), (489, 254, 529, 263), (482, 272, 520, 285)]; m = lambda t, u: (lambda i, f: tuple((M[i][j] * (1 - f) + M[i + 1][j] * f) * (1 - u) + (M[i][j + 2] * (1 - f) + M[i + 1][j + 2] * f) * u for j in (0, 1)))(min(3, int(t * 4)), t * 4 - min(3, int(t * 4)))
    line = lambda u, a=0, b=1, k=9: [m(a + (b - a) * i / k, u) for i in range(k + 1)]
    g.slab(line(0) + line(1)[::-1], -.0115, .0115, 'gun_plate', .0018); [g.on(line(u) + line(u + .07)[::-1], .0115, .0012, 'gun_grey', .0005) for u in (.32, .5, .68, .86)]; g.slab(line(-.015) + line(.13)[::-1], -.0122, .0122, 'gun_steel', .0012)
    for i in range(9): a, b = m(.2 + i * .085, -.03), m(.2 + i * .085, .2); g.slab([a, b, (b[0] - .7, b[1] + 3.4), (a[0] - .7, a[1] + 3.4)], -.0128, .0128, 'gun_bright', .0007)
    g.slab([m(.985, -.06), m(.985, 1.05), (520.5, 292), (479, 278)], -.0135, .0135, 'gun_black', .0018); g.slab([(496, 188), (546, 191), (546, 207), (540, 212), (497, 206)], -.0155, .0155, 'gun_black', .002); g.disc(519, 199, 4, .0155, .002, 'gun_steel', 18)
    loft(g, [(544, 196, 566, 197, .014), (542, 212, 564, 214, .0145), (540, 230, 560, 233, .0145), (538, 247, 556, 249, .014)], SAND, 2.3, 3); [loft(g, [(542 - i * 2.4 - .8, 212 + i * 14, 564 - i * 2.4 + .8, 214 + i * 14, .0152), (541.3 - i * 2.4 - .8, 215.5 + i * 14, 563.3 - i * 2.4 + .8, 217.5 + i * 14, .0152)], 'gun_wood_dark', 2.3) for i in range(3)]; g.slab([(540, 192), (580, 195), (577, 202), (542, 200)], -.016, .016, SAND, .002)
    sweep(g, [(590, 200, .018), (594, 212, .018), (584, 214, .018), (583, 201, .018)], 1.6, 'gun_steel', 8, 4); made.append(g)

# M60: ribbed fore end, a slotted heat shield along the top and a wooden butt.
def m60():
    g = Gun('m60', 387, 1.1, (384, 236), True, 5.4); B = lambda x, d=0: (x, 118.5 + (x - 55) * .1 + d); bz = 'iron_brown'
    bored(g, B(58), B(36), [(0, 9), (.08, 13), (.4, 13), (.48, 9.5), (.6, 9.5), (.7, 12.5)], 7, 'gun_plate', .4, n=28)
    for i in range(6):
        a = i * math.tau / 6 + .3; q = lambda x, r: (*B(x, -r * math.cos(a)), r * math.sin(a) * g.m); sweep(g, [q(40, 9), q(33, 12.5), q(24, 14.6), q(15, 14.4), q(11, 12.6)], lambda t: 3.1 - .7 * t, bz, 10, 4)
    hollow(g, B(27), B(22), [(0, 13), (0, 16), (.2, 17), (.8, 17), (1, 16), (1, 13)], bz, 28); g.round(B(41), B(31), [(0, 5.5), (1, 5.5)], 'gun_steel', n=20)
    g.round(B(54), B(345), [(0, 6.5), (.1, 6.5), (.11, 8), (.14, 8), (.15, 5.8), (.6, 5.6), (1, 5.6)], 'gun_steel', n=28, bevel=.0004)
    for x in (125, 148): g.round(B(x), B(x + 14), [(0, 9), (.12, 10.5), (.88, 10.5), (1, 9)], 'gun_steel', n=28, bevel=.0006); g.round(B(x + 5, -7), B(x + 5, -13), [(0, 5), (1, 4)], 'gun_bright', n=18, bevel=.0005)
    g.slab([B(124, -6), B(140, -6), B(136, -12), B(133, -23), B(130, -23), B(128, -12)], -.0022, .0022, 'gun_black', .0006)
    G = lambda x, d=0: (x, 142 + (x - 100) * .1 + d); g.round(G(101), G(200), [(0, 2.5), (.04, 4.5), (.2, 4.5), (.21, 6.5), (.62, 6.5), (.63, 5), (1, 5)], 'gun_plate', n=24, bevel=.0004); g.slab([B(124, 4), B(142, 4), G(142, 4), G(124, 4)], -.0065, .0065, 'gun_plate', .0015); g.slab([B(150, 4), B(160, 4), G(160, 3), G(150, 3)], -.005, .005, 'gun_black', .0012); g.disc(133, 138, 3, .0065, .0014, 'gun_steel', 14)
    # bipod
    g.round(B(66), B(86), [(0, 9.5), (1, 9.5)], 'gun_black', n=26, bevel=.0008); g.slab([(66, 124), (87, 126), (86, 142), (72, 143)], -.013, .013, 'gun_black', .002); g.disc(77, 136, 5, .013, .003, 'gun_steel', 18)
    def leg(a, b, z, w, braces):
        d = math.hypot(b[0] - a[0], b[1] - a[1]); nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d; PT = lambda t, s=0: (a[0] + (b[0] - a[0]) * t + nx * s * (w * (.55 + .45 * min(1, t * 3))), a[1] + (b[1] - a[1]) * t + ny * s * (w * (.55 + .45 * min(1, t * 3))), z * (.008 + .115 * t))
        [sweep(g, [PT(0, s), PT(.3, s), PT(.93, s)], 2.5, 'gun_plate', 10, 1) for s in (-1, 1)]; [sweep(g, [PT(.12 + i * .78 / braces, -1), PT(.12 + (i + 1) * .78 / braces, 1)], 1.35, bz, 8, 1) for i in range(braces)]; [sweep(g, [PT(t, -1.2), PT(t, 1.2)], 2.6, 'gun_black', 10, 1) for t in (.02, .5, .93)]
        sweep(g, [PT(.9), PT(1)], 4, 'gun_black', 16, 1); x, y, q = PT(1); g.ball((x, y), 5.5, 'gun_black', q); return x, y, q
    for a, b, z, w, k in (((75, 139), (41, 281), 1, 4.6, 8), ((82, 140), (134, 214), -1, 6, 5)): x, y, q = leg(a, b, z, w, k); g.round((x, y + 1), (x + 1, y + 10), [(0, 7), (.3, 12), (.45, 20), (.8, 20), (1, 18)], 'gun_steel', q, 30, .8, .0008)
    # ribbed fore end
    F = lambda x, d=0: (x, 144 + (x - 196) * .055 + d); K = lambda x, d=0: (x, 186 + (x - 196) * .125 + d)
    loft(g, [(*F(197, 2), *K(197, -2), .024), (*F(338, 2), *K(338, -2), .0265)], 'gun_dark', 4, 1.5)
    for i in range(13): x = 196 + i * 11; loft(g, [(*F(x), *K(x), .0275), (*F(x + 1, -.8), *K(x + 1, .8), .0288), (*F(x + 5.2, -.8), *K(x + 5.2, .8), .0288), (*F(x + 6.2), *K(x + 6.2), .0275)], bz if i % 3 else 'gun_grip', 4)
    g.slab([F(194, -3), F(342, -3), F(342, 3), F(194, 3)], -.017, .017, 'gun_plate', .002); g.line(F(198, 3), F(338, 4), .0245, 'gun_black', 3, .0048)
    # heat shield
    W = lambda x, d=0: (x, 119.5 + (x - 200) * .1 + d); g.slab([W(200), W(329), W(329, 5), W(200, 5)], -.0085, .0085, bz, .0012)
    for i in range(10): x = 200 + i * 13.5; g.slab([W(x, 3), W(x + 5, 3), F(x + 5, 0), F(x, 0)], -.0085, .0085, bz, .001)
    g.slab([W(315, 0), W(330, 0), F(330, 0), F(315, 0)], -.0095, .0095, bz, .0015); g.slab([W(199, -4), W(203, -4), F(203, 0), F(199, 0)], -.0085, .0085, bz, .001)
    # receiver and feed cover
    g.slab([(334, 146), (412, 150), (412, 196), (345, 192), (334, 186)], -.024, .024, 'gun_plate', .0025); g.slab(curve([(336, 143), (346, 137), (350, 130), (392, 130), (403, 137), (411, 141), (411, 152), (336, 149)], 3, sharp=(6, 7)), -.0225, .0225, 'gun_plate', .004)
    g.slab([(352, 128), (390, 128.5), (394, 135), (350, 134)], -.0165, .0165, 'gun_black', .0018); [g.slab([(357 + i * 8, 126.5), (361 + i * 8, 126.5), (361 + i * 8, 130), (357 + i * 8, 130)], -.015, .015, 'gun_plate', .0008) for i in range(4)]
    g.line((337, 151), (411, 154), .024, 'gun_dark', 2.6); g.on([(350, 185), (400, 188), (400, 193), (350, 190)], .024, .0008, 'gun_dark', .0003); g.on([(342, 158), (404, 161), (404, 180), (342, 178)], .024, .0012, 'gun_grey', .0008)
    g.slab([(346, 154), (394, 156), (394, 163), (346, 161)], .022, .046, 'gun_black', .002); g.slab([(349, 152.5), (391, 154.5), (391, 157), (349, 155)], .024, .044, 'gun_steel', .0008); [g.slab([(352 + i * 10, 151.5 + i * .4), (355 + i * 10, 151.7 + i * .4), (355 + i * 10, 154.5), (352 + i * 10, 154.5)], .025, .043, 'gun_dark', .0004) for i in range(4)]
    g.disc(368, 169, 6.5, .0252, .0035, 'gun_steel', 24); g.disc(368, 169, 3.2, .0287, .001, 'gun_bright', 18); [g.screw(x, y, .0252, 2.8) for x, y in ((348, 172), (398, 175), (384, 166))]; sweep(g, [(385, 174, -.024), (385, 174, -.05)], 3, 'gun_steel', 12, 1); g.ball((385, 174), 5.5, 'gun_black', -.052)
    g.round((404, 163), (416, 164), [(0, 21), (1, 21)], 'gun_black', n=32, bevel=.0012, flat=.75); g.slab([(394, 128), (400, 128), (402, 138), (392, 137)], -.009, .009, 'gun_black', .001); g.slab([(393, 122), (396, 122), (397, 130), (392, 130)], -.003, .003, 'gun_black', .0006)
    g.slab([(406, 164), (500, 173), (500, 206), (442, 203), (406, 199)], -.0215, .0215, 'gun_plate', .0025); g.on([(414, 170), (486, 177), (486, 199), (440, 197), (414, 192)], .0215, .0012, 'gun_grey', .0008); g.slab([(488, 170), (501, 171), (501, 208), (488, 207)], -.024, .024, 'gun_black', .002)
    g.slab(curve([(424, 178), (432, 176), (440, 183), (446, 191), (440, 194), (428, 186)], 3), .0215, .026, 'gun_black', .001); g.on([(460, 175), (470, 176), (468, 188), (463, 188)], .0225, .002, 'gun_steel', .0008); [g.screw(x, y, .0227, 3) for x, y in ((419, 187), (451, 181), (480, 193), (478, 181))]; g.disc(410, 190, 5, .0225, .0025, 'gun_steel', 20); g.text('M60 7.62', (445, 195), 4.6, .0229, 'gun_white', .0003, -5)
    # trigger housing, grip
    g.slab([(350, 194), (441, 198), (440, 217), (434, 221), (408, 219), (402, 232), (369, 231), (366, 212), (352, 210)], -.0165, .0165, 'gun_plate', .0025); [hexa(g, x, y, 3.2, .0165, .0018) for x, y in ((362, 204), (390, 206), (430, 209))]; g.on([(404, 203), (424, 204), (424, 212), (404, 211)], .0165, .0012, 'gun_grey', .0005); g.line((378, 212), (390, 216), .0165, 'gun_steel', 4, .003)
    loft(g, [(367, 229, 401, 230, .0155), (366, 240, 399, 241, .0172), (369, 252, 398, 253, .0178), (369, 268, 401, 268, .0178), (367, 284, 401, 283, .0168)], 'gun_wood_dark', 2.7, 3, 32); g.slab([(366, 284), (402, 283), (401, 289), (367, 290)], -.0145, .0145, 'gun_black', .0018); g.slab([(364, 228), (404, 229), (403, 234), (365, 233)], -.0175, .0175, 'gun_black', .0015); g.screw(384, 246, .0174, 3.6); g.screw(385, 275, .0176, 3.6)
    [g.line((374, 254 + i * 4.5), (396, 254.5 + i * 4.5), .0174, 'gun_dark', 1.3, .0005) for i in range(4)]
    sweep(g, [(353, 207), (345, 216), (346, 232), (355, 239), (368, 238)], 2.2, 'gun_black', 12); sweep(g, [(359, 208), (357, 217), (360, 224), (357, 229)], lambda t: 3 - t, 'gun_steel', 12)
    # butt
    U = [(409, 148, 409, 166, .015), (440, 151, 440, 172, .0175), (470, 154, 470, 175, .019), (496, 158, 496, 206, .0215), (515, 160, 515, 211, .0225), (545, 161.5, 545, 224, .0225), (575, 160.5, 572, 238, .0225), (600, 158, 588, 246, .0215), (616, 156, 593, 247, .0205)]; loft(g, U, 'gun_wood_dark', 3, 2, 36)
    g.slab([(614, 155), (627, 154), (615, 185), (604, 215), (598, 248), (588, 249), (595, 215), (604, 185)], -.0215, .0215, 'gun_rubber', .003); g.slab([(520, 158), (580, 158.5), (612, 154), (612, 157), (580, 163), (520, 163)], -.011, .011, 'gun_plate', .0015); [g.screw(x, y, .0218, 4) for x, y in ((509, 172), (509, 199), (566, 180), (560, 222))]
    sweep(g, [(570, 236, .008), (569, 247, .008), (580, 251, .008), (582, 242, .008)], 1.8, 'gun_steel', 8, 4); sweep(g, [(184, 158, .012), (180, 166, .012), (190, 170, .012), (194, 162, .012)], 1.6, 'gun_steel', 8, 4); made.append(g)

# The Rockwell gatlings and the laser one built on the same body.
def gatling(g, kind):
    laser, finned = kind == 'laser', kind != 'plain'; Y = 211; line = [(0, 0), (185, 197), (215, 226), (352, 383), (468, 509), (570, 580), (605, 605), (700, 700)] if laser else [(0, 0), (700, 700)]
    def X(x):
        for (a, b), (c, d) in zip(line, line[1:]):
            if x <= c: return b + (d - b) * (x - a) / (c - a)
    tube_, ring_, hub_, strap = dict(plain=('gun_olive', 'gun_green', 'gun_black', 'iron_brown'), avenger=('gun_black', 'gun_grey', 'gun_black', 'iron_brown'), laser=('gun_black', 'gun_grey', 'gun_black', 'iron_brown'))[kind]
    cr = lambda x: 40 + (x - 200) * (76 - 40) / 400; br = lambda x: 16.5 + (x - 200) * 7.5 / 400
    # barrels
    for i in range(6):
        a = i * math.tau / 6; c, s = math.cos(a), math.sin(a); x0, x1 = 190, 606 if not laser else 596; f = lambda x: (X(x) - X(x0)) / (X(x1) - X(x0)); r = lambda x: br(x)
        seg = [(0, r(x0))]
        if finned:
            for lo, hi, k in ((248, 336, 11), (372, 442, 8)):
                for j in range(k): x = lo + (hi - lo) * j / k; w = (hi - lo) / k; seg += [(f(x), r(x) * .8), (f(x + w * .12), r(x) * 1.03), (f(x + w * .55), r(x) * 1.03)]
        seg += [(f(500), r(500)), (f(592), r(600)), (f(594), r(600) * 1.0), (f(596) if not laser else .99, r(600) * 1.05), (1, r(600) * 1.03)]
        # the barrels lean outwards, so each is turned about its own line
        A, C = g.at(X(x0), Y - cr(x0) * c, cr(x0) * s * g.m), g.at(X(x1), Y - cr(x1) * c, cr(x1) * s * g.m); rod(g, A, C, seg + [(1, r(600) * .62), (.93, r(600) * .62)], tube_, 15 if finned else 26); t = lambda q: A.lerp(C, q)
        if finned: rod(g, t(f(498)), t(f(592)), [(0, r(500) * 1.04), (.05, r(500) * 1.08), (.95, r(600) * 1.04), (1, r(600) * 1.0)], 'gun_steel', 26)
        rod(g, t(f(560)), t(f(570)), [(0, r(565) * 1.14), (1, r(565) * 1.14)], hub_, 26); rod(g, t(.915), t(.935), [(0, r(600) * .6), (1, r(600) * .6)], 'gun_dark', 22)
        if kind == 'avenger': rod(g, t(.95), t(1.004), [(0, r(600) * .84), (.9, r(600) * .84), (1, r(600) * .78), (1, r(600) * .6), (.1, r(600) * .6)], 'gun_brass', 24); rod(g, t(.9), t(.985), [(0, r(600) * .62), (.9, r(600) * .62), (1, r(600) * .5)], 'gun_amber', 20)
        if laser: rod(g, t(.985), t(1.03), [(0, r(600) * 1.04), (.1, r(600) * 1.12), (.8, r(600) * 1.12), (1, r(600) * 1.04), (1, r(600) * .9), (.6, r(600) * .9)], 'gun_steel', 26); rod(g, t(.98), t(1.036), [(0, r(600) * .88), (.75, r(600) * .88), (1, r(600) * .66)], 'gun_gold', 24); rod(g, t(1.02), t(1.0385), [(0, r(600) * .36), (1, r(600) * .34)], 'gun_amber', 18); [rod(g, t(q), t(q + .012), [(0, r(560) * 1.16), (1, r(560) * 1.16)], 'gun_steel', 22) for q in (.94, .96)]
        if laser: b = a + math.tau / 12; rod(g, g.at(X(245), Y - 52 * math.cos(b), 52 * math.sin(b) * g.m), g.at(X(452), Y - 66 * math.cos(b), 66 * math.sin(b) * g.m), [(0, 3.4), (1, 3.4)], 'gun_red', 12)
    # the shaft and its plates
    g.round((X(180), Y), (X(575), Y), [(0, 26), (.1, 26), (.12, 20), (1, 22)], hub_, n=30); [g.round((X(x), Y), (X(x) + 7, Y), [(0, R), (1, R)], hub_, n=38, bevel=.0012) for x, R in ((290, 40), (415, 48))]
    x = X(563); g.round((x, Y), (x + 6, Y), [(0, 84), (1, 84)], hub_, n=38, bevel=.0014); g.round((x, Y), (x + 22, Y), [(0, 30), (.4, 30), (.5, 22), (.9, 20), (1, 14)], 'gun_plate', n=30, bevel=.001); ringed(g, x + 5, Y, 25, 6, 3, 4, 'gun_steel', .52); ringed(g, x + 5, Y, 52, 6, 4, 4, 'gun_steel', .52); g.round((x + 22, Y), (x + 24, Y), [(0, 6), (1, 5)], 'gun_steel', n=6)
    # clamps
    def clamp(x, w, R0, R1, mat, lug):
        x = X(x); g.round((x, Y), (x + w, Y), [(0, R0 - 5), (.02, R0 - 1), (.1, R0 + 1.5), (.16, R0 + 1.5), (.2, R0), (.8, R1), (.84, R1 + 1.5), (.92, R1 + 1.5), (.98, R1 - 1), (1, R1 - 5)], mat, n=56); cx = x + w / 2; R = (R0 + R1) / 2
        for f in (1, -1):
            z0 = f * (R - 7) * g.m; z1 = f * (R + 7) * g.m; g.slab([(x + w * .18, Y - 13), (x + w * .82, Y - 13), (x + w * .82, Y - 2), (x + w * .18, Y - 2)], z0, z1, mat, .002); g.slab([(x + w * .18, Y + 2), (x + w * .82, Y + 2), (x + w * .82, Y + 13), (x + w * .18, Y + 13)], z0, z1, mat, .002); [cyl(g, (cx, Y - 17 if s else Y + 13), (cx, Y - 13 if s else Y + 17), 4, 'gun_steel', f * (R + 2.5) * g.m, 6, .0004) for s in (0, 1)]
            if lug: [g.slab([(cx - lug, Y + d - 3), (cx + lug, Y + d - 3), (cx + lug, Y + d + 3), (cx - lug, Y + d + 3)], f * (math.sqrt(R * R - d * d) - 4) * g.m, f * (math.sqrt(R * R - d * d) + 2.4) * g.m, 'gun_plate', .001) for d in (-R * .55, R * .55)]
    clamp(196, 46, 57, 62, 'gun_grey' if finned else 'gun_olive', 9); clamp(341, 24, 77, 81, ring_, 6); clamp(446, 42 if not laser else 34, 95, 99, ring_, 12); 
    if laser: g.round((X(446) + 34, Y), (X(446) + 44, Y), [(0, 97), (.2, 104), (1, 104)], hub_, n=32, bevel=.0014)
    # rear body: motor, straps, cables and the cover
    g.round((40, Y - 3), (80, Y - 1), [(0, 20), (.08, 27), (.5, 36), (.55, 40), (1, 48)], 'gun_plate', n=34, bevel=.0012); g.round((32, Y - 3), (42, Y - 3), [(0, 14), (.3, 17), (1, 17)], 'gun_steel', n=26, bevel=.0008); ringed(g, 38, Y - 3, 22.5, 6, 2.8, 4, 'gun_steel', .3)
    g.round((78, Y - 1), (196, Y), [(0, 50), (.02, 53), (.18, 57), (.2, 52), (.42, 53), (.45, 49), (1, 48)], hub_, n=38, bevel=.001); [g.round((x, Y - 1), (x + w, Y - 1), [(0, R - 2), (.15, R), (.85, R), (1, R - 2)], strap, n=38, bevel=.0006) for x, w, R in ((78, 8, 56.5), (89, 9, 60))]
    [g.round((101 + i * 5.4, Y), (106 + i * 5.4, Y), [(0, 53), (.25, 58), (.75, 58), (1, 53)], 'gun_green' if kind == 'plain' and i % 2 else 'gun_plate', n=32) for i in range(5)]
    # the two jaws at the back
    loft(g, [(12, 193, 12, 206, .018), (28, 182, 28, 208, .026), (56, 170, 56, 205, .034), (84, 164, 84, 202, .04)], 'gun_plate' if finned else 'gun_black', 3.2, 2); [g.round((16, 227 + i * 4 - 2), (90, 229 + i * 4 - 2), [(0, 3), (.05, 4.6), (1, 4.6)], 'gun_steel', z, 16) for i, z in ((0, .022), (0, -.022))]
    g.slab([(42, 236), (58, 252), (92, 266), (94, 232), (44, 228)], -.03, .03, hub_, .004); [hexa(g, a, b, 3.6, .03, .003) for a, b in ((56, 240), (84, 254), (82, 238))]; g.slab([(16, 222), (22, 222), (22, 234), (16, 234)], -.028, .028, hub_, .0015)
    # upright grip with its thumb switch
    g.slab([(34, 166), (58, 164), (62, 180), (30, 184)], -.02, .02, hub_, .003); loft(g, [(38, 174, 55, 170, .013), (32, 152, 54, 149, .0155), (28, 134, 51, 131, .016), (25, 118, 47, 116, .0155)], 'gun_rubber', 2.4, 4, 28); loft(g, [(24, 118, 48, 115.5, .0168), (23.5, 113, 47, 111, .0165)], 'gun_plate', 2.4, 2, 28); [loft(g, [(30.6 - i * 1.7, 146 - i * 7.5, 53.5 - i * 1.5, 143 - i * 7.5, .0168), (29.8 - i * 1.7, 143 - i * 7.5, 52.8 - i * 1.5, 140 - i * 7.5, .0168)], 'gun_grip', 2.4, 0, 24) for i in range(4)]
    g.slab([(46, 119), (51, 118), (56, 148), (50, 149)], -.0095, .0095, 'gun_black', .0015); g.slab([(48, 122), (54, 121), (58.5, 143), (53, 146)], -.0065, .0065, 'gun_red' if kind != 'avenger' else 'gun_steel', .002)
    if kind != 'avenger': loft(g, [(35, 144, 49, 142.5, .0178), (30, 122, 44, 120.5, .0178)], 'gun_rust', 3, 1.5, 24)
    # carrying handle
    hx = X(215) - 226 if not laser else 22; q = lambda x, y: (x + hx, y + (-4 if laser else 0))
    sweep(g, [q(227, 158), q(226, 136), q(223, 121), q(212, 112), q(198, 109)], 6.4, 'gun_steel', 18, 6); cyl(g, q(227, 156), q(226.5, 146), 11, hub_, 0, 28, .001); hz = lambda t: q(204 - 126 * t, 109.5 - 14.5 * t); g.round(hz(0), hz(1), [(0, 9), (.03, 11.5), (.97, 12.5), (1, 10.5)], 'gun_rubber', n=28, bevel=.0008)
    for t in (.06, .32, .62, .92): g.round(hz(t - .035), hz(t + .035), [(0, 12), (.2, 14), (.8, 14), (1, 12)], 'gun_green' if kind == 'plain' else 'gun_plate', n=28, bevel=.0005)
    [g.round(hz(t - .008), hz(t + .008), [(0, 12.9), (1, 12.9)], 'gun_dark', n=24) for t in (.14, .19, .24, .42, .47, .52, .72, .77, .82)]; g.round(hz(1), hz(1.03), [(0, 8), (1, 6)], 'gun_steel', n=20, bevel=.0006)
    # covers and cables along the body
    shell(g, Y, lambda x: 58 + (x - 125) * .055, lambda x: Y - 22, 128, 190, 'gun_olive' if not laser else 'gun_grey', 8, 16); [shell(g, Y, lambda x: 60, lambda x: Y - 22, x, x + 5, strap if not laser else 'gun_steel', 2, 16, 2.4, 5) for x in (130, 182)]
    for i, (z, y) in enumerate(((.3, -.95), (-.3, -.95), (.62, -.78), (-.62, -.78))) if not laser else (): R = 64; sweep(g, [(100, Y + y * 57, z * 57 * g.m), (112, Y + y * (R + 2), z * (R + 2) * g.m), (150, Y + y * (R + 1), z * (R + 1) * g.m), (180, Y + y * (R + 4), z * (R + 4) * g.m), (200, Y + y * 58, z * 58 * g.m)], 3.6 if i < 2 else 3, 'gun_grip' if i < 2 else 'gun_copper' if finned else 'gun_rubber', 10, 5)
    for z in (.55, 0, -.55) if not laser else (): y = math.sqrt(1 - z * z); sweep(g, [(98, Y + y * 52, z * 56 * g.m), (112, Y + y * 58, z * 60 * g.m), (150, Y + y * 57, z * 60 * g.m), (182, Y + y * 52, z * 56 * g.m), (200, Y + y * 46, z * 50 * g.m)], 4.8, 'gun_rubber', 10, 5)
    # side: feed cover, name plate, switches
    z = 52 * g.m; g.on([(130, 196), (188, 197), (188, 226), (130, 226)], z - .006, .007, hub_, .002); g.on([(134, 200), (180, 200.5), (180, 213), (134, 212.5)], z + .001, .0008, 'gun_black', .0004); words = {'plain': 'CZ53 5MM', 'avenger': 'AVENGER', 'laser': 'H&K L30'}[kind]; g.text(words, (137, 210), 6.8, z + .0018, 'gun_white', .0006)
    for i, m in enumerate(('gun_amber' if laser else 'gun_steel', 'gun_red', 'gun_steel')): g.disc(140 + i * 10, 220, 3.6, z + .001, .0012, 'gun_plate', 18); g.disc(140 + i * 10, 220, 2.4, z + .0022, .0018, m, 14)
    g.disc(172, 219.5, 4.4, z + .001, .004, 'gun_steel', 20); g.line((172, 216), (172, 220), z + .005, 'gun_dark', 1.4); [g.screw(a, b, z + .001, 2.2) for a, b in ((133, 223), (185, 223), (185, 199))]
    if laser:
        # power pack with its lit window, the second cell and the cable
        for f in (1,):
            g.slab([(130, 238), (202, 236), (208, 246), (210, 306), (202, 313), (146, 311), (136, 300)], -.08, .08, 'gun_grey', .004, [[(148, 250), (196, 249), (197, 302), (153, 302)]]); g.slab([(144, 247), (200, 246), (201, 305), (150, 305)], -.07, .07, 'gun_black', .002)
        g.on([(151, 253), (193, 252), (194, 299), (156, 299)], .07, .0014, 'gun_lamp', .0006); g.on([(156, 257), (189, 256), (190, 295), (160, 295)], .071, .0034, 'gun_plate', .0015); [g.line((162, 263 + i * 7), (186, 262.5 + i * 7), .0744, 'gun_dark', 2) for i in range(5)]; [g.screw(a, b, .08, 3.4) for a, b in ((140, 246), (203, 243), (205, 306), (144, 304))]
        loft(g, [(200, 262, 200, 314, .062), (240, 264, 240, 316, .062), (268, 268, 268, 314, .058)], 'gun_plate', 3.5, 5, 32); [loft(g, [(x, 263, x, 317, .064), (x + 5, 263.4, x + 5, 317, .064)], 'gun_black', 3.5) for x in (222, 250)]; g.slab([(180, 225), (262, 225), (258, 270), (184, 270)], -.025, .025, 'gun_black', .003); g.disc(238, 290, 8, .062, .002, 'gun_steel'); g.disc(238, 290, 5, .064, .0012, 'gun_red', 20)
        sweep(g, [(58, 244, 0), (57, 272, .004), (66, 300, .01), (90, 316, .014), (114, 305, .012), (128, 284, .006), (142, 272, 0)], lambda t: 4.6 + .5 * (int(t * 66) % 2), 'gun_rubber', 12, 11); cyl(g, (58, 240), (58, 254), 7, 'gun_steel'); cyl(g, (124, 287), (138, 275), 7, 'gun_steel')
        for z in (.036, -.036): g.ball((48, 190), 8, 'gun_amber', z * .82); 
        g.disc(48, 190, 10, .026, .003, 'gun_steel', 24); [g.on([(130, y), (194, y), (194, y + 3), (130, y + 3)], .087, .004, 'gun_steel', .0008) for y in (191,)]; g.round((X(446) + 3, Y), (X(446) + 5, Y), [(0, 98.4), (1, 98.4)], 'gun_red', n=32)
def rod(g, A, B, rings, mat, n=20, bevel=0):
    """The kit's lathe between two points in space, for barrels that lean out of the page."""
    d = (B - A).normalized(); side = (Vector((0, 1, 0)) - d * d.y).normalized(); up = d.cross(side); bm = bmesh.new(); loops = [[bm.verts.new(A.lerp(B, t) + (up * math.cos(i * math.tau / n) + side * math.sin(i * math.tau / n)) * r * g.m) for i in range(n)] for t, r in rings]
    for p, q in zip(loops, loops[1:]): [bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i])) for i in range(n)]
    bm.faces.new(loops[0]); bm.faces.new(loops[-1]); o = g.add(bm, mat, bevel); m = o.modifiers.new('e', 'EDGE_SPLIT'); m.split_angle = .7; return o

# Vindicator: a caseless gatling under a slanted white cover.
def vindicator():
    g = Gun('vindicator_minigun', 395, .95, (40, 152)); Y = 228; cr = lambda x: 60 + (x - 150) * 22 / 400; br = lambda x: 19 + (x - 150) * 5 / 400
    g.round((140, Y), (560, Y), [(0, 58), (.05, 62), (1, 70)], 'gun_dark', n=32)
    for i in range(6):
        a = i * math.tau / 6 + .26; c, s = math.cos(a), math.sin(a); PT = lambda x: g.at(x, Y - cr(x) * c, cr(x) * s * g.m); rod(g, PT(142), PT(560), [(0, 17), (.01, 19), (.3, 21), (1, 24)], 'gun_chrome', 26); x1 = 622; rod(g, PT(556), PT(x1), [(0, 24), (.4, 24), (.45, 20), (.88, 20), (1, 18), (1, 11), (.5, 11)], 'gun_bright', 26, .0006); rod(g, PT(590), PT(596), [(0, 10.8), (1, 10.8)], 'gun_dark', 20); rod(g, PT(599), PT(605), [(0, 25), (1, 25)], 'gun_black', 26, .0006)
        b = a + math.tau / 12; Q = lambda x, k=0: g.at(x, Y - (cr(x) + 12 + k) * math.cos(b), (cr(x) + 12 + k) * math.sin(b) * g.m); rod(g, Q(230), Q(550), [(0, 5), (1, 6)], 'gun_plate', 14)
    for x, w, R, m in ((264, 9, 90, 'gun_plate'), (430, 12, 101, 'gun_plate'), (478, 12, 104, 'gun_plate')): g.round((x, Y), (x + w, Y), [(0, R - 7), (0, R - 1), (.15, R), (.85, R), (1, R - 1), (1, R - 7)], m, n=34, bevel=.0006); g.round((x - 4, Y), (x, Y), [(0, R - 3), (1, R - 2)], 'gun_plate', n=34, bevel=.0004)
    for x, w, R in ((264, 9, 90), (430, 12, 101), (478, 12, 104)): [g.slab(box(x + 1, Y + d - 5, x + w - 1, Y + d + 5), f * (math.sqrt(R * R - d * d) - 4) * g.m, f * (math.sqrt(R * R - d * d) + 4) * g.m, 'gun_black', .0012) for d in (-46, 52) for f in (1, -1)]
    g.round((512, Y), (552, Y), [(0, 98), (.03, 104), (.15, 107), (.2, 105), (.75, 108), (.8, 112), (.95, 112), (1, 109)], 'gun_white', n=56, bevel=.0008); g.round((550, Y), (600, Y), [(0, 108), (.06, 114), (.3, 114), (.34, 110), (.5, 110), (.54, 114), (.8, 114), (1, 106)], 'gun_black', n=56, bevel=.001); g.round((598, Y), (606, Y), [(0, 34), (.5, 34), (1, 28)], 'gun_plate', n=36, bevel=.001); ringed(g, 598, Y, 54, 6, 4.5, 4, 'gun_steel', .78); ringed(g, 604, Y, 21, 6, 3, 4, 'gun_steel', .3); g.round((602, Y), (612, Y), [(0, 11), (.7, 11), (1, 8)], 'gun_steel', n=24, bevel=.0006); ringed(g, 598, Y, 100, 12, 3, 3.5, 'gun_steel', .13)
    [g.slab(box(556, Y + d - 6, 594, Y + d + 6), f * (math.sqrt(114 ** 2 - d * d) - 5) * g.m, f * (math.sqrt(114 ** 2 - d * d) + 2) * g.m, 'gun_plate', .0015) for d in (0,) for f in (1, -1)]
    # slanted cover
    top = [(110, 188), (124, 166), (150, 146), (190, 128), (232, 121), (300, 119), (348, 113), (368, 112)]; low = [(110, 207), (222, 207), (236, 192), (290, 163), (345, 130), (368, 115)]
    def at_(l):
        def f(x):
            for (a, b), (c, d) in zip(l, l[1:]):
                if x <= c: return b + (d - b) * max(0, (x - a) / (c - a))
            return l[-1][1]
        return f
    R = lambda x: Y - at_(top)(x); edge = at_(low); shell(g, Y, R, edge, 112, 362, 'gun_grey', 36, 20, 0, 6)
    for x in (214, 244, 274): shell(g, Y, R, lambda v, x=x: edge(x + 5) - 2, x, x + 9, 'gun_grey', 3, 18, 2.6, 6, 26)
    # the bright rolled lip along the cover's lower edge, on both sides
    for f in (1, -1): pts = [(x, edge(x), f * math.sqrt(max(0, R(x) ** 2 - (Y - edge(x)) ** 2)) * g.m) for x in (114, 150, 190, 222, 236, 262, 290, 318, 345, 362)]; sweep(g, pts, 3.4, 'gun_bright', 12, 4)
    for x in (143, 171, 199):
        patch(g, lambda x: Y, R, x - 9, x + 9, -36, -29, .8, 'gun_dark', .0004, 3, 3)
        for f in (1, -1): d = 47; r = R(x) - 3; rod(g, g.at(x, Y - d, f * math.sqrt(max(1, r * r - d * d)) * g.m), g.at(x, Y - d - 4, f * (math.sqrt(max(1, r * r - d * d)) + 9) * g.m), [(0, 12), (.3, 11.6), (.6, 9.8), (.85, 6.4), (1, 2.5)], 'gun_grey', 22)
        patch(g, lambda x: Y, R, x + 11, x + 14, -62, -28, 1.4, 'gun_plate', .0004, 1, 6)
    shell(g, Y, R, lambda x: 158 - (x - 178) * .3, 180, 214, 'gun_dark', 8, 14, 1, 5, 14); [shell(g, Y, R, lambda x: 156 - (x - 178) * .3, 184 + i * 9, 187 + i * 9, 'gun_plate', 2, 14, 2.4, 5, 14) for i in range(4)]
    g.round((104, Y), (142, Y), [(0, 44), (.05, 50), (.5, 60), (1, 66)], 'gun_plate', n=38, bevel=.001)
    # drive motor at the back
    g.round((20, 262), (152, 262), [(0, 26), (.02, 32), (.1, 36), (.3, 37), (.32, 33), (.36, 33), (.38, 39), (.66, 40), (.68, 43), (.76, 43), (.78, 46), (.96, 47), (1, 44)], 'gun_grey', n=38, bevel=.001); g.round((14, 262), (22, 262), [(0, 15), (.4, 19), (1, 19)], 'gun_black', n=30, bevel=.0008); ringed(g, 17, 262, 25.5, 6, 3, 5, 'gun_steel'); [g.round((74 + i * 7, 262), (77 + i * 7, 262), [(0, 41.6), (1, 41.6)], 'gun_plate', n=34) for i in range(4)]; g.slab([(70, 292), (140, 292), (134, 311), (78, 303)], -.02, .02, 'gun_black', .003)
    ringed(g, 146, 262, 42, 8, 3, 8, 'gun_steel', .2, 10); g.text('CZ57E', (67, 207), 7, .0302, 'gun_white', .0006)
    # deck, upright grip, handle
    g.slab([(10, 198), (108, 193), (112, 206), (108, 214), (40, 216), (12, 211)], -.03, .03, 'gun_black', .003); g.slab([(48, 186), (108, 181), (112, 196), (30, 199)], -.022, .022, 'gun_grey', .003); g.slab([(34, 212), (108, 210), (104, 240), (44, 236)], -.024, .024, 'gun_dark', .003); [hexa(g, x, y, 3.4, .03, .0025) for x, y in ((20, 205), (58, 204), (103, 202))]
    loft(g, [(28, 194, 58, 191, .0155), (27, 170, 54, 168, .0165), (27, 145, 52, 145, .0165), (26, 122, 53, 124, .016), (25, 106, 46, 112, .0145)], 'gun_grip', 2.7, 4, 30); loft(g, [(22, 188, 32, 188, .0125), (22, 150, 31, 150, .0135), (22, 112, 33, 113, .0135), (26, 103, 40, 107, .012)], 'gun_wood_gold', 2.6, 2, 24); g.slab([(50, 122), (60, 124), (57, 162), (50, 164)], -.0105, .0105, 'gun_black', .0018); g.slab([(56, 131), (65, 136), (64, 148), (56, 152)], -.0075, .0075, 'gun_red', .002); [g.line((34, 158 + i * 6), (49, 157.5 + i * 6), .0163, 'gun_dark', 1.6, .0006) for i in range(5)]; g.screw(40, 134, .0163, 3.6)
    hz = lambda t: (165 + 80 * t, 103 - 34 * t); g.round(hz(-.02), hz(1.02), [(0, 10), (.04, 12), (.3, 13), (.7, 13), (.96, 12), (1, 10)], 'gun_wood', n=30, bevel=.0008); [g.round(hz(t), hz(t + .02), [(0, 13.6), (1, 13.6)], 'gun_wood_dark', n=28) for t in (.2, .35, .5, .65, .8)]
    sweep(g, [(242, 71), (256, 76), (268, 92), (283, 122)], 6.6, 'gun_black', 18, 6); g.round((244, 70), (250, 67), [(0, 13), (1, 11)], 'gun_black', n=28, bevel=.0008); loft(g, [(155, 96, 180, 91, .018), (156, 112, 184, 108, .019), (164, 124, 186, 118, .017)], 'gun_black', 2.6, 3, 28); g.disc(170, 104, 6, .0175, .0025, 'gun_steel', 22); g.slab([(168, 112), (188, 110), (196, 134), (178, 142)], -.013, .013, 'gun_black', .002); g.slab([(272, 112), (296, 112), (300, 124), (268, 124)], -.02, .02, 'gun_black', .002); hexa(g, 284, 118, 3, .02, .002)
    made.append(g)

# Rockwell BigBazooka: a turned green tube with a trumpet mouth, a ball behind and a twin sight on top.
def rocket():
    g = Gun('rocket_launcher', 13, 1.0, (443, 291), tilt=-3.5); L = lambda x, d=0: (x, 231 - (x - 60) * .058 + d); f = lambda x: (x - 100) / (560 - 100)
    prof = [(100, 27), (106, 29), (176, 37), (177, 38.5), (222, 42), (238, 45), (300, 53), (352, 59), (400, 64), (446, 73), (480, 79), (524, 86), (548, 90), (560, 93)]; rad = lambda x: next(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]) for a, b in zip(prof, prof[1:]) if x <= b[0])
    g.round(L(100), L(560), [(f(x), r) for x, r in prof] + [(1, 87), (.72, 51)], 'gun_green', n=48); g.round(L(12), L(108), [((1 - math.cos(i * math.pi / 16)) / 2, 48.5 * math.sin(i * math.pi / 16)) for i in range(1, 15)], 'gun_green', n=38); g.round(L(97), L(108), [(0, 30), (.3, 33), (1, 33)], 'gun_plate', n=34, bevel=.001)
    g.round(L(9), L(16), [(0, 8), (.3, 11), (1, 12)], 'gun_steel', n=24, bevel=.0008); g.round(L(56), L(60), [(0, 49.4), (1, 49.4)], 'gun_plate', n=32, bevel=.0006); [g.round(L(52, 0), L(64, 0), [(0, 48.6), (1, 48.6)], 'gun_green', n=32) for _ in (0,)]
    def hoop(x, w, up, mat, n=48): g.round(L(x), L(x + w), [(0, rad(x) - 1), (.1, rad(x) + up), (.9, rad(x + w) + up), (1, rad(x + w) - 1)], mat, n=n)
    [hoop(x, 3.4, 2, 'gun_steel') for x in (180, 224, 239, 449, 477)]; hoop(183.4, 7, 1, 'gun_plate'); hoop(228, 11, 1, 'gun_plate'); hoop(453, 24, .9, 'gun_plate'); hoop(302, 46, .8, 'gun_yellow'); [hoop(x, 2, 1.4, 'gun_plate') for x in (300, 348)]; hoop(524, 20, 1.4, 'gun_black')
    # the trumpet mouth, open deep inside
    hollow(g, L(546), L(614), [(-1.62, 52), (0, 88), (.06, 97), (.1, 101), (.14, 100), (.55, 104), (.6, 107), (.92, 107.5), (1, 105), (1, 100), (.86, 97), (.52, 87), (.5, 82), (.1, 72), (.08, 68), (-.4, 58), (-1.6, 50)], 'gun_green', 56); hollow(g, L(544), L(550), [(0, 90), (.1, 98.5), (.9, 98.5), (1, 90)], 'gun_steel', 56)
    hollow(g, L(608), L(618), [(0, 106), (.1, 109), (.75, 109.5), (1, 107), (1, 101), (.4, 98.5)], 'gun_plate', 56); g.round(L(430), L(436), [(0, 51), (1, 51)], 'gun_dark', n=32); [hollow(g, L(x), L(x + 4), [(0, r + 3), (0, r - 2), (1, r - 2), (1, r + 3)], 'gun_steel', 40) for x, r in ((566, 73), (506, 56))]
    # rocket waiting in the tube
    g.round(L(436), L(520), [(0, 34), (.4, 34), (.5, 32), (.8, 20), (.95, 8), (1, 5)], 'gun_grey', n=36); g.round(L(464), L(470), [(0, 34.8), (1, 34.8)], 'gun_yellow', n=36)
    # service hatch, stencils, rivets
    def spot(x, d, r, up, mat, n=18):
        for s in (1, -1): q = math.asin(d / rad(x)); c = lambda k: g.at(x, L(x)[1] + (rad(x) + k) * math.sin(q), s * (rad(x) + k) * math.cos(q) * g.m); rod(g, c(-2), c(up), [(0, r), (1, r)], mat, n, .0004)
    patch(g, lambda x: L(x)[1], rad, 398, 432, -52, -18, 1.6, 'gun_dark', .0006); patch(g, lambda x: L(x)[1], rad, 400, 430, -50, -20, 2.6, 'gun_green'); [spot(x, d, 2.4, 3.6, 'gun_steel') for x in (404, 426) for d in (-46, -24)]; patch(g, lambda x: L(x)[1], rad, 410, 420, -38, -32, 4.6, 'gun_plate', .0008)
    patch(g, lambda x: L(x)[1], rad, 356, 440, -3, 17, 1.2, 'gun_dark', .0005); patch(g, lambda x: L(x)[1], rad, 357.5, 438.5, -1.5, 15.5, 1.8, 'gun_green', .0005)
    for s in (1, -1):
        words, size, x0 = 'ROCKWELL', 9, 361
        c = bpy.data.curves.new('t', 'FONT'); c.body = words; c.size = size * 1.4; c.resolution_u = 3; o = bpy.data.objects.new('t', c); bpy.context.collection.objects.link(o); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o); wide = max(v.co.x for v in me.vertices); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 5], cuts=2)
        def lay(v, k): x = x0 + (v.x if s == 1 else wide - v.x) * 74 / wide; d = 11.5 - v.y; q = math.asin(d / rad(x)); r = rad(x) + k; return g.at(x, L(x)[1] + r * math.sin(q), s * r * math.cos(q) * g.m)
        flat_ = {v: v.co.copy() for v in bm.verts}
        r = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:]); new = [v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)]; old = {v: v.co.copy() for v in bm.verts}
        for v in bm.verts: v.co = lay(old[v], 2.6 if v in new else 1.4)
        g.add(bm, 'gun_white', 0, smooth=False)
    [spot(x, d, 2.6, 1.8, 'gun_steel') for x in (112, 168, 292, 512) for d in (-16, 12)]; patch(g, lambda x: L(x)[1], rad, 250, 290, 4, 20, 1.6, 'gun_plate'); [spot(258 + i * 12, 12, 3.4, 4.2, m) for i, m in enumerate(('gun_red', 'gun_steel', 'gun_steel'))]; patch(g, lambda x: L(x)[1], rad, 120, 160, -9, 6, 1.4, 'gun_plate')
    # handle bar with its trigger underneath
    zb = lambda x: L(x)[1] + rad(x); [g.slab([(x - 8, zb(x) - 6), (x + 8, zb(x) - 6), (x + 7, 290), (x + 4, 297), (x - 4, 297), (x - 7, 290)], -.014, .014, 'gun_black', .002) for x in (409, 471)]; g.round((400, 291), (482, 289.5), [(0, 5), (.04, 7.5), (.96, 7.5), (1, 5)], 'gun_plate', n=24, bevel=.0008); g.round((421, 290.6), (459, 290), [(0, 8.4), (.06, 9.4), (.94, 9.4), (1, 8.4)], 'gun_rubber', n=26, bevel=.0005); [g.round((424 + i * 6, 290.5), (426 + i * 6, 290.5), [(0, 10), (1, 10)], 'gun_grip', n=24) for i in range(6)]; [hexa(g, x, 288, 3.6, .014, .003) for x in (409, 471)]; sweep(g, [(463, 281), (461, 287), (463, 294), (460, 299)], 2.4, 'gun_steel', 12)
    # twin sight
    V = lambda x, d=0: (x, 162 - (x - 130) * .235 + d); zt = .0245
    for z in (zt, -zt): g.round(V(112), V(270), [(0, 17), (.03, 21), (.1, 22), (.24, 22.5), (.26, 20), (.5, 18.5), (.52, 20), (.62, 20), (.64, 18), (1, 19)], 'gun_green', z, 36, 1, .0006); g.round(V(110.5), V(114), [(0, 15), (1, 15)], 'gun_glass', z, 28); g.round(V(144), V(147), [(0, 24), (1, 24)], 'gun_steel', z, 36, 1, .0005); [g.round(V(118 + i * 5), V(120.5 + i * 5), [(0, 22.6), (1, 22.6)], 'gun_black', z, 32) for i in range(4)]; g.round(V(256), V(318), [(0, 20), (.05, 25), (.1, 27), (.85, 28), (1, 26.5), (1, 19), (.6, 17)], 'gun_grey', z, 40, 1, .0008); g.round(V(288), V(295), [(0, 16.9), (1, 16.9)], 'gun_glass', z, 28)
    g.slab([V(150, -14), V(262, -15), V(262, 15), V(150, 15)], -.02, .02, 'gun_black', .004); g.slab([V(252, -25), V(310, -26), V(310, 25), V(252, 24)], -.022, .022, 'gun_grey', .005); cyl(g, V(190, -8), V(188, -30), 11, 'gun_plate', 0, 28); [g.round(V(189, -20 - i * 3), V(189, -21.6 - i * 3), [(0, 11.8), (1, 11.8)], 'gun_steel', n=24) for i in range(3)]; g.round(V(214, -8), V(212, -26), [(0, 8), (1, 8)], 'gun_plate', n=24, bevel=.0008); sweep(g, [(*V(200), .04), (*V(200), .062)], 9, 'gun_plate', 24, 1); sweep(g, [(*V(200), .06), (*V(200), .064)], 6.5, 'gun_steel', 24, 1); [g.screw(*V(x, d), .0, 0.1) for x, d in ()]
    for x in (176, 262): t = zb(x) - 2 * rad(x); g.slab([V(x - 10, 6), V(x + 14, 6), (x + 18, L(x + 18)[1] - rad(x + 18) + 8), (x - 14, L(x - 14)[1] - rad(x - 14) + 8)], -.016, .016, 'gun_black', .003); hexa(g, x + 2, (V(x)[1] + 15 + t) / 2 + 4, 3.4, .016, .002)
    made.append(g)

def rockwell(name, pid, grip, kind): g = Gun(name, pid, 1.0, grip); gatling(g, kind); made.append(g)
def lighten(g):
    """One chamfer face is enough on the small edges, none on the finest turned ones."""
    for o in g.parts:
        split = any(m.type == 'EDGE_SPLIT' for m in o.modifiers)
        for m in list(o.modifiers):
            if m.type == 'BEVEL' and split and m.width <= .00085: o.modifiers.remove(m); continue
            if m.type == 'BEVEL' and m.width <= .0016: m.segments = 1
want = [n for n in os.environ.get('ONLY', '').split(',') if n]
for name, make in dict(light_support_weapon=lsw, m60=m60, minigun=lambda: rockwell('minigun', 12, (40, 140), 'plain'), avenger_minigun=lambda: rockwell('avenger_minigun', 389, (40, 140), 'avenger'), gatling_laser=lambda: rockwell('gatling_laser', 28, (40, 136), 'laser'), vindicator_minigun=vindicator, rocket_launcher=rocket).items():
    if not want or name in want:
        make(); lighten(made[-1])
