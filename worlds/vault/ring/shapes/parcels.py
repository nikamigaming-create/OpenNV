"""What Deacon Ham leaves of somebody: blender -b -P parcels.py. A butcher's crate with parcels tied with string, all labelled. Metres, read from -y.
Parts: Crate, and Parcel0 to Parcel6, which land in it one after the other. The boots come last, as nobody buys boots.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
HERE = os.path.dirname(os.path.abspath(__file__))
PINE, PAPER, STRING, INK, BLOOD, LEATHER, LABEL, IRON = (.62, .46, .28), (.70, .52, .36), (.88, .82, .66), (.14, .10, .09), (.46, .06, .05), (.17, .11, .07), (.90, .86, .74), (.30, .30, .30)
READ = Matrix.Rotation(math.radians(90), 4, 'X')
fresh()

part('Crate')
for y in (-.30, .30):
    for z in (.075, .185): box((1.16, .022, .090), PINE, (0, y, z), .005, .5)
for x in (-.57, .57):
    for z in (.075, .185): box((.022, .60, .090), PINE, (x, 0, z), .005, .5)
    for y in (-.275, .275): box((.045, .040, .25), PINE, (x * .955, y, .125), .005, .5)
for k in range(5): box((1.14, .108, .016), PINE, (0, -.236 + .118 * k, .012), .004, .5)
words("HAM'S", .085, INK, (-.32, -.312, .185), READ, .001)
words('FRESH TODAY', .050, INK, (.24, -.312, .185), READ, .001)
words('LOCAL PRODUCE', .050, INK, (0, -.312, .075), READ, .001)

def parcel(number, at, size, name, turned_by, round_=0.):
    """Brown paper with folded ends, a string both ways, a bow and a label, and where it was not wrapped fast enough, a stain."""
    part(f'Parcel{number}', at)
    x, y, z = at
    w, d, h = size
    turn = Matrix.Rotation(math.radians(turned_by), 4, 'Z')
    place = lambda q: Vector(at) + turn @ Vector(q)
    if round_:
        made = ball(round_, PAPER, (x, y, z + h * .5), wear=.04)
        box((w * .5, d * .5, .02), PAPER, place((0, 0, .012)), .008, .1, turn=turn)
    else: made = box(size, PAPER, place((0, 0, h / 2)), .020, .06, turn=turn)
    flushed(made, [(*place((w * .30, -d * .5, h * .30)), .050), (*place((w * .22, -d * .5, h * .12)), .035)], BLOOD)
    s = .5 * (round_ and .97 or 1.01)
    r = .0055
    if round_:
        for a in (0, math.pi / 2):
            pipe([Vector((x, y, z + h * .5)) + turn @ Vector((round_ * 1.01 * math.cos(b) * math.cos(a), round_ * 1.01 * math.cos(b) * math.sin(a), round_ * 1.01 * math.sin(b))) for b in np.linspace(0, 2 * math.pi, 40)], r, STRING, 6, .1)
    else:
        for loop in ([(w * s, 0, .003), (w * s, 0, h * 1.01), (-w * s, 0, h * 1.01), (-w * s, 0, .003)], [(w * .12, d * s, .003), (w * .12, d * s, h * 1.01), (w * .12, -d * s, h * 1.01), (w * .12, -d * s, .003)]):
            pipe([place(q) for q in loop], r, STRING, 6, .1)
    top = h * 1.0 if not round_ else h * .5 + round_
    for side in (-1, 1):
        pipe([place((w * .12 * (not round_) + side * .045 * math.sin(b) * (1.2 - .2 * math.cos(b)), .022 * side * math.sin(2 * b) , top + .010 + .016 * math.sin(b))) for b in np.linspace(0, math.pi, 12)], .005, STRING, 6, .1)
    front = -d / 2 if not round_ else -round_
    box((w * .62 if not round_ else .13, .004, .050), LABEL, place((-w * .14 * (not round_), front - .004, h * .55)), .001, .05, turn=turn)
    words(name, .034 if len(name) < 8 else .027, INK, place((-w * .14 * (not round_), front - .008, h * .55)), turn @ READ, .001)

parcel(0, (-.34, .10, .02), (.36, .26, .17), 'CHUCK', 4)
parcel(1, (.08, .12, .02), (.38, .24, .20), 'RIBS', -5)
parcel(2, (.38, .06, .02), (.22, .34, .15), 'RUMP', 3)
parcel(3, (-.28, -.12, .02), (.42, .17, .13), 'SHANK', -3)
parcel(4, (.12, -.13, .02), (.34, .16, .12), 'ELBOWS', 5)
parcel(5, (.02, .06, .20), (.28, .28, .26), 'HEAD', 8, round_=.135)
part('Parcel6', (.62, -.52, 0))
for k, (x, turn) in enumerate(((.55, .1), (.74, -.2))):
    pipe([(x, -.52, 0), (x, -.52, .10), (x + .005, -.515, .20), (x + .01, -.51, .28)], [.058, .056, .060, .068], LEATHER, 20, .4)
    lump([(x, -.57, .045, .058), (x + .1 * turn, -.64, .040, .052), (x, -.50, .045, .055)], LEATHER, .4, .012, 4)
    box((.105, .25, .018), (.07, .06, .05), (x, -.565, .010), .006, .2)
box((.16, .004, .055), LABEL, (.645, -.60, .19), .001, .05)
words('NO USE', .036, INK, (.645, -.604, .19), READ, .001)
pipe([(.60, -.585, .21), (.645, -.585, .25), (.69, -.585, .21)], .003, STRING, 6, 0)

made = gathered()
saved(os.path.join(HERE, 'parcels.npz'), made)
print('triangles', sum(len(rows[3]) for rows in made.values()), 'points', sum(len(rows[0]) for rows in made.values()))
seen(os.path.join(HERE, '../obj/parcels'), made, [((0, -2.2, .95), (0, -.05, .12), 48), ((.9, -1.3, .9), (.05, 0, .12), 48), ((-.3, -.9, .5), (-.05, 0, .17), 45)])
