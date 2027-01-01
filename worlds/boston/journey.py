"""The mods to load and the places to visit in the character trial."""
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path, PureWindowsPath
import re


@dataclass(frozen=True)
class Place:
    name: str
    console: str
    at: tuple[int | float, int | float, int | float] | None = None

    @classmethod
    def outdoors(cls, name, world, at):
        x, y, _ = at
        return cls(name, f'cow {world} {int(x // 4096)} {int(y // 4096)}', tuple(at))


@dataclass(frozen=True)
class Journey:
    mods: dict[str, Path]
    plugins: tuple[str, ...]
    places: tuple[Place, ...]


def boston(folder):
    street = Place.outdoors('boston', 'FCBostonBlock', (27200, -14300, 560))
    return Journey({'Boston': Path(folder)}, ('FCBoston.esp',), (street,))


def object_with(row, label, keys):
    if not isinstance(row, dict):
        raise ValueError(f'{label} must be an object')
    unknown = row.keys() - keys
    if unknown:
        raise ValueError(f'{label} has unknown keys: {", ".join(sorted(unknown))}')


def text(value):
    return isinstance(value, str) and bool(value.strip()) and value.isprintable()


def filename(value):
    return (text(value) and not re.search(r'[<>:"/\\|?*]', value)
            and not value.endswith(('.', ' ')) and not PureWindowsPath(value).is_reserved())


def console_text(value):
    if not text(value):
        return False
    try:
        value.encode('cp1252')  # The game wire sends console commands in this encoding.
    except UnicodeEncodeError:
        return False
    return True


def place_from(row, number):
    label = f'place {number}'
    object_with(row, label, {'name', 'world', 'at', 'order'})
    name = row.get('name')
    if not filename(name):
        raise ValueError(f'{label} needs a name usable in a file name')
    if 'order' in row:
        if 'world' in row or 'at' in row:
            raise ValueError(f'{label} cannot have order together with world or at')
        if not console_text(row['order']):
            raise ValueError(f'{label} order must be one non-empty console line')
        return Place(name, row['order'])
    if 'world' not in row or 'at' not in row:
        raise ValueError(f'{label} needs world and at, or order')
    world, at = row['world'], row['at']
    if not console_text(world) or len(world.split()) != 1 or world != world.strip():
        raise ValueError(f'{label} world must be one console word')
    if not isinstance(at, list) or len(at) != 3 or not all(type(n) is int or (type(n) is float and math.isfinite(n)) for n in at):
        raise ValueError(f'{label} at must be three finite numbers')
    return Place.outdoors(name, world, at)


def unique_keys(pairs):
    row = {}
    for key, value in pairs:
        if key in row:
            raise ValueError(f'duplicate key {key!r}')
        row[key] = value
    return row


def read(file):
    file = Path(file)
    try:
        row = json.loads(file.read_text(encoding='utf-8'), object_pairs_hook=unique_keys)
    except (OSError, ValueError) as why:
        raise ValueError(f'Cannot read journey {file}: {why}') from why
    object_with(row, 'journey', {'mods', 'plugins', 'places'})
    mods = row.get('mods', {})
    if not isinstance(mods, dict):
        raise ValueError('mods must map mod names to folders')
    for name, folder in mods.items():
        if not filename(name) or not text(folder):
            raise ValueError(f'mods entry {name!r} needs a valid name and folder path')
    plugins = row.get('plugins', [])
    if not isinstance(plugins, list) or not all(filename(plugin) for plugin in plugins):
        raise ValueError('plugins must be a list of plugin file names')
    rows = row.get('places')
    if not isinstance(rows, list) or not rows:
        raise ValueError('places must be a non-empty list')
    places, names = [], set()
    for number, row in enumerate(rows, 1):
        place = place_from(row, number)
        name = place.name.casefold()  # Windows treats pictures whose names differ only in case as the same file.
        if name in names:
            raise ValueError(f'duplicate place name {place.name!r}')
        names.add(name)
        places.append(place)
    folders = {name: Path(os.path.abspath(file.parent / folder)) for name, folder in mods.items()}
    return Journey(folders, tuple(plugins), tuple(places))
