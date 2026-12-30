"""How a described person looks, as the fields of a record of this game."""
from functools import cached_property

import numpy as np

from ..crosscountry.records import P, text, u, ui
from .features import Face, invented, moved
from .likeness import fitted, population
from .portraits import MARKS

HEAD = {b'PNAM', b'HNAM', b'LNAM', b'ENAM', b'HCLR'}         # what stands on a head, in the game's order


class Looks:
    """A person with the head of ``donor``, moved until it is theirs, and with their own hair, beard and eyes."""

    def __init__(self, person, donor, folk):
        self.person, self.row, self.folk = person, donor, folk
        self.given = dict(donor)
        self.race = folk.races[ui(self.given[b'RNAM'][:4])]
        self.sex = 'f' if ui(self.given[b'ACBS'][:4]) & 1 else 'm'
        if (self.sex == 'f') != person.female:
            raise ValueError(f'The face of {person.key} is of the other sex')

    @property
    def kind(self):
        return 'ghoul' if 'Ghoul' in self.race else 'child' if self.race.endswith('Child') else 'any'

    @cached_property
    def face(self):
        """Their head as it differs from the plain one of their race."""
        plain = Face(*self._numbers(population()[0][ui(self.given[b'RNAM'][:4])][self.sex]))
        words = self.person.features
        if words is None:
            words = invented(f'{self.person.campaign}/{self.person.key}', self.kind == 'ghoul')
        own = moved(plain + Face(*self._numbers(self.given)), words, self.person.years) - plain
        if self.person.script not in MARKS:
            return own
        portrait = fitted(self.person.script, self.race)
        return Face(np.array(portrait['Even']), np.array(portrait['Uneven']), own.skin)

    @staticmethod
    def _numbers(fields):
        return [np.frombuffer(fields[k], '<f4').astype(float) if isinstance(fields[k], bytes) else fields[k]
                for k in (b'FGGS', b'FGGA', b'FGTS')]

    def fields(self):
        """The donor's record with everything on and of the head exchanged."""
        shape = {b'FGGS': self.face.even, b'FGGA': self.face.uneven, b'FGTS': self.face.skin}
        for k, v in self.row:
            if k in HEAD:
                continue
            if k in shape:
                v = shape[k].astype('<f4').tobytes()
            if k == b'NAM6':
                v = P('<f', self.person.height)
            yield k, v
            if k == b'DNAM':
                yield from self._head()

    def _head(self):
        person, folk = self.person, self.folk
        beards = {form for name, form in folk.beards.items() if 'Beard' in name}
        for k, v in self.row:                               # brows belong to the face, a beard to the person
            if k == b'PNAM' and ui(v[:4]) not in beards:
                yield k, v
        for name in person.beard:
            yield b'PNAM', u(folk.beards[name])
        if person.hair:
            yield b'HNAM', u(folk.hair[person.hair])
        if b'LNAM' in self.given:
            yield b'LNAM', self.given[b'LNAM']
        eyes = u(folk.eyes[person.eyes]) if person.eyes else self.given.get(b'ENAM')
        if eyes:
            yield b'ENAM', eyes
        yield b'HCLR', bytes.fromhex(person.dye) + b'\0' if person.dye else self.given[b'HCLR']
