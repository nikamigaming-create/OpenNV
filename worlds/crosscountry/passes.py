"""The mountains that the tunnels go into: one range across each end of a stretch.

A tunnel of the game is a wall with an arch and a tube behind it. It needs a hill round and over it. The hill is the land
itself: it comes up beside the wings of the wall and stands behind it higher than it is. ``height`` is for the two ends of a side
street, where the tube has fallen in and the hill closes over it. ``drive_in`` is for the roads, which go on inside: tunnels.py.
"""
import numpy as np

from . import tunnels
from .landforms import bands, fade

ARCH_AT, WINGS_AT = 1120, 420                   # from the mouth back to behind the arch, and to where its wings end nearest to the driver
ARCH, WING = 760, 1240                          # half the width of the arch wall, and of the whole with its wings
OPEN, SHOULDERS = 512, 900                      # half the width of the tube that stays free, and where the hill beside it is whole
TUBE, CLOSED = 1500, 2100                       # the tube ends, and the hill is over the road
TALL = 760                                      # what the hill reaches right behind the wall, which is 715
ARMS = 3000                                     # as far to either side it comes towards the driver; then it draws back
TOPS = 2300, 2500, 2700, 1250, 2200, 1500, 2900, 1700    # above the road, stretch by stretch


def portals(r):
    """The tunnels, side by side where they go into the same range: (every x, y, which way they lead, height of the road, how far the range goes)."""
    for end in (1, -1):
        yield (0, r.lane), end * r.mouths, end, None, 1e9
        if r.number == 1:
            yield (r.end_x,), r.town_y + end * 3150, end, r.town_z, 3600


def height(back, side, top, rough, wide=1e9):
    """The range above the road, ``back`` behind the mouth and ``side`` away from the middle of the nearest road."""
    # It begins behind the wall, whose wings come forward on both sides. Beside them it begins the nearer to the driver the
    # further off the road it is, so that it takes the road in its arms.
    arms = np.maximum(WINGS_AT - .42 * (side - WING), -700) + .3 * np.maximum(0, side - ARMS) + 260 * rough * fade((side - WING) / 900)
    begins = np.where(side < WING, np.interp(side, (ARCH, WING), (ARCH_AT, WINGS_AT)), arms)
    slope = back - begins
    behind = TALL * fade(slope / 260) + .8 * np.maximum(0, slope - 200)
    beside = 1.05 * np.maximum(0, slope) * fade(slope / 300 + .35)
    lift = np.where(side < WING, behind, np.maximum(beside, behind * fade((WING + 640 - side) / 640)))
    lift = np.maximum(0, top * (1 + .3 * rough) * (1 - np.exp(-lift * (1 + .22 * rough) / top)))
    # Over the road the tube stays free, and beyond it the hill closes.
    over = np.maximum(fade((side - OPEN) / (SHOULDERS - OPEN)), fade((back - TUBE) / (CLOSED - TUBE)))
    return lift * over * fade((wide + 2400 - side) / 2400)


# Where one really drives in (tunnels.py), the wall stands further back.
MOUTH, SPREAD = 860, 1290                       # half the width of its arch wall, and of the whole with its wings
WALL_AT, ENDS_AT = 2100, 1450                   # behind the mouth: its wall, and where its wings end nearest to the driver
LEVEL_AT = 900                                  # the ground is as flat as the road from here on to the wall
CROWN, OVER = 752, 800                          # the land right behind the wall and over the tube, which are 771 high


def drive_in(back, side, top, rough):
    """The range over a tunnel that one drives into. Gives how high it is, and how level the ground before the wall has to be."""
    arms = np.maximum(ENDS_AT - .8 * (side - SPREAD), -700) + .3 * np.maximum(0, side - 2 * ARMS) + 260 * rough * fade((side - SPREAD) / 900)
    slope = back - np.where(side < SPREAD, np.interp(side, (MOUTH, SPREAD), (WALL_AT, ENDS_AT)), arms)
    behind = 745 * fade(slope / 260) + .8 * np.maximum(0, slope - 200)
    beside = .8 * np.maximum(0, slope) * fade(slope / 300 + .35)
    lift = np.where(side < SPREAD, behind, np.maximum(beside, 745 * fade(slope / 1100) * fade((SPREAD + 1400 - side) / 1400)))
    lift = np.maximum(0, top * (1 + .3 * rough) * (1 - np.exp(-lift * (1 + .22 * rough) / top)))
    # Over the arch it is no higher than the wall, or one would see its edge. One step behind that it closes over the tube.
    lift = np.minimum(lift, 745 + .9 * np.hypot(np.maximum(0, side - SPREAD), np.maximum(0, back - tunnels.BEGINS)))
    behind = back - tunnels.BEGINS
    # A ridge with a round back that runs out into the hills on both sides, and not a ramp on top of them.
    crest = OVER + (.27 + .24 * rough) * np.maximum(0, behind) - .3 * side * fade((behind - 600) / 3000)
    crest = np.where(behind > 0, np.maximum(crest, OVER), CROWN)
    broad = crest - np.maximum(0, side - tunnels.WIDE) * (.27 + .2 * rough)
    lift = np.where((behind >= 0) & ((side < tunnels.WIDE) | (behind > 0)), np.maximum(lift, broad), lift)
    flat = fade((back - LEVEL_AT) / 300) * (back <= WALL_AT) * fade((SPREAD - side) / (SPREAD - MOUTH))
    return lift, flat


def held(r, x, y):
    """Round a tunnel the slopes stay as they are. What slides down there ends up in the arch."""
    back, side = np.abs(y) - r.mouths, np.minimum(np.abs(x), np.abs(x - r.lane))
    return (back > 600) & (side < 2048 + 900)


def rise(surface, x, y, bed):
    """Puts the mountains on the land."""
    r = surface.r
    cloud = bands(bed.shape, 911 * r.seed + 5)
    rough = np.clip(1.1 * cloud(5200, 4300) + .35 * cloud(2100) + .08 * cloud(800), -.9, .9)
    for places, y0, end, level, wide in portals(r):
        back = end * (y[:, 0] - y0)
        rows = np.flatnonzero((back > -1100) & (back < (np.inf if wide > 1e6 else 5200)))
        side = np.min([np.abs(x - x0) for x0 in places], 0)
        level = surface.route(y0 - end * 64)[1] if level is None else level
        if wide < 1e6:
            lift = height(back[rows][:, None], side, TOPS[r.number - 1], rough[rows], wide) * fade((5200 - back[rows][:, None]) / 2200)
        else:
            lift, flat = drive_in(back[rows][:, None], side, TOPS[r.number - 1], rough[rows])
            bed[rows] += flat * (level - 16 - bed[rows])
        # The game keeps a step of at most 1016 between two points of the land.
        for _ in range(3):
            for here, there in ((np.s_[1:], np.s_[:-1]), (np.s_[:-1], np.s_[1:]), (np.s_[:, 1:], np.s_[:, :-1]), (np.s_[:, :-1], np.s_[:, 1:])):
                lift[here] = np.minimum(lift[here], lift[there] + 860)
        bed[rows] = np.where(lift > 1, np.maximum(bed[rows], level - 16 + lift), bed[rows])
