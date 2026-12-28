import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import *
clear(); studio((2000, 1000))
m, w = Person('man'), Person('woman')
for i, p in enumerate((None, 'stand', 'walk1', 'sit', 'arms')): m.show(p, (i * 1.1, 0, 0))
for i, p in enumerate((None, 'fwalk1')): w.show(p, (5.5 + i * 1.1, 0, 0))
print({k: (v[:3, 3] * UNIT).round(3).tolist() for k, v in m.rest.items() if k.count(' ') <= 2 and 'Finger' not in k})
q = [r for r in m.shapes if r['name'] == 'Arms:1'][0]
for n, b, i, wt in q['bind']: print(n, np.abs(np.linalg.inv(m.rest[n]) - b).max().round(4), end='; ')
shoot(HERE + '/out/bodies.jpg', (3.3, 0, .95), (3.3, 14, 1.4), 50)
shoot(HERE + '/out/bodies_near.jpg', (0, 0, 1.2), (.4, 2.2, 1.4), 50)
