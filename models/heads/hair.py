"""Hair, brows, lashes and beards: many small ribbons, each a painted lock, laid over the head one row over the next."""
from kit import *

# ---- the picture the ribbons share: eight locks of head hair above, then sparse brow hair, lashes and beard below ----------
def lock(rng, w, h, strands, root, tip, spread, taper, wide, colours, wander=.06, short=.35, late=0., roots=0.):
    """One lock in a w by h cell, roots at the top: colour, opacity and relief."""
    rgb = np.zeros((h, w, 3), F); a = np.zeros((h, w), F); nx = np.zeros((h, w), F); t = np.arange(h) / (h - 1)
    mean = np.mean([c for c, _ in colours], 0); rgb[:] = mean
    for i in range(strands):
        at = float(np.clip(rng.normal(0, .50), -1, 1)); end = (1 - short * rng.random() ** .9) * (1 - .22 * abs(at)); begin = late * rng.random() ** .7; u = (t - begin) / (end - begin) if end > begin + .1 else t * 9; live = (u <= 1) & (u >= 0)
        x = w * (.5 + .5 * at * (spread * (1 - taper * np.clip(u, 0, 1) ** 1.25))) + w * wander * np.sin(u * rng.uniform(2, 6) + rng.uniform(0, 6.3)) * u
        r = wide * rng.uniform(.7, 1.3) * np.clip(1.04 - u, 0, 1) ** .42 * np.clip((.05 if late else .35) + u * (6 if late else 12), 0, 1); c, share = colours[rng.choice(len(colours), p=[s for _, s in colours])]
        c = np.asarray(c, F) * rng.uniform(.62, 1.28); dark = 1 - roots * (1 - np.clip(u, 0, 1)) ** 1.6; reach = int(np.ceil(wide * 1.4)) + 1; rows = np.where(live & (r > .25))[0]
        for o in range(-reach, reach + 1):
            col = np.floor(x[rows]).astype(int) + o; f = (col + .5 - x[rows]) / r[rows]; ok = (np.abs(f) < 1) & (col >= 1) & (col < w - 1); R, C, g = rows[ok], col[ok], f[ok]
            rgb[R, C] = c * (dark[R] * (.62 + .38 * np.sqrt(1 - g * g)))[:, None] * (1 + .10 * np.sin(t[R] * 40 + i))[:, None]; a[R, C] = 1; nx[R, C] = g
    return rgb, a, nx

def held(colours, most=.34, top=.42):
    """The game's lamp is strong: white hair is a yellowish grey with dark strands in it, or it burns out."""
    lum = lambda c: float(np.dot(c, (.21, .72, .07))); mean = sum(lum(c) * s for c, s in colours); f = min(1., most / max(mean, 1e-6)); return [(tuple(np.asarray(c, F) * f * min(1., top / max(lum(c) * f, 1e-6))), s) for c, s in colours]

def bleed(rgb, a, times=24):
    """Carries the colour of the strands out over their edges, so that no dark rim shows."""
    r, k = rgb * a[..., None], a.copy()
    for _ in range(times):
        s = sum(np.roll(r, d, ax) for ax in (0, 1) for d in (1, -1)); n = sum(np.roll(k, d, ax) for ax in (0, 1) for d in (1, -1)); new = (k == 0) & (n > 0); r[new] = s[new] / n[new][:, None]; k[new] = 1
    return np.where(k[..., None] > 0, r, rgb)

def atlas(size, hair, brow, lash=(.012, .008, .006), beard=None, seed=4, density=1., rough=.46, roots=.25):
    """Pictures as (h, w, 4) and (h, w, 3) arrays, first row at the top. Colours are linear."""
    rng = np.random.default_rng(seed); W, H = size // 8, size // 2; rgb = np.zeros((size, size, 3), F); a = np.zeros((size, size), F); nx = np.zeros((size, size), F); k = size / 1024; beard = held(beard or brow); hair, brow, rough = held(hair), held(brow, .33, .40), max(rough, .76)          # strands stay four dots wide at full size, or they vanish at a distance
    for i in range(8):
        n, sp, tp, sh = ((210, .94, .25, .62), (190, .92, .42, .68), (165, .90, .58, .66), (180, .94, .10, .66), (80, .92, .15, .70), (56, .90, .30, .66), (140, .86, .70, .60), (34, .88, .10, .60))[i]
        b = lock(rng, W, H, int(n * density * .62), 0, 1, sp, tp, 1.0 * k, hair, .05, sh, roots=roots); rgb[:H, i * W:(i + 1) * W], a[:H, i * W:(i + 1) * W], nx[:H, i * W:(i + 1) * W] = b
        if i < 4: kind = dict(strands=(15, 12, 18, 9)[i], spread=.92, taper=.25, wide=1.45 * k, colours=brow, wander=.05, short=.45)
        elif i < 6: kind = dict(strands=(13, 10)[i - 4], spread=.86, taper=-.10, wide=1.7 * k, colours=[(lash, 1.)], wander=.03, short=.4)
        else: kind = dict(strands=(46, 32)[i - 6], spread=.90, taper=.35, wide=1.05 * k, colours=beard, wander=.10, short=.55, late=.38, roots=.35)
        b = lock(rng, W, H, root=0, tip=1, **kind); rgb[H:, i * W:(i + 1) * W], a[H:, i * W:(i + 1) * W], nx[H:, i * W:(i + 1) * W] = b
    rgb = bleed(rgb, a); srgb = np.where(rgb <= .0031308, rgb * 12.92, 1.055 * np.clip(rgb, .0031308, 1) ** (1 / 2.4) - .055); z = np.sqrt(np.clip(1 - (.75 * nx) ** 2, 0, 1)); lum = rgb.mean(2)
    v = np.tile((np.arange(H) / (H - 1))[:, None], (2, size)).astype(F); shade = np.clip(.62 + 1.2 * v, 0, 1)
    return np.dstack([srgb, a]), np.dstack([.5 + .5 * .75 * nx, np.full_like(nx, .5), .5 + .5 * z]), np.dstack([shade, np.full_like(nx, rough) + .10 * (1 - np.abs(nx)) * 0, np.zeros_like(nx)])

# ---- ribbons -------------------------------------------------------------------------------------------------------------
class Ribbons:
    def __init__(self): self.p, self.q, self.uv, self.n, self.count, self.roots, self.safe = [], [], [], [], 0, [], set()

    def add(self, lines, widths, across, normals, cells_, row, flip=None):
        """``lines`` (n, k, 3); ``across`` (n, k, 3) unit vectors; ``cells_`` the lock each ribbon shows."""
        n, k, _ = lines.shape; w = widths[..., None] * .5; L, R = lines - across * w, lines + across * w; P = np.stack([L, R], 2).reshape(-1, 3); base = self.count + (np.arange(n) * k * 2)[:, None, None]; i = np.arange(k - 1)[None, :, None] * 2; self.roots.append(np.repeat(self.count + np.arange(n) * k * 2, k * 2))
        self.q.append((base + i + np.array([0, 1, 3, 2])).reshape(-1, 4)); u0 = cells_ / 8.; flip = np.zeros(n, bool) if flip is None else flip; a, b = np.where(flip, u0 + .121, u0 + .004), np.where(flip, u0 + .004, u0 + .121); v = 1 - (row + np.linspace(.004, .996, k)) * .5
        self.uv.append(np.stack([np.stack([np.repeat(a[:, None], k, 1), np.tile(v, (n, 1))], -1), np.stack([np.repeat(b[:, None], k, 1), np.tile(v, (n, 1))], -1)], 2).reshape(-1, 2)); self.p.append(P.astype(F)); self.n.append(np.repeat(normals.reshape(-1, 3), 2, 0).astype(F)); self.count += len(P)

    def keep(self): self.safe.add(len(self.q) - 1)                                                               # the last hairs laid are not to be thinned out

    def fit(self, budget):
        """Takes hairs out evenly until the triangles fit; those that stay grow a little wider."""
        size = [2 * len(q) for q in self.q]; total = sum(size); thin = [z > 900 and g not in self.safe for g, z in enumerate(size)]; large = sum(z for z, t in zip(size, thin) if t)
        if total <= budget: return
        keep = max(.2, 1 - (total - budget) / max(large, 1)); rng = np.random.default_rng(5); count = 0; log('hair', total, 'triangles, keeping', round(keep, 2))
        for g, z in enumerate(size):
            n = len(np.unique(self.roots[g])); k2 = len(self.p[g]) // n; stay = np.sort(rng.permutation(n)[:int(n * keep)]) if thin[g] else np.arange(n); P = self.p[g].reshape(n, k2, 3)[stay]
            if thin[g]: pair = P.reshape(len(stay), -1, 2, 3); mid = pair.mean(2, keepdims=True); P = (mid + (pair - mid) * min(1.25, keep ** -.6)).reshape(len(stay), k2, 3)
            i = np.arange(k2 // 2 - 1)[None, :, None] * 2; base = count + (np.arange(len(stay)) * k2)[:, None, None]; self.q[g] = (base + i + np.array([0, 1, 3, 2])).reshape(-1, 4); self.p[g] = P.reshape(-1, 3).astype(F)
            self.uv[g] = self.uv[g].reshape(n, k2, 2)[stay].reshape(-1, 2); self.n[g] = self.n[g].reshape(n, k2, 3)[stay].reshape(-1, 3); self.roots[g] = np.repeat(count + np.arange(len(stay)) * k2, k2); count += len(stay) * k2
        self.count = count

    def arrays(self): return np.concatenate(self.p), np.concatenate(self.q), np.concatenate(self.uv), np.concatenate(self.n)

def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

def scatter(s, mask, gap, seed=1, whole=True):
    """Places on the skin where the mask lets hair grow, no two nearer than the gap."""
    rng = np.random.default_rng(seed); out = s.p - V3(0, -1, 1.5) * (s.p[:, 2:] > 1.5) - (s.p * V3(0, 0, 1) + V3(0, -1, 0)) * (s.p[:, 2:] <= 1.5); flat = smooth01((unit(out) * s.n).sum(1), .55, .8); at = np.where(rng.random(len(s.p)) < mask * (flat if whole else 1))[0]; rng.shuffle(at); cell = {}; keep = []
    for i in at:
        p = s.p[i]; k = tuple((p / gap).astype(int)); near = False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in cell.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                        if ((s.p[j] - p) ** 2).sum() < gap * gap: near = True; break
                    if near: break
                if near: break
            if near: break
        if not near: cell.setdefault(k, []).append(i); keep.append(i)
    return np.array(keep, int)

def grow(solid, roots, normals, start, length, segments=5, fall=.0, bend=None, clear=(.05, .35), centre=(0, -1, 2), sink=.15, hug=None):
    """Follows each lock from its root: it leaves along ``start``, falls, is bent, and never goes into the head."""
    n = len(roots); p = roots - normals * sink; d = unit(start); out = [p.copy()]; step = np.asarray(length)[:, None] / (segments - 1); fall = np.broadcast_to(np.asarray(fall, F), (n,))
    for i in range(1, segments):
        t = i / (segments - 1); d = d + step * fall[:, None] * V3(0, 0, -1)
        if bend is not None: d = d + step * bend(p, t)
        d = unit(d); p = p + d * step; room = clear[0] + (clear[1] - clear[0]) * t
        for _ in range(2):
            e = .05; f = solid(p.astype(F)); g = unit(np.stack([solid((p + V3(*[e * (j == a) for j in range(3)])).astype(F)) - f for a in range(3)], 1)); p = p + g * np.maximum(room - f, 0)[:, None] - (0 if hug is None else g * np.maximum(f - hug - room, 0)[:, None])
        d = unit(p - out[-1]); out.append(p.copy())
    out = np.stack(out, 1); deep = np.max([-solid(out[:, i].astype(F)) for i in range(min(2, segments - 1), segments)], 0); out[deep > .02] = out[deep > .02][:, :1] - normals[deep > .02][:, None] * .6; return out   # what would lie under the skin is hidden wholly

def lay(R, lines, width, centre, cells_, row, rng, roll=25., taper=None, soft=.65, root_normals=None):
    """Turns lines into ribbons that lie like tiles on the head, each rolled a little."""
    seen = np.linalg.norm(lines[:, -1] - lines[:, 0], axis=1) > 1e-3; lines, width, cells_ = lines[seen], np.asarray(width)[seen], np.asarray(cells_)[seen]; root_normals = None if root_normals is None else root_normals[seen]
    n, k, _ = lines.shape; t = unit(np.gradient(lines, axis=1)); o = unit(lines - np.asarray(centre, F)) if root_normals is None else np.repeat(root_normals[:, None], k, 1); a = unit(np.cross(t, o)); b = unit(np.cross(a, t)); r = np.radians(rng.normal(0, roll, n))[:, None, None]; across = a * np.cos(r) + b * np.sin(r); face = unit(np.cross(across, t))
    w = np.asarray(width)[:, None] * (np.ones(k) if taper is None else np.interp(np.linspace(0, 1, k), *taper)); R.add(lines, w, across, unit(o * soft + face * (1 - soft) * np.sign((face * o).sum(-1, keepdims=True))), cells_, row, rng.random(n) < .5)

def picture(name, a, data=False):
    im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=a.shape[2] == 4, is_data=data); b = a if a.shape[2] == 4 else np.dstack([a, np.ones(a.shape[:2], F)]); im.alpha_mode = 'CHANNEL_PACKED' if a.shape[2] == 4 else 'STRAIGHT'; im.pixels.foreach_set(b[::-1].astype(F).ravel()); im.update(); im.pack(); return im

def ribbon_object(name, R, pics):
    p, q, uv, nn = R.arrays(); o = put(name, p, q); me = o.data; l = me.uv_layers.new(name='UVMap'); idx = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', idx); l.data.foreach_set('uv', uv[idx].astype(F).ravel()); me.normals_split_custom_set_from_vertices(nn.tolist())
    m = bpy.data.materials.new(name); m.use_nodes = True; finish(m, {k: picture(f'{name}_{k}', v, k != 'base') for k, v in zip(('base', 'normal', 'orm'), pics)}); m.use_backface_culling = False
    t = m.node_tree; tex = next(n for n in t.nodes if n.type == 'TEX_IMAGE' and n.image.name.startswith(name + '_base')); b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED'); g = t.nodes.new('ShaderNodeMath'); g.operation = 'GREATER_THAN'; g.inputs[1].default_value = .45; t.links.new(tex.outputs['Alpha'], g.inputs[0]); t.links.new(g.outputs[0], b.inputs['Alpha']); me.materials.append(m); return o

# ---- where hair grows ----------------------------------------------------------------------------------------------------
MAN = ([0, 14, 28, 42, 55, 66, 74, 82, 90, 100, 112, 130, 180], [6.9, 7.0, 7.4, 7.4, 5.6, 3.2, .6, -1.6, -1.2, 1.6, .4, -5.5, -7.2])
WOMAN = ([0, 14, 28, 42, 55, 66, 74, 82, 90, 100, 112, 130, 180], [6.6, 6.6, 6.5, 5.8, 4.4, 2.6, .8, -.6, .4, 1.6, 0., -5.5, -7.6])

def hairline(P, line=MAN):
    """How far above the edge of the hair a place is."""
    az = np.abs(np.degrees(np.arctan2(P[:, 0], P[:, 1]))); return P[:, 2] - np.interp(az, *line)

def clear_of_ears(lines, h, least=.35):
    """Ends each lock where it would cross an ear; one that has hardly begun by then is left out."""
    n, k, _ = lines.shape; f = np.linspace(0, 1, 13); L = np.stack([np.stack([np.interp(f, np.linspace(0, 1, k), l[:, a]) for a in range(3)], 1) for l in lines]) if n else np.zeros((0, 13, 3)); s = h.ear
    x, y, z = np.abs(L[..., 0]), L[..., 1], L[..., 2]; over = (x > 6.35 * h.wide) & (z < -1.25 + 2.75 * s) & (z > -1.25 - 2.9 * s) & (y < .15) & (y > -1.35 - 2.2 * s); end = np.where(over.any(1), f[np.maximum(over.argmax(1) - 1, 0)], 1.); out = np.empty_like(lines)
    for i, e in enumerate(end): t = np.linspace(0, e, k); out[i] = np.stack([np.interp(t, np.linspace(0, 1, k), lines[i, :, a]) for a in range(3)], 1) if e >= least else lines[i, :1]
    return out

def on_ear(P, h): return smooth01(np.abs(P[:, 0]), 6.75 * h.wide, 7.15 * h.wide) * (P[:, 2] < 2.2) * (P[:, 1] < 1.8) * (P[:, 1] > -5)

def brows(R, s, h, rng, line, thick=.45, count=90, long=1., width=.55, lift=.10, wild=.25, cells_=(0, 1, 2)):
    """``line``: places from the root of the brow outwards, seen from the front."""
    count = int(np.clip(count * .20, 18, 40)); width = max(.80 * thick, .34); own = line                # few cards with several hairs each; the painted brow below them closes the gaps
    for k in (1, -1):
        c = bez([(a * k, b, 0) for a, b in h.brow_line(own, k)], 40)[:, :2]; t = np.sort(rng.beta(1.15, 1.35, count)); at = np.stack([np.interp(t, np.linspace(0, 1, len(c)), c[:, i]) for i in (0, 1)], 1); g = np.gradient(c, axis=0); g = np.stack([np.interp(t, np.linspace(0, 1, len(c)), g[:, i]) for i in (0, 1)], 1); body = np.interp(t, [0, .15, .55, 1], [.75, 1, .85, .25]); v = np.clip(rng.normal(0, .55, count), -1.1, 1.1); at[:, 1] += v * thick * body * .5
        p = s.on(at); i = np.array([np.argmin(((s.p - a) ** 2).sum(1)) for a in p]); p, n = s.p[i], s.n[i]; d = unit(np.stack([g[:, 0], np.zeros(count), g[:, 1]], 1)); up = np.interp(t, [0, .2, .6, 1], [1.1, .55, .1, -.1])[:, None] - .45 * v[:, None] * np.clip(t * 3, 0, 1)[:, None]
        d = unit(d + V3(0, 0, 1) * up + rng.normal(0, wild, (count, 3))); d = unit(d - n * (d * n).sum(1, keepdims=True) + n * lift); L = long * (.75 + .5 * rng.random(count)) * np.interp(t, [0, .5, 1], [.85, 1, .8])
        lay(R, grow(h.solid, p, n, d, L, 3, clear=(.02, .06), sink=.03), width * rng.uniform(.75, 1.25, count), (0, 0, 0), rng.choice(cells_, count), 1, rng, 12, root_normals=n)

def lashes(R, h, rng, long=.62, low=.3, count=11):
    e, r = h.eye, h.eye_r + h.bulge * .8
    for k in (1, -1):
        for up in (1, 0):
            if not up and not low: continue
            x = np.linspace(-.86, .97, count) * h.slit_w; z = h.slit(x)[0 if up else 1]; y = np.sqrt(np.maximum(r * r - np.minimum(x * x, 1.05 ** 2) - z * z, .05)) - 1.3 * np.maximum(np.abs(x) - 1.05, 0); p = e + np.stack([x, y - .05, z + (.02 if up else -.02)], 1); u = x / h.slit_w; size = (long if up else low) * np.interp(u, [-1, 0, .7, 1], [.5, .9, 1.1, .9])
            pts = [p]; d = unit(np.stack([.55 * u + .05, np.full(count, .9), np.full(count, .05 if up else -.45)], 1))
            for i in range(2): d = unit(d + V3(0, 0, .55 if up else -.15)); pts.append(pts[-1] + d * size[:, None] / 2)
            l = np.stack(pts, 1).astype(F) * V3(k, 1, 1); a = np.tile(unit(np.stack([np.ones(count) * k, -.9 * u * k * k, np.zeros(count)], 1))[:, None], (1, 3, 1)); a[..., 0] = np.abs(a[..., 0]); a[..., 1] *= 1; R.add(l, np.full((count, 3), .42), a, unit(np.tile(V3(0, 1, .4), (count, 3, 1))), rng.choice((4, 5), count), 1, rng.random(count) < .5)
