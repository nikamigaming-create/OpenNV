"""New Vegas's own models, read from the player's game in memory only: which file a thing wears, and its triangles."""
import struct, sys, zlib
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vault-model'))
from build import nif

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'worlds/classic/nif.py').is_file())
DATA = ROOT / 'local/cast-runtime/local/flat-capture/game/Data'

def worn(numbers):
    """The model file of each numbered thing."""
    book = (DATA / 'FalloutNV.esm').read_bytes(); got, at = {}, 24 + struct.unpack_from('<I', book, 4)[0]; left = set(numbers)
    while at < len(book) and left:
        size = struct.unpack_from('<I', book, at + 4)[0]; end = at + size; k = at + 24
        while k < end and book[k:k + 4] != b'GRUP':                       # only the plain lists: places and talk are groups in groups
            long, flags, number = struct.unpack_from('<3I', book, k + 4)
            if number in left:
                said = book[k + 24:k + 24 + long]; said = zlib.decompress(said[4:]) if flags & 0x40000 else said; q = 0
                while q + 6 <= len(said):
                    n = struct.unpack_from('<H', said, q + 4)[0]
                    if said[q:q + 4] == b'MODL': got[number] = 'meshes\\' + said[q + 6:q + 5 + n].decode('latin1').lower(); break
                    q += 6 + n
                left.discard(number)
            k += 24 + long
        at = end
    return got

def taken(wanted):
    """The bytes of the wanted files, by path."""
    got = {}
    for bsa in DATA.glob('*.bsa'):
        with open(bsa, 'rb') as f:
            head = struct.unpack('<4s8I', f.read(36)); folders, flags, files, rows = head[4], head[3], head[5], []
            counts = [struct.unpack('<QII', f.read(16))[1] for _ in range(folders)]
            for count in counts:
                folder = f.read(f.read(1)[0])[:-1].decode('latin1'); rows += [(folder, *struct.unpack('<QII', f.read(16))[1:]) for _ in range(count)]
            for (folder, size, at), name in zip(rows, f.read(head[7]).split(b'\0')):
                path = f'{folder}\\{name.decode("latin1")}'
                if path not in wanted: continue
                f.seek(at); packed = bool(flags & 4) != bool(size & 0x40000000); data = f.read(size & 0x3FFFFFFF)
                if flags & 0x100: data = data[data[0] + 1:]
                got[path] = zlib.decompress(data[4:]) if packed else data
    return got

def mesh(raw):
    """All triangles of a model as places in the game's units."""
    places, faces, count = [], [], 0
    def walk(node, turn, at, size):
        nonlocal count
        q = node.rotation; r = np.array([[q.m_11, q.m_12, q.m_13], [q.m_21, q.m_22, q.m_23], [q.m_31, q.m_32, q.m_33]]).T
        at = at + turn @ np.array((node.translation.x, node.translation.y, node.translation.z)) * size; turn, size = turn @ r, size * node.scale
        if type(node).__name__ in ('NiTriShape', 'NiTriStrips') and node.data and len(node.data.vertices):
            v = np.array([(p.x, p.y, p.z) for p in node.data.vertices]); places.append(v @ turn.T * size + at); faces.append(np.array(node.data.get_triangles()) + count); count += len(v)
        for child in getattr(node, 'children', []):
            if child and hasattr(child, 'rotation'): walk(child, turn, at, size)
    walk(nif.check(raw)[0].roots[0], np.eye(3), np.zeros(3), 1.)
    return np.vstack(places), np.vstack(faces)

def placed(rows):
    """The triangles of everything in ``rows`` (number, x, y, z, turn, size) where it stands, one (n, 3, 3) block for each."""
    paths = worn({row[0] for row in rows}); raw = taken(set(paths.values())); shapes = {path: mesh(data) for path, data in raw.items()}
    missing = sorted({hex(row[0]) for row in rows if paths.get(row[0]) not in shapes}); assert not missing, f'no model for {missing}'
    for number, x, y, z, turn, size in rows:
        v, t = shapes[paths[number]]; a = np.radians(turn); v = v * size
        yield np.c_[v[:, 0] * np.cos(a) + v[:, 1] * np.sin(a) + x, -v[:, 0] * np.sin(a) + v[:, 1] * np.cos(a) + y, v[:, 2] + z][t]
