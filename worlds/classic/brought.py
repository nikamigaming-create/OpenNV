"""The people whom the old scripts bring into the world while the game runs: an assassin, a rescued man, a pack of dogs.

In New Vegas each of them stands ready on the floor where they will be needed, hidden, until the script calls them.
"""
import struct
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from . import owned
from .events import MADE, MAP, deeds, places
from .source import EXPORT

SOMEBODY = 1                                            # the old kind of number for people and creatures
PLACING = {'move_to', 'attempt_placement'}
FIRST = 90000                                           # their numbers on the old map, which had none for them


@dataclass(frozen=True)
class Newcomer:
    """Somebody a script brings: which script, the old number of their kind, the script they get, and where they come up."""
    maker: str
    kind: int
    script: str | None
    tile: int
    level: int

    @property
    def key(self):
        return self.maker, self.kind, self.script


def is_somebody(e):
    return isinstance(e, tuple) and bool(e) and e[0] == 'create_object' and isinstance(e[1], int) and e[1] >> 24 == SOMEBODY


def script_of(campaign, number):
    """The script that somebody new gets, or nothing."""
    known = owned.programs(campaign)
    return known[number - 1] if isinstance(number, int) and 0 < number <= len(known) else None


def key_of(campaign, maker, e):
    """By what ``Stage`` finds somebody new again."""
    return maker, e[1], script_of(campaign, e[4])


@lru_cache(None)
def newcomers(campaign, stem):
    """Everybody whom the scripts of one map bring. The same call in two places is the same person."""
    found = {}
    for maker, floors in places(campaign).items():
        kinds = {kind for where, kind in floors if where == stem}
        if not kinds or kinds == {MADE}:
            continue
        rows = list(deeds(campaign, maker))
        for made in dict.fromkeys(e for deed in rows for e in (deed.what, *deed.what) if is_somebody(e)):
            one = Newcomer(maker, made[1], script_of(campaign, made[4]), *landing(rows, made))
            found.setdefault(one.key, one)
    return tuple(found.values())


def landing(rows, made):
    """The tile and the level on which somebody new comes up, as far as the script says so beforehand."""
    names = {made} | {(deed.what[0][len('set_'):], deed.what[1]) for deed in rows if deed.what[0].startswith('set_') and deed.what[2:] == (made,)}
    spots = [deed.what[2:4] for deed in rows if deed.what[0] in PLACING and deed.what[1] in names] + [made[2:4]]
    number = lambda n: n if isinstance(n, int) and n > 0 else 0
    return max((number(tile) for tile, *_ in spots), default=0), max((number(level) for _, level, *_ in spots), default=0)


@lru_cache(None)
def picture(campaign, kind):
    """What somebody of an old kind looks like."""
    name = lambda file, n: owned.read(campaign, file).decode('cp1252').splitlines()[n].split(',')[0].split(';')[0].strip()
    look = struct.unpack_from('>I', owned.read(campaign, 'proto\\critters\\' + name('proto\\critters\\critters.lst', (kind & 0xffffff) - 1)), 8)[0]
    named = name('art\\critters\\critters.lst', look & 0xfff)
    return f'art/critters/{named}aa.frm'


def ready(campaign, x, place, but=()):
    """Those who wait on one floor, as the objects of its map are written, with the script of each: [(object, newcomer)].
    ``place``: the middle of a tile. ``but``: scripts that bring nobody, because their part is written anew."""
    stem, level = x.name.rsplit('-', 1)
    levels = {int(file.stem.rsplit('-', 1)[1]) for file in (EXPORT/campaign/'maps').glob(f'{stem}-?.json')}
    here = [one for one in newcomers(campaign, stem) if one.maker not in but and (one.level if one.level in levels else min(levels)) == int(level)]
    open_ = np.array(sorted(x.walkable))
    out = []
    for n, one in enumerate(here):
        wanted = one.tile or x.entering[0]
        spots = np.array([place(tile) for tile in open_])
        tile = int(open_[np.argmin(((spots - place(wanted)) ** 2).sum(1))])
        out.append((dict(type=1, pid=one.kind, art=picture(campaign, one.kind), script=('new', n), serial=FIRST + n, tile=tile, at=place(tile).tolist(), rotation=0, values=None, inventory=[]), one))
    return out
