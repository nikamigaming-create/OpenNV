"""game.py <map|sign|road> [pictures]: writes the finished models, and with 'pictures' their textures too, to mod/."""
import sys, numpy as np, cv2, pictures
from build import *
OUT = HERE / 'mod'; MESH, ART = OUT / 'meshes' / FOLDER, OUT / 'textures' / FOLDER
M = 70.;
def lit(rows, t, tex, shine=.9, gloss=24., only=None, dark=None):
    v, n, u, a = rows[:, :3].astype('f8'), rows[:, 3:6].astype('f8'), rows[:, 6:8], rows[:, 8]; a = np.clip(.42 + .58 * a, 0, 1) * (1 if dark is None else dark)
    if only is not None: t = t[only]; keep, back_ = np.unique(t, return_inverse=True); v, n, u, a, t = v[keep], n[keep], u[keep], a[keep], back_.reshape(-1, 3)
    skin = nif.Skin(art(tex + '_d'), art(tex + '_n'), shine=shine, gloss=gloss); skin.own = art(tex + '_g') if (HERE / f'out/bake/{tex}_g.npy').exists() else ''      # the light its own lamps throw on it
    return nif.Mesh(skin, v, nif.unit(n), np.c_[u[:, 0], 1 - u[:, 1]].astype('f8'), np.c_[np.repeat(a[:, None], 3, 1), np.ones(len(v))], t)
DARK = {'cream': .46, 'chrome': .46, 'steel': .62, 'letter_steel': .62, 'galv': .75}             # bright metal without a mirror would look like china
def metals(d, g):
    rows, t = d[g + '|v'].copy(), d[g + '|t']; k = np.ones(len(rows))
    for i, name in enumerate(d[g + '|names']):
        if str(name) in DARK: k[t[d[g + '|m'] == i].ravel()] = DARK[str(name)]
    return rows, t, k
def lamp(rows, t, tex='white', colour=None):
    c = np.ones((len(rows), 3)) if colour is None else colour; return nif.Mesh(nif.Skin(art(tex), ''), rows[:, :3].astype('f8'), nif.unit(rows[:, 3:6].astype('f8')), np.c_[rows[:, 6], 1 - rows[:, 7]].astype('f8') if colour is None else np.zeros((len(rows), 2)), np.c_[c, np.ones(len(rows))], t)
def baked(sides):
    size = 0
    for g in sides:
        f = lambda k: np.load(HERE / f'out/bake/{g}_{k}.npy'); c = f('d').astype('f4'); c = pictures.halves(c) if g == 'road' else c; size += pictures.colour(c if g == 'glow' else 255 * (c / 255) ** .90, ART / f'{g}_d.dds')      # bare metal has no mirror here, so it is lifted a little
        if g != 'glow': n = f('n').astype('f4') / 127.5 - 1; n[..., 1] *= -1; n = cv2.GaussianBlur(n, (0, 0), .6); n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6); q = cv2.GaussianBlur(f('s')[..., 0].astype('f4'), (0, 0), .6); n, q = (pictures.halves(n), pictures.halves(np.dstack([q] * 3))[..., 0]) if g in ('road', 'table') else (n, q); size += pictures.relief(n, q, ART / f'{g}_n.dds')
        if (HERE / f'out/bake/{g}_g.npy').exists(): size += pictures.colour(f('g'), ART / f'{g}_g.dds')
    return size
def label_paint(side=512):
    """Old dark paint on sheet steel: scratches, a few chips down to primer. It repeats without a seam."""
    g = np.random.default_rng(12); wrap = lambda a, s: cv2.GaussianBlur(np.tile(a, (3, 3)), (0, 0), s)[side:2 * side, side:2 * side]; f = lambda s: (lambda q: (q - q.mean()) / q.std())(wrap(g.random((side, side)).astype('f4'), s))
    big, mid, fine = f(40), f(9), f(1.6); high = np.zeros((side, side), 'f4'); c = np.dstack([150 + 9 * big + 5 * mid + 4 * fine] * 3)
    for _ in range(70): p, a, L = g.random(2) * side, g.normal(0, .5) + (0 if g.random() < .7 else 1.5), g.uniform(20, 130); cv2.line(high, tuple(p.astype(int)), tuple((p + L * np.array((np.cos(a), np.sin(a)))).astype(int)), float(g.uniform(.25, .8)), 1, cv2.LINE_AA)
    chip = np.clip((mid * .8 + fine * .5 + big * .5 - 2.05) * 3, 0, 1); c += high[..., None] * np.array((46, 44, 40.)); c = c * (1 - chip[..., None]) + np.array((176, 112, 74.)) * chip[..., None]; h = -high * .8 - chip * 1.4 + fine * .10; dy, dx = np.gradient(h); n = np.dstack([-dx, -dy, np.ones_like(h)]); return np.clip(c, 0, 255), n / np.linalg.norm(n, axis=2, keepdims=True), np.clip(50 + 40 * high - 30 * chip, 0, 255)
def write(name, pieces, solid=None):
    raw = model(name, pieces, together(solid) if solid else None); (MESH / f'{name}.nif').write_bytes(raw); every_ = np.concatenate([m.v + (p.path[1][0] if p.path is not None else 0) for p in pieces for m in p.meshes]); print(f'{name}: {len(raw) >> 10} KB, {sum(len(m.t) for p in pieces for m in p.meshes)} triangles, {sum(1 for p in pieces for w in p.meshes for _ in nif.split(w))} shapes, from', every_.min(0).round().astype(int), 'to', every_.max(0).round().astype(int), 'checked' + (', stops people' if solid else ''), flush=True)
S = lambda x0, y0, z0, x1, y1, z1: box((x0 * M, y0 * M, z0 * M), (x1 * M, y1 * M, z1 * M), (.5, .5, .5))
TOWNS = 7, 5, 64, -234, -160                                              # the lamps of the towns go out by squares: how many across and up, how large, from where
def by_place(m):
    """The small lamps of the towns, square by square, each with a name (Town00 in the south-west, then eastward)."""
    across, up, side, west, south = TOWNS; middle = m.v[m.t].mean(1); cell = np.clip((middle[:, 0] - west) // side, 0, across - 1).astype(int) + across * np.clip((middle[:, 1] - south) // side, 0, up - 1).astype(int); pieces = []
    for k in range(across * up):
        if not (cell == k).any(): continue
        use, t = np.unique(m.t[cell == k], return_inverse=True); pieces.append(Piece([nif.Mesh(m.skin, m.v[use], m.n[use], m.uv[use], m.c[use], t.reshape(-1, 3))], bright=True, node=f'Town{k:02d}'))
    return pieces
def leaning(low, high, colour, lean, turn=0.):
    """A box that leans forward and is turned about its own middle: a plate somebody welded on by eye."""
    m = box(low, high, colour); mid = (np.array(low) + high) / 2; c, s = np.cos(lean), np.sin(lean); a, b_ = np.cos(turn), np.sin(turn); spin = np.array(((c, 0, s), (0, 1, 0), (-s, 0, c))) @ np.array(((a, -b_, 0), (b_, a, 0), (0, 0, 1)))
    m.v, m.n = (m.v - mid) @ spin.T + mid, m.n @ spin.T; return m
def ruined():
    """What a truck of that kind has become: rust, plates over the glass, a plough, spikes, barrels, and wood where the trailer had walls."""
    g = np.random.default_rng(4); rust, steel, dark, wood = (.40, .17, .08), (.30, .29, .27), (.12, .10, .09), (.32, .22, .13); shade = lambda c: tuple(np.array(c) * g.uniform(.7, 1.25)); body, lamps = rig(rust, (.28, .18, .11))
    out = body + [leaning((2.50, s * .34 - .42, .10), (2.62, s * .34 + .42, .95), shade(steel), -.35, s * .5) for s in (-1, 1)]                                    # the plough
    out += [leaning((2.72, y - .03, .22), (3.30, y + .03, .29), steel, g.uniform(-.2, .1)) for y in np.linspace(-.55, .55, 6)]                                    # spikes at the front
    out += [leaning((1.50, -.50, 1.30 + .17 * k), (1.60, .50, 1.38 + .17 * k), shade(steel), .3) for k in range(3)]                                              # slats where the glass was
    for x in np.arange(-3.4, .2, .52):
        for s in (-1, 1): out += [leaning((x, s * .60 - .03, .60 + g.uniform(0, .3)), (x + g.uniform(.42, .6), s * .60 + .03, 1.5 + g.uniform(0, .5)), shade((rust, steel, wood)[g.integers(3)]), g.normal(0, .06))]
    out += [box((x, y - .03, 1.92), (x + .05, y + .03, 2.35 + g.uniform(0, .25)), dark) for x in np.arange(-3.4, .3, .45) for y in (-.52, .52)]                    # a crown of iron rods
    out += [box((x, y, 1.92), (x + .36, y + .36, 2.40), shade((.50, .22, .07) if k % 2 else (.22, .28, .17))) for k, (x, y) in enumerate(((-2.9, -.4), (-2.45, .02), (-1.9, -.35), (-1.2, .0), (-.6, -.38)))]      # barrels
    out += [leaning((.6, s * .60 - .03, .62), (1.45, s * .60 + .03, 1.45), shade(steel), .08 * s) for s in (-1, 1)] + [box((.9, -.30, 1.86), (1.2, .30, 2.05), dark), box((1.0, -.04, 2.05), (1.75, .04, 2.13), steel)]      # doors of plate, and the gun on the roof
    for m in out[len(body):]: m.skin = body[0].skin
    return out, lamps[:1] + lamps[2:4]                                      # one headlight is left
def the_truck():
    """The trucks of the stories on the map, looking north, with their light on the road: as they came out of the works, and what is left of one."""
    for name, (hull, own) in (('StageTruck', rig((.52, .05, .03), (.40, .39, .36))), ('StageRig', ruined())):
        body, lamps = one(hull), one(own)
        for m in (body, lamps): m.v, m.n = (m.v * (1.15, .92, 1.1))[:, [1, 0, 2]] * (-1, 1, 1), m.n[:, [1, 0, 2]] * (-1, 1, 1)
        front = float(lamps.v[:, 1].max()); far = np.linspace(0, 1, 9); v = np.array([(s * (.5 + 4.2 * q), front + 15 * q, .35) for q in far for s in (-1, -.5, 0, .5, 1)]); fade = np.array([(1 - q) ** 1.6 * (1 - abs(s)) ** .7 * .8 * min(1, q * 6 + .3) for q in far for s in (-1, -.5, 0, .5, 1)])
        i = np.array([5 * a + c for a in range(8) for c in range(4)])
        light = nif.Mesh(nif.Skin(art('white'), ''), v, np.tile((0, 0, 1.), (len(v), 1)), np.zeros((len(v), 2)), np.c_[np.tile((1., .80, .48), (len(v), 1)), fade], np.r_[np.c_[i, i + 1, i + 6], np.c_[i, i + 6, i + 5]])
        write(name, [Piece([body]), Piece([lamps], bright=True), Piece([light], soft=True)])
def built(kit, light=False):
    """Little painted things take the room's light; their lamps and windows are their own."""
    v, n, u, c, t = kit.out(light); skin = nif.Skin(art('white'), '') if light else nif.Skin(art('label_d'), art('label_n'), shine=.25, gloss=12.)
    return nif.Mesh(skin, v, n, np.zeros_like(u) if light else u, np.c_[seen(c) if light else np.clip(seen(c) * 1.25, 0, 1), np.ones(len(v))], t)
def the_canyon():
    """The rock at both ends of the game's own dam, in the measures of that dam. Its models end where the canyon would begin."""
    import mini; kit = mini.Kit(); DAM = 1700.                                # one of the small map's lengths is as long as this on the dam
    for side in (-1, 1): mini.canyon(kit, side, 8820 / DAM, -4200 / DAM, -1200 / DAM, 3425 / DAM, seed=3)
    rock = built(kit); rock.v = rock.v * DAM; write('StageCanyon', [Piece([rock])])
    kit = mini.Kit(); mini.vault_hill(kit); rock = built(kit); rock.v = rock.v * 100.; write('StageVault', [Piece([rock])])      # the hill of Vault 101 in the measures of its door
def the_map(d):
    solid = [S(-3.92, -2.72, 0, 3.92, 2.72, .40), S(-3.92, -2.72, .40, 3.92, -2.55, .63), S(-3.92, 2.55, .40, 3.92, 2.72, .63), S(-3.92, -2.55, .40, -3.75, 2.55, .63), S(3.75, -2.55, .40, 3.92, 2.55, .63), S(-4.0, -2.35, .5, -3.90, 2.80, 1.06), S(3.90, -2.35, .5, 4.0, 2.80, 1.06), S(-4.0, 2.70, .5, 4.0, 2.80, 1.06)] + [S(s * 2.62 - .5, -3.42, 0, s * 2.62 + .5, -2.72, 1.0) for s in (-1, 1)]
    write('Table', [Piece([lit(*metals(d, g)[:2], g, dark=metals(d, g)[2]) for g in ('table', 'desk')]), Piece([lamp(d['glow|v'], d['glow|t'], 'glow_d')], bright=True)], solid)
    v = d['step|v'][:, :3] / M; lo, hi = v.min(0), v.max(0); mid = v[np.abs(v[:, 0]) > hi[0] - .15]; print('step', lo.round(2), hi.round(2)); write('Step', [Piece([lit(d['step|v'], d['step|t'], 'step')])], [S(-1.72, mid[:, 1].min(), 0, 1.72, mid[:, 1].max(), .40), S(-.75, lo[1], 0, .75, hi[1], .20)])
    import mini
    small, runs, rails = mini.world(d); own = [lamp(d[k + '|v'], d[k + '|t'], colour=seen(d[k + '|v'][:, 6:9]) * .95) for k in ('town Lamp',)][:0]
    r, t = d['town Pines|v'], d['town Pines|t']; still = [nif.Mesh(nif.Skin(art('white'), art('flat_n')), r[:, :3].astype('f8'), nif.unit(r[:, 3:6].astype('f8')), np.zeros((len(r), 2)), np.c_[np.minimum(seen(r[:, 6:9]), .60), np.ones(len(r))], t), built(small)]
    def painted(k, tex='white', own_light=0., level=1.):
        """Lit by the room like everything else, and never quite dark: readable in a dark room and in a bright one."""
        r, t = d[k + '|v'], d[k + '|t']; c = r[:, 8:11].astype('f8'); skin = nif.Skin(art('white' if tex == 'white' else tex + '_d'), art('flat_n' if tex == 'white' else tex + '_n'), glow=tuple(float(x) for x in c[0] * own_light) if own_light else (0, 0, 0)); skin.own = art('white') if own_light else ''
        return nif.Mesh(skin, r[:, :3].astype('f8'), r[:, 3:6].astype('f8'), r[:, 6:8].astype('f8'), np.c_[c * level, np.ones(len(r))], t)
    texts = {}                                                             # letters of one colour share one piece
    r, t = d['label text|v'], d['label text|t']; kind = np.unique(r[:, 8:11].round(3), axis=0, return_inverse=True)[1].reshape(-1)
    words_ = []
    for k in range(kind.max() + 1):
        use, back_ = np.unique(t[kind[t[:, 0]] == k], return_inverse=True); q = r[use]; c = q[:, 8:11].astype('f8'); skin = nif.Skin(art('white'), art('flat_n'), glow=tuple(float(x) for x in c[0] * .30)); skin.own = art('white'); words_.append(nif.Mesh(skin, q[:, :3].astype('f8'), q[:, 3:6].astype('f8'), q[:, 6:8].astype('f8'), np.c_[c, np.ones(len(q))], back_.reshape(-1, 3)))
    write('Map', [Piece([lit(d['land|v'], d['land|t'], 'land', .35, 12.), lit(d['sea|v'], d['sea|t'], 'sea', .8, 30.), *still, built(runs['Steady'])]), *by_place(built(small, True)), Piece([built(runs['Steady'], True)], bright=True)])
    write('Names', [Piece([painted('label plate', 'label'), *words_])])                                                                     # a model of its own: a story on the map puts them away
    for i in (1, 2, 3): write(f'Run{i}', [Piece([built(runs[f'Run{i}'])]), Piece([built(runs[f'Run{i}'], True)], bright=True)])
    paints, loads = [(.60, .10, .03), (.05, .22, .26), (.55, .30, .04)], [(.55, .50, .40), (.30, .32, .33), (.42, .16, .06)]; movers = []; top = lambda name, i: d[f'top {name} {i}']; ways = [np.vstack([top('Run1', 0), top('Run1', 1)[1:]]), np.vstack([top('Run2', 0), top('Run2', 1)[1:]]), np.vstack([top('Run3', 0), top('Run3', 3)[1:]]), top('Steady', 0)]
    for k, way in enumerate(ways):
        for n in range(3 if k < 3 else 1):
            body, lamps = (one(part) for part in rig(paints[(k + n) % 3], loads[(k * 2 + n) % 3]))
            for m in (body, lamps): m.v = m.v * (1.15, .92, 1.1)
            movers.append(Piece([body, lamps], path=mini.ride(mini.there_and_back(way * M - (0, 0, .30), .66), 210 + 25 * k, n / 3 + .11 * k, 3.)[:3]))
    # the train goes round the whole country; cars keep to their side of the roads
    seconds, long = 150, mini.ride(rails, 150, 0)[3]
    for n, kind in enumerate(('engine', 'coal', 'people', 'people', 'box', 'tank', 'box', 'coal')):
        kit = mini.Kit(); mini.engine(kit) if kind == 'engine' else mini.wagon(kit, kind); movers.append(Piece([built(kit), built(kit, True)] if kit.shining else [built(kit)], path=mini.ride(rails + (0, 0, .1), seconds, (-n * 6.25 - (.4 if n else 0)) / long)[:3]))
    for k, way in enumerate(ways):
        lane = mini.there_and_back(way * M - (0, 0, .30))
        for n in range(4 if k < 3 else 2): kit = mini.Kit(); mini.car(kit, [(.42, .08, .05), (.10, .28, .30), (.52, .42, .22), (.30, .32, .33), (.16, .24, .12)][(k * 2 + n) % 5]); movers.append(Piece([built(kit), built(kit, True)], path=mini.ride(lane, 170 + 23 * k, n / 4.3 + .13 * k, .8)[:3]))
    write('Trucks', movers); the_truck(); the_canyon()
def the_cab(d):
    """The cab about the driver's eyes, and the steering wheel by itself. The dials and the radio shine on their own."""
    import shutil; bake = HERE / 'out/bake'
    if (bake / 'wheel_g.npy').exists(): shutil.move(bake / 'wheel_g.npy', bake / 'wheel_cab_g.npy')
    if 'pictures' in sys.argv: size = baked(('cab', 'wheel_cab')); size += sum(pictures.colour(np.load(bake / f'{g}_cab_d.npy') * k, ART / f'{g}_cab_d.dds') for g, k in (('dials', .8), ('glow', 1.))); print('pictures', size >> 20, 'MB')
    NIGHT = .42                                                              # inside, little of the sky's light arrives
    write('Cab', [Piece([lit(*metals(d, 'cab')[:2], 'cab', dark=metals(d, 'cab')[2] * NIGHT)]), Piece([lamp(d['dials|v'], d['dials|t'], 'dials_cab_d'), lamp(d['glow|v'], d['glow|t'], 'glow_cab_d')], bright=True)])
    write('CabWheel', [Piece([lit(*metals(d, 'wheel')[:2], 'wheel_cab', dark=metals(d, 'wheel')[2] * .7)], node='Wheel')])
if __name__ == '__main__':
    what = sys.argv[1]; MESH.mkdir(parents=True, exist_ok=True); ART.mkdir(parents=True, exist_ok=True); d = np.load(HERE / f'out/{what}.npz') if what not in ('truck', 'canyon') else None; (ART / 'white.dds').write_bytes(dds(np.full((4, 4, 4), 255.))); (ART / 'flat_n.dds').write_bytes(dds(np.dstack([np.full((4, 4), 127.5)] * 2 + [np.full((4, 4), 255.), np.full((4, 4), 20.)])))
    if 'pictures' in sys.argv:
        size = baked({'map': ('table', 'desk', 'step', 'glow')}.get(what, ()))
        if what == 'map':
            for g in ('land', 'sea'): n = cv2.imread(str(HERE / f'out/{g}_n.png'), cv2.IMREAD_UNCHANGED).astype('f4'); n = cv2.resize(n, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA) if g == 'sea' else n; size += pictures.colour(cv2.imread(str(HERE / f'out/{g}_d.png'))[..., ::-1], ART / f'{g}_d.dds') + pictures.relief(n[..., 2::-1] / 127.5 - 1, n[..., 3], ART / f'{g}_n.dds')
            c, n, sh = label_paint(); size += pictures.colour(c, ART / 'label_d.dds') + pictures.relief(n, sh, ART / 'label_n.dds')
        print('pictures', size >> 20, 'MB', flush=True)
    if what == 'map': the_map(d)
    elif what == 'cab': the_cab(d)
    elif what == 'truck': the_truck()
    elif what == 'canyon': the_canyon()
    else: import game_signs; game_signs.write_(what, d, lit, lamp, baked, write, S)
