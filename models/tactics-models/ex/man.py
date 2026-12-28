"""Everything a man of Arroyo wears."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arroyo import *
TRUNK = Trunk([(.98, .176, -.112, .166), (1.045, .160, -.082, .160), (1.10, .152, -.068, .156), (1.20, .158, -.076, .156), (1.30, .170, -.110, .158), (1.36, .192, -.133, .158), (1.42, .208, -.147, .140), (1.46, .217, -.147, .110), (1.50, .216, -.136, .072), (1.53, .200, -.118, .052), (1.548, .150, -.104, .046), (1.565, .105, -.094, .046), (1.585, .072, -.085, .050)])

def trunk_weights(p):
    x, y, z = p.T; a = np.abs(x); r = smooth(-.01, .01, x); hip = smooth(1.10, 1.0, z); low = smooth(1.05, 1.16, z) * smooth(1.30, 1.18, z); mid = smooth(1.16, 1.28, z) * smooth(1.44, 1.32, z); top = smooth(1.28, 1.42, z); low = np.maximum(low, (1 - hip) * .02 * (z < 1.3)); s = hip + low + mid + top; collar = np.clip(smooth(.05, .15, a) * smooth(1.42, 1.545, z) * .85 + smooth(.13, .20, a) * smooth(1.38, 1.46, z) * .25, 0, .9); arm = smooth(.17, .27, a) * smooth(1.36, 1.46, z) * .65; rest = (1 - collar) * (1 - arm) / s
    return {'Bip01 Pelvis': hip * rest, 'Bip01 Spine': low * rest, 'Bip01 Spine1': mid * rest, 'Bip01 Spine2': top * rest, 'Bip01 R Clavicle': collar * (1 - arm) * r, 'Bip01 L Clavicle': collar * (1 - arm) * (1 - r), 'Bip01 RUpArmTwistBone': arm * r, 'Bip01 LUpArmTwistBone': arm * (1 - r)}
def as_one(weights, at):
    """Bones, buckles and studs do not bend: all of the thing follows the place it is fixed to."""
    w = {b: float(k[0]) for b, k in weights(np.array([at], float)).items()}; return lambda p: w
def hip_belt(p): x, y, z = p.T; return hip_weights(np.stack([x, y, np.maximum(z, 1.0)], -1))
def shin_weights(p): x = p[:, 0]; r = (x > 0) * 1.; foot = smooth(.13, .07, p[:, 2]) * .6; return {'Bip01 R Calf': r * (1 - foot), 'Bip01 L Calf': (1 - r) * (1 - foot), 'Bip01 R Foot': r * foot, 'Bip01 L Foot': (1 - r) * foot}

def bone_chart(c, seed, tone=srgb('c9b48c'), stain=srgb('5a4027')):
    """Old bone: ivory with brown in its cracks and pores."""
    sh, px = c.shape, c.px; big = fbm(sh, .02 / px, seed, 4); lines = np.clip(1 - np.abs(noise(sh, .004 / px, seed + 5, 90, 9)) * 5, 0, 1) * smooth(-.3, 1, noise(sh, .02 / px, seed + 6)); pores = smooth(1.5, 2.4, noise(sh, .0012 / px, seed + 8)); c.height += -.0003 * lines - .0003 * pores + .0002 * big; c.colour[:] = mix(np.broadcast_to(tone, (*sh, 3)) * (1 + .08 * big)[..., None], np.broadcast_to(stain, (*sh, 3)), np.clip(.12 + .15 * big + .7 * lines + .6 * pores + .55 * smooth(.25, 0, c.y / c.high), 0, .92)); c.rough[:] = .5 + .1 * big * .5 + .2 * lines
def cord_chart(c, seed, tone=srgb('8a6f4a')):
    """Twisted sinew or plant cord."""
    p = c.x / c.wide * 3 + c.y / .010; c.height += .0007 * ridge(p, 2); fine = noise(c.shape, .0008 / c.px, seed, 60, 5); c.colour[:] = np.broadcast_to(tone, (*c.shape, 3)) * (.45 + .6 * ridge(p, 2) + .10 * fine)[..., None]; c.rough[:] = .85
def edge_wear(c, tone, both=True):
    d = np.minimum(c.x, c.wide - c.x) if both else np.minimum(np.minimum(c.x, c.wide - c.x), np.minimum(c.y, c.high - c.y)); n = noise(c.shape, .006 / c.px, c.seed + 91); k = smooth(.0035, .0005, d + .0011 * n) * .75; c.colour[:] = mix(c.colour, np.broadcast_to(tone, c.colour.shape), k); c.height -= .0010 * smooth(.003, 0, d)

SIGNS = {'spiral': lambda u, v: np.abs(((np.hypot(u, v) / .021 - np.arctan2(v, u) / (2 * np.pi)) % 1) - .5) < .17, 'bird': lambda u, v: (np.abs(v + np.abs(u) * .55 - .018) < .0075) & (np.abs(u) < .055) | (np.abs(u) < .0065) & (np.abs(v) < .05) | (np.abs(v - .045 - np.abs(u) * .8) < .006) & (np.abs(u) < .022)}
def flap_chart(c, seed, look, sign):
    """A hanging hide with a cut hem, a whipped border and a painted sign, rubbed half away."""
    f = .010 * folds(c.shape, .055 / c.px, seed, 88, .5, 1.2) * smooth(0, .06, c.y) + .004 * noise(c.shape, .06 / c.px, seed + 4); c.height += f; m = [stitches(c, .011, seed=seed), stitches(c, c.wide - .011, seed=seed + 1), stitches(c, c.high - .013, along='u', seed=seed + 2)]
    hide(c, **look, seed=seed, dirt=.8 * smooth(.6, 1.05, c.y / c.high)); u, v = c.x - c.wide / 2, c.y - c.high * .52; w = .0012; u = u + w * noise(c.shape, .01 / c.px, seed + 7); v = v + w * noise(c.shape, .01 / c.px, seed + 8)
    rub = smooth(-1.0, .5, fbm(c.shape, .016 / c.px, seed + 9, 5)); drawn = SIGNS[sign](u, v) & (np.hypot(u, v) < .078); band = (np.abs(((v + .5) / .022 + np.abs(((u / .026) % 1) - .5) * 1.2) % 1 - .5) < .12) & (c.y > c.high - .062) & (c.y < c.high - .024); paint = blur((drawn | band).astype(float), .0007 / c.px) * rub; ochre = blur((np.hypot(u, v) < .088).astype(float), .002 / c.px) * (1 - blur(drawn.astype(float), 1)) * rub * .55 * (sign == 'spiral')
    c.colour[:] = mix(c.colour, np.broadcast_to(srgb('8f3f1f'), c.colour.shape), ochre); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('1e1612') if sign == 'spiral' else srgb('b9a184'), c.colour.shape), paint * .85)
    for q in m: sinew(c, *q)
    return f

def flap(piece, atlas, c, f, front, wide, z0, long, hips):
    """Hung from the belt: it follows the belly above and falls straight below, and rests on both thighs when somebody sits."""
    rows, cols = 34, 18; T, S = np.meshgrid(np.linspace(0, 1, rows), np.linspace(-1, 1, cols), indexing='ij'); half = wide / 2 * (1 - .10 * T); x = S * half; z = z0 - long * T; base = hips.at(x, np.maximum(z, .90), front, .010); y = base[..., 1] + front * (.006 - .004 * T)
    hem = .010 * np.sin(S * 7 + 1) + .008 * np.sin(S * 13); P = np.stack([x, y, z + hem * smooth(.8, 1, T)], -1); sgn = -front; N = np.zeros_like(P); N[..., 1] = front; P += N * sample(blur(f, .004 / c.px), T * (c.shape[0] - 1), (S * .5 + .5) * (c.shape[1] - 1))[..., None] * smooth(0, .2, T)[..., None]
    def weights(p):
        hung = hip_weights(p); x, r = p[:, 0], smooth(-.11, .11, p[:, 0]); leg = sum(k for b, k in hung.items() if 'Thigh' in b or 'Calf' in b) * smooth(1.0, .92, p[:, 2]); return {'Bip01 Pelvis': 1 - leg, 'Bip01 R Thigh': leg * r, 'Bip01 L Thigh': leg * (1 - r)}
    piece.sheet(P, atlas, c, weights, flip=front < 0, rolled=('bottom', 'left', 'right'), thick=.004)

def wraps(piece, atlas, charts, shin, top=.345, end=.088, lift=.0155):
    """Strips of dark leather wound up the shin, each lap over the one below."""
    for side, c in zip((1, -1), charts):
        rows, cols = 43, 31; T, S = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing='ij'); Z = top + (end - top) * T; phi = np.pi * (1.5 - 2 * S); P = leg_points(shin, Z, phi, side); turns = 6.; p = T * turns + S * side; lap = .0075 * (p - np.floor(p)) ** 1.4; N = grid_normals(P, side < 0); P = P + N * (lift - .006 + lap + .0025 * np.sin(S * 6.28 * 2 + T * 9) * .6)[..., None]
        piece.sheet(P, atlas, c, shin_weights, flip=side < 0, rolled=('top', 'bottom'), thick=.004)
class Shin(Cut):
    leg = [(.40, .026, .176, -.097, .078), (.34, .024, .175, -.095, .074), (.30, .027, .172, -.092, .069), (.22, .036, .155, -.080, .054), (.16, .042, .143, -.075, .046), (.12, .044, .138, -.077, .046), (.088, .044, .140, -.082, .056)]
def wrap_chart(c, seed, side):
    T = c.y / c.high; S = c.x / c.wide; wob = .05 * noise(c.shape, .07 / c.px, seed + 2, 0, 3); p = T * 6 + S * side + wob; q = p - np.floor(p); c.height += .0035 * q ** 1.3 - .0015 * np.exp(-((q - .0) / .05) ** 2) + .0016 * folds(c.shape, .018 / c.px, seed + 3, -12 * side, .8); leather(c, **DARK, seed=seed, crack=1.2); dark = np.exp(-(q / .10) ** 2) * .75; c.colour[:] = mix(c.colour, np.broadcast_to(srgb('0d0906'), c.colour.shape), dark); rim = smooth(.90, .985, q + .02 * noise(c.shape, .005 / c.px, seed + 4)); c.colour[:] = mix(c.colour, np.broadcast_to(DARK['pale'], c.colour.shape), rim * .55); mud = smooth(.55, 1.05, T + .12 * noise(c.shape, .03 / c.px, seed + 5)); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('5d4a34'), c.colour.shape), mud * .5)

def arm_axis(side, k): a, b = np.array([.2 * side, -.040, 1.462]), np.array([.41 * side, -.045, 1.335]); return a + (b - a) * k, (b - a) / np.linalg.norm(b - a)
def arm_weights(side): S = 'R' if side > 0 else 'L'; return lambda p: {f'Bip01 {S}UpArmTwistBone': .5, f'Bip01 {S} UpperArm': .5}
def around_arm(side, k, r, n, slope=0.):
    c, d = arm_axis(side, k); up = np.array([0, 0, 1.]); up = up - d * up.dot(d); up /= np.linalg.norm(up); f = np.cross(d, up); q = np.linspace(0, 2 * np.pi, n); path = c + r * (np.cos(q)[:, None] * up * 1.04 + np.sin(q)[:, None] * f) + d * (slope * np.sin(q + 1))[:, None]; return path, path - (c + d * ((path - c) @ d)[:, None])

def feather(piece, atlas, c, root, tip, wide, out, weights, bend=.02):
    """A flat blade on a quill, bent a little."""
    n, m = 16, 5; root, tip, out = (np.array(a, float) for a in (root, tip, out)); d = tip - root; out = out - d * out.dot(d) / d.dot(d); out /= np.linalg.norm(out); side = np.cross(d / np.linalg.norm(d), out); t = np.linspace(0, 1, n); shape = np.sin(np.pi * np.clip(t * .93 + .05, 0, 1)) ** .55 * smooth(.06, .22, t); P = np.stack([[root + d * a + out * (bend * a * a - .10 * wide * abs(s) ** 1.5) + side * (s * wide / 2 * max(k, .02)) for s in np.linspace(-1, 1, m)] for a, k in zip(t, shape)])
    piece.sheet(P, atlas, c, weights); piece.sheet(P[:, ::-1] - out * .0006, atlas, c, weights, mirror=True)
def feather_chart(c, seed, tone, tip):
    u = c.x / c.wide * 2 - 1; v = c.y / c.high; barb = c.y / .0011 - np.abs(u) * 9; split = smooth(1.7, 2.3, noise(c.shape, .004 / c.px, seed, 60, 5)); c.height += .0002 * ridge(barb, 2) + .0010 * smooth(.09, .02, np.abs(u)); band = smooth(.55, .7, v + .05 * noise(c.shape, .004 / c.px, seed + 1)) ; col = mix(np.broadcast_to(tone, (*c.shape, 3)).copy(), np.broadcast_to(tip, (*c.shape, 3)), band); col *= (.8 + .25 * ridge(barb, 2) - .35 * split + .08 * noise(c.shape, .01 / c.px, seed + 2))[..., None]; c.colour[:] = mix(col, np.broadcast_to(srgb('b8a888'), col.shape), smooth(.10, .04, np.abs(u))); c.rough[:] = .7

def tooth(piece, atlas, c, at, down, long, r, weights): at, down = np.array(at, float), np.array(down, float); down /= np.linalg.norm(down); piece.turned(at, at + down * long, [(0, r * .5), (.04, r * .85), (.15, r), (.4, r * .86), (.7, r * .5), (.9, r * .2), (1, 0)], atlas, c, weights, 9, bend=np.array([0, -.10 * long, 0]))

def pouch_chart(c, seed): m = [stitches(c, .008, seed=seed), stitches(c, c.wide - .008, seed=seed + 1), stitches(c, c.high - .010, along='u', seed=seed + 2)]; c.height += .004 * folds(c.shape, .03 / c.px, seed, 80) * smooth(.06, .0, c.y); hide(c, srgb('6a4a30'), srgb('33221a'), srgb('a98b68'), seed, dirt=.3 + 0 * c.y); [sinew(c, *q) for q in m]
def fringe_chart(c, seed): slow = fbm(c.shape, .03 / c.px, seed, 4); nap = noise(c.shape, .002 / c.px, seed + 5, 90, 5); c.height += .00015 * nap; c.colour[:] = mix(np.broadcast_to(srgb('6f4f36'), (*c.shape, 3)) * (1 + .10 * slow + .06 * nap)[..., None], np.broadcast_to(srgb('3a2a1d'), (*c.shape, 3)), .55 * smooth(.4, 1, c.y / c.high)); c.rough[:] = .88
def sash_chart(c, seed):
    """A soft worn hide with two rows of painted teeth along its lower edge."""
    c.height += .006 * folds(c.shape, .040 / c.px, seed, 14, .9); m = stitches(c, c.high - .012, along='u', seed=seed); hide(c, srgb('5b3d2a'), srgb('2e1e15'), srgb('97795a'), seed, dirt=.35 * c.y / c.high); u = (c.x / .030) % 1; tooth = (c.y > c.high - .052 + .022 * np.abs(2 * u - 1)) & (c.y < c.high - .026); line = np.abs(c.y - c.high + .060) < .0028; rub = smooth(-1.0, .4, fbm(c.shape, .014 / c.px, seed + 9, 5)); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('c0a47c'), c.colour.shape), blur(tooth.astype(float), 1.2) * rub * .8); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('8a3a20'), c.colour.shape), blur(line.astype(float), 1.2) * rub * .85); sinew(c, *m)

def gear(seed=31):
    """The picture for everything that is not trousers, and the charts on it."""
    a = Atlas(2048); px = PX; k = {}
    def chart(name, high, wide, draw): c = Chart(high, wide, px, seed + len(k) * 37); r = draw(c); a.put(c); k[name] = c; k[name + '_f'] = r
    def lash(c, look, sew=True, tone='b39a6e'):
        m = [stitches(c, .0055, .009, .0055, .0011, seed=c.seed), stitches(c, c.wide - .0055, .009, .0055, .0011, seed=c.seed + 1)] if sew else []; leather(c, **look, seed=c.seed); edge_wear(c, look['pale']); [sinew(c, *q, tone=srgb(tone)) for q in m]
    chart('flap_front', .37, .225, lambda c: flap_chart(c, c.seed, dict(tone=srgb('7f5f42'), dark=srgb('4a3323'), pale=srgb('b39a78')), 'spiral')); chart('flap_back', .37, .225, lambda c: flap_chart(c, c.seed, dict(tone=srgb('5a3f2b'), dark=srgb('2f2018'), pale=srgb('93755a')), 'bird'))
    chart('wrap_r', .285, .36, lambda c: wrap_chart(c, c.seed, 1)); chart('wrap_l', .285, .36, lambda c: wrap_chart(c, c.seed, -1))
    chart('belt', .60, .062, lambda c: lash(c, DARK)); chart('strap', .60, .036, lambda c: lash(c, dict(tone=srgb('55351f'), dark=srgb('2c1a10'), pale=srgb('9c7350')))); chart('lame', .60, .085, lambda c: lash(c, DARK)); chart('thong', .60, .012, lambda c: leather(c, srgb('6b4a2e'), srgb('38251a'), srgb('9c7a55'), c.seed)); chart('cord', .60, .012, lambda c: cord_chart(c, c.seed)); chart('bone', .20, .06, lambda c: bone_chart(c, c.seed)); chart('tooth', .20, .05, lambda c: bone_chart(c, c.seed, srgb('d8cba8'), srgb('6a4a2a')))
    chart('feather', .24, .045, lambda c: feather_chart(c, c.seed, srgb('6d5a48'), srgb('1b1512'))); chart('feather2', .24, .045, lambda c: feather_chart(c, c.seed, srgb('cfc4ae'), srgb('5a2a18')))
    chart('pouch', .17, .15, lambda c: pouch_chart(c, c.seed)); chart('fringe', .20, .05, lambda c: fringe_chart(c, c.seed)); chart('sash', .17, .95, lambda c: sash_chart(c, c.seed))
    for n, tone in (('bead_blue', '2f5d62'), ('bead_red', '7c2f1d'), ('bead_clay', '9a7a52')):
        def bead(c, tone=tone): g = fbm(c.shape, .006 / px, c.seed, 4); c.height += .00025 * g; c.colour[:] = np.broadcast_to(srgb(tone), (*c.shape, 3)) * (1 + .22 * g)[..., None]; c.rough[:] = .42 + .1 * np.clip(g, -1, 1)
        chart(n, .06, .04, bead)
    return a, k

def bead(piece, a, c, at, along, r, weights, long=1.6): at, d = np.array(at, float), np.array(along, float); d = d / np.linalg.norm(d) * r * long / 2; piece.turned(at - d, at + d, [(0, r * .35), (.03, r * .72), (.2, r * .97), (.5, r), (.8, r * .97), (.97, r * .72), (1, r * .35)], a, c, weights, 9)

def shin_wraps(a, k, shin, top=.345, end=.088):
    w = Piece('wraps', 'gear'); wraps(w, a, (k['wrap_r'], k['wrap_l']), shin, top, end); h = top - end
    for side in (1, -1):
        for turn, (t0, t1) in enumerate(((.08, .40), (.50, .92))):
            q = np.linspace(0, 2 * np.pi * 2.2, 60); z = np.linspace(top - h * t0, top - h * t1, 60); p = leg_points(shin, z, np.pi / 2 + q * side * (1 if turn else -1), side); mid = leg_points(shin, z, np.zeros(60) + np.pi, side) * .5 + leg_points(shin, z, np.zeros(60), side) * .5; d = p - mid; d[:, 2] = 0; w.tube(p + d / np.linalg.norm(d, axis=1, keepdims=True) * .0158, .0030, a, k['thong'], shin_weights, 6)
    return w

def lay(piece, trunk, points, wide, atlas, chart, weights, n=46, thick=.0042, near=.0055, behind=.0085):
    """A strap over the body: the points are (across, height, front 1 or back -1)."""
    p = np.stack([trunk.at(np.array(x), np.array(z), f, behind if f < 0 else near) for x, z, f in points]); path, _ = spline(p, n); c = np.array([0, .01, 0]) + path * [0, 0, 1]; c[:, 0] = path[:, 0] * .35; o = path - c; up = smooth(1.47, 1.55, path[:, 2])[:, None]; strap(piece, path, o * [1, 1, 0] * (1 - up * .75) + np.array([0, 0, .12]) * up, wide, thick, atlas, chart, weights)

def pieces():
    hides, cuts = kept('trousers', lambda: trouser_charts(Cut, 11, TAN), trouser_charts, trouser_folds, stitches, sinew, patch); a, k = kept('gear', gear, gear, bone_chart, cord_chart, edge_wear, flap_chart, wrap_chart, feather_chart, pouch_chart, fringe_chart, sash_chart, stitches, sinew); t = trousers(hides, cuts, Cut); out = [t]; hips = Trunk(Cut.hips)
    lace = Piece('lacing', 'gear')
    for side in (1, -1): P, _, _ = outer(Cut, side, 112, 40); laced(lace, a, k['thong'], P, grid_normals(P, side < 0), side)
    out.append(lace)
    # Belt, with a bone through its loops and the ends of its thong hanging
    b = Piece('belt', 'gear'); q = np.linspace(np.pi / 2, np.pi / 2 - 2 * np.pi, 81); z = 1.020 + .004 * np.sin(q) - .003 * np.cos(q); path = hips.ring(q, z, .0065); path[:, 2] = z; mid = path.mean(0); strap(b, path, (hips.ring(q, z, .05) - hips.ring(q, z, 0)) / .05 + [0, 0, .28], .058, .0045, a, k['belt'], hip_belt)
    q2 = q + .3; z2 = 1.020 + .012 * np.sin(q2 * 2) * .6; p2 = hips.ring(q2, z2, .0165); b.tube(p2, .0032, a, k['thong'], hip_belt, 6); front = np.array([0, hips.ring(np.array(np.pi / 2), 1.020, .0145)[1], 1.022]); w = as_one(hip_belt, front); b.turned(front + [-.052, .008, .004], front + [.052, .008, -.006], [(0, .004), (.03, .0095), (.10, .0112), (.2, .0085), (.5, .0072), (.8, .0085), (.9, .0115), (.97, .0095), (1, .004)], a, k['bone'], w, 12)
    for s in (-1, 1): b.tube(spline([front + [s * .014, .002, .020], front + [s * .016, .019, .003], front + [s * .018, .003, -.021]], 9)[0], .0034, a, k['thong'], w, 6)
    for x, l in ((-.012, .13), (.009, .17)):
        def loose(p, z0=front[2]): f = smooth(z0 - .02, z0 - .15, p[:, 2]) * .8; return {'Bip01 Pelvis': 1 - f, 'Bip01 R Thigh': f / 2, 'Bip01 L Thigh': f / 2}
        b.tube(spline([front + [x, .012, -.004], front + [x * 1.6, .016, -.05], front + [x * 2.2 + .004, .024, -l]], 12)[0], .0026, a, k['thong'], loose, 6); bead(b, a, k['bead_clay'], front + [x * 2.2 + .004, .024, -l], (0, .05, 1), .0065, loose)
    out.append(b)
    f = Piece('flap', 'gear'); flap(f, a, k['flap_front'], k['flap_front_f'], 1, .215, 1.0, .36, hips); flap(f, a, k['flap_back'], k['flap_back_f'], -1, .205, 1.0, .33, hips); out.append(f)
    out.append(shin_wraps(a, k, Shin))
    # Straps from both shoulders to a ring of bone on the breast, and round the ribs
    s = Piece('straps', 'gear'); ringz = 1.345; fr, bk = TRUNK.at(np.array(0.), np.array(ringz), 1, .010), TRUNK.at(np.array(0.), np.array(1.33), -1, .012)
    for side in (1, -1): lay(s, TRUNK, [(side * .018, ringz + .012, 1), (side * .055, 1.415, 1), (side * .092, 1.48, 1), (side * .118, 1.532, 1), (side * .126, 1.5535, 0), (side * .122, 1.535, -1), (side * .098, 1.47, -1), (side * .055, 1.39, -1), (side * .016, 1.342, -1)], .034, a, k['strap'], trunk_weights); lay(s, TRUNK, [(side * .018, ringz - .008, 1), (side * .08, 1.322, 1), (side * .145, 1.306, 1), (side * .172, 1.300, .35), (side * .172, 1.300, -.35), (side * .14, 1.306, -1), (side * .07, 1.318, -1), (side * .016, 1.326, -1)], .030, a, k['strap'], trunk_weights)
    for at, face in ((fr, 1), (bk, -1)):
        w = as_one(trunk_weights, at); q = np.linspace(0, 2 * np.pi, 25); s.tube(np.stack([at[0] + .0235 * np.cos(q), at[1] + face * (.004 + 0 * q), at[2] + .0235 * np.sin(q)], -1), .0058 * (1 + .08 * np.sin(3 * q)), a, k['bone'], w, 9, caps=False)
    out.append(s)
    # Three lames of hard leather on the left shoulder
    h = Piece('shoulder', 'gear')
    def pad_weights(p): x, z = -p[:, 0], p[:, 2]; arm = smooth(.14, .27, x); return {'Bip01 L Clavicle': 1 - arm, 'Bip01 LUpArmTwistBone': arm * .7, 'Bip01 L UpperArm': arm * .3}
    for i, (kx, r, wide) in enumerate(((.30, .080, .080), (.12, .083, .078), (-.07, .083, .072))):
        c, d = arm_axis(-1, kx); c = c + [0, 0, .004 + (.0 if i == 0 else .006 * i)]; up = np.array([0, 0, 1.]); up -= d * up.dot(d); up /= np.linalg.norm(up); f = np.cross(d, up); T, S = np.meshgrid(np.linspace(-.5, .5, 9), np.linspace(-1.75, 1.75, 25), indexing='ij'); rr = r * (1 - .10 * T - .05 * T ** 2 - (.34 * smooth(.1, -.5, T) if i == 2 else 0)) * (1 + .06 * np.cos(2 * S)); P = c + d * (T * wide * (1 - .18 * np.abs(S / 1.75) ** 2.5))[..., None] + up * (rr * np.cos(S))[..., None] + f * (rr * np.sin(S) * .93)[..., None]
        h.sheet(P, a, Turn(k['lame']), pad_weights, rolled=('top', 'bottom', 'left', 'right'), thick=.005)
        for e in (-1.35, -.45, .45, 1.35): at = c + d * (wide * .30) + up * (r * .965 * math.cos(e) * (1 + .06 * math.cos(2 * e))) + f * (r * .965 * .93 * math.sin(e) * (1 + .06 * math.cos(2 * e))); o = at - (c + d * wide * .3); o /= np.linalg.norm(o); h.turned(at - o * .001, at + o * .0045, [(0, .0062), (.4, .006), (.8, .0042), (1, .0004)], a, k['bone'], as_one(pad_weights, at), 10)
    out.append(h)
    m = Piece('armband', 'gear'); w = arm_weights(1); p, o = around_arm(1, .50, .0585, 41); strap(m, p, o, .036, .004, a, k['strap'], w, turn=True)
    for sl, kk in ((.006, .43), (-.007, .57)): p, _ = around_arm(1, kk, .0645, 41, sl); m.tube(p, .0026, a, k['cord'], w, 6)
    c, d = arm_axis(1, .55)
    for i, (x, f1) in enumerate(((.0, 'feather'), (.014, 'feather2'))): root = c + np.array([.022, .048 - x * .9, .040 + x * .7]); feather(m, a, k[f1], root, root + d * (.135 + .02 * i) + [0, .010 - .012 * i, .004], .026, (.3, .7, .7), w); bead(m, a, k['bead_red' if i else 'bead_blue'], root, d, .0062, w)
    out.append(m)
    n = Piece('necklace', 'gear'); q = np.linspace(0, 1, 60); arc = [(0, 1.452, 1), (.05, 1.478, 1), (.082, 1.525, 1), (.088, 1.560, 0), (.066, 1.560, -1), (0, 1.552, -1)]; pts = [TRUNK.at(np.array(x), np.array(z), f, .0055) for x, z, f in arc]; loop = np.array(pts + [p * [-1, 1, 1] for p in pts[-2:0:-1]] + pts[:1]); path, _ = spline(loop, 90); n.tube(path, .0021, a, k['cord'], trunk_weights, 6, caps=False)
    for j in range(-5, 6):
        i = j * 3 % 89; at = path[i]; w = as_one(trunk_weights, at); tooth(n, a, k['tooth'], at + [0, .0035, .002], (at[0] * .8, .10 * .0 + .012, -1 + abs(j) * .01) if False else (at[0] * 1.2, .02, -1), .044 - abs(j) * .0032, .0062 - abs(j) * .0003, w)
        if j < 5: e = path[(j * 3 + 1) % 89]; g = path[(j * 3 + 2) % 89]; bead(n, a, k['bead_clay' if j % 2 else 'bead_red'], (e + g) / 2, g - e, .0050, as_one(trunk_weights, e))
    out.append(n); return out, hides, a

class Turn:
    """The same chart laid the other way round: along becomes across."""
    def __init__(s, c): s.c = c; s.high = c.high

if __name__ == '__main__':
    from stage import *
    clear(); ps, hides, a = pieces(); studio((2000, 1000), samples=32); mats = {'hide': surface('hide', hides), 'gear': surface('gear', a)}; print('gear used', a.used.mean().round(2), a.shelf); man = Person('man'); body = man.shapes[[r['role'].startswith('armor') for r in man.shapes].index(True)]
    if len(sys.argv) > 1 and 'bare' in sys.argv: show_all([p for p in ps if p.name == 'trousers'], man, body, mats, 'b', only=('sit', 'sitback', 'row'), poses=('stand', 'walk3', 'sit', 'floor', 'arms')); sys.exit()
    show_all(ps, man, body, mats, 'm')
