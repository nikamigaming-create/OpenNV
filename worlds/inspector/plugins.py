"""Resolve a mod and its optional patches in load order for the inspector.

The top byte of a form number indexes the file's own master list. Only after
translation to a shared numbering can we replace records or follow doors.
"""
import struct
from collections import defaultdict
from dataclasses import dataclass

from files import DATA, Files, Plugin
import plugin_records

DELETED = 0x20
REFERENCES = (b'REFR', b'ACHR', b'ACRE')


@dataclass
class Record:
    plugin: Plugin
    tag: bytes
    number: int
    flags: int
    at: int
    size: int
    parents: tuple

    def fields(self):
        return self.plugin.fields(self.flags, self.at, self.size)


class Book:
    """Resolve mod records in order, looking up base game records on demand."""

    def __init__(self, plugin, folders=(), data=DATA, *, masters=(), overlays=(), games=()):
        """``games``: folders with other games' own files, which are looked up like this game's and not inspected."""
        paths = [*masters, plugin, *overlays]
        explicit = {path.name.casefold(): path for path in paths}
        if len(explicit) != len(paths):
            raise ValueError('The same plugin name was supplied more than once')
        roots = [path.parent for path in reversed(paths)]
        self.files = Files(dict.fromkeys([*roots, *folders, *games]), data)
        self.known = {}
        self.slots = {}
        self.indices = {}
        self.active = []
        self.warnings = {}
        visiting = set()

        def read(path):
            key = path.name.casefold()
            if key in visiting:
                raise ValueError(f'Cyclic dependency involving {path.name}')
            if key in self.slots:
                return self.slots[key]
            visiting.add(key)
            current = Plugin(path)
            indices = []
            for name in current.masters:
                master = explicit.get(name.casefold())
                if master is None:
                    master = next((root / name for root in (*self.files.folders, data)
                                   if (root / name).is_file()), None)
                if master is None:
                    raise FileNotFoundError(f'Missing master {name} for {path.name}')
                indices.append(read(master))
            visiting.remove(key)
            slot = len(self.known)
            self.slots[key] = slot
            self.known[current.name] = current
            self.indices[current.name] = [*indices, slot]
            if key in explicit or path.parent not in (data, *games):
                self.active.append(current)
            return slot

        for path in paths:
            read(path)
        ordered = [p.name for p in self.active if p.name.casefold() in explicit]
        if ordered != [p.name for p in paths]:
            raise ValueError(f'Supply masters before dependent plugins. Expected {", ".join(ordered)}')
        self.main = self.known[plugin.name]
        self.names = tuple(self.known)
        self.winners = {}
        self.duplicates = {}
        for current in self.active:
            self._index(current)
        self._validate_targets()

    def translate(self, plugin, number):
        index = number >> 24
        slots = self.indices[plugin.name]
        if index >= len(slots):
            raise ValueError(f'{plugin.name}: {number:08X} has no matching master index')
        return slots[index] << 24 | (number & 0xFFFFFF)

    def owner(self, number):
        return self.names[number >> 24], number & 0xFFFFFF

    def label(self, number):
        owner, local = self.owner(number)
        label = f'{owner}:{local:06X}'
        source = self.winners.get(number)
        if source and source.plugin.name != owner:
            label += f' via {source.plugin.name}'
        return label

    def _index(self, plugin):
        """Keep all unrelated children when a patch replaces just the CELL header."""
        for tag, raw, flags, at, size, parents in plugin_records.records(plugin.raw):
            if tag == b'TES4':
                continue
            number = self.translate(plugin, raw)
            previous = self.winners.get(number)
            owner = self.known[self.owner(number)[0]]
            if previous and previous.plugin is plugin:
                self.duplicates.setdefault(number, [previous.tag.decode()]).append(tag.decode())
                self.warn(f'{plugin.name}: duplicate record {self.label(number)}')
            if previous and previous.tag != tag:
                self.warn(f'{plugin.name}: {tag.decode()} replaces {previous.tag.decode()} at {self.label(number)}')
            if previous is None and owner is not plugin and owner in self.active:
                self.warn(f'{plugin.name}: unresolved {tag.decode()} override of {self.label(number)}')
            self.winners[number] = Record(plugin, tag, number, flags, at, size, parents)

    def _validate_targets(self):
        """Check foreign keys against the winning record, or the owning game master."""
        external = defaultdict(lambda: defaultdict(list))

        def require(number, types, message):
            target = self.winners.get(number)
            name, local = self.owner(number)
            if target is None and self.known[name] not in self.active:
                external[name][local].append((types, message))
            elif not target or target.tag not in types or target.flags & DELETED:
                self.warn(message)

        for number, record in self.winners.items():
            name, local = self.owner(number)
            if self.known[name] not in self.active:
                problem = f'{record.plugin.name}: unresolved {record.tag.decode()} override of {name}:{local:06X}'
                external[name][local].append(((record.tag,), problem))
            if record.tag not in REFERENCES or record.flags & DELETED:
                continue
            for kind, label in record.parents:
                if kind != 6:
                    continue
                target = self.translate(record.plugin, struct.unpack('<I', label)[0])
                require(target, (b'CELL',), f'{self.label(number)}: unresolved parent cell {self.label(target)}')
            for field, value in self._fields(record):
                if field in (b'XTEL', b'XESP'):
                    target = struct.unpack_from('<I', value)[0]
                    types = (b'REFR',) if field == b'XTEL' else REFERENCES
                    problem = f'{self.label(number)}: unresolved {field.decode()} link to {self.label(target)}'
                    require(target, types, problem)
        for name, wanted in external.items():
            master = self.known[name]
            for tag, raw, flags, *_ in plugin_records.records(master.raw):
                if raw >> 24 != len(master.masters) or flags & DELETED:
                    continue
                for types, problem in wanted.pop(raw & 0xFFFFFF, ()):
                    if tag not in types:
                        self.warn(problem)
                if not wanted:
                    break
            for missing in wanted.values():
                for _, problem in missing:
                    self.warn(problem)

    def warn(self, text):
        self.warnings[text] = None

    def twice(self):
        return self.duplicates

    def _fields(self, record):
        """Translate just the reference fields consumed by the geometry checks."""
        fields = []
        for key, value in record.fields():
            if record.tag in REFERENCES and key in (b'NAME', b'XTEL', b'XESP'):
                if len(value) < {b'NAME': 4, b'XTEL': 28, b'XESP': 5}[key]:
                    raise ValueError(f'{self.label(record.number)}: truncated {key.decode()}')
                raw = struct.unpack_from('<I', value)[0]
                target = self.translate(record.plugin, raw)
                value = struct.pack('<I', target) + value[4:]
            fields.append((key, value))
        return fields

    def place(self, place):
        """Resolve one winning room or world by its editor ID."""
        candidates = []
        for record in self.winners.values():
            if record.tag not in (b'CELL', b'WRLD') or record.flags & DELETED:
                continue
            said = dict(record.fields())
            name = said.get(b'EDID', b'').rstrip(b'\0').decode('latin1')
            if name.casefold() == place.casefold():
                candidates.append((record, said))
        if len(candidates) != 1:
            names = ', '.join(plugin.name for plugin in self.active)
            raise ValueError(f'{names}: found {len(candidates)} winning places called {place}')
        return candidates[0]

    def rows(self, place):
        """Read the winning room and children from all contributing plugins."""
        selected, said = self.place(place)
        group = 6 if selected.tag == b'CELL' else 1
        inside = []
        for record in self.winners.values():
            if record.flags & DELETED:
                continue
            for kind, label in record.parents:
                if kind != group:
                    continue
                parent = self.translate(record.plugin, struct.unpack('<I', label)[0])
                if parent == selected.number:
                    inside.append((record.tag.decode(), record.number, record.flags,
                                   self._fields(record), record.parents))
                break
        return (selected.tag.decode(), said), inside

    def bases(self, things):
        """Read base objects once per master, applying local model overrides."""
        known = {}
        external = defaultdict(set)
        for thing in things:
            file, number = thing.base
            key = self.slots[file.casefold()] << 24 | number
            base = self.winners.get(key)
            if base is None:
                if self.known[file] not in self.active:
                    external[file].add(number)
            elif not base.flags & DELETED and base.tag not in (*REFERENCES, b'CELL', b'WRLD'):
                known[thing.base] = self._description(base)
        for file, numbers in external.items():
            for number, values in self.known[file].things(numbers).items():
                known[file, number] = values
        for thing in things:
            if thing.base not in known:
                file, number = thing.base
                target = self.slots[file.casefold()] << 24 | number
                self.warn(f'{self.label(thing.number)}: unresolved base {self.label(target)}')
        return known

    @staticmethod
    def _description(base):
        fields = dict(reversed(base.fields()))
        name = fields.get(b'EDID', b'').rstrip(b'\0').decode('latin1')
        model = fields.get(b'MODL', b'').rstrip(b'\0').decode('latin1')
        return base.tag.decode(), name, model

    def ways_in(self, here):
        """Source and arrival position of every live door leading here."""
        for record in self.winners.values():
            if record.tag != b'REFR' or record.flags & DELETED:
                continue
            destination = dict(self._fields(record)).get(b'XTEL')
            if destination:
                other, *way = struct.unpack_from('<I6f', destination)
                if other in here:
                    yield self.label(record.number), way
