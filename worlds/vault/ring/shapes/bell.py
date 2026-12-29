"""The bell on the committee's table: blender -b -P bell.py. Metres; it stands on z = 0 and is read from +y, where people come from."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
HERE = os.path.dirname(os.path.abspath(__file__))
WOOD, BRASS, CARD, INK, RED = (.36, .20, .11), (.74, .56, .22), (.88, .83, .68), (.13, .10, .09), (.50, .10, .07)
READ = Matrix.Rotation(math.radians(180), 4, 'Z') @ Matrix.Rotation(math.radians(62), 4, 'X')
fresh()
part('Bell')
box((.34, .24, .030), WOOD, (0, 0, .015), .008, .45)
box((.30, .20, .006), RED, (0, 0, .032), .002, .2)
turned([(.082, .036), (.084, .042), (.080, .050), (.076, .072), (.060, .098), (.034, .114), (.012, .118), (.010, .134), (.017, .138), (.017, .146), (.006, .150)], BRASS, (0, -.025, 0), 40, .35)
card = Matrix.Rotation(math.radians(28), 4, 'X')
box((.27, .006, .058), CARD, (0, .092, .052), .002, .1, turn=card)
words('RING FOR A DECISION', .021, INK, (0, .0965, .0535), READ, .0008)
made = gathered(reach=.12)
saved(os.path.join(HERE, 'bell.npz'), made)
print('triangles', sum(len(rows[3]) for rows in made.values()), 'points', sum(len(rows[0]) for rows in made.values()))
seen(os.path.join(HERE, '../obj/bell'), made, [((.18, .62, .42), (0, 0, .06), 50)], sun=(.4, .8, .9))
