"""Makes a character with the Reflectron at the vault's license desk, as every start of the game does, and looks whether the same one arrives in
Boston and comes back out of a save there. private_run.py starts it, self.cmd starts that.

The pages of the face maker are clicked by the trial. Nothing about the character is set by a script.
"""
import os
from pathlib import Path
import sys
import time

from boxes import buttons, press
import machine_wire as desk
import room
import wire
from stream_wire import WIRE_MOD                                     # noqa: F401  (private_run reads it)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.boston import person
from worlds.boston.person import do, put, settled

OUT = Path(os.environ['FC_BOSTON_OUT'])
STREET = 27200, -14300, 560                                          # in the open, with the sun from the front
PLUGINS, EXTRA_MODS, WISHES = ('FCBoston.esp',), desk.EXTRA_MODS, desk.WISHES
DISPLAY = (1920, 1080)
SAVE = 'FCBostonSelf'
LINES, PAGES = 95, dict(sex='Female', race='Asian', face='Randomize', hair=None)
ASKS = dict(name='player.GetName', woman='player.GetIsSex Female', race='player.GetRace', hair='GetHair rBase', eyes='GetEyes rBase', length='GetHairLength rBase')
NEXT = f'ClickMenuButton "{desk.FACE}/RSM_next_button" 1'


def prepare(root):
    OUT.mkdir(parents=True, exist_ok=True)
    return {'Boston': Path(os.environ['FC_BOSTON']), **desk.prepare(root)}


def say(what, **told):
    person.write(OUT / 'self.txt', what, told)


def who():
    return {name: wire.script(f'ref rBase\nbegin function {{}}\nlet rBase := player.GetBaseObject\nSetFunctionValue ({ask})\nend') for name, ask in ASKS.items()}


def portrait(name):
    """A picture of the character from behind, in third person."""
    do('ToggleFirstPerson 0', 'player.SetAngle X 0')
    time.sleep(1.5)
    say('picture', name=name, came=wire.sight(OUT / f'self-{name}.png'))
    do('ToggleFirstPerson 1')


def line_of(words):
    """The lines of all pages hang in one long list, and only those of this page show. So a line is found by its words, from the far end where the pages begin."""
    for number in range(LINES, -1, -1):
        line = f'{desk.FACE}/RSM_list_item:{number}'
        if wire.script(f'begin function {{}}\nSetFunctionValue (GetUIString "{line}/RSM_list_item_text/string")\nend') == words:
            return line
    raise RuntimeError(f'The face maker has no line {words}')


def choose(words):
    before = who()
    do(f'ClickMenuButton "{line_of(words)}"')
    time.sleep(1)
    now = who()
    return [what for what in now if now[what] != before[what]]


def made():
    """Opens the face maker at the desk, becomes an Asian woman with a face by chance, and says yes at the end."""
    desk.take_action('000A73')
    desk.require(wire.wait('race_menu', '1', 8), True, 'the face maker')
    time.sleep(1.5)
    for page, words in PAGES.items():
        if words:
            say('page', page=page, line=words, changed=choose(words))
        wire.sight(OUT / f'self-page-{page}.png')
        wire.script(NEXT)
        time.sleep(1)
    for _ in range(12):                                              # the game may ask more than once before it lets him go
        if wire.state().get('race_menu') == '0':
            return
        if wire.state().get('message') == '1':
            say('asked', buttons=buttons(), pressed=press('Yes'))
        time.sleep(1)
    wire.sight(OUT / 'self-stuck.png')
    raise RuntimeError('The face maker does not close')


def same(where, character):
    now = who()
    say(where, **now)
    if now != character:
        raise RuntimeError(f'Somebody else stands {where}: {now} instead of {character}')


def run(profile):
    person.asked_about(play, OUT)


def play():
    (OUT / 'self.txt').unlink(missing_ok=True)
    room.enter('FCVault')
    do('SetInCharGen 0', 'set GameHour to 13', person.NO_FALLS)
    first = who()
    say('before', **first)
    desk.identify()
    made()
    character = who()
    say('made', **character)
    if character == first:
        raise RuntimeError('The face maker changed nothing')
    portrait('vault')
    wire.order('console', f'cow FCBostonBlock {STREET[0] // 4096} {STREET[1] // 4096}')
    settled(STREET)
    put(STREET)
    same('in Boston', character)
    portrait('boston')
    wire.order('console', f'save {SAVE}')
    time.sleep(4)
    wire.order('console', f'load {SAVE}', 15)
    time.sleep(5)
    settled(STREET)
    same('after the save', character)
    say('complete', whole=True)
