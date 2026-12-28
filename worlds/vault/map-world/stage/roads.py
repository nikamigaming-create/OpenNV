"""roads.py [length] [half width] [near=x,y]: straight lines on the map that a truck can drive without going through a house, easiest first. near=x,y keeps the ones with an end there."""
import sys, numpy as np
length, half = (float(sys.argv[k]) if len(sys.argv) > k else d for k, d in ((1, 100), (2, 3.2)))
map_ = np.load('obj/map.npz'); land = map_['v']; box = lambda q: (np.floor((q[..., 0] + 234)).astype(int), np.floor((q[..., 1] + 160)).astype(int))
# The ground is what most corners of a square agree on from below; whatever stands more than a man's knee over it is in the way.
points = np.concatenate([land[:, k] for k in range(3)] + [land.mean(1)] + [(land[:, a] + land[:, b]) / 2 for a, b in ((0, 1), (1, 2), (2, 0))]); x, y = box(points); ok = (points[:, 2] > 34) & (x >= 0) & (x < 480) & (y >= 0) & (y < 320); x, y, z = x[ok], y[ok], points[ok, 2]
low, high = np.full((480, 320), np.inf), np.full((480, 320), -np.inf); np.minimum.at(low, (x, y), z); np.maximum.at(high, (x, y), z)
smooth = np.where(np.isfinite(low), low, np.nan); full = np.isfinite(smooth); blocked = np.zeros_like(full)
for dx in range(-2, 3):
    for dy in range(-2, 3): blocked |= full & (high > np.roll(np.roll(np.where(full, low, np.inf), dx, 0), dy, 1) + 3.4) & (abs(dx) + abs(dy) < 2)
if 'look' in sys.argv: import cv2; cv2.imwrite('obj/ways.png', cv2.resize(np.dstack([blocked * 255, np.nan_to_num((smooth - 30) * 5).clip(0, 255), full * 90]).astype('u1').transpose(1, 0, 2)[::-1], None, fx=3, fy=3, interpolation=0)); print(full.mean(), blocked.mean()); sys.exit()
found = []
for x0 in range(-225, 205, 5):
    for y0 in range(-128, 136, 3):
        for turn in range(0, 180, 6):
            a = np.radians(turn); way = np.array((np.cos(a), np.sin(a))); side = np.array((-way[1], way[0])); s = np.arange(0, length, 1.); w = np.arange(-half, half + .1, 1.)
            q = np.array((x0, y0)) + s[:, None, None] * way + w[None, :, None] * side; i, j = box(q)
            if i.min() < 0 or i.max() >= 480 or j.min() < 0 or j.max() >= 320: continue
            f = full[i, j]; hits = blocked[i, j].sum()
            if f.mean() < .97 or hits > 10: continue
            h = np.nanmedian(np.where(f, smooth[i, j], np.nan), 1); h = h[np.isfinite(h)]
            if h.min() < 34 or np.ptp(h) > 18: continue
            found.append((hits * 2 + np.ptp(h) + 10 * np.abs(np.diff(h)).max() / 4, x0, y0, turn, *np.round(q[-1, len(w) // 2]), round(float(h.min())), round(float(h.max()))))
near = [float(w[5:].split(',')[k]) for w in sys.argv if w.startswith('near=') for k in (0, 1)]      # near=x,y: one end lies there
if near: found = [f for f in found if min(np.hypot(f[1] - near[0], f[2] - near[1]), np.hypot(f[4] - near[0], f[5] - near[1])) < 14]
found.sort(); print(len(found), 'lines'); seen = []
for f in found:
    if all(abs(f[1] - s[1]) + abs(f[2] - s[2]) > 14 for s in seen): seen.append(f); print(f'from {f[1]},{f[2]} to {f[4]:.0f},{f[5]:.0f} turned {f[3]}, height {f[6]} to {f[7]}, mark {f[0]:.1f}')
    if len(seen) > 13: break
