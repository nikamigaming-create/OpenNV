"""The tunnels at the ends of a stretch, which one really drives into.

The land of the engine is one cloth without holes. The game can hide a quarter of a square, but what is hidden still stops people
and cars. So the land has a trench here, as deep as the road, the tube stands in it, and the mountain over it is a lid
(``lids.py``). Everything in the tube is the game's own railway tunnel. It gets darker the further in it is, because the engine
knows no shade: the player's PC makes a darkened copy of each piece for its place, and the road goes on into the black until the
land changes.
"""
import math

import numpy as np

from .landforms import fade
from .records import SELF

SCALE = 1.4
PORTAL, TUBE, ROAD = 0x55c1d, 0xe2b6d, 0x1dd45
ENTRY = 2060                                    # from the mouth back to the middle of the arch piece
BEGINS = 2048                                   # behind the mouth, where the trench and its lid begin
DEEP = 7100                                     # and how far one can go in
PITCH = 331 * SCALE                             # from one ring of the tube to the next
RINGS = 11
TILE = 1024
SIDE = 560                                      # how far beside the middle of the road more of it lies, under the kerbs
LAMPS, LIGHT = (0x401ca,), 0x45246
CLOSED = 0x11987b
FIRST = SELF + 0x11b0                           # the numbers of the darkened copies
CELL = 4096


def shade(back):
    """How much daylight is left so far behind the mouth."""
    return max(.02, 1 - max(0., back - 2250) / 3000) ** 1.7 if back > 2250 else 1.


STEPS = 0, 960, 1900, 2840                      # no step between two points of the land may be higher than 1016
TRENCH = 768                                    # half the width of its floor; the tube is 717 wide
WIDE = TRENCH + 128 * len(STEPS)                # from here on the land is the mountain itself
ENDS = 7168 + 128 * len(STEPS)


def beside(r, x, y):
    """How far behind the mouth and how far beside the middle of the nearer tunnel a spot is."""
    return np.abs(y) - r.mouths, np.minimum(np.abs(x), np.abs(x - r.lane))


def overhead(r, y):
    """Fade out the road's effect on the hillside by the start of the lid."""
    return fade((np.abs(y) - r.mouths - BEGINS + 400) / 400)


def gone(r, x, y):
    """Whether a spot has the trench instead of the mountain."""
    back, side = beside(r, x, y)
    return (BEGINS <= back) & (back < ENDS) & (side < WIDE)


def trench(r, x, y, heights, floor):
    """The land with the trenches in it. ``floor``: how high the ground under the road is, for each row. All in the steps of 8 units that the game keeps."""
    back, side = beside(r, x, y)
    side = np.where(back < BEGINS + 128, side - 128, side)      # at the arch its wall begins behind the corners of the wings
    out = np.maximum(np.maximum(side - TRENCH, back - (ENDS - 128 * len(STEPS))), 0) / 128
    ring = np.ceil(out).astype(int)
    lowest = np.append(STEPS, 1 << 15)[np.minimum(ring, len(STEPS))] / 8 + floor
    return np.where(back >= BEGINS, np.minimum(heights, lowest), heights)


def floor(surface, x, y):
    """Bare mud in the trenches, as dark as the tube round it. ``mountain_*`` keeps what the lid over them looks like."""
    from .countries import DARK_MUD, TWIN
    back, _ = beside(surface.r, x, y)
    here = np.broadcast_to(gone(surface.r, x, y), surface.color.shape[:2])
    light = np.broadcast_to(np.vectorize(shade)(back), here.shape)
    shares = surface.country.shares
    surface.mountain_color, surface.mountain_shares = surface.color.copy(), {soil: share.copy() for soil, share in shares.items()}
    surface.color[here] = (surface.color[here] * light[here][:, None]).astype(surface.color.dtype)
    mud = shares.setdefault(TWIN[DARK_MUD], np.zeros_like(next(iter(shares.values()))))
    for share in shares.values():
        share[here] = 0
    mud[here] = 1


def parts():
    """(model, its copy, behind the mouth, to the right, up, turn, scale, how its own x lies to the depth) for one tunnel."""
    yield PORTAL, 0, ENTRY, 0, -20, 90, SCALE
    for n in range(RINGS):
        yield TUBE, 1 + n, ENTRY + 384 * SCALE - 20 + n * PITCH, 0, -20, 90, SCALE
    for n in range(5):
        yield ROAD, 12 + n, 2560 + TILE * (n + .5), 0, 0, 90, 1
        for side in (-SIDE, SIDE) if n else (-SIDE, 0, SIDE):                   # more of it, or bright ground shows under the kerbs
            yield ROAD, 17 + n, BEGINS + TILE * (n + .5), side, -6, 90, 1
    yield CLOSED, 22, DEEP + 250, 0, 150, 40, 3.4


COPIES = {}
for base, copy, back, _, _, turn, scale in parts():
    COPIES[copy] = base, back, turn, scale


def definitions():
    from .lining import bounds
    from .records import P, rec, sub
    return b''.join(rec('STAT', FIRST + copy, sub('EDID', f'FCWTube{copy:02}') + sub('OBND', P('<6h', *bounds(base))) + sub('MODL', path(copy)))
                    for copy, (base, *_) in COPIES.items())


def path(copy):
    from .lining import FOLDER
    return f'{FOLDER}tube{copy:02}.nif'


def write(data):
    """The darkened copies. What is as bright as outside at its front fades within the piece."""
    from pathlib import Path
    from ..inspector_files import read
    from .lining import darkened
    from .strewn import models, turned
    for copy, (base, back, turn, scale) in COPIES.items():
        turning = turned(turn, 0, 0)            # a tunnel that one drives into to the south: its depth grows with -y of the frame
        raw = read('meshes\\' + models()[base])
        file = Path(data) / 'meshes' / path(copy).replace('\\', '/')
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(darkened(raw, lambda points: [shade(back - scale * ahead) for ahead in (points @ turning)[:, 1]]))


def build(scene):
    """Both roads at both ends."""
    r, t = scene.r, scene.terrain
    for end in (1, -1):
        heading = 180 if end == 1 else 0
        for low in (False, True):
            x0, y0 = (r.lane if low else 0), end * r.mouths
            z = t.route(end * (r.mouths - 64), low)[1]
            at = lambda back, right: (x0 - end * right, y0 + end * back)
            for base, copy, back, right, lift, turn, scale in parts():
                x, y = at(back, right)
                scene.stat(FIRST + copy, x, y, z + lift, (heading + turn) % 360, scale=scale, inside=True)
            if low:                                 # the back road is dirt up to here
                x, y = at(2048, 0)
                scene.stat(ROAD, x, y, z - 2, 90, inside=True)
            for n in range(5):
                x, y = at(2760 + 800 * n, (-1, 1)[n % 2] * 560)
                scene.stat(LAMPS[0], x, y, z + 330, (heading + (90 if n % 2 else 270)) % 360, scale=1.6, inside=True)
                if n < 3:
                    x, y = at(2760 + 1600 * n, 0)
                    scene.stat(LIGHT, x, y, z + 360, inside=True)
