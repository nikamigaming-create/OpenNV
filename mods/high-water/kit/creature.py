"""The records of an animal: what it is and where it can be hit."""
from dataclasses import dataclass, field as own

from .records import P, field, record

SWIMS, FLIES, WALKS, NEVER_ASLEEP, NO_BLOOD_SPRAY = 0x10, 0x20, 0x40, 0x200, 0x400000
TORSO, HEAD, LEFT_LEG, RIGHT_LEG = 0, 1, 7, 10
HEALTH_OF = {TORSO: 0x1a, HEAD: 0x19, LEFT_LEG: 0x1d, RIGHT_LEG: 0x1e}      # an animal without legs in its list walks as if both were broken
ALLY = 2                                  # how the members of a group see each other
ORGANIC, MEDIUM = 6, 1                    # what it sounds like when hit, and how loud


@dataclass
class Part:
    title: str
    node: str
    kind: int = TORSO
    harm: float = 1.                      # how much more a hit there does
    chance: int = 75


def body_parts(form, name, model, parts):
    said = field('EDID', name) + field('MODL', model)
    for p in parts:
        value = HEALTH_OF[p.kind]
        numbers = P('<f8B', p.harm, 0, p.kind, p.chance, value, p.chance, 0, 0, 0) + bytes(12) + P('<f12xf', 1., 1.) + bytes(36) + P('<f', 1.)
        said += field('BPTN', p.title) + field('BPNN', p.node) + field('BPNT', p.node) + field('BPNI', p.node) + field('BPND', numbers) + field('NAM1', b'\0') + field('NAM4', p.node) + field('NAM5', b'')
    return record('BPTD', form, said)


@dataclass
class Creature:
    name: str
    title: str
    folder: str                           # under meshes, holds the skeleton, the skins and the movements
    skins: tuple
    parts: int                            # form of its body parts
    ways: int = WALKS
    health: int = 50
    harm: int = 10                        # damage of one bite
    reach: int = 40                       # units from its middle to where a bite lands
    weight: float = 5.
    turning: float = 200.                 # degrees in a second
    size: float = 1.
    aggression: int = 0                   # 0 leaves everybody alone, 1 attacks enemies, 2 everybody of another kind
    confidence: int = 2                   # 0 always runs, 4 never does
    level: int = 1
    speed: int = 100                      # percent
    factions: tuple = ()
    packages: tuple = ()
    style: int = 0                        # how it fights
    sounds: tuple = ()                    # (when, form)
    box: tuple = own(default=((-20, -30, 0), (20, 30, 60)))


def family(form, name):
    """A group whose members leave each other alone and help each other. Animals of no group bite their own brothers."""
    return record('FACT', form, field('EDID', name) + field('XNAM', P('<IiI', form, 100, ALLY)) + field('DATA', bytes(4)) + field('CNAM', P('<f', 1.)))


def creature(form, c):
    said = field('EDID', c.name) + field('OBND', P('<6h', *c.box[0], *c.box[1])) + field('FULL', c.title) + field('MODL', f'{c.folder}\\skeleton.nif')
    said += field('EAMT', P('<H', 0xff)) + field('NIFZ', b''.join(s.encode() + b'\0' for s in c.skins) + b'\0') + field('NIFT', 0)
    said += field('ACBS', P('<IHHHHHHfHH', c.ways | NEVER_ASLEEP | NO_BLOOD_SPRAY, 50, 0, c.level, 0, 0, c.speed, 0., 35, 0))
    said += b''.join(field('SNAM', P('<IB3x', f, 0)) for f in c.factions)
    said += field('AIDT', P('<4B', c.aggression, c.confidence, 50, 50) + P('<II', 0, 0) + bytes((0, 0)) + b'\0\0' + P('<i', 0)) + b''.join(field('PKID', p) for p in c.packages)
    said += field('DATA', P('<4B3h7B', 0, 40, 50, 50, c.health, 0, c.harm, *(5,) * 7))
    said += field('RNAM', bytes((c.reach,)))
    if c.style: said += field('ZNAM', c.style)
    said += field('PNAM', c.parts) + field('TNAM', P('<f', c.turning)) + field('BNAM', P('<f', c.size)) + field('WNAM', P('<f', c.weight)) + field('NAM4', ORGANIC) + field('NAM5', MEDIUM)
    for when, sound in c.sounds: said += field('CSDT', when) + field('CSDI', sound) + field('CSDC', bytes((100,)))
    return record('CREA', form, said)
