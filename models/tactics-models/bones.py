"""The people's skeleton in numbers, and poses of it. Facing +Y, right is +X, metres."""
import json, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); REF = HERE + '/ref'; UNIT = .0142875
def matrix(t): m = np.eye(4); m[:3, :3] = np.array(t['r'], float).reshape(3, 3) * t['s']; m[:3, 3] = t['t']; return m
def spin(q): w, x, y, z = np.array(q, float) / np.linalg.norm(q); return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
class Bones:
    def __init__(s): s.bones = [(b['name'], b['parent'], matrix(b['local'])) for b in json.load(open(REF + '/skel.json'))['bones']]; s.rest = s.world()
    def world(s, *poses):
        """Later poses go over earlier ones, bone by bone."""
        over = {}
        for p in poses: over |= {r['bone']: r for r in json.load(open(f'{REF}/{p}.json'))}
        out = {}
        for name, parent, local in s.bones:
            m = local.copy(); r = over.get(name)
            if poses and name == 'Bip01': m = np.eye(4)
            if r:
                if r['q']: m[:3, :3] = spin(r['q'])
                if r['t']: m[:3, 3] = r['t']
            out[name] = out.get(parent, np.eye(4)) @ m
        return out
    def moves(s, *poses): w = s.world(*poses); S = np.diag([UNIT] * 3 + [1]); return {b: S @ w[b] @ np.linalg.inv(s.rest[b]) @ np.linalg.inv(S) for b in w}
    def turned(s, turns, *poses):
        """A pose with some bones turned further, each about its own place and the body's axes; what hangs on them goes along."""
        M = s.moves(*poses); up = {n: p for n, p, _ in s.bones}
        for name, (x, y, z) in turns.items():
            b = 'Bip01 ' + name; at = (M[b] @ np.r_[s.rest[b][:3, 3] * UNIT, 1])[:3]; a, c, e = np.radians([x, y, z]); X = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]); Y = np.array([[np.cos(c), 0, np.sin(c)], [0, 1, 0], [-np.sin(c), 0, np.cos(c)]]); Z = np.array([[np.cos(e), -np.sin(e), 0], [np.sin(e), np.cos(e), 0], [0, 0, 1]]); T = np.eye(4); T[:3, :3] = Z @ Y @ X; T[:3, 3] = at - T[:3, :3] @ at
            for n in M:
                q = n
                while q and q != b: q = up.get(q)
                if q == b: M[n] = T @ M[n]
        low = min((M[f'Bip01 {k} Foot'] @ np.r_[s.rest[f'Bip01 {k} Foot'][:3, 3] * UNIT, 1])[2] for k in 'LR'); D = np.eye(4); D[2, 3] = .101 - low; return {n: D @ m for n, m in M.items()}
if __name__ == '__main__':
    b = Bones(); w = b.world('stand'); np.set_printoptions(precision=3, suppress=True)
    for n, p, _ in b.bones: print(f'{n:28s} {str(p):24s}', b.rest[n][:3, 3] * UNIT, w[n][:3, 3] * UNIT)
