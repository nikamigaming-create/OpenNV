"""shape.py <picture> <model path…>: a grey look at the game's own models from two sides, with their size in metres. Reads them in memory only."""
import struct, sys, zlib, numpy as np, cv2
from pathlib import Path
sys.path.insert(0, 'D:/code/OpenNV/local/map-world')
from shapes import DATA, mesh, taken
W, H = 640, 400

def drawn(v, t, turn):
    a = np.array(((np.cos(turn), -np.sin(turn), 0), (np.sin(turn), np.cos(turn), 0), (0, 0, 1))); q = (v - (v.min(0) + v.max(0)) / 2) @ a.T; tip = .35
    deep, high = q[:, 1] * np.cos(tip) - q[:, 2] * np.sin(tip), q[:, 1] * np.sin(tip) + q[:, 2] * np.cos(tip); s = min(W * .9 / np.ptp(q[:, 0]), H * .86 / np.ptp(high))
    p = np.c_[W / 2 + q[:, 0] * s, H / 2 - high * s]; n = np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    light = 60 + 170 * np.abs(n @ (np.array((-.5, -.6, .62)))); picture = np.full((H, W, 3), 25, 'u1')
    for k in np.argsort(-deep[t].mean(1)): cv2.fillConvexPoly(picture, p[t[k]].round().astype('i4'), (float(light[k]),) * 3, cv2.LINE_AA)
    return picture

wanted = [w.replace('/', '\\').lower() for w in sys.argv[2:]]; got = taken(set(wanted)); rows = []
for path in wanted:
    try:
        v, t = mesh(got[path]); row = np.hstack([drawn(v, t, a) for a in (.6, 3.7)]); size = np.ptp(v, 0) / 70
        cv2.putText(row, f'{path.split(chr(92))[-1]}  {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} m', (10, 22), 0, .6, (90, 220, 255), 1, cv2.LINE_AA); rows.append(row); print(path, len(t), 'triangles', v.min(0).round(), v.max(0).round())
    except Exception as wrong: print('not read:', path, type(wrong).__name__, wrong)
half = (len(rows) + 1) // 2; rows += [np.zeros_like(rows[0])] * (2 * half - len(rows)); cv2.imwrite(sys.argv[1], np.hstack([np.vstack(rows[:half]), np.vstack(rows[half:])]))
