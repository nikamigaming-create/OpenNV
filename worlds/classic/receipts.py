"""Content identities for resumable, local Classic conversions. No game bytes go into a receipt."""
import hashlib
import json
import mmap
from pathlib import Path
from tempfile import NamedTemporaryFile

from ..plugin_records import records

FORMAT = 'opennv-classic-receipt/v1'
NAME = 'export-receipt.json'


def placements(plugin):
    """Count placed references in the finished plugin, including rooms and initially disabled actors."""
    with plugin.open('rb') as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as blob:
        return sum(1 for tag, *_ in records(blob, tops=(b'WRLD', b'CELL')) if tag in (b'REFR', b'ACHR', b'ACRE'))


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as source:
        for part in iter(lambda: source.read(1024 * 1024), b''):
            result.update(part)
    return result.hexdigest()


def fingerprint(parts):
    """Hash distinct labels as well as bytes. File names and order affect the winning data."""
    rows = [(label, digest(path)) for label, path in parts]
    return hashlib.sha256(json.dumps(rows, separators=(',', ':')).encode()).hexdigest()


def tree(prefix, root, keep=lambda p: True):
    for path in sorted(root.rglob('*')):
        if path.is_file() and keep(path):
            yield prefix + '/' + path.relative_to(root).as_posix(), path


def inputs(campaign, home, assembly, install, vegas):
    """Correspond to LoadInstall, ClassicOwnedWorldAssets, and the Godot project used by the exporter."""
    yield 'assembly', home / assembly
    for item in ('project.godot', 'godot-toolchain.json', 'tools/ClassicLandExport/ClassicLandExport.tscn'):
        yield item, home / 'runtime' / item
    for item in ('config', 'assets/classic'):
        yield from tree(item, home / 'runtime' / item, lambda p: p.suffix != '.uid')
    for name in ('master.dat', 'critter.dat') + (('patch000.dat',) if campaign == 'fallout-2' else ()):
        yield campaign + '/' + name, install / name
    yield from tree(campaign + '/data', install / 'DATA',
                    lambda p: p.relative_to(install / 'DATA').parts[0].lower() not in ('savegame', 'saves'))
    # Include any replacement archives and loose overrides, even when they have the same size.
    for path in sorted(vegas.iterdir()):
        if path.is_file() and path.suffix.lower() in ('.esm', '.bsa'):
            yield 'vegas/' + path.name, path
    for item in ('meshes', 'textures', 'trees', 'materials'):
        yield from tree('vegas/' + item, vegas / item)


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile('w', encoding='utf8', dir=path.parent, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            json.dump(data, stream, sort_keys=True)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


class Receipt:
    """Mark only completed requests. An interrupted run must never bless an old floor left on disk."""

    def __init__(self, folder, identity):
        self.folder = folder
        self.path = folder / NAME
        self.identity = identity
        self.files = {}
        self.checked = {}
        try:
            saved = json.loads(self.path.read_text(encoding='utf8'))
            if (isinstance(saved, dict) and saved.get('schema') == FORMAT and
                    saved.get('inputs') == identity and isinstance(saved.get('files'), dict)):
                self.files = saved['files']
        except (FileNotFoundError, ValueError):
            pass

    def current(self, item):
        if item not in self.checked:
            self.checked[item] = digest(self.folder / item)
        return self.checked[item]

    def outputs(self, names):
        for name in names:
            yield name
            if name.startswith('maps/') and name.endswith('.json'):
                data = json.loads((self.folder / name).read_text(encoding='utf8'))
                if data['schema'] != 'opennv-classic-map-export/v1':
                    raise ValueError('Unknown classic map')
                yield name[:-5] + '.bin'
                for picture in data['pictures']:
                    file = picture['file']
                    if Path(file).name != file or Path(file).suffix not in ('.dds', '.png'):
                        raise ValueError('Invalid picture name')
                    yield 'textures/' + file

    def contains(self, names):
        try:
            return all(name in self.files and self.files[name] == self.current(name)
                       for name in self.outputs(names))
        except (FileNotFoundError, ValueError, KeyError, TypeError):
            return False

    def record(self, names):
        files = set(self.outputs(names))
        for name in files:
            self.checked.pop(name, None)
            self.files[name] = self.current(name)
        atomic_json(self.path, dict(schema=FORMAT, inputs=self.identity, files=self.files))
