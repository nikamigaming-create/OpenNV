import sys, struct, json, numpy as np
for f in sys.argv[1:]:
    b = open(f, 'rb').read(); n, = struct.unpack_from('<I', b, 12); j = json.loads(b[20:20 + n]); o = 28 + n; acc = j['accessors']; bad = 0; tot = 0; lo, hi = [9e9] * 3, [-9e9] * 3
    for i, a in enumerate(acc):
        if a['componentType'] == 5126:
            v = j['bufferViews'][a['bufferView']]; c = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
            bad += (~np.isfinite(np.frombuffer(b, np.float32, a['count'] * c, o + v.get('byteOffset', 0) + a.get('byteOffset', 0)))).sum()
    for x in j['nodes']:
        if 'mesh' in x:
            t = sum(acc[p['indices']]['count'] // 3 for p in j['meshes'][x['mesh']]['primitives']); tot += t
            if len(j['nodes']) < 30: print('  ', x['name'], t, 'mesh', x['mesh'], x.get('translation'))
            for p in j['meshes'][x['mesh']]['primitives']:
                a = acc[p['attributes']['POSITION']]; lo = [min(q) for q in zip(lo, a['min'])]; hi = [max(q) for q in zip(hi, a['max'])]
    print(f.split('/')[-1], 'triangles', tot, 'meshes', len(j['meshes']), 'size', [round(b - a, 3) for a, b in zip(lo, hi)], 'low', round(lo[1], 4), 'images', [(i.get('name'), round(j['bufferViews'][i['bufferView']]['byteLength'] / 1e6, 2)) for i in j.get('images', [])], 'not numbers', bad)
