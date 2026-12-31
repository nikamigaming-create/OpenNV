"""Everything the rays have to say about a land, square by square, and where the camera has to stand for its pictures."""
import hashlib
import json
from collections import Counter
from dataclasses import asdict

import numpy as np

import judge
import scene as scenes
from squares import Grid, digest

FROM_AFAR = (90, 900)                           # units: how near and how far the picture of a fault is taken
MOST_ALIKE = 3                                  # pictures of the same fault, at most


def build(land):
    """Which build of the plugin this is."""
    return hashlib.sha256(land.plugin.read_bytes()).hexdigest()[:16]


def survey(land, folder, *, book=None, switches=None, capture=False):
    """Reads the land, sends out all rays and writes ``plan.json``."""
    if book is None:
        book = scenes.Book(land.plugin, land.also)
    scene = scenes.load(book, land.place, folder.parent, land.title, switches=switches)
    low, high = _part(scene, land)
    spots = judge.stand(scene, low[:2], high[:2], land.start)
    if not len(spots.places):
        raise SystemExit('Nobody can stand anywhere: is the place to start from right?')
    scene.lowest = float(spots.places[:, 2].min())
    low, high = _part(scene, land)
    grid = Grid(low, high, land.side)
    bounds = scene.bounds()
    incoming = list(book.ways_in({thing.number for thing in scene.things}))
    faults = _shared(book, scene) + judge.things(scene, low[:2], high[:2]) + judge.walls(scene, spots) + judge.edges(scene, spots) + judge.doors(scene, incoming)
    squares = {}
    for name in grid.names():
        first, last = grid.corners(name)
        eyes = _eyes(spots, grid, name)
        for _, spot, _ in eyes:
            faults += judge.look(scene, spot, (bounds[0][:2], bounds[1][:2]))[0]
        inside = ((spots.places[:, :2] >= first) & (spots.places[:, :2] < last)).all(1)
        floor = float(np.median(spots.places[inside, 2])) if inside.any() else _ground(scene, (first + last) / 2)
        squares[name] = {'low': first.tolist(), 'high': last.tolist(), 'floor': floor, 'digest': digest(scene, first, last), 'reached': round(float(inside.sum()) * judge.FEET ** 2 / float(np.prod(last - first)), 2),
                         'eyes': [{'part': part, 'at': spot.tolist(), 'room': float(room)} for part, spot, room in eyes]}
    worst = _worst(faults)
    for fault in worst:
        fault['square'] = grid.of(fault['where'])
        fault['camera'] = _camera(scene, spots, fault)
    plan = {'title': land.title, 'build': build(land), 'day': land.day, 'outdoors': scene.outdoors, 'top': float(high[2]), 'squares': squares, 'faults': worst, 'things': len(scene.drawn), 'triangles': len(scene.rays.corners)}
    plan['sources'] = dict(Counter(book.winners[thing.number].plugin.name for thing in scene.drawn))
    plan['arrivals'] = [source for source, _ in incoming]
    plan['warnings'] = list(book.warnings)
    if capture:
        record, _ = book.place(land.place)
        owner, number = book.owner(record.number)
        if record.tag != b'CELL' or owner != book.main.name:
            raise ValueError('The room must be defined by the inspected plugin')
        # Loose geometry can change independently of the ESP. An absent local
        # override matters too, since adding one would hide the archived model.
        local = book.main.path.parent
        plan['capture'] = {
            'place': land.place,
            'cell': number,
            'plugin': hashlib.sha256(book.main.raw).hexdigest(),
            'meshes': {path: mark if (local / path).is_file() else None
                       for path, mark in sorted(scene.marks.items())},
        }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'plan.json').write_text(json.dumps(plan, indent=1))
    return plan


def _part(scene, land):
    """The corners of what is to be inspected."""
    low, high = scene.bounds()
    if land.within:
        low[:2], high[:2] = np.maximum(low[:2], land.within[:2]), np.minimum(high[:2], land.within[2:])
    return low, high


def _eyes(spots, grid, name):
    """One place to stand in each part of a square: the one with the most room round it near the middle of the part. The best of all comes first."""
    found = []
    for part, low, high in grid.parts(name):
        inside = np.flatnonzero(((spots.places[:, :2] >= low) & (spots.places[:, :2] < high)).all(1))
        if not len(inside):
            continue
        away = np.linalg.norm(spots.places[inside, :2] - (low + high) / 2, axis=1) / np.linalg.norm(high - low)
        best = inside[np.argmin(away - np.minimum(spots.room[inside], 150) / 150)]
        found.append((part, spots.places[best], spots.room[best]))
    low, high = grid.corners(name)
    middle = (low + high) / 2
    return sorted(found, key=lambda one: np.linalg.norm(one[1][:2] - middle) - min(one[2], 150))


def _ground(scene, at):
    """How high the ground is somewhere nobody can walk."""
    reach, number, _ = scene.rays.cast(np.array([[*at, 1e5]]), judge.DOWN, passed=judge.SOLID)
    return float(1e5 - reach[0]) if number[0] >= 0 else 0.


def _shared(book, scene):
    """Things of this place whose number another record of the plugin has too."""
    twice = book.twice()
    return [judge.Fault(f'Its number belongs to something else too ({" and ".join(twice[thing.number])})', tuple(thing.place), thing.said, 2000) for thing in scene.things if thing.number in twice]


def _worst(faults):
    """The faults, the worst first, and of those that are alike only as many as one needs to see."""
    alike, kept = {}, []
    for fault in sorted(faults, key=lambda one: -one.size):
        key = fault.what, fault.thing
        alike.setdefault(key, [])
        far = all(np.linalg.norm(np.array(fault.where) - old) > 700 for old in alike[key])
        if not far or fault.thing and alike[key] or len(alike[key]) >= 12:
            continue
        alike[key].append(np.array(fault.where))
        said = asdict(fault)
        kept.append({key: np.round(value, 1).tolist() if isinstance(value, tuple) else round(float(value), 1) if key == 'size' else value for key, value in said.items()})
    return kept


def _camera(scene, spots, fault):
    """Where to stand to see a fault: where it was seen from, or the nearest place with nothing in between."""
    where = np.array(fault['where'], float)
    if fault['seen_from']:
        return fault['seen_from']
    away = np.linalg.norm(spots.places - where, axis=1)
    near, far = FROM_AFAR
    order = np.argsort(np.abs(away - 260) + np.where((away < near) | (away > far), 1e5, 0))[:400]
    eyes = spots.places[order] + judge.UP * judge.EYES
    way = where + judge.UP * 6 - eyes
    long = np.linalg.norm(way, axis=1)
    reach, _, _ = scene.rays.cast(eyes, way / long[:, None], long, passed=judge.SOLID | judge.SEE_THROUGH, drawn=True)
    clear = np.flatnonzero(reach > long - 40)
    return spots.places[order[clear[0] if len(clear) else 0]].tolist()
