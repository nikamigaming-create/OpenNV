"""Plays the treasure hunt in the baked block from start to finish. private_run.py starts it, quest.cmd starts that.

Keys walk, use, open and close, as a player's do. What a player does with the mouse the trial does by order: it turns the head, puts the cursor on a
line and clicks on buttons of a menu. It looks at stages and goals, and never sets one.
"""
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time

import private_keys
import report_reader as reader
import room
import wire
from stream_wire import WIRE_MOD                                     # noqa: F401  (private_run reads it)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.boston import person
from worlds.boston.person import do, follow, here, put, settled, toward

ROUTE = json.loads(Path(os.environ['FC_BOSTON_ROUTE']).read_text())
OUT = Path(os.environ['FC_BOSTON_OUT'])
PLUGINS = ('FCBoston.esp', 'FCBostonHunt.esp')
EXTRA_MODS = ()
DISPLAY = (1920, 1080)
WISHES = (('bDisable360Controller', 1), ('fDefaultMasterVolume', 0), ('iPresentInterval', 0), ('iMultiSample', 4), ('iMaxAnisotropy', 16))
LAYER = Path(__file__).resolve().parents[2] / 'local/flat-capture/build/d3d9.dll'
PLUGIN = 'FCBostonHunt.esp'
QUEST, NOTE, BODY, BOX, MARK = '000800', '000801', '000803', '000804', '000805'
RIFLE = 'GetFormFromMod "FalloutNV.esm" "08F21A"'
USE, PIPBOY = 5, 14                                                    # the game's own numbers of its controls
F3 = 61                                                               # the key that opens the page Data
CONTAINER, DATA = '1008', '1023'
SAVE = 'FCBostonHunt'
STAGES, GOAL = (10, 20, 30, 40, 50), 40


def prepare(root):
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ['FC_UNPACED'] = '1'
    shutil.copyfile(LAYER, root / 'game/d3d9.dll')
    return {'Boston': Path(os.environ['FC_BOSTON']), 'Hunt': Path(os.environ['FC_BOSTON_QUEST']), 'Test keyboard': private_keys.adapter()}


def say(what, **told):
    person.write(OUT / 'quest.txt', what, told)


def ask(line, **things):
    """One value out of the game, with things of the quest by their names."""
    lines = [f'let {name} := GetFormFromMod "{PLUGIN}" "{number}"' for name, number in things.items()]
    answer = wire.script('\n'.join([*(f'ref {n}' for n in things), 'begin function {}', *lines, f'SetFunctionValue ({line})', 'end']))
    try:
        return float(answer)
    except ValueError:
        return answer


def standing():
    return dict(running=ask('GetQuestRunning rQuest', rQuest=QUEST), stages=[s for s in STAGES if ask(f'GetStageDone rQuest {s}', rQuest=QUEST) == 1],
                shown=ask(f'GetObjectiveDisplayed rQuest {GOAL}', rQuest=QUEST), done=ask(f'GetObjectiveCompleted rQuest {GOAL}', rQuest=QUEST),
                has_note=ask('player.GetHasNote rNote', rNote=NOTE), read=ask('GetNoteRead rNote', rNote=NOTE),
                in_case=ask(f'rBox.GetItemCount ({RIFLE})', rBox=BOX), rifles=ask(f'player.GetItemCount ({RIFLE})'), body_dead=ask('rBody.GetDead', rBody=BODY),
                marker=ask('rMark.GetMapMarkerVisible', rMark=MARK))


def tell(what, picture=True):
    now = standing()
    say(what, **now, place=[round(a) for a in here()], menu=wire.script('GetActiveMenuMode'))
    if picture:
        wire.sight(OUT / f'quest-{what.replace(" ", "-")}.png')
    return now


def until(what, test, seconds=8):
    begun = time.monotonic()
    while time.monotonic() - begun < seconds:
        if test():
            return round(time.monotonic() - begun, 1)
        time.sleep(.15)
    tell(f'failed {what}')
    raise RuntimeError(f'Not after {seconds} s: {what}')


def understood():
    """Whether the game takes every script of the quest, and the script that starts them. That one is a single piece: one bad line and nothing begins."""
    home = Path(os.environ['FC_BOSTON_QUEST']) / 'NVSE'
    files = sorted(p.relative_to(home / 'user_defined_functions').as_posix() for p in home.rglob('FCBoston/*.txt'))
    bad = [name for name in files if ask(f'IsFormValid (CompileScript "{name}")') != 1]
    lines = (home / 'plugins/scripts/ln_FCBoston.txt').read_text('cp1252').splitlines()
    names, steps = [x for x in lines if x.startswith('ref ')], [x for x in lines if x and not x.startswith('ref ')]

    def taken(some):
        """Compiled and never run."""
        return wire.script('\n'.join([*names, 'begin function {}', 'if 0', *some, 'endif', 'SetFunctionValue 1', 'end'])) in ('1', '1.0')
    say('understood', files=len(files), not_taken=bad, lines_not_taken=sorted({x for x in steps if not taken([x])}), whole=taken(steps))


def questions(minutes=5):
    """Keeps the failed game open for questions: one script in ask.txt at a time, its answer in told.txt."""
    asked, end = OUT / 'ask.txt', time.monotonic() + 60 * minutes
    asked.unlink(missing_ok=True)
    say('open for questions', minutes=minutes)
    while time.monotonic() < end:
        if asked.exists():
            time.sleep(.1)
            text = asked.read_text()
            asked.unlink()
            if text.strip() == 'end':
                return
            (OUT / 'told.txt').write_text(str(wire.script(text)))
        time.sleep(.1)


def menu(number):
    return lambda: wire.script('GetActiveMenuMode') in (number, number + '.0')


def look_at(number):
    """Turns the head until the thing is what the game says he looks at. The middle of a thing is not always where the eye has to go."""
    thing = [ask(f'rThing.GetPos {a}', rThing=number) for a in 'XYZ']
    wanted = wire.script(f'GetFormFromMod "{PLUGIN}" "{number}"')
    at = here()
    flat = math.dist(at[:2], thing[:2])
    for up in (4, 12, 0, 20, -6, 30):
        for aside in (0, -6, 6, -14, 14, -24, 24):
            pitch = math.degrees(math.atan2(at[2] + 112 - thing[2] - up, flat))
            do(f'player.SetAngle Z {(toward(at, thing) + aside) % 360:.2f}', f'player.SetAngle X {pitch:.2f}')
            time.sleep(.25)
            if wire.script('GetCrosshairRef') == wanted:
                return dict(up=up, aside=aside, distance=round(flat))
    raise RuntimeError(f'He does not see {wanted}: {thing} from {at}')


def use(number):
    say('looks', at=number, **look_at(number))
    private_keys.press(private_keys.binding(USE), .15)
    until('a container opens', menu(CONTAINER))


def click(path):
    """What the left mouse button does on a part of a menu. The letters beside a menu's buttons come from Windows, which this private keyboard is not."""
    if wire.script(f'ClickMenuButton "{path}"') not in ('1', '1.0'):
        raise RuntimeError(f'Nothing to click: {path}')
    time.sleep(.6)


def take_all():
    wire.sight(OUT / f'quest-container-{int(time.time()) % 1000}.png')
    click('ContainerMenu#10')
    if menu(CONTAINER)():                                       # it closes by itself when nothing is left
        private_keys.press(private_keys.binding(USE), .15)
    until('the container closes', lambda: wire.state().get('any_menu') == '0')


def on_screen(part):
    """Where the middle of a part of the page Data is in the picture. The page hangs on the Pip-Boy, so it is smaller than the picture."""
    trait = lambda path, name: ask(f'GetUIFloat "{path}/{name}"')
    x = trait(reader.MAIN, 'x') + trait(reader.NOTES, 'x') + trait(part, 'width') / 2
    y = trait(reader.MAIN, 'y') + trait(reader.NOTES, 'y') + trait(part, 'y') + trait(part, 'height') / 2
    larger = DISPLAY[1] / 720
    return (x * reader.SCREEN_SCALE + reader.SCREEN_LEFT) * larger, (y * reader.SCREEN_SCALE + reader.SCREEN_TOP) * larger


def read_note():
    """Data, the page with the notes, the cursor on the note, a click. The game has to light up the note itself before the click."""
    private_keys.press(F3, .15)
    until('the page Data opens', menu(DATA))
    time.sleep(1)
    for k in range(6):
        if ask(f'GetUIFloat "{reader.TABS}/_CurrentTab"') == float(reader.NOTES_TAB):
            break
        click(f'{reader.TABS}/*:{k}')
    row = f'{reader.NOTES}/*:0'
    x, y = on_screen(row)
    wire.script(f'begin function {{}}\nSetCursorPos {x:.0f} {y:.0f}\nSetFunctionValue 1\nend')
    until('the note lights up', lambda: wire.script('GetSelectedItemRef') == wire.script(f'GetFormFromMod "{PLUGIN}" "{NOTE}"'))
    wire.sight(OUT / 'quest-notes.png')
    click(row)
    until('the note is read', lambda: ask('GetNoteRead rNote', rNote=NOTE) == 1)
    time.sleep(1.5)
    wire.sight(OUT / 'quest-note-read.png')
    private_keys.press(private_keys.binding(PIPBOY), .15)
    until('the Pip-Boy closes', lambda: wire.state().get('any_menu') == '0')


def run(profile):
    try:
        play()
    except Exception as why:
        say('failed', why=str(why))
        if os.environ.get('FC_BOSTON_ASK'):
            questions()
        raise


def play():
    room.enter('FCVault')
    do('SetInCharGen 0', 'ToggleFirstPerson 1', 'set GameHour to 13', person.NO_FALLS)
    wire.order('console', f'save {SAVE}')                            # the mod begins with a loaded game, as it does for a player
    time.sleep(4)
    wire.order('console', f'load {SAVE}', 15)
    time.sleep(5)
    settled()
    do(person.NO_FALLS)
    understood()
    before = tell('before', False)
    x, y = (int(a // 4096) for a in ROUTE[0][:2])
    wire.order('console', f'cow FCBostonBlock {x} {y}')              # the only step that a player would do on the map
    settled(ROUTE[0])
    put(ROUTE[0])
    until('the hunt begins', lambda: standing()['stages'] == [10], 20)
    tell('begun')
    body = [ask(f'rBody.GetPos {a}', rBody=BODY) for a in 'XYZ']
    near = min(range(len(ROUTE)), key=lambda i: math.dist(ROUTE[i][:2], body[:2]))
    say('stuck', where=follow([*ROUTE[1:near], body], 90, helped=False))
    use(BODY)
    take_all()
    until('the note was taken', lambda: 30 in standing()['stages'])
    tell('note taken')
    read_note()
    until('the note says where', lambda: 40 in standing()['stages'])
    tell('note read')
    box = [ask(f'rBox.GetPos {a}', rBox=BOX) for a in 'XYZ']
    last = min(range(len(ROUTE)), key=lambda i: math.dist(ROUTE[i][:2], box[:2]))
    say('stuck', where=follow(ROUTE[near:last + 1], helped=False))
    say('stuck', where=follow([box], 110, helped=False))
    use(BOX)
    take_all()
    until('the hunt ends', lambda: 50 in standing()['stages'])
    time.sleep(1)
    after = tell('ended')
    good = after['done'] == 1 and after['running'] == 0 and after['rifles'] == before['rifles'] + 1
    say('complete', whole=good)
    if not good:
        raise RuntimeError('Not as it should end')
