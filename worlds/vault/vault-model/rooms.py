"""The four doors, the lift, the lines along the walls and what people left here."""
from hall import *
from hall import A, rnd
def flat(x0, z0, x1, z1, y): return np.array([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], float), [(0, 1, 2, 3)]
def hood(x, z, g, reach=.34):
    """A shop lamp on a bent arm over a sign."""
    A(lathe([(0, 0), (.05, 0), (.05, .02), (0, .03)], 14, .004, 1), 'iron', move(x, 0, z) @ turn('X', 90), g=g); A(pipe([(x, -.01, z), (x, -reach * .6, z + .10), (x, -reach, z + .02), (x, -reach, z - .03)], .012, .08, 8), 'iron', g=g)
    m = move(x, -reach, z - .02) @ turn('X', 180 - 16); A(lathe([(0, 0), (.028, 0), (.03, .04), (.06, .07), (.115, .115), (.118, .122), (.105, .118), (.05, .075), (0, .06)], 22, .004, 1), 'enamel_green', m, g=g, dense=1.2); A(lathe([(0, .125), (.028, .115), (.034, .09), (.02, .065)], 12, .002, 1), 'lamp_warm', m, g='glow')

def garage():
    g = 'doors'; A.at = wall(NE); w, h = 1.4, 2.75; low = .30
    z = [low + .08]; rows = []
    while z[-1] < h: z.append(z[-1] + .118)
    for a in z[:-1]: rows += [(a, .13), (a + .022, .098), (a + .059, .088), (a + .096, .098)]
    A(grid(np.array([[(x, y, q) for x in (-w + .05, -.45, .45, w - .05)] for q, y in rows])), 'shutter', g=g, way='room', dense=1.3)
    A(box(2 * w - .1, .05, .11, .008), 'shutter', move(0, .10, low + .055), g=g, dense=1.3); A(box(2 * w - .12, .06, .04, .01), 'rubber', move(0, .10, low - .005), g=g)
    A(flat(-w, 0, w, low + .05, .40), 'spill', g='glow', way='room')
    for x in (-.55, .55): A(tube([(x - .09, .075, low + .06), (x - .09, .03, low + .06), (x + .09, .03, low + .06), (x + .09, .075, low + .06)], .010, 7, 14), 'steel', g=g)
    for s in (-1, 1):
        A(swept([[(s * (w - .10), .03, q), (s * (w + .02), .03, q), (s * (w + .02), .045, q), (s * (w - .10), .045, q)] for q in (0, h)]), 'steel', g=g)
        A.at = wall(NE) @ move(s * (w + .30), -.13, .62); q = np.linspace(0, math.pi, 13)                       # half a tyre as a buffer
        A(swept([[(math.cos(a) * r * .28, -math.sin(a) * r * .30, y) for r, y in ((.72, -.10), (1, -.115), (1.04, -.06), (1.05, .06), (1, .115), (.72, .10))] for a in q]), 'tyre', g=g, dense=1.2); [A(box(.022, .03, .20, .004), 'tyre', move(1.055 * .28 * math.cos(a), -1.055 * .30 * math.sin(a), 0) @ turn('Z', -math.degrees(a) + 90), g=g) for a in np.linspace(.15, math.pi - .15, 13)]; [A(bolt((x, -.05, y), (0, -1, 0), .022), 'rivet', g=g) for x in (-.24, .24) for y in (0,)]; A.at = wall(NE)
    P = [(-.02, 2.84), (-.40, 2.84), (-.46, 2.92), (-.46, 3.18), (-.36, 3.30), (-.02, 3.30)]
    A(swept([[(x, a, b) for a, b in rounded(P, .05, 3)] for x in (-1.62, 1.62)]), 'orange', g=g, dense=1.2)
    for x in (-1.62, -.54, .54, 1.62): A(swept([[(x + o, a * 1.03, b + (.012 if b > 3 else -.012)) for a, b in rounded(P, .05, 3)] for o in (-.022, .022)]), 'iron', g=g); [A(rivet((x, -.475, b), (0, -1, 0), .014), 'rivet', g=g) for b in (2.98, 3.12)]
    A(put_(turn('Y', 90), gear(.05, .15, .175, 18, .03)), 'steel', move(1.66, -.24, 3.07), g=g); A(chain((1.675, -.40, 3.07), (1.675, -.40, .95), .012), 'steel', g=g, dense=.5); A(chain((1.675, -.08, 3.07), (1.675, -.08, .95), .012), 'steel', g=g, dense=.5); q = np.linspace(0, math.pi, 7); A(chain((1.675, -.40, .95), (1.675, -.24, .80), .012), 'steel', g=g, dense=.5); A(chain((1.675, -.24, .80), (1.675, -.08, .95), .012), 'steel', g=g, dense=.5)
    A(box(1.92, .03, .42, .012), 'enamel_green', move(0, -.50, 3.58), g=g, dense=1.6); A(along([(-.92, -.52, 3.40), (.92, -.52, 3.40), (.92, -.52, 3.76), (-.92, -.52, 3.76)], [(-.006, 0), (.006, 0), (.006, .008), (-.006, .008)], (0, -1, 0), loop=True), 'letter_cream', g=g)
    A(letters('GARAGE', 'ROCKEB.TTF', .235, .02, .003, 1.56), 'letter_cream', move(0, -.515, 3.462), g=g, dense=1.8); [A(beam((x, -.02, 3.62), (x, -.49, 3.62), .04, .04), 'iron', g=g) for x in (-.7, .7)]; [A(bolt((x, -.517, z), (0, -1, 0), .012), 'rivet', g=g) for x in (-.89, .89) for z in (3.43, 3.73)]
    A.at = wall(NE) @ move(0, -.5, 0); [hood(x, 3.86, g, .30) for x in (-.55, .55)]

def kennel():
    g = 'doors'; A.at = wall(NW); w, h = .80, 2.3; n = 7
    for (z0, z1) in ((.05, 1.12), (1.15, 2.26)):
        for i in range(n):
            a, b = -w + .02 + (2 * w - .04) * i / n, -w + .02 + (2 * w - .04) * (i + 1) / n; mid = (a + b) / 2; cuts = [(z0, z1)]
            if z0 < 1 and abs(mid) < .30: cuts = [(.68, z1)]
            if z0 > 1 and abs(mid) < .30: cuts = [(z0, 1.42), (1.90, z1)]
            for p, q in cuts: A(box(b - a - .008, .05, q - p, .008), 'wood', move(mid, .07 + rnd.uniform(-.006, .006), (p + q) / 2), g=g, dense=1.3)
        for z in (z0 + .12, z1 - .12):                                         # strap hinges, forged to a point
            if z0 > 1 or z > .7 or True: A(swept([[(x, .040, z - k), (x, .024, z - k), (x, .024, z + k), (x, .040, z + k)] for x, k in ((-w - .02, .045), (-w + .3, .038), (w * .55, .022), (w * .62, .040), (w * .72, .004))]) if not (z < .3) else swept([[(x, .040, z - k), (x, .024, z - k), (x, .024, z + k), (x, .040, z + k)] for x, k in ((-w - .02, .045), (-w + .2, .04), (-.36, .028), (-.31, .004))]), 'iron', g=g, dense=1.2); [A(rivet((x, .024, z), (0, -1, 0), .015), 'rivet', g=g) for x in (-.70, -.55, -.38) + ((-.05, .25) if z > .3 else ())]; A(rod((-w - .02, .0, z - .07), (-w - .02, .0, z + .07), .022, 12), 'iron', g=g)
    A(along([(-.30, .035, .06), (.30, .035, .06), (.30, .035, .68), (-.30, .035, .68)], [(-.02, 0), (.03, 0), (.03, .03), (-.02, .03)], (0, -1, 0), loop=True), 'iron', g=g, dense=1.2)
    P = rounded([(-.27, .05), (.27, .05), (.27, .62), (.18, .655), (-.18, .655), (-.27, .62)], .06, 3, closed=True); A(swept([[(x, .055 - y, z) for x, z in P] for y in (0, .02)]), 'rubber', g=g, dense=1.6); A(box(.5, .03, .05, .006), 'steel', move(0, .035, .625), g=g)
    A(flat(-.31, 1.40, .31, 1.92, .16), 'spill', g='glow', way='room'); A(along([(-.32, .03, 1.40), (.32, .03, 1.40), (.32, .03, 1.92), (-.32, .03, 1.92)], [(-.03, 0), (.03, 0), (.03, .03), (-.03, .03)], (0, -1, 0), loop=True), 'iron', g=g, dense=1.2); [A(rod((x, .07, 1.40), (x, .07, 1.92), .012, 8), 'iron', g=g) for x in (-.2, -.1, 0, .1, .2)]
    A(beam((.56, .02, 1.02), (.56, .02, 1.30), .09, .02, .004), 'iron', g=g); A(rod((.40, -.01, 1.2), (.78, -.01, 1.2), .014, 10), 'steel', g=g); A(ball(.026, 12, 8), 'steel', move(.40, -.01, 1.2), g=g)
    A(box(1.5, .05, .40, .012), 'wood_dark', move(0, -.13, 3.05), g=g, dense=1.6); A(letters('KENNEL', 'COOPBL.TTF', .235, .028, .004, 1.22), 'letter_white', move(0, -.155, 2.94), g=g, dense=1.8); [A(chain((x, -.13, 3.25), (x, -.02, 3.62), .012), 'iron', g=g) for x in (-.66, .66)]
    A.at = wall(NW); hood(0, 3.62, g, .36)
    p = 'props'; A(lathe([(0, .012), (.10, .012), (.125, .05), (.135, .085), (.145, .085), (.165, .0), (0, 0)], 24, .008), 'enamel_blue', move(1.28, -.55, .0), g=p, dense=1.6); A(lathe([(0, .055), (.124, .055)], 20, 0, 1), 'water', move(1.28, -.55, 0), g=p, way='none', dense=1.5)
    A(lathe([(0, .012), (.10, .012), (.125, .05), (.135, .085), (.145, .085), (.165, .0), (0, 0)], 24, .008), 'steel', move(1.62, -.42, .0), g=p, dense=1.6); r2 = np.random.default_rng(2); [A(ball(r2.uniform(.012, .02), 7, 5), 'kibble', move(1.62 + r2.uniform(-.09, .09), -.42 + r2.uniform(-.09, .09), .058), g=p) for _ in range(40)]
    X, Y = np.meshgrid(np.linspace(-.62, .62, 30), np.linspace(-.36, .36, 20)); d = (np.abs(X / .62) ** 4 + np.abs(Y / .36) ** 4) ** .25; Z = .05 + .09 * np.clip((d - .55) / .3, 0, 1) ** 1.5 * np.clip((1.02 - d) / .14, 0, 1) + .014 * np.sin(X * 17 + Y * 9) * np.cos(Y * 21 - X * 5) + .01 * np.sin(X * 31 - Y * 12); Z[d >= 1] = 0; k = np.minimum(1, 1 / np.maximum(d, 1e-6)); A(grid(np.dstack([X * k, Y * k, Z])), 'blanket', move(-1.72, -.62, 0) @ turn('Z', 6), g=p, way='room', dense=1.5)
    A(chain((1.02, -.03, 1.35), (1.10, -.05, .9), .010), 'steel', g=p); A(tube([(1.02, -.04, 1.35), (.96, -.09, .9), (1.06, -.10, .55), (1.13, -.07, .95), (1.02, -.05, 1.33)], .010, 6, 26), 'leather', g=p); A(tube([(1.02, .0, 1.33), (1.02, -.05, 1.31), (1.02, -.07, 1.35)], .008, 6, 8), 'steel', g=p)

def crew():
    g = 'doors'; A.at = wall(WEST); P = lambda w, z0, z1, r: rounded([(-w, z0), (w, z0), (w, z1), (-w, z1)], r, 6, closed=True)
    A(flat(-.72, 0, .72, 2.35, .06), 'cream', g=g, way='room', dense=1.0)
    a, b, c_ = P(.58, .20, 2.20, .26), P(.53, .25, 2.15, .24), P(.50, .28, 2.12, .22)
    A(swept([[(x, y, z) for x, z in Q] for Q, y in ((a, .06), (a, -.03), (b, -.045), (b, .06))], caps=False), 'iron', g=g, dense=1.2)
    A(swept([[(x, y, z) for x, z in Q] for Q, y in ((P(.51, .27, 2.13, .24), .05), (P(.51, .27, 2.13, .24), -.02), (P(.48, .30, 2.10, .22), -.045), (P(.40, .38, 2.02, .16), -.045), (P(.385, .395, 2.005, .15), -.030))]), 'cream', g=g, dense=1.5)
    for z in (.72, 1.18): A(box(.72, .02, .05, .006), 'cream', move(0, -.036, z), g=g)
    m = move(0, -.03, 1.66) @ turn('X', 90); A(lathe([(.13, 0), (.19, 0), (.19, .03), (.175, .04), (.14, .04), (.13, .02)], 28, .005, 1, full=True), 'brass', m, g=g, dense=1.5); [A(bolt((.165 * math.cos(q), .165 * math.sin(q), .04), (0, 0, 1), .010), 'brass', m, g=g) for q in np.arange(8) * math.pi / 4]; A(lathe([(.135, .012), (0, .022)], 24, 0, 1), 'eye', m, g='glow')
    m = move(0, -.03, 1.12) @ turn('X', 90); A(lathe([(0, 0), (.06, 0), (.05, .03), (.03, .04), (.03, .12), (0, .12)], 16, .004), 'steel', m, g=g); A(put_(m @ move(0, 0, .15), wheel(.17, 4, .014, .035, .035)), 'orange', g=g, dense=1.6)
    for s in (-1, 1):
        for z in (.55, 1.2, 1.85):
            A(box(.05, .06, .07, .01), 'iron', move(s * .625, -.045, z), g=g); A(rod((s * .60, -.06, z), (s * .60, -.10, z), .028, 12), 'steel', g=g); A(put_(move(s * .60, -.095, z) @ turn('Y', s * 18), box(.035, .025, .24, .008)), 'orange', move(0, 0, 0), g=g, dense=1.3)
    A(box(1.25, .30, .10, .012), 'tread', move(0, -.18, .05), g=g)
    A(box(1.02, .13, .34, .02), 'iron', move(0, -.08, 2.84), g=g); A(flat(-.47, 2.71, .47, 2.97, -.149), 'lightbox', g=g, way='room', dense=2.); A(letters('CREW', 'STENCIL.TTF', .185, .008, 0, .78), 'black', move(0, -.150, 2.748), g=g, dense=1.5)
    p = 'props'; A(box(1.05, .03, .14, .008), 'wood', move(1.62, -.02, 1.75), g=p, dense=1.3)      # hooks, a jacket, a cap
    for x in (1.2, 1.48, 1.76, 2.04): A(tube([(x, -.03, 1.74), (x, -.12, 1.70), (x, -.13, 1.78)], .010, 6, 9), 'brass', g=p)
    T, U = np.linspace(0, 1, 26), np.linspace(-1, 1, 34); rows = []
    for t in T:
        half = .06 + .13 * min(1, (t / .2)) ** .6 + .04 * t; row = []
        for u in U: fold = .022 * math.sin(u * 9 + 3 * t) * t + .014 * math.sin(u * 17 - 5 * t) * t; row.append((1.48 + half * u + .01 * math.sin(7 * t), -.13 - .085 * math.sqrt(max(1 - u * u, 0)) * (.6 + .5 * t) - fold, 1.76 - .86 * t + .012 * math.sin(u * 8) * t))
        rows.append(row)
    A(grid(np.array(rows)), 'canvas', g=p, way='room', dense=1.4); [A(tube([(1.48 + s * .15, -.13, 1.70), (1.48 + s * .27, -.15, 1.52), (1.48 + s * .325, -.17, 1.26), (1.48 + s * .30, -.21, 1.04)], [.060, .064, .056, .046], 12, 16, lobes=3), 'canvas', g=p, dense=1.4) for s in (-1, 1)]; A(tube([(1.42, -.15, 1.77), (1.48, -.22, 1.73), (1.55, -.15, 1.77)], .022, 8, 10), 'sheep', g=p)
    A(lathe([(.105, 0), (.112, .03), (.10, .075), (.05, .105), (0, .11)], 20, .01), 'canvas', move(2.04, -.17, 1.74) @ turn('X', 60), g=p); A(tube([(1.76, -.13, 1.75), (1.70, -.12, 1.45), (1.80, -.13, 1.40), (1.80, -.13, 1.72)], .009, 6, 20), 'leather', g=p)

def workshop():
    g = 'doors'; A.at = wall(EAST); A(flat(-.95, 0, .95, 2.45, .40), 'spill_cold', g='glow', way='room')
    x0 = -.16; w, z0, z1, y = 1.08, .05, 2.56, -.13                               # a sliding fire door, not quite shut
    A(box(2 * w, .06, z1 - z0, .006), 'grey', move(x0, y, (z0 + z1) / 2), g=g, dense=1.3)
    for a, b, c, d in ((-w, z0, w, z0), (-w, z1, w, z1), (-w, 1.22, w, 1.22), (-w, z0, -w, z1), (w, z0, w, z1), (0, 1.22, 0, z1)): A(beam((x0 + a * .955, y - .045, b + (.05 if b == z0 else -.05 if b == z1 else 0) * (a != c)), (x0 + c * .955, y - .045, d + (.05 if d == z0 else -.05 if d == z1 else 0) * (a != c)), .10, .03, .006), 'grey', g=g, dense=1.3)
    for a, b in ((-1, 1), (1, -1)): A(beam((x0 + a * .95, y - .036, .12), (x0 + b * .95, y - .036, 1.17), .06, .012, .003), 'grey', g=g, dense=1.2)
    for x in np.linspace(-.95, .95, 9): [A(rivet((x0 + x, y - .062, z), (0, -1, 0), .014), 'rivet', g=g) for z in (z0 + .05, 1.22, z1 - .05)]
    for z in np.linspace(.25, 2.4, 9): [A(rivet((x0 + x, y - .062, z), (0, -1, 0), .014), 'rivet', g=g) for x in (-w * .955, w * .955)]
    for x in (-.50, .50):
        c = x0 + x; A(flat(c - .30, 1.52, c + .30, 2.16, y - .034), 'wired', g='glow', way='room'); A(along([(c - .31, y - .04, 1.51), (c + .31, y - .04, 1.51), (c + .31, y - .04, 2.17), (c - .31, y - .04, 2.17)], [(-.025, 0), (.025, 0), (.025, .025), (-.025, .025)], (0, -1, 0), loop=True), 'iron', g=g, dense=1.2); [A(rod((c + i, y - .045, 1.52), (c + i, y - .045, 2.16), .006, 6), 'iron', g=g) for i in (-.1, .1)]
    A(box(4.3, .05, .10, .008), 'iron', move(.25, -.07, 2.80), g=g); A(box(4.3, .10, .014, .003), 'steel', move(.25, -.12, 2.745), g=g)
    for x in (-.75, .75):
        A(box(.09, .02, .36, .008), 'steel', move(x0 + x, y - .03, 2.66), g=g); A(put_(turn('X', 90), lathe([(0, 0), (.075, 0), (.085, .008), (.075, .014), (.075, .04), (.085, .046), (0, .05)], 22, .002, 1)), 'steel', move(x0 + x, -.095, 2.83), g=g); A(bolt((x0 + x, -.165, 2.83), (0, -1, 0), .02), 'rivet', g=g); [A(bolt((x0 + x, y - .042, z), (0, -1, 0), .013), 'rivet', g=g) for z in (2.52, 2.60)]
    A(put_(turn('X', 90), lathe([(0, 0), (.09, 0), (.09, .008), (.07, .014), (.09, .02), (.09, .03), (0, .03)], 22, .002, 1)), 'steel', move(2.25, -.12, 2.95), g=g); A(tube([(x0 + w, -.14, 2.5), (1.6, -.14, 2.98), (2.25, -.14, 3.04)], .006, 5, 10), 'steel', g=g); A(rod((2.335, -.14, 2.95), (2.335, -.14, 1.45), .006, 6), 'steel', g=g); [A(rod((2.335, -.14, z), (2.335, -.14, z + .10), .075, 20), 'iron', g=g) for z in (1.02, 1.13, 1.24)]; A(rod((2.335, -.14, .98), (2.335, -.14, 1.46), .012, 8), 'steel', g=g)
    A(tube([(x0 + .86, y - .06, 1.0), (x0 + .86, y - .13, 1.02), (x0 + .86, y - .13, 1.36), (x0 + .86, y - .06, 1.38)], .014, 8, 16), 'steel', g=g)
    for z in (3.10, 3.36): A(rod((-1.15, -.16, z), (1.15, -.16, z), .013, 8), 'rusty', g=g)
    A(letters('WORKSHOP', 'impact.ttf', .27, .016, .002, 1.95), 'letter_steel', move(0, -.172, 3.095), g=g, dense=1.8); [A(beam((x, 0, 3.23), (x, -.16, 3.23), .03, .30), 'rusty', g=g) for x in (-1.1, 1.1)]
    A(rod((-1.02, -.07, 3.04), (1.02, -.07, 3.04), .016, 10), 'tube_cold', g='glow'); A(box(2.2, .07, .03, .004), 'iron', move(0, -.05, 3.01), g=g); hood(0, 3.72, g, .40)

def lift():
    g = 'south'; A.at = wall(S); w, h, deep = 1.25, 2.6, 1.55
    x = np.linspace(-w + .02, w - .02, 61); y = deep - .03 - .02 * (np.arange(61) % 4 < 2); A(grid(np.array([np.c_[x, y, 0 * x + z] for z in (0, h)])), 'sheet', g=g, way='room', dense=.8)
    for s in (-1, 1): q = np.linspace(.12, deep - .05, 37); A(grid(np.array([np.c_[s * (w - .03 - .02 * (np.arange(37) % 4 < 2)), q, 0 * q + z] for z in (0, h)])), 'sheet', g=g, way='room', dense=.8)
    A(box(2 * w - .06, deep - .1, .03, .004), 'tread', move(0, deep / 2 + .05, .015), g=g, dense=1.)
    A(lathe([(0, 0), (.16, 0), (.16, .03), (0, .05)], 20, .006), 'iron', move(0, .8, h - .06), g=g); A(lathe([(.13, 0), (.08, -.05), (0, -.065)], 18, 0, 1), 'lamp_warm', move(0, .8, h - .05), g='glow', way='none')
    n, y = 11, -.03; X = np.linspace(-w + .06, w * .58, n)                        # the scissor gate, partly pushed aside
    for i in range(n): A(box(.024, .02, h - .16, .003), 'orange', move(X[i], y, h / 2), g=g, dense=.9); A(put_(turn('X', 90), lathe([(0, 0), (.028, 0), (.028, .02), (0, .02)], 12, .002, 1)), 'steel', move(X[i], y - .0, h - .06), g=g)
    for i in range(n - 1):
        for j in range(5): a, b = .16 + j * .44, .16 + (j + 1) * .44; A(beam((X[i], y - .014, a), (X[i + 1], y - .014, b), .018, .005, 0), 'orange', g=g, dense=.7); A(beam((X[i], y - .020, b), (X[i + 1], y - .020, a), .018, .005, 0), 'orange', g=g, dense=.7)
        if i: [A(rivet((X[i], y - .024, .16 + j * .44), (0, -1, 0), .009), 'rivet', g=g, dense=.7) for j in range(6)]
    A(box(2 * w, .05, .03, .003), 'steel', move(0, y, h - .035), g=g); A(tube([(X[-1] + .02, y - .02, 1.0), (X[-1] + .06, y - .07, 1.02), (X[-1] + .06, y - .07, 1.24), (X[-1] + .02, y - .02, 1.26)], .012, 8, 14), 'steel', g=g)
    A(box(.17, .09, .34, .012), 'green2', move(1.68, -.05, 1.28), g=g, dense=1.4); [A(lathe([(.034, 0), (.034, .012), (.024, .014), (.022, .026), (0, .03)], 16, .003, 1), k, move(1.68, -.095, z) @ turn('X', 90), g=g, dense=1.6) for z, k in ((1.36, 'cream'), (1.25, 'knob_red'))]; A(pipe([(1.68, -.03, 1.45), (1.68, -.03, 4.0)], .014, .05, 8), 'steel', g=g)
    A(box(2.5, .04, .46, .012), 'sheet_cream', move(0, -.10, 3.16), g=g, dense=1.4); A(letters('UP TO THE STOP', 'ROCKB.TTF', .19, .016, .002, 2.16), 'letter_red', move(0, -.125, 3.06), g=g, dense=1.6); [A(beam((x, 0, 3.2), (x, -.09, 3.2), .05, .05), 'iron', g=g) for x in (-1.0, 1.0)]; hood(-.7, 3.62, g, .34); hood(.7, 3.62, g, .34)

SIGNS = [('longhaul', -1.05, 2.62, 1.55, .62, -3), ('lastgas', .95, 2.72, 1.05, .78, 2), ('dog', 1.98, 1.72, .62, .78, -4), ('miles', -2.12, 1.62, .78, 1.0, 1.5)]
def corner():
    g = 'props'; A.at = wall(SW)
    for name, x, z, w, h, q in SIGNS:
        m = move(x, -.035, z) @ turn('Y', q); P = rounded([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], .05, 3, closed=True); v, f = swept([[(a, y, b) for a, b in P] for y in (0, -.006)]); A((v, f), 'road_' + name, m, g=g, dense=1.6); [A(bolt((0, -.006, s * (h / 2 - .07)), (0, -1, 0), .013), 'rivet', m, g=g) for s in (-1, 1)]
    # a bench seat out of a truck, on timber
    X = np.linspace(-.72, .72, 61)
    def cushion(rows, m):
        P = np.array([[(x * (1 - .012 * (k in (0, len(rows) - 1))), y + (-.016 * abs(math.cos(x * 13.1)) ** .5 + .016) * ny, z + (-.018 * abs(math.cos(x * 13.1)) ** .5 + .018) * -nz) for x in X] for k, (y, z, ny, nz) in enumerate(rows)]); v, f = grid(P); A((v, f), 'vinyl', m, g=g, way='room', dense=1.7)
        for s in (0, -1): A((P[:, s], [tuple(range(len(rows)))]), 'vinyl', m, g=g, way='none')
    c = move(.10, -.52, 0)
    cushion([(.22, .34, 0, 0), (.24, .44, 0, 1), (.18, .505, 0, 1), (-.02, .52, 0, 1), (-.22, .515, 0, 1), (-.31, .48, 1, 1), (-.335, .42, 1, 0), (-.32, .34, 0, 0)], c)
    cushion([(.30, .46, 0, 0), (.16, .50, 0, 0), (.165, .60, 1, 0), (.20, .80, 1, 0), (.245, 1.0, 1, 0), (.275, 1.08, 1, 1), (.32, 1.10, 0, 1), (.38, 1.06, 0, 0), (.36, .46, 0, 0)], c)
    A(box(1.40, .56, .05, .006), 'iron', c @ move(0, -.04, .315), g=g); [A(box(.10, .56, .29, .008), 'wood', c @ move(x, -.04, .145), g=g) for x in (-.5, .5)]; [A(beam((x, .30, .3), (x, .37, 1.0), .05, .02), 'iron', c, g=g) for x in (-.6, .6)]
    X2, Y2 = np.meshgrid(np.linspace(0, 1, 26), np.linspace(0, 1, 34)); prof = curve([(-.36, .30), (-.352, .44), (-.31, .515), (-.20, .55), (.05, .555), (.13, .59), (.16, .75), (.22, 1.0), (.28, 1.125), (.36, 1.11), (.40, .9)], 34); Q = np.dstack([-.60 + X2 * .46 + .02 * np.sin(Y2 * 7), prof[:, 0][:, None] - .012 - .010 * np.sin(X2 * 19 + Y2 * 5) - .006 * np.sin(X2 * 41), prof[:, 1][:, None] + .008 + .008 * np.sin(X2 * 15 + Y2 * 11)]); A(grid(Q), 'blanket', c, g=g, way='room', dense=1.5)
    # crate with the radio set, mugs, a lamp
    t = move(1.35, -.62, 0) @ turn('Z', -8); [A(box(.80, .022, .115, .004), 'wood', t @ move(0, y, .08 + i * .128), g=g, dense=1.2) for i in range(4) for y in (-.27,)]; [A(box(.022, .52, .115, .004), 'wood', t @ move(x, 0, .08 + i * .128), g=g, dense=1.1) for i in range(4) for x in (-.39, .39)]; [A(box(.118, .56, .022, .004), 'wood', t @ move(-.345 + i * .138, 0, .54), g=g, dense=1.4) for i in range(6)]; [A(box(.04, .04, .5, .004), 'wood', t @ move(x, -.245, .27), g=g) for x in (-.35, .35)]
    r = t @ move(-.08, .06, .551); A(box(.50, .26, .27, .018), 'green2', r @ move(0, 0, .145), g=g, dense=1.8); A(box(.47, .012, .24, .008), 'iron', r @ move(0, -.134, .145), g=g, dense=1.8); f = r @ move(0, -.141, .145) @ turn('X', 90)
    A((np.array([(-.21, .02, .003), (.03, .02, .003), (.03, .095, .003), (-.21, .095, .003)]), [(0, 1, 2, 3)]), 'radio_dial', f, g='glow', way='none'); A(along([(-.215, .015, 0), (.035, .015, 0), (.035, .10, 0), (-.215, .10, 0)], [(-.005, 0), (.005, 0), (.005, .008), (-.005, .008)], loop=True), 'chrome', f, g=g)
    for x, y, q in ((-.17, -.055, .028), (-.09, -.055, .028), (-.01, -.055, .020), (.06, -.055, .020)): A(lathe([(q, 0), (q, .012), (q * .8, .022), (0, .024)], 16, .002, 1), 'black', f @ move(x, y, 0), g=g, dense=1.6); A(box(.003, q * .8, .002, 0), 'cream', f @ move(x, y + q * .4, .024), g=g)
    for i in range(9): A(rod((.10, -.08 + i * .021, .0), (.205, -.08 + i * .021, .0), .004, 6), 'black', f, g=g)
    A(box(.055, .035, .085, .012), 'black', t @ move(.27, -.16, .60), g=g, dense=1.6); A(tube([(.27, -.16, .575), (.34, -.21, .565), (.22, -.23, .565), (.12, -.17, .57), (.10, -.10, .62)], .007, 6, 60, ribs=26, deep=.35), 'rubber', t, g=g); A(rod((-.28, .14, .78), (-.36, .18, 1.62), .004, 6), 'steel', t, g=g)
    for x, y, k, a in ((.30, .07, 'in_cream', 40), (.14, -.20, 'enamel_blue', 200)): mug(t @ move(x, y, .551) @ turn('Z', a), k, g)
    A(lathe([(0, 0), (.09, 0), (.10, .02), (.085, .05), (.05, .06), (.045, .08), (0, .08)], 20, .006), 'orange', t @ move(.30, .19, .551), g=g); A(lathe([(.042, .08), (.055, .13), (.052, .19), (.032, .235), (.030, .27)], 18, .004, 1), 'lamp_warm', t @ move(.30, .19, .551), g='glow', way='none'); A(put_(t @ move(.30, .19, .63), cage(.066, .22, 4)), 'steel', g=g); A(tube([(.24, .19, .75), (.23, .19, .95), (.30, .19, 1.0), (.37, .19, .95), (.36, .19, .75)], .005, 6, 18), 'steel', t, g=g)
    A(box(.24, .17, .035, .004), 'leather', t @ move(-.08, .06, .84) @ turn('Z', 12), g=g, dense=1.6); A(box(.22, .16, .03, .003), 'paper', t @ move(-.07, .05, .872) @ turn('Z', -7), g=g, dense=1.6)
    A.at = wall(SW) @ move(-1.55, -.42, 0); A(put_(turn('X', 78), tyre()), 'tyre', move(.0, .12, .50), g=g, dense=1.2); A(put_(turn('X', 90) @ turn('Y', 0), tyre()), 'tyre', move(-.62, -.35, .115) @ turn('X', -90), g=g, dense=1.2); A(box(.46, .20, .22, .02), 'knob_red', move(-.62, -.35, .345), g=g, dense=1.5); A(tube([(-.75, -.35, .45), (-.75, -.35, .53), (-.49, -.35, .53), (-.49, -.35, .45)], .010, 7, 14), 'steel', g=g); [A(box(.05, .012, .06, .003), 'steel', move(x, -.456, .39), g=g) for x in (-.75, -.49)]
def tyre():
    parts = [lathe([(.30, -.09), (.33, -.105), (.345, -.112), (.355, -.102), (.40, -.106), (.41, -.114), (.46, -.112), (.495, -.09), (.505, 0), (.495, .09), (.46, .112), (.33, .105), (.30, .09), (.29, 0), (.30, -.09)], 32, 0, 1, full=True)]
    for k in range(32): a = k * math.pi / 16; parts.append(put_(turn('Z', math.degrees(a)) @ move(.503, 0, .05 if k % 2 else -.05) @ turn('X', 25 if k % 2 else -25), box(.024, .05, .10, .004)))
    return merge(*parts)
def mug(m, k, g): A(lathe([(0, 0), (.040, 0), (.043, .006), (.043, .09), (.0395, .092), (.038, .02), (0, .018)], 18, .003, 1), k, m, g=g, dense=1.8); A(lathe([(0, .075), (.039, .075)], 14, 0, 1), 'coffee', m, g=g, way='none'); A(tube([(.041, 0, .075), (.068, 0, .07), (.066, 0, .03), (.041, 0, .022)], .0055, 6, 10), k, m, g=g)

def power():
    g = 'south'; A.at = wall(SE)
    A(box(1.9, .85, .16, .03), 'concrete', move(-.35, -.62, .08), g=g); A(box(.70, .46, .40, .03), 'green2', move(-.60, -.62, .50), g=g, dense=1.3); A(box(.62, .30, .26, .03, taper=(.94, .8)), 'green2', move(-.60, -.62, .82), g=g, dense=1.3); A(box(.80, .54, .14, .02), 'iron', move(-.60, -.62, .24), g=g)
    for i in range(4): x = -.84 + i * .16; A(tube([(x, -.78, .84), (x, -.90, .86), (x, -.95, .74), (x, -.93, .62)], .030, 9, 10), 'rusty', g=g); A(bolt((x, -.62, .95), (0, 0, 1), .024), 'brass', g=g); A(tube([(x, -.62, .97), (x + .05, -.50, 1.04), (-.30, -.45, .98)], .007, 5, 9), 'rubber', g=g)
    A(pipe([(-.90, -.94, .62), (-.30, -.94, .62), (-.15, -.94, .62), (-.15, -.94, 1.3), (-.15, -.20, 1.5), (-.15, -.20, 4.1)], .05, .14, 12), 'rusty', g=g); A(put_(turn('Y', 90), lathe([(0, 0), (.24, 0), (.26, .02), (.26, .07), (.20, .075), (.19, .05), (.07, .05), (.06, .10), (0, .10)], 32, .006, 1)), 'orange', move(-1.08, -.62, .56) @ turn('Z', 180), g=g, dense=1.2)
    A(put_(turn('Y', 90), lathe([(0, 0), (.16, 0), (.20, .03), (.20, .24), (.16, .28), (.05, .30), (0, .30)], 26, .02)), 'cream', move(-.20, -.62, .52), g=g, dense=1.2); A(lathe([(0, 0), (.30, 0), (.33, .03), (.33, .95), (.24, 1.08), (.06, 1.12), (0, 1.12)], 32, .03), 'cream', move(1.10, -.50, .10), g=g, dense=1.2); [A(lathe([(.332, z), (.345, z), (.345, z + .04), (.332, z + .04)], 32, .003, 1), 'iron', move(1.10, -.50, .10), g=g) for z in (.15, .80)]; [A(rod((1.10 + .26 * math.cos(q), -.50 + .26 * math.sin(q), 0), (1.10 + .26 * math.cos(q), -.50 + .26 * math.sin(q), .15), .03, 8), 'iron', g=g) for q in (.8, 2.4, 4, 5.5)]
    A(pipe([(.10, -.62, .52), (.45, -.62, .52), (.45, -.30, .52), (.45, -.14, 1.45), (2.2, -.14, 1.45)], .038, .1, 10), 'railing', g=g); A(pipe([(1.10, -.50, 1.2), (1.10, -.14, 1.62), (1.10, -.14, 3.9)], .045, .12, 10), 'railing', g=g)
    for x, k in ((.75, 'knob_red'), (1.45, 'orange'), (1.95, 'knob_red')):
        A(pipe([(x, -.14, 1.45), (x, -.14, 2.55), (x, -.02, 2.75)], .032, .1, 10), ('railing', 'copper', 'rusty')[int(x * 2) % 3], g=g); A(lathe([(0, -.07), (.055, -.07), (.055, -.05), (.045, 0), (.055, .05), (.055, .07), (0, .07)], 16, .006), 'cast', move(x, -.14, 1.85), g=g); A(rod((x, -.14, 1.85), (x, -.27, 1.85), .012, 8), 'steel', g=g); A(put_(move(x, -.29, 1.85) @ turn('X', 90), wheel(.095, 4, .010, .022, .015)), k, g=g, dense=1.4); gauge(A, move(x + .17, -.19, 2.22) @ turn('X', 90), .06, g); A(rod((x, -.14, 2.22), (x + .17, -.14, 2.22), .010, 8), 'brass', g=g)
    for x in (.55, 1.65): A(box(.05, .06, .05, .006), 'iron', move(x, -.08, 1.45), g=g)
    A(box(.60, .16, .85, .015), 'green', move(-1.95, -.08, 1.65), g=g, dense=1.3); [A(box(.045, .05, .10, .006), 'black', move(-2.13 + i * .12, -.175, 1.85) @ turn('X', 25), g=g) for i in range(4)]; gauge(A, move(-2.06, -.165, 1.50) @ turn('X', 90), .055, g); gauge(A, move(-1.84, -.165, 1.50) @ turn('X', 90), .055, g); [A(pipe([(x, -.07, 2.07), (x, -.07, 4.1)], .014, .05, 7), 'steel', g=g) for x in (-2.12, -2.02, -1.88)]

def lines():
    """Pipes, tray and cables along the walls, with brackets, joints and drops."""
    g = 'lines'; A.at = np.eye(4)
    def corner(r, k): a = math.radians(45 * k + 22.5 + 90); return np.array((r / math.cos(math.pi / 8) * math.cos(a), r / math.cos(math.pi / 8) * math.sin(a), 0))
    for r, z, rad, kind in ((W - .20, 3.96, .070, 'railing'), (W - .17, 3.78, .040, 'rusty'), (W - .30, 4.09, .030, 'copper')):
        pts = [corner(r, k) + (0, 0, z) for k in range(0, 8)]; a, b = pts[0], pts[7]; pts = [a + (b - a) * .10] + pts + [b + (a - b) * .10]; pts[0] = a + (b - a) * (.16 if rad > .05 else .12); pts[-1] = b + (a - b) * (.16 if rad > .05 else .12); n_ = np.array((0, .5, 0)); pts = [pts[0] + n_] + pts + [pts[-1] + n_]; A(pipe(pts, rad, .16 if rad > .05 else .1, 14 if rad > .05 else 9), kind, g=g, dense=1.1)
        for k in range(7):
            p, q = corner(r, k), corner(r, k + 1); d = (q - p) / np.linalg.norm(q - p); m = frame(p + (0, 0, z), q + (0, 0, z), (0, 0, 1)); L = np.linalg.norm(q - p)
            for t in ((.28, .72) if rad > .05 else (.5,)): A(put_(m @ move(0, 0, L * t), lathe([(rad, -.035), (rad * 1.75, -.035), (rad * 1.75, -.004), (rad * 1.6, 0), (rad * 1.75, .004), (rad * 1.75, .035), (rad, .035)], 14, 0, 1)), 'cast', g=g); [A(bolt(put(m, [[rad * 1.4 * math.cos(e), rad * 1.4 * math.sin(e), L * t + .035]])[0], d, .012), 'rivet', g=g) for e in np.arange(6) * math.pi / 3] if rad > .05 else None
    for k in range(1, 8):
        A.at = wall(k)
        for x in (-2.2, -1.0, 1.0, 2.2): A(box(.05, .34, .045, .004), 'iron', move(x, -.17, 3.66), g=g); A(box(.05, .02, .56, .004), 'iron', move(x, -.012, 3.86), g=g); A(tube([(x, -.13, 3.94), (x, -.17, 4.045), (x, -.23, 4.045), (x, -.275, 3.94), (x, -.27, 3.68)], .008, 5, 14), 'steel', g=g); A(beam((x, -.02, 3.46), (x, -.30, 3.64), .03, .012, .002, (1, 0, 0)), 'iron', g=g)
    for k in (0, 2, 3, 5, 6):                                                        # drops beside the ribs, with valves
        A.at = turn('Z', 45 * k + 22.5); y = W / math.cos(math.pi / 8) - .36; s = 1 if k % 2 else -1; x = s * .33
        A(pipe([(x, y + .02, 3.96), (x, y, 3.6), (x, y, .75), (x + s * .1, y - .02, .35), (x + s * .1, y, -.05)], .034, .1, 10), ('railing', 'rusty', 'copper')[k % 3], g=g)
        z = 1.35 + .12 * k % .4; A(lathe([(0, -.09), (.06, -.09), (.06, -.07), (.044, -.05), (.052, 0), (.044, .05), (.06, .07), (.06, .09), (0, .09)], 12, 0), 'cast', move(x, y, z), g=g); A(rod((x, y, z), (x, y - .14, z), .012, 8), 'steel', g=g); A(put_(move(x, y - .16, z) @ turn('X', 90), wheel(.10, 5, .010, .022, .015)), 'knob_red' if k % 2 else 'orange', g=g, dense=1.4)
        for q in (.95, 2.5): A(box(.13, .035, .035, .005), 'iron', move(x, y + .02, q), g=g)
    for k in range(1, 7):                                                            # tray with cables on the vault's lower edge
        A.at = wall(k); s = [(-.46, 4.30), (-.46, 4.24), (-.64, 4.24), (-.64, 4.30), (-.632, 4.30), (-.632, 4.248), (-.468, 4.248), (-.468, 4.30)]
        A(swept([[(x * (1 - .0), y, z) for y, z in s] for x in (-HALF + .32, HALF - .32)]), 'iron', g=g, dense=.8); [A(beam((x, -.55, 4.24), (x, -.42, 4.62), .025, .008, 0), 'iron', g=g, dense=.7) for x in (-1.8, 0, 1.8)]
        for i, r in enumerate((.018, .012, .016, .010)): X = np.linspace(-HALF + .15, HALF - .15, 15); A(tube(np.c_[X, -.49 - .035 * i + .008 * np.sin(X * 3 + i * 2 + k), np.full(15, 4.25 + r) + .006 * np.sin(X * 5 + i)], r, 6, 30), ('rubber', 'cable_red', 'rubber', 'cable_yellow')[i], g=g, dense=.7)
    # a big duct of thin sheet from the north-west to the south-east, under the vault
    for k, z in ((WEST, 5.35), (EAST, 5.35)):
        A.at = wall(k); r = .24; y = -1.02; A(swept([[(x, y + (r + b) * math.cos(a), z + (r + b) * math.sin(a)) for a in np.arange(20) * math.pi / 10] for x, b in [(q + d, e) for q in np.linspace(-2.25, 2.25, 9) for d, e in ((-.012, 0), (-.006, .012), (.006, .012), (.012, 0))]]), 'galv', g=g, dense=.9)
        for x in (-1.5, 0, 1.5): q = np.linspace(-.3, math.pi + .3, 13)[::-1]; A(swept([[(x + o, y - (r + .014 + i) * math.cos(a), z - (r + .014 + i) * math.sin(a)) for o, i in ((-.02, 0), (.02, 0), (.02, .005), (-.02, .005))] for a in q]), 'iron', g=g); [A(rod((x, y + s * .25, z), (x, y + s * .22, z + (.95 if s < 0 else .62)), .007, 6), 'steel', g=g, dense=.6) for s in (-1, 1)]
        for s in (-1, 1): A(put_(turn('Y', 90), lathe([(.24, 0), (.30, 0), (.30, .03), (.24, .03)], 20, .003, 1)), 'galv', move(s * 2.26, y, z), g=g); A(tube([(s * 2.27, y, z), (s * 2.5, y + .1, z + .2), (s * 2.66, y + .4, z + .5)], .235, 16, 26, ribs=13, deep=.10), 'galv', g=g, dense=.8)
        x = .75; A(box(.42, .10, .26, .008), 'galv', move(x, y - .25, z - .05), g=g); [A(box(.38, .035, .006, 0), 'iron', move(x, y - .305, z - .14 + i * .036) @ turn('X', 30), g=g) for i in range(6)]

def everything():
    for f in (shell, ribs, crown, way_out, sign, slab, table, step, garage, kennel, crew, workshop, lift, corner, power, lines):
        n = A.triangles(); m = len(A.parts); A.at = np.eye(4); f(); [p.update(src=f.__name__) for p in A.parts[m:]]; print(f.__name__, A.triangles() - n, flush=True)
    print('all', A.triangles()); return A
