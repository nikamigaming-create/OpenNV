"""Check a finished Fallout Tactics plugin without the game: numbers, bases, models, pictures, seams, people.

    python worlds/tests/check-tactics-land.py D:/.../built-tactics
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from worlds.classic.far import nif_rows
from worlds.classic.target import MASTERS, OWN, sources
from worlds.crosscountry.records import text, ui
from worlds.plugin_records import body, fields, records
from worlds.tactics.build import PLUGIN
from worlds.tactics.stuffs import archives, norm

CELL = 4096
BUILT_IN = 0x800                          # numbers below this belong to the game's program


def read(path):
    """Every record of the plugin with its fields and the groups it lies in."""
    blob = path.read_bytes()
    for tag, form, flags, at, size, where in records(blob):
        yield tag, form, list(fields(body(blob, flags, at, size))), where


def heights(row):
    """The 33 by 33 heights of one square of land, in steps of eight units."""
    raw = dict(row)[b'VHGT']
    first, steps = np.frombuffer(raw, '<f4', 1)[0], np.frombuffer(raw, 'i1', 33 * 33, 4).reshape(33, 33).astype('i4')
    sides = np.cumsum(steps[:, 0]) + first
    steps = steps.copy()
    steps[:, 0] = sides
    return np.cumsum(steps, axis=1)


def main(folder):
    data, faults = folder / 'Data', []
    rows = list(read(data / PLUGIN))
    kinds = Counter(tag.decode() for tag, *_ in rows)
    twice = [hex(form) for form, many in Counter(form for _, form, _, _ in rows).items() if many > 1]
    if twice: faults.append(('numbers used twice', twice[:9]))
    header = rows[0]
    if tuple(text(value) for key, value in header[2] if key == b'MAST') != MASTERS: faults.append('other masters than expected')

    own = {form for _, form, _, _ in rows}
    theirs = {form for source in sources() for _, form, *_ in source.scan()}
    known = lambda form: form in own if form >= OWN else form < BUILT_IN or form in theirs
    lost = Counter()
    for tag, _, row, _ in rows:
        for key, value in row:
            if tag in (b'REFR', b'ACHR', b'ACRE') and key == b'NAME' and not known(ui(value)): lost['base of a thing', hex(ui(value))] += 1
            if tag in (b'NPC_', b'CREA') and key in (b'RNAM', b'TPLT', b'SNAM', b'PKID', b'CNTO', b'HNAM', b'ENAM', b'VTCK', b'INAM') and len(value) >= 4 and not known(ui(value[:4])): lost[tag.decode() + ' ' + key.decode(), hex(ui(value[:4]))] += 1
            if tag == b'LAND' and key in (b'BTXT', b'ATXT') and not known(ui(value[:4])): lost['soil', hex(ui(value[:4]))] += 1
    if lost: faults.append(('unknown forms', lost.most_common(9)))

    held = lambda name: (data / name).is_file() or any(norm(name) in archive.index for archive in archives())
    pictures, triangles = set(), 0
    for tag, _, row, _ in rows:
        if tag != b'STAT': continue
        model = data / 'meshes' / text(dict(row)[b'MODL'])
        if not model.is_file(): faults.append(('no such model', model.name)); continue
        for v, n, uv, c, t, picture, _ in nif_rows(model.read_bytes()):
            pictures.add(picture)
            triangles += len(t)
            if not (np.isfinite(v).all() and np.isfinite(n).all() and np.isfinite(uv).all()): faults.append(('broken numbers', model.name))
            if len(t) and t.max() >= len(v): faults.append(('broken triangles', model.name))
    for tag, _, row, _ in rows:
        if tag == b'TXST': pictures.update('textures\\' + text(value) for key, value in row if key in (b'TX00', b'TX01'))
    gone = sorted(name for name in pictures if name and not held(name))
    if gone: faults.append(('no such picture', gone[:9]))

    land, square, wrong = {}, None, 0
    for tag, form, row, where in rows:
        if tag == b'CELL' and any(key == b'XCLC' for key, _ in row): square = (where[1][1], *(int(side) for side in np.frombuffer(dict(row)[b'XCLC'][:8], '<i4')))
        if tag == b'LAND': land[square] = heights(row)
        if tag == b'REFR' and where[-1][0] == 9:
            x, y = np.frombuffer(dict(row)[b'DATA'], '<f4', 2)
            wrong += (int(x // CELL), int(y // CELL)) != square[1:]
    if wrong: faults.append(('things in the wrong square', wrong))
    seams = sum(int(np.abs(land[w, x, y][:, -1] - land[w, x + 1, y][:, 0]).max() > 0) for w, x, y in land if (w, x + 1, y) in land)
    seams += sum(int(np.abs(land[w, x, y][-1] - land[w, x, y + 1][0]).max() > 0) for w, x, y in land if (w, x, y + 1) in land)
    if seams: faults.append(('open seams', seams))

    def ground(world, x, y):
        """The lowest and the highest corner of the small square under a spot."""
        cell, row, column = land[world, int(x // CELL), int(y // CELL)], int(y % CELL / 128), int(x % CELL / 128)
        corners = cell[row:row + 2, column:column + 2] * 8
        return corners.min(), corners.max()
    off = defaultdict(list)
    for tag, form, row, where in rows:
        if tag in (b'ACHR', b'ACRE'):
            x, y, z = np.frombuffer(dict(row)[b'DATA'], '<f4', 3)
            low, high = ground(where[1][1], x, y)
            off['above' if z > high + 30 else 'below' if z < low - 20 else 'on'].append(text(dict(row).get(b'EDID', b'')))
    if off['below']: faults.append(('people in the ground', off['below']))
    start = [(where[1][1], row) for _, form, row, where in rows if text(dict(row).get(b'EDID', b'')).endswith('Start') and b'NAME' in dict(row)]
    for world, row in start:
        x, y, z = np.frombuffer(dict(row)[b'DATA'], '<f4', 3)
        low, high = ground(world, x, y)
        if not low <= z < high + 40: faults.append(('the start is not on the ground', z - low))
    if not start: faults.append('no start')
    rim = min(float(np.concatenate([cell[0], cell[-1], cell[:, 0], cell[:, -1]]).min()) * 8 / 70 for (_, x, _), cell in land.items() if x in (min(side for _, side, _ in land), max(side for _, side, _ in land)))
    print(json.dumps({'records': kinds, 'triangles in files': triangles, 'pictures': len(pictures), 'squares of land': len(land), 'lowest rim, metres': round(rim, 1),
                      'on the ground': len(off['on']), 'on something': off['above'], 'faults': faults}, indent=1, default=str))
    return not faults


if __name__ == '__main__': sys.exit(0 if main(Path(sys.argv[1])) else 1)
