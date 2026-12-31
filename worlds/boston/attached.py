"""Which scripts hang on a record of Fallout 4, and what each of their properties was set to (the field VMAD)."""
import struct
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Thing:
    """A record that a property names, or the place that a quest keeps for one (``alias`` from 0 on)."""
    form: int
    alias: int = -1


@dataclass
class Script:
    name: str
    values: dict = field(default_factory=dict)


@dataclass
class Attached:
    scripts: list
    fragments: dict = field(default_factory=dict)   # a quest's: (stage, number of its log entry): name of the function
    script: Script | None = None                     # the one that holds the fragments
    aliases: dict = field(default_factory=dict)      # number of the alias: scripts


class Reader:
    def __init__(self, raw):
        self.raw, self.at = raw, 0

    def take(self, form):
        values = struct.unpack_from('<' + form, self.raw, self.at)
        self.at += struct.calcsize('<' + form)
        return values if len(values) > 1 else values[0]

    def text(self):
        size = self.take('H')
        self.at += size
        return self.raw[self.at - size:self.at].decode('cp1252')

    def value(self, kind):
        if kind == 0:
            return None
        if kind == 1:
            _, alias, form = self.take('HhI')
            return Thing(form, alias)
        if kind == 2:
            return self.text()
        if kind in (3, 4):
            return self.take('i' if kind == 3 else 'f')
        if kind == 5:
            return bool(self.take('B'))
        if kind in (6, 7):
            return self.values(self.take('I'))
        if 11 <= kind <= 17:
            return [self.value(kind - 10) for _ in range(self.take('I'))]
        raise ValueError(f'Unknown kind of property {kind}')

    def values(self, count):
        found = {}
        for _ in range(count):
            name, kind, _ = self.text(), *self.take('BB')
            found[name.lower()] = self.value(kind)
        return found

    def script(self):
        name = self.text()
        if not name:
            return Script('')
        self.take('B')
        return Script(name, self.values(self.take('H')))

    def scripts(self):
        version, form = self.take('hh')
        if version not in (4, 5, 6) or form != 2:
            raise ValueError(f'Scripts of version {version} {form}')
        return [self.script() for _ in range(self.take('H'))]


def read(raw, quest=False):
    r = Reader(raw)
    made = Attached(r.scripts())
    if quest and r.at < len(raw):
        r.take('b')
        count = r.take('H')
        made.script = r.script()
        for _ in range(count):
            stage, _, entry, _ = r.take('HhiB')
            r.text()
            made.fragments[stage, entry] = r.text()
        for _ in range(r.take('H')):
            _, alias, _ = r.take('HhI')
            made.aliases[alias] = r.scripts()
        if r.at != len(raw):
            raise ValueError(f'{len(raw) - r.at} bytes left over')
    return made
