"""Everything a woman of Arroyo wears."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from man import *
RED = dict(tone=srgb('684430'), dark=srgb('36221a'), pale=srgb('a07e60'))

class Hers(Cut):
    top, crotch, end = 1.072, .86, .24
    hips = [(1.072, .1450, -.085, .163), (1.045, .1550, -.096, .163), (1.0, .170, -.104, .157), (.95, .181, -.110, .150), (.90, .187, -.099, .147), (.86, .188, -.083, .143), (.80, .185, -.068, .139)]
    leg = [(.86, -.004, .188, -.083, .143), (.80, .001, .185, -.068, .140), (.70, .004, .173, -.061, .127), (.60, .010, .156, -.050, .111), (.52, .018, .145, -.051, .097), (.45, .020, .152, -.072, .079), (.38, .021, .156, -.083, .062), (.30, .028, .146, -.081, .043), (.24, .032, .138, -.079, .034)]
class HerShin(Cut):
    leg = [(.46, .024, .160, -.080, .088), (.42, .026, .154, -.079, .070), (.36, .028, .150, -.081, .053), (.30, .034, .142, -.079, .038), (.22, .040, .128, -.080, .027), (.17, .042, .124, -.084, .024), (.14, .042, .125, -.091, .030)]
HERS = Trunk([(1.0, .166, -.095, .148), (1.05, .149, -.066, .150), (1.10, .130, -.054, .155), (1.15, .122, -.049, .163), (1.20, .130, -.054, .170), (1.25, .147, -.066, .176), (1.29, .153, -.075, .194), (1.335, .158, -.089, .206), (1.38, .162, -.097, .186), (1.42, .166, -.096, .150), (1.46, .170, -.097, .108), (1.50, .162, -.089, .066), (1.53, .122, -.074, .046), (1.555, .083, -.058, .036), (1.58, .058, -.049, .030)])
def her_weights(p):
    x, y, z = p.T; a = np.abs(x); r = smooth(-.01, .01, x); hip = smooth(1.15, 1.0, z); low = smooth(1.02, 1.12, z) * smooth(1.27, 1.15, z); mid = smooth(1.10, 1.21, z) * smooth(1.46, 1.26, z); top = smooth(1.15, 1.42, z); s = hip + low + mid + top; collar = np.clip(smooth(.05, .15, a) * smooth(1.42, 1.545, z) * .85 + smooth(.12, .19, a) * smooth(1.36, 1.46, z) * .22, 0, .9)
    return {'Bip01 Pelvis': hip * (1 - collar) / s, 'Bip01 Spine': low * (1 - collar) / s, 'Bip01 Spine1': mid * (1 - collar) / s, 'Bip01 Spine2': top * (1 - collar) / s, 'Bip01 R Clavicle': collar * r, 'Bip01 L Clavicle': collar * (1 - r)}

def top_chart(atlas, charts):
    """The breast hide: gathered to the middle of the front, hemmed above and below, a row of dots pressed along the hem."""
    c = Chart(.25, .90, PX, 91); mid = c.x - c.wide / 2; near = np.exp(-(np.abs(mid) / .13) ** 1.6); ray = np.arctan2(c.y - c.high * .5, np.abs(mid) + .035); f = .0055 * ridge(ray * 4.6 + .35 * noise(c.shape, .05 / PX, 92), 1.5) * near + .0035 * folds(c.shape, .045 / PX, 93, 8) * (1 - near); c.height += f; m = [stitches(c, .009, along='u', seed=94), stitches(c, c.high - .010, along='u', seed=95)]; hide(c, **RED, seed=96, dirt=.25 + .3 * near); [sinew(c, *q) for q in m]
    dots = np.hypot((c.x + .006) % .012 - .006, c.y - c.high + .022) < .0030; rub = smooth(-1.2, .2, fbm(c.shape, .012 / PX, 97, 4)); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('c3a983'), c.colour.shape), blur(dots.astype(float), 1.) * rub * .85); atlas.put(c); c.slow = blur(f, .003 / PX).astype(np.float32); charts['top'] = c

def fringe(piece, atlas, c, edge, down, out, length, weights, step=.011, wide=.0085, seed=3):
    """Strips cut into a hem, each hanging a little its own way."""
    r = rng(seed); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(edge, axis=0), axis=1))]
    for at in np.arange(step / 2, l[-1], step):
        p = np.array([np.interp(at, l, edge[:, k]) for k in range(3)]); o = np.array([np.interp(at, l, out[:, k]) for k in range(3)]); t = np.cross(o, down); t /= np.linalg.norm(t); n = length * r.uniform(.7, 1.08); lean = r.normal(0, .10); q = np.linspace(0, 1, 5)[:, None]; path = p + np.array(down) * n * q + t * n * lean * q ** 2 + o * (.0015 + .004 * np.sin(q * 3 + r.uniform(0, 3)) * q); a = np.stack([path - t * wide / 2 * (1 - .35 * q), path + o * .0012, path + t * wide / 2 * (1 - .35 * q)], 1); x = r.uniform(0, .8)
        w = weights(p[None]); piece.sheet(a, atlas, c, lambda v, w=w: {b: float(k[0]) for b, k in w.items()}, u=(x, x + .17), v=(0, .4 + .4 * r.random()), flip=True); piece.sheet(a[:, ::-1] - o * .0009, atlas, c, lambda v, w=w: {b: float(k[0]) for b, k in w.items()}, u=(x, x + .17), v=(0, .5), flip=True)

def her_top(atlas, charts, a, k):
    p = Piece('top', 'hers'); c = charts['top']; rows, cols = 20, 113; S, T = np.meshgrid(np.linspace(0, 1, cols), np.linspace(0, 1, rows)); phi = -np.pi / 2 - 2 * np.pi * S + 2 * np.pi; front = np.clip(np.sin(phi), 0, 1); side = np.abs(np.cos(phi)); ax = np.abs(np.cos(phi)); high = 1.355 + .035 * side ** 3 + .085 * front * (1 - .55 * np.exp(-(ax / .25) ** 2)); low = 1.262 - .022 * front; Z = high * (1 - T) + low * T
    P = HERS.ring(phi, Z, .0045); x = P[..., 0]; P[..., 1] += front ** 2 * np.exp(-((Z - 1.335) / .05) ** 2) * (.006 * np.exp(-((np.abs(x) - .078) / .045) ** 2) - .012 * np.exp(-(x / .020) ** 2)); N = grid_normals(P); P += N * (sample(c.slow, T * (c.shape[0] - 1), S * (c.shape[1] - 1)) * smooth(0, .15, T) * smooth(1, .85, T))[..., None]; p.sheet(P, atlas, c, her_weights, rolled=('top', 'bottom'), thick=.0035); out = [p]
    g = Piece('top_trim', 'gear'); q = np.arange(cols); e = P[-3] - N[-3] * .001; fringe(g, a, k['fringe'], e, (0, .02, -1), N[-3] * [1, 1, 0], .062, her_weights)
    # The front is drawn together by a thong through six holes
    mid = lambda x, z: HERS.at(np.array(x), np.array(z), 1, .0045) + [0, -.012 * math.exp(-(x / .02) ** 2) * math.exp(-((z - 1.335) / .05) ** 2) + .005, 0]
    for z in (1.275, 1.305, 1.335, 1.365):
        for s in (1, -1): g.tube(spline([mid(-.017 * s, z - .008) - [0, .005, 0], mid(-.006 * s, z - .003) + [0, .003 + .001 * s, 0], mid(.006 * s, z + .003) + [0, .003 + .001 * s, 0], mid(.017 * s, z + .008) - [0, .005, 0]], 8)[0], .0023, a, k['thong'], her_weights, 6)
    for s, l in ((1, .085), (-1, .065)): g.tube(spline([mid(0, 1.385), mid(.010 * s, 1.378) + [0, .008, 0], mid(.018 * s, 1.35) + [0, .011, 0], mid(.020 * s, 1.385 - l) + [0, .010, 0]], 12)[0], .0021, a, k['thong'], her_weights, 6); bead(g, a, k['bead_blue' if s > 0 else 'bead_red'], mid(.020 * s, 1.385 - l) + [0, .010, 0], (0, 0, 1), .0055, her_weights)
    for s in (1, -1): lay(g, HERS, [(s * .078, 1.425, 1), (s * .084, 1.47, 1), (s * .083, 1.525, 1), (s * .072, 1.553, 0), (s * .046, 1.548, -1), (s * .0, 1.538, -1)], .020, a, k['strap'], her_weights, 34, .0035)
    out.append(g); return out

def her_pieces():
    hides, cuts = kept('hers', lambda: trouser_charts(Hers, 71, RED, more=top_chart), trouser_charts, trouser_folds, stitches, sinew, patch, top_chart); a, k = kept('gear', gear, gear, bone_chart, cord_chart, edge_wear, flap_chart, wrap_chart, feather_chart, pouch_chart, fringe_chart, sash_chart, stitches, sinew); t = trousers(hides, cuts, Hers); t.skin = 'hers'; out = [t, *her_top(hides, cuts, a, k), shin_wraps(a, k, HerShin, .375, .150)]; hips = Trunk(Hers.hips)
    lace = Piece('lacing', 'gear')
    for side in (1, -1): P, _, _ = outer(Hers, side, 112, 40); laced(lace, a, k['thong'], P, grid_normals(P, side < 0), side)
    out.append(lace)
    # A hide slung round the hips and knotted on the right, over a belt, with a pouch on the left
    s = Piece('sash', 'gear'); rows, cols = 16, 97; S, T = np.meshgrid(np.linspace(0, 1, cols), np.linspace(0, 1, rows)); start = math.radians(18); phi = start - 2 * np.pi * S; drop = np.sin(np.pi * np.clip(S * 1.02, 0, 1)) ** .8; high = 1.030 - .012 * drop; low = .985 - .125 * drop - .02 * np.sin(phi) * drop; Z = high * (1 - T) + low * T; P = hips.ring(phi, Z, .007 + .010 * T); c = k['sash']; N = grid_normals(P); P += N * (.004 * np.sin(S * 60 + T * 4) * T * drop)[..., None]
    s.sheet(P, a, c, hip_weights, rolled=('top', 'bottom', 'left', 'right')); fringe(s, a, k['fringe'], P[-2] - N[-2] * .0015, (0, 0, -1), N[-2] * [1, 1, 0], .075, hip_weights, seed=8); knot = hips.ring(np.array(start), 1.0, .020); w = as_one(hip_weights, knot)
    q = np.linspace(0, 2 * np.pi, 13); s.tube(np.stack([knot[0] + .006 * np.sin(q * 2), knot[1] + .016 * np.cos(q), knot[2] + .013 * np.sin(q)], -1), .0085, a, k['fringe'], w, 8, caps=False)
    for dy, l in ((.010, .19), (-.014, .15)): tail = np.stack([knot + [.006 + .010 * t, dy * (1 + t * 1.6), -l * t] for t in np.linspace(0, 1, 9)]); strap(s, tail, np.tile([1., .1, .1], (9, 1)), np.linspace(.020, .034, 9), .0028, a, k['fringe'], hip_weights)
    out.append(s); b = Piece('pouch', 'gear'); at = hips.ring(np.array(math.radians(152)), .955, .016); face = np.array([-1, .42, .05]); face /= np.linalg.norm(face); ac = np.cross([0, 0, 1.], face); ac /= np.linalg.norm(ac); T, S = np.meshgrid(np.linspace(0, 1, 15), np.linspace(-1, 1, 15), indexing='ij'); body = .052 * (1 - .25 * smooth(.35, 0, T) + .10 * np.sin(np.pi * T)); depth = .030 * np.sqrt(np.clip(1 - S ** 4, 0, 1)) * np.sin(np.pi * np.clip(T * .9 + .08, 0, 1)) ** .6; w = as_one(hip_weights, at)
    F = at + ac * (S * body)[..., None] + np.array([0, 0, 1.]) * (.055 - .125 * T)[..., None] + face * depth[..., None]; b.sheet(F, a, k['pouch'], w, flip=False); B = F - face * (depth * 1.35)[..., None]; b.sheet(B[:, ::-1], a, k['pouch'], w)
    q = np.linspace(0, 2 * np.pi, 25); neck = at + ac * (np.cos(q) * .043)[:, None] + face * (np.sin(q) * .017 + .004)[:, None] + [0, 0, .034]; b.tube(neck, .0028, a, k['cord'], w, 6, caps=False)
    for j in (-1, 1): e = at + ac * .010 * j + face * .024 + [0, 0, .034]; b.tube(spline([e, e + face * .006 + [0, 0, -.02], e + face * .004 + ac * .006 * j + [0, 0, -.055]], 8)[0], .0020, a, k['cord'], w, 5); bead(b, a, k['bead_clay'], e + face * .004 + ac * .006 * j + [0, 0, -.058], (0, 0, 1), .0052, w)
    out.append(b); m = Piece('armband', 'gear'); w = arm_weights(-1); p, o = around_arm(-1, .46, .0520, 41); strap(m, p, o, .030, .0035, a, k['strap'], w, turn=True)
    for sl, kk in ((.005, .40), (-.006, .52)): p, _ = around_arm(-1, kk, .0565, 41, sl); m.tube(p, .0024, a, k['cord'], w, 6)
    out.append(m)
    n = Piece('necklace', 'gear'); arc = [(0, 1.468, 1), (.045, 1.488, 1), (.070, 1.530, 1), (.064, 1.560, 0), (.046, 1.560, -1), (0, 1.552, -1)]; pts = [HERS.at(np.array(x), np.array(z), f, .0055) for x, z, f in arc]; path, _ = spline(np.array(pts + [p * [-1, 1, 1] for p in pts[-2:0:-1]] + pts[:1]), 120); n.tube(path, .0018, a, k['cord'], her_weights, 6, caps=False)
    for j in range(-22, 23): i = j % 119; e = path[i]; g = path[(i + 1) % 119]; bead(n, a, k[('bead_clay', 'bead_blue', 'bead_clay', 'bead_red')[j % 4]], e, g - e, .0042, as_one(her_weights, e), 1.1)
    e = path[0]; feather(n, a, k['feather2'], e + [-.004, .006, -.004], e + [-.022, .034, -.100], .022, (0, 1, .25), as_one(her_weights, e)); feather(n, a, k['feather'], e + [.004, .006, -.004], e + [.016, .032, -.082], .020, (0, 1, .25), as_one(her_weights, e)); out.append(n); return out, hides, a

if __name__ == '__main__':
    from stage import *
    clear(); ps, hides, a = her_pieces(); studio((2000, 1000), samples=32); mats = {'hers': surface('hers', hides), 'gear': surface('gear', a)}; who = Person('woman'); body = who.shapes[[r['role'].startswith('armor') for r in who.shapes].index(True)]
    show_all(ps, who, body, mats, 'w', poses=('stand', 'fwalk1', 'sit', 'floor', 'arms'), only=sys.argv[sys.argv.index('--') + 1:] or None)
