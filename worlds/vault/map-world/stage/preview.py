"""preview.py <rehearsal> <picture> [seconds between] [from] [to]: the real map through a story's own camera, without the game.
People are little figures (side 1 blue, side 2 red), clouds are discs; trucks of ours are drawn, and what is New Vegas's own is a yellow block."""
import sys, numpy as np, cv2
from functools import lru_cache
from pathlib import Path
ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'worlds/classic/nif.py').is_file())
sys.path.insert(0, str(ROOT))
from worlds.classic import nif
HERE = Path(__file__).resolve().parent; MODELS = HERE.parents[1] / 'vault-model/mod/meshes/OpenNV'; W, H = 480, 270

def shapes(name):
    """All triangles of a model with one colour each, already lit from the south-west."""
    corners, colours = [], []
    def walk(node):
        kind = type(node).__name__
        if kind in ('NiTriShape', 'NiTriStrips'):
            d = node.data; v = np.array([(q.x, q.y, q.z) for q in d.vertices], 'f4'); t = np.array([(q.v_1, q.v_2, q.v_3) for q in d.triangles]); c = np.array([(q.r, q.g, q.b) for q in d.vertex_colors], 'f4') if d.has_vertex_colors else np.ones((len(v), 3), 'f4')
            tex = [p.texture_set.textures[0].decode().lower() for p in node.properties if getattr(p, 'texture_set', None)]; tint = np.array((.62, .52, .34) if tex and 'land' in tex[0] else (.12, .35, .33) if tex and 'sea' in tex[0] else (1, 1, 1), 'f4')
            n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); light = .45 + .55 * np.clip(n @ (-.4, -.55, .73), 0, 1) if tex else 1.2 * np.ones(len(t)); corners.append(v[t]); colours.append(c[t].mean(1) * tint * light[:, None])
        for child in getattr(node, 'children', []): child and walk(child)
    walk(nif.check((MODELS / f'{name}.nif').read_bytes())[0].roots[0]); return np.concatenate(corners), np.concatenate(colours)
@lru_cache(None)
def ours(path): return [q for q in [shapes(Path(path.replace('\\', '/')).stem)]][0]
def cube(low, high, colour):
    low, high = np.array(low, 'f4'), np.array(high, 'f4'); c = np.array([(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]) * (high - low) + low
    t = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (1, 5, 7), (1, 7, 3), (0, 2, 6), (0, 6, 4)]); return c[t], np.repeat(np.array(colour, 'f4')[None], 12, 0) * np.repeat((.6, .8, .7, .9, 1., .5), 2)[:, None]

SIZES = {'nv_mccomplane01': (600, 500, 250), 'carhulk01': (60, 130, 60), 'carhulk03': (60, 130, 60), 'nukatruck01': (70, 200, 120), 'billboardempty01a': (250, 30, 400)}      # New Vegas's own things, half as wide, half as long, as high
def block(path): wide, long, high = SIZES.get(Path(path.replace('\\', '/')).stem.lower(), (100, 100, 100)); return cube((-wide, -long, 0), (wide, long, high), (.9, .8, .1))
frames = []
for line in Path(sys.argv[1]).read_text().splitlines():
    q = line.split()
    if q[0] == 't': frames.append((list(map(float, q[1:])), {'p': [], 'c': [], 'o': []}))
    elif q[0] == 'o': frames[-1][1]['o'].append((q[1], *map(float, q[2:])))
    else: frames[-1][1][q[0]].append(list(map(float, q[1:])))
every, first, last = (float(sys.argv[k]) if len(sys.argv) > k else d for k, d in ((3, 2.), (4, 0.), (5, 1e9)))
kept = HERE / 'obj/map.npz'; source = MODELS / 'Map.nif'
if not kept.exists() or kept.stat().st_mtime < source.stat().st_mtime: v, c = shapes('Map'); np.savez(kept, v=v.astype('f4'), c=c.astype('f4'))
world = np.load(kept); land, paint = world['v'], world['c']; middle = land.mean(1)

def drawn(frame):
    (t, *view), what = frame; at, to, wide = np.array(view[:3]), np.array(view[3:6]), view[6]; ahead = to - at; ahead /= np.linalg.norm(ahead); right = np.cross(ahead, (0, 0, 1)); right /= np.linalg.norm(right); up = np.cross(right, ahead); f = W / 2 / np.tan(np.radians(wide) / 2)
    depth = (middle - at) @ ahead; side = np.abs((middle - at) @ right); near = (depth > .5) & (side < depth * W / f * .5 + 8); v, c = [land[near]], [paint[near]]
    for path, size, x, y, z, facing in what['o']:
        a = np.array(((np.cos(facing), -np.sin(facing), 0), (np.sin(facing), np.cos(facing), 0), (0, 0, 1))); q, k = ours(path) if 'OpenNV' in path else block(path); v.append(q * size @ a.T + (x, y, z)); c.append(k)
    for army, doing, x, y, z, facing in what['p']:
        if doing: q, k = cube((-.7, -.4, 0), (.7, .4, 4.5) if doing not in (7, 9) else (3.8, .4, .8), (.35, .5, .9) if army == 1 else (.85, .3, .25)); v.append(q + (x, y, z)); c.append(k)
    v, c = np.concatenate(v), np.concatenate(c); q = v - at; d = q @ ahead; ok = (d > .3).all(1); q, d, c = q[ok], d[ok], c[ok]; p = np.stack([W / 2 + f * (q @ right) / d, H / 2 - f * (q @ up) / d], 2); on = (p[:, :, 0].max(1) > 0) & (p[:, :, 0].min(1) < W) & (p[:, :, 1].max(1) > 0) & (p[:, :, 1].min(1) < H); p, d, c = p[on], d[on].max(1), c[on]
    img = np.full((H, W, 3), (26, 20, 16), 'u1'); paint_ = (np.clip(c, 0, 1) ** .6 * 255).astype(int)[:, ::-1].tolist(); points = np.clip(p * 8, -30000, 30000).round().astype('i4'); clouds = [((np.array(k[1:4]) - at) @ ahead, k) for k in what['c']]
    order = [(-x, 0, k) for k, x in enumerate(d)] + [(-x, 1, k) for x, k in clouds if x > 1]; order.sort(key=lambda o: o[0])
    for x, cloud, k in order:
        if not cloud: cv2.fillConvexPoly(img, points[k], paint_[k], shift=3)
        else: q = np.array(k[1:4]) - at; cv2.circle(img, (int(W / 2 + f * (q @ right) / -x), int(H / 2 - f * (q @ up) / -x)), max(1, int(k[4] * f / -x / 2)), [(40, 150, 255), (190, 195, 205), (90, 120, 140), (190, 250, 255), (120, 230, 255)][int(k[0])], -1)
    cv2.putText(img, f'{t:.0f}', (6, 18), 0, .5, (255, 255, 255), 1, cv2.LINE_AA); return img
chosen, then = [], first
for fr in frames:
    if then <= fr[0][0] <= last: chosen.append(fr); then = fr[0][0] + every
sheet = np.zeros((H * -(-len(chosen) // 4), W * 4, 3), 'u1')
if __name__ == '__main__':
    from multiprocessing import Pool
    with Pool(6) as many:
        for k, img in enumerate(many.imap(drawn, chosen)): sheet[k // 4 * H:(k // 4 + 1) * H, k % 4 * W:(k % 4 + 1) * W] = img
    cv2.imwrite(sys.argv[2], sheet, [cv2.IMWRITE_JPEG_QUALITY, 85]); print(len(chosen), 'pictures')
