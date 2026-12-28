"""Writes the first advanced power armour, and shows it once on somebody who carries the helmet at home."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mark1 import *
from stage import *
clear(); ps, m = everything(); save(ps, m, f'{ROOT}/runtime/assets/classic/people/mark1.glb', f'{ROOT}/art/classic/people/mark1.blend')
clear(); ps, m = everything(); studio(); man = Person('man')
for i, pose in enumerate(('stand', 'arms')):
    man.show(pose, (i * -1.5, 0, 0), hide=('armor', 'hand-left', 'hand-right')); w = man.world(pose)
    for p in ps[:2 if i == 0 else 4]: wear(p, man, w, m, (i * -1.5, 0, 0))
shoot(f'{HERE}/out/p_bare.jpg', (0, 0, 1.45), (.9, 1.8, 1.65), 55, (1100, 1000)); shoot(f'{HERE}/out/p_head.jpg', (-1.5, .02, 1.62), (-1.95, 1.4, 1.70), 60, (1100, 900))
