"""Reads a finished mod folder as the game would and says what is wrong: forms used twice, things that lie nowhere, models and pictures
that are missing, doors that do not lead back, goals that point nowhere, stages nobody can reach, things outside their square, and people
without a recording. Lines that are known to wait for theirs are only listed.

python check.py <mod folder>
"""
import collections
import re
import struct
import sys
import zlib
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent / 'things'), str(Path(__file__).parent / 'animals'), str(Path(__file__).parents[1] / 'squad')]
from kit.people import fields
from kit.records import OWN
import row
import valet
from talk import HAS_SCRIPT, PARKING, ROW, file, spoken

QUESTS = (ROW, row), (PARKING, valet)
OWN_BYTE, PLACED = OWN >> 24, ('REFR', 'ACHR', 'ACRE')
SQUARE, PERSISTENT, NO_FAST_TRAVEL = 4096, 0x400, 2


def read(raw):
    """Every record: (kind, form, its flags and fields by name)."""
    at = 0
    while at < len(raw):
        size, = struct.unpack_from('<I', raw, at + 4)
        if raw[at:at + 4] == b'GRUP': at += 24; continue
        flags, form = struct.unpack_from('<2I', raw, at + 8)
        data = raw[at + 24:at + 24 + size]
        if flags & 0x40000: data = zlib.decompress(data[4:])
        kept = {'FLAGS': flags}
        for tag, value in fields(data): kept.setdefault(tag, value)
        yield raw[at:at + 4].decode(), form, kept
        at += 24 + size


def outside(raw):
    """Things that lie in another square than the one they are filed under. The game shows and hides them with the wrong square."""
    ends, square, world, at = [], None, 0, 0
    while at < len(raw):
        while ends and at >= ends[-1]: ends.pop()
        size, = struct.unpack_from('<I', raw, at + 4)
        if raw[at:at + 4] == b'GRUP': ends.append(at + size); at += 24; continue
        kind, (flags, form) = raw[at:at + 4].decode(), struct.unpack_from('<2I', raw, at + 8)
        data = raw[at + 24:at + 24 + size]
        kept = dict(fields(zlib.decompress(data[4:]) if flags & 0x40000 else data)) if kind in PLACED + ('CELL', 'WRLD') else {}
        if kind == 'WRLD': world = kept['EDID'][:-1].decode()
        if kind == 'CELL': square = struct.unpack_from('<2i', kept['XCLC']) if 'XCLC' in kept else None
        if kind in PLACED and square and not flags & PERSISTENT:
            x, y = struct.unpack_from('<2f', kept['DATA'])
            if (int(x // SQUARE), int(y // SQUARE)) != square: yield world, form, square
        at += 24 + size


def installation(mod):
    """Look for stale copies as well as absent functions after a partial land build."""
    here = Path(__file__).resolve().parent
    for source in (here / 'data', here.parent / 'squad/data'):
        for path in (source / 'nvse').rglob('*.txt'):
            relative = path.relative_to(source)
            installed = mod / relative
            if not installed.is_file():
                yield f'Missing script {relative}'
            elif path.read_bytes() != installed.read_bytes():
                yield f'Stale script {relative}'


def horizon(mod):
    """What the far city and the walls of the boat need besides the plugin."""
    tiles = mod / 'meshes/landscape/lod/KTMiami'
    for needed in (tiles / 'blocks', mod / 'nvse/user_defined_functions/KingTide/Walls.txt', mod / 'LODSettings/KTMiami.dlodsettings', mod / 'textures/landscape/lod/KTMiami/blocks'):
        if not needed.exists(): yield f'{needed.relative_to(mod)} is missing: land.py writes it'
    finder = mod / 'nvse/user_defined_functions/KingTide/Walls.txt'
    if finder.exists():
        for name in re.findall(r'CompileScript "(KingTide/Walls/[^"]+)"', finder.read_text()):
            if not (finder.parents[1] / name).exists(): yield f'Walls.txt asks for {name}, which is missing'


def begun(quest):
    """The stages of a quest that somebody brings about: an answer, or a script by the name rQuest and its number."""
    stages = {line.goes_to for _, speaker, _, line in spoken() if speaker.quest == quest}
    for path in (Path(__file__).parent / 'data').rglob('*.txt'):
        text = path.read_text()
        if f'let rQuest := GetFormFromMod "KingTide.esp" "{quest & 0xffffff:06X}"' in text: stages |= {int(stage) for stage in re.findall(r'SetStage rQuest (\d+)', text)}
    return stages


def waiting(mod):
    """Lines that are written and not yet spoken."""
    return [f'{speaker.name}: "{line.answer}"' for number, speaker, topic, line in spoken() if not line.recorded and not (mod / f'{file(number, speaker, topic)}.wav').exists()]


def faults(mod):
    yield from installation(mod)
    yield from horizon(mod)
    rows = list(read((mod / 'KingTide.esp').read_bytes()))
    forms = collections.Counter(form for _, form, _ in rows)
    yield from (f'form {form:x} is used {many} times' for form, many in forms.items() if many > 1)
    next_id, = struct.unpack_from('<I', next(kept['HEDR'] for kind, _, kept in rows if kind == 'TES4'), 8)
    if next_id > 0xffffff:
        yield f'next free object ID {next_id:x} is outside the 24-bit local range'
    else:
        yield from (f'form {form:x} lies past the next free one' for form in forms if form >> 24 == OWN_BYTE and form & 0xffffff >= next_id)
    doors = {}
    for kind, form, kept in rows:
        if kind in PLACED:
            base, = struct.unpack('<I', kept['NAME'])
            if base >> 24 == OWN_BYTE and base not in forms: yield f'{kind} {form:x} asks for {base:x}, which is nowhere'
            if 'XTEL' in kept: doors[form], = struct.unpack_from('<I', kept['XTEL'])
        elif 'MODL' in kept:
            model = kept['MODL'][:-1].decode('latin1').replace('\\', '/')
            if model.lower().startswith('kingtide/') and not (mod / 'meshes' / model).exists(): yield f'{model} is missing'
    # Whoever sits in the boat would be pulled back out of every other land, so nobody may leave by the map.
    yield from (f'world {form:x} lets the player travel by the map' for kind, form, kept in rows if kind == 'WRLD' and not kept['DATA'][0] & NO_FAST_TRAVEL)
    yield from (f'door {form:x} does not lead back' for form, other in doors.items() if doors.get(other) != form)
    for path in (mod / 'meshes/KingTide').glob('*.nif'):
        for picture in {name.decode('latin1').replace('\\', '/') for name in re.findall(rb'(?i)textures[\\/]king_tide[\w\\/ .]*?\.dds', path.read_bytes())}:
            if not (mod / picture).exists(): yield f'{path.name} asks for {picture}, which is missing'
    astray = collections.Counter(world for world, *_ in outside((mod / 'KingTide.esp').read_bytes()))
    yield from (f'{many} things in {world} lie outside the square they are filed under' for world, many in astray.items())
    yield from (f'the goal "{words}" points at {who:x}, which is nowhere' for _, quest in QUESTS for _, words, who in quest.GOALS if who not in forms)
    yield from (f'answer {form:x} has a script that the game never looks for, or none and says it has' for kind, form, kept in rows if kind == 'INFO' and bool(kept.get('SCDA')) != bool(kept['FLAGS'] & HAS_SCRIPT))
    yield from (f'nobody can bring about stage {stage} of {form:x}' for form, quest in QUESTS for stage, *_ in quest.STAGES if stage not in begun(form))
    yield from (f'{speaker.name} has no recording of "{line.answer}"' for number, speaker, topic, line in spoken() if line.recorded and not (mod / f'{file(number, speaker, topic)}.wav').exists())


if __name__ == '__main__':
    found = list(faults(Path(sys.argv[1])))
    print('\n'.join(found) or 'nothing is wrong')
    print(*(f'still to be spoken by {line}' for line in waiting(Path(sys.argv[1]))), sep='\n')
    sys.exit(bool(found))
