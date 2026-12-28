"""The sign for the vault's wall and the sign for the road. Metres; front to -Y."""
import math, numpy as np, hall
from hall import *
from hall import A, rnd, sw, put_
from boss_kit import rgb, curve
EYES = dict(plates=np.array([(x, y, z) for x in (-2.5, -.8, .8, 2.5) for y in (-.7, -2.5) for z in (-1.2, .3, .9, 1.6, 2.8)]), sign=np.array([(x, y, z) for x in (-4, -2, 0, 2, 4) for y in (-1.2, -3.5) for z in (-2.6, -1., .8, 2.)] + [(x, -.2, z) for x in (-3.2, 3.2) for z in (-1, 1, 2.4)] + [(0, -.6, -1.5), (-1.5, -.6, 2.6), (1.5, -.6, 2.6)]),
    road=np.array([(14 * math.cos(q), 14 * math.sin(q), z) for q in np.arange(16) * math.pi / 8 for z in (1.7, 6.5, 11)] + [(5 * math.cos(q), 5 * math.sin(q), 1.7) for q in np.arange(12) * math.pi / 6] + [(2.2 * math.cos(q), 2.2 * math.sin(q), z) for q in np.arange(8) * math.pi / 4 for z in (.6, 1.7)] + [(x, y, z) for x in (-2, 0, 2) for y in (-2, 2) for z in (4.2, 6, 7.6, 9, 10.8)]))
def sign():
    """Back against the wall at y = 0, lower edge of the frame at z = 0. Arms at the back, shackles on top for chains."""
    A.at = np.eye(4); n = len(A.parts); hall.sign(); parts = A.parts[n:]; M_ = np.linalg.inv(move(0, 5.22, 4.42) @ turn('X', 7)); keep = []
    for p in parts:
        v = put(M_, p['v'])
        if v[:, 1].max() > .35 or v[:, 2].max() > 1.95 or (p['mat'] == 'iron' and v[:, 2].min() > 1.70): continue             # what tied it to the hall
        v[:, 1] -= .30; p['v'] = v; keep.append(p)
    A.parts[n:] = keep; A.at = np.eye(4); g = 'sign'; hw, high = 2.06, 1.72
    for x in (-1.45, 1.45):
        for z in (.10, 1.60): A(box(.16, .016, .20, .004), 'iron', move(x, -.010, z), g=g); [A(bolt((x + i, -.018, z + j), (0, -1, 0), .013, True), 'rivet', g=g) for i in (-.05, .05) for j in (-.065, .065)]; A(beam((x, -.012, z), (x, -.20, z), .05, .05, .004), 'rusty', g=g)
    for x in (-1.75, 1.75): A(box(.10, .03, .16, .006), 'iron', move(x, -.205, high + .07), g=g); q = np.arange(13) * math.pi / 12; A(tube(np.c_[x + 0 * q, -.205 + .045 * np.cos(q) * 1.0, high + .13 + .075 * np.sin(q)], .012, 8, 14), 'steel', g=g); A(bolt((x, -.222, high + .05), (0, -1, 0), .014), 'rivet', g=g)
def cabinet(m, w, h, d, kind, g='road', round_=.10, trim='steel'):
    """A sheet-metal box with a rolled edge, seams and rivets, both faces alike."""
    q = []; r = min(round_, h / 2 - .001)
    for sx, sz, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for a in np.radians(np.linspace(a0, a0 + 90, 7)): q.append((sx * (w / 2 - r) + r * math.cos(a), sz * (h / 2 - r) + r * math.sin(a)))
    q = np.array(q); mid = np.zeros((1, 2)); f = lambda k, y: np.c_[q[:, 0] * (1 - k / (w / 2)), np.full(len(q), y), q[:, 1] * (1 - k / (h / 2))]
    A(swept(np.swapaxes(np.array([f(.045, -d / 2 + .035), f(.040, -d / 2 - .004), f(.012, -d / 2 - .012), f(0, -d / 2 + .006), f(0, d / 2 - .006), f(.012, d / 2 + .012), f(.040, d / 2 + .004), f(.045, d / 2 - .035)]), 0, 1), closed=False, loop=True), kind, m, g=g)
    nx, nz = max(int(w / .22), 2), max(int(h / .22), 2)                      # faces are thin sheet: they belly a little
    for s in (-1, 1):
        X, Z = np.meshgrid(np.linspace(-w / 2 + .03, w / 2 - .03, nx + 1), np.linspace(-h / 2 + .03, h / 2 - .03, nz + 1)); inside_ = lambda x, z: np.array([max(-(w / 2 - r) - x, x - (w / 2 - r), 0), max(-(h / 2 - r) - z, z - (h / 2 - r), 0)]); P = []
        for x, z in zip(X.ravel(), Z.ravel()):
            e = inside_(x, z); L = np.hypot(*e)
            if L > r - .03: x -= math.copysign(e[0] * (1 - (r - .03) / L), x); z -= math.copysign(e[1] * (1 - (r - .03) / L), z)
            P.append((x, s * (d / 2 - .034 + .012 * math.sin(x * 3.1 + s) * math.cos(z * 4.3)), z))
        A(grid(np.array(P).reshape(nz + 1, nx + 1, 3)), kind, m, g=g, way='none')
        for x in np.arange(-w / 2 + .9, w / 2 - .4, 1.15): A(box(.05, .008, h - .10, .001), kind, m @ move(x, s * (d / 2 - .026), 0), g=g); [A(rivet((x + i, s * (d / 2 - .021), z), (0, s, 0), .008), 'rivet', m, g=g) for i in (-.014, .014) for z in np.arange(-h / 2 + .16, h / 2 - .1, .30)]
    for x in np.arange(-w / 2 + .3, w / 2 - .2, .62):
        for z in (-h / 2, h / 2): A(rivet((x, 0, z), (0, 0, math.copysign(1, z)), .010), 'rivet', m, g=g)
def inset(line, k):
    """A closed line moved inwards by k, evenly spaced."""
    c = np.asarray(line); L = np.r_[0, np.cumsum(np.hypot(*np.diff(np.vstack([c, c[:1]]), axis=0).T))]; n = max(int(L[-1] / .035), 12); t = np.linspace(0, L[-1], n, endpoint=False); c = np.c_[np.interp(t, L, np.r_[c[:, 0], c[0, 0]]), np.interp(t, L, np.r_[c[:, 1], c[0, 1]])]; d = np.roll(c, -1, 0) - np.roll(c, 1, 0); d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]; e = c + np.c_[-d[:, 1], d[:, 0]] * k
    for _ in range(3): e = (np.roll(e, 1, 0) + 2 * e + np.roll(e, -1, 0)) / 4
    return e
def word(m, text, font, high, wide, face, neon, states, d=.5, g='road'):
    """Letters in relief on both faces with a glass tube along the inside of their edge. states: l lit, d dead, f failing."""
    made = [outlines(k, font) for k in text]; size = [np.array((v.min(0), v.max(0))) for v, _, _ in made]; k = high / max(b[1, 1] - b[0, 1] for b in size); gap = .30 * high / 1.; widths = [(b[1, 0] - b[0, 0]) * k for b in size]; gap = .13 * high; fit = (wide - gap * (len(text) - 1)) / sum(widths)
    for s in (-1, 1):
        S_ = m @ (np.eye(4) if s < 0 else turn('Z', 180)); x = -wide / 2
        for (v, f, loops), b, w, st in zip(made, size, widths, states if True else states):
            F = lambda p: (np.asarray(p) - b[0]) * k * (fit, 1) + (x, -high / 2); q = F(v); front = -d / 2 - .035
            A((np.c_[q[:, 0], np.full(len(q), front), q[:, 1]], f), face, S_, g=g, way='none', dense=1.25)
            for line in loops:
                c = F(line); A(swept([[(p[0], front, p[1]), (p[0], -d / 2 + .05, p[1])] for p in c], closed=False, loop=True), 'board_teal', S_, g=g, way='none')
                e = inset(c, .055 * high + .012); p = np.c_[e[:, 0], np.full(len(e), front - .032), e[:, 1]]; cut = 3; p = p[:-cut]          # a tube has two ends
                kind = 'neon_dead' if st == 'd' else neon; A(sw(p, .0165, 6), kind, S_, g={'l': 'neon', 'd': g, 'f': 'fail' if s < 0 else 'fail2'}[st]); [A(rod(e_, e_ + (0, .05, 0), .016, 6), 'black', S_, g=g) for e_ in (p[0], p[-1])]; [A(rod(p[i] + (0, .012, 0), p[i] + (0, .035, 0), .007, 5), 'glassy', S_, g=g, dense=.5) for i in range(8, len(p) - 5, 16)]
            x += w * fit + gap
def road():
    A.at = np.eye(4); g = 'road'
    A(put_(move(0, 0, .14), box(2.1, 1.4, .42, .05, 2)), 'concrete', g=g, dense=.8); A(put_(move(.03, -.02, .42) @ turn('Z', 2), box(1.35, 1.0, .26, .035, 2)), 'concrete', g=g, dense=.8); A(box(.86, .86, .035, .004), 'rusty', move(0, 0, .565), g=g)
    for q in np.arange(8) * math.pi / 4: A(bolt((.35 * math.cos(q) * 1.02, .35 * math.sin(q) * 1.02, .583), (0, 0, 1), .028, True), 'rivet', g=g); A(rod((.357 * math.cos(q), .357 * math.sin(q), .58), (.357 * math.cos(q), .357 * math.sin(q), .66), .012, 8), 'rivet', g=g)
    for k in range(4): c = turn('Z', 45 + 90 * k); A(swept([[(.17, s, .58), (.40, s, .58), (.40, s, .62), (.185, s, .98), (.17, s, .98)] for s in (-.009, .009)]), 'rusty', c, g=g)
    A(lathe([(0, .57), (.19, .57), (.19, 4.05), (.17, 4.07), (.17, 7.4), (.15, 7.42), (.15, 10.25), (.10, 10.30), (0, 10.31)], 22, 0), 'rusty', g=g, dense=.9)
    for z, r in ((4.05, .29), (7.40, .26)): A(lathe([(.15, z - .03), (r, z - .03), (r, z - .003), (.15, z - .003)], 22, .003, 1), 'rusty', g=g); A(lathe([(.15, z + .003), (r, z + .003), (r, z + .03), (.15, z + .03)], 22, .003, 1), 'rusty', g=g); [A(bolt(((r - .05) * math.cos(q), (r - .05) * math.sin(q), z + .03), (0, 0, 1), .02), 'rivet', g=g) for q in np.arange(10) * math.pi / 5]
    a = np.linspace(-1.0, .6, 9); A(swept([[(.196 * math.cos(q), .196 * math.sin(q), z) for q in a] + [(.186 * math.cos(q), .186 * math.sin(q), z) for q in a[::-1]] for z in (1.35, 1.40, 1.93, 1.98)]), 'iron', g=g); A(tube([(.196 * math.cos(q), .196 * math.sin(q), 1.98) for q in a], .008, 5, 24), 'rusty', g=g); A(tube([(.196 * math.cos(q), .196 * math.sin(q), 1.35) for q in a], .008, 5, 24), 'rusty', g=g)
    for z in np.arange(2.7, 9.0, .36):                                        # rungs, none within reach of the ground
        for s in (-1, 1): A(tube([(s * .15, .05, z + (.18 if s > 0 else 0)), (s * .42, .05, z + (.18 if s > 0 else 0)), (s * .43, .05, z + .05 + (.18 if s > 0 else 0))], .013, 6, 8), 'rusty', g=g)
    A(box(.30, .16, .46, .015), 'galv', move(0, -.27, 1.62), g=g); A(box(.26, .015, .40, .006), 'works2', move(0, -.353, 1.62), g=g); A(lathe([(0, 0), (.075, 0), (.075, .04), (.05, .055), (0, .06)], 18, .004), 'glassy', move(0, -.36, 1.70) @ turn('X', 90), g=g); A(box(.03, .05, .14, .005), 'knob_red', move(.18, -.28, 1.66) @ turn('Y', 25), g=g); A(pipe([(0, -.24, 1.38), (0, -.24, .62), (.25, -.60, .56), (.30, -.9, .12)], .024, .10, 8), 'galv', g=g); A(pipe([(0, -.24, 1.84), (0, -.225, 3.0), (0, -.225, 4.36)], .022, .05, 8), 'galv', g=g); [A(box(.12, .02, .03, .002), 'iron', move(0, -.22, z), g=g) for z in (2.3, 3.1, 3.8)]
    # the heads
    top = move(.10, 0, 9.78) @ turn('Y', 1.5); long_ = move(.42, 0, 8.42) @ turn('Y', -1.2); haul_ = move(-.38, 0, 7.02) @ turn('Y', 1.0)
    cabinet(top, 1.95, .82, .46, 'board_cream', round_=.41); word(top, 'THE', 'ROCKEB.TTF', .44, 1.25, 'board_red', 'neon_teal', 'lll', .46)
    cabinet(long_, 4.75, 1.28, .50, 'board_red'); word(long_, 'LONG', 'ROCKEB.TTF', .92, 4.25, 'face_cream', 'neon_red', 'lldl'); cabinet(haul_, 4.75, 1.28, .50, 'board_red'); word(haul_, 'HAUL', 'ROCKEB.TTF', .92, 4.25, 'face_cream', 'neon_red', 'lfll')
    for x in (-.55, .62):                                                     # flat bars tie the boards together, collars hold them on the pole
        for s in (-1, 1): A(beam((x, s * .165, 9.45), (x, s * .165, 4.12), .07, .014, .002, (0, s, 0)), 'rusty', g=g)
    for z in (4.20, 5.40, 6.28, 7.70, 9.22): A(lathe([(.14, z - .05), (.235, z - .05), (.235, z + .05), (.14, z + .05)], 20, .004, 1), 'iron', g=g); [A(beam((-.60, s * .235, z), (.67, s * .235, z), .06, .012, .001, (0, s, 0)), 'iron', g=g) for s in (-1, 1)]; [A(bolt((x, s * .242, z), (0, s, 0), .016), 'rivet', g=g) for x in (-.55, .62, -.27, .27) for s in (-1, 1)]
    # the arrow
    way = curve([(2.55, 9.55), (3.25, 9.62), (3.72, 9.05), (3.78, 8.0), (3.62, 6.9), (3.15, 5.95), (2.45, 5.38), (1.95, 5.16)], 44); d = np.gradient(way, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; side = np.c_[-d[:, 1], d[:, 0]]; hw = np.linspace(.10, .27, len(way)); rim = lambda k, y: np.vstack([np.c_[way[:, 0] + side[:, 0] * (hw * k + (0 if abs(k) == 1 else 0)), np.full(len(way), y), way[:, 1] + side[:, 1] * hw * k]])
    e, t, n = way[-1], d[-1], side[-1]; head = np.array([e + n * .27, e + n * .62 - t * .10, e + t * .95, e - n * .62 - t * .10, e - n * .27]); line = np.vstack([(way + side * hw[:, None]), head, (way - side * hw[:, None])[::-1]]); 
    A(swept([[(p[0], y, p[1]) for y in (-.13, .13)] for p in line], closed=False, loop=True), 'board_teal', g=g, way='none')
    for s in (-1, 1):
        A(grid(np.stack([np.c_[(way + side * (hw * k)[:, None])[:, 0], np.full(len(way), s * .10), (way + side * (hw * k)[:, None])[:, 1]] for k in (-1, 0, 1)], 1)), 'board_teal', g=g, way='none'); h = np.vstack([head, e[None]]); A((np.c_[h[:, 0], np.full(6, s * .10), h[:, 1]], [(5, 0, 1, 2), (5, 2, 3, 4)]), 'board_teal', g=g, way='none')
        A(swept([[(p[0], s * .125, p[1]), (p[0], s * .150, p[1]), (p[0] - q[0], s * .150, p[1] - q[1]), (p[0] - q[0], s * .125, p[1] - q[1])] for p, q in zip(line, np.vstack([side * .022, np.array([n, n, -t, -n, -n]) * .022, -side[::-1] * .022]))], loop=True), 'board_cream', g=g)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(way, axis=0).T))]; spots = [np.array((np.interp(u, L, way[:, 0]), np.interp(u, L, way[:, 1]))) for u in np.arange(.12, L[-1], .235)] + [e + t * u for u in (.12, .35, .58)] + [e + n * j * .30 + t * .08 for j in (-1, 1)]
        for i, p in enumerate(spots):
            m = move(p[0], s * .10, p[1]) @ turn('X', 90 if s < 0 else -90); A(lathe([(.040, 0), (.036, .03), (.024, .035)], 9, 0, 1), 'brass', m, g=g); dead = (i * 7 + 3) % 5 < 2; A(lathe([(.022, .03), (.045, .07), (.050, .105), (.035, .14), (0, .152)], 9, .004, 1), 'bulb_dead' if dead else 'bulb', m, g=g if dead else 'bulbs' if i % 3 else 'fail' if s < 0 else 'fail2')
    for a, b in (((2.75, 8.7), (3.62, 8.75)), ((2.75, 8.1), (3.62, 7.9)), ((1.95, 7.2), (3.55, 7.15)), ((1.95, 6.65), (3.2, 6.2)), ((.9, 9.8), (2.65, 9.58)), ((1.55, 5.75), (2.75, 5.66))): A(beam((a[0], 0, a[1]), (b[0], 0, b[1]), .06, .05, .006), 'rusty', g=g)
    # the lower boards
    low = move(-.18, 0, 5.83) @ turn('Y', -.8); cabinet(low, 3.5, .62, .52, 'board_cream', round_=.06)
    for s in (-1, 1):
        S_ = low @ (np.eye(4) if s < 0 else turn('Z', 180)); [A(letters(w_, 'impact.ttf', .32, .06, 0., wd), c, S_ @ move(x, -.195, -.16), g=g, dense=1.2) for w_, x, wd, c in (('DIESEL', -1.10, 1.02, 'letter_red'), ('EATS', .06, .74, 'board_teal'), ('BUNKS', 1.10, .98, 'letter_red'))]
    rail = move(-.10, 0, 4.80) @ turn('Y', .6); cabinet(rail, 3.1, .98, .50, 'galv', round_=.05)
    for s in (-1, 1):
        S_ = rail @ (np.eye(4) if s < 0 else turn('Z', 180)); X, Z = np.meshgrid(np.linspace(-1.47, 1.47, 9), np.linspace(-.41, .41, 4)); A(grid(np.stack([X, 0 * X - .232, Z], -1)), 'panel_light', S_, g='panel', way='none'); [A(beam((-1.48, -.244, z), (1.48, -.244, z), .02, .018, .002), 'steel', S_, g=g) for z in (-.40, -.02, .02, .40)]; [A(beam((x, -.240, -.41), (x, -.240, .41), .016, .014, .001), 'steel', S_, g=g) for x in (-.74, 0, .74)]
        for text, z, xs in (('STILL', .06, -.62), ('OPEN', -.36, -.46)):
            for i, k in enumerate(text): fallen = k == 'P'; A(letters(k, 'impact.ttf', .30, .012, 0.), 'black', S_ @ move(xs + i * .30 + (.02 if fallen else 0), -.262, z + (-.045 if fallen else 0)) @ turn('Y', 19 if fallen else rnd.uniform(-1.5, 1.5)), g=g, dense=1.2)
    # cables that somebody tied up in a hurry, and a nest of wire at the meter
    for p in ([(.05, -.20, 6.45), (.5, -.30, 6.15), (1.2, -.29, 6.35), (1.6, -.27, 6.42)], [(-.55, -.24, 9.4), (-.9, -.30, 9.1), (-.75, -.31, 7.9), (-.62, -.29, 7.72)], [(1.9, .24, 7.75), (2.3, .30, 7.6), (2.9, .16, 7.5), (3.5, .10, 7.6)], [(-1.5, .2, 6.38), (-1.75, .26, 5.9), (-1.6, .24, 5.4), (-1.35, .2, 5.28)]): A(tube(p, .014, 6, 20), 'rubber', g=g)
    tyre_ = __import__('rooms').tyre(); A(tyre_, 'tyre', move(-.78, -.78, .50) @ turn('Z', 14) @ turn('X', 74), g=g, dense=.7)
PLATES = [('KENNEL', 'tin_mustard'), ('CREW', 'tin_cream'), ('GARAGE', 'tin_red'), ('WORKSHOP', 'tin_teal')]
def plates():
    """Four nameplates, 1.8 x .4: back at y = 0, lower edge at z = 0, each in a group of its own. They lie one above the other here only to be looked at."""
    for k, (text, tone) in enumerate(PLATES):
        g = 'plate' + str(k); A.at = move(0, 0, k * .62); w, h = 1.8, .40; n = 48; x = np.linspace(-w / 2 + .03, w / 2 - .03, n * 2 + 1); y = -.050 + .006 * np.where(np.arange(len(x)) % 4 < 2, 1, -1)
        A(grid(np.array([np.c_[x, y, 0 * x + z] for z in (.03, h - .03)])), 'sheet', g=g, way='none', dense=1.2)
        for z in (.02, h - .02): A(angle_iron((-w / 2, -.035, z), (w / 2, -.035, z), .04, .005, (0, 1, 0)), 'rusty', g=g); A(box(w, .008, .040, .002), 'rusty', move(0, -.064, z), g=g)
        for s in (-1, 1):
            A(box(.04, .010, h, .002), 'rusty', move(s * (w / 2 - .02), -.062, h / 2), g=g)
            for z in (.02, h - .02): A(box(.10, .008, .10, .002), 'rusty', move(s * (w / 2 - .035), -.071, z + (.02 if z < .1 else -.02)), g=g); [A(rivet((s * (w / 2 - .035) + i, -.075, z + (.02 if z < .1 else -.02) + j), (0, -1, 0), .008), 'rivet', g=g) for i in (-.03, .03) for j in (-.03, .03)]
            A(box(.09, .010, .20, .003), 'iron', move(s * .62, -.006, h / 2), g=g); A(beam((s * .62, -.008, h / 2), (s * .62, -.045, h / 2), .04, .05, .003), 'rusty', g=g)      # held off the wall
        made = [outlines(q, 'ROCKEB.TTF') for q in text]; box_ = [np.array((v.min(0), v.max(0))) for v, _, _ in made]; scale = .225 / max(b[1, 1] - b[0, 1] for b in box_); wide = [(b[1, 0] - b[0, 0]) * scale for b in box_]; gap = .028; fit = min(1.15, (1.58 - gap * (len(text) - 1)) / sum(wide)); x0 = -(sum(wide) * fit + gap * (len(text) - 1)) / 2
        for i, ((v, f, loops), b, wd) in enumerate(zip(made, box_, wide)):       # cut letters on the sheet, one of them hanging a little
            m = move(x0 + wd * fit / 2, 0, h / 2) @ turn('Y', 3.5 if i == len(text) - 2 else rnd.uniform(-.6, .6)); F = lambda p: (np.asarray(p) - b[0]) * scale * (fit, 1) - (wd * fit / 2, .1125); q = F(v); A((np.c_[q[:, 0], np.full(len(q), -.088), q[:, 1]], f), tone, m, g=g, way='none', dense=1.5)
            for line in loops: c = F(line); A(swept([[(p[0], -.088, p[1]), (p[0], -.050, p[1])] for p in c], closed=False, loop=True), tone, m, g=g, way='none')
            x0 += wd * fit + gap
    A.at = np.eye(4)
def stage(L, plane, plain):
    plane([(-60, -60, 0), (60, -60, 0), (60, 60, 0), (-60, 60, 0)], plain('sand', '7a664a', .9)); import bpy; w = bpy.data.worlds.new('dusk'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = rgb('3a4a66'); w.node_tree.nodes['Background'].inputs[1].default_value = .55; bpy.context.scene.world = w; s = L('SUN', (0, 0, 20), 'ffd0a0', 3.2, .02, (5, 14, 11))
