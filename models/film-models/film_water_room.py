"""The place in the vault where the water is watched: a passage of pipes, a wall of gauges, and the window into the tank.

    blender -b -P film_water_room.py [-- look [front,close]]

The passage runs along Y here, which is -Z in the game: open at y -6, its end wall at y 9, the tank behind it.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from surfaces import *
from tiles import *
from steelwork import *

NAME = 'film_water_room'
HALF, HIGH, OPEN, END = 2., 2.9, -6., 9.          # the passage
COLLAR, TALL = 8.0, 3.32                          # before the end wall the ceiling steps up
WINDOW, EYE = np.array([0, 9., 1.65]), 1.10       # middle and radius of the glass
TANK = (9.3, 13.3, 2.5, -.55, 3.45)               # near and far wall, half its width, floor and ceiling
LAMP = np.array([.2, -1.5, 2.7])
PANEL = np.array([1.80, -.75, 1.52])              # middle of the plate with the gauges, facing -X
PAINT, STEEL, TREAD, WALL = 2., 1.1, .48, 2.4
r = np.random.default_rng(44)
S_ = STUFF


# ------------------------------------------------------------------------------------------------ the room itself
def shell():
    out = []; paint, steel = S_['paint'], S_['steel']; long = END - OPEN; n = 34
    for s in (-1, 1):
        out.append(sheet_of((s * HALF, OPEN, -.02), (0, long, 0), (0, 0, HIGH - .30), n, 7, paint, PAINT, out=(-s, 0, 0))); out.append(sheet_of((s * HALF, OPEN, HIGH - .32), (0, COLLAR - OPEN, 0), (-s * .32, 0, .32), n, 1, paint, PAINT, out=(-s, 0, -1)))
        out.append(sheet_of((s * HALF, COLLAR, HIGH - .32), (0, END - COLLAR, 0), (0, 0, TALL - HIGH + .32), 3, 2, paint, PAINT, out=(-s, 0, 0)))
        # Ribs that hold the passage open, and the raised sheets between them.
        for i in range(6):
            y = OPEN + .12 + i * 2.72; out.append(plate((s * (HALF - .055), y, 1.28), (.13, .17, 2.62), paint, PAINT, .012, less=((0, s),))); out.append(plate((s * (HALF - .20), y, HIGH - .20), (.52, .168, .13), paint, PAINT, .012, swing=turned(y=s * 45))); out.append(plate((s * (HALF - .125), y, .13), (.03, .30, .26), steel, STEEL, .006))
            for z in (.35, .95, 1.55, 2.15):
                for k in (-1, 1): out.append(placed(again(BOLT[0]), (s * (HALF - .12), y + k * .052, z), towards((-s, 0, 0))))
            if i == 5: continue
            for a in range(2):
                for z, h in ((.62, 1.02), (1.76, 1.10)): c = y + .085 + (a + .5) * 1.275; out.append(plate((s * (HALF - .006), c, z), (.028, 1.20, h), paint, PAINT, .009, less=((0, s),))); [out.append(placed(again(BOLT[2]), (s * (HALF - .020), c + u * .555, z + w * (h / 2 - .05)), towards((-s, 0, 0)))) for u in (-1, 0, 1) for w in (-1, 1)]
    for i in range(6): y = OPEN + .12 + i * 2.72; out.append(plate((0, y, HIGH - .05), (3.35, .17, .12), paint, PAINT, .012, less=((2, 1),)))
    out.append(sheet_of((-HALF + .32, OPEN, HIGH), (2 * HALF - .64, 0, 0), (0, COLLAR - OPEN, 0), 9, 30, paint, PAINT, out=(0, 0, -1))); out.append(sheet_of((-HALF, COLLAR, HIGH - .32), (2 * HALF, 0, 0), (0, 0, TALL - HIGH + .32), 10, 3, paint, PAINT, out=(0, 1, 0))); out.append(sheet_of((-HALF, COLLAR, TALL), (2 * HALF, 0, 0), (0, END - COLLAR, 0), 8, 2, paint, PAINT, out=(0, 0, -1)))
    return out


def ground():
    """Grating over the drain, tread plate at both sides, and what stands in the drain."""
    out = []; steel, tread = S_['steel'], S_['tread']; w = 1.06
    for i in range(10): y0 = OPEN + i * 1.5; out += net_of_bars(-w, 0 - .006, y0 + .004, y0 + 1.496, steel, STEEL) + net_of_bars(.006, w, y0 + .004, y0 + 1.496, steel, STEEL)
    for s in (-1, 1):
        a = sheet_of((s * w, OPEN, 0), (s * (HALF - w), 0, 0), (0, END - OPEN, 0), 5, 50, tread, TREAD, out=(0, 0, 1)); out.append(a); out.append(plate((s * (w + .012), (OPEN + END) / 2, -.03), (.055, END - OPEN, .075), steel, STEEL, .006)); out.append(sheet_of((s * (w + .01), OPEN, -.62), (0, END - OPEN, 0), (0, 0, .60), 30, 3, S_['concrete'], WALL, out=(-s, 0, 0)))
    out.append(plate((0, (OPEN + END) / 2, -.075), (.07, END - OPEN, .08), steel, STEEL, .006)); [out.append(plate((0, OPEN + i * 1.5, -.085), (2.1, .06, .09), steel, STEEL, .006)) for i in range(11)]
    out.append(sheet_of((-w - .02, OPEN, -.60), (2 * w + .04, 0, 0), (0, END - OPEN, 0), 10, 60, S_['concrete'], WALL, out=(0, 0, 1))); out.append(pipe([(-.55, OPEN, -.42), (-.55, END, -.42)], .075, steel, STEEL, 10)); out.append(pipe([(.62, OPEN, -.46), (.62, END, -.46)], .045, steel, STEEL, 8)); return out


def pools():
    """Water that has gathered: thin skins on the plates, a long one in the drain."""
    m = bpy.data.materials.new('puddle'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.022, .019, .014, 1); b.inputs['Roughness'].default_value = .035; b.inputs['Alpha'].default_value = .62; m.surface_render_method = 'BLENDED'; m.use_backface_culling = True; out = []
    def pool(x, y, a, b_, z, seed, lim=None):
        g = np.arange(36) / 36 * 2 * math.pi; q = np.random.default_rng(seed); k = 1 + sum(q.uniform(.05, .20) / i ** .6 * np.sin(g * i + q.uniform(0, 6.3)) for i in (2, 3, 5, 7)); px, py = x + a * k * np.cos(g), y + b_ * k * np.sin(g)
        if lim: px = np.clip(px, *lim)
        inner = np.stack([x + (px - x) * .90, y + (py - y) * .90, np.full(36, z)], 1); rim = np.stack([px, py, np.full(36, z - .0022)], 1); v = np.r_[[[x, y, z]], inner, rim]; f = [[0, 1 + i, 1 + (i + 1) % 36] for i in range(36)] + [[1 + i, 37 + i, 37 + (i + 1) % 36, 1 + (i + 1) % 36] for i in range(36)]; p = Part(v, f, m); out_ = np.stack([np.cos(g), np.sin(g), 0 * g], 1); p.n = np.r_[[[0, 0, 1.]], np.tile([0, 0, 1.], (36, 1)), (out_ * .5 + [0, 0, .87])].astype(np.float32); p.uv = np.array([v[i][:2] for q_ in f for i in q_]); out.append(p)
    for x, y, a, b_, s in ((1.45, 1.75, .30, .55, 1), (-1.42, -2.5, .26, .60, 2), (-1.5, .95, .22, .42, 3), (1.5, -3.1, .24, .36, 4), (-1.45, 3.9, .28, .7, 5), (1.42, 5.6, .26, .6, 6), (-1.5, 6.9, .22, .5, 7)): pool(x, y, a, b_, .0052, s, (1.10, 1.98) if x > 0 else (-1.98, -1.10))
    for y, l, s in ((-4.6, 1.2, 11), (-1.9, 1.5, 12), (1.2, 1.4, 13), (4.4, 1.6, 14), (7.4, 1.1, 15)): pool(.1 * math.sin(y), y, .72, l, -.592, s, (-1.06, 1.06))
    return out


# ------------------------------------------------------------------------------------------------ the end wall and the tank
def end_wall():
    out = []; paint, steel = S_['paint'], S_['steel']; n = 72; g = np.arange(n + 1) / n * 2 * math.pi; hole = 1.20; d = np.stack([np.cos(g), np.sin(g)], 1); t = np.min(np.stack([np.where(d[:, 0] > 1e-6, HALF / np.maximum(d[:, 0], 1e-6), 99), np.where(d[:, 0] < -1e-6, HALF / np.maximum(-d[:, 0], 1e-6), 99), np.where(d[:, 1] > 1e-6, (TALL - WINDOW[2]) / np.maximum(d[:, 1], 1e-6), 99), np.where(d[:, 1] < -1e-6, (WINDOW[2] + .02) / np.maximum(-d[:, 1], 1e-6), 99)]), 0)
    def wall(y, way, mat, metres, t):          # a wall with a round hole
        rows = [hole + (t - hole) * k for k in (0, .25, .6, 1.)]; v = np.concatenate([np.stack([R * d[:, 0], np.full(n + 1, y), WINDOW[2] + R * d[:, 1]], 1) for R in rows]); f = grid_faces(4, n + 1); f = f if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]])[1] * way > 0 else f[:, ::-1]; p = Part(v, f, mat); p.n = np.tile([0, way, 0.], (len(v), 1)).astype(np.float32); p.uv = (v[f][..., [0, 2]] / metres).reshape(-1, 2); return p
    out.append(wall(END, -1, paint, PAINT, t)); y0, y1, w, z0, z1 = TANK; big = np.min(np.stack([w / np.maximum(np.abs(d[:, 0]), 1e-6), np.where(d[:, 1] > 0, z1 - WINDOW[2], WINDOW[2] - z0) / np.maximum(np.abs(d[:, 1]), 1e-6)]), 0); out.append(wall(y0, 1, S_['concrete'], WALL, big))
    # The frame: a heavy ring with a stepped collar, bolted through the wall; a sleeve behind it.
    ring = [(1.10, .33), (1.10, -.085), (1.112, -.100), (1.165, -.100), (1.175, -.090), (1.185, -.060), (1.20, -.052), (1.385, -.052), (1.40, -.040), (1.40, -.004), (1.43, -.002), (1.43, .02)]; p = spun([(a, -b) for a, b in ring][::-1], 80, steel, STEEL); p = placed(p, WINDOW, turned(x=90)); out.append(p); one = bolt(.034, steel)
    for i in range(20): a = (i + .5) / 20 * 2 * math.pi; out.append(placed(again(one), WINDOW + np.array([1.295 * math.cos(a), -.050, 1.295 * math.sin(a)]), turned(x=90)))
    for i in range(4): a = math.radians(45 + 90 * i); c = WINDOW + np.array([1.21 * math.cos(a), -.078, 1.21 * math.sin(a)]); out.append(plate(c, (.30, .05, .085), steel, STEEL, .012, swing=turned(y=-math.degrees(a)))); out.append(placed(again(BOLT[0]), c + np.array([.10 * math.cos(a), -.025, .10 * math.sin(a)]), turned(x=90)))
    for s in (-1, 1): out.append(plate((s * 1.86, END - .02, 1.6), (.20, .05, 3.2), paint, PAINT, .010))
    out.append(plate((0, END - .02, .09), (3.6, .05, .18), paint, PAINT, .010)); return out


def tank():
    """Concrete, stained where the water has stood: rows of the net lie close about both lines."""
    y0, y1, w, z0, z1 = TANK; con = S_['concrete']; lines = np.array([z0, -.3, 0, .35, .8, 1.2, 1.45, 1.55, 1.585, 1.61, 1.66, 1.75, 1.95, 2.2, 2.42, 2.55, 2.585, 2.61, 2.66, 2.76, 3.0, z1]); ws = (lines - z0) / (z1 - z0); up = (0, 0, z1 - z0); out = [sheet_of((-w, y0, z0), (0, y1 - y0, 0), up, 22, 0, con, WALL, ws=ws, out=(1, 0, 0)), sheet_of((w, y0, z0), (0, y1 - y0, 0), up, 22, 0, con, WALL, ws=ws, out=(-1, 0, 0)), sheet_of((-w, y1, z0), (2 * w, 0, 0), up, 28, 0, con, WALL, ws=ws, out=(0, -1, 0)), sheet_of((-w, y0, z1), (2 * w, 0, 0), (0, y1 - y0, 0), 8, 6, con, WALL, out=(0, 0, -1))]
    s = .17; xs, ys = np.arange(-w - .05, w + .1, s), np.arange(y0 - .05, y1 + .1, s); x, y = np.meshgrid(xs, ys); x, y = x.ravel(), y.ravel(); q = np.stack([x, y, x * 0], 1); z = z0 + .22 + .10 * fbm(q * .7, 4, 3) + .14 * step(1.4, 2.5, np.abs(x)) + .10 * step(12., 13.3, y); v = np.stack([x, y, z], 1); f = grid_faces(len(ys), len(xs)); f = f if np.cross(v[f[0, 1]] - v[f[0, 0]], v[f[0, 2]] - v[f[0, 0]])[2] > 0 else f[:, ::-1]; mud = Part(v, f, S_['cracked']); mud.uv = (v[f][..., :2] / 1.6).reshape(-1, 2); out.append(mud)
    steel = S_['steel']; out.append(pipe(bends([(-1.5, y1 - .30, z1), (-1.5, y1 - .30, .62), (-1.5, y1 - 1.1, .32)], .22), .15, steel, STEEL, 16)); out += flange((-1.5, y1 - .30, 2.05), (0, 0, 1), .15, steel, STEEL, 8) + flange((-1.5, y1 - .30, .95), (0, 0, 1), .15, steel, STEEL, 8)
    # A ladder down the far wall, and a gauge board without figures.
    for k in (-1, 1): out.append(pipe([(1.3 + k * .20, y1 - .12, z1), (1.3 + k * .20, y1 - .12, -.05)], .022, steel, STEEL, 7))
    for i in range(12): out.append(pipe([(1.10, y1 - .12, .10 + i * .29), (1.50, y1 - .12, .10 + i * .29)], .014, steel, STEEL, 6))
    out.append(plate((.35, y1 - .02, 1.7), (.16, .03, 3.0), S_['paint'], PAINT, .006)); [out.append(plate((.35 + (.035 if i % 5 else 0), y1 - .038, .3 + i * .14), (.09 if i % 5 else .16, .008, .016), steel, STEEL, .002)) for i in range(21)]; return out


# ------------------------------------------------------------------------------------------------ left: the pipes
def left_side():
    out = []; paint, steel = S_['paint'], S_['steel']; x = -HALF; runs = {'a': (-1.70, .46, .155, paint), 'b': (-1.72, 1.20, .120, steel), 'c': (-1.80, 1.64, .072, paint), 'd': (-1.84, 1.86, .050, steel), 'e': (-1.70, 2.24, .105, paint)}; line = lambda k, y: np.array([runs[k][0], y, runs[k][1]])
    # The great ones run the whole way; two of them turn aside.
    out.append(pipe([line('a', OPEN), line('a', END)], .155, paint, PAINT, 18)); out.append(pipe(bends([line('b', OPEN), line('b', 3.2), line('b', 3.2) + (0, 0, -.42), line('b', 3.2) + (.02, .9, -.42), line('b', 4.1) + (0, 0, 0), line('b', END)], .15), .120, steel, STEEL, 16)); out.append(pipe([line('c', OPEN), line('c', END)], .072, paint, PAINT, 12)); out.append(pipe(bends([line('d', OPEN), line('d', -1.0), line('d', -1.0) + (0, 0, .70), (-1.35, -1.0, 2.70), (-1.35, 9., 2.70)], .10), .050, steel, STEEL, 10)); out.append(pipe(bends([line('e', OPEN), line('e', 1.6), line('e', 1.6) + (0, 0, 1.0)], .17), .105, paint, PAINT, 16))
    for i in range(4): z = 2.02 + i * .062; out.append(pipe(bends([(-1.93, -1. + .06 * i, 3.), (-1.93, -1. + .06 * i, z), (-1.93, END, z)], .06, 3), .017, steel, STEEL, 7))
    for y in (-2.05, 2.55): out.append(pipe(bends([line('a', y) + (0, 0, .1), (-1.70, y, 1.0), (-1.70 + .0, y, 3.)], .1), .062, steel, STEEL, 12)); out += flange((-1.70, y, .72), (0, 0, 1), .062, steel, STEEL, 6, .014, 16) + flange((-1.70, y, 2.62), (0, 0, 1), .062, steel, STEEL, 6, .014, 16)
    for k, ys in (('a', (-4.9, -2.75, -.1, 1.55, 4.2, 6.5)), ('b', (-4.2, -1.45, .55, 2.75, 5.8)), ('c', (-3.1, 1.15, 4.9)), ('e', (-3.7, -.35, 1.12))):
        for y in ys: out += flange(line(k, y), (0, 1, 0), runs[k][2], runs[k][3] if k != 'a' else steel, STEEL, 8 if runs[k][2] > .1 else 6, .020 if runs[k][2] > .1 else .013, 20 if runs[k][2] > .1 else 16)
    # Brackets and clamps from the wall.
    for y in (-5., -3.25, -1.75, .15, 2.0, 3.75, 5.3, 7.2):
        out.append(plate((x + .05, y, 1.36), (.07, .07, 2.05), steel, STEEL, .006))
        for k in 'abcd' if y < -1 or y > 9 else 'abc':
            c = line(k, y); R = runs[k][2]
            if k == 'b' and 3. < y < 4.3: continue
            out.append(plate(((x + c[0]) / 2, y, c[2] - R - .016), (c[0] - x + R, .055, .026), steel, STEEL, .004)); g = np.linspace(0, 2 * math.pi, 15); out.append(placed(spun([(R + .001, -.020), (R + .008, -.020), (R + .008, .020), (R + .001, .020)], 18, steel, STEEL), c, towards((0, 1, 0))))
    return out


def valve(at, way, along, radius, wheel, tone):
    """A gate valve on a pipe: body, bonnet, stem and a wheel to turn. For the baked picture."""
    iron = CASTING; T = towards(way); at = np.array(at, float); q = radius; out = []; body = lathe([(q * 1.02, -q * 1.9), (q * 1.45, -q * 1.35), (q * 1.55, 0), (q * 1.45, q * 1.35), (q * 1.02, q * 1.9)], 18, iron); out.append(body.move(at, towards(along)))
    neck = lathe([(q * .95, q * .6), (q * .95, q * 1.55), (q * 1.35, q * 1.60), (q * 1.35, q * 1.82), (q * 1.30, q * 1.84), (q * 1.35, q * 1.88), (q * 1.35, q * 2.08), (q * .75, q * 2.14), (q * .55, q * 2.6), (q * .42, q * 2.9), (q * .44, q * 3.1), (q * .1, q * 3.15), (.001, q * 3.15)], 18, iron); out.append(neck.move(at, T)); top = q * 3.1 + .10; out.append(tube(np.array([at + T[:, 2] * q * 3.0, at + T[:, 2] * (top + .05)]), .011, 8, STEEL_BARE))
    for i in range(6): g = (i + .5) / 6 * 2 * math.pi; out.append(lathe([(q * .13, 0), (q * .13, q * .10), (.001, q * .11)], 6, STEEL_BARE).move(at + T @ np.array([q * 1.15 * math.cos(g), q * 1.15 * math.sin(g), q * 2.08]), T))
    hub = at + T[:, 2] * top; red = enamel('wheel_' + tone, srgb(tone), 1.); g = np.linspace(0, 2 * math.pi, 29); wob = 1 + .035 * np.cos(g * 10); out.append(tube(hub + (np.stack([wheel * np.cos(g) * wob, wheel * np.sin(g) * wob, 0 * g], 1) @ T.T), wheel * .085, 8, red, caps=False)); out.append(lathe([(.030, -.018), (.034, -.014), (.034, .014), (.022, .022), (.001, .022)], 14, red).move(hub, T)); out.append(lathe([(.015, .020), (.015, .032), (.001, .033)], 6, STEEL_BARE).move(hub, T))
    for i in range(5): a = i / 5 * 2 * math.pi + .3; d = np.array([math.cos(a), math.sin(a), 0]); e = np.array([-d[1], d[0], 0]); out.append(tube(hub + smooth_path([d * .025 - (0, 0, .004), d * wheel * .5 + e * wheel * .10 - (0, 0, .016), d * wheel * .97], 6) @ T.T, [.011, .0095, .009, .009, .0095, .011], 6, red, flat=.7))
    return out


# ------------------------------------------------------------------------------------------------ surfaces for the baked picture
def enamel(name, tone, worn=1., grime=.5):
    """Paint on steel: knocked off at the edges, rust creeping under it."""
    def build(t):
        mid = t.noise(38, 6, .68); big = t.noise(5, 4); fine = t.noise(300, 3); rim = t.rims(.007); edge = t.step(rim + (mid - .5) * .45 * worn, .035, .11); spot = t.step(mid * .8 + big * .2, .590, .615); gone = (edge + spot).clamp(); rust = t.step(gone * .6 + mid * .4 + rim * .8, .34, .72); dirt = (t.step(big, .44, .68) * .55 + t.step(fine * .5 + mid * .5, .50, .62) * .35) * grime
        c = t.mix(tone, tuple(k * .72 for k in tone), t.step(big, .35, .7)); c = t.mix(c, srgb('5b3219'), rust * .55); c = t.mix(c, t.mix(srgb('4a4743'), srgb('5e3319'), t.step(fine, .40, .62)), gone); c = t.mix(c, srgb('1d1710'), dirt * .8); t.done(t.times(c, .85 + fine * .3), (.44 + gone * .22 + dirt * .25 + (mid - .5) * .2).clamp(), gone * .55, mid * .0005 + fine * .00012 - gone * .0005)
    return surface(name, build)


def picture_sign():
    """A drop struck through by nothing, a wave beneath it: water, for whoever cannot read."""
    def build(t):
        x, y, z = t.xyz(t.rest); worn = t.noise(40, 6, .7); edge = t.step(x.abs(), .150, .152) + t.step(z.abs(), .215, .217); line = t.step(x.abs(), .137, .139) * (1 - edge) + t.step(z.abs(), .202, .204) * (1 - edge); zz = z - .055; round_ = (x * x + (zz + .02) ** 2.) ** .5; drop = (t.step(round_, .063, .060) + t.step(x.abs() - (.085 - zz) * .50 * t.step(zz, .0, .001), .001, -.001) * t.step(zz, .085, .084) * t.step(zz, -.001, .004)).clamp(); wave = t.step((z + .105 + (x * 62).sin() * .011).abs(), .0095, .0075) + t.step((z + .150 + (x * 62 + 1.6).sin() * .011).abs(), .0095, .0075); wave = wave * t.step(x.abs(), .118, .114)
        c = t.mix(srgb('b8963a'), srgb('8f742f'), t.step(t.noise(8, 4), .4, .7)); c = t.mix(c, srgb('17140f'), (line + drop + wave).clamp() * .94); gone = t.step(worn + (t.edges() - .5) * .8, .66, .70); c = t.mix(c, srgb('563019'), gone); t.done(c, .5 + gone * .3, gone * .3, worn * .0004 - gone * .0004)
    return surface('sign_paint', build)


# ------------------------------------------------------------------------------------------------ right: tanks, gauges, switches
def pressure_tank(x, y, tone):
    out = []; paint, steel = S_['paint'], S_['steel']; R = .30; dome = [(R * math.sin(a), .17 * (1 - math.cos(a))) for a in np.linspace(0, math.pi / 2, 7)]; low, high = .32, 2.02; prof = [(a, low + b - .17 + .0) for a, b in dome] + [(R, low + .02), (R + .004, low + .026), (R + .004, low + .036), (R, low + .042), (R, 1.15), (R + .004, 1.157), (R + .004, 1.167), (R, 1.174), (R, high - .02)] + [(a, high + .17 - b - .02) for a, b in dome[::-1]]; p = spun(prof, 30, paint, PAINT); p.extra[:] = tone; out.append(placed(p, (x, y, 0), turned(z=r.uniform(0, 360))))
    for i in range(3): a = i / 3 * 2 * math.pi + .5; out.append(plate((x + .24 * math.cos(a), y + .24 * math.sin(a), .17), (.07, .012, .36), steel, STEEL, .003, swing=turned(z=math.degrees(a)))); out.append(plate((x + .25 * math.cos(a), y + .25 * math.sin(a), .008), (.12, .10, .014), steel, STEEL, .003, swing=turned(z=math.degrees(a))))
    for z in (.70, 1.62): out.append(placed(spun([(R + .001, -.028), (R + .008, -.028), (R + .008, .028), (R + .001, .028)], 30, steel, STEEL), (x, y, z))); out.append(plate(((x + HALF) / 2 + .13, y, z), (HALF - x - .22, .05, .05), steel, STEEL, .005))
    out.append(pipe([(x, y, 2.14), (x, y, 3.)], .036, steel, STEEL, 10)); out += flange((x, y, 2.30), (0, 0, 1), .036, steel, STEEL, 6, .010, 14); out.append(pipe(bends([(x, y, .18), (x, y, .07), (HALF + .05, y, .07)], .06), .036, steel, STEEL, 10)); return out


def right_side():
    out = []; paint, steel = S_['paint'], S_['steel']
    for y, tone in ((2.05, .0), (2.78, .55), (3.51, .0)): out += pressure_tank(1.60, y, tone)
    # Conduit: from the gauge plate down and up, and along the wall to the switch boxes.
    for i, y in enumerate(np.linspace(-1.22, -.28, 7)): out.append(pipe(bends([(1.90, y, 1.05), (1.90, y, .62 - .05 * i), (1.90, -3.4 if i < 4 else 1.4, .62 - .05 * i)], .06, 3), .016, steel, STEEL, 7))
    for y in (-2.45, -3.15, .62): out.append(pipe([(1.92, y, 1.55), (1.92, y, 2.95)], .018, steel, STEEL, 7)); out.append(pipe([(1.92, y + .07, 1.55), (1.92, y + .07, 2.95)], .013, steel, STEEL, 6))
    for y in (-.95, -.55): out.append(pipe(bends([(1.90, y, 1.95), (1.90, y, 2.30), (1.90, y + (1.6 if y > -.6 else -3.2), 2.30), (1.90, y + (1.6 if y > -.6 else -3.2), 2.95)], .08, 4), .022, steel, STEEL, 8))
    for z, y0 in ((.30, OPEN), (.18, OPEN)): out.append(pipe([(1.90, y0, z), (1.90, 1.55, z)], .038, steel, STEEL, 10))
    for y in (-4.4, -2.0, .3): out.append(plate((1.955, y, .42), (.05, .05, .62), steel, STEEL, .005)); out.append(plate((1.90, y, .235), (.14, .05, .03), steel, STEEL, .004))
    for y in (5.0, 6.1): out.append(plate((1.86, y, 1.05), (.28, .72, 1.75), paint, PAINT, .014)); out.append(plate((1.712, y, 1.05), (.022, .62, 1.60), paint, PAINT, .008)); out.append(plate((1.695, y + .24, 1.05), (.03, .03, .16), steel, STEEL, .008)); [out.append(plate((1.698, y - .02, 1.60 - .03 * k), (.010, .34, .012), steel, STEEL, .003, swing=turned(y=24))) for k in range(7)]
    return out


def gauges():
    """The plate with six round gauges, its needles apart from it; the switch boxes beside it."""
    out, needles = [], []; grey = enamel('panel_grey', srgb('716e60'), .8); dark = enamel('box_green', srgb('4a5a48'), 1.); black = plain('bakelite', (srgb('1d1916'), srgb('0d0b0a')), .35, grain=90, relief=.0002, wear=.5); chrome = metal('bezel', srgb('8f8b80'), srgb('4a3a26'), .30, .5, .6); face = dials_picture(); faces = []; T = turned(z=-90); put = lambda p, at: out.append(p.move(np.array(at) @ T.T + PANEL, T))          # drawn facing -Y, then turned to the wall
    put(rboxed((1.30, .16, .84), grey, .010).move((0, .10, 0)), (0, 0, 0)); put(rboxed((1.20, .02, .74), grey, .005).move((0, .012, 0)), (0, 0, 0))
    for x in (-.57, .57):
        for z in (-.34, .34): put(lathe([(.012, 0), (.012, .004), (.007, .008), (.001, .008)], 10, chrome).move((0, 0, 0), turned(x=90)), (x, .002, z))
    for i in range(6):
        c = np.array([(i % 3 - 1) * .385, 0, .175 - .355 * (i // 3)]); disc = lathe([(.118, 0), (.060, 0), (.001, 0)], 40, face); disc.v = disc.v[:, [0, 2, 1]]; disc.f = [q[::-1] if np.cross(disc.v[q[1]] - disc.v[q[0]], disc.v[q[2]] - disc.v[q[0]])[1] > 0 else q for q in disc.f]; u = disc.v[:, [0, 2]] / .118 * .49 + .5; disc.uv = np.array([(u[k] + (i % 3, 2 - i // 3)) / 3 for q in disc.f for k in q]); put(disc.move((0, -.008, 0)), c); faces.append(out.pop()); put(lathe([(.148, .0), (.150, .006), (.150, .030), (.144, .038), (.130, .040), (.122, .034), (.118, .008)], 44, chrome).move((0, 0, 0), turned(x=90)), c)
        for a in (45, 165, 285): g = math.radians(a); put(lathe([(.0055, .036), (.005, .042), (.001, .042)], 7, chrome).move((.138 * math.cos(g), 0, .138 * math.sin(g)), turned(x=90)), c)
        body = [tube(np.array([(0, 0, -.030), (0, 0, .0), (0, 0, .070), (0, 0, .100)]), [.0045, .0042, .0026, .0006], 6, black, flat=.45, up=(0, 1, 0)), lathe([(.010, -.003), (.011, 0), (.009, .004), (.001, .005)], 14, chrome).move((0, 0, 0), turned(x=90))]; body[0].v[:, 1] *= 1; needles.append((body, np.array([c[0], -.017, c[2]]) @ T.T + PANEL))
    # A row of lamps and a knob under the gauges.
    glass = [plain('lens_red', (srgb('7a1a10'), srgb('4a0f0a')), .18), plain('lens_amber', (srgb('a8701c'), srgb('6d4511')), .18), plain('lens_green', (srgb('35552f'), srgb('1f3520')), .18)]
    for i in range(6): c = (-.385 + i * .154, 0, -.385 + .0); put(lathe([(.017, 0), (.017, .008), (.013, .010)], 14, chrome).move((0, 0, 0), turned(x=90)), c); put(lathe([(.013, .006), (.012, .014), (.007, .020), (.001, .022)], 12, glass[(0, 1, 2, 2, 1, 0)[i]]).move((0, 0, 0), turned(x=90)), c)
    for y, z, w, h in ((-2.42, 1.42, .40, .56), (-3.12, 1.42, .40, .56), (.66, 1.40, .34, .48)):          # switch boxes with a lever at the side
        at = np.array([1.90, y, z]); out.append(rboxed((.20, w, h), dark, .010).move(at)); out.append(rboxed((.018, w - .05, h - .05), dark, .006).move(at + (-.108, 0, 0))); out.append(rboxed((.026, .024, .075), black, .006).move(at + (-.128, w * .36, 0)));
        for k in (-1, 1): out.append(tube(np.array([at + (-.106, -w / 2 + .012, k * h * .30 - .035), at + (-.106, -w / 2 + .012, k * h * .30 + .035)]), .009, 8, dark))
        a = at + (-.03, w / 2 + .012, -.02); e = a + (-.115, .018, .135 if y != -3.12 else -.13); out.append(lathe([(.030, 0), (.030, .020), (.022, .026), (.001, .026)], 14, chrome).move(a - (0, .014, 0), turned(x=-90))); out.append(tube(smooth_path([a, (a + e) / 2 + (0, .012, 0), e], 6), .0085, 7, chrome)); out.append(lathe([(.001, -.024), (.015, -.018), (.020, 0), (.015, .018), (.001, .024)], 12, enamel('knob_red', srgb('7c2216'), .8)).move(e)); out.append(lathe([(.016, 0), (.016, .010), (.011, .018), (.001, .020)], 12, glass[0 if y == -3.12 else 2]).move(at + (-.118, 0, h * .36), towards((-1, 0, 0))))
    return out, needles, faces


def rboxed(size, mat, edge=.006):
    x, y, z = np.array(size) / 2; e = min(edge, min(size) * .3); v = [(sx * (x - (k != 0) * e), sy * (y - (k != 1) * e), sz * (z - (k != 2) * e)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1) for k in range(3)]; import bmesh; b = bmesh.new(); [b.verts.new(p) for p in v]; bmesh.ops.convex_hull(b, input=b.verts); bmesh.ops.dissolve_limit(b, angle_limit=.01, verts=b.verts, edges=b.edges); b.verts.ensure_lookup_table(); b.verts.index_update(); p = Part([tuple(w.co) for w in b.verts], [[w.index for w in f.verts] for f in b.faces], mat); b.free(); p.smooth = False; return p


# ------------------------------------------------------------------------------------------------ ceiling and lamp
def overhead():
    out = []; paint, steel = S_['paint'], S_['steel']
    for i in range(9): y = OPEN + .78 + i * 1.56; out.append(plate((-.72, y, 2.66), (.56, 1.53, .33), steel, STEEL, .008, turn=True)); out.append(plate((-.72, y + .78, 2.66), (.592, .030, .362), steel, STEEL, .005)); [out.append(plate((-.72, y + d, 2.66), (.572, .012, .342), steel, STEEL, .003)) for d in (-.38, 0, .38)]
    for y in (-3.4, .5, 4.6): out.append(plate((-.72, y, 2.488), (.34, .46, .02), paint, PAINT, .004)); [out.append(plate((-.72, y - .18 + .045 * k, 2.474), (.29, .030, .004), steel, STEEL, .001, swing=turned(x=28))) for k in range(9)]
    out.append(pipe([(.98, OPEN, 2.64), (.98, COLLAR + .1, 2.64)], .13, steel, STEEL, 18)); [out.append(placed(spun([(.131, -.014), (.140, -.012), (.142, 0), (.140, .012), (.131, .014)], 22, steel, STEEL), (.98, y, 2.64), towards((0, 1, 0)))) for y in np.arange(OPEN + .5, COLLAR, .95)]
    for x in (-.16, .56, 1.38): out.append(pipe([(x, OPEN, 2.80), (x, COLLAR + .1, 2.80)], .024 if x != .56 else .038, steel, STEEL, 9))
    for y in np.arange(OPEN + .4, COLLAR, 1.6): out.append(plate((.95, y, 2.86), (1.15, .05, .03), steel, STEEL, .004))
    return out


def slack():
    """Cables, hoses and their clamps; the extinguisher, the sign, the stool and the mug."""
    out = []; rubber = plain('rubber', (srgb('23211e'), srgb('100f0d')), .62, grain=120, relief=.0004, wear=.3); red_hose = plain('red_hose', (srgb('5e2a1c'), srgb('2f1610')), .7, grain=120, relief=.0004); q = np.random.default_rng(7)
    for i in range(7):
        x = .10 + .034 * i; pts = [(x + q.uniform(-.012, .012), y, 2.735 - (.05 + .02 * q.random()) * (k % 2)) for k, y in enumerate(np.arange(OPEN, COLLAR + .4, .8))]; out.append(tube(smooth_path(pts, 46), q.uniform(.0085, .0135), 6, rubber if i != 3 else red_hose, caps=False))
    for y in np.arange(OPEN + .02, COLLAR, 1.6): out.append(rboxed((.30, .035, .010), STEEL_BARE, .002).move((.20, y, 2.752)))
    # A hose hung in loops on a hook by the pipes, one end on the plates, and a slack one between two valves.
    c = np.array([-1.50, -4.35, 1.42]); g = np.linspace(0, 3.6 * 2 * math.pi, 84); loops = np.stack([c[0] + .020 * np.sin(g * .5) + g * .0035, c[1] + (.215 + .012 * np.sin(g * 1.3)) * np.sin(g), c[2] + (.27 + .015 * np.cos(g * .7)) * np.cos(g)], 1); tail = [loops[-1] + (.03, .06, -.12), (-1.38, -4.0, .55), (-1.36, -3.75, .05), (-1.42, -3.2, .025), (-1.28, -2.8, .025)]; out.append(tube(np.r_[loops, smooth_path([loops[-1]] + tail, 26)[1:]], .0165, 8, rubber)); out.append(tube(np.array([(-1.62, -4.35, 1.66), (-1.42, -4.35, 1.655), (-1.39, -4.35, 1.70)]), .012, 7, STEEL_BARE)); out.append(lathe([(.017, -.05), (.023, -.045), (.023, .02), (.020, .025), (.020, .05), (.012, .05)], 14, BRASS).move((-1.265, -2.755, .026), towards((.4, 1, 0))))
    out.append(tube(smooth_path([(-1.60, -.62, 1.08), (-1.44, -.50, .92), (-1.36, -.15, .72), (-1.40, .25, .80), (-1.58, .38, 1.06)], 26), .021, 9, red_hose)); [out.append(lathe([(.024, -.03), (.030, -.026), (.030, .026), (.024, .03)], 12, BRASS).move(p, towards(w))) for p, w in (((-1.60, -.62, 1.08), (.6, .4, -.6)), ((-1.58, .38, 1.06), (.6, -.4, -.8)))]
    # Extinguisher on the end wall, right of the window.
    e = np.array([1.70, 8.80, .86]); red = enamel('extinguisher', srgb('7e1d13'), .8); prof = [(.001, 0), (.070, .002), (.078, .012), (.078, .40), (.070, .445), (.045, .478), (.026, .490), (.026, .512), (.001, .512)]; out.append(lathe(prof, 26, red).move(e)); out.append(lathe([(.080, .10), (.080, .125), (.078, .125)], 26, STEEL_BARE).move(e)); out.append(lathe([(.080, .33), (.080, .355), (.078, .355)], 26, STEEL_BARE).move(e)); out.append(rboxed((.055, .12, .035), BRASS, .006).move(e + (0, -.01, .528))); out.append(tube(np.array([e + (0, .02, .552), e + (0, -.06, .562), e + (0, -.125, .548)]), .008, 6, STEEL_BARE, flat=.6)); out.append(tube(np.array([e + (0, .0, .518), e + (0, -.06, .516), e + (0, -.120, .498)]), .007, 6, STEEL_BARE, flat=.6)); out.append(tube(smooth_path([e + (.02, .0, .53), e + (.085, -.02, .50), e + (.105, -.02, .36), e + (.098, -.02, .16)], 14), .0095, 7, rubber)); out.append(lathe([(.010, .10), (.013, 0), (.020, -.06), (.017, -.06), (.001, 0)], 12, rubber).move(e + (.098, -.02, .10))); out.append(rboxed((.10, .10, .02), STEEL_BARE, .003).move(e + (0, .06, .20)));
    s = np.array([-1.70, 8.965, 1.52]); sign = rboxed((.31, .008, .44), picture_sign(), .002); sign.rest = sign.v.copy(); out.append(sign.move(s)); [out.append(lathe([(.008, 0), (.007, .004), (.001, .005)], 8, STEEL_BARE).move(s + (x, -.004, z), turned(x=90))) for x in (-.142, .142) for z in (-.207, .207)]
    # Stool and mug.
    o = np.array([1.30, .98, 0]); out.append(lathe([(.001, .600), (.155, .600), (.168, .606), (.170, .616), (.160, .628), (.12, .626), (.001, .622)], 32, enamel('stool_seat', srgb('6c5b3c'), 1.3)).move(o)); legs = []
    for i in range(4): a = math.radians(45 + 90 * i); d = np.array([math.cos(a), math.sin(a), 0]); out.append(tube(np.array([o + d * .115 + (0, 0, .605), o + d * .155 + (0, 0, .30), o + d * .195 + (0, 0, .012)]), .0125, 9, STEEL_BARE)); out.append(lathe([(.017, 0), (.018, .02), (.014, .03)], 10, rubber).move(o + d * .196))
    for z, k in ((.20, .168), (.40, .142)): g = np.linspace(0, 2 * math.pi, 29); out.append(tube(o + np.stack([k * np.cos(g), k * np.sin(g), 0 * g + z], 1), .0075, 6, STEEL_BARE, caps=False))
    m = o + (.035, -.03, .627); cup = enamel('mug', srgb('b9b29c'), .7); out.append(lathe([(.001, .001), (.036, 0), (.040, .004), (.041, .088), (.043, .092), (.040, .093), (.0375, .088), (.036, .010), (.001, .008)], 28, cup).move(m)); out.append(tube(smooth_path([(.040, 0, .078), (.066, 0, .074), (.070, 0, .045), (.060, 0, .022), (.039, 0, .018)], 12) + m, .0048, 7, cup, flat=1.5)); out.append(lathe([(.037, .052), (.001, .052)], 24, plain('coffee', (srgb('1c100a'), srgb('0e0805')), .08)).move(m)); return out


def lamp():
    """A bulb in a cage; its origin is the lamp's place."""
    iron = enamel('lamp_iron', srgb('6b675a'), 1.); out = [lathe([(.001, .115), (.060, .115), (.066, .108), (.066, .085), (.050, .078), (.050, .050), (.044, .044), (.001, .044)], 24, iron), tube(np.array([(0, 0, .11), (0, 0, .20)]), .013, 10, iron)]
    for z, k in ((.040, .058), (-.030, .070), (-.090, .050)): g = np.linspace(0, 2 * math.pi, 25); out.append(tube(np.stack([k * np.cos(g), k * np.sin(g), 0 * g + z], 1), .0032 if z < .03 else .005, 6, iron, caps=False))
    for i in range(6): a = i / 6 * math.pi * 2; d = np.array([math.cos(a), math.sin(a), 0]); out.append(tube(smooth_path([d * .056 + (0, 0, .055), d * .066 + (0, 0, .01), d * .071 + (0, 0, -.03), d * .052 + (0, 0, -.09), d * .004 + (0, 0, -.118)], 9), .0030, 6, iron, caps=False))
    bulb = lathe([(.001, -.082), (.018, -.078), (.034, -.062), (.040, -.040), (.036, -.016), (.024, .010), (.018, .044)], 22, glow()); return out, [bulb]


def glow():
    m = bpy.data.materials.get('lamp_glow')
    if not m: m = bpy.data.materials.new('lamp_glow'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (1, .83, .55, 1); b.inputs['Emission Color'].default_value = (1, .72, .38, 1); b.inputs['Emission Strength'].default_value = 6.
    return m


def runs():
    """Rust that has run down from flanges, bolts and brackets."""
    out = []; m = drips_picture(); q = np.random.default_rng(3)
    def on(c, u, w, h, k): c, u = np.array(c, float), np.array(u, float); p = sheet_of(c - u * w / 2 - (0, 0, h), u * w, (0, 0, h), 1, 2, m, 1., out=(-np.sign(c[0]) if abs(u[1]) > .5 else 0, -1 if abs(u[1]) < .5 else 0, 0)); f = np.array(p.f); a = (p.v[f] - p.v.min(0)); side = a @ np.abs(u) / w; p.uv = np.stack([(k + .02 + .96 * side) / 4, a[..., 2] / h], -1).reshape(-1, 2); out.append(p)
    for s in (-1, 1):
        for y in np.arange(OPEN + .5, 8.6, .62): on((s * (HALF - .0235), y + q.uniform(-.1, .1), q.choice([1.18, 2.36, 1.14, 1.9])), (0, 1, 0), q.uniform(.22, .55), q.uniform(.4, 1.05), int(q.integers(4)))
    for x, z, h in ((-1.05, .62, .55), (.0, .235, .20), (1.05, .62, .55), (-1.5, 2.9, .9), (1.55, 2.9, .9)): on((x, END - .004, z), (1, 0, 0), .5, h, int(q.integers(4)))
    return out


# ------------------------------------------------------------------------------------------------ all of it
def look_of(t, x, y, z, pos):
    """Grime in the corners, damp at the foot, and in the tank the two lines where the water stood."""
    big = t.noise(.8, 5, .6, pos); mid = t.noise(4., 5, .65, pos); wide, near = t.open(.9, samples=24), t.open(.12, samples=16); shade = (wide * .55 + .45) * (near * .5 + .5) * 1.10; B = 1 / BRIGHT; run = t.noise(1.4, 5, .65, t.point(x * 3., y * 3., z * .25)); c = t.mix((B, B * .98, B * .92), (B * .74, B * .68, B * .58), t.step(big * .6 + mid * .4, .40, .62)); c = t.mix(c, (B * .62, B * .74, B * .66), t.extra)
    c = t.mix(c, (B * .50, B * .42, B * .32), t.step(run, .52, .66) * .55); foot = t.step(z + (mid - .5) * .5, .55, .02) * t.step(z, -.1, -.02); c = t.mix(c, (B * .42, B * .34, B * .25), foot * .6); c = t.mix(c, (B * .34, B * .32, B * .27), t.step(z, -.10, -.30) * t.step(y, 9.2, 9.1))
    tank_ = t.step(y, 9.2, 9.31); line = lambda at, deep: t.step(z, at + .015, at - .005); wetness = t.mix((B * 1.05, B * 1.02, B * .95), (B * .62, B * .56, B * .42), line(2.6, 0)); wetness = t.mix(wetness, (B * .36, B * .33, B * .23), line(1.6, 0)); scum = t.step((z - 2.60).abs(), .045, .008) + t.step((z - 1.60).abs(), .045, .008); wetness = t.mix(wetness, (B * .20, B * .17, B * .10), scum.clamp() * .85); wetness = t.mix(wetness, (B * .30, B * .33, B * .17), t.step(run, .50, .64) * line(2.6, 0) * .55); wetness = t.mix(wetness, (B * .80, B * .68, B * .52), t.step(z, .1, -.15) * .8); return t.times(t.mix(c, wetness, tank_), shade)


def as_seen():
    """In the pictures only: what the game gives the glass, so that one sees through."""
    m = next(o for o in bpy.data.objects if o.name == 'window').data.materials[0].node_tree.nodes['Principled BSDF']; m.inputs['Alpha'].default_value = .12
    next(o for o in bpy.data.objects if o.name == 'lamp').visible_shadow = False


VIEWS = {'front': ((0, 9, 1.55), (0, -5.6, 1.6), 24, (1600, 900)), 'three': ((1.6, 2.2, 1.3), (-.55, -3.9, 1.6), 24, (1600, 900)), 'close': ((1.8, -.75, 1.50), (.15, -1.35, 1.55), 27, (1500, 1000)), 'left': ((-1.75, 1.2, 1.15), (.5, -2.6, 1.6), 25, (1600, 900)), 'end': ((0, 10, 1.55), (.1, 4.9, 1.6), 25, (1600, 900)), 'stool': ((1.35, 1.5, .55), (.2, -.75, 1.45), 30, (1300, 1000)), 'up': ((.2, -1.0, 2.7), (.3, -3.6, 1.5), 28, (1400, 900))}
LIGHTS = [('POINT', tuple(LAMP + (0, 0, -.04)), (0, 0, 0), 150, (1, .78, .50), .05), ('AREA', (0, 3.6, 2.42), (0, 3.6, 0), 60, (1, .86, .62), .7), ('AREA', (0, 7.4, 2.5), (0, 8.4, .6), 40, (.92, .95, .80), .6), ('AREA', (0, 11.3, 3.3), (0, 11.3, 0), 160, (.70, .90, .85), 1.6), ('AREA', (0, -6.8, 2.), (0, 0, 1.2), 45, (.80, .88, 1), 1.4)]
if not ARGS or ARGS[0] != 'look':
    bpy.ops.wm.read_factory_settings(use_empty=True); count = lambda ps: sum(sum(len(f) - 2 for f in p.f) for p in ps); STUFF.update(paint=paint_tile(), steel=steel_tile(), concrete=concrete_tile(), tread=tread_tile(), cracked=cracked_tile(n=1024)); print('tiles drawn', flush=True)
    STEEL_BARE, BRASS, CASTING = metal('bare_steel', srgb('77746d'), srgb('4a2f1c'), .38, 1., .8), metal('brass', srgb('97783f'), srgb('3f3320'), .34, .8, .7), enamel('casting', srgb('6d6a5c'), 1.2); BOLT = [bolt(.013, S_['steel']), None, bolt(.0075, S_['steel'])]
    groups = dict(shell=shell(), ground=ground(), end=end_wall(), tank=tank(), left=left_side(), right=right_side(), overhead=overhead()); water, rust = pools(), runs(); board, needles, faces = gauges(); small = board + slack(); at = lambda x, y, z: np.array([x, y, z])
    for y, z, x, R, w, tone in ((-3.05, 1.20, -1.72, .120, .165, '7a2417'), (.98, 1.20, -1.72, .120, .165, '7a2417'), (-1.05, .46, -1.70, .155, .20, '8d7426'), (3.0, .46, -1.70, .155, .20, '8d7426'), (-.45, 1.64, -1.80, .072, .095, '35524a'), (2.05, 1.64, -1.80, .072, .095, '7a2417'), (5.0, 1.20, -1.72, .120, .165, '35524a')): small += valve((x, y, z), (1, 0, 0), (0, 1, 0), R, w, tone)
    print({k: count(v) for k, v in groups.items()}, 'pools', count(water), 'runs', count(rust), 'small', count(small), flush=True); room = assemble('room', [p for g in groups.values() for p in g]); wet = assemble('puddles', water); marks = assemble('drips', rust); gear = together('fittings', small); dials = assemble('dials', faces); cage, bulb = lamp(); light = together('lamp', cage)
    hands = [together(f'needle_{i + 1}', body) for i, (body, _) in enumerate(needles)]; unwrap(gear, 60, .0012); bake(gear, 'fittings', 2048, small={'orm': 1024}, two_sided=True); unwrap(light, 60, .006); bake(light, 'lamp_cage', 512, small={'orm': 256}, two_sided=True)
    for i, h in enumerate(hands): m = bpy.data.materials.get('needle') or bpy.data.materials.new('needle'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.055, .012, .008, 1); b.inputs['Roughness'].default_value = .4; h.data.materials.clear(); h.data.materials.append(m); h.data.polygons.foreach_set('material_index', [0] * len(h.data.polygons)); h.location = needles[i][1]; h.rotation_euler = (0, 0, math.radians(-90))
    b = together('bulb', bulb); bpy.ops.object.select_all(action='DESELECT'); b.select_set(True); light.select_set(True); bpy.context.view_layer.objects.active = light; bpy.ops.object.join(); light.location = LAMP
    m = bpy.data.materials.new('window_glass'); m.use_nodes = True; k = m.node_tree.nodes['Principled BSDF']; k.inputs['Base Color'].default_value = (.35, .45, .40, 1); k.inputs['Roughness'].default_value = .05; k.inputs['Alpha'].default_value = .2; m.surface_render_method = 'BLENDED'; glass = spun([(0, -.03), (EYE + .02, -.03), (EYE + .02, .03), (0, .03)], 64, m, 1.); pane = assemble('window', [placed(glass, (0, 0, 0), turned(x=90))]); pane.location = WINDOW; bpy.context.view_layer.update()
    pane.hide_render = True; tint([room], look_of); pane.hide_render = False
    for o in (room, gear, light, marks):
        v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', v); v = v.reshape(-1, 3) + np.array(o.location); k = v[(np.abs(v[:, 0]) < .6) & (v[:, 2] > 1.2) & (v[:, 2] < 1.8) & (v[:, 1] < 8.8)]; print('IN THE WAY', o.name, len(k), k[:3])
    export(NAME, [room, wet, marks, gear, dials, light, pane] + hands, quality=82, colours=True); print('NEEDLES (game)', [tuple(np.round((a[0], a[2], -a[1]), 3)) for _, a in needles])
look(NAME, VIEWS, LIGHTS, world=(.5, .6, .7), power=.02, ground=None, samples=64, only=ARGS[1].split(',') if len(ARGS) > 1 else None, adapt=as_seen)
