"""Makes one small quest of Fallout 4 playable in the baked block: its records, and its scripts through our own translator.

python -m worlds.boston.quest <folder with FCBoston.esp> <new folder>

The quest is a treasure hunt that Fallout 4 lays out for passers-by (RETreasureHuntSC03): a dead mercenary carries a note, whoever reads it is
told where the reward lies, and opening that container ends it. Texts, stages, goals and scripts come from the player's own files. ``CAST`` and
the numbers above it are the part done by hand: Fallout 4 picks these things by itself while it runs, and New Vegas has no such picking.
"""
import argparse
import json
import re
import struct
from pathlib import Path

from worlds.crosscountry.records import children, group, marker, rec, ref, sub
from worlds.plugin_records import body, fields, records

from . import attached, pex
from .attached import Thing
from .bake import MASTER, NAME, OWN, WORLD
from .block import LIFT, form
from .owned import Files, Master, text, words
from .translate import EVENTS, Book, Context, given, translate

HUNT = 0x02BEED                                             # the quest in Fallout 4
PLUGIN, MINE = 'FCBostonHunt.esp', 2 << 24
QUEST, NOTE, CASE, BODY, BOX, MARK = (MINE | 0x800 + i for i in range(6))
MERCENARY, RIFLE = 0x176782, 0x08F21A                         # NVMercenaryMaleGDead and WeapNVCowboyRepeater, New Vegas's own
SUITCASE, SUITCASE_AT = 'suitcase01.nif', (28245, -11491, LIFT + 588)  # it stands in the block already
BODY_AT = 24850, -12700, LIFT + 520, 40.                             # on the pavement beside the way
PLACE = 'the street behind the crossing'
# The quest's own places by their name in Fallout 4: what stands there, and what the texts call it.
CAST = {'RewardContainer': (BOX, 'suitcase'), 'NoteHolder': (BODY, 'mercenary'), 'Note': (NOTE, 'note'), 'Weapon': (RIFLE, 'Cowboy Repeater'),
        'DungeonMapMarker': (MARK, PLACE), 'Dungeon': (None, PLACE)}
START, NOT_TOLD = 10, {1000}                                  # the first stage. The last: Fallout 4 sets it when a quest is stopped, and New Vegas knows none such
COMES_NEAR = 6000                                              # units: 85 m
TICK = .5                                                     # seconds between two looks whether the note was read


def owner(number):
    """Plugin and number, as New Vegas's scripts ask for a record."""
    return {0: MASTER, 1: f'{NAME}.esp', 2: PLUGIN}[number >> 24], number & 0xffffff


class Quest:
    """What Fallout 4 has written down about it."""

    def __init__(self, files, number):
        said, self.stages, self.goals, self.places = words(files), [], {}, {}
        rows = next(r for r in Master(files.folder / 'Fallout4.esm').rows((b'QUST',), (b'QUST',)) if r.form == number).fields()
        self.number, goal, place = number, None, None
        for key, value in rows:
            if key == b'EDID':
                self.name = text(value)
            elif key == b'VMAD':
                self.scripts = attached.read(value, True)
            elif key == b'INDX':
                self.stages.append(struct.unpack_from('<H', value)[0])
            elif key == b'QOBJ':
                goal, = struct.unpack_from('<H', value)
            elif key == b'NNAM' and goal is not None:
                self.goals[goal] = said[form(value)], []
            elif key == b'QSTA' and goal is not None:
                self.goals[goal][1].append(struct.unpack_from('<i', value)[0])
            elif key in (b'ALST', b'ALLS'):
                place = form(value)
            elif key == b'ALID':
                self.places[place] = text(value)
        self.note = next(({k: said.get(form(v), '') for k, v in r.fields() if k in (b'FULL', b'DESC')}
                          for r in Master(files.folder / 'Fallout4.esm').rows((b'BOOK',), (b'BOOK',)) if r.form == 0x02B4BF))

    def told(self, line):
        """A text with the names of what this quest found for its places."""
        line = re.sub(r'<Alias=(\w+)>', lambda m: CAST[m[1]][1], line)
        return re.sub(r'<[^>]*>', '', line).replace('\u2019', "'").replace('\u2026', '...').encode('cp1252', 'replace').decode('cp1252')


def scripts(quest, files):
    """All files of New Vegas script, what was refused, and which event of which thing calls which file."""
    book = Book(lambda name: pex.read(files.read(where)) if (where := 'scripts\\' + name.replace(':', '\\') + '.pex') in files else None)
    here = 1 << 31                                           # marks a number that is New Vegas's already

    def place(number):
        return owner(QUEST) if number == quest.number else owner(number ^ here) if number > here else None

    def fill(thing):
        return Thing(here | (CAST.get(quest.places[thing.alias], (None,))[0] or 0))

    ways = dict(place=place, fill=fill, quest=Thing(quest.number))
    whole = Context(book, quest.scripts.script.name, quest.scripts.script.values, me=Thing(quest.number), title='Hunt', **ways)
    made = translate(whole)
    texts, refused, hooks = {**made.files, 'FCBoston/Given_Hunt.txt': given(whole)}, {'the quest itself': made.refused}, []
    stages = {stage: f'FCBoston/Hunt_{name.lower()}.txt' for (stage, _), name in quest.scripts.fragments.items()}
    stages = {stage: name for stage, name in stages.items() if name in texts and stage not in NOT_TOLD}
    for number, some in quest.scripts.aliases.items():
        if CAST.get(quest.places[number], (None,))[0] is None:
            continue
        for script in some:
            one = Context(book, script.name, script.values, me=Thing(0, number), title=f'Hunt{number}{script.name}', **ways)
            made = translate(one)
            texts.update({**made.files, f'FCBoston/Given_{one.name}.txt': given(one)})
            refused[f'{quest.places[number]}: {script.name}'] = made.refused
            hooks += [(event, CAST[quest.places[number]][0], file) for event, file in made.events.items()]
    return texts, refused, hooks, stages


def begin(hooks, stages, givens):
    """The script that New Vegas runs when a game is loaded, and the small ones that put an event's things in the order that Papyrus has them."""
    lines, texts = ['ref rCall', 'ref rThing', 'ref rQuest', f'let rQuest := GetFormFromMod "{PLUGIN}" "{QUEST & 0xffffff:06X}"'], {}

    def find(number):
        plugin, own = owner(number)
        return f'let rThing := GetFormFromMod "{plugin}" "{own:06X}"'

    for name in givens:
        lines += [f'let rCall := CompileScript "{name}"', 'Call rCall']
    for n, (event, thing, file) in enumerate(hooks):
        name = f'FCBoston/On{n}{event}.txt'
        call = ['ref rCall', 'begin function {%s}', f'\tlet rCall := CompileScript "{file}"']
        lines += [f'let rCall := CompileScript "{name}"', find(thing)]
        if event == 'onread':                                # New Vegas has no event for it
            texts[name] = '\n'.join(['ref rNote', *(x.replace('%s', '') for x in call), f'\t{find(thing)}'.replace('rThing', 'rNote'), '\tif GetNoteRead rNote',
                                     '\t\tCall rCall', '\telse', f'\t\tlet rCall := CompileScript "{name}"', f'\t\tCallAfterSeconds {TICK} rCall', '\tendif', 'end', ''])
            lines.append(f'CallAfterSeconds {TICK} rCall')
        elif event == 'oncontainerchanged':                  # a note goes into the Pip-Boy, not into the bag
            texts[name] = '\n'.join(['ref rNote', *(x.replace('%s', 'rNote') for x in call), f'\tif rNote == GetFormFromMod "{PLUGIN}" "{NOTE & 0xffffff:06X}"',
                                     '\t\tCall rCall player 0', '\tendif', 'end', ''])
            lines.append('SetOnNoteAddedEventHandler rCall 1')        # it tells of every note and takes no filter
        else:
            title, own = EVENTS[event]
            texts[name] = '\n'.join(['ref rFirst', 'ref rSecond', *(x.replace('%s', 'rFirst, rSecond') for x in call),
                                     f'\tCall rCall {"rSecond" if own == 0 else "rFirst"}', 'end', ''])
            lines.append(f'SetEventHandler "{title}" rCall "{"first" if own == 0 else "second"}"::rThing')
    # New Vegas tells a listener the quest and the stage. One that does not take both is never called.
    told = [x for stage, file in sorted(stages.items()) for x in (f'\tif iStage == {stage}', f'\t\tlet rCall := CompileScript "{file}"', '\t\tCall rCall', '\tendif')]
    texts['FCBoston/OnStage.txt'] = '\n'.join(['ref rQuest', 'int iStage', 'ref rCall', 'begin function {rQuest, iStage}', *told, 'end', ''])
    lines += ['let rCall := CompileScript "FCBoston/OnStage.txt"', *(f'SetOnQuestStageEventHandler rCall 1 rQuest {stage} 1' for stage in sorted(stages))]
    # What Fallout 4's own places do while a quest begins: the note goes to its holder, and he lies dead.
    # New Vegas has nobody who watches for passers-by, so this one looks once a second whether the player has come near.
    texts['FCBoston/HuntBegin.txt'] = '\n'.join([
        'ref rQuest', 'ref rBody', 'ref rNote', 'ref rAgain', 'begin function {}', *(f'\tlet {n} := GetFormFromMod "{PLUGIN}" "{i & 0xffffff:06X}"' for n, i in
                                                                                   (('rQuest', QUEST), ('rBody', BODY), ('rNote', NOTE))),
        f'\tif GetStageDone rQuest {START}', '\t\treturn', '\tendif', f'\tif rBody.GetDistance player > {COMES_NEAR}',
        '\t\tlet rAgain := CompileScript "FCBoston/HuntBegin.txt"', '\t\tCallAfterSeconds 1 rAgain', '\t\treturn', '\tendif',
        '\trBody.KillActor', '\trBody.AddItem rNote 1', '\tStartQuest rQuest', f'\tSetStage rQuest {START}', 'end', ''])
    lines += ['let rCall := CompileScript "FCBoston/HuntBegin.txt"', 'CallAfterSeconds 1 rCall']
    return '\n'.join([*lines, '']), texts


def copied(plugin, wanted):
    """Records of the baked block, to be changed: (kind, number, flags, fields, the groups around it)."""
    raw = plugin.read_bytes()
    for tag, number, flags, at, size, around in records(raw):
        if wanted(tag, number):
            yield tag, number, flags & ~0x40000, list(fields(body(raw, flags, at, size))), around


def plugin(quest, block):
    models = {number: text(dict(said)[b'MODL']) for tag, number, _, said, _ in copied(block, lambda tag, _: tag == b'STAT')}
    case = None
    for tag, number, flags, said, around in copied(block, lambda tag, _: tag in (b'WRLD', b'CELL', b'REFR')):
        if tag == b'WRLD':
            world = number, said
        elif tag == b'CELL' and b'XCLC' not in dict(said):
            root = number, flags, said
        elif tag == b'CELL':
            cell = number, flags, said, struct.unpack_from('<2i', dict(said)[b'XCLC'])
        elif all(abs(a - b) < 2 for a, b in zip(struct.unpack_from('<3f', dict(said)[b'DATA']), SUITCASE_AT)):
            case = number, flags, said, cell
    number, flags, said, (home, cell_flags, cell_said, (x, y)) = case
    place = struct.unpack('<6f', dict(said)[b'DATA'])

    def again(tag, number, flags, said):
        return rec(tag, number, b''.join(sub(k.decode(), v) for k, v in said), flags)

    note = sub('EDID', 'FCBostonHuntNote') + sub('OBND', bytes(12)) + sub('FULL', quest.told(quest.note[b'FULL'])) + sub('DATA', b'\1')
    note += sub('TNAM', quest.told(quest.note[b'DESC']))
    box = sub('EDID', 'FCBostonHuntCase') + sub('OBND', bytes(12)) + sub('FULL', 'Suitcase') + sub('MODL', models[form(dict(said)[b'NAME'])]) + sub('DATA', bytes(5))
    page = sub('EDID', 'FCBostonHunt') + sub('FULL', 'Treasure Hunt') + sub('DATA', struct.pack('<BB2xf', 0, 50, 0))
    for stage in quest.stages:
        page += sub('INDX', struct.pack('<H', stage)) + sub('QSDT', b'\0')
    for goal, (line, targets) in quest.goals.items():
        page += sub('QOBJ', struct.pack('<i', goal)) + sub('NNAM', quest.told(line))
        page += b''.join(sub('QSTA', struct.pack('<IB3x', CAST[quest.places[t]][0], 0)) for t in targets if CAST.get(quest.places.get(t), (0,))[0])
    kept = ref(BODY, MERCENARY, BODY_AT[:3], BODY_AT[3], name='FCBostonHuntBody', persist=True, kind='ACHR')
    kept += rec('REFR', BOX, sub('EDID', 'FCBostonHuntReward') + sub('NAME', CASE) + sub('DATA', struct.pack('<6f', *place)), 0x400)
    kept += marker(MARK, PLACE.capitalize(), place[:3], 3, False, name='FCBostonHuntMark')
    inner = again('CELL', home, cell_flags, cell_said) + children(home, 9, again('REFR', number, flags | 0x800, said))
    cells = again('CELL', root[0], root[1], root[2]) + children(root[0], 8, kept)
    cells += group(struct.pack('<hh', y // 32, x // 32), 4, group(struct.pack('<hh', y // 8, x // 8), 5, inner))
    data = group('NOTE', 0, rec('NOTE', NOTE, note)) + group('CONT', 0, rec('CONT', CASE, box))
    data += group('WRLD', 0, again('WRLD', world[0], 0, world[1]) + group(world[0], 1, cells)) + group('QUST', 0, rec('QUST', QUEST, page))
    top = sub('HEDR', struct.pack('<fII', 1.34, 12, MARK + 1)) + sub('CNAM', 'OpenNV by Filthy Casuals') + sub('SNAM', 'Made on this PC from the player\'s own Fallout 4. Do not share it.')
    top += b''.join(sub('MAST', name) + sub('DATA', bytes(8)) for name in (MASTER, f'{NAME}.esp'))
    return rec('TES4', 0, top) + data


def build(baked, folder):
    files = Files()
    quest = Quest(files, HUNT)
    texts, refused, hooks, stages = scripts(quest, files)
    first, more = begin(hooks, stages, sorted(name for name in texts if name.startswith('FCBoston/Given_')))
    # Only what something calls comes along.
    texts.update(more)
    needed, ahead = set(), re.findall(r'CompileScript "([^"]+)"', first)
    while ahead:
        name = ahead.pop()
        if name not in needed:
            needed.add(name)
            ahead += re.findall(r'CompileScript "([^"]+)"', texts[name])
    for name in needed:
        path = folder / 'NVSE/user_defined_functions' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(texts[name], 'cp1252')
    start = folder / 'NVSE/plugins/scripts/ln_FCBoston.txt'             # at every loaded game: a world that loads drops the clocks that were set before it
    start.parent.mkdir(parents=True, exist_ok=True)
    start.write_text(first, 'cp1252')
    (folder / PLUGIN).write_bytes(plugin(quest, baked / f'{NAME}.esp'))
    told = dict(quest=quest.name, stages=quest.stages, goals=list(quest.goals), translated=sorted(needed - set(more)), by_hand=sorted(more), hooks=[h[:2] for h in hooks],
                hooked_stages=sorted(stages), refused={who: {k: str(v) for k, v in some.items()} for who, some in refused.items() if some})
    (folder / 'about-quest.json').write_text(json.dumps(told, indent=1))
    print(json.dumps(told, indent=1))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('baked', type=Path)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    build(args.baked, args.folder)
