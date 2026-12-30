"""Walk up to people of the finished Fallout 1 and 2 lands in the running flat New Vegas, and see who answers.

    python worlds/tests/meet_old_worlds.py D:/code/OpenNV/local/worlds/built 15 [fallout-2] [map ...]

In each town the player is put in front of a few people and presses the key for talking, as a player does. The report says
for each of them whether a conversation opened, what could be answered, and whether they fight the player. A game that ends by
itself is started again and goes on with the next town. The last one stays open for the rest of the minutes, so that it can
be tried by hand through the wire; the file ``end`` in the wire's folder closes it.
Start it from a terminal of its own and through lane.sh: only one New Vegas at a time.
"""
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'worlds/tests')]
import flat_game as flat                                   # first: the game below takes this one, not its older twin
sys.path.append(str(ROOT/'mods/high-water/trials'))
from game import T4WVR, WIRE, Game
from worlds import home
from worlds.crosscountry import records as R

TALKING = '1009'                                           # the number of the conversation's menu
ANSWERS = 'DialogMenu/NOGLOW_BRANCH/DM_TopicList'
USE, FORWARD = 18, 17                                      # the keys E and W, by their scan codes
KEYS = T4WVR/'build/test-picture'                          # a plugin that gives the game the keys of the test and no others
HELD = 'FCTestKeys.txt'                                    # where it reads them, in the game's folder
SIDES = ((0, 110), (110, 0), (0, -110), (-110, 0))         # where to stand, from the person, in game units
EACH_TOWN = 4                                              # people asked in one town
SETTLE = 6                                                 # seconds a town gets to load its people
CLOSING = 45                                               # seconds kept for the end
GAME_NEEDS = 90                                            # seconds a start of the game takes until somebody can be asked
STARTERS = ('', 'Town')                                    # the land's own scripts, which only a loaded save starts by itself


@dataclass(frozen=True)
class Person:
    town: str
    name: str
    number: str
    place: tuple


def people(plugin, key):
    """Everybody of ours who stands in the land, by town."""
    raw, names, towns = plugin.read_bytes(), {}, {}
    said = lambda flags, at, size: dict(R.fields(R.body(raw, flags, at, size)))
    for _, form, flags, at, size, _ in R.records(raw, tops=(b'NPC_',)):
        fields = said(flags, at, size)
        if b'EDID' in fields:
            names[form] = R.text(fields[b'EDID']), R.text(fields.get(b'FULL', b''))
    for tag, form, flags, at, size, _ in R.records(raw, tops=(b'WRLD',)):
        if tag != b'ACHR' or flags & 0x800:                # not there yet
            continue
        fields = said(flags, at, size)
        maker, name = names.get(R.ui(fields[b'NAME']), ('', ''))
        if found := re.match(rf'{key}_(\w+)_\d+$', maker):
            towns.setdefault(found[1], []).append(Person(found[1], name, f'{form & 0xffffff:06X}', R.struct.unpack_from('<3f', fields[b'DATA'])))
    return towns


def chosen(folk):
    """A few with different names: they are the ones who had something of their own to say."""
    different = {p.name: p for p in reversed(folk)}
    return sorted(different.values(), key=lambda p: sum(q.name == p.name for q in folk))[:EACH_TOWN]


class Land(Game):
    def __init__(self, world, folder, minutes):
        super().__init__({world.title: folder, 'Keys': KEYS}, [world.plugin], minutes, size=(1280, 720))
        self.world = world
        flat.HOME = home.WORK/'old-worlds-game'

    def begin(self, unhurt=True):
        """Into the Mojave, with the land's own scripts running. ``unhurt``: nothing can hurt the player."""
        self.enter(*flat.GOODSPRINGS)
        if unhurt:
            self.console('tgm')                            # some towns shoot at sight, and this test is about talking
        stem = Path(self.world.plugin).stem
        for part in STARTERS:
            self.run(f'RunBatchScript "Data/NVSE/plugins/scripts/ln_{stem}{part}.txt"')
        before = self.number('player.GetPos Y'), self.number('player.GetPos X')
        self.press(FORWARD, 1.5)
        after = self.number('player.GetPos Y'), self.number('player.GetPos X')
        if max(abs(a-b) for a, b in zip(before, after)) < 50:
            raise SystemExit('The keys do not reach the game')

    def go(self, place):
        """To another town. A jump inside one land would leave the ground there unloaded, so it goes by way of the Mojave."""
        self.close_messages(quiet=1)
        self._jump(*flat.GOODSPRINGS)
        self.close_messages(quiet=1)
        arrived = self._jump(self.world.key, *(round(v) for v in place))
        time.sleep(SETTLE)
        self.close_messages(quiet=1)
        return arrived

    def about(self, person, lines):
        """Lines of a script about one person, who is called rWho in them."""
        return self.answer(f'let rWho := GetFormFromMod "{self.world.plugin}" "{person.number}"\n{lines}', 'ref rWho\nfloat fTurn')

    def face(self, person):
        """Stands in front of somebody and looks at them. Says whether the game's own cross is on them."""
        for east, north in SIDES:
            self.about(person, f'player.MoveTo rWho {east} {north} 0')
            time.sleep(.6)
            self.about(person, 'let fTurn := player.GetAngle Z + player.GetHeadingAngle rWho\nplayer.SetAngle Z fTurn\nplayer.SetAngle X 0')
            time.sleep(.4)
            if self.about(person, 'SetFunctionValue (GetCrosshairRef == rWho)') == '1':
                return True
        return False

    def press(self, key, seconds=.3):
        for held in (key, 0):
            fresh = flat.GAME/(HELD+'.new')
            fresh.write_text(f'{held} 0')
            fresh.replace(flat.GAME/HELD)
            time.sleep(seconds)

    def talking(self):
        return self.ask(f'MenuMode {TALKING}') == '1'

    def lines(self):
        """What the player can say now, from the top of the list down, with the place of each in the menu."""
        said = [(n, self.ask(f'GetUIString "{ANSWERS}/*:{n}/string"')) for n in range(9)]
        return [(n, line) for n, line in reversed(said) if len(line.strip(' 0.')) > 2]

    def answers(self):
        return [line for _, line in self.lines()]

    def choose(self):
        """Clicks on the first answer. Says whether there was one."""
        lines = self.lines()
        if lines:
            self.run(f'ClickMenuButton "{ANSWERS}/*:{lines[0][0]}"')
        return bool(lines)

    def meet(self, person, pictures):
        """One line of the report about one person."""
        there = self.about(person, 'SetFunctionValue (rWho.GetDead + 2 * rWho.GetDisabled)')
        faced = self.face(person)
        self.press(USE)
        time.sleep(.8)
        self.picture(pictures/f'{person.town}-{person.number}.jpg')
        opened = self.until(self.talking, 2)
        fights = self.about(person, 'SetFunctionValue (rWho.GetCombatTarget == player)') == '1'
        print(f'MEET {person.town} {person.name} {person.number} alive={there == "0"} faced={faced} talks={opened} fights={fights}', flush=True)
        if opened:
            self.until(self.answers, 12)                   # they say their first words before one can answer
            self.picture(pictures/f'{person.town}-{person.number}-answers.jpg')
            print('  answers', self.answers(), flush=True)
            if self.choose():
                time.sleep(2)
                self.picture(pictures/f'{person.town}-{person.number}-next.jpg')
                self.until(self.answers, 12)
                print('  and then', self.answers() if self.talking() else 'the talk is over', flush=True)
            self.run('CloseActiveMenu')
            time.sleep(1)
        return opened


def visit(game, folk, pictures):
    asked = chosen(folk)
    arrived = game.go(asked[0].place)
    met = [game.meet(p, pictures) for p in asked]
    print(f'TOWN {folk[0].town} arrived={arrived} asked={len(met)} talked={sum(met)}', flush=True)


def main():
    mods, minutes = Path(sys.argv[1]).resolve(), float(sys.argv[2])
    world = flat.WORLDS['fallout-2' in sys.argv]
    wanted = [a for a in sys.argv[3:] if a != 'fallout-2']
    towns = people(mods/world.title/world.plugin, world.key)
    pictures = WIRE.parent/'met'
    end = time.time()+minutes*60
    left = [t for t in wanted or towns]
    while time.time() < end-CLOSING-GAME_NEEDS:
        with Land(world, mods/world.title, (end-time.time())/60) as game:
            try:
                game.begin()
                while left and time.time() < end-CLOSING:
                    visit(game, towns[left.pop(0)], pictures)
                while time.time() < end-CLOSING and game.runs() and not (WIRE/'end').exists():
                    time.sleep(1)
            except SystemExit as why:
                print('STOPPED', why, flush=True)
            faults = WIRE/'faults.txt'
            print('closing', faults.read_text() if faults.exists() else 'no faults', flush=True)
            if not left:
                break
    print('not visited', left, flush=True)
    (flat.GAME/HELD).unlink(missing_ok=True)


if __name__ == '__main__':
    main()
