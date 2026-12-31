"""dry.py marcus|harry: builds the gear without Blender, to find slips before a turn is spent on them."""
import sys, time; from unittest.mock import MagicMock
for m in ('bpy', 'bmesh', 'mathutils', 'mathutils.kdtree'): sys.modules[m] = MagicMock()
import numpy as np, heads, rigs, trunk as B
for who in sys.argv[1:]:
    H = heads.BY[who](); B.MORE = rigs.MORE[who]
    for f in (rigs.HEADGEAR, rigs.BODYGEAR):
        t = time.time(); G = f[who](H); print(who, len(G.rows), 'pieces', sum(len(r[1]) for r in G.rows), 'faces', '%.0f s' % (time.time() - t)); m = {}
        for p, q, w, *_ in G.rows: assert len(p) and np.isfinite(p).all(), w; m[w] = m.get(w, 0) + 1
        print(m)
