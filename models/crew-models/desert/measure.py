"""How far the cut stands off the body it is worn on, place by place. Only for looking: nothing of it is kept."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from suit_cut import *
from suit_cloth import outer, inner
from stage import Person, UNIT
from mathutils.bvhtree import BVHTree
np.set_printoptions(linewidth=220, precision=0, suppress=True)
for who in (Man, Woman):
    person = Person(who.name); V, F = [], []
    for s in person.shapes:
        if s['name'].split(':')[0].lower() in ('arms', 'arms01', 'lefthand', 'righthand') or s['name'] in ('UpperBody', 'outfit01:1') or 'body' in s['name'].lower() and 'cap' not in s['name'].lower(): F += [tuple(int(i) + len(V) for i in f) for f in s['f']]; V += [tuple(p) for p in s['v'] * UNIT]
    A = np.array(V); print(who.name, [s['name'] for s in person.shapes], A.min(0).round(2).tolist() and A.min(0) * 100, A.max(0) * 100)
    tree = BVHTree.FromPolygons(V, F)
    def off(P):
        out = []
        for p in P.reshape(-1, 3):
            at, n, _, d = tree.find_nearest(p); out.append(np.sign((np.array(p) - at).dot(n)) * d * 1000 if at is not None else 0)
        return np.array(out).reshape(P.shape[:-1])
    for front in (0, 1):
        P, phi, z, s = trunk_points(who, front, 13, 9); print('trunk', 'front' if front else 'back', 'mm off, columns from side to side'); print(np.c_[z[:, 4] * 100, off(P)])
    P, along, turn, s = sleeve_points(who, 14, 9, -.4, lambda t: 1.9 + 0 * t); print('sleeve: along*100; above, , behind, , below, , before, , above'); print(np.c_[along[:, 0] * 100, off(P)])
    P = round_arm(who.forearm, np.linspace(1, 2.05, 8)[:, None], np.linspace(0, 2 * np.pi, 9)[None]); print('forearm'); print(off(P))
    P, z, s = outer(who.legs, 1, 16, 9); print('leg outer front to back'); print(np.c_[z[:, 0] * 100, off(P)]); P, z, s = inner(who.legs, 1, 12, 7); print('leg inner'); print(np.c_[z[:, 0] * 100, off(P)])
