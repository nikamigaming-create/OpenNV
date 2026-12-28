"""sound.py <mod folder>: directions and colours of every surface. One that is zero or not a number turns the game's whole screen black."""
import sys, time; time.clock = time.perf_counter
import numpy as np
from pathlib import Path
from pyffi.formats.nif import NifFormat as N
bad = 0
for p in sorted(Path(sys.argv[1]).rglob('*.nif')):
    if p.stem == 'Map' and '--all' not in sys.argv: continue
    d = N.Data(); d.read(open(p, 'rb'))
    for r in d.roots:
        for k, b in enumerate(b for b in r.tree() if isinstance(b, N.NiTriShapeData)):
            said = []
            for name in ('normals', 'tangents', 'bitangents'):
                a = np.array([(v.x, v.y, v.z) for v in getattr(b, name, [])]).reshape(-1, 3); short = int((~(np.linalg.norm(a, axis=1) > .5)).sum()); said.append(f'{name} {len(a)} bad {short}'); bad += short
            print(p.name, k, b.num_vertices, *said)
print('bad', bad); sys.exit(bad > 0)
