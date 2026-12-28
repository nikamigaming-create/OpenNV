"""The map's table: raised, machine-built, standing on any floor. Metres, middle of the table at 0, floor at 0."""
import hall
from hall import *
from hall import A, rnd, gauge, put_
HX, HY, WATER = 3.50, 2.30, .42
RIM = [(0, .34), (.03, .36), (.03, .455), (.055, .475), (.055, .585), (.07, .615), (.10, .63), (.36, .605), (.40, .565), (.40, .43), (.34, .39), (.20, .375)]
def loop(r=.24, n=6):
    c = []
    for sx, sy, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for a in np.radians(np.linspace(a0, a0 + 90, n)): c.append((sx * (HX - r) + r * math.cos(a), sy * (HY - r) + r * math.sin(a), 0))
    return c
RUNS = [((-HX + .24, -HY), (HX - .24, -HY), (0, -1)), ((HX, -HY + .24), (HX, HY - .24), (1, 0)), ((HX - .24, HY), (-HX + .24, HY), (0, 1)), ((-HX, HY - .24), (-HX, -HY + .24), (-1, 0))]
def runs():
    for (ax, ay), (bx, by), (ox, oy) in RUNS: a, b, o = np.array((ax, ay, 0.)), np.array((bx, by, 0.)), np.array((ox, oy, 0.)); L = np.linalg.norm(b - a); yield a, (b - a) / L, o, L
UP = np.array((0, 0, 1.))
def table():
    A.at = np.eye(4); g = 'table'; c = loop()
    A(along(c, RIM + [(.20, .33), (0, .30)], loop=True), 'rim', g=g, dense=1.3)
    A(along(c, [(.105, .628), (.140, .625), (.140, .637), (.105, .640)], loop=True), 'brass', g=g, dense=1.4)
    A(along(c, [(.196, .39), (.196, .12), (.17, .105), (.09, .105), (.09, .0), (0, 0), (0, .39)], loop=True), 'iron', g=g, dense=.8)
    A(along(c, [(.095, 0), (.125, 0), (.125, .022), (.095, .022)], loop=True), 'steel', g=g, dense=.8)
    for number, (a, d, o, L) in enumerate(runs()):
        P = lambda s, out, z: a + d * s + o * out + UP * z
        A(rack(P(0, .20, .614), P(L, .20, .614), pitch=.036, wide=.045, high=.020), 'steel', g=g, dense=1.2)
        A(beam(P(0, .050, .535), P(L, .050, .535), .010, .050, .002, o), 'brass', g=g, dense=1.3)          # a scale on the inner wall
        for i in range(int(L / .05) + 1): A(box(.004, .005, .036 if i % 5 == 0 else .018, 0), 'black', frame(P(i * .05, .043, .535), P(i * .05, .043, 1.5), o), g=g, dense=.7)
        A(beam(P(.05, .026, .467), P(L - .05, .026, .467), .016, .012, .003, o), 'tube_warm', g='glow')      # light that lies under the lip and washes over the map
        n = round(L / .66)
        for i in range(n):                                                 # marker lamps
            p = P(L * (i + .5) / n, .315, .600); m = frame(p, p + UP, -o); A(box(.16, .085, .025, .006), 'iron', m @ move(0, 0, .018), g=g); A(lathe([(.038, 0), (.038, .03), (.024, .044), (0, .047)], 14, .004, 1), 'marker', m @ move(0, -.004, .034), g='glow'); v, f = lathe([(.050, 0), (.050, .054), (.038, .068), (0, .073)], 16, .004, 1); A((v, [q for q in f if v[list(q)].mean(0)[1] > -.012 or v[list(q)].mean(0)[2] > .056]), 'chrome', m @ move(0, 0, .026), g=g, way='none', dense=1.2)
        for i in range(n + 1):                                             # straps over the joints, a bracket below each
            p = P(L * i / n, .25, .624); m = frame(p, p + UP, -o) @ turn('X', -4.5); A(box(.085, .30, .014, .004), 'steel', m @ move(0, .0, .002), g=g, dense=1.1); [A(bolt((0, y, .009), (0, 0, 1), .014), 'rivet', m, g=g) for y in (-.125, .125)]
            s = L * i / n; A(swept([[P(s + w, u, z) for u, z in ((.19, .12), (.225, .12), (.395, .40), (.395, .425), (.19, .425))] for w in (-.022, .022)]), 'steel', g=g); A(swept([[P(s + w, u, z) for u, z in ((.19, .10), (.215, .10), (.215, .40), (.19, .40))] for w in (-.05, .05)]), 'iron', g=g); [A(bolt(P(s + w, .215, z), o, .010), 'rivet', g=g) for w in (-.036, .036) for z in (.15, .33)]
        for i in range(n):                                                 # what fills the bays
            s0, s1 = L * i / n + .06, L * (i + 1) / n - .06; mid = (s0 + s1) / 2; w = s1 - s0; kind = (number * 3 + i) % 5; at = lambda u, t, out: P(s0 + w * u, .199 + out * .25, .125 + .25 * t)
            v, f = panel(at, .07, .16, .09, .03, 1); A((v, f), 'works', g=g, way='out' if False else 'none')
            m = frame(P(mid, .206, .25), P(mid, .206, 1.25), o)                                            # x along, -y outwards
            for x in (-w / 2 + .022, w / 2 - .022): [A(rivet((x, -.016, z), (0, -1, 0), .008), 'rivet', m, g=g) for z in (-.10, 0, .10)]
            if kind == 0: [A(box(w * .62, .030, .014, .003), 'works', m @ move(0, -.012, -.065 + q * .033) @ turn('X', 28), g=g) for q in range(5)]
            elif kind == 1: A(box(w * .55, .016, .17, .008), 'works2', m @ move(0, -.010, 0), g=g, dense=1.2); A(tube([(-.05, -.018, -.045), (-.05, -.042, -.045), (.05, -.042, -.045), (.05, -.018, -.045)], .006, 7, 12), 'steel', m, g=g); [A(rod((-w * .27, -.02, z - .018), (-w * .27, -.02, z + .018), .009, 8), 'steel', m, g=g) for z in (-.055, .055)]
            elif kind == 2: gauge(A, m @ move(-.10, -.014, .02) @ turn('X', 90), .050, g); A(put_(move(.10, -.050, .02) @ turn('X', 90), wheel(.055, 5, .007, .014, .012)), 'knob_red', m, g=g, dense=1.3); A(rod((.10, 0, .02), (.10, -.05, .02), .008, 8), 'steel', m, g=g); A(pipe([(-w / 2 + .03, -.012, -.075), (w / 2 - .03, -.012, -.075)], .014, .02, 8), 'copper', m, g=g)
            elif kind == 3: [A(pipe([(-w / 2 - .05, -.020 - .004 * q, -.07 + q * .055), (w / 2 + .05, -.020 - .004 * q, -.07 + q * .055)], (.016, .011, .014)[q], .02, 8), ('rusty', 'copper', 'railing')[q], m, g=g) for q in range(3)]; [A(box(.022, .022, .16, .003), 'iron', m @ move(x, -.026, -.02), g=g) for x in (-.12, .12)]
            else: A(put_(turn('X', 90), gear(.02, .085, .102, 22, .018)), 'steel', m @ move(-.07, -.004, .0), g=g, dense=1.2); A(put_(turn('X', 90), gear(.012, .042, .056, 12, .018)), 'brass', m @ move(.088, -.004, .02) @ turn('Y', 9), g=g, dense=1.2); [A(bolt((x, -.022, z), (0, -1, 0), r), 'rivet', m, g=g) for x, z, r in ((-.07, 0, .018), (.088, .02, .012))]; A(box(w * .8, .004, .012, 0), 'steel', m @ move(0, -.028, -.10), g=g)
    for sx in (-1, 1):                                                       # jacks at the corners
        for sy in (-1, 1):
            m = move(sx * (HX + .10), sy * (HY + .10), 0); A(lathe([(0, 0), (.15, 0), (.15, .018), (.09, .03), (.078, .05), (.078, .27), (.088, .275), (.088, .30), (.05, .305), (0, .305)], 22, .005), 'works2', m, g=g, dense=1.1); A(rod((0, 0, .30), (0, 0, .42), .036, 16), 'chrome', m, g=g); [A(bolt((.122 * math.cos(q), .122 * math.sin(q), .018), (0, 0, 1), .013), 'rivet', m, g=g) for q in np.arange(5) * math.pi * .4 + .3]; A(lathe([(0, 0), (.075, 0), (.075, .02), (.045, .036), (0, .036)], 16, .004, 1), 'brass', move(sx * (HX + .165), sy * (HY + .165), .612), g=g)
            A(tube([(sx * (HX + .17), sy * (HY + .10), .24), (sx * (HX + .27), sy * (HY + .02), .22), (sx * (HX + .26), sy * (HY - .12), .15), (sx * (HX + .19), sy * (HY - .16), .20)], .011, 7, 16), 'rubber', g=g)
    # rail on three sides, clamped to the rim
    ox, oy = HX + .455, HY + .455; path = [(-ox, -oy + .42, 1.02), (-ox, oy, 1.02), (ox, oy, 1.02), (ox, -oy + .42, 1.02)]; A(pipe(path, .024, .26, 12), 'railing', g=g, dense=1.3); A(pipe([(x, y, .81) for x, y, z in path], .014, .26, 8), 'railing', g=g)
    posts = [(s * ox, y, s, 0) for s in (-1, 1) for y in np.linspace(-oy + .42, oy - .42, 4)] + [(x, oy, 0, 1) for x in np.linspace(-ox + .42, ox - .42, 6)]
    for x, y, nx, ny in posts:
        A(lathe([(0, .40), (.026, .40), (.030, .42), (.030, .58), (.019, .60), (.019, .78), (.027, .785), (.027, .835), (.019, .84), (.019, .98), (.032, .99), (.036, 1.02), (.030, 1.052), (0, 1.06)], 10, 0, 1), 'railing', move(x, y, 0), g=g); o = np.array((nx, ny, 0.)); p = np.array((x, y, .49)); m = frame(p, p + UP, o); A(box(.12, .11, .15, .010), 'cast', m @ move(0, .035, 0), g=g); [A(bolt((q, -.02, z), (0, -1, 0), .010), 'rivet', m, g=g) for q in (-.042, .042) for z in (-.045, .045)]
    for x, n in ((-1.9, 4), (1.2, 3)): q = np.linspace(0, n * 2 * math.pi, n * 9); A(tube(np.c_[x + np.linspace(-.15, .15, len(q)), oy + .029 * np.cos(q), 1.02 + .029 * np.sin(q)], .011, 6, len(q)), 'leather', g=g)
    # two desks on the south side: truck dashboards on a bracket and a leg
    for x, q in ((-2.62, 13), (2.62, -13)):
        A.at = move(x, -HY - .80, -.10) @ turn('Z', q); m = 'cream' if x < 0 else 'works2'; g = 'desk'
        A(lathe([(0, .10), (.17, .10), (.17, .12), (.08, .14), (.05, .18), (.045, .66), (.09, .71), (0, .71)], 18, .010), 'iron', g=g); A(beam((0, .06, .60), (0, .52, .56), .12, .07, .01), 'iron', g=g); s = [(-.30, .70), (-.34, .74), (-.33, .80), (.05, .98), (.10, 1.07), (.20, 1.10), (.27, 1.07), (.29, .98), (.24, .74), (.18, .70)]; P = rounded(s, .025, 2, closed=True)
        A(swept([[(X, p[0] * k, .85 + (p[1] - .85) * k) for p in P] for X, k in ((-.52, .90), (-.50, 1.), (.50, 1.), (.52, .90))]), m, g=g, dense=1.2); A(along([(-.47, -.27, .835), (.47, -.27, .835), (.47, .02, .972), (-.47, .02, .972)], [(-.006, 0), (.006, 0), (.006, .008), (-.006, .008)], (0, -.43, .9), loop=True), 'chrome', g=g)
        [A(bolt((s * .521, y, z), (s, 0, 0), .010), 'rivet', g=g) for s in (-1, 1) for y, z in ((-.24, .78), (.18, 1.02), (.18, .76))]
        face = move(0, -.125, .908) @ turn('X', 25.3)
        for gx, gy, gr in ((-.36, .05, .062), (-.20, .05, .062), (-.05, .06, .045), (.06, .06, .045)): gauge(A, face @ move(gx, gy, .004), gr, g)
        for i in range(6): A(lathe([(0, 0), (.013, 0), (.013, .008), (.006, .010), (.005, .035), (.008, .04), (0, .043)], 8, .001, 1), 'chrome', face @ move(-.40 + i * .075, -.085, .003) @ turn('X', 18 if i % 3 else -18), g=g); A(box(.045, .014, .004, .001), 'black', face @ move(-.40 + i * .075, -.118, .002), g=g)
        for i, k in enumerate(('jewel_red', 'marker', 'jewel_green')): A(lathe([(.016, 0), (.014, .010), (0, .016)], 12, .002, 1), k, face @ move(.09 + i * .055, -.085, .004), g='glow')
        if x > 0: u = face @ move(.29, .03, .0); A(rod((0, 0, 0), (0, 0, .13), .022, 12), 'steel', u, g=g); A(put_(move(0, 0, .17), wheel(.165, 3, .012, .040, .028)), 'rubber', u, g=g, dense=1.2)
        else:
            for i in range(3): u = face @ move(.21 + i * .10, .03, 0); A(box(.03, .16, .008, .002), 'black', u @ move(0, 0, .004), g=g); lean = (-22, 14, 24)[i]; A(put_(turn('X', lean), rod((0, 0, 0), (0, 0, .15), .007, 8)), 'steel', u, g=g); A(put_(turn('X', lean) @ move(0, 0, .165), ball(.022, 14, 8)), ('knob_red', 'black', 'cream')[i], u, g=g)
        A(tube([(-.2, .24, .80), (-.3, .36, .60), (-.24, .48, .40), (-.20, .62, .34)], .016, 7, 22), 'rubber', g=g); A(lathe([(0, 0), (.042, 0), (.046, .006), (.046, .095), (.040, .095), (.038, .02), (0, .02)], 18, .004, 1), 'in_cream', move(-.30 if x > 0 else .34, .19, 1.09), g=g)
def platform():
    """Somewhere to stand, lower than the hall's was: its front edge meets the table's south side."""
    keep, start = np.array(A.at), len(A.parts); step(); A.at = keep
    for p in A.parts[start:]:
        p['g'] = 'step'; v = p['v']; v[:, 1] = (v[:, 1] + 3.30) * (1.70 / 2.32) - HY - .52 - .02; v[:, 2] *= .40 / .57
    A.parts[start:] = [p for p in A.parts[start:] if not (p['v'][:, 1].min() > -HY - .56 or 'dash' in p)]
