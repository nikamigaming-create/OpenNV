import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import *
from mutant import Mutant
clear(); studio()
for i, n in enumerate(('sulik', 'set', 'cabbot')): Person(n, bare=False).show(None, (i * 1.8, 0, 0))
shoot(HERE + '/out/heads_front.jpg', (1.8, 0, 1.66), (1.8, 9, 1.66), 60, (2000, 700), ortho=4.6)
for i, n in enumerate(('sulik', 'set', 'cabbot')): shoot(HERE + f'/out/heads_{n}.jpg', (i * 1.8, 0, 1.70), (i * 1.8, 6, 1.70), 60, (700, 700), ortho=.5); shoot(HERE + f'/out/heads_{n}_side.jpg', (i * 1.8 + .001, 0, 1.70), (i * 1.8 + .9, .3, 1.72), 60, (700, 700), ortho=.5)
clear(); studio(); a = Mutant('marcus'); b = Mutant('harry1', 'harry2')
for i, (m, pose) in enumerate(((a, None), (b, None), (a, 'smidle'), (b, 'smidle'))): m.show(pose, (i * 2.4, 0, 0)); print(m.name, pose, [ (r['name'], len(r['v'])) for r in m.shapes])
for v, eye in (('front', (3.6, 12, 1.4)), ('back', (3.6, -12, 1.4)), ): shoot(HERE + f'/out/mut_{v}.jpg', (3.6, 0, 1.3), eye, 60, (2400, 800), ortho=9)
r = a.rest; print({k: (v[:3, 3] * UNIT).round(2).tolist() for k, v in r.items() if any(q in k for q in ('Head', 'Neck', 'Spine', 'Clav', 'UpperArm', 'Forearm', 'Pelvis'))})
for m, n, x in ((a, 'marcus', 0), (b, 'harry', 2.4)):
    p = np.vstack([m.points(s, m.rest) for s in m.shapes]); print(n, p.min(0), p.max(0))
