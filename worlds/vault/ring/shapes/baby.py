"""Second Childhood: what is left of the loser for a while. blender -b -P baby.py. A baby sits in clothes that were cut for a grown-up and cries.
Metres, facing -y. Parts that move: Head, Jaw, ArmLeft, ArmRight, Tears. It is a joke, and nothing else ever happens to the baby.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import kit
HERE = os.path.dirname(os.path.abspath(__file__))
INSIDE, WHITE, TEAR = (.36, .09, .09), (.90, .88, .82), (.72, .84, .92)
# skin, flush, hair and what they wore, in the order of FIGHTERS in cast.py
LOOKS = (((.86, .62, .50), (.86, .50, .42), (.80, .72, .55), (.33, .41, .60)), ((.36, .23, .16), (.48, .24, .19), (.10, .08, .07), (.62, .58, .51)),
         ((.82, .62, .46), (.84, .48, .37), (.13, .09, .08), (.54, .31, .15)), ((.70, .49, .36), (.74, .40, .31), (.13, .10, .08), (.44, .54, .50)))

def folds(thing, deep, seed, wide=.05):
    """Creases that hang downwards."""
    mesh = thing.data
    v = np.array([p.co[:] for p in mesh.vertices])
    n = np.array([p.normal[:] for p in mesh.vertices])
    a = np.arctan2(v[:, 0], v[:, 1])
    far = np.hypot(v[:, 0], v[:, 1])
    push = np.sin(a * 13 + 5 * kit._noise(v, .10, seed)) * (.4 + .6 * kit._noise(v, wide, seed + 1)) + (kit._noise(v, wide * .6, seed + 2) - .5) * 1.4
    v += n * (deep * push * np.clip(far / .10, .2, 1))[:, None]
    mesh.vertices.foreach_set('co', v.ravel())
    mesh.update()

def baby(SKIN, FLUSH, HAIR, CLOTH):
    DARKER = tuple(k * .75 for k in CLOTH)
    # The heap: a shirt that has slid down and spread over the floor, its collar standing round the neck like a barrel.
    part('Heap')
    heap = lump([(0, .02, .10, .15), (0, .02, .20, .115), (.12, -.02, .055, .11), (-.12, -.02, .055, .11), (.0, -.15, .035, .11), (.13, -.16, .03, .09), (-.12, -.17, .03, .09), (0, .16, .045, .12), (.20, .06, .025, .085), (-.21, .07, .025, .085), (0, -.25, .015, .07)], CLOTH, .12, .011, 4)
    folds(heap, .011, 3)
    collar = turned([(.105, .235), (.112, .262), (.128, .300), (.134, .322), (.128, .326), (.120, .304), (.104, .268), (.096, .240)], CLOTH, (0, .015, 0), 40, .12)
    folds(collar, .004, 9)
    for side in (-1, 1):                                                    # the points of the collar
        data = bpy.data.meshes.new('point')
        corners = [(.014, -.118, .316), (.078, -.092, .320), (.046, -.136, .262)]
        data.from_pydata([(side * x, y - k * .008, z) for k in (0, 1) for x, y, z in corners], [], [(3, 4, 5), (2, 1, 0), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)])
        data.update()
        point = kit._keep(data, CLOTH, .1, True, .002)
        bm = bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(data)
        bm.free()
    for k in range(3):
        turned([(.011, 0), (.012, .003), (.006, .0045)], WHITE, (.004, -.152 - .038 * k, .205 - .062 * k), 14, .1, turn=Matrix.Rotation(math.radians(66), 4, 'X'))
    # One grown-up boot stands beside it. Nobody is in it.
    pipe([(.27, .05, .0), (.27, .05, .05), (.272, .055, .12), (.285, .06, .20)], [.043, .040, .042, .050], (.17, .11, .07), 20, .5)
    lump([(.27, -.03, .022, .036), (.27, -.075, .022, .034), (.27, .03, .024, .038)], (.17, .11, .07), .5, .010, 4)
    box((.080, .19, .014), (.07, .06, .05), (.27, -.015, .006), .005, .2)

    def sleeve(name, side):
        part(name, (side * .105, .0, .225))
        s = side
        tube = pipe([(s * .085, .0, .225), (s * .14, -.035, .215), (s * .185, -.08, .20), (s * .205, -.125, .215), (s * .20, -.155, .245)], [.056, .058, .055, .052, .058], CLOTH, 22, .12)
        folds(tube, .006, 5 + side)
        pipe([(s * .30 - s * .10, -.155, .245), (s * .197, -.166, .262)], [.060, .063], DARKER, 22, .1)
        lump([(s * .198, -.168, .272, .030), (s * .198, -.176, .300, .030)] + [(s * (.198 + .0135 * k), -.186 - .002 * abs(k), .328 - .004 * abs(k), .0125) for k in (-1.5, -.5, .5, 1.5)] + [(s * .166, -.188, .302, .0125), (s * .158, -.190, .312, .0105)], SKIN, 0, .006, 2)
    sleeve('ArmLeft', -1)
    sleeve('ArmRight', 1)

    part('Head', (0, .01, .30))
    z = .405
    FACE = z - .012                                                          # babies carry their faces low
    SIDES = (-1, 1)
    head = lump([(0, .022, z + .030, .118), (0, .040, z + .012, .108), (0, -.004, z + .046, .098), (-.052, -.040, z - .038, .066), (.052, -.040, z - .038, .066), (0, -.050, z - .060, .046), (0, .01, z - .07, .06)]
                + [(side * .043, -.088, FACE + .034, .020, (1.5, .7, .6)) for side in SIDES] + [(side * .046, -.090, FACE + .004, .018, (1.4, .7, .5)) for side in SIDES],
                SKIN, 0, .006, 5, hollows=[(0, -.128, FACE - .046, .026, (1.1, 1.1, .8))])
    flushed(head, [(side * .064, -.092, FACE - .024, .032) for side in SIDES] + [(side * .043, -.10, FACE + .018, .016) for side in SIDES], FLUSH)
    bpy.context.view_layer.update()

    def on(x, z, above=0.):
        """The place on the face's skin seen from the front at x, z."""
        hit, place, normal, _ = head.ray_cast(Vector((x, -.4, z)), Vector((0, 1, 0)))
        assert hit, (x, z)
        return place + normal * above

    def drawn(points, wide, colour, above=0., sides=10):
        """A line that lies on the skin, thin at both ends."""
        last = len(points) - 1
        return pipe([on(x, z, above) for x, z in points], [wide * (.25 + .75 * math.sin(math.pi * k / last) ** .6) if 0 < k < last else wide * .2 for k in range(last + 1)], colour, sides, 0)

    steps = np.linspace(0, 1, 9)
    for side in SIDES:
        ear = lump([(side * .116, .026, FACE + .004, .024, (.45, .8, 1.1)), (side * .119, .018, FACE - .006, .013, (.5, .8, 1.))], SKIN, 0, .006, 2)
        flushed(ear, [(side * .123, .015, FACE, .014)], FLUSH)
        drawn([(side * (.024 + .042 * t), FACE + .015 + .009 * math.sin(math.pi * t)) for t in steps], .0021, (.36, .19, .15))               # squeezed shut
        drawn([(side * (.028 + .034 * t), FACE + .054 - .010 * t + .003 * math.sin(math.pi * t)) for t in steps], .0024, tuple(k * .77 for k in SKIN))  # hardly a brow yet
    flushed(lump([(0, -.112, FACE - .004, .0125), (-.010, -.107, FACE - .008, .0075), (.010, -.107, FACE - .008, .0075)], SKIN, 0, .004, 4), [(0, -.125, FACE - .006, .010)], FLUSH)
    ball(.030, INSIDE, (0, -.088, FACE - .046), (1.0, .50, .82), 0)
    LIP = tuple(k * f for k, f in zip(SKIN, (.98, .84, .86)))
    pipe([(.031 * math.cos(a), -.106 + .010 * abs(math.cos(a)) ** 2, FACE - .046 + .024 * math.sin(a)) for a in np.linspace(-.25, math.pi + .25, 17)], [.0026 + .0016 * math.sin(math.pi * k / 16) for k in range(17)], LIP, 12, 0)
    box((.009, .005, .009), WHITE, (.005, -.106, FACE - .029), .0025, 0)
    curl = np.linspace(0, 1, 26)                                             # the one lock, in a loop
    pipe([(.024 * math.sin(7.2 * t) * (1 - .35 * t), -.020 - .022 * (1 - math.cos(7.2 * t)) * (1 - .35 * t), z + .139 + .030 * t) for t in curl], [.0042 * (1 - .85 * t) for t in curl], HAIR, 8, 0)

    part('Jaw', (0, -.045, FACE - .052))
    lump([(0, -.070, FACE - .088, .030), (-.026, -.060, FACE - .082, .027), (.026, -.060, FACE - .082, .027)], SKIN, 0, .006, 5)
    pipe([(.030 * math.cos(a), -.104 + .010 * abs(math.cos(a)) ** 2, FACE - .050 + .022 * math.sin(a)) for a in np.linspace(math.pi + .1, 2 * math.pi - .1, 15)], [.0026 + .0022 * math.sin(math.pi * k / 14) for k in range(15)], LIP, 12, 0)
    ball(.016, (.84, .45, .42), (0, -.092, FACE - .062), (1.15, .9, .5), 0)
    part('Tears', (0, -.10, FACE))
    for side in SIDES:
        drawn([(side * (.066 + .010 * t), FACE + .008 - .050 * t) for t in steps], .0032, TEAR, .0008)
        at = on(side * .077, FACE - .046, .001)
        lump([(*at, .0060), (at.x, at.y, at.z + .006, .0040)], TEAR, 0, .003, 2)

for number, looks in enumerate(LOOKS):
    fresh()
    baby(*looks)
    made = gathered(rays=40, reach=.2, seed=4)
    saved(os.path.join(HERE, f'baby{number}.npz'), made)
    print('triangles', sum(len(rows[3]) for rows in made.values()), 'points', sum(len(rows[0]) for rows in made.values()))
    if number < 3: seen(os.path.join(HERE, f'../obj/baby-{number}'), made, [((.3, -.95, .5), (0, 0, .29), 48)])
