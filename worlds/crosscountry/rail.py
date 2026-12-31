"""The Night Mail, an elevated line through the same eight highway districts.

The survey is in native world units. A station pair is separated by an
integer number of spans. The near track, the horizon and the driver's
interpolator all take their endpoints from the same set of joints.
"""
from dataclasses import dataclass, field
import math

import numpy as np

from .landforms import fade

SPAN = 1024
ROUTE = 6
SLOT = 11
NAME = 'Night Mail'
MODEL = 'NightMail'
SPEED = 3600
RESPONSE = .137
BRAKE = 274
FLOOR = 158
END_X = 1140
END_Z = 56
GAUGE = 1.435

# Across-track offset and top of rail, from the west end of each survey.
# Flat approaches leave room for the station and the coach behind the cab.
JOINT = (6200, 560)
DEPOT = (END_X, END_Z)
SURVEYS = (
    # The quarry rises out of the flat, criss-crossed by gullies.
    (DEPOT, (3880, 264), (7460, 610), (8570, 960), (7320, 1230),
     (5860, 1180), (4950, 840), (6610, 590), JOINT),
    # The Colorado crossing is raised across the old floodplain.
    (JOINT, (7580, 675), (8240, 680), (6630, 725), (4860, 890),
     (5630, 770), (7460, 480), (7240, 420), JOINT),
    # High Desert switchbacks below a high cut.
    (JOINT, (5310, 910), (6410, 1330), (8040, 1760), (7970, 1820),
     (6210, 1490), (4670, 1210), (4910, 840), JOINT),
    # A shallow sweep along the foot of the High Plains.
    (JOINT, (7300, 495), (8380, 440), (8420, 550), (6990, 610),
     (5760, 635), (4710, 660), (5300, 590), JOINT),
    # The Ozarks, with two distinct saddles above the river.
    (JOINT, (8050, 920), (7820, 1360), (5890, 1160), (4650, 940),
     (5370, 1330), (6810, 1320), (8170, 940), JOINT),
    # Long low viaduct across the Great Rivers.
    (JOINT, (5670, 410), (5130, 330), (4930, 325), (6570, 320),
     (8240, 295), (8330, 328), (7630, 488), JOINT),
    # Coal Country climbs between the tips and falls towards the coast.
    (JOINT, (7670, 1020), (8320, 1560), (7270, 2110), (5220, 2260),
     (4970, 1860), (6590, 1320), (7900, 910), JOINT),
    (JOINT, (5000, 700), (4820, 890), (6430, 810), (8100, 650),
     (7430, 670), (5460, 430), (3150, 215), DEPOT),
)


def survey(region):
    """Cubic joins, quantised once to the precision of the game scripts."""
    index = region.number - 1
    knots = np.asarray(SURVEYS[index], dtype=float)
    y = np.arange(region.bound, -region.bound - 1, -SPAN)
    blocks = np.linspace(0, len(y) - 1, len(knots))
    if index == 0:
        blocks[0] += 6
    if index == len(SURVEYS) - 1:
        blocks[-1] -= 6
    u = np.interp(np.arange(len(y)), blocks, np.arange(len(knots)))
    start = np.minimum(np.floor(u).astype(int), len(knots) - 2)
    t = u - start
    weight = (t*t * (3 - 2*t))[:, None]
    track = np.round(knots[start] + (knots[start+1] - knots[start]) * weight, 3)
    dx, dz = np.abs(np.diff(track, axis=0)).max(axis=0) / SPAN
    if dx > .28 or dz > .045:
        raise ValueError(f'Railway bend or grade out of range in {region.name}: {dx}, {dz}')
    return y, track


def cut(surface):
    """Cut a path under the trestle. Preserve the original stream beds and road."""
    y, track = survey(surface.r)
    x = np.arange(surface.heights.shape[1])[None, :] * 128 + surface.x0 - 128
    axis = surface.axis
    lateral = np.interp(axis, y[::-1], track[::-1, 0])
    top = np.interp(axis, y[::-1], track[::-1, 1])
    clearance = lateral - surface.main
    if np.min(clearance) < 1030:
        raise ValueError(f'Track over the carriageway in {surface.r.name}')
    distance = np.abs(x - lateral[:, None])
    # Keep a 6 m clear envelope. At the terminals shrink the cut to
    # preserve the adjacent hardtop and fade into the existing end socket.
    width = np.clip(clearance - 940, 100, 2050)[:, None]
    weight = 1 - fade((distance - 310) / width)
    existing = surface.heights.astype(float)
    bed = np.minimum(existing, (top[:, None] - 116) / 8)
    if surface.r.number in (1, len(SURVEYS)):
        at = axis if surface.r.number == 1 else -axis
        weight *= fade((surface.r.bound - at[:, None]) / SPAN)
    surface.heights[:] = np.rint(existing + weight * (bed - existing))
    surface.normals = surface.make_normals()
    surface.rail_x = lateral
    return track


def clear(surface, x, y, radius):
    """Exclude stones and branches within the train loading gauge."""
    return abs(x - np.interp(y, surface.axis, surface.rail_x)) >= 235 + radius


@dataclass(frozen=True)
class Span:
    x: float
    y: float
    z: float
    yaw: float
    pitch: float
    scale: float
    rise: float


def spans(region):
    y, track = survey(region)
    for i, (dx, dz) in enumerate(track[:-1] - track[1:]):
        x, z = (track[i] + track[i+1]) / 2
        run = math.hypot(SPAN, dx)
        yield Span(x, y[i] - SPAN / 2, z, math.degrees(math.atan2(dx, SPAN)),
                   -math.degrees(math.atan2(dz, run)), math.hypot(run, dz) / SPAN, dz)


@dataclass
class Horizon:
    rises: dict = field(default_factory=dict)

    def place(self, model, span, offset):
        y = span.y + offset
        self.rises[y] = span.rise / 2
        # Drawing scales the horizontal projection. Apply pitch to the
        # vertical endpoints separately so that far spans meet exactly.
        return model, span.x, y, span.z, span.yaw, span.scale * math.cos(math.radians(span.pitch))

    def far(self, drawing):
        from .distance import CONCRETE, IRON, TIMBER, WHITE
        rise = self.rises[drawing.y] / drawing.scale

        def face(height, half=122, centre=0):
            return [drawing.point(centre + side * half, end * SPAN / 2, height + end * rise)
                    for side, end in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        drawing.profile(face(-84), face(-30), IRON, TIMBER)
        for rail in (-GAUGE * 35, GAUGE * 35):
            drawing.face(face(0, 5, rail), WHITE)
        drawing.box(0, 0, 72, 46, -3720, -78, CONCRETE)


def trestle(kit):
    """A bolted twin-girder span with timber ties and a solid walkway."""
    b = kit.Build()
    half = SPAN / 140
    b.box('concrete', (-.83, -.53, -54), (.83, .53, -1.25), .07, solid=True)
    b.box('concrete', (-1.85, -.76, -1.78), (1.85, .76, -1.18), .06, solid=True)
    b.box('rust', (-1.72, -half, -.54), (1.72, half, -.38), .015)
    b.solid_box((-1.72, -half, -.55), (1.72, half, -.11))
    for side in (-1, 1):
        x = side * GAUGE / 2
        b.box('steel', (x-.15, -half-.03, -1.21), (x+.15, half+.03, -.46), .008)
        b.box('rust', (x-.24, -half-.03, -1.21), (x+.24, half+.03, -1.11), .012)
        b.box('rust', (x-.072, -half-.03, -.18), (x+.072, half+.03, -.141), .004)
        b.box('steel', (x-.026, -half-.03, -.168), (x+.026, half+.03, -.025), .005)
        b.box('steel', (x-.046, -half-.03, -.048), (x+.046, half+.03, 0), .005)
        b.box('concrete', (side*1.53-.14, -half, -.42), (side*1.53+.14, half, -.085), .018)
    for n in range(23):
        y = -half + (n+.5) * 2 * half / 23
        b.box('planks', (-1.32, y-.115, -.39), (1.32, y+.115, -.18), .009, .65 + .09 * (n % 4))
    return b


def rotate():
    return '\n'.join(f'            rCab.SetNifBlockRotation "{end}{side}{j}" (0 - fSpin) 0 0 0'
                     for end in ('Front', 'Rear') for side in 'LR' for j in range(3))


def locomotive(kit):
    """High-window mail diesel with two trucks and a centre driving position."""
    b = kit.Build(77)
    nodes = {}
    deck = FLOOR / 70
    eye = (FLOOR + 116) / 70
    sill, roof = eye - .61, eye + .54
    b.box('rubber', (-1.39, -13.1, .84), (1.39, 1.75, 1.19), .08)
    b.box('turquoise', (-1.53, -12.92, 1.14), (1.53, 1.65, deck), .105)
    b.box('hull', (-1.51, -12.9, deck-.07), (1.51, 1.63, deck+.045), .032)
    b.box('turquoise', (-1.49, -1.54, deck), (1.49, 1.47, sill), .107)
    b.box('yolk', (-1.502, -1.55, sill-.34), (1.502, 1.49, sill-.22), .036)
    b.box('hull', (-1.52, -1.54, roof), (1.52, 1.41, roof+.238), .10)
    b.box('steel', (-1.58, 1.17, roof-.042), (1.58, 1.89, roof+.064), .025)
    b.box('turquoise', (-1.287, -12.76, deck), (1.287, -1.47, roof+.02), .12)
    for i in range(4):
        y = -3.2 - i*2.61
        b.turned('steel', [(.78, 0), (.756, .132), (.69, .151), (.68, .072), (0, .064)],
                 (0, y, roof), sides=24)
        for j in range(-3, 4):
            length = math.sqrt(.68**2 - (j*.167)**2)
            b.rod('rubber', [(-length, y+j*.167, roof+.11), (length, y+j*.167, roof+.11)], .026, 6)
    for side in (-1, 1):
        for x in (side*.77, side*1.397):
            b.rod('hull', [(x, 1.345, sill-.06), (x, 1.15, roof+.09)], .055, 8)
            b.rod('rubber', [(x, 1.28, sill), (x, 1.105, roof)], .042, 8)
        b.rod('steel', [(side*1.39, -1.3, sill), (side*1.39, -1.36, roof+.048)], .096)
        # Cab steps, grab irons and louvred engine panels.
        for n in range(5):
            b.box('steel', (side*1.524-.105, -.87, .553+.344*n),
                  (side*1.524+.105, -.1, .625+.344*n))
        for y in (-.98, .023):
            b.rod('yolk', [(side*1.47, y, 1.24), (side*1.632, y, 1.37),
                           (side*1.632, y, 3.07), (side*1.47, y, 3.18)], .034)
        for i in range(18):
            y = -12.19 + i*.566
            b.box('steel' if i % 4 == 0 else 'rubber',
                  (side*1.294-.031, y, 2.76), (side*1.294+.031, y+.341, 4.08), .018)
        # Two independent three-axle bogies. The flanges sit inside the rails.
        for tag, y in (('Front', -.965), ('Rear', -10.11)):
            b.box('steel', (side*1.033-.096, y-1.71, .37), (side*1.033+.096, y+1.71, .78), .04)
            for j, offset in enumerate((-1.265, 0, 1.265)):
                wheel = kit.Build()
                wheel.turned('steel', [(0, -.121), (.548, -.121), (.548, -.072), (.512, -.060),
                                        (.512, .083), (.37, .097), (.28, .083), (0, .089)],
                             way=kit.turn('y', side * 90), sides=24)
                wheel.turned('rust', [(0, .081), (.193, .081), (.19, .187), (0, .193)],
                             way=kit.turn('y', side * 90), sides=16)
                name = tag + ('L' if side < 0 else 'R') + str(j)
                nodes[name] = ((side*GAUGE/2, y+offset, .512), wheel)
        b.turned('letters', [(0, 0), (.18, 0), (.169, .104), (0, .108)],
                 (side*.882, 1.464, sill-.478), kit.turn('x', -90), 20)
        b.rod('rubber', [(side*.73, 1.364, sill+.072), (side*.424, 1.339, sill+.148),
                         (side*.07, 1.307, sill+.184)], .019)
    # The speedometer, distance indicator and notched handle use real route state.
    y, z = .893, eye-.435
    b.box('steel', (-1.318, .81, deck+.128), (1.319, 1.418, sill+.051), .065)
    b.box('rubber', (-.532, y, z-.22), (.521, y+.34, z+.165), .062)
    for x, name in ((-.216, 'Speed'), (.154, 'Range')):
        b.turned('steel', [(0, 0), (.145, 0), (.136, .047), (0, .047)],
                 (x, y, z), kit.turn('x', 90), 32)
        b.turned('letters', [(0, .046), (.118, .046), (.118, .053), (0, .053)],
                 (x, y, z), kit.turn('x', 90), 32)
        for n in range(21):
            a = math.radians(n*13 - 130)
            b.rod('rubber', [(x+r*math.sin(a), y-.057, z+r*math.cos(a))
                             for r in (.082 if n % 4 == 0 else .097, .11)], .0038, 5)
        needle = kit.Build()
        needle.rod('red', [(0, 0, -.026), (0, 0, .094)], .007, 6)
        nodes[name] = ((x, y-.062, z), needle)
    handle = kit.Build()
    handle.rod('steel', [(0, 0, 0), (0, 0, .344)], .021)
    handle.rod('red', [(-.074, 0, .342), (.074, 0, .342)], .042)
    nodes['Notch'] = ((.478, .701, sill-.075), handle)
    b.box('rubber', (.358, .422, deck), (.582, .876, sill-.052), .04)
    b.box('leather', (-.33, -.413, deck+.54), (.33, .154, deck+.711), .065)
    b.box('leather', (-.337, -.532, deck+.628), (.337, -.386, eye-.05), .064)
    return b, nodes
