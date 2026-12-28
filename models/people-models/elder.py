"""The Elder's dress: a long hide dress, a beaded cape over the shoulders, strings of beads and what holds up her hair."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from woman import *
from steel import packed
DRESSED = dict(tone=srgb('4d3526'), dark=srgb('271a13'), pale=srgb('8a6b50')); CAPED = dict(tone=srgb('6b4d36'), dark=srgb('3a281c'), pale=srgb('a88c6c'))
GOWN = Trunk([(.30, .270, -.226, .290), (.45, .254, -.198, .264), (.65, .230, -.162, .218), (.80, .208, -.128, .170), (.90, .202, -.126, .160), (.97, .190, -.118, .160), (1.03, .172, -.096, .162), (1.08, .152, -.074, .164), (1.13, .142, -.064, .170), (1.20, .146, -.066, .178), (1.25, .154, -.075, .186), (1.30, .162, -.086, .202), (1.34, .166, -.094, .210), (1.38, .168, -.100, .176), (1.42, .170, -.102, .134)], 2.2)
def gown_weights(p):
    x, y, z = p.T; w = her_weights(p); leg = smooth(1.0, .84, z); near = .035 + .035 * smooth(.50, .80, z); r = smooth(-near, near, x); knee = smooth(.60, .40, z) * .60; w = {b: k * (1 - leg) for b, k in w.items()}; return w | {'Bip01 R Thigh': leg * r * (1 - knee), 'Bip01 L Thigh': leg * (1 - r) * (1 - knee), 'Bip01 R Calf': leg * r * knee, 'Bip01 L Calf': leg * (1 - r) * knee}
def cape_weights(p):
    a = np.abs(p[:, 0]); r = p[:, 0] > 0; arm = smooth(.17, .29, a) * smooth(1.26, 1.36, p[:, 2]); w = {b: k * (1 - arm) for b, k in her_weights(p).items()}
    for S, m in (('R', r), ('L', ~r)): w[f'Bip01 {S}UpArmTwistBone'] = arm * m * .6; w[f'Bip01 {S} UpperArm'] = arm * m * .4
    return w

COLOURS = [srgb(h) for h in ('c9b48c', '7c2f1d', '2b5559', '1d1714', 'b07a35')]
def beadwork(c, rows, pattern, y0, size=.0042):
    """Small beads sewn on in rows; pattern(row, column) gives the colour of each."""
    j = np.floor((c.y - y0) / size); inside = (j >= 0) & (j < rows); i = np.floor(c.x / size); u, v = c.x / size - i - .5, (c.y - y0) / size - j - .5; up = np.clip(1 - (u / .5) ** 2 * .9 - (v / .46) ** 2, 0, 1) ** .5; r = rng(c.seed + 7).random((int(rows) + 1, int(i.max()) + 2)); which = pattern(j, i).astype(int); tone = np.array(COLOURS)[np.clip(which, 0, 4)] * (.75 + .45 * r[np.clip(j, 0, rows).astype(int), i.astype(int)])[..., None]; lost = r[np.clip(j, 0, rows).astype(int), i.astype(int)] < .012; m = inside & (up > .05) & ~lost; m = blur(m.astype(float), .6)
    c.height += .0016 * up * inside * ~lost; c.colour[:] = mix(mix(c.colour, c.colour * .35, inside * 1.), tone, m); c.rough[:] = c.rough * (1 - m) + .34 * m

def gown_chart():
    a = Atlas(2048); c = Chart(1.08, 1.345, 1.355 / 2048, 301); px = c.px; s = c.x / c.wide; t = c.y / c.high; warp = folds(c.shape, .085 / px, 302, 88, .5, 1.3); f = .016 * warp * smooth(.18, .65, t) + .004 * folds(c.shape, .045 / px, 305, 80, .8) * smooth(.45, .25, t) + .006 * np.exp(-((t - .29) / .04) ** 2) * folds(c.shape, .032 / px, 309, 86); c.height += f
    m = [stitches(c, c.wide * k + .004 * noise(c.shape, .2 / px, 310 + i), seed=311 + i) for i, k in enumerate((.25, .75))] + [stitches(c, c.high - .016, along='u', seed=315)]; hide(c, **DRESSED, seed=320, dirt=.85 * smooth(.62, 1.02, t + .05 * noise(c.shape, .06 / px, 321)) + .2 * smooth(.3, .1, t)); [sinew(c, *q) for q in m]
    # a painted border: a line of hills with suns over them, worn
    u = c.x / .112; hill = np.abs((u % 1) - .5) * 2; y = c.high - c.y; line = (np.abs(y - .055 - .045 * (1 - hill)) < .0032) | (np.abs(y - .043) < .0026); sun_ = np.hypot(((u + .5) % 1 - .5) * .112, y - .098) < .0085; rub = smooth(-1.1, .3, fbm(c.shape, .02 / px, 330, 5)); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('b89d78'), c.colour.shape), blur(line.astype(float), 1.1) * rub * .75); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('8c3d20'), c.colour.shape), blur(sun_.astype(float), 1.1) * rub * .9)
    a.put(c, gap=3); c.slow = blur(f, .006 / px).astype(np.float32); return a, {'gown': c}

def cape_chart(c):
    f = .005 * folds(c.shape, .06 / c.px, 341, 86, .5) * smooth(.45, .8, c.y / c.high); c.height += f; hide(c, **CAPED, seed=342, dirt=.25 + 0 * c.y)
    beadwork(c, 13, lambda j, i: np.where((j == 0) | (j == 12), 3, np.where(np.abs((i % 14) - 7) + np.abs(j - 6) < 3, 1, np.where(np.abs((i % 14) - 7) + np.abs(j - 6) < 6, 2, 0))), .006); beadwork(c, 7, lambda j, i: np.where((j == 0) | (j == 6), 3, np.where((i + j) % 8 < 3, 4, np.where((i - j) % 8 < 2, 1, 0))), c.high - .060)
    m = stitches(c, c.high - .012, along='u', seed=343); sinew(c, *m); return f
def belt_chart(c): leather(c, **DARK, seed=c.seed); beadwork(c, 1000, lambda j, i: np.where(((i - 7) ** 2 < 2) | (np.abs(np.abs((j % 16) - 8) - np.abs(i - 7)) < 1.1), np.where(j % 32 < 16, 1, 4), np.where(np.abs(i - 7) > 5.5, 3, 2)), 0.)
def strand_chart(c): g = noise(c.shape, .0014 / c.px, c.seed, 84, 40); lock = noise(c.shape, .009 / c.px, c.seed + 1, 80, 12); c.height += .0005 * g + .0016 * lock; c.colour[:] = np.broadcast_to(srgb('9a917c'), (*c.shape, 3)) * np.clip(.80 + .26 * g + .20 * lock, .12, 1.7)[..., None]; c.rough[:] = .55
def wood_chart(c): g = noise(c.shape, .0025 / c.px, c.seed, 90, 14); c.height += .0004 * g; c.colour[:] = np.broadcast_to(srgb('5c4129'), (*c.shape, 3)) * (1 + .22 * g)[..., None]; c.rough[:] = .6

def elder_gear():
    k = {}
    def chart(name, high, wide, draw): c = Chart(high, wide, PX, 400 + len(k) * 29); r = draw(c); c.slow = blur(r, .004 / PX).astype(np.float32) if r is not None else None; k[name] = c
    chart('cape', .36, 1.18, cape_chart); chart('belt', .60, .063, belt_chart); chart('cord', .60, .012, lambda c: cord_chart(c, c.seed)); chart('thong', .60, .012, lambda c: leather(c, srgb('6b4a2e'), srgb('38251a'), srgb('9c7a55'), c.seed)); chart('fringe', .20, .05, lambda c: fringe_chart(c, c.seed)); chart('bone', .20, .06, lambda c: bone_chart(c, c.seed)); chart('strand', .60, .10, strand_chart); chart('legging', .40, .22, lambda c: hide(c, srgb('4a3222'), srgb('251811'), srgb('7d6044'), c.seed, dirt=.35 * c.y / c.high)); chart('wrap_r', .285, .36, lambda c: wrap_chart(c, c.seed, 1)); k['wrap_l'] = k['wrap_r']; chart('wood', .20, .03, wood_chart); chart('pouch', .17, .15, lambda c: pouch_chart(c, c.seed)); chart('feather', .24, .045, lambda c: feather_chart(c, c.seed, srgb('6d5a48'), srgb('1b1512'))); chart('feather2', .24, .045, lambda c: feather_chart(c, c.seed, srgb('cfc4ae'), srgb('5a2a18')))
    for n, tone in (('bead_blue', '2f5d62'), ('bead_red', '7c2f1d'), ('bead_clay', '9a7a52'), ('bead_bone', 'c9b896')):
        def bead(c, tone=tone): g = fbm(c.shape, .006 / PX, c.seed, 4); c.height += .00025 * g; c.colour[:] = np.broadcast_to(srgb(tone), (*c.shape, 3)) * (1 + .22 * g)[..., None]; c.rough[:] = .42 + .1 * np.clip(g, -1, 1)
        chart(n, .06, .04, bead)
    return packed(2048, k), k

ANGLES = np.radians([-90, -60, -35, 0, 35, 60, 90])
RINGS = [[(0, -.076, 1.545), (.043, -.070, 1.553), (.068, -.048, 1.566), (.080, -.020, 1.568), (.072, .014, 1.552), (.045, .046, 1.525), (0, .060, 1.505)],
    [(0, -.106, 1.48), (.09, -.112, 1.49), (.15, -.092, 1.528), (.17, -.030, 1.556), (.145, .032, 1.528), (.085, .095, 1.465), (0, .118, 1.455)],
    [(0, -.116, 1.39), (.13, -.125, 1.40), (.222, -.114, 1.455), (.265, -.045, 1.516), (.228, .030, 1.462), (.128, .160, 1.40), (0, .182, 1.395)],
    [(0, -.118, 1.27), (.155, -.128, 1.28), (.288, -.118, 1.345), (.350, -.048, 1.474), (.292, .030, 1.362), (.158, .178, 1.30), (0, .222, 1.265)]]
def cape_points(phi, t):
    """phi goes round from the back over the right shoulder; t from the neck to the hem."""
    q = (phi + np.pi) % (2 * np.pi) - np.pi; left = np.abs(q) > np.pi / 2; q = np.where(left, np.where(q > 0, np.pi - q, -np.pi - q), q); full = np.concatenate([-np.pi - ANGLES[1:4][::-1], ANGLES, np.pi - ANGLES[3:6][::-1]]); rings = []
    for r in RINGS: r = np.array(r); m = r * [-1, 1, 1]; rings.append(curve(np.c_[full, np.concatenate([m[1:4][::-1], r, m[3:6][::-1]])], q))
    k = np.array([0, .30, .62, 1.]); R = np.stack(rings); d = np.gradient(R, k, axis=0); i = np.clip(np.searchsorted(k, t) - 1, 0, 2); h = k[i + 1] - k[i]; u = ((t - k[i]) / h)[..., None]; h = h[..., None]; g = np.indices(t.shape); a, b, da, db = R[i, g[0], g[1]], R[i + 1, g[0], g[1]], d[i, g[0], g[1]], d[i + 1, g[0], g[1]]
    P = a * (2 * u ** 3 - 3 * u ** 2 + 1) + da * h * (u ** 3 - 2 * u ** 2 + u) + b * (3 * u ** 2 - 2 * u ** 3) + db * h * (u ** 3 - u ** 2); P[..., 0] *= np.where(left, -1, 1); return P

def on_head(p): return {'Bip01 Head': 1.}
def elder_pieces():
    cloth, g = kept('gown', gown_chart, gown_chart, stitches, sinew); a, k = kept('elder', elder_gear, elder_gear, strand_chart, wrap_chart, cape_chart, belt_chart, beadwork, wood_chart, bone_chart, cord_chart, fringe_chart, pouch_chart, feather_chart, stitches, sinew); out = []
    d = Piece('dress', 'gown'); c = g['gown']; rows, cols = 90, 129; S, T = np.meshgrid(np.linspace(0, 1, cols), np.linspace(0, 1, rows)); phi = -np.pi / 2 - 2 * np.pi * S; Z = 1.40 + (.32 - 1.40) * T; Z -= .02 * T ** 6 * np.sin(phi * 2); P = GOWN.ring(phi, Z, .002); N = grid_normals(P); P += N * (sample(c.slow, T * (c.shape[0] - 1), S * (c.shape[1] - 1)) * smooth(0, .02, S) * smooth(1, .98, S))[..., None]; d.sheet(P, cloth, c, gown_weights, rolled=('bottom',), thick=.004); out.append(d)
    k['legging'].slow = np.zeros(k['legging'].shape, np.float32); legs = trousers(a, {(s, h): k['legging'] for s in (1, -1) for h in ('outer', 'inner')}, Hers, 'leggings', fine=.5); legs.skin = 'gear'; out.append(legs)
    out.append(shin_wraps(a, k, HerShin, .400, .150)); m = Piece('cape', 'gear'); c = k['cape']; rows, cols = 26, 121; S, T = np.meshgrid(np.linspace(0, 1, cols), np.linspace(0, 1, rows)); phi = -np.pi / 2 - 2 * np.pi * S; P = cape_points(phi, T); N = grid_normals(P); P += N * (.003 + sample(c.slow, T * (c.shape[0] - 1), S * (c.shape[1] - 1)) * smooth(0, .03, S) * smooth(1, .97, S) + .006 * np.sin(phi * 11 + 1) * T ** 3)[..., None]; m.sheet(P, a, c, cape_weights, rolled=('top', 'bottom'), thick=.004); fringe(m, a, k['fringe'], P[-2] - N[-2] * .002, (0, 0, -1), N[-2] * [1, 1, .2], .105, cape_weights, .0125, .0095, 5); out.append(m)
    b = Piece('belt', 'gear'); q = np.linspace(np.pi / 2, np.pi / 2 - 2 * np.pi, 81); z = 1.085 + 0 * q; path = GOWN.ring(q, z, .008); strap(b, path, (GOWN.ring(q, z, .05) - GOWN.ring(q, z, 0)) / .05 + [0, 0, .15], .060, .004, a, k['belt'], her_weights); f = GOWN.ring(np.array(np.pi / 2), 1.085, .017)
    for s, l in ((-.012, .26), (.010, .31), (.0, .20)):
        def hangs(p): return gown_weights(p * [.6, 1, 1])
        e = spline([f + [s, 0, .01], f + [s * 1.5, .006, -.05], f + [s * 2.2, .004, -l * .6], f + [s * 2.6, .010, -l]], 14)[0]; b.tube(e, .0028, a, k['cord'], hangs, 6); bead(b, a, k['bead_red' if s < 0 else 'bead_blue'], e[-1], (0, 0, 1), .0075, hangs); bead(b, a, k['bead_bone'], e[-1] + [0, 0, -.014], (0, 0, 1), .0065, hangs)
    out.append(b)
    n = Piece('beads', 'gear')
    for low, mix_, size in ((1.375, ('bead_red', 'bead_clay', 'bead_clay'), .0058), (1.315, ('bead_blue', 'bead_bone', 'bead_clay', 'bead_bone'), .0066)):
        half = [(0, low), (.045, low + .022), (.080, low + .085), (.088, 1.50), (.074, 1.548)]; right = []
        for x, z in half: phis = np.linspace(-np.pi / 2, np.pi / 2, 181); ts = np.linspace(0, 1, 60); A, B = np.meshgrid(phis, ts); C = cape_points(A, B); D = np.where(C[..., 1] > -.03, np.hypot(C[..., 0] - x, C[..., 2] - z), 9); right.append(C[np.unravel_index(D.argmin(), D.shape)] + [0, .009, .002])
        right.append(np.array([.045, -.074, 1.566])); right.append(np.array([0, -.084, 1.560])); loop = np.array(right + [p * [-1, 1, 1] for p in right[-2:0:-1]] + right[:1]); path, long = spline(loop, 400); n.tube(path[::4], .0016, a, k['cord'], cape_weights, 5, caps=False); step = size * 2.05; count = int(long / step)
        for j in range(count): i = int(j / count * 399); bead(n, a, k[mix_[j % len(mix_)]], path[i], path[min(i + 1, 399)] - path[i - 1 if i else 0], size, as_one(cape_weights, path[i]), 1.5)
        e = path[0]; w = as_one(cape_weights, e)
        for j in (-1, 0, 1) if low < 1.35 else (0,): n.turned(e + [j * .017, .004, -.006 + .004 * abs(j)], e + [j * .021, .010, -.062 + .012 * abs(j)], [(0, .003), (.08, .0055), (.4, .0042), (.8, .0050), (.95, .0035), (1, 0)], a, k['bone'], w, 9)
    out.append(n); h = Piece('hair', 'gear'); bun = np.array([0, -.090, 1.782]); face = np.array([0, -.74, .67]); up = np.array([0, .67, .74]); ac = np.array([1., 0, 0]); q = np.linspace(0, 1, 90); turn = q * 2 * np.pi * 2.6; rad = .037 * (1 - q) ** .8 + .004; coil = bun + (np.cos(turn) * rad)[:, None] * ac + (np.sin(turn) * rad)[:, None] * up + (.004 + .030 * q)[:, None] * face; h.tube(coil, .0175 - .004 * q, a, k['strand'], on_head, 12)
    bun = bun + face * .018
    for s, tilt in ((1, .035), (-1, .020)): h.turned(bun + [-.105 * s, -.012 * s, .045 + tilt], bun + [.095 * s, .010 * s, -.012 - tilt * .3], [(0, .0010), (.03, .0052), (.10, .0040), (.6, .0032), (.95, .0020), (1, 0)], a, k['wood'], on_head, 9); e = bun + [-.100 * s, -.012 * s, .042 + tilt]; bead(h, a, k['bead_red' if s > 0 else 'bead_bone'], e, (1, 0, -.4), .0085, on_head)
    root = bun + [.040, -.010, .000]; feather(h, a, k['feather2'], root, root + [.055, -.030, -.165], .030, (.8, -.4, .2), on_head, .012); feather(h, a, k['feather'], root + [.004, -.012, 0], root + [.030, -.055, -.150], .026, (.7, -.6, .2), on_head, .012); bead(h, a, k['bead_blue'], root + [.004, -.002, -.008], (.3, -.1, -1), .0072, on_head)
    out.append(h); return out, cloth, a

if __name__ == '__main__':
    from stage import *
    clear(); ps, cloth, a = elder_pieces(); studio((2000, 1000), samples=32); mats = {'gown': surface('gown', cloth), 'gear': surface('elder', a)}; who = Person('elder'); body = who.shapes[[r['role'].startswith('armor') for r in who.shapes].index(True)]
    show_all(ps, who, body, mats, 'e', poses=('stand', 'fwalk1', 'sit', 'fwalk2', 'arms'), only=sys.argv[sys.argv.index('--') + 1:] or None); shoot(HERE + '/out/e_head.jpg', (0, 0, 1.68), (.5, -.9, 1.85), 60, (1000, 1000))
