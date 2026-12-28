"""shape.py <picture> <model path…>: a grey look at the game's own models from two sides, with their size in metres. Reads them in memory only."""
import struct, sys, zlib, numpy as np, cv2
from pathlib import Path
sys.path.insert(0, 'D:/code/OpenNV/local/vault-model')
from build import nif
DATA = Path('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data'); W, H = 640, 400

def taken(wanted):
    """The bytes of the wanted files, by path."""
    got = {}
    for bsa in DATA.glob('*.bsa'):
        with open(bsa, 'rb') as f:
            head = struct.unpack('<4s8I', f.read(36)); folders, flags, files, rows = head[4], head[3], head[5], []
            counts = [struct.unpack('<QII', f.read(16))[1] for _ in range(folders)]
            for count in counts:
                folder = f.read(f.read(1)[0])[:-1].decode('latin1'); rows += [(folder, *struct.unpack('<QII', f.read(16))[1:]) for _ in range(count)]
            for (folder, size, at), name in zip(rows, f.read(head[7]).split(b'\0')):
                path = f'{folder}\\{name.decode("latin1")}'
                if path not in wanted: continue
                f.seek(at); packed = bool(flags & 4) != bool(size & 0x40000000); data = f.read(size & 0x3FFFFFFF)
                if flags & 0x100: data = data[data[0] + 1:]
                got[path] = zlib.decompress(data[4:]) if packed else data
    return got

def mesh(raw):
    """All triangles of a model as places in the game's units."""
    places, faces, count = [], [], 0
    def walk(node, turn, at, size):
        nonlocal count
        q = node.rotation; r = np.array([[q.m_11, q.m_12, q.m_13], [q.m_21, q.m_22, q.m_23], [q.m_31, q.m_32, q.m_33]]).T
        at = at + turn @ np.array((node.translation.x, node.translation.y, node.translation.z)) * size; turn, size = turn @ r, size * node.scale
        if type(node).__name__ in ('NiTriShape', 'NiTriStrips') and node.data and len(node.data.vertices):
            v = np.array([(p.x, p.y, p.z) for p in node.data.vertices]); places.append(v @ turn.T * size + at); faces.append(np.array(node.data.get_triangles()) + count); count += len(v)
        for child in getattr(node, 'children', []):
            if child and hasattr(child, 'rotation'): walk(child, turn, at, size)
    walk(nif.check(raw)[0].roots[0], np.eye(3), np.zeros(3), 1.)
    return np.vstack(places), np.vstack(faces)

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
