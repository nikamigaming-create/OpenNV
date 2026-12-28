import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import *
clear(); studio((1800, 500), samples=12)
for i in range(8): Person(f'h{i}').show('p_mtidle', (i * .45, 0, 0), hide=('armor',))
shoot(f'{HERE}/out/hair.jpg', (1.575, 0, 1.62), (1.575, -4.2, 1.66), 42)
