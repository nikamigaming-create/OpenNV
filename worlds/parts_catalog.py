"""Local art survey for the world builders. The catalog contains names and
measurements only. It is never an input to the game or to a vehicle build.

    python -m worlds.parts_catalog --help

Give each source its own label. A source is a directory of installed archives,
masters, and/or loose game files. Optional ZIPs with a flat Data layout are
indexed directly without extracting any files. Projects are selected local mod
directories.
The survey shows candidates across sources, not simulated load order or
permission to distribute the files.
"""
import argparse
from collections import Counter
from contextlib import closing
import mmap
from pathlib import Path
import re
import sqlite3
import struct
from zipfile import ZipFile

from worlds import plugin_records
from worlds.cinematic.crossing_assets import BSA, norm

MODEL_FIELDS = {b'MODL', b'MOD2', b'MOD3', b'MOD4', b'MOD5', b'DMDL', b'MNAM', b'FNAM'}
ART = {'.nif', '.dds', '.glb', '.gltf', '.blend', '.obj', '.fbx', '.kf', '.egm', '.egt'}
GROUPS = {1, 6, 7, 8, 9, 10}    # labels containing a form ID, not block numbers
QUEST_TAGS = {b'QUST', b'DIAL', b'INFO', b'SCPT', b'PACK', b'FACT'}
# These prefixes only suggest which items to inspect first. They never authorize
# automatic replacement or decide whether the item was made from 2D art.
FAMILIES = (
    ('rail', r'train|locomotive|railroad|railway|boxcar|freightcar|monorail|subway|metrocar'),
    ('air', r'vertibird|propplane|b29|aircraft|kestrel|smallplane|biplane|helicopt|airplane|fighterjet|gyro|rotor|mccomplane'),
    ('water', r'boat|barge|skiff|canoe|shipwreck|ferry|tugboat|kayak|propeller|marina|gangway|rudder'),
    ('ground', r'truck|vehicle|(?:^|[/_])car(?:\d|/)|motorcycle|trailer|roadster|chryslus|corvega|bicycle|automobile|sedan|pickup|jackrabbit|pioneer|patrolcar|autowheel|tire(?:\d|stack|pile)|bus(?:[/_]|[0-9])'),
    ('hardware', r'engine|motor|valve|generator|compressor|radiator|clamp|pipe|hose|wheel|gear|tool|pump|gauge|piston|boiler|gasket|wrench|waterheater|switch|tank|fan\d'),
    ('furniture', r'chair|bench|table|desk|furnitur|stool|sofa|couch|sink|bathtub|counter|/bed|shelf|shelves|cabinet|locker|lamp|fridge|stove'),
    ('props', r'clutter|debris|trash|junk|barrel|crate|/box|container|canister|bottle|/sign|light|radio|luggage|bedroll|/food|lunch|equipment'),
    ('structures', r'architecture|industrial|building|ruins|wall|/floor|door|/roof|window|bridge|house|pavement|fence|stair|facade|gate|garage|pylon|/road|hous[a-z]*\d'),
    ('terrain', r'landscape|/land/|/rock|tree|grass|plants|cactus|desert|foliage|flora|cliff|shrub|/lod/|/terrain'),
    ('cast', r'character|creature|armor|clothes|head|actor|people|human|skeleton|hair|faces|outfit|clothing|/body'),
    ('equipment', r'weapon|ammo|pistol|rifle|knife|shotgun|grenade|explosiv|holster|/gun'),
)
PATTERNS = [(name, re.compile(pattern)) for name, pattern in FAMILIES]


def category(name):
    name = norm(name)
    return next((kind for kind, test in PATTERNS if test.search(name)), 'other')


def row(label, kind, package, key, size):
    key = norm(key)
    ext = Path(key).suffix
    if ext in ART:
        return label, kind, package, key, ext[1:], category(key), size


def assets(folder, label, kind):
    for path in sorted(folder.glob('*.bsa')):
        if re.search(r' - (?:sounds|voices\d*|menuvoices|invalidation|misc)$', path.stem, re.I):
            continue
        archive = BSA(path)
        for key, (stored, _) in archive.index.items():
            entry = row(label, kind, path.name, key, stored & 0x3fffffff)
            if entry:
                yield entry
    # Deliberately do not walk the entire retail Data tree. Keep private
    # optional packs separate from the base archives.
    if kind == 'retail':
        return
    for f in folder.rglob('*'):
        if f.suffix.lower() in ART and f.is_file():
            yield row(label, kind, 'loose', str(f.relative_to(folder)), f.stat().st_size)


def inspect_plugin(path, label, kind, db, buf):
    """Count all project records, including deleted forms. A new reference in
    a master's cell is a separate contact from an override. Scripts, conditions,
    and code can still reach the original game when both counts are zero.
    """
    summary = Counter()
    masters = None
    models = []
    refs = Counter()
    for tag, form, flags, pos, size, parents in plugin_records.records(buf):
        if pos + size > len(buf):
            raise ValueError(f'{path.name} record extends past end of file')
        if tag == b'TES4':
            fields = plugin_records.fields(plugin_records.body(buf, flags, pos, size))
            masters = [name.rstrip(b'\0').decode('cp1252') for key, name in fields if key == b'MAST']
            continue
        if masters is None:
            raise ValueError(f'Missing TES4 in {path.name}')
        summary['records'] += 1
        if form >> 24 < len(masters):
            summary['overrides'] += 1
            if tag in QUEST_TAGS:
                summary['story'] += 1
        elif form >> 24 > len(masters):
            summary['outside'] += 1
        elif any(grp in GROUPS and key[3] < len(masters) for grp, key in parents):
            summary['insertions'] += 1
        if flags & 32:
            summary['deleted'] += 1
            continue
        if tag in (b'REFR', b'ACHR', b'ACRE'):
            if kind != 'retail':
                for key, val in plugin_records.fields(plugin_records.body(buf, flags, pos, size)):
                    if key == b'NAME' and len(val) == 4:
                        base, = struct.unpack('<I', val)
                        refs[base] += 1
                        summary['refs'] += 1
                        if base >> 24 < len(masters):
                            summary['external'] += 1
                        break
            continue
        if tag in (b'LAND', b'NAVM', b'CELL', b'PGRE', b'PBEA', b'PMIS', b'PARW', b'INFO',
                   b'DIAL', b'PGRD', b'PACK', b'SCPT', b'QUST', b'IMGS', b'IDLE'):
            continue
        # Check the actual string, not a list of item names. MODL is also
        # used for unrelated numeric data in some record types.
        raw = plugin_records.body(buf, flags, pos, size)
        if b'.nif' not in raw.lower():
            continue
        paths = []
        editor = ''
        for key, val in plugin_records.fields(raw):
            if key == b'EDID':
                editor = val.rstrip(b'\0').decode('cp1252', 'replace')
            if key in MODEL_FIELDS and val.rstrip(b'\0').lower().endswith(b'.nif'):
                model = norm(val.rstrip(b'\0').decode('cp1252', 'replace'))
                if '\0' not in model:
                    paths.append(model if model.startswith('meshes/') else 'meshes/' + model)
        for model in dict.fromkeys(paths):
            models.append((label, path.name, tag.decode('ascii'), form, editor, model))
    if masters is None:
        raise ValueError(f'Empty plugin {path.name}')
    for base, count in refs.items():
        index = base >> 24
        source = (masters + [path.name])[index] if index <= len(masters) else None
        db.execute('INSERT INTO placements VALUES (?,?,?,?,?)',
                   (label, path.name, source, base & 0xffffff, count))
    db.executemany('INSERT INTO models VALUES (?,?,?,?,?,?,?)',
                   (r + (refs[r[3]],) for r in models))
    db.execute('INSERT INTO plugins VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
               (label, path.name, kind, len(masters), summary['records'], summary['overrides'],
                summary['story'], summary['insertions'], summary['deleted'], summary['outside'],
                summary['refs'], summary['external']))


SCHEMA = """
CREATE TABLE meta(label TEXT PRIMARY KEY, kind TEXT, files INTEGER, plugins INTEGER);
CREATE TABLE assets(label TEXT, kind TEXT, container TEXT, path TEXT, ext TEXT, family TEXT, bytes INTEGER);
CREATE TABLE models(label TEXT, plugin TEXT, tag TEXT, form INTEGER, editor TEXT, path TEXT, refs INTEGER);
CREATE TABLE placements(label TEXT, plugin TEXT, source TEXT, local_id INTEGER, refs INTEGER);
CREATE TABLE plugins(label TEXT, plugin TEXT, kind TEXT, masters INTEGER, records INTEGER, overrides INTEGER,
                     story INTEGER, insertions INTEGER, deleted INTEGER, outside INTEGER,
                     refs INTEGER, external INTEGER);
"""


def read_pack(path, label, kind, db):
    """Read the directory and plugin records only. Never import code from a mod."""
    count = 0
    plugins = []
    seen = set()
    with ZipFile(path) as pack:
        for member in pack.infolist():
            if member.is_dir():
                continue
            key = norm(member.filename)
            if key.startswith('/') or ':' in key or '..' in key.split('/'):
                raise ValueError('Non-relative member name in pack')
            key = key.removeprefix('data/')
            if key in seen:
                raise ValueError(f'Ambiguous pack path {key}')
            seen.add(key)
            extension = Path(key).suffix
            if extension in ('.esp', '.esm', '.bsa'):
                if extension == '.bsa' or '/' in key:
                    raise ValueError('Use an installed folder to inspect nested archives or installer choices')
                plugin = Path(member.filename)
                plugins.append(plugin)
                inspect_plugin(plugin, label, kind, db, pack.read(member))
            elif extension in ART:
                db.execute('INSERT INTO assets VALUES (?,?,?,?,?,?,?)',
                           row(label, kind, 'zip', key, member.file_size))
                count += 1
    return count, plugins


def collect(sources, db):
    db.executescript(SCHEMA)
    for label, kind, folder in sources:
        if folder.is_file() and folder.suffix.lower() == '.zip' and kind == 'optional':
            count, plugins = read_pack(folder, label, kind, db)
        elif folder.is_dir():
            count = db.executemany('INSERT INTO assets VALUES (?,?,?,?,?,?,?)',
                                   assets(folder, label, kind)).rowcount
            plugins = [p for p in sorted(folder.iterdir()) if p.suffix.lower() in ('.esp', '.esm')]
            for path in plugins:
                with path.open('rb') as src, mmap.mmap(src.fileno(), 0, access=mmap.ACCESS_READ) as buf:
                    inspect_plugin(path, label, kind, db, buf)
        else:
            raise FileNotFoundError(folder)
        if not plugins and not count:
            raise ValueError(f'No art or plugins detected for {label}')
        db.execute('INSERT INTO meta VALUES (?,?,?,?)', (label, kind, count, len(plugins)))
        print(f'{label}  {count:,} files   {len(plugins)} plugins', flush=True)
    db.execute('CREATE INDEX art_name ON assets(path)')
    db.execute('CREATE INDEX model_name ON models(path)')
    db.execute('CREATE INDEX family_lookup ON assets(family, ext)')


def write_catalog(sources, target):
    """Replace only our own survey. A failed scan never replaces the last one."""
    target = target.resolve()
    if target.suffix != '.sqlite' or any(target.is_relative_to(p.resolve()) for _, _, p in sources):
        raise ValueError('Choose a local .sqlite file outside the source folders')
    if target.exists():
        with closing(sqlite3.connect(target.as_uri() + '?mode=ro', uri=True)) as previous:
            if previous.execute('PRAGMA application_id').fetchone()[0] != 0x46435054:
                raise ValueError('Not a parts catalog')
    pending = target.with_suffix('.sqlite.building')
    pending.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(pending)) as db, db:
            db.execute('PRAGMA application_id=0x46435054')
            collect(sources, db)
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    for kind in ('retail', 'optional', 'project'):
        parser.add_argument('--' + kind, action='append', nargs=2, default=[], metavar=('LABEL', 'FOLDER'))
    args = parser.parse_args()
    sources = [(label, kind, Path(folder)) for kind in ('retail', 'optional', 'project')
               for label, folder in getattr(args, kind)]
    if not sources or len({label.casefold() for label, _, _ in sources}) != len(sources):
        parser.error('Name at least one source and give each a distinct label')
    write_catalog(sources, args.output)


if __name__ == '__main__':
    main()
