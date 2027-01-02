"""What the bombs did to the country between the two coasts.

Every stretch was hit in its own way, and the land still shows it: bowls with raised rims, glass at the bottom, soot thrown
outward in streaks. All of it keeps off the road, the towns and the yards, and near enough to the road to be seen from it.
"""
import math
import random
from dataclasses import dataclass

import numpy as np

from .landforms import bands, fade


@dataclass(frozen=True)
class Blast:
    """One hit. Lengths in units: 70 are a metre."""
    kind: str
    x: float
    y: float
    wide: float                                 # from the middle to the crest of the rim
    deep: float
    reach: float                                # how far soot and wind went


# For each stretch: (what, how wide, how deep, where along it from -1 to 1, which side of the high road, how far off it).
# A minus side is the far one, away from the other road. The spot is then the best free one nearest to that.
STORY = {
    1: (('dud', 620, 170, .62, -1, 1500), ('hit', 2300, 800, -.35, 1, 3050), ('hit', 1500, 620, .16, -1, 2050)),
    2: tuple(('stick', 480 + 95 * n, 250 + 45 * n, .74 - .08 * n, 1, 1150 + 60 * n) for n in range(7)) + (('hit', 1900, 700, -.55, -1, 2600),),
    3: (('silo', 1700, 680, .30, 1, 2350), ('silo', 1250, 520, .37, 1, 2000), ('silo', 1400, 580, .22, 1, 2050), ('hit', 1800, 680, -.62, -1, 2500), ('hit', 1400, 580, -.12, -1, 1950)),
    4: (('great', 4200, 1350, -.30, 1, 5000), ('hit', 1500, 560, .52, -1, 2100), ('hit', 1300, 540, .16, 1, 1850)),
    5: (('air', 420, 60, .40, 1, 4400), ('hit', 1800, 680, -.62, -1, 2500)),
    6: (('pond', 2500, 880, -.42, 1, 3200), ('pond', 1150, 470, -.33, 1, 1750), ('hit', 1700, 640, .55, -1, 2400), ('hit', 1600, 640, .74, 1, 2250)),
    7: (('sink', 1500, 700, .33, 1, 2100), ('sink', 950, 520, .40, 1, 1450), ('sink', 1900, 820, .24, 1, 2600), ('sink', 1400, 680, -.2, -1, 1950), ('hit', 1800, 700, -.5, -1, 2500)),
    8: (('great', 4300, 1350, .42, 1, 5100), ('hit', 1800, 700, .60, -1, 2500), ('hit', 1500, 580, -.30, 1, 2100), ('hit', 2000, 760, -.62, 1, 2700), ('hit', 1600, 640, .82, 1, 2250)),
}
STRAYS = 5, 9, 7, 8, 7, 9, 5, 12                # small ones that fell short or long, by the last stretch most of all
REACH = dict(dud=1.6, hit=3.4, stick=2.6, stray=2.4, silo=3., great=3.2, air=16., pond=2.6, sink=1.8)
ROOM = 260                                      # between a rim and the nearest road, yard or street


def place(surface, x, y):
    """Finds each hit its spot: as near to where the story wants it as there is room for its whole rim."""
    r = surface.r
    free = np.minimum(np.minimum(surface.onroad, surface.parcel), surface.lots)
    rng = random.Random(r.seed * 29 + 3)
    strays = [('stray', rng.randrange(330, 600), rng.randrange(120, 210), rng.uniform(-.88, .88), rng.choice((-1, 1, 1, 1)), rng.choice((1500, 2300, 3400, 7600, 9000)))
              for _ in range(STRAYS[r.number - 1])]
    out = []
    for kind, wide, deep, along, side, off in (*STORY[r.number], *strays):
        want_y = along * r.fork
        want_x = float(np.interp(want_y, surface.axis, surface.main)) + side * r.side * off
        away = np.hypot(x - want_x, (y - want_y) * .55)
        room = free - 1.12 * wide - ROOM
        for blast in out:
            room = np.minimum(room, np.hypot(x - blast.x, y - blast.y) - blast.wide - wide * .8)
        if r.bridge is not None:
            room = np.minimum(room, np.abs(y - r.bridge) - 3300 - wide)
        room = np.minimum(room, r.mouths - 3000 - wide - np.abs(y))
        away = np.where(room > 0, away, np.inf)
        j, i = np.unravel_index(away.argmin(), away.shape)
        if kind == 'stray' and away[j, i] > 5000:
            continue
        if not np.isfinite(away[j, i]):
            raise ValueError(f'{r.key}: no room for {kind} of {wide}')
        out.append(Blast(kind, float(x[0, i]), float(y[j, 0]), wide, deep, wide * REACH[kind]))
    return tuple(out)


def _round(surface, blast, x, y, much):
    """The part of the land that a hit touches: rows and columns, distance in rims, and the angle. No rim is a true circle."""
    part = np.ix_(np.flatnonzero(np.abs(y[:, 0] - blast.y) < blast.wide * much), np.flatnonzero(np.abs(x[0] - blast.x) < blast.wide * much))
    dx, dy = x[:, part[1][0]] - blast.x, y[part[0][:, 0]] - blast.y
    angle = np.arctan2(dy, dx)
    turn = blast.x % 7 + blast.y % 5
    uneven = 1 + .06 * np.sin(2 * angle + turn) + .045 * np.sin(3 * angle - 2 * turn) + .02 * np.sin(5 * angle + 3 * turn)
    return part, np.hypot(dx, dy) / (blast.wide * uneven), angle


def press(surface, x, y, bed):
    """Presses the hits into the land and returns them.

    Seen from the side a bowl hides behind its own rim. So on the side of the road the rim is blown away and the ground comes down to
    the road, and on the far side it stands up: whoever drives past looks straight in.
    """
    blasts = place(surface, x, y)
    rough = bands(bed.shape, 313 * surface.r.seed + 9)(420)
    for blast in blasts:
        part, off, angle = _round(surface, blast, x, y, 4.2)
        land = bed[part]
        level = float(np.median(land[off < 1.2]))
        row = int(np.argmin(np.abs(surface.axis - blast.y)))
        ways = [(float(east[row]), float(tall[row])) for east, tall in ((surface.main, surface.level), (surface.detour, surface.low))]
        road, tall = min(ways, key=lambda way: abs(way[0] - blast.x))
        toward = np.cos(angle) * (1 if road > blast.x else -1)
        near = fade((toward - .1) / .65) * (blast.kind not in ('air', 'dud', 'stray')) * fade((1500 - abs(level - tall)) / 900)
        # The blast took the hill away first: inside and just round the rim the old ground is gone.
        aim = level + (min(level, tall - 24) - level) * near
        clear = fade((surface.onroad[part] - 300) / 600)                    # nothing of it reaches the bed of a road
        land = land + (aim - land) * fade((1.9 + 1.7 * near - off) / .8) * clear
        bowl = -1.1 * blast.deep * np.clip(1 - off ** 2.2, 0, 1)
        crest = .2 * blast.deep * np.exp(-((off - 1.08) / np.where(off < 1.08, .16, .42)) ** 2) * (1 - .92 * near + 1.9 * fade(-toward / .8) * (blast.kind not in ('air', 'dud', 'pond', 'sink')))
        bed[part] = land + bowl + clear * (crest + 34 * rough[part] * fade((2.4 - off) / 1.2) * (blast.kind != 'air'))
    # No step between two posts of the land may be more than the game can keep.
    for axis in (0, 1):
        for _ in range(24):
            step = np.diff(bed, axis=axis)
            over = np.sign(step) * np.maximum(0, np.abs(step) - 900) / 2
            if not over.any():
                break
            head, tail = ((slice(None, -1), slice(None)), (slice(1, None), slice(None))) if axis == 0 else ((slice(None), slice(None, -1)), (slice(None), slice(1, None)))
            bed[head] += over
            bed[tail] -= over
    return blasts


def ponds(surface):
    """(cell, height of its water) for the bowls that filled up. Water in the game is as wide as its cell, so it stays under all the ground round the bowl."""
    out = {}
    for blast in surface.blast:
        if blast.kind != 'pond':
            continue
        level = surface.ground(blast.x, blast.y) + .5 * blast.deep
        cells = {(math.floor((blast.x + i * blast.wide) / 4096), math.floor((blast.y + j * blast.wide) / 4096)) for i in (-1, 0, 1) for j in (-1, 0, 1)}
        for cell in cells:
            for x in range(cell[0] * 4096, cell[0] * 4096 + 4097, 256):
                for y in range(cell[1] * 4096, cell[1] * 4096 + 4097, 256):
                    if math.hypot(x - blast.x, y - blast.y) > 1.1 * blast.wide:
                        level = min(level, surface.ground(x, y) - 24)
        out |= dict.fromkeys(cells, 8 * math.floor(level / 8) + 1)             # ground goes in steps of 8, and none may lie on the water line itself
    return out


def scorch(surface, x, y, shade):
    """Glass in the bowl, pale dust on the rim, and soot outward in streaks. The road keeps its colour."""
    kept = fade((surface.onroad - 420) / 500)
    for blast in surface.blast:
        part, off, angle = _round(surface, blast, x, y, blast.reach / blast.wide * 1.25)
        turn = blast.x % 7
        streaks = .5 + .5 * np.sin(17 * angle + turn) * np.sin(7 * angle - turn) + .25 * np.sin(41 * angle)
        far = blast.reach / blast.wide
        soot = .42 * fade((far * (.62 + .38 * np.clip(streaks, 0, 1)) - off) / (far * .7))
        inside = .5 * fade((1 - off) / .5)
        rim = .17 * np.exp(-((off - 1.08) / .13) ** 2)
        shade[part] = shade[part] * (1 - np.maximum(soot, inside) * kept[part]) + rim * kept[part]
    surface.grass = surface.grass * (1 - burnt(surface, x, y))
    return shade


def burnt(surface, x, y):
    """Where nothing has grown since, from 0 to 1."""
    out = np.zeros(np.broadcast_shapes(x.shape, y.shape))
    for blast in surface.blast:
        part, off, _ = _round(surface, blast, x, y, blast.reach / blast.wide * 1.1)
        out[part] = np.maximum(out[part], fade((blast.reach / blast.wide * .85 - off) / 1.2))
    return out


def dead(surface, x, y):
    """Whether a plant or a stray thing at this spot would stand in a bowl or in burnt ground."""
    return any(math.hypot(x - b.x, y - b.y) < max(1.25 * b.wide, .62 * b.reach) for b in surface.blast)
