"""What hangs in the air: things with nothing under them and nothing beside them that holds them.

    python afloat.py <plugin> <place> <folder> --game <folder>
"""
import argparse
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

import judge
import lidar
import scene as scenes
from rays import SOLID, WATER

GAP = 34                                        # units of air that somebody sees
HELD = re.compile(r'smoke|fire|fx|light|lamp|wire|string|cloud|dust|glow|bird|marker|effect|cable|decal|birds|flag|sign', re.I)
FEET = 24                                       # the lowest points of a thing that are tried


def afloat(scene):
    """[(gap, thing)] for things none of whose lowest points stands on anything."""
    rays = scene.rays
    corners = {}
    for number, thing in enumerate(scene.things):
        if thing.off or not thing.model or HELD.search(thing.model + thing.name) or thing.low is None:
            continue
        corners[number] = thing
    owner = np.asarray(rays.things)
    drawn = np.asarray(rays.kinds) & (SOLID | WATER) == 0
    order = np.argsort(owner, kind='stable')
    order = order[drawn[order]]
    begin = np.searchsorted(owner[order], np.arange(len(scene.things)))
    end = np.searchsorted(owner[order], np.arange(len(scene.things)), side='right')
    starts, whose = [], []
    for number in corners:
        mine = order[begin[number]:end[number]]
        if not len(mine):
            continue
        points = np.asarray(rays.corners)[mine].reshape(-1, 3)
        low = points[np.argsort(points[:, 2])[:max(FEET, len(points) // 12)]]
        starts.append(low[np.linspace(0, len(low) - 1, FEET).astype(int)])
        whose.append(number)
    if not starts:
        return []
    starts, whose = np.concatenate(starts), np.repeat(whose, FEET)
    # From a little above the point, so that what it stands in counts.
    far, number, _ = rays.cast(starts + (0, 0, 30.), judge.DOWN, 6000, without=whose, passed=WATER)
    gap = np.where(number >= 0, far - 30, np.inf)
    gap[lidar.ground(rays, starts[:, :2]) >= starts[:, 2]] = 0      # it stands in the ground
    gap = gap.reshape(-1, FEET).min(1)
    return sorted(((float(g), scene.things[n]) for g, n in zip(gap, whose[::FEET]) if GAP < g < np.inf), key=lambda row: -row[0])


def on_a_corner(scene, large=420, air=95):
    """[(gap, thing)] for large things that touch the ground with one corner only, so that one sees the sky below them."""
    rays, starts, whose = scene.rays, [], []
    owner = np.asarray(rays.things)
    drawn = np.asarray(rays.kinds) & (SOLID | WATER) == 0
    order = np.argsort(owner, kind='stable')
    order = order[drawn[order]]
    begin = np.searchsorted(owner[order], np.arange(len(scene.things)))
    end = np.searchsorted(owner[order], np.arange(len(scene.things)), side='right')
    for number, thing in enumerate(scene.things):
        if thing.off or not thing.model or thing.low is None or HELD.search(thing.model + thing.name) or begin[number] == end[number]:
            continue
        if max(np.asarray(thing.high)[:2] - np.asarray(thing.low)[:2]) < large:
            continue
        points = np.asarray(rays.corners)[order[begin[number]:end[number]]].reshape(-1, 3)
        middle = points[:, :2].mean(0)
        quarter = (points[:, 0] > middle[0]) * 2 + (points[:, 1] > middle[1])
        for n in range(4):
            part = points[quarter == n]
            starts.append(part[part[:, 2].argmin()] if len(part) else (*middle, 1e6))
        whose.append(number)
    if not starts:
        return []
    starts = np.array(starts, float)
    far, number, _ = rays.cast(starts + (0, 0, 30.), judge.DOWN, 6000, without=np.repeat(whose, 4), passed=WATER)
    gap = np.where(number >= 0, far - 30, np.inf)
    gap[lidar.ground(rays, starts[:, :2]) >= starts[:, 2]] = 0
    second = np.sort(gap.reshape(-1, 4), 1)[:, 1]
    return sorted(((float(g), scene.things[n]) for g, n in zip(second, whose) if air < g < np.inf), key=lambda row: -row[0])


def touching(found, scene):
    """Without those that lean on, hang from or stand in something else: parts of one wreck, a lamp on a wall."""
    low = np.array([thing.low if thing.low is not None else (np.inf,) * 3 for thing in scene.things], float)
    high = np.array([thing.high if thing.high is not None else (-np.inf,) * 3 for thing in scene.things], float)
    out = []
    for gap, thing in found:
        meet = ((low <= np.asarray(thing.high) + 4) & (high >= np.asarray(thing.low) - 4)).all(1)
        if meet.sum() <= 1:
            out.append((gap, thing))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plugin', type=Path)
    parser.add_argument('place')
    parser.add_argument('folder', type=Path)
    parser.add_argument('--game', action='append', default=[], type=Path)
    parser.add_argument('--all', action='store_true', help='also those that may lean on something')
    args = parser.parse_args()
    scene = scenes.load(scenes.Book(args.plugin, (), games=args.game), args.place, args.folder)
    found = afloat(scene)
    alone = touching(found, scene)
    tell(f'{args.place}: {len(alone)} things hang in the air ({len(found)} with what they may lean on)', found if args.all else alone)
    corner = on_a_corner(scene)
    tell(f'{args.place}: {len(corner)} large things stand on one corner', corner)


def tell(title, found):
    models = defaultdict(list)
    for gap, thing in found:
        models[thing.model].append((gap, thing))
    print(title)
    for model, rows in sorted(models.items(), key=lambda row: -len(row[1]))[:25]:
        gap, thing = rows[0]
        print(f'  {len(rows):3} x {model:66} up to {gap:5.0f} at {np.round(thing.place).astype(int).tolist()}')


if __name__ == '__main__':
    main()
