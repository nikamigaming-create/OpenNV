"""What is in a finished model, and whether it keeps the contract. check.py name [name ...]"""
import bpy, sys, json, struct, os, numpy as np
D = 'D:/code/OpenNV/runtime/assets/classic/creatures/'; T = {5126: '<f4', 5123: '<u2', 5121: 'u1', 5125: '<u4'}; N = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
for name in sys.argv[sys.argv.index('--') + 1:]:
    b = open((D if '/' not in name else D.replace('creatures/', '')) + name + '.glb', 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; g = json.loads(b[20:20 + n]); d = b[28 + n:]
    def read(i):
        a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; t = np.dtype(T[a['componentType']]); k = N[a['type']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0); s = v.get('byteStride') or t.itemsize * k; raw = np.frombuffer(d, 'u1', s * (a['count'] - 1) + t.itemsize * k, o); return np.lib.stride_tricks.as_strided(raw, (a['count'], t.itemsize * k), (s, 1)).copy().view(t).reshape(a['count'], k)
    print('==', name, len(b) // 1024, 'KB; skins', len(g['skins']), 'joints', len(g['skins'][0]['joints'])); total = 0; lo = np.full(3, 9e9); hi = -lo
    for m in g['meshes']:
        for p in m['primitives']:
            A = p['attributes']; v = read(A['POSITION']); f = read(p['indices']).reshape(-1, 3); w = read(A['WEIGHTS_0']); total += len(f); lo = np.minimum(lo, v.min(0)); hi = np.maximum(hi, v.max(0)); area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
            bad = {k: int((~np.isfinite(read(i).astype(float))).sum()) for k, i in A.items()}; print('  ', m['name'], g['materials'][p['material']]['name'], len(v), 'points', len(f), 'triangles; at origin', int((np.abs(v).max(1) < 1e-6).sum()), 'not numbers', sum(bad.values()), 'no area', int((area < 1e-10).sum()), 'weights off', int((np.abs(w.sum(1) - 1) > .01).sum()), 'tangents', 'TANGENT' in A)
    print('   triangles', total, 'from', lo.round(3), 'to', hi.round(3)); names = [x.get('name') for x in g['nodes']]; print('   bones', [names[j] for j in g['skins'][0]['joints']]); print('   turned at rest', [names[j] for j in g['skins'][0]['joints'] if np.abs(np.array(g['nodes'][j].get('rotation', [0, 0, 0, 1]))[:3]).max() > 1e-3])
    for a in g.get('animations', []):
        gap = 0.; end = 0.
        for c in a['channels']:
            s = a['samplers'][c['sampler']]; q = read(s['output']); end = max(end, float(read(s['input']).max()))
            if c['target']['path'] == 'rotation': gap = max(gap, 2 * np.degrees(np.arccos(min(1, abs(float(q[0] @ q[-1]))))))
        print('   motion', a['name'], '%.2f s' % end, len(a['channels']), 'channels; first to last pose %.2f degrees' % gap)
    for i in g.get('images', []): v = g['bufferViews'][i['bufferView']]; print('   picture', i.get('name'), i['mimeType'], v['byteLength'] // 1024, 'KB', end=';')
    print()
