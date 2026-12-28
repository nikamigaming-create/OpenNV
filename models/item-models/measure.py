"""Measures how a model must be turned, sized and placed to fill the outline of its ground picture, as the game's own audit does.
measure.py art=model[@game] ... prints the rows and writes the pictures of the best fits."""
import sys, struct, json, io, math, numpy as np
from PIL import Image
from dat import *
PROPS = '../../runtime/assets/classic/props/'
UP = 43.114646
one, two = One(HOME + 'Fallout/MASTER.DAT'), Two(HOME + 'Fallout 2/master.dat')


def unshadowed(im, index):
    h, w = index.shape; mask = index != 0
    lum = im[..., :3].astype(float) @ (.2126, .7152, .0722); dark = mask & (lum < 20)
    state = np.zeros_like(mask); out = mask.copy(); drawn = mask.sum()
    beside = lambda y, x: [(b, a) for b, a in ((y, x - 1), (y, x + 1), (y - 1, x), (y + 1, x)) if 0 <= b < h and 0 <= a < w]
    for y in range(h):
        for x in range(w):
            if state[y, x] or not dark[y, x] or not (x in (0, w - 1) or y in (0, h - 1) or any(not mask[q] for q in beside(y, x))): continue
            patch, todo = [], [(y, x)]; state[y, x] = True
            while todo:
                q = todo.pop(); patch.append(q)
                for n in beside(*q):
                    if not state[n] and dark[n]: state[n] = True; todo.append(n)
            if len(patch) >= max(12, drawn * .02):
                for q in patch: out[q] = False
    inner = out.copy()
    for y in range(h):
        for x in range(w):
            if out[y, x] or not mask[y, x]: continue
            inner[y, x] = (out[y, :x].any() and out[y, x + 1:].any()) or (out[:y, x].any() and out[y + 1:, x].any())
    return inner if out.sum() >= drawn * .45 else mask


def model(name):
    b = open(PROPS + name + '.glb', 'rb').read(); n, = struct.unpack_from('<I', b, 12); j = json.loads(b[20:20 + n]); o = 28 + n
    acc, view = j['accessors'], j['bufferViews']
    def get(i):
        a = acc[i]; v = view[a['bufferView']]; c = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]; t = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}[a['componentType']]
        return np.frombuffer(b, t, a['count'] * c, o + v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, c)
    pts, cols, nor = [], [], []
    for x in j['nodes']:
        if 'mesh' not in x: continue
        for p in j['meshes'][x['mesh']]['primitives']:
            v, i, m = get(p['attributes']['POSITION']).astype(float), get(p['indices']).reshape(-1, 3), j['materials'][p['material']]
            pbr = m.get('pbrMetallicRoughness', {}); f = np.array(pbr.get('baseColorFactor', (1, 1, 1, 1)))
            t = v[i]; nn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); area = np.linalg.norm(nn, axis=1); nn /= np.maximum(area, 1e-12)[:, None]
            k = np.maximum(1, np.ceil(area / 2 / AREA)).astype(int); of = np.repeat(np.arange(len(i)), k)
            r = np.random.default_rng(0).random((len(of), 2)); s = np.sqrt(r[:, :1]); w = np.c_[1 - s, s * (1 - r[:, 1:]), s * r[:, 1:]]
            pts.append((t[of] * w[..., None]).sum(1)); nor.append(nn[of])
            if 'baseColorTexture' in pbr:
                g = view[j['images'][j['textures'][pbr['baseColorTexture']['index']]['source']]['bufferView']]
                a = np.asarray(Image.open(io.BytesIO(b[o + g.get('byteOffset', 0):o + g.get('byteOffset', 0) + g['byteLength']])).convert('RGB'))
                q = (get(p['attributes']['TEXCOORD_0'])[i][of] * w[..., None]).sum(1); c = a[np.clip((q[:, 1] * a.shape[0]).astype(int), 0, a.shape[0] - 1), np.clip((q[:, 0] * a.shape[1]).astype(int), 0, a.shape[1] - 1)] / 255.
                c = c ** 2.2
            else: c = np.tile(f[:3], (len(of), 1))
            if f[3] < .5: pts.pop(); nor.pop(); continue
            cols.append(c)
    return np.concatenate(pts), np.concatenate(cols), np.concatenate(nor)


SUN = -np.array([.75, -1, -.35]); SUN /= np.linalg.norm(SUN)


def draw(M, yaw, size, zoom):
    p, c, n = M; a = math.radians(yaw); R = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    q = p @ R.T * size; m = n @ R.T
    u, v = (27.7128 * q[:, 0] + 16 * q[:, 2]) * zoom, (-6.9282 * q[:, 0] + 12 * q[:, 2] - UP * q[:, 1]) * zoom
    x, y = np.floor(u + 96).astype(int), np.floor(v + 138).astype(int); ok = (x >= 0) & (y >= 0) & (x < 192) & (y < 192)
    near = (-.25 * q[:, 0] + .433 * q[:, 2]) + q[:, 1] * .5
    order = np.argsort(near[ok]); at = y[ok][order] * 192 + x[ok][order]
    have = np.zeros(192 * 192, bool); pic = np.zeros((192 * 192, 3)); lit = np.clip(c * (.55 + 1.1 * np.maximum(0, m @ SUN))[:, None], 0, 1) ** (1 / 2.2)
    have[at] = True; pic[at] = lit[ok][order]
    h = have.reshape(192, 192); f = h.copy()                                   # single gaps between samples are filled
    f[1:-1, 1:-1] |= h[1:-1, :-2] & h[1:-1, 2:] | h[:-2, 1:-1] & h[2:, 1:-1]
    return f, h, pic.reshape(192, 192, 3)


def grown(m, k=2):
    out = np.zeros_like(m)
    P = np.pad(m, k)
    for a in range(2 * k + 1):
        for b in range(2 * k + 1): out |= P[a:a + 192, b:b + 192]
    return out


def compare(W, M, yaw, size):
    cut, light, zoom = W['cut'], W['light'], W['zoom']; f, h, pic = draw(M, yaw, size, zoom)
    ys, xs = np.where(f)
    if not len(xs): return None
    l, r, t, b = xs.min(), xs.max(), ys.min(), ys.max(); mx, my = (l + r + 1) / 2, (t + b + 1) / 2; H, V = cut.shape
    px = np.floor((np.arange(192) + .5 - mx) / zoom + V / 2).astype(int); py = np.floor((np.arange(192) + .5 - my) / zoom + H / 2).astype(int)
    ok = (px >= 0) & (px < V); oky = (py >= 0) & (py < H)
    meant = np.zeros((192, 192), bool); want = np.zeros((192, 192))
    ix = np.ix_(np.where(oky)[0], np.where(ok)[0]); meant[ix] = cut[np.ix_(py[oky], px[ok])]; want[ix] = light[np.ix_(py[oky], px[ok])]
    both = f & meant; iou = both.sum() / (f | meant).sum(); near = ((f & grown(meant)).sum() + (meant & grown(f)).sum()) / (f.sum() + meant.sum())
    k = both & h; seen = pic @ (.3, .59, .11); alike = np.corrcoef(seen[k], want[k])[0, 1] if k.sum() > 9 else 0
    over = .5 * iou + .5 * near; bent = math.log(max(size) / min(size))
    score = over + .35 * alike - .16 * bent - abs(math.log((b - t + 1) / (H * zoom))) - .4 * abs(math.log((r - l + 1) / (V * zoom)))
    return dict(score=score, over=over, yaw=yaw, size=np.array(size), shift=np.array([mx - 96, my - 138]) / zoom, colour=pic[k].mean(0), f=f, pic=pic, meant=meant, want=want)


def true(s): e = np.prod(s) ** (1 / 3); return np.clip(s, e * .92, e * 1.09)


out, sheets = [], []
for word in sys.argv[1:]:
    loose = word.startswith('~'); word = word.lstrip('~'); game = '1'; held = None
    if ':' in word: word, held = word.split(':'); held = float(held)      # the turn is known: its front looks this way
    if '@' in word: word, game = word.split('@')
    art, name = word.split('='); a = one if game == '1' else two
    im, index, (ox, oy, fx, fy) = frm(a.read(f'art/items/{art}.frm'), a.read('color.pal')); mask = unshadowed(im, index); h, w = mask.shape
    ys, xs = np.where(mask); l, r, t, b = xs.min(), xs.max(), ys.min(), ys.max(); cut = mask[t:b + 1, l:r + 1]; rgb = im[t:b + 1, l:r + 1, :3] / 255.
    W = dict(cut=cut, light=rgb @ (.3, .59, .11), zoom=min(6, 132 / max(cut.shape))); mean = rgb[cut].mean(0); middle = np.array([-(w / 2) + ox + fx + (l + r + 1) / 2, -h + oy + fy + (t + b + 1) / 2])
    AREA = 1e-6; M = model(name); lo, hi = M[0].min(0), M[0].max(0); box = hi - lo; M = (M[0] - [(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2], M[1], M[2]); keep = np.random.default_rng(1).permutation(len(M[0]))[:160000]; M = tuple(q[keep] for q in M)
    wide, tall = cut.shape[1], cut.shape[0]; tries = []
    for yaw in ([held] if held is not None else range(0, 360, 30 if loose else 90)):
        T = (box[0], box[2]) if yaw % 180 == 0 else (box[2], box[0]) if yaw % 90 == 0 else ((box[0] + box[2]) * .55,) * 2
        level = wide / (27.7 * T[0] + 16 * T[1]); stand = (tall - level * (6.93 * T[0] + 12 * T[1])) / (UP * box[1]); even = min(level, tall / (6.93 * T[0] + 12 * T[1] + UP * box[1]))
        tries += [compare(W, M, yaw, (level, float(np.clip(stand, level * .86, level * 1.17)), level)), compare(W, M, yaw, (even,) * 3)]
    pick = np.random.default_rng(7)
    def best():
        got = {}
        for q in sorted((q for q in tries if q), key=lambda q: -q['score']): got.setdefault(round(q['yaw'] / 45), q)
        return list(got.values())[:3]
    for k in range(6):
        reach = .16 * .68 ** k; new = []
        for q in best()[:3 if k < 2 else 1]:
            for _ in range(6 if k < 2 else 12):
                off = lambda: pick.uniform(-1, 1) * reach; g = off(); y = q['yaw'] + (off() * 90 if q['yaw'] % 90 and held is None else 0)
                new.append(compare(W, M, y, true(q['size'] * np.exp([g + off(), g + off(), g + off()]))))
        tries += new
    q = best(); second = q[1] if len(q) > 1 else None; q = q[0]; move = middle - q['shift']; X, Z = (3 * move[0] - 4 * move[1]) / (64 * 3 ** .5), (move[0] + 4 * move[1]) / 64
    dye = np.clip((mean / np.maximum(q['colour'], .02)) ** .4, .7, 1.4)
    row = {'Art': art, 'Model': 'own:' + name, 'Yaw': round(q['yaw'] % 360, 1), 'Scale': [round(float(v), 3) for v in q['size']], 'At': [round(float(X), 3), 0, round(float(Z), 3)], 'Dye': [round(float(v), 2) for v in dye], 'Match': round(float(q['over']), 2)}
    print(json.dumps(row), 'score', round(q['score'], 2), 'next', second and (second['yaw'], round(second['score'], 2)), flush=True)
    A = np.full((192, 192, 3), .4); A[q['f']] = q['pic'][q['f']]; B = np.full((192, 192, 3), .4); B[q['meant']] = 0
    zoom = W['zoom']; big = np.asarray(Image.fromarray((np.where(cut[..., None], rgb, .4) * 255).astype(np.uint8)).resize((round(wide * zoom), round(tall * zoom)), 0)) / 255.
    B = np.full((192, 192, 3), .4); y0, x0 = (192 - big.shape[0]) // 2, (192 - big.shape[1]) // 2; B[y0:y0 + big.shape[0], x0:x0 + big.shape[1]] = big
    sheets.append(np.concatenate([B, A], 1))
n = len(sheets); c = min(4, n); rows = [np.concatenate(sheets[i:i + c] + [np.full((192, 384, 3), .4)] * (c - len(sheets[i:i + c])), 1) for i in range(0, n, c)]
Image.fromarray((np.concatenate(rows) * 255).astype(np.uint8)).resize((384 * c * 5 // 4, 192 * len(rows) * 5 // 4)).save('renders/measure.jpg', quality=88)
