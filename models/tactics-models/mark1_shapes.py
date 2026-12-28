"""The first advanced power armour, as it stands on the right side of a body at rest, and what is drawn on every plate of it."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from steel import *
from arroyo import Cut, leg_points, trouser_charts
from man import trunk_weights, hip_belt, as_one
S_ = np.sin; C_ = np.cos
def one(**w): w = {'Bip01 ' + k.replace('_', ' '): float(v) for k, v in w.items()}; return lambda p: w
def ring_mix(stations, phi, t):
    """Lines drawn at some angles round the body, and everything between them."""
    n = len(stations); angles = np.array([a for a, _ in stations]); at = np.linspace(0, 1, 9); lines = np.stack([curve(np.c_[np.linspace(0, 1, len(l)), np.array(l)], t.ravel()).reshape(*t.shape, 2) for _, l in stations]); order = np.argsort(angles); a = angles[order]; L = lines[order]; q = np.clip(phi, a[0], a[-1]); k = np.clip(np.searchsorted(a, q) - 1, 0, n - 2); d = np.gradient(L, a, axis=0); i = np.arange(phi.size); f = lambda A, k: A.reshape(n, -1, 2)[k.ravel(), i].reshape(*phi.shape, 2); h = (a[k + 1] - a[k])[..., None]; u = ((q - a[k])[..., None]) / h; d[0] = d[-1] = 0
    return f(L, k) * (2 * u ** 3 - 3 * u ** 2 + 1) + f(d, k) * h * (u ** 3 - 2 * u ** 2 + u) + f(L, k + 1) * (-2 * u ** 3 + 3 * u ** 2) + f(d, k + 1) * h * (u ** 3 - u ** 2)

# The great cowl: one round shell from the neck over both shoulders, higher behind than in front.
COWL = [(90, [(.126, 1.462), (.144, 1.478), (.172, 1.466), (.200, 1.435), (.216, 1.405), (.218, 1.372)]), (62, [(.124, 1.500), (.150, 1.545), (.200, 1.545), (.250, 1.500), (.274, 1.430), (.270, 1.352)]), (40, [(.124, 1.545), (.152, 1.602), (.225, 1.612), (.300, 1.560), (.338, 1.470), (.336, 1.372)]), (0, [(.126, 1.590), (.152, 1.645), (.230, 1.670), (.322, 1.632), (.384, 1.548), (.398, 1.440)]), (-45, [(.132, 1.618), (.158, 1.672), (.222, 1.690), (.295, 1.650), (.342, 1.560), (.350, 1.445)]), (-90, [(.138, 1.612), (.158, 1.652), (.190, 1.654), (.226, 1.610), (.246, 1.530), (.246, 1.425)])]
COWL = [(np.radians(a), l) for a, l in COWL]
def cowl(t, s): phi = np.pi / 2 - np.pi * s; r, z = np.moveaxis(ring_mix(COWL, phi, t), -1, 0); return np.stack([r * C_(phi), r * S_(phi), z], -1)
def draw_cowl(c, P):
    # A seam over the crest of the shoulder, one round the hem, tabs that lock the halves, lifting eyes.
    x, y = c.x, c.y; mid = c.wide * .47; raised(c, rect(x, y, c.wide * .235, c.high * .60, c.wide * .40, c.high * .56, .03), .0022); raised(c, rect(x, y, c.wide * .725, c.high * .58, c.wide * .43, c.high * .60, .03), .0022); groove(c, x - mid, .0024, .0030); groove(c, y - c.high * .90, .0020, .0022); groove(c, y - c.high * .15, .0020, .0020)
    for u, v, w, h in ((mid, .34, .050, .022), (mid, .66, .050, .022), (.05, .52, .060, .030)): raised(c, rect(x, y, u, c.high * v, w, h, .006), .0050); rivet(c, u - w * .32, c.high * v, .0050, .003); rivet(c, u + w * .32, c.high * v, .0050, .003)
    rivets(c, (.03, c.high * .945), (c.wide - .03, c.high * .945), .046, r=.0046, high=.0026); rivets(c, (.03, c.high * .10), (c.wide - .03, c.high * .10), .060, r=.0036, high=.0018); rim(c, .008, .0030, left=False, right=False); weld = np.exp(-((x - c.wide * .86) / .004) ** 2) * smooth(.3, .4, y / c.high) * smooth(.92, .85, y / c.high); c.height += .0016 * weld * (.6 + .4 * ridge(y / .006, 2)); steel(c, c.seed, wear=1.05)

# The arm: along from the shoulder in metres, round it from the top.
ARM0, ELBOW, WRIST = np.array([.200, -.042, 1.467]), np.array([.413, -.049, 1.347]), np.array([.632, -.002, 1.222])
def frame(a, b): d = (b - a) / np.linalg.norm(b - a); u = np.array([0, 0, 1.]); u = u - d * u.dot(d); u /= np.linalg.norm(u); return d, u, np.cross(d, u) * -1
def round_limb(a, b, along, phi, up, fore):
    """A point beside a limb: along it, round it (0 on top, 90 in front), and how far up and forward from its middle."""
    d, u, f = frame(a, b); f = f if f[1] > 0 else -f; return a + d * along[..., None] + u * (up * C_(phi))[..., None] + f * (fore * S_(phi))[..., None]
def pauldron(t, s):
    l = .015 + .205 * t; r = curve([(0, .098), (.2, .120), (.45, .128), (.75, .120), (1, .104)], t)[..., 0]; phi = np.radians(128) * (1 - 2 * s); return round_limb(ARM0, ELBOW, l + .020 * C_(phi) * t, phi, r, r * 1.02)
def draw_pauldron(c, P):
    x, y, w, h = c.x, c.y, c.wide, c.high; groove(c, y - h * .70 - .012 * C_((x / w - .5) * np.pi * 2), .0024, .0030); raised(c, rect(x, y, w * .5, h * .36, w * .30, h * .40, .02), .0030); slots(c, w * .5, h * .36, .070, .0052, 4); rim(c, .009, .0036, top=False); rivets(c, (.022, h * .86), (w - .022, h * .86), .044, r=.0052, high=.0032)
    for u in (.18, .82): raised(c, rect(x, y, w * u, h * .48, .034, .052, .006), .0045); rivet(c, w * u, h * .42, .005, .003); rivet(c, w * u, h * .55, .005, .003)
    steel(c, c.seed, wear=1.15)
def lame(first, long, r0, r1, half):
    def shape(t, s): phi = np.radians(half) * (1 - 2 * s); r = r0 + (r1 - r0) * t; return round_limb(ARM0, ELBOW, first + long * t, phi, r, r)
    return shape
def draw_lame(c, P): rim(c, .007, .0026, top=False); rivets(c, (.02, c.high * .45), (c.wide - .02, c.high * .45), .055, r=.0042, high=.0024); steel(c, c.seed)
def elbow(t, s):
    # Bulges at the point of the elbow, which looks down and back while the arm hangs at rest.
    phi = np.radians(235) + np.radians(88) * (1 - 2 * s); l = -.062 + .124 * t; dome = np.clip(1 - (2 * t - 1) ** 2, 0, 1) ** .5; r = .050 + .030 * dome * (.65 + .35 * np.clip(1 - (2 * s - 1) ** 2, 0, 1)); m = (WRIST - ARM0) / np.linalg.norm(WRIST - ARM0); d, u, f = frame(ARM0, WRIST); f = f if f[1] > 0 else -f; return ELBOW + m * l[..., None] + u * (r * C_(phi))[..., None] + f * (r * S_(phi))[..., None]
def draw_cup(c, P): d = np.hypot((c.x - c.wide / 2) / c.wide, (c.y - c.high / 2) / c.high); raised(c, (d - .27) * c.high, .0032, .002); rivet(c, c.wide / 2, c.high / 2, .012, .004); rim(c, .007, .0026); steel(c, c.seed, wear=1.4)
def vambrace(t, s): l = .052 + .178 * t; phi = np.pi * (1 - 2 * s) + np.pi; r = curve([(0, .062), (.12, .069), (.35, .070), (.7, .060), (1, .053)], t)[..., 0]; return round_limb(ELBOW, WRIST, l, phi, r * .96, r)
def draw_vambrace(c, P):
    x, y, w, h = c.x, c.y, c.wide, c.high; raised(c, rect(x, y, w * .5, h * .52, w * .34, h * .64, .012), .0045); slots(c, w * .5, h * .32, .055, .0042, 3); groove(c, x - w * .16, .002, .0024); groove(c, x - w * .84, .002, .0024); rim(c, .008, .0032, left=False, right=False)
    for u in (.36, .64): rivets(c, (w * u, h * .28), (w * u, h * .78), .040, r=.0045, high=.0026)
    steel(c, c.seed, wear=1.1)

# The trunk of it: height, half its width, back, front.
HULL = Trunk([(.98, .176, -.115, .172), (1.03, .176, -.110, .178), (1.10, .172, -.112, .186), (1.18, .178, -.130, .200), (1.26, .187, -.152, .216), (1.34, .190, -.172, .220), (1.42, .190, -.178, .205), (1.50, .185, -.170, .160)], 2.7)
def breast(t, s): z = 1.47 - .315 * t - .030 * (1 - s) ** 2 * t; phi = np.radians(90 - 78 * s); P = HULL.ring(phi, z, .012); P[..., 1] += .016 * np.exp(-(P[..., 0] / .016) ** 2) * smooth(.05, .4, t) + .020 * np.exp(-(((P[..., 0] - .088) / .062) ** 2 + ((z - 1.325) / .075) ** 2)); return P
def draw_breast(c, P):
    x, y, w, h = c.x, c.y, c.wide, c.high; X, Z = P[..., 0], P[..., 2]; raised(c, rect(X, Z, .098, 1.315, .130, .150, .030), .0040); slots(c, w * .43, h * .84, .070, .0050, 3); groove(c, X - .022, .0020, .0026); rim(c, .009, .0036, left=False, top=False); rivets(c, (w * .13, h * .50), (w * .13, h * .92), .038, r=.0042, high=.0026); rivets(c, (w * .90, h * .30), (w * .90, h * .92), .045, r=.0046, high=.0028); rivets(c, (w * .2, h * .955), (w * .85, h * .955), .042, r=.0042, high=.0024)
    raised(c, rect(X, Z, .125, 1.385, .060, .020, .005), .0040); rivet(c, w * .62, h * .28, .004, .002); steel(c, c.seed, wear=1.1)
def belly(t, s):
    z = 1.190 - .195 * t; phi = np.radians(90 - 84 * s); P = HULL.ring(phi, z, .004); q = t * 3; lap = .0060 * (1 - (q - np.floor(np.clip(q, 0, 2.999)))) - .003; n = np.stack([C_(phi), S_(phi), 0 * phi], -1); return P - n * lap[..., None] * -1 * -1
def draw_belly(c, P):
    q = c.y / c.high * 3; k = q - np.floor(q); c.height += .0050 * smooth(.0, .06, k) * smooth(1.0, .93, k) + .0020 * smooth(.80, .86, k) * smooth(1, .95, k); groove(c, (c.x - .022), .002, .002)
    for i in range(3): rivets(c, (c.wide * .30, c.high * (i + .42) / 3), (c.wide * .92, c.high * (i + .42) / 3), .070, r=.0045, high=.0028)
    steel(c, c.seed, wear=1.1)
def back(t, s): z = 1.44 - .43 * t; phi = np.radians(-90 + 80 * s); P = HULL.ring(phi, z, .010); P[..., 1] += .010 * np.exp(-(P[..., 0] / .02) ** 2); return P
def draw_back(c, P): x, y, w, h = c.x, c.y, c.wide, c.high; raised(c, rect(x, y, w * .60, h * .40, w * .52, h * .48, .03), .0035); [groove(c, y - h * k, .0024, .0032) for k in (.70, .80, .90)]; slots(c, w * .62, h * .55, .080, .0050, 3); rim(c, .008, .003, left=False); rivets(c, (w * .93, h * .06), (w * .93, h * .94), .05, r=.0046, high=.0028); steel(c, c.seed)

def seat(s, line=((0, 0.), (.07, 1.), (.93, 1.), (1, 0.))): return s
def pack(t, s):
    """Half of the box on the back; its first and last places run up the walls of it."""
    def way(q, lo, hi, both_ends):
        # Where the place is across, and how far out of the back.
        a = .10; b = 1 - a if both_ends else 1.01; return lo + (hi - lo) * np.clip((q - a) / (b - a), 0, 1) - (.010 * smooth(a, 0, q) if both_ends else 0) + (.010 * smooth(b, 1, q) if both_ends else 0), smooth(-.04, a * 1.12, q) * (smooth(1.04, b - a * .12, q) if both_ends else 1)
    z, dz = way(t, 1.435, 1.115, True); x, dx = way(1 - s, .125, 0, False); return np.stack([x + .010 * (1 - dx), -.150 - .092 * np.minimum(dx, dz) - .012 * dz * smooth(.1, .5, 1 - s), z], -1)
def draw_pack(c, P):
    X, Z = P[..., 0], P[..., 2]; v = Z - 1.335; r = np.hypot(X - .060, v); a = np.arctan2(v, X - .060); face = smooth(.05, .5, r); out = r - .045; c.height += .0045 * smooth(.0075, .0050, np.abs(r - .047)); inside = smooth(.043, .041, r); blades = ridge(a / (2 * np.pi) * 7 + r * 9, 1.4); hub = smooth(.0125, .0115, r); c.height += inside * (-.0075 + .0045 * blades) * (1 - hub) + .001 * hub; c.occ *= 1 - inside * (.70 - .35 * blades) * (1 - hub)
    for k in (.018, .031): c.height += .0050 * inside * smooth(.0016, .0008, np.abs(r - k))
    c.height += .0050 * inside * smooth(.0016, .0008, np.abs(np.abs(X - .060) - .0)) + 0 * out; raised(c, rect(X, Z, .055, 1.205, .085, .105, .008), .0035)
    for k in range(4): d = rect(X, Z, .055, 1.172 + k * .021, .062, .0065, .003); q = smooth(.0009, -.0009, d); c.height -= .0045 * q; c.occ *= 1 - .8 * q
    steel(c, c.seed, wear=1.2)

LEG = Cut
def thigh(t, s): z = .865 - .320 * t; phi = np.radians(150 - 250 * s); up = .055 * smooth(80, 0, np.abs(np.degrees(phi) - 5)) * (1 - t); z = z + up; lift = .024 - .015 * smooth(115, 150, np.degrees(phi)) - .010 * smooth(-60, -100, np.degrees(phi)); a = leg_points(LEG, np.minimum(z, .80), phi, 1); a[..., 2] = z; o = np.stack([C_(phi), S_(phi), 0 * phi], -1); return a + o * (lift + .004 * S_(np.pi * t))[..., None]
def draw_thigh(c, P): x, y, w, h = c.x, c.y, c.wide, c.high; raised(c, rect(x, y, w * .44, h * .45, w * .46, h * .56, .03), .0040); groove(c, y - h * .84, .0022, .0026); groove(c, x - w * .78, .0022, .0026); slots(c, w * .60, h * .26, .055, .0046, 3); rim(c, .009, .0034); rivets(c, (w * .12, h * .1), (w * .12, h * .9), .05, r=.0046, high=.0028); rivets(c, (w * .2, h * .92), (w * .9, h * .92), .05, r=.0046, high=.0028); steel(c, c.seed)
def knee(t, s): z = .602 - .178 * t; phi = np.radians(172 - 164 * s); a = leg_points(LEG, z, phi, 1); dome = np.clip(1 - (2 * t - 1) ** 2, 0, 1) ** .6 * np.clip(1 - (2 * s - 1) ** 2, 0, 1) ** .5; o = np.stack([C_(phi), S_(phi), 0 * phi], -1); return a + o * (.012 + .040 * dome)[..., None]
def greave(t, s): z = .438 - .318 * t; phi = np.radians(-90 + 360 * s) ; a = leg_points(LEG, np.maximum(z, .16), phi, 1); a[..., 2] = z + .030 * smooth(.6, 1, S_(phi)) * (1 - t); inside = np.maximum(-C_(phi), 0); lift = curve([(0, .016), (.25, .026), (.6, .024), (.85, .022), (1, .030)], t)[..., 0] * (1 - .42 * inside); o = np.stack([C_(phi), S_(phi), 0 * phi], -1); return a + o * lift[..., None]
def draw_greave(c, P): x, y, w, h = c.x, c.y, c.wide, c.high; raised(c, rect(x, y, w * .5, h * .46, w * .26, h * .66, .018), .0050); [groove(c, x - w * k, .0024, .0030) for k in (.27, .73)]; slots(c, w * .5, h * .28, .050, .0046, 3); groove(c, y - h * .86, .0024, .0030); rim(c, .009, .0036, left=False, right=False); [rivets(c, (w * k, h * .12), (w * k, h * .80), .045, r=.0046, high=.0028) for k in (.31, .69)]; rivets(c, (.02, h * .925), (w - .02, h * .925), .05, r=.0046, high=.0026); steel(c, c.seed, wear=1.1, dirt=.8)
BOOT = [(.150, .038, .156, -.092, .058), (.120, .034, .160, -.098, .072), (.095, .030, .166, -.104, .110), (.070, .026, .172, -.108, .160), (.050, .024, .175, -.110, .185), (.030, .023, .177, -.111, .196), (.002, .024, .176, -.110, .194)]
def boot(t, s): z = .150 - .148 * t; phi = np.radians(-90 + 360 * s); a, b, k, f = np.moveaxis(curve(BOOT, z), -1, 0); ox, oy = oval(phi, 2.9); return np.stack([(a + b) / 2 + (b - a) / 2 * ox, (f + k) / 2 + (f - k) / 2 * oy, z], -1)
def draw_boot(c, P): x, y, w, h = c.x, c.y, c.wide, c.high; Y, Z = P[..., 1], P[..., 2]; c.height += .0060 * smooth(.030, .027, Z); groove(c, Z - .033, .0018, .0025); [groove(c, Y - k, .0022, .0034) for k in (.045, .078, .111)]; c.height += .0045 * smooth(.128, .132, Y); rim(c, .008, .003, left=False, right=False, bottom=False); tread = ridge(Y / .022, 5); c.height -= .004 * smooth(.012, .009, Z) * (1 - tread); steel(c, c.seed, wear=1.5, dirt=1.1)
def boot_weights(p): toe = smooth(.095, .150, p[:, 1]) * smooth(.14, .09, p[:, 2]); return {'Bip01 R Foot': 1 - toe, 'Bip01 R Toe0': toe}
def tasset(t, s): z = 1.000 - .215 * t; phi = np.radians(62 - 124 * s); w, k, f = np.moveaxis(curve(LEG.hips, np.minimum(z, 1.0)), -1, 0); ox, oy = oval(phi, 2.4); lift = .026 + .034 * t; low = .035 * (1 - C_(phi)); P = np.stack([(w + lift) * ox, (f + k) / 2 + ((f - k) / 2 + lift) * oy, z + low * t], -1); return P
def draw_tasset(c, P): x, y, w, h = c.x, c.y, c.wide, c.high; groove(c, y - h * .34, .0024, .0034); groove(c, y - h * .67, .0024, .0034); rim(c, .009, .0036, top=False); [rivets(c, (w * .12, h * k), (w * .88, h * k), .05, r=.0048, high=.0030) for k in (.22, .55, .85)]; steel(c, c.seed, wear=1.2)
def cod(t, s): z = 1.000 - .190 * t; x = (.095 - .055 * t ** 1.2) * s; w, k, f = np.moveaxis(curve(LEG.hips, z), -1, 0); y = f + .020 + .016 * S_(np.pi * t * .9) - .30 * x ** 1.6 * 3 - .02 * t ** 3; return np.stack([x, y, z], -1)
def draw_cod(c, P): groove(c, c.y - c.high * .36, .0024, .003); groove(c, c.y - c.high * .68, .0024, .003); rim(c, .008, .003, left=False, top=False); steel(c, c.seed, wear=1.2)
def rump(t, s): z = 1.000 - .165 * t; phi = np.radians(-90 + 50 * s); w, k, f = np.moveaxis(curve(LEG.hips, z), -1, 0); ox, oy = oval(phi, 2.4); lift = .018 + .010 * S_(np.pi * t); return np.stack([(w + lift) * ox, (f + k) / 2 + ((f - k) / 2 + lift) * oy, z + .05 * s ** 2 * t], -1)
def belt(t, s): z = 1.050 - .066 * t; phi = np.pi / 2 - np.pi * s; P = HULL.ring(phi, z, .016 + .006 * S_(np.pi * t)); return P
def draw_belt(c, P):
    x, y, w, h = c.x, c.y, c.wide, c.high; rim(c, .007, .003, left=False, right=False)
    for u in (.12, .26, .40, .54, .68, .82): raised(c, rect(x, y, w * u, h * .5, .045, h * .58, .005), .0060); groove(c, rect(x, y, w * u, h * .5, .034, h * .36, .003), .0012, .0014); rivet(c, w * u, h * .5, .004, .002)
    raised(c, rect(x, y, 0, h * .5, .070, h * .80, .006), .0085); steel(c, c.seed, wear=1.4)
GOWN = Trunk([(.98, .160, -.096, .160), (1.05, .156, -.086, .160), (1.12, .152, -.080, .158), (1.22, .160, -.094, .158), (1.32, .172, -.125, .160), (1.42, .180, -.145, .150), (1.50, .160, -.138, .105), (1.54, .125, -.115, .075)], 2.3)
def under(t, s): return GOWN.ring(np.pi * (1.5 - 2 * s), 1.52 - .56 * t)
def sleeve(t, s): l = -.02 + .505 * t; phi = 2 * np.pi * s + np.pi; upper = round_limb(ARM0, ELBOW, l, phi, 0 * l + 1, 0 * l + 1); d1, d2 = frame(ARM0, ELBOW)[0], frame(ELBOW, WRIST)[0]; k = smooth(.17, .32, l)[..., None]; mid = np.where((l < .2445)[..., None], ARM0 + d1 * l[..., None], ELBOW + d2 * (l - .2445)[..., None]); d = d1 * (1 - k) + d2 * k; d /= np.linalg.norm(d, axis=-1, keepdims=True); u = np.array([0, 0, 1.]) - d * d[..., 2:]; u /= np.linalg.norm(u, axis=-1, keepdims=True); f = np.cross(u, d); r = curve([(0, .070), (.2, .064), (.45, .055), (.55, .054), (.8, .048), (1, .038)], t)[..., 0]; return mid + u * (r * C_(phi))[..., None] + f * (r * S_(phi))[..., None]
def gorget(t, s): phi = np.pi * (1.5 - 2 * s); r = .082 + .018 * t; return np.stack([r * C_(phi), r * 1.05 * S_(phi) - .004, 1.615 - .125 * t], -1)

# The helmet: height, half its width, back, front; then the long snout on it.
SKULL = [(1.892, .003, -.024, -.018), (1.886, .040, -.062, .030), (1.872, .070, -.095, .068), (1.845, .096, -.122, .100), (1.805, .112, -.138, .122), (1.765, .117, -.143, .130), (1.725, .114, -.140, .124), (1.685, .105, -.130, .112), (1.645, .096, -.116, .102), (1.605, .090, -.102, .092), (1.570, .087, -.094, .084)]
def eye_place(x, z):
    """Beside the eye: along it and across it, 1 at its edge."""
    q = np.radians(24); a, b = np.abs(x) - .0530, z - 1.7440; u, v = a * math.cos(q) + b * math.sin(q), -a * math.sin(q) + b * math.cos(q); high = .0205 * (1 - .30 * smooth(-.03, .035, u)); return np.hypot(u / .0365, v / high)
def features(x, z):
    """What stands out of the front of the skull: snout, brows, cheeks, the pits of the eyes."""
    a = np.abs(x); long, wide = np.moveaxis(curve([(1.575, .098, .040), (1.60, .122, .044), (1.63, .118, .045), (1.66, .094, .042), (1.69, .062, .037), (1.72, .026, .028), (1.75, .010, .022), (1.79, .006, .018), (1.84, .005, .016), (1.90, .004, .016)], z), -1, 0)
    snout = long * np.exp(-(a / wide) ** 3.0); brow = .017 * np.exp(-((z - 1.7640 - .36 * a) / .0095) ** 2) * smooth(.112, .085, a) * smooth(.004, .018, a); cheek = -.014 * np.exp(-(((a - .074) / .024) ** 2 + ((z - 1.672) / .026) ** 2)); bone = .010 * np.exp(-((z - 1.7120 - .20 * (a - .06)) / .0100) ** 2) * smooth(.030, .05, a) * smooth(.112, .092, a); pit = -.011 * smooth(1.22, .92, eye_place(x, z)); return snout + brow + cheek + bone + pit
def front_at(x, z): w, k, f = np.moveaxis(curve(SKULL, z), -1, 0); q = (1 - np.clip(np.abs(x) / w, 0, 1) ** 2.2) ** (1 / 2.2); return (f + k) / 2 + (f - k) / 2 * q + features(x, z)
def shell(t, s):
    z = 1.892 - .322 * t ** 1.55; phi = np.pi / 2 - np.pi * s ** 1.12; w, k, f = np.moveaxis(curve(SKULL, z), -1, 0); ox, oy = oval(phi, 2.2); x = w * ox; y = (f + k) / 2 + (f - k) / 2 * oy; y = y + features(x, z) * smooth(-.05, .35, oy) + .004 * np.exp(-(x / .010) ** 2) * smooth(.1, -.2, oy) * -1; return np.stack([x, y, z], -1)
def draw_shell(c, P):
    X, Y, Z = np.moveaxis(P, -1, 0); front = Y > -.02; e = eye_place(X, Z); c.height += np.where(front, .0030 * smooth(.20, .12, np.abs(e - 1.22)), 0); groove(c, np.where(front, 9, X - .0) - .0, .002, 0)
    groove(c, np.where(Y > .02, X - .0225 - .012 * smooth(1.70, 1.60, Z), 9), .0014, .0018); groove(c, np.where(front, Z - 1.806 - .20 * X, 9), .0014, .0018); side = Y + .035; groove(c, side, .0016, .0022); raised(c, np.where(Y < -.035, rect(Y, Z, -.090, 1.765, .075, .110, .012), 9), .0022)
    for k in range(5): d = np.where(Y > .10, rect(X, Z, .034, 1.648 - k * .0135, .030, .0050, .0022), 9); q = smooth(.0007, -.0007, d); c.height -= .0034 * q; c.occ *= 1 - .85 * q; c.height += .0008 * np.exp(-((d - .0014) / .0010) ** 2)
    def bolts(x, z, back=False, r=.0030):
        hit = np.where((Y < 0) == back, np.hypot(X - x, Z - z), 9); j, i = np.unravel_index(hit.argmin(), hit.shape); rivet(c, i * c.px, j * c.px, r, .0016)
    for x, z in ((.012, 1.700), (.012, 1.675), (.012, 1.650), (.012, 1.625), (.012, 1.600), (.050, 1.700), (.080, 1.700), (.030, 1.830), (.060, 1.840), (.090, 1.835), (.100, 1.780), (.104, 1.735), (.095, 1.650), (.088, 1.615)): bolts(x, z)
    for x, z in ((.03, 1.81), (.06, 1.81), (.09, 1.81), (.03, 1.70), (.06, 1.70), (.09, 1.70), (.03, 1.62), (.06, 1.62)): bolts(x, z, True)
    c.height += .0022 * smooth(1.584, 1.581, Z); steel(c, c.seed, dict(tone=srgb('8f8266'), dark=srgb('5a5140'), bright=srgb('c9bea2')), wear=.9, dirt=.7, metal=.62); pit = np.where(front, smooth(1.20, .98, e), 0); c.colour[:] = mix(c.colour, np.broadcast_to(srgb('0c0a08'), c.colour.shape), pit * .85); c.metal *= 1 - pit
