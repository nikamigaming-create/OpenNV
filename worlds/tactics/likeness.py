"""The shared OpenNV cast and the mission's colours, applied to native NPC head fields."""
from collections import defaultdict
from functools import lru_cache
import json
from types import SimpleNamespace

from .. import home
from ..classic.looks import HEAD, Looks
from ..classic.target import sources
from ..crosscountry.records import P, text, ui

CONFIG = home.ROOT / 'runtime/config/tactics-people-v1.json'
HUMANS = ('Caucasian', 'Hispanic', 'Asian', 'AfricanAmerican')
SHAPE = (b'FGGS', b'FGGA', b'FGTS')
TRAITS = 1
USE_INVENTORY = 0x100


def index(document):
    if document['Schema'] != 'opennv-tactics-people/v1':
        raise ValueError('Unsupported Tactics cast schema')
    found = {}
    for person in document['People']:
        for name in person['Names']:
            key = name.casefold()
            if key in found:
                raise ValueError('Ambiguous actor name ' + name)
            found[key] = person
    return found


def number(name):
    """Stable selection number, as in OpenNV's TacticsLikeness."""
    value = 2166136261
    for c in name.lower():
        value = (value ^ ord(c)) * 16777619 & 0xffffffff
    return value & 0x7fffffff


def dyed(painted, dye):
    return [base * (1 + (dye[i] - 1) * dye[3]) for i, base in enumerate(painted)]


def descents(colours):
    if dye := colours.get('Skin'):
        brightness = sum(dyed((1, 1, 1), dye)) / 3
        if brightness < .55:
            return ('AfricanAmerican',)
        if brightness < .8:
            return ('Hispanic', 'Asian')
    return ('Caucasian', 'Hispanic', 'Asian')


def hair_colour(colours):
    dye = colours.get('Hair')
    if dye:
        return bytes(int(max(0, min(255, x))) for x in dyed((150, 140, 128), dye)).hex()
    return None


class Cast:
    """A face library shared across mission builds. Equipment and AI stay with the mission."""

    def __init__(self):
        self.known = index(json.loads(CONFIG.read_text(encoding='utf8')))
        source = next(sources())

        def names(tag):
            return {text(dict(row)[b'EDID']): i for i, row in source.named(tag) if b'EDID' in dict(row)}

        self.races = {v: k for k, v in names(b'RACE').items()}
        self.hair = names(b'HAIR')
        self.eyes = names(b'EYES')
        self.beards = names(b'HDPT')
        self.worn = names(b'ARMO')
        self.heads = defaultdict(list)
        self.inventory = {}
        for form, row in source.named(b'NPC_'):
            fields = dict(row)
            if not ui(fields[b'ACBS'][22:24]) & USE_INVENTORY:
                self.inventory[form] = self.contents(row)
            if b'TPLT' in fields or not all(k in fields for k in (*SHAPE, b'RNAM', b'HCLR', b'ENAM')):
                continue
            kind = self.races.get(ui(fields[b'RNAM']))
            if kind in HUMANS:
                self.heads[kind, bool(fields[b'ACBS'][0] & 1)].append((form, row))

    @staticmethod
    def contents(row):
        return tuple((k, v) for k, v in row if k in (b'CNTO', b'COED'))

    def head(self, person, used):
        source = person['Is']
        actor = self.known.get((source.get('Name') or '').casefold())
        female = person['Gender'] == 'female'
        colours = source.get('Colours') or {}
        if actor:
            key = actor['Names'][0]
            pick = number(key)
            kinds = (actor['Descent'],)
        else:
            key = source['Id']
            pick = int(key.rsplit('/', 1)[1])
            kinds = descents(colours)
        pool = [item for kind in kinds for item in self.heads[kind, female]]
        if not pool:
            raise ValueError(f'No compatible head for {key}')
        at = pick % len(pool)
        if not actor:
            # Keep the named cast independent of who appeared first.
            for offset in range(len(pool)):
                candidate = (pick + offset) % len(pool)
                form, source_head = pool[candidate]
                if form not in used and any(any(v) for k, v in source_head if k in SHAPE):
                    at = candidate
                    break
            else:
                raise ValueError(f'No distinct sculpted head available for {key}')
        form, row = pool[at]
        used.add(form)
        if not actor:
            # The source actor's dye is independent of outfit selection.
            changed = [(k, v) for k, v in row if k == b'RNAM' or k in HEAD or k in SHAPE]
            if colour := hair_colour(colours):
                changed = [(k, bytes.fromhex(colour) + b'\0' if k == b'HCLR' else v) for k, v in changed]
            return changed, (), None
        star = SimpleNamespace(campaign='fallout-tactics', key=key, script=None, female=female,
                               features=actor.get('Features'), years=actor['Years'], beard=actor.get('Beard', []),
                               hair=actor.get('Hair'), eyes=actor.get('Eyes'), dye=actor.get('HairColor'),
                               height=actor.get('Height', 1.0))
        shaped = list(Looks(star, row, self).fields())
        extra = tuple(self.worn[item] for item in actor.get('Also', []))
        return shaped, extra, star.height

    def apply(self, person, uniform, used):
        head, extra, height = self.head(person, used)
        fields = dict(head)
        body = dict(uniform)
        required = (b'ACBS', b'RNAM', b'DNAM', b'AIDT', *SHAPE)
        if not all(tag in body for tag in required):
            raise ValueError('Incomplete human template ' + person['Is']['Id'])
        if bool(body[b'ACBS'][0] & 1) != (person['Gender'] == 'female'):
            raise ValueError('Incompatible uniform for ' + person['Is']['Id'])
        for tag, value in uniform:
            if tag in HEAD:
                continue
            if tag in SHAPE or tag == b'RNAM':
                value = fields[tag]
            elif tag == b'ACBS':
                # A template's traits override the authored head. Keep stats,
                # inventory, animation, AI and the existing voice type intact.
                flags = ui(value[22:24]) & ~TRAITS
                if extra and flags & USE_INVENTORY:
                    template = self.inventory.get(ui(body[b'TPLT']))
                    if self.contents(uniform) != template:
                        raise ValueError('Unresolved inherited inventory ' + person['Is']['Id'])
                    flags &= ~USE_INVENTORY
                value = value[:22] + P('<H', flags)
            elif tag == b'NAM6' and height is not None:
                value = P('<f', height)
            elif tag == b'AIDT':
                for item in extra:
                    yield b'CNTO', P('<Ii', item, 1)
            yield tag, value
            if tag == b'DNAM':
                yield from ((k, v) for k, v in head if k in HEAD)


@lru_cache(None)
def cast():
    return Cast()
