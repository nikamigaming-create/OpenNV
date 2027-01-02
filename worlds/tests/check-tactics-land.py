"""Check a finished Fallout Tactics plugin without the game: numbers, bases, models, pictures, seams, doors, people.

    python worlds/tests/check-tactics-land.py D:/.../built-tactics
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import soundfile
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from worlds import home
from worlds.classic.far import nif_rows
from worlds.classic.target import MASTERS, OWN, sources
from worlds.crosscountry.records import text, ui
from worlds.plugin_records import body, fields, records
from worlds.tactics import squad
from worlds.tactics.build import PLUGIN
from worlds.tactics.stuffs import archives, norm

CELL = 4096
SPEECH = 'begin function end if elseif else endif while loop let set to eval return call ref int float'.split()   # the script language itself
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


def commands():
    """Every word that the game, its script extender and JIP know, in small letters. No other plugin is asked of the player."""
    game = Path(home.new_vegas())
    programs = game / 'FalloutNV.exe', game / 'nvse_1_4.dll', home.place('organizer') / 'mods/JIP LN NVSE/NVSE/Plugins/jip_nvse.dll'
    return {word.decode().lower() for path in programs for word in re.findall(rb'(?<=\0)[A-Za-z_]\w+(?=\0)', path.read_bytes())}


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
            if tag in (b'INFO', b'DIAL') and key in (b'QSTI', b'ANAM', b'SCRO') and len(value) == 4 and not known(ui(value)): lost[tag.decode() + ' ' + key.decode(), hex(ui(value))] += 1
            if tag == b'QUST' and key == b'QSTA' and not known(ui(value[:4])): lost['target of a goal', hex(ui(value[:4]))] += 1
            if key == b'CTDA' and not known(ui(value[12:16])): lost['condition', hex(ui(value[12:16]))] += 1
    if lost: faults.append(('unknown forms', lost.most_common(9)))

    voices = {path.stem.rsplit('_', 2)[-2] for path in (data / 'sound').rglob('*') if path.suffix in ('.ogg', '.wav')}
    dumb = [hex(form) for tag, form, _, _ in rows if tag == b'INFO' and f'{form & 0xffffff:08x}' not in voices]
    if dumb: faults.append(('lines without a sound', dumb[:9]))
    spoken = [path for path in (data / 'sound/voice').rglob('*.ogg')]
    mute = [path.name for path in spoken if not path.with_suffix('.lip').is_file() or np.abs(soundfile.read(path)[0]).max() < .05]
    if mute: faults.append(('lines that nobody speaks, or with a still mouth', mute[:9]))
    marked = {form: bool(flags & 0x2000) for tag, form, flags, *_ in records((data / PLUGIN).read_bytes()) if tag == b'INFO'}
    idle = [hex(form) for tag, form, row, _ in rows if tag == b'INFO' and marked[form] != any(key == b'SCDA' and value for key, value in row)]
    if idle: faults.append(('answers whose script never runs', idle[:9]))
    shared, whole = Path(squad.orders.HERE) / 'data', (data / PLUGIN).read_bytes()
    old = [path.name for path in shared.rglob('*') if path.is_file() and (not (copy := data / path.relative_to(shared)).is_file() or copy.read_bytes() != path.read_bytes())]
    own_copy = data / 'NVSE/user_defined_functions/FCSquad'
    old += [path.name for path in own_copy.glob('*') if not (shared / 'nvse/user_defined_functions/FCSquad' / path.name).is_file()]
    old += [kind for kind, made in squad.orders.records(squad.ORDERS, 'Tac').items() if made not in whole]
    if old: faults.append(('the squad is another one than in mods/squad', old))
    names = {text(dict(row).get(b'EDID', b'')) for tag, _, row, _ in rows if tag == b'GLOB'}
    can = commands()
    for path in (*(data / 'NVSE/user_defined_functions/FCTactics').glob('*.txt'), data / 'NVSE/Plugins/Scripts/gr_FCTactics.txt'):
        said = path.read_text(encoding='cp1252')
        for number in set(re.findall(r'"FCTactics.esp" "([0-9a-f]{6})"', said)):
            if OWN | int(number, 16) not in own: faults.append(('a script asks for nothing', path.name, number))
        unknown = set(re.findall(r'\bset (FC\w+) to', said)) - names
        if unknown: faults.append(('a script sets what is not there', path.name, sorted(unknown)))
        plain = re.sub(r'"[^"]*"|;.*', '', said)
        own_words = {word.lower() for word in (*names, *re.findall(r'(?m)^\s*(?:ref|int|float|string_var|array_var)\s+(\w+)', plain), *SPEECH)}
        strange = {word for word in re.findall(r'[A-Za-z_]\w+', plain) if word.lower() not in can | own_words}
        if strange: faults.append(('a script uses a command that nobody has', path.name, sorted(strange)))

    plants = {form: text(dict(row)[b'EDID']) for source in sources() for form, row in source.named(b'STAT') if re.search(r'cactus|yucca[abc]nv|treejosh|creosotebush', text(dict(row).get(b'MODL', b'')), re.I)}
    held = lambda name: (data / name).is_file() or any(norm(name) in archive.index for archive in archives())
    pictures, triangles = set(), 0
    for tag, _, row, _ in rows:
        if tag not in (b'STAT', b'DOOR'): continue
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
    sizes = {path.name: Image.open(path).size for path in (data / 'textures').rglob('*.dds')}
    odd = [(name, size) for name, size in sizes.items() if any(side & side - 1 for side in size)]
    if odd: faults.append(('pictures the game shows white, their sides are no powers of two', odd[:9]))
    desert = Counter(name for tag, _, row, _ in rows if tag == b'REFR' if (name := plants.get(ui(dict(row)[b'NAME']))))
    if desert: faults.append(('plants of the desert in the Midwest', desert.most_common(9)))

    land, square, wrong = {}, None, 0
    for tag, form, row, where in rows:
        if tag == b'CELL' and any(key == b'XCLC' for key, _ in row): square = (where[1][1], *(int(side) for side in np.frombuffer(dict(row)[b'XCLC'][:8], '<i4')))
        if tag == b'LAND': land[square] = heights(row)
        if tag == b'REFR' and where[-1][0] == 9 and where[0][1] == b'WRLD':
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
    doors = {form: (ui(dict(row)[b'XTEL'][:4]), where[0][1]) for tag, form, row, where in rows if tag == b'REFR' and b'XTEL' in dict(row)}
    astray = [hex(form) for form, (other, where) in doors.items() if doors.get(other, (0, where))[0] != form or doors[other][1] == where]
    if astray: faults.append(('doors that do not lead to each other', astray[:9]))
    floors = {ui(where[-1][1]): np.frombuffer(dict(row)[b'NVVX'], '<f4').reshape(-1, 3) for tag, _, row, where in rows if tag == b'NAVM' and where[0][1] == b'CELL'}
    shut = [hex(form) for tag, form, _, where in rows if tag == b'CELL' and where[0][1] == b'CELL' and form not in floors]
    if shut: faults.append(('houses without paths', shut[:9]))

    def floor(cell, x, y, z):
        """The height of the floor of a room nearest to somebody, from the corners of its paths within ten metres."""
        near = floors[cell][np.hypot(*(floors[cell][:, :2] - (x, y)).T) < 700, 2]
        return near[np.abs(near - z).argmin()] if len(near) else np.inf
    off = defaultdict(list)
    for tag, form, row, where in rows:
        if tag in (b'ACHR', b'ACRE'):
            x, y, z = np.frombuffer(dict(row)[b'DATA'], '<f4', 3)
            low, high = ground(where[1][1], x, y) if where[0][1] == b'WRLD' else (floor(ui(where[-1][1]), x, y, z),) * 2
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
                      'on the ground': len(off['on']), 'on something': off['above'], 'houses': len(floors), 'doors': len(doors), 'faults': faults}, indent=1, default=str))
    return not faults


if __name__ == '__main__': sys.exit(0 if main(Path(sys.argv[1])) else 1)
