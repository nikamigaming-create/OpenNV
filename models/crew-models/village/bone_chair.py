"""The elder's seat: posts of carved wood that end in two old staffs, a hide hung over the rail between them, and a low table before it. The posts end in knuckles.

    blender -b -P film_bone_chair.py [-- look [front,close]]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from props_base import *
from kit import *
from surfaces import *
from bones import *
from small_things import *

CHAIR = 'film_bone_chair'
HIGH = []          # the full detail of whatever was sculpted, for the baking


def carved_post(a, b, r0, r1, tris, seed, bands):
    """A post of old wood with rings, teeth and eyes cut into it."""
    a, b = np.array(a, float), np.array(b, float); h = length(b - a)
    def f(p):
        t = p[:, 2] / h; off = np.stack([.012 * np.sin(p[:, 2] * 5 + seed), .010 * np.sin(p[:, 2] * 4 + seed * 2)], 1); q = p[:, :2] - off.astype(np.float32); r = length(q); g = np.arctan2(q[:, 1], q[:, 0]); rad = r0 + (r1 - r0) * t + .0022 * np.sin(g * 3 + p[:, 2] * 7 + seed); cutn = np.zeros(len(p))
        for kind, z0, z1 in bands:
            m = (z1 - z0) / 2; c = (z0 + z1) / 2; inside = np.abs(p[:, 2] - c) < m
            if kind == 'ring': cutn = np.maximum(cutn, .008 * step(.006, .002, np.abs(np.abs(p[:, 2] - c) - m)))
            if kind == 'teeth': cutn = np.maximum(cutn, inside * .008 * step(.0065, .002, np.abs((p[:, 2] - c) / m - (np.abs(((g / (2 * math.pi) * 9) % 1) - .5) * 4 - 1) * .8) * m * .6))
            if kind == 'cross': u = ((g / (2 * math.pi) * 7) % 1 - .5) * 2 * math.pi * r0 / 7; cutn = np.maximum(cutn, inside * .007 * step(.005, .0015, np.abs(np.abs(u) - np.abs(p[:, 2] - c) * .5)))
            if kind == 'waist': cutn = np.maximum(cutn, .014 * np.cos(np.clip((p[:, 2] - c) / m, -1, 1) * math.pi / 2).clip(0) ** 1.5)
        split = np.maximum(0, .0035 - np.abs(g - 1.1 - .12 * np.sin(p[:, 2] * 9 + seed)) * r) * 3. * step(.2, .5, noise(p * vec(2, 2, 3), seed) + .3); return np.maximum(r - rad + cutn + split + .0018 * noise(p * vec(30, 30, 5), seed), np.maximum(-p[:, 2], p[:, 2] - h) + .004 * noise(p * 40, seed))
    part = sculpt(f, (-r0 * 1.6, -r0 * 1.6, -.02), (r0 * 1.6, r0 * 1.6, h + .02), max(.0024, h / 420), tris, wood('carved_wood', srgb('6b4a2c'), srgb('2a190c'), .5), keep=True); HIGH.append(aim(part[1], a, b, 1)); return aim(part[0], a, b, 1)


def staff(a, b, seed):
    """A staff of grey root wood. It thickens to a knob as big as a fist, worn by every hand that has held it."""
    a, b = np.array(a, float), np.array(b, float); h = length(b - a)
    def f(p):
        z = p[:, 2]
        off = np.stack([.004 * np.sin(z * 9 + seed), .003 * np.sin(z * 7 + seed * 2)], 1)
        r = length(p[:, :2] - off.astype(np.float32))
        shaft = np.maximum(r - (.0225 + .010 * step(h - .13, h - .05, z)), np.maximum(-z, z - (h - .04)))
        head = (length((p - vec(.007 * np.sign(seed - 14), -.004, h - .046)) / vec(1, .94, .88)) - .050) * .9
        d = blend(shaft, head, .022)
        for ring in (h - .185, h - .150): d = np.minimum(d, np.hypot(r - .0235, (z - ring) * .8) - .0065)
        return d + .0022 * noise(p * vec(26, 26, 7), seed) + .0009 * noise(p * vec(90, 90, 22), seed + 1)
    part = sculpt(f, (-.075, -.075, -.02), (.075, .075, h + .03), .0022, 2600, wood('root_wood', srgb('847b64'), srgb('39332a'), .4), keep=True)
    HIGH.append(aim(part[1], a, b, 1))
    return aim(part[0], a, b, 1)


def chair():
    out = []; r = CHANCE; b = bone('chair_bone', srgb('6f6754'), srgb('352b1f'))
    # Posts, seat and rails.
    band = [('ring', .10, .16), ('teeth', .165, .235), ('ring', .24, .30), ('waist', .34, .40), ('ring', .56, .60), ('cross', .605, .745), ('ring', .75, .79)]
    for s in (-1, 1): out.append(carved_post((s * .345, .33, 0), (s * .327, .425, .80), .043, .036, 2200, s + 2, band))
    # Each back post ends in a staff with two rings and a round head, which stands above the shoulder of whoever sits there.
    for s in (-1, 1): out += [staff((s * .333, .405, .66), (s * .322, .485, 1.225), s + 14), bound((s * .3300, .422, .775), (0, .14, 1), .044, .075)]
    for s in (-1, 1): out.append(carved_post((s * .315, -.300, .412), (s * .315, .43, .418), .034, .031, 900, s + 5, [('ring', .02, .06), ('ring', .74, .78)]))
    out.append(carved_post((-.455, -.347, .452), (.455, -.347, .452), .038, .037, 2200, 9, [('ring', .02, .07), ('teeth', .10, .19), ('ring', .20, .24), ('cross', .30, .61), ('ring', .67, .71), ('teeth', .72, .81), ('ring', .84, .89)])); out.append(carved_post((-.42, .305, .452), (.42, .305, .452), .032, .032, 600, 10, [('ring', .05, .1)])); out.append(carved_post((-.39, .452, 1.02), (.39, .454, 1.03), .026, .024, 1100, 11, [('ring', .02, .05), ('cross', .10, .24), ('cross', .54, .68), ('ring', .73, .76)]))
    for i in range(6):
        y = -.225 + i * .098; w = r.uniform(.084, .094)
        def plank(p, i=i, w=w): return block(p, (0, 0, 0), (.36 + .015 * math.sin(i * 3), w / 2, .013), .005) + .0022 * noise(p * vec(3, 26, 26), i) + .0016 * noise(p * vec(9, 60, 60), i + 9)
        k = sculpt(plank, (-.40, -.06, -.03), (.40, .06, .03), .0052, 420, wood('plank', srgb('7a5a3a'), srgb('352213'))); k.rest = k.rest[:, [1, 2, 0]].copy() + r.random(3).astype(np.float32) * 5; out.append(k.move((r.uniform(-.008, .008), y, .487 + r.uniform(-.003, .003)), turned(z=r.uniform(-1.2, 1.2))))
    # Front legs and arms: thigh bones; their knuckles are the hand rests.
    for s in (-1, 1):
        leg = long_bone(.70, 2600, b, seed=s + 3); leg.v[:, 0] *= s; leg.f = [q[::-1] for q in leg.f] if s < 0 else leg.f; out.append(aim(leg, (s * .385, -.30, 0), (s * .372, -.262, .70), 1)); arm = long_bone(.80, 2600, b, seed=s + 8); arm.v[:, 0] *= s; arm.f = [q[::-1] for q in arm.f] if s < 0 else arm.f; out.append(aim(arm, (s * .392, -.375, .705), (s * .352, .43, .755), 1, 90 * s)); post = lambda z: (s * (.345 - .030 * z / 1.27), .33 + .16 * z / 1.27, z); lean = (0, .126, 1); front = lambda z: (s * (.385 - .013 * z / .70), -.30 + .038 * z / .70, z); out += [bound((s * .3865, -.262, .7115), (0, 1, .062), .040, .062), bound(front(.625), (0, .05, 1), .034, .030), bound(post(.70), lean, .042, .045)]
        out += crossing(front(.452), (0, .05, 1), .031, (s * .3766, -.347, .452), (1, 0, 0), .038); out += crossing(post(.452), lean, .040, (s * .335, .305, .452), (1, 0, 0), .032); out += crossing((s * .326, .458, 1.025), lean, .030, (s * .326, .453, 1.025), (1, 0, 0), .025)
        out.append(bound((s * .383, -.283, .44), (0, .05, 1), .036, .05))
    # A string of teeth on the front rail.
    stones = [plain('bead_bone', (srgb('d6c6a0'), srgb('8d774f'))), plain('bead_blue', (srgb('2f6d78'), srgb('1b3f47')), .4), plain('bead_red', (srgb('8c2f1b'), srgb('4d190e')), .5)]
    g = np.linspace(0, math.pi, 30); line = np.stack([-.37 * np.cos(g), -.36 - .008 * np.sin(g), .425 - .085 * np.sin(g) - .012 * np.sin(g * 3)], 1); out.append(tube(line, .0016, 4, HIDE()))
    for i in range(3, 27, 1):
        if i % 3 == 0: out += beads(line[i - 1:i + 2], .006, stones)
        else: h = r.uniform(.022, .036); out.append(tube(smooth_path([line[i], line[i] + np.array([.001, -.004, -h * .5]), line[i] + np.array([.005, -.001, -h])], 5), [.0042, .0050, .0042, .0025, .0005], 6, b))
    return out


def pelt():
    """A hide thrown over the seat: laid close, sagging over the edges, in folds where it hangs."""
    nx, ny = 62, 104; path = smooth_path([(0, .395, 1.02), (0, .315, .92), (0, .275, .72), (0, .235, .565), (0, .14, .525), (0, -.10, .525), (0, -.31, .527), (0, -.382, .47), (0, -.392, .32), (0, -.396, .13)], ny); run = np.linspace(0, 1, ny); x = np.linspace(-1, 1, nx); full = np.interp(run, [0, .10, .16, .28, .36, .46, .60, .68, .76, .86, .93, 1], [.29, .285, .28, .26, .30, .345, .345, .33, .42, .33, .22, .06])
    wob = 1 + .13 * noise(np.stack([np.tile(run[:, None] * 9, (1, 2)).ravel(), np.tile([0, 5.], ny), np.zeros(ny * 2)], 1), 3).reshape(ny, 2); v = np.zeros((ny, nx, 3)); q = grid_faces(ny, nx)
    for j in range(ny):
        u = run[j]; e = np.where(x < 0, full[j] * wob[j, 0], full[j] * wob[j, 1]) * x; at = np.stack([e, e * 0 + u * 4, e * 0], 1); back = 1 - step(.30, .40, u); front = step(.66, .78, u); seat = 1 - back - front; ripple = noise(at * vec(13, .35, 1) + vec(3, 0, 0), 2) + .5 * noise(at * vec(27, .6, 1), 4); soft = noise(at * vec(6, 2.2, 1), 7)
        over = np.maximum(np.abs(e) - .352, 0) * (1 - back); px = np.sign(e) * (np.abs(e) - over * .82) * (1 - .06 * front); p = np.stack([path[j, 0] + px, path[j, 1] + 0 * e, path[j, 2] - over * .92 * (1 - front) - over * .2 * front], 1)
        p[:, 1] += back * (-(np.abs(e) / .30) ** 2 * .085 + .010 * soft); p[:, 1] -= front * ((.004 + .055 * max(u - .68, 0)) * (ripple + .6)); p[:, 2] += seat * (.0045 * (soft + 1) + .0035 * np.maximum(ripple, 0)); v[j] = p
    rest = np.stack([np.repeat(full[:, None], nx, 1) * x, np.zeros((ny, nx)), np.repeat(run[:, None] * 1.5, nx, 1)], -1).reshape(-1, 3); v = v.reshape(-1, 3); n = np.zeros_like(v); t = np.cross(v[q[:, 2]] - v[q[:, 0]], v[q[:, 3]] - v[q[:, 1]]); [np.add.at(n, q[:, k], t) for k in range(4)]; n /= length(n)[:, None]
    if n[ny // 2 * nx + nx // 2][2] < 0: n = -n; q = q[:, ::-1]
    def fell(t):
        x, y, z = t.xyz(t.rest); hair = t.noise(520, 3, .6, t.stretch(t.rest, (1, 1, .08))); lock = t.noise(75, 4, .6, t.stretch(t.rest, (1, 1, .28)), .6); big = t.noise(5, 5); ridge = t.step(x.abs() + (big - .5) * .10, .115, .02)
        c = t.mix(srgb('6e4c2d'), srgb('9c7a50'), t.step(big, .35, .65)); c = t.mix(c, srgb('2e1c10'), (ridge * .85 + t.step(lock, .5, .30) * .45).clamp()); c = t.mix(c, srgb('c2a679'), t.step(x.abs() + (big - .5) * .08, .27, .36) * .6); c = t.mix(c, srgb('b8a07a'), t.step(t.noise(9, 4), .60, .70) * .35); t.done(t.times(c, .45 + hair * .75 + lock * .35), .88, 0., hair * .0014 + lock * .0050)
    fur = surface('fur', fell); skin = Part(v, q, fur, rest); jj, ii = np.r_[np.arange(0, ny - 1, 3), ny - 1], np.r_[np.arange(0, nx - 1, 3), nx - 1]; pick = (jj[:, None] * nx + ii).ravel(); uq = grid_faces(len(jj), len(ii)); g = v[pick]; uq = uq[:, ::-1] if np.cross(g[uq[0, 1]] - g[uq[0, 0]], g[uq[0, 2]] - g[uq[0, 0]]) @ n[pick][uq[0, 0]] > 0 else uq; under = Part((v - n * .0045)[pick], uq, leather('flesh_side', srgb('9a7a55'), srgb('5c4028'), srgb('c4a67c')), rest[pick]); rim = np.r_[np.arange(nx), np.arange(1, ny) * nx + nx - 1, np.arange(nx - 2, -1, -1) + (ny - 1) * nx, np.arange(ny - 2, -1, -1) * nx]; w = np.concatenate([v[rim], (v - n * .0045)[rim]]); m = len(rim); edge = Part(w, [[i, i + m, (i + 1) % m + m, (i + 1) % m] for i in range(m)], fur, np.concatenate([rest[rim], rest[rim]]))
    # Tufts: single hairs would be lost, so locks of them lie on the hide and stand out over its edge.
    r = np.random.default_rng(8); grid = np.arange(ny * nx); along = np.zeros_like(v); w = v.reshape(ny, nx, 3); along = np.gradient(w, axis=0).reshape(-1, 3); along /= np.maximum(length(along), 1e-9)[:, None]; across = np.gradient(w, axis=1).reshape(-1, 3); across /= np.maximum(length(across), 1e-9)[:, None]; side = rest[:, 0] / np.maximum(np.repeat(full, nx), .01); V, F, R, E = [], [], [], []
    def tuft(i, long, wide, lift, out_):
        jitter = r.normal(0, .5) * .008; d = along[i] * r.uniform(.6, 1.1) + across[i] * (side[i] * .7 + r.normal(0, .30)) + out_ * across[i] * np.sign(side[i]) * 1.2; d /= length(d); s = np.cross(n[i], d); a = v[i] + across[i] * jitter + along[i] * r.normal(0, .004) - n[i] * .001; k = len(V); mid = a + d * long * .5 + n[i] * lift; end = a + d * long + n[i] * lift * r.uniform(-.2, .8); V.extend([a - s * wide, a + s * wide, mid - s * wide * .75, mid + s * wide * .75, end]); F.extend([[k, k + 1, k + 3, k + 2], [k + 2, k + 3, k + 4]]); z = r.uniform(-.02, .02); R.extend([rest[i] + np.array([b, 0, c + z]) for b, c in ((-wide, 0), (wide, 0), (-wide, long / 2), (wide, long / 2), (0, long))])
    for i in r.choice(ny * nx, 8200): tuft(i, r.uniform(.020, .040), r.uniform(.0009, .0021), r.uniform(.0015, .0045), 0.)
    for i in np.repeat(rim, 7): tuft(i, r.uniform(.018, .042), r.uniform(.0008, .0018), r.uniform(-.003, .004), .8 if 0 < i % nx < nx - 1 and False else 1.)
    hair = Part(V, F, fur, np.array(R)); return [skin, under, edge, hair]


VIEWS = {CHAIR: {'front': ((0, 0, .80), (0, -3.7, 1.25), 62, (1000, 1300)), 'three': ((0, .02, .78), (2.1, -2.8, 1.45), 60, (1000, 1300)), 'close': ((-.02, .2, 1.18), (-.62, -1.05, 1.42), 48, (1300, 1100)), 'seat': ((.1, -.1, .55), (.85, -1.35, 1.0), 55, (1300, 1000)), 'back': ((0, .2, .8), (-1.7, 3.0, 1.4), 60, (1000, 1300))},}
LIGHTS = [('AREA', (-2.2, -2.4, 2.8), (0, 0, .7), 230, (1, .86, .70), .9), ('AREA', (2.6, -1.2, 1.6), (0, 0, .7), 45, (.65, .78, 1), 1.6), ('AREA', (.8, 2.6, 2.6), (0, 0, .9), 85, (.8, .88, 1), .8)]

if not ARGS or ARGS[0] != 'look':
    count = lambda ps: sum(sum(len(f) - 2 for f in p.f) for p in ps)
    if True:
        bpy.ops.wm.read_factory_settings(use_empty=True); ps = chair(); h = pelt(); print('chair', count(ps), 'hide', count(h), flush=True); a, o = together('bone_chair', ps), together('hide', h); fine = [p for p in ps if p.mat.name not in ('carved_wood', 'root_wood') and not (p.mat.name == 'chair_bone' and len(p.f) > 4000)] + HIGH; hi = together('chair_high', fine); unwrap(a, 60, .0015); bake(a, 'bone_chair', 2048, [hi], .0035, small={'orm': 1024}, two_sided=True); unwrap(o, 60, .0015); bake(o, 'chair_hide', 2048, small={'orm': 512}, two_sided=True); export(CHAIR, [a, o])
for name in [CHAIR]:
    if len(ARGS) < 3 or ARGS[2] == name: look(name, VIEWS[name], LIGHTS, samples=40, only=ARGS[1].split(',') if len(ARGS) > 1 and ARGS[0] == 'look' and ARGS[1] != 'all' else None)
