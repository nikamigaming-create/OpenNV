"""The worn vault suit, part one: its shapes. All measures are our own cut, in metres, for a person of 1.8 m who faces +Y."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from steel import *
from arroyo import Cut, leg_points, hip_weights, outer, inner, stitches, sinew, trouser_folds

SHOULDER, ELBOW, WRIST = np.array([.196, -.043, 1.466]), np.array([.415, -.053, 1.348]), np.array([.633, -.003, 1.219])


class Man:
    name = 'man'
    trunk = Trunk([(.98, .173, -.122, .158), (1.03, .168, -.100, .160), (1.07, .158, -.089, .160), (1.12, .152, -.085, .158), (1.18, .154, -.085, .156), (1.26, .173, -.113, .158), (1.34, .196, -.140, .161), (1.40, .207, -.152, .151), (1.45, .210, -.149, .126), (1.49, .210, -.142, .094), (1.52, .196, -.131, .070), (1.545, .146, -.117, .058), (1.562, .103, -.107, .054), (1.578, .080, -.099, .054), (1.60, .072, -.092, .060)])
    blades, breast = .021, 0.
    # Along the arm, then how far the sleeve stands off its bone above, below, behind and before.
    sleeve = [(-.45, .046, .085, .070, .080), (-.10, .072, .112, .086, .094), (.12, .079, .100, .083, .083), (.30, .073, .076, .070, .070), (.55, .060, .073, .066, .064), (.80, .056, .069, .061, .059), (1., .059, .065, .058, .055), (1.3, .054, .057, .053, .055), (1.6, .045, .049, .047, .048), (1.9, .043, .047, .045, .047)]
    forearm = [(1.0, .060, .059, .052, .052), (1.15, .064, .056, .051, .051), (1.3, .066, .055, .049, .051), (1.5, .046, .050, .048, .050), (1.7, .039, .042, .039, .043), (1.9, .035, .036, .034, .042), (2.05, .034, .034, .034, .040)]

    class legs(Cut):
        top, crotch, end = 1.062, .855, .27
        hips = [(1.062, .153, -.083, .158), (1.045, .158, -.088, .158), (1.0, .173, -.110, .157), (.95, .179, -.120, .154), (.90, .183, -.117, .147), (.855, .185, -.099, .137), (.80, .187, -.088, .129)]
        leg = [(.855, -.002, .185, -.099, .137), (.80, .003, .188, -.088, .129), (.70, .005, .186, -.083, .126), (.60, .014, .169, -.068, .114), (.52, .020, .161, -.063, .102), (.45, .021, .167, -.081, .083), (.38, .019, .176, -.098, .073), (.30, .022, .172, -.096, .066), (.22, .030, .156, -.080, .056)]


class Woman:
    name = 'woman'
    trunk = Trunk([(.98, .176, -.112, .156), (1.03, .160, -.094, .160), (1.07, .155, -.078, .160), (1.12, .130, -.058, .160), (1.17, .126, -.046, .163), (1.23, .143, -.058, .177), (1.29, .159, -.083, .197), (1.335, .167, -.099, .209), (1.38, .166, -.106, .190), (1.42, .172, -.113, .156), (1.46, .182, -.115, .116), (1.50, .180, -.107, .082), (1.53, .150, -.095, .058), (1.552, .104, -.082, .046), (1.572, .072, -.073, .042), (1.60, .061, -.066, .044)])
    blades, breast = .012, .006
    sleeve = [(-.45, .012, .080, .062, .070), (-.25, .038, .096, .074, .080), (-.08, .054, .100, .072, .080), (.12, .052, .082, .056, .066), (.30, .048, .071, .049, .062), (.55, .043, .066, .047, .065), (.80, .044, .058, .045, .067), (1., .052, .053, .042, .070), (1.3, .052, .048, .036, .068), (1.6, .043, .041, .036, .052), (1.9, .041, .041, .039, .045)]
    forearm = [(1.0, .050, .048, .037, .070), (1.15, .052, .047, .033, .069), (1.3, .047, .045, .027, .065), (1.5, .041, .038, .025, .052), (1.7, .036, .034, .025, .042), (1.9, .033, .032, .029, .040), (2.05, .034, .034, .032, .040)]

    class legs(Cut):
        top, crotch, end = 1.062, .855, .27
        hips = [(1.062, .154, -.079, .158), (1.045, .162, -.084, .158), (1.0, .175, -.110, .153), (.95, .187, -.115, .147), (.90, .192, -.107, .141), (.855, .187, -.096, .134), (.80, .184, -.082, .128)]
        leg = [(.855, -.002, .187, -.096, .134), (.80, .004, .183, -.081, .129), (.70, .010, .172, -.065, .119), (.60, .016, .155, -.053, .109), (.52, .021, .144, -.051, .099), (.45, .022, .150, -.071, .076), (.38, .022, .153, -.086, .062), (.30, .028, .146, -.087, .053), (.22, .036, .132, -.080, .046)]


# ---- the arm ----
def arm_line():
    """The bones of the right arm as one smooth line. The first number of each row says how far along it lies: 1 at the elbow, 2 at the wrist."""
    d = SHOULDER - ELBOW
    path, _ = spline([SHOULDER + d * .5, SHOULDER, (SHOULDER + ELBOW) / 2, ELBOW, (ELBOW + WRIST) / 2, WRIST, WRIST + (WRIST - ELBOW) * .12], 400)
    way = np.gradient(path, axis=0); way /= np.linalg.norm(way, axis=1, keepdims=True)
    up = np.array([0, 0, 1.]) - way * way[:, 2:]; up /= np.linalg.norm(up, axis=1, keepdims=True)
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    at = lambda p: length[np.linalg.norm(path - p, axis=1).argmin()]
    return np.interp(length, [0, at(SHOULDER), at(ELBOW), at(WRIST), length[-1]], [-.5, 0, 1, 2, 2.12]), path, up, np.cross(way, up)
ALONG, LINE, UP, BACK = arm_line()

def on_line(values, along): return np.stack([np.interp(along, ALONG, values[:, k]) for k in range(3)], -1)
def reach(rows, along, turn):
    """How far a sleeve stands off the bone in one direction. Turn 0 is above, 90 degrees behind."""
    above, below, behind, before = np.moveaxis(curve(rows, along), -1, 0); c, s = np.cos(turn), np.sin(turn)
    return 1 / np.sqrt((c / np.where(c > 0, above, below)) ** 2 + (s / np.where(s > 0, behind, before)) ** 2)
def round_arm(rows, along, turn, lift=0.):
    along, turn = np.broadcast_arrays(np.asarray(along, float), np.asarray(turn, float)); r = reach(rows, along, turn) + lift
    return on_line(LINE, along) + (r * np.cos(turn))[..., None] * on_line(UP, along) + (r * np.sin(turn))[..., None] * on_line(BACK, along)

def off_sleeve(who, p):
    """How far points lie outside the sleeve."""
    flat = p.reshape(-1, 3); out = np.empty(len(flat))
    for i in range(0, len(flat), 4000):
        q = flat[i:i + 4000]; k = ((q[:, None] - LINE[None]) ** 2).sum(-1).argmin(1); d = q - LINE[k]; a, b = (d * UP[k]).sum(1), (d * BACK[k]).sum(1); out[i:i + 4000] = np.linalg.norm(d, axis=1) - reach(who.sleeve, ALONG[k], np.arctan2(b, a))
    return out.reshape(p.shape[:-1])
def off_trunk(who, p):
    x, y, z = np.moveaxis(p, -1, 0); w, b, f = np.moveaxis(curve(who.trunk.rows, z), -1, 0); n = who.trunk.n; q = (np.abs(x / w) ** n + np.abs((y - (f + b) / 2) / ((f - b) / 2)) ** n) ** (1 / n); return (q - 1) * np.minimum(w, (f - b) / 2)
def slope(f, p, e=.002):
    g = np.stack([(f(p + e * a) - f(p - e * a)) / (2 * e) for a in np.eye(3)], -1); return g
def joined(who, p, own, other, soft=.055):
    """Where sleeve and trunk meet, both move out onto one rounded surface, so that cloth and not a corner lies in the armpit."""
    def whole(q):
        a, b = off_trunk(who, q), off_sleeve(who, q); ga = np.linalg.norm(slope(lambda r: off_trunk(who, r), q), axis=-1); a = a / np.maximum(ga, .3); h = np.maximum(soft - np.abs(a - b), 0) / soft; return np.minimum(a, b) - h * h * soft / 4
    beyond = other(who, p); near = smooth(-.012, .0, beyond) * smooth(soft * 1.1, soft * .9, beyond)
    for _ in range(4):
        g = slope(whole, p); p = p - (g * (whole(p) / np.maximum((g ** 2).sum(-1), .2))[..., None]) * near[..., None]
    return p

# ---- the pieces ----
def back_form(who, x, z):
    """What makes a back of a barrel: shoulder blades, the hollow of the spine and the muscles beside it."""
    y = -who.blades * np.exp(-((np.abs(x) - .088) / .050) ** 2 - ((z - 1.385) / .075) ** 2)
    y = y + .009 * np.exp(-(x / .026) ** 2) * smooth(1.05, 1.12, z) * smooth(1.50, 1.40, z)
    return y - .006 * np.exp(-((np.abs(x) - .055) / .03) ** 2) * smooth(1.05, 1.11, z) * smooth(1.30, 1.20, z)
def on_back(who, x, z, lift):
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float)); p = who.trunk.at(x, z, -1, lift); p[..., 1] += back_form(who, x, z); return p
def trunk_points(who, front, rows, cols, low=1.024, high=1.586):
    """Half of the trunk. Both go from one side seam to the other; the back starts at the right arm."""
    t, s = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing='ij'); phi = np.pi * (1 - s) if front else -np.pi * s; z = high + (low - high) * t; z = z - (.045 * np.sin(np.pi * s) ** 2 * smooth(.35, 0, t) if front else .010 * np.sin(np.pi * s) * smooth(.2, 0, t))
    p = who.trunk.ring(phi, z); x = p[..., 0]
    if front: p[..., 1] += who.breast * np.exp(-((np.abs(x) - .08) / .05) ** 2 - ((z - 1.33) / .06) ** 2)
    else:
        p[..., 1] += back_form(who, x, z)
    return joined_sides(who, p), phi, z, s
def joined_sides(who, p):
    q = p * np.where(p[..., :1] < 0, -1, 1) * [1, 0, 0] + p * [0, 1, 1]; return joined(who, q, None, off_sleeve) * np.where(p[..., :1] < 0, [-1, 1, 1], [1, 1, 1])
def sleeve_points(who, rows, cols, first, last):
    """last is a function of the angle, so that a torn edge can be torn."""
    t, s = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing='ij'); turn = np.pi * (2 * s - 1) + np.pi; ends = last(turn[0]); along = first + (ends[None] - first) * t
    p = round_arm(who.sleeve, along, turn); return joined(who, p, None, off_trunk), along, turn, s

# ---- which bones they follow ----
def along_arm(p): return ALONG[((p[:, None] - LINE[None, ::4]) ** 2).sum(-1).argmin(1) * 4]
def suit_weights(p):
    x, y, z = p.T; a = np.abs(x); r = smooth(-.01, .01, x); n = lambda q: smooth(*q)
    hip = smooth(1.10, 1.0, z); low = smooth(1.03, 1.14, z) * smooth(1.29, 1.17, z); mid = smooth(1.15, 1.28, z) * smooth(1.44, 1.31, z); top = smooth(1.27, 1.41, z); s = hip + low + mid + top
    high_enough = np.maximum(smooth(1.32, 1.44, z + (a - .17) * .8), smooth(.225, .26, a)); arm = smooth(.135, .245, a) * high_enough
    collar = smooth(.035, .16, a) * smooth(1.34, 1.50, z) * .55
    along = np.concatenate([along_arm(np.c_[a[i:i + 4000], y[i:i + 4000], z[i:i + 4000]]) for i in range(0, len(a), 4000)]); elbow = smooth(.80, 1.12, along); twist = smooth(.65, .12, along); wrist = smooth(1.15, 1.75, along) * .9
    out = {b: k * (1 - collar) * (1 - arm) / s for b, k in (('Bip01 Pelvis', hip), ('Bip01 Spine', low), ('Bip01 Spine1', mid), ('Bip01 Spine2', top))}
    for S, side in (('R', r), ('L', 1 - r)): out |= {f'Bip01 {S} Clavicle': collar * (1 - arm) * side, f'Bip01 {S}UpArmTwistBone': arm * (1 - elbow) * twist * side, f'Bip01 {S} UpperArm': arm * (1 - elbow) * (1 - twist) * side, f'Bip01 {S} Forearm': arm * elbow * (1 - wrist) * side, f'Bip01 {S} ForeTwist': arm * elbow * wrist * side}
    return out
def as_one(weights, at):
    """Buckles, studs and pouches do not bend: all of the thing follows the place it is fixed to."""
    w = {b: float(k[0]) for b, k in weights(np.array([at], float)).items() if k[0] > .001}; return lambda p: w
