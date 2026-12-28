"""glimpse.py <picture> <model ...>: a quick look at finished models without the game, lit from the left, nearest last."""
import sys, numpy as np, cv2
from pathlib import Path
from build import nif, HERE
W, H = 900, 480; sheet = []
for name in sys.argv[2:]:
    root = nif.check((HERE / f'mod/meshes/OpenNV/{name}.nif').read_bytes())[0].roots[0]; found = []
    def walk(node):
        if type(node).__name__ in ('NiTriShape', 'NiTriStrips') and node.data.vertex_colors: d = node.data; found.append((np.array([(q.x, q.y, q.z) for q in d.vertices]), np.array([(c.r, c.g, c.b) for c in d.vertex_colors]), np.array([(t.v_1, t.v_2, t.v_3) for t in d.triangles])))
        for q in getattr(node, 'children', []): q and walk(q)
    walk(root); found = found[:2]; at = np.cumsum([0] + [len(f[0]) for f in found]); v = np.concatenate([f[0] for f in found]); c = np.concatenate([f[1] for f in found]); t = np.concatenate([f[2] + k for f, k in zip(found, at)])
    for turn in (.9, 2.6):
        a = np.array(((np.cos(turn), -np.sin(turn), 0), (np.sin(turn), np.cos(turn), 0), (0, 0, 1))); q = (v - (v.min(0) + v.max(0)) / 2) @ a.T; tip = .45; y = q[:, 1] * np.cos(tip) - q[:, 2] * np.sin(tip); z = q[:, 1] * np.sin(tip) + q[:, 2] * np.cos(tip); s = 100
        p = np.c_[W / 2 + q[:, 0] * s, H / 2 - z * s]; n = np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); light = .35 + .65 * np.clip(np.abs(n @ (-.5, -.4, .77)), 0, 1); img = np.full((H, W, 3), 60, 'u1')
        for k in np.argsort(-y[t].mean(1)): cv2.fillConvexPoly(img, p[t[k]].round().astype('i4'), tuple(int(x) for x in np.clip(c[t[k]].mean(0) * light[k], 0, 1)[::-1] * 255), cv2.LINE_AA)
        sheet.append(img)
rows = [np.hstack(sheet[k:k + 2]) for k in range(0, len(sheet), 2)]; cv2.imwrite(sys.argv[1], np.vstack(rows))
