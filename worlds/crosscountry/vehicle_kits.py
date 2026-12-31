"""Bolt-on choices for the salvage pickup, independent of any driving mod.

Only the builder sees NIFs. A loadout is a tuple of stable part keys. NPC
recipes use the same choices as a player at a bench. No faction check or
campaign edits are needed to fit a salvaged part.
"""
from dataclasses import dataclass, fields
from itertools import product

import numpy as np

from . import pickup
from .salvage import rotation

# Stable order for save data and inventory records. Append, never renumber.
OPTIONS = {
    'bumper': ('stock', 'crossbar', 'roadblock', 'tusks', 'cattle'),
    'rack': ('stock', 'spare', 'bedroll', 'packs', 'sandbags', 'power'),
    'sides': ('stock', 'plates', 'boards', 'stakes', 'bags'),
    'bed': ('service', 'empty', 'recovery', 'reactors', 'medical', 'courier', 'petrol', 'bike', 'ammunition'),
    'tail': ('stock', 'brotherhood', 'republic', 'bull', 'khans', 'medic', 'bones'),
    'wheels': ('road', 'trail'),
}


@dataclass(frozen=True)
class Loadout:
    bumper: str = 'stock'
    rack: str = 'stock'
    sides: str = 'stock'
    bed: str = 'service'
    tail: str = 'stock'
    wheels: str = 'road'

    def __post_init__(self):
        for k, choices in OPTIONS.items():
            if getattr(self, k) not in choices:
                raise ValueError(f'Unknown {k} part {getattr(self, k)}')

    def parts(self):
        return tuple((f.name, getattr(self, f.name)) for f in fields(self))

    def key(self):
        return '.'.join(v for k, v in self.parts())

    @classmethod
    def parse(cls, key):
        parts = key.split('.')
        if len(parts) != len(OPTIONS):
            raise ValueError('Incomplete pickup')
        return cls(*parts)


def combinations():
    for choices in product(*OPTIONS.values()):
        yield Loadout(*choices)


@dataclass(frozen=True)
class Crew:
    name: str
    role: str
    build: Loadout


# Road-side liveries are authored scenarios, never claims of canon ownership.
CREWS = {
    'driver': Crew('Independent', 'Road service', Loadout()),
    'recovery': Crew('Raiders', 'Tow away disabled cars',
                     Loadout('tusks', 'spare', 'stakes', 'recovery', 'bones', 'trail')),
    'roadblock': Crew('Raiders', 'Block a pass and collect tolls',
                      Loadout('roadblock', 'sandbags', 'boards', 'ammunition', 'bones', 'trail')),
    'breaker': Crew('Raiders', 'Strip wrecks for parts',
                    Loadout('cattle', 'power', 'plates', 'bike', 'bones', 'trail')),
    'brotherhood': Crew('Brotherhood of Steel', 'Recover field generators',
                        Loadout('crossbar', 'spare', 'plates', 'reactors', 'brotherhood', 'trail')),
    'ncr': Crew('NCR', 'Resupply an outpost',
                Loadout('crossbar', 'packs', 'bags', 'ammunition', 'republic', 'road')),
    'legion': Crew('Legion', 'Carry tribute to a road camp',
                   Loadout('cattle', 'bedroll', 'stakes', 'courier', 'bull', 'trail')),
    'khans': Crew('Great Khans', 'Carry a scout bike',
                  Loadout('tusks', 'bedroll', 'stock', 'bike', 'khans', 'trail')),
    'followers': Crew('Followers of the Apocalypse', 'Mobile aid station',
                      Loadout('stock', 'packs', 'stock', 'medical', 'medic', 'road')),
    'caravan': Crew('Caravan', 'Move freight',
                    Loadout('stock', 'spare', 'boards', 'courier', 'stock', 'road')),
    'powder': Crew('Powder Gangers', 'Run fuel past the blockade',
                   Loadout('roadblock', 'power', 'plates', 'petrol', 'stock', 'trail')),
    'enclave': Crew('Enclave', 'Retrieve a reactor',
                    Loadout('stock', 'power', 'plates', 'reactors', 'stock', 'road')),
    'scout': Crew('Road scouts', 'Run ahead of the convoy',
                  Loadout('stock', 'stock', 'stock', 'empty', 'stock', 'trail')),
}


# Exact visible stock shapes. Keep original diffuse and normal paths.
DONORS = {
    'tire': ('clutter/junk/tire03.nif', 'Tire03:0'),
    'rim': ('clutter/junk/autowheel01.nif', 'AutoWheel01:7'),
    'bag': ('clutter/sandbag/sandbag_single01.nif', 'LowSandbag_05:0'),
    'grail': ('landscape/roads/guardrailstraight.nif', 'GR_straight:0'),
    'bar': ('clutter/junk/roadblock01.nif', 'RoadBlock01:0'),
    'horn': ('clutter/skeleton/brahminskull.nif', 'BrahminSkull:0'),
    'harpoon': ('clutter/towwinch/towwinch.nif', 'Harpoon02:0'),
    'spool': ('clutter/towwinch/towwinch.nif', 'TowWinch:0'),
    'post': ('clutter/towwinch/towwinch.nif', 'Harpoon:0'),
    'wall': ('architecture/doornoenter/doorbarricade.nif', 'DoorBarricade:0'),
    'door': ('architecture/megaton/metalscrapdoor01.nif', 'MetalScrapDoor01:42'),
    'drum': ('clutter/barrel02.nif', 'Barrel02:0'),
    'can': ('clutter/barrel01.nif', 'Barrel01:0'),
    'generator': ('clutter/electricbox/generator01.nif', 'Object01:0'),
    'reactor': ('clutter/fusiongenerator/fusiongenerator01.nif', 'FusionGenerator01:0'),
    'pack': ('clutter/junk/dufflebag.nif', 'DuffleBag:0'),
    'box': ('clutter/ammo/ammobox01.nif', 'Object01:0', 'Low_AmmoBox01:0'),
    'med': ('clutter/health/firstaidkit01.nif', 'FirstAidKiTLid01:0', 'FirstAidKit01:0'),
    'sleep': ('furniture/nv_bedroll_caesar_rol.nif', 'NV_bedroll_caesar_rol:0'),
    'skull': ('clutter/skeleton/skull.nif', 'Skull01:0'),
    'bike': ('vehicles/motorcycle01.nif', 'Motorbike:21'),
    'brotherhood': ('clutter/hiddenvalley/bosbanner.nif', 'BoSBanner2:0', 'BoSBanner:0'),
    'bull': ('furniture/nv_legionflagstatic.nif', 'NV_LegionFlag:0', 'NV_LegionFlag_Pole:0'),
    'republic': ('clutter/flags/nv_ncr_hangfromtop02.nif', 'NV_LegionFlag_Pole:0', 'NV_LegionFlag:0'),
    'khans': ('clutter/nvgreatkhanflag/nvgreatkhanflag.nif', 'NV_LegionFlag_Pole:0', 'NV_LegionFlag:0'),
}


# Measured bed centre, floor, side rails and roof on Truck07, in its driver's frame.
CENTER = 29.
BED = 53.56
RAIL = 99.8
ROOF = 165.


def fittings(slot, part):
    """Yield rigid mounts with the centre of the footprint as the anchor.

    Offsets use the truck centreline. Heading and tilt are applied before
    finding the bottom of a multi-piece object. The original pivot between
    its components, such as an ammunition box and lid, stays intact.
    """
    if part not in OPTIONS[slot]:
        raise ValueError(f'Unknown {slot} part {part}')
    if part in ('stock', 'empty', 'service') or slot == 'wheels':
        return
    if slot == 'bumper':
        if part == 'crossbar':
            yield 'grail', -2, 217, 18, .78, 90
            yield 'bar', 0, 224, 15, .97, 90
        elif part == 'roadblock':
            yield 'bar', 0, 220, 26, 1.08, 90
        elif part == 'tusks':
            for side in (-1, 1):
                yield 'harpoon', side * 65, 214, 24, .53, -90 + side * 5, 0, 14
        elif part == 'cattle':
            yield 'horn', 0, 215, 45, 1.96, 180, 43
    elif slot == 'rack':
        if part == 'spare':
            yield 'tire', 0, 12, ROOF, 1.03
            yield 'rim', 0, 12, ROOF, .62, 0, 0, -90
        elif part == 'bedroll':
            yield 'sleep', 0, 11, ROOF, 1.0
        elif part == 'packs':
            yield 'pack', 0, 9, ROOF, 1.08, -4
        elif part == 'sandbags':
            for side in (-1, 1):
                yield 'bag', side * 24, 20, 163, 1.01, 90 + side * 7
            yield 'bag', 0, 18, 182, .92, 79
        elif part == 'power':
            yield 'generator', 0, 9, 164, 1, 90
    elif slot == 'sides':
        for side in (-1, 1):
            x = side * 58
            if part == 'plates':
                yield 'door', x, -123, RAIL - 32, .88, 0, 90
                for y in (-177, -71):
                    yield 'post', side * 65, y, RAIL - 10, .69
            elif part == 'boards':
                yield 'wall', side * 60, -124, RAIL - 23, .72
                for y in (-179, -72):
                    yield 'post', side * 65, y, RAIL - 12, 1.21
            elif part == 'stakes':
                for d in (-188, -120, -53):
                    yield 'post', side * 62, d, RAIL - 9, .62, 0, 0, side * 17
            elif part == 'bags':
                for i in range(3):
                    yield 'bag', x, -65 - 54 * i, RAIL - 4, 1., side * 7
    elif slot == 'bed':
        if part == 'recovery':
            yield 'spool', 0, -132, BED, .52, 180
            yield 'pack', 0, -62, BED, .86
        elif part == 'reactors':
            for y in (-80, -158):
                yield 'reactor', 0, y, BED, 1.02
                yield 'box', 40, y, BED, .95
                yield 'box', -40, y, BED, .95
        elif part == 'medical':
            for side in (-1, 1):
                for y in (-69, -120, -171):
                    yield 'box', side * 27, y, BED, 1.1
                    yield 'med', side * 27, y, BED + 33.4, 1.07, 0, 90
        elif part == 'courier':
            for i, y in enumerate((-70, -123, -176)):
                yield 'pack', 0, y, BED, .99, (-1) ** i * 4
            for y in (-88, -155):
                yield 'pack', 0, y, BED + 26, .94, 0
        elif part == 'petrol':
            for side in (-1, 1):
                for i in range(3):
                    yield 'can', side * 26, -69 - 53 * i, BED, .77, 10 * side * i
        elif part == 'bike':
            yield 'bike', 0, -125, BED, .8, 90
            for side in (-1, 1):
                yield 'box', side * 38, -126, BED, .94
        elif part == 'ammunition':
            for k in range(2):
                for x in (-36, -12, 12, 36):
                    for y in (-70, -124, -178):
                        yield 'box', x, y, BED + 29.9 * k, .965
    elif slot == 'tail':
        if part in ('brotherhood', 'bull', 'republic'):
            # The standard is hung along the back edge of the bed.
            scale = dict(brotherhood=.34, bull=.4, republic=.405)[part]
            yield part, 0, -213, 13, scale, 0 if part == 'republic' else 180
        elif part == 'khans':
            yield 'khans', 58, -214, 74, .59, 180
        elif part == 'medic':
            yield 'med', 0, -221, 37, 1.32, 180
        elif part == 'bones':
            for x in (-42, 0, 42):
                yield 'skull', x, -219, 41, 1.52, 0


def install(stock, rig, slot, choice):
    """Each module retains the donor materials. No hidden substitute if one is absent."""
    for key, x, y, z, scale, *angles in fittings(slot, choice):
        path, *names = DONORS[key]
        parts = [stock.shape(path, name) for name in names]
        turn = np.eye(3)
        for axis, angle in zip('zxy', angles):
            turn = rotation(axis, angle) @ turn
        vertices = np.vstack([p.v for p in parts]) @ turn
        low, high = vertices.min(axis=0), vertices.max(axis=0)
        anchor = (low + high) / 2
        anchor[2] = low[2]
        for p in parts:
            rig.add(p, (CENTER + x, y, z + pickup.BODY_LIFT), origin=anchor @ turn.T, turn=turn, scale=scale)
            rig.receipt[-1].update(slot=slot, choice=choice, donor=key)


def assemble(stock, build):
    if not isinstance(build, Loadout):
        raise TypeError('Expected a complete pickup loadout')
    rig = pickup.pickup(stock, sprung=True, loaded=build.bed == 'service', trail_wheels=build.wheels == 'trail')
    for slot, part in build.parts():
        install(stock, rig, slot, part)
    return rig
