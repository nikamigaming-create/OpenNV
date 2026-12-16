"""Inspect the authored Sandy Valley records in the packaged ESP."""
from collections import Counter
from pathlib import Path
from struct import unpack_from
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plugin_records import body, fields, records
from highway import (CROSSING, JOG_EAST, JUNCTION_Y, WATER_STREETS, RoadSection,
                     assemble_highway, frontage, pavement)


def check_highway_kit():
    def check_sockets(parts):
        for previous, following in zip(parts, parts[1:]):
            assert previous[5] == following[4], 'Longitudinal break in highway'
            assert previous[7] == following[6], 'Lanes do not line up at the join'

    check_sockets(pavement())
    # A section can connect to a second copy of itself at a displaced lane center.
    section = RoadSection(8, ((1, JOG_EAST),))
    check_sockets(assemble_highway((section, section), 8192))
    try:
        assemble_highway((RoadSection(2, ((0, JOG_EAST),)),), 8192)
    except ValueError:
        pass
    else:
        raise AssertionError('A jog must fit inside its section')

    exits = {y for model, x, y, *_ in pavement() if model == CROSSING and x == 0}
    for streets, side in ((WATER_STREETS, -1), (JUNCTION_Y, 1)):
        assert set(streets) <= exits
        town = list(frontage(pavement(), streets, side))
        intersections = {y for model, (_, y, _), _ in town if model == CROSSING}
        assert intersections == set(streets)

    branch = assemble_highway((section,), 8192, (3584, 1536))
    town = list(frontage(branch, (3584, 1536), -1))
    assert town[0][1] == (-512, 3584, 24), 'Town entrance must follow its shifted lane'


def check(path):
    check_highway_kit()
    blob = path.read_bytes()
    rows = {}
    for kind, fid, flags, pos, size, groups in records(blob):
        assert fid not in rows, f'duplicate FormID {fid:08X}'
        rows[fid] = kind, dict(fields(body(blob, flags, pos, size))), groups

    terrain = {}
    roads = Counter()
    doors = {}
    markers = set()
    nav_cells = set()
    for fid, (kind, data, groups) in rows.items():
        cell_id = next((int.from_bytes(label, 'little') for t, label in groups if t == 6), None)
        if kind == b'NAVM':
            assert unpack_from('<I', data[b'DATA'])[0] == cell_id
            assert data[b'NVVX'] and data[b'NVTR']
            nav_cells.add(cell_id)
        if kind == b'LAND':
            xy = unpack_from('<ii', rows[cell_id][1][b'XCLC'])
            assert xy not in terrain
            base, *steps = unpack_from('<f1089b', data[b'VHGT'])
            grid = []
            for j in range(33):
                line = []
                for i in range(33):
                    before = line[-1] if i else grid[-1][0] if j else base
                    line.append(before + steps[j*33+i])
                grid.append(line)
            terrain[xy] = grid
        if kind == b'REFR':
            if b'XTEL' in data:
                doors[fid] = unpack_from('<I', data[b'XTEL'])[0]
            if b'XMRK' in data:
                markers.add(data[b'FULL'].rstrip(b'\0').decode())
            if any(t == 9 for t, _ in groups) and b'XCLC' in rows[cell_id][1]:
                x, y, z = unpack_from('<3f', data[b'DATA'])
                assert (x//4096, y//4096) == unpack_from('<ii', rows[cell_id][1][b'XCLC'])
                roads[unpack_from('<I', data[b'NAME'])[0], x, y, z] += 1
    for (x, y), grid in terrain.items():
        if (x+1, y) in terrain:
            assert all(a[-1] == b[0] for a, b in zip(grid, terrain[x+1, y]))
        if (x, y+1) in terrain:
            assert grid[-1] == terrain[x, y+1][0]
    assert len(terrain) == 184
    assert len(doors) == 8 and all(doors.get(b) == a and a != b for a, b in doors.items())
    assert nav_cells == {0x01004100, 0x01005001}
    assert markers == {'Sandy Valley Freight', 'Cistern Wells', 'Cistern Wells Vault Intake'}
    for base, x, y, *_ in pavement():
        assert roads[base, x, y, 24] >= 1, (base, x, y)
    print(f'{len(terrain)} joined terrain cells, {len(pavement())} highway pieces, '
          f'{len(doors)//2} reciprocal door pairs, {len(nav_cells)} interior navmeshes, '
          f'{len(markers)} map markers.')


if __name__ == '__main__':
    check(Path(sys.argv[1]))

