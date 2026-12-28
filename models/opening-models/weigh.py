"""Checks a finished model: python weigh.py film_name ... tells its weight by part, its nodes, stray points and broken numbers."""
import json, sys
import numpy as np
SIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
WIDE = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
for name in sys.argv[1:]:
    b = open(f'D:/code/OpenNV/runtime/assets/classic/props/{name}.glb', 'rb').read()
    n = int.from_bytes(b[12:16], 'little')
    j = json.loads(b[20:20 + n])
    d = b[28 + n:]
    views = j['bufferViews']
    print(name, len(b) / 1e6, 'MB')
    print(' pictures', sorted([(round(views[i['bufferView']]['byteLength'] / 1e6, 2), i.get('name')) for i in j.get('images', [])], reverse=True))
    parts, stray, total = {}, [], 0
    for node in j['nodes']:
        if 'mesh' not in node:
            continue
        low, high, tris = np.full(3, 1e9), np.full(3, -1e9), 0
        for p in j['meshes'][node['mesh']]['primitives']:
            for k, i in {**p['attributes'], 'index': p['indices']}.items():
                a = j['accessors'][i]
                parts[k] = parts.get(k, 0) + a['count'] * SIZE[a['componentType']] * WIDE[a['type']] / 1e6
                if a['componentType'] == 5126:
                    v = views[a['bufferView']]
                    w = WIDE[a['type']]
                    q = np.frombuffer(d, np.float32, a['count'] * w, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, w)
                    bad = int((~np.isfinite(q)).sum())
                    zero = int((np.abs(q).sum(1) == 0).sum()) if k in ('POSITION', 'NORMAL') else 0
                    if bad or zero > 3:
                        stray.append((node['name'], j['materials'][p['material']]['name'], k, 'broken', bad, 'zero', zero))
                    if k == 'POSITION':
                        low, high = np.minimum(low, q.min(0)), np.maximum(high, q.max(0))
            tris += j['accessors'][p['indices']]['count'] // 3
        total += tris
        t = np.array(node.get('translation', (0, 0, 0)))
        print(f"  {node['name']:14} {tris:7} pivot {np.round(t, 3)} from {np.round(low + t, 2)} to {np.round(high + t, 2)}", '' if not set(node) & {'rotation', 'scale'} else 'TURNED')
    print(' triangles', total, 'materials', len(j['materials']), 'draws', sum(len(m['primitives']) for m in j['meshes']))
    print(' weight', {k: round(v, 1) for k, v in parts.items()})
    print(' STRAY', stray or 'none')
