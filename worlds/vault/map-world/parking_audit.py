"""Read-only Fleet 77 clearance check. Run with Python -B and a private flat test Data directory.

Supply the door FormID in hex, then the proposed X Y Z offsets and clockwise
heading in degrees. Only aggregate measurements leave memory. This checks the
named masters in order. It cannot establish which actors or scripts will move
on a live visit, or prove the route can be walked.
"""
import argparse
from contextlib import ExitStack
import mmap
from pathlib import Path
import stat
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'inspector'))
from files import Files
import plugin_records
import scene
import shapes

# Local x is right and y forward. The anchor is below the cab, not at the centre.
LOW = np.array([-107., -290.])
HIGH = np.array([107., 196.])
WALK = 80.
HEIGHT = 221.
TYRES = np.array([(x, y) for y in (121, -153, -231)
                  for x in ((-69, 69) if y > 0 else (-69, -49, 49, 69))])
SCOPE = 8192.
DETAIL = 1024.


def private_folder(folder):
    """Require a real, project-local test folder, and no links to installed trees."""
    folder = folder.absolute()
    root = next(p for p in Path(__file__).resolve().parents if p.name.casefold() == 'opennv')
    if '..' in folder.parts or not folder.is_relative_to(root / 'local'):
        raise ValueError('Use a private test copy under the project local folder')
    path = root
    for part in folder.relative_to(root).parts:
        path /= part
        if path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('Do not follow a junction or symbolic link')
    for path in folder.iterdir():
        if path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('Use a test folder without redirected files')
    if (folder / 'meshes').exists():
        raise ValueError('This check reads archives only. Loose mesh overrides need a separate check.')
    return folder


class Master:
    def __init__(self, stack, path, order):
        stream = stack.enter_context(path.open('rb'))
        self.raw = stack.enter_context(mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ))
        size = struct.unpack_from('<I', self.raw, 4)[0]
        parents = [raw[:-1].decode('cp1252').lower()
                   for tag, raw in plugin_records.fields(self.raw[24:24 + size]) if tag == b'MAST']
        self.slots = [order.index(name) << 24 for name in parents + [path.name.lower()]]
        if any(parent >= self.slots[-1] for parent in self.slots[:-1]):
            raise ValueError('The masters of each file must come first')

    def key(self, raw):
        return self.slots[raw >> 24] | (raw & 0xffffff)

    def read(self, flags, start, size):
        return dict(plugin_records.fields(plugin_records.body(self.raw, flags, start, size)))

    def world(self):
        for kind, raw, flags, at, size, chain in plugin_records.records(self.raw, tops=(b'WRLD',)):
            if len(chain) > 1 and chain[1][0] == 1:
                world = self.key(int.from_bytes(chain[1][1], 'little'))
                yield world, kind, self.key(raw), flags, at, size, chain


def locate(masters, number):
    result = None
    for book in masters:
        for world, kind, key, flags, at, size, _ in book.world():
            if key == number and kind == b'REFR':
                if flags & 0x20:
                    result = None
                else:
                    data = book.read(flags, at, size)
                    result = world, np.array(struct.unpack_from('<3f', data[b'DATA']))
    if result is None:
        raise ValueError('No exterior reference with this load-order ID')
    return result


def vicinity(masters, world, origin):
    """Keep the winning nearby references, ground patches and navigation triangles."""
    cells, terrain, paths, refs = {}, {}, {}, {}
    for book in masters:
        for space, kind, key, flags, at, size, chain in book.world():
            if space != world:
                continue
            if kind == b'CELL':
                data = book.read(flags, at, size)
                if b'XCLC' in data:
                    cells[key] = np.array(struct.unpack_from('<2i', data[b'XCLC']))
                continue
            if kind not in (b'REFR', b'ACHR', b'ACRE', b'LAND', b'NAVM'):
                continue
            bank = terrain if kind == b'LAND' else paths if kind == b'NAVM' else refs
            bank.pop(key, None)
            if flags & 0x20:
                continue
            cell = next((book.key(int.from_bytes(label, 'little')) for t, label in chain if t == 6), None)
            grid = cells.get(cell)
            persistent = any(t == 8 for t, _ in chain)
            radius = SCOPE if bank is refs else 640
            # The persistent cell can hold the actual doors of the entire world.
            if grid is not None and not persistent:
                distance = abs((grid + .5) * scene.CELL - origin[:2]) - .5 * scene.CELL
                if distance.max() > radius:
                    continue
            data = book.read(flags, at, size)
            if kind == b'LAND':
                if grid is not None and b'VHGT' in data:
                    terrain[key] = scene._hills(data[b'VHGT'], *grid)
            elif kind == b'NAVM':
                points = np.frombuffer(data[b'NVVX'], '<f4').reshape(-1, 3)
                triangles = np.frombuffer(data[b'NVTR'], '<u2').reshape(-1, 8)[:, :3]
                paths[key] = points[triangles]
            else:
                placement = struct.unpack_from('<6f', data[b'DATA'])
                position = np.array(placement[:3]) - origin
                if abs(position[:2]).max() <= SCOPE:
                    base = book.key(int.from_bytes(data[b'NAME'], 'little'))
                    scale = struct.unpack('<f', data[b'XSCL'])[0] if b'XSCL' in data else 1.
                    refs[key] = base, position, scene.matrix(placement[3:], scale), data.get(b'XPRM')
    if not terrain or not paths:
        raise ValueError('Incomplete terrain or navigation coverage')
    return refs, np.vstack(list(terrain.values())) - origin, np.vstack(list(paths.values())) - origin


def base_forms(masters, refs):
    wanted = {row[0] for row in refs.values()}
    forms = {}
    for book in masters:
        for kind, raw, flags, at, size, _ in plugin_records.records(book.raw):
            # A placed reference can never supply a model for a base object.
            if kind in (b'REFR', b'ACHR', b'ACRE', b'NAVM', b'LAND', b'INFO'):
                continue
            key = book.key(raw)
            if key not in wanted:
                continue
            if flags & 0x20:
                forms.pop(key, None)
            else:
                data = book.read(flags, at, size)
                bounds = data.get(b'OBND', bytes(12))
                model = data.get(b'MODL', b'').rstrip(b'\0').decode('cp1252').replace('/', '\\')
                forms[key] = kind, np.frombuffer(bounds, '<i2').reshape(2, 3).astype(float), model
    if wanted - forms.keys():
        raise ValueError('Missing base records. Check the supplied master list.')
    return forms


def height_at(triangles, points):
    """Vertical intersection with the closest eligible ground or navigation face."""
    lo, hi = triangles.min(1), triangles.max(1)
    near = ((lo[:, :2] <= points.max(0)) & (hi[:, :2] >= points.min(0))).all(1)
    a, b, c = triangles[near].transpose(1, 0, 2)
    e, f = b - a, c - a
    det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    heights = np.full(len(points), np.nan)
    with np.errstate(divide='ignore', invalid='ignore'):
        for i, point in enumerate(points):
            d = point - a[:, :2]
            u = (d[:, 0] * f[:, 1] - d[:, 1] * f[:, 0]) / det
            v = (e[:, 0] * d[:, 1] - e[:, 1] * d[:, 0]) / det
            z = (a[:, 2] + e[:, 2] * u + f[:, 2] * v)[(u >= 0) & (v >= 0) & (u + v <= 1)]
            if len(z):
                heights[i] = z[np.argmin(abs(z))]
    return heights


def gap(low, high):
    """Conservative horizontal distance outside the 80-unit walking apron."""
    return np.maximum(low[..., :2] - HIGH - WALK, LOW - WALK - high[..., :2]).max(axis=-1)


def clearance(files, refs, forms, local):
    nearest, door = DETAIL, SCOPE
    failures = tested = 0
    for base, position, matrix, primitive in refs.values():
        kind, bounds, model = forms[base]
        pos, turn = position @ local, matrix @ local
        if kind == b'DOOR':
            door = min(door, gap(pos, pos))
        if base < 0x40 or (kind == b'LIGH' and not model):
            continue
        if primitive:
            half = np.array(struct.unpack_from('<3f', primitive)) @ abs(turn)
            if pos[2] + half[2] > -15 and pos[2] - half[2] < HEIGHT:
                nearest = min(nearest, gap(pos - half, pos + half))
            continue
        if kind in (b'CREA', b'NPC_', b'LVLC', b'LVLN'):
            # Check spawn points, not predicted paths of live actors.
            nearest = min(nearest, gap(pos, pos) - 48)
            continue
        centre = bounds.mean(0) @ turn + pos
        half = abs(bounds[1] - bounds[0]) @ abs(turn) / 2
        distance = gap(centre - half, centre + half)
        if bounds.any() and distance > DETAIL:
            continue
        if not model or not model.lower().endswith('.nif'):
            if not bounds.any():
                failures += 1
            else:
                nearest = min(nearest, distance)
            continue
        path = model if model.lower().startswith('meshes\\') else 'meshes\\' + model
        if '..' in path.split('\\') or ':' in path:
            raise ValueError('Unexpected model path')
        raw = files.read(path)
        if raw is None:
            failures += 1
            continue
        try:
            geometry = shapes.read(raw)
        except Exception:
            failures += 1
            continue
        tested += 1
        # Include drawn and physical triangles. Treat even a triangle's empty
        # bounding-box corners as occupied so a near miss needs a live check.
        triangles = geometry.corners @ turn + pos
        lo, hi = triangles.min(1), triangles.max(1)
        level = (hi[:, 2] >= -15) & (lo[:, 2] <= HEIGHT)
        if level.any():
            nearest = min(nearest, gap(lo[level], hi[level]).min())
    return nearest, door, failures, tested


def audit(folder, order, marker, offset, yaw):
    order = [name.lower() for name in order]
    if not order or len(set(order)) != len(order):
        raise ValueError('Supply a nonempty list of unique masters')
    if any(Path(name).name != name or not name.endswith('.esm') for name in order):
        raise ValueError('Supply only master filenames in load order')
    with ExitStack() as stack:
        masters = [Master(stack, folder / name, order) for name in order]
        world, anchor = locate(masters, marker)
        refs, terrain, paths = vicinity(masters, world, anchor + offset)
        forms = base_forms(masters, refs)
    # Always pass the test directory. No loose files, cache or installed data.
    files = Files([], data=folder)
    turn = scene.matrix((0., 0., np.radians(yaw)), 1.)
    nearest, door, failures, tested = clearance(files, refs, forms, turn.T)
    wheels = height_at(terrain, TYRES @ turn[:2, :2])
    border = np.array([(x, y) for x in np.linspace(-147, 147, 5)
                       for y in np.linspace(-330, 236, 9) if abs(x) == 147 or y in (-330, 236)])
    apron = border @ turn[:2, :2]
    floor = height_at(terrain, apron)
    nav = height_at(paths, apron)
    covered = np.isfinite(nav) & (abs(nav - floor) < 48)
    print(f'Masters {len(masters)}, mesh placements checked {tested}, unresolved {failures}')
    print(f'Extra clearance outside the apron {nearest:.1f}, nearest door origin {door:.1f}')
    print(f'Tyre ground minus anchor Z {wheels.min():+.2f} to {wheels.max():+.2f}')
    print(f'Ground around the apron {floor.min():+.2f} to {floor.max():+.2f}, NAVM {covered.sum()}/{len(covered)}')
    print('In-game walking and wheel contact not proven')
    return bool(not failures and nearest > 0 and door > 0 and abs(wheels).max() < 4 and covered.all())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('private_data', type=Path)
    parser.add_argument('marker', type=lambda s: int(s, 16))
    parser.add_argument('offset', nargs=3, type=float)
    parser.add_argument('yaw', type=float)
    parser.add_argument('--masters', nargs='+', default=['FalloutNV.esm'])
    args = parser.parse_args()
    return 0 if audit(private_folder(args.private_data), args.masters, args.marker,
                      np.asarray(args.offset), args.yaw) else 1


if __name__ == '__main__':
    raise SystemExit(main())
