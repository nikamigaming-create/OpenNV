"""Stands before a person of the cast in the running New Vegas, takes their picture by day and at home, and hears a line of theirs.

    bash local/bench/lane.sh 2 4 python -B -u worlds/cast/see.py <person> <finished Data folder> <our Data folder> <pictures> <line>

Start it from a terminal: a game that was started behind the scenes never comes up.
"""
import importlib
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'worlds/tests')]
import meet_old_worlds as meeting
from worlds.cast import scene as playing
from worlds.cast.mod import PLUGIN

flat, R = meeting.flat, meeting.R
MINUTES = 3.7
# Degrees round them, units away, width of the view in degrees, and how far below their eyes.
TALK, THREE_QUARTERS = ('talk', 0, 78, 36, 0), ('three-quarters', 38, 78, 36, 0)
MORE = ('hands', 12, 75, 52, 52), ('side', 88, 78, 36, 0), ('back', 180, 120, 62, 36), ('whole', 15, 170, 62, 46), ('close', -12, 56, 24, 0)
MOUTH = 62, 48, 26, 3
DAY = 10                                                                 # the hour of the pictures by day
MENUS, HUD = (1001, 1085), 1004                                          # the numbers of the game's menus, and the one that is always there
SITTER = '*FCCastSitter'                                                 # where the running game remembers who sits


class Sitting(meeting.Land):
    """The finished land with one person's new body laid over it."""

    def __init__(self, land, ours, *more):
        world = next(w for w in flat.WORLDS if (land/w.plugin).exists())
        super().__init__(world, land, MINUTES)
        self.mods = {'Cast': ours, **self.mods}
        self.plugins = [*self.plugins, PLUGIN, *more]

    def begin(self):
        """Into the Mojave. Sometimes a menu that shows nothing holds the game from the start: then it is named and shut."""
        try:
            super().begin()
        except SystemExit:
            held = self.shut_menus()
            print('a menu held the game:', held, flush=True)
            if not held:
                raise

    def open_menu(self):
        """What the game says is the number of the menu that stops the world."""
        return self.answer(f'''let iMenu := {MENUS[0]}
let iOpen := 0
while iMenu < {MENUS[1]}
    if eval (iMenu != {HUD}) && (MenuMode iMenu)
        let iOpen := iMenu
    endif
    let iMenu += 1
loop
SetFunctionValue iOpen''', 'int iMenu\nint iOpen')

    def shut_menus(self):
        shut = []
        while len(shut) < 5 and self.ask('MenuMode') == '1':
            shut.append(self.open_menu())
            self.run('CloseActiveMenu')
            time.sleep(1)
        return shut

    def about(self, person, lines):
        return self.answer(f'let rWho := player.AuxVarGetRef "{SITTER}"\n{lines}', 'ref rWho\nfloat fTurn')

    def ask_in(self, found):
        """From now on this one is meant: a line of a script that gives them."""
        return self.answer(f'let rWho := {found}\nplayer.AuxVarSetRef "{SITTER}" rWho\nSetFunctionValue (IsReference rWho)', 'ref rWho')

    def stand(self, person, turn, far, wide, below):
        """Before them at an angle, with the middle of the view so far below their eyes."""
        self.about(person, f'''let fTurn := rWho.GetAngle Z + {turn}
player.SetPos X (rWho.GetPos X + {far} * Sin fTurn)
player.SetPos Y (rWho.GetPos Y + {far} * Cos fTurn)
player.SetPos Z (rWho.GetPos Z - {below})
player.SetAngle Z (fTurn + 180)
player.SetAngle X 0
SetCameraFOV {wide}''')

    def pictures(self, person, folder, where, views):
        for title, *view in views:
            self.stand(person, *view)
            time.sleep(1.2)
            print(where, title, self.picture(folder/f'{where}-{title}.jpg'), flush=True)

    def by_day(self, person, who):
        """A twin of them in the morning sun, which they look into."""
        self.run(f'set GameHour to {DAY}')
        print('by day', self.ask_in(f'player.PlaceAtMe (GetFormFromMod "{who.LAND}" "{who.FORM & 0xffffff:06X}") 1 90 0'), flush=True)
        time.sleep(2.5)
        self.about(person, 'rWho.SetRestrained 1\nrWho.SetAngle Z 105')
        time.sleep(.5)

    def still(self, person):
        """They no longer turn after the player, so that one can walk round them."""
        self.about(person, 'rWho.SetRestrained 1')
        time.sleep(.5)

    def says(self, person, line, folder):
        """One line of theirs, seen from the side at three moments."""
        self.stand(person, *MOUTH)
        time.sleep(1.2)
        self.picture(folder/'mouth-shut.jpg')
        self.answer(f'let rWho := player.AuxVarGetRef "{SITTER}"\nlet rLine := GetFormFromMod "{playing.PLUGIN}" "{line:06X}"\nrWho.Say rLine 1', 'ref rWho\nref rLine')
        for number in range(3):
            time.sleep(.7)
            print('mouth', self.picture(folder/f'mouth-{number}.jpg'), flush=True)
        time.sleep(4)


def sitter(who, land):
    """The person's place in the land."""
    raw = (land/who.LAND).read_bytes()
    for tag, form, flags, at, size, where in R.records(raw, tops=(b'CELL', b'WRLD')):
        if tag == b'ACHR':
            said = dict(R.fields(R.body(raw, flags, at, size)))
            if R.ui(said[b'NAME']) == who.FORM:
                return meeting.Person(who.CELL, who.TITLE, f'{form & 0xffffff:06X}', R.struct.unpack_from('<3f', said[b'DATA']))
    raise SystemExit(f'{who.TITLE} stands nowhere')


def line_of(ours, said):
    """The number of a line that the scene's mod holds."""
    raw = (ours/playing.PLUGIN).read_bytes()
    for _, form, flags, at, size, _ in R.records(raw, tops=(b'DIAL',)):
        if R.text(dict(R.fields(R.body(raw, flags, at, size))).get(b'EDID', b'')) == said:
            return form & 0xffffff
    raise SystemExit(f'nobody says {said}')


def main(name, land, ours, pictures, said):
    who, land, ours, pictures = importlib.import_module(f'worlds.cast.{name}'), Path(land).resolve(), Path(ours).resolve(), Path(pictures)
    person = sitter(who, land)
    with Sitting(land, ours, playing.PLUGIN) as game:
        game.begin()
        game.console('tcl')
        game.console('tm')
        game.by_day(person, who)
        game.pictures(person, pictures, 'day', (TALK, THREE_QUARTERS))
        x, y, z = person.place
        print('arrived', game._jump(person.town, round(x + 60), round(y + 100), round(z)), flush=True)
        game.ask_in(f'GetFormFromMod "{who.LAND}" "{person.number}"')
        game.still(person)
        game.pictures(person, pictures, 'home', (TALK,))
        game.says(person, line_of(ours, said), pictures)
        game.pictures(person, pictures, 'home', (*MORE, THREE_QUARTERS))
        faults = meeting.WIRE/'faults.txt'
        print('faults:', faults.read_text() if faults.exists() else 'none', flush=True)
    (flat.GAME/meeting.HELD).unlink(missing_ok=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
