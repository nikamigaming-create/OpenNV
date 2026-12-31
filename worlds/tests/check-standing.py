"""Exercise the Classic placement stamp. Optionally compare a private export with the shared world."""
import argparse
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.classic import ground, receipts, source, standing, target
from worlds.crosscountry.records import group, rec


def rotation(x, y, z):
    """Independent reconstruction of the engine's XYZ Euler convention."""
    result = np.eye(3)
    for axis, angle in enumerate(np.radians([-x, -y, -z])):
        a = np.eye(3)
        i, j = (axis + 1) % 3, (axis + 2) % 3
        a[i, i] = a[j, j] = np.cos(angle)
        a[i, j], a[j, i] = -np.sin(angle), np.sin(angle)
        result = result @ a
    return result


def synthetic():
    # ID ranges for dialogue and actors have holes. They are not counts.
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / 'sparse.esp'
        rooms = group('CELL', 0, rec('ACHR', 0x380010, b'', 0x800) + rec('ACRE', 0x300020, b''))
        exterior = group('WRLD', 0, rec('REFR', 0x41000, b'') + rec('LAND', 0x45000, b''))
        file.write_bytes(rooms + exterior + group('DIAL', 0, rec('INFO', 0x5b0000, b'')))
        assert receipts.placements(file) == 3
    # A crowded town has room only beyond the old three-plot boundary.
    area = source.Land.__new__(source.Land)
    area.width = area.height = 401
    area.heights = area.road = np.zeros((401, 401))
    area.water = np.zeros((401, 401), dtype=bool)
    centre = dict(at=(200, 200), level=0.)
    area.said = dict(half=[15, 15], places=[centre], sites=[])
    ordinary = area._plot(centre, 'test')
    area.said['sites'] = [dict(at=(200, 200), clear=144)]
    point, _ = area._plot(centre, 'test')
    assert max(abs(v - 200) for v in point) > 3 * 17
    area.water[:] = True
    try: area._plot(centre, 'test')
    except ValueError: pass
    else: raise AssertionError('A dry district must never be placed in water')
    area.said['sites'].clear()
    area.water[:] = False
    assert ordinary == area._plot(centre, 'test')
    cases = [(0, 0, 0), (4, 18, -90), (-31, -1, 170)]
    data = np.zeros((len(cases), 4, 3), 'f4')
    for k, angles in enumerate(cases):
        data[k, :3] = rotation(*angles).T * (k + 1)
        data[k, 3] = (k * 10, -.5, k * 3)
    for row, (x, y, z, size) in zip(data, zip(*standing.orientations(data))):
        np.testing.assert_allclose(rotation(x, y, z) * size, source.TURN @ row[:3].T @ source.FRAME.T, atol=1e-6)
    item = dict(model='test', solid=1., count=len(data), rows=[0, data.size])
    page = source.Export.__new__(source.Export)
    page.raw = data.view('u1').reshape(-1)
    np.testing.assert_array_equal(standing.instances(page, item), data)
    for bad in [dict(rows=[0, 4]), dict(rows=[8, data.size]), dict(count=0)]:
        try: standing.instances(page, item | bad)
        except ValueError: pass
        else: raise AssertionError('Accepted truncated pose data')
    for value in [0, -1, np.nan, 5]:
        broken = data.copy()
        broken[0, 0, 0] = value
        try: standing.orientations(broken)
        except ValueError: pass
        else: raise AssertionError('Accepted an invalid basis')
    land = SimpleNamespace(said=dict(places=[dict(of='older', under=False, at=(10, 3))], half=[1, 1]),
                           world=lambda spot: (spot[0] * 210, spot[1] * 210))
    terrain = SimpleNamespace(land=land, z=lambda x, y: x * 0 + 235)
    output = []
    counts = standing.plant({'mock': (item, data)}, {'mock': 23}, terrain, lambda x, y, radius: x > 3000,
                            lambda *args, **kw: output.append((args, kw)))['mock']
    assert [counts[k] for k in ('source', 'district', 'occupied', 'placed')] == [3, 1, 1, 1]
    assert output[0][0][:4] == (23, 0, 0, 200)
    land.heights, land.road, land.water, land.colours = [np.zeros((4, 4)) for _ in range(4)]
    prior = ground.signature(land, 'one')
    for array in (land.heights, land.road, land.water, land.colours):
        array[0, 0] += 1
        now = ground.signature(land, 'one')
        assert prior != now
        prior = now
    land.joined = (np.ones((3, 2)), np.ones(3))
    assert prior != ground.signature(land, 'one')
    with tempfile.TemporaryDirectory() as name:
        path = Path(name) / 'test.esm'
        def table(): return path.read_text()
        with mock.patch.object(target, 'sources', return_value=[SimpleNamespace(path=path)]), \
                mock.patch.object(target, 'CACHE', Path(name)):
            for text in ('AAA', 'BBB'):
                path.write_text(text)
                assert target.remembered('test.json', table) == text
    print('PASS  bases, LAND offsets, exclusions, truncation and same-size cache changes')


def compare(folder, shared):
    """Compare all three ground channels and every non-grass matrix, independent of bed completion order."""
    world = json.loads((shared / 'land.json').read_text(encoding='utf8'))
    scene = world['Scene']
    binary = shared / 'land.bin'
    for key, file, dtype in [('Heights', 'heights.f32', '<f4'), ('Water', 'water.u8', 'u1'), ('Road', 'road.f32', '<f4')]:
        section = world['Cells'][key]
        values = np.fromfile(binary, dtype=dtype, count=section['Count'], offset=section['Offset'])
        assert len(values) == section['Count'] and values.tobytes() == (folder / file).read_bytes(), key
    land = source.Land.__new__(source.Land)
    land.width, land.height = world['Width'], world['Height']
    land.heights = np.fromfile(folder / 'heights.f32', '<f4').reshape(land.height, land.width)
    with mock.patch.object(source, 'EXPORT', folder.parent):
        page = source.Export(folder.name, 'growth')
    assert page.rule == 'opennv-classic-standing/v1' and page.campaign == folder.name
    assert not page.unsupported and not page.missing, (page.unsupported, page.missing)
    # A model can occur in both the open-ground and steep-ground recipes.
    expected = list(world['Growth'])
    assert len(expected) == len(page.things)
    peak = 0.
    count = 0
    for item in page.things:
        group = next(g for g in expected if g['Model'] == item['model'] and g['Count'] == item['count'])
        expected.remove(group)
        parts = scene['Shapes'][group['Shape']]
        assert all(p['Place'] == parts[0]['Place'] and p['Count'] == group['Count'] for p in parts)
        offset = scene['Places']['Offset'] + parts[0]['Place'] * 48
        rows = np.fromfile(binary, dtype='<f4', count=group['Count'] * 12, offset=offset).reshape(-1, 12)
        rows = rows[np.lexsort((rows[:, 10], rows[:, 11], rows[:, 9]))]
        actual = standing.instances(page, item)
        standing.orientations(actual)
        np.testing.assert_array_equal(rows[:, :9], actual[:, :3].reshape(-1, 9))
        x, sink, y = actual[:, 3].astype('f8').T
        origin = np.column_stack((world['East'][0]*x + world['South'][0]*y, land.level((x, y)) + sink,
                                  world['East'][1]*x + world['South'][1]*y))
        error = np.abs(rows[:, 9:] - origin).max()
        if error > .001: raise ValueError(f"{item['model']} position error {error} m")
        peak = max(peak, error)
        count += len(actual)
    print(json.dumps(dict(game=folder.name, models=len(page.things), placements=count, maxErrorMetres=float(peak),
                          identity=receipts.digest(folder / 'maps/growth.bin'), terrain='exact')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compare', nargs=2, type=Path, metavar=('CLASSIC_EXPORT', 'SHARED_WORLD'))
    args = parser.parse_args()
    synthetic()
    if args.compare: compare(*args.compare)
