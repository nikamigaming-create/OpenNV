
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stage import *
who = sys.argv[-1]
for view in ('front', 'side'):
    clear(); studio((1100, 1300), samples=16); Person(who).show(None)
    if view == 'front': grid('front', .5, 1.9, .05, .3 if False else .35); shoot(HERE + f'/out/grid_{who}_front.png', (0, 0, .9), (0, 5, .9), ortho=1.95)
    else: grid('side', .5, 1.9, .05, -.35 if False else .9); shoot(HERE + f'/out/grid_{who}_side.png', (0, 0, .9), (5, 0, .9), ortho=1.95)
