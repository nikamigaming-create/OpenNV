"""The small parts behind the first hour of the old worlds: python worlds/tests/check-first-walks.py

Animals stand on New Vegas's own creatures, bodies lie still, everybody in a room has their town's words, and the ghouls
who only listen after their first run are heard. Reads the player's own games and exports; it needs no finished build.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.classic import people, waysides
from worlds.classic.lamps import APART, Lamps
from worlds.classic.source import Export, Land
from worlds.classic.speech import Speech
from worlds.classic.target import OWN
from worlds.classic.towns import Towns
from worlds.crosscountry import records as R

KEYS = {'fallout-1': 'FCF1', 'fallout-2': 'FCF2'}


def settled(campaign, *maps):
    """The people of some maps, and what they can say, by script."""
    folk = people.Folk(campaign, KEYS[campaign], OWN)
    talk = Speech(campaign, KEYS[campaign], OWN, folk.items, folk.things)
    town = Towns(talk)
    for name in maps:
        town.map = name.rsplit('-', 1)[0]
        folk.settle(Export(campaign, name), (0, 0, 0), np.zeros(3), town)
    return folk, {script: talk.talk(script, where) for where, scripts in town.maps.items() for script in scripts}


def made(raw):
    """The fields of every record in a run of them."""
    return [dict(R.fields(R.body(raw, flags, at, size))) for _, _, flags, _, at, _, size in rows(raw)]


def rows(raw):
    at = 0
    while at < len(raw):
        size, flags, form = (int.from_bytes(raw[at + n:at + n + 4], 'little') for n in (4, 8, 12))
        yield raw[at:at + 4], form, flags, None, at + 24, None, size
        at += 24 + size


def animals():
    folk, _ = settled('fallout-2', 'arcaves-0', 'klaratcv-1')
    names = {R.text(one[b'FULL']): one for one in made(bytes(folk.beasts))}
    assert folk.count['people'] == 0, folk.count
    assert {'Radscorpion', 'Giant Ant', 'Rat', 'Mole Rat'} <= set(names), names.keys()
    for name in ('Radscorpion', 'Giant Ant', 'Rat'):
        assert names[name][b'AIDT'][0] >= 1, (name, 'stands there and does nothing')
    assert len(folk.loose) == folk.count['creatures'], 'nobody is left out'


def bodies():
    folk, _ = settled('fallout-2', 'depolv1-0')
    health = [int.from_bytes(one[b'DATA'][:4], 'little', signed=True) for one in made(bytes(folk.npcs))]
    assert health == [0] * 17, health


def words():
    _, said = settled('fallout-1', 'vault13-2', 'hotel-1')
    assert said['over'] > 20 and said['genghoul'] and said['hotghoul'], said
    _, said = settled('fallout-2', 'arcaves-2')
    assert said['actemvil'] > 20, said


def glow():
    """Clumps of light along a wall stand far enough apart, and none is left out."""
    wall = [np.array([x, 0., 0.]) for x in range(60)]
    lights = [at for form, at in Lamps(1).grow(wall, lambda spot: spot) if form == 1]
    assert len(lights) == 6 and np.diff([at[0] for at in lights]).min() >= APART, lights


def roads():
    """Every stop stands once, in order, and before the road's end."""
    for campaign, walks in waysides.WALKS.items():
        land = Land(campaign)
        for ends, stops in walks:
            far = [metres for metres, _, _ in stops]
            assert far == sorted(far) and far[-1] * 70 < waysides.length(waysides.road_between(land, *ends)), ends
    stops = [stop for walks in waysides.WALKS.values() for _, row in walks for _, _, stop in row]
    assert len(set(stops)) == len(stops)


if __name__ == '__main__':
    for check in (animals, bodies, words, glow, roads):
        check()
        print('ok', check.__name__)
