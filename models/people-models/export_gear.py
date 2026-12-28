import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gear
from gear import *
from stage import clear
from mark1 import lamp
clear(); pieces, a = gear.all_gear(); paint(); save(pieces, {'gear': surface('people_gear', a), 'ruby': lamp('set_ruby', gear.RUBY[0], .8)}, f'{ROOT}/runtime/assets/classic/people/gear.glb', f'{ROOT}/art/classic/people/gear.blend')
