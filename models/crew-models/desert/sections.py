"""Widths of the body at every height of the cut. Only for looking: nothing of it is kept."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from suit_cut import *
from stage import Person, UNIT
np.set_printoptions(linewidth=200, precision=3, suppress=True)
for who, part in ((Man, 'Arms:0'), (Woman, 'outfit01:1')):
    s = next(q for q in Person(who.name).shapes if q['name'] == part); v = s['v'] * UNIT; arm = np.zeros(len(v))
    for name, bind, idx, k in s['bind']:
        if any(q in name for q in ('Arm', 'Fore', 'Hand')): arm[idx] += k
    print(who.name, len(v), 'parts', [q['name'] for q in Person(who.name).shapes])
    def row(z, m, near=.014): q = v[(np.abs(v[:, 2] - z) < near) & m]; return q
    print(' trunk z, x, back, front | cut')
    for r in who.trunk.rows:
        q = row(r[0], arm < .3)
        if len(q): print('  ', r[0], q[:, 0].max().round(3), q[:, 1].min().round(3), q[:, 1].max().round(3), '|', np.round(r[1:], 3), len(q))
    print(' leg z, in, out, back, front | cut')
    for r in who.legs.leg + [(.36,) + (0,) * 4, (.33,) + (0,) * 4, (.10,) + (0,) * 4, (.05,) + (0,) * 4]:
        q = row(r[0], v[:, 0] > 0)
        if len(q): print('  ', r[0], q[:, 0].min().round(3), q[:, 0].max().round(3), q[:, 1].min().round(3), q[:, 1].max().round(3), '|', r[1:], len(q))
    for r in who.legs.hips:
        q = row(r[0], v[:, 0] > 0)
        if len(q): print('  hip', r[0], q[:, 0].max().round(3), q[:, 1].min().round(3), q[:, 1].max().round(3), '|', r[1:], len(q))
    P = v[arm > .6]; P = P[P[:, 0] > 0]
    if len(P):
        along = along_arm(P); k = [np.abs(ALONG - a).argmin() for a in along]; d = P - LINE[k]; up, bk = (d * UP[k]).sum(1), (d * BACK[k]).sum(1)
        for a in (.12, .3, .55, .8, 1., 1.15, 1.3, 1.5, 1.7, 1.9): m = np.abs(along - a) < .06; print('  arm', a, 'above, below, behind, before', [x.round(3) for x in (up[m].max(), -up[m].min(), bk[m].max(), -bk[m].min())] if m.any() else '', '| sleeve', curve(who.sleeve, np.array(a)).round(3), 'forearm', curve(who.forearm, np.array(a)).round(3))
