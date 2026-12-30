"""Everybody of the old games who is described by hand, as the shared cast of OpenNV writes them.

A person is their script, whatever map they are met on. Where several share a script, each has a description of their own,
and the old map's order tells them apart.
"""
import re
from dataclasses import dataclass, field
from functools import lru_cache

from . import core, owned
from .standins import clothes

SMALL = {'A', 'An', 'The', 'One', 'Whoever', 'Somebody', 'Another'}


@dataclass(frozen=True)
class Person:
    campaign: str
    script: str
    who: str
    name: str
    female: bool = False
    age: str = 'adult'
    face: int | None = None                                 # whose head they start from
    years: int | None = None
    features: dict | None = None
    hair: str | None = None
    dye: str | None = None
    eyes: str | None = None
    beard: tuple = ()
    wears: tuple = ()
    height: float = 1.
    voice: dict = field(default_factory=dict)
    own: str = ''                                           # tells apart those who share a script
    map: str | None = None

    @property
    def key(self):
        return self.script + ('.' + self.own if self.own else '')


def title(who, called):
    """What stands over somebody: the name their description begins with, or the one the old game shows."""
    first = re.match(r"[A-Z][\w.'-]*(?: [A-Z0-9][\w.'-]*)*", who)
    words = first.group().split() if first else []
    if not words or words[0] in SMALL:
        return called
    return who.split(',')[0] if words[-1].endswith("'s") else ' '.join(words)


def _person(row):
    campaign, script = row['Campaign'], row['Script']
    return Person(campaign, script, row['Who'], title(row['Who'], owned.called(campaign, script)), row.get('Female', False),
                  row.get('Age', 'adult'), row.get('Face'), row.get('Years'), row.get('Features'), row.get('Hair'),
                  row.get('HairColor'), row.get('Eyes'), tuple(row.get('Beard') or ()), tuple(row.get('Wears') or ()),
                  row.get('Height', 1.), row.get('Voice') or {}, row.get('Id', ''), row.get('Map'))


@lru_cache(None)
def everybody():
    """{(campaign, script): the people of that script}"""
    data = core.read('cast')
    if data['Schema'] != 'opennv-classic-cast/v1':
        raise ValueError('The shared cast is written in a way this builder does not know')
    out = {}
    for row in data['People']:
        person = _person(row)
        out.setdefault((person.campaign, person.script), []).append(person)
    return out


def described(campaign, script, stem, place=0, sharing=1):
    """Who holds a script on a map, or None. ``place`` is their turn among the ``sharing`` people who hold it there."""
    here = [p for p in everybody().get((campaign, script), ()) if p.map in (None, stem)]
    if sharing == 1 and len(here) == 1:
        return here[0]
    return here[place] if len(here) > 1 and place < len(here) else None


def garments(names):
    """What is worn in New Vegas for these clothes, the outfit first.

    Clothes of our own making hang on a garment of the game. Until a world has the model itself, that garment is worn.
    """
    ours = core.read('clothes').get('OwnOutfits', {})
    found = (ours[name].get('Over') if name in ours else name for name in names)
    return list(dict.fromkeys(clothes(name) for name in found if name))
