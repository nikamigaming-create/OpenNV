"""Play quests of the finished Fallout 1 and 2 lands from the first word to the last, in the running flat New Vegas.

    python worlds/tests/play-old-quests.py .../built-next/fallout-1/Data 4 water

The number is how many minutes the game gets, the names after it are the stories. A story goes from room to room through the
doors and lifts that are really there, touches things with the key for using, answers boxes, and talks its way to what it
wants: in a conversation it takes the answer from which the fewest steps lead to that. Nothing is ever set by the test.
What it shortens it says: the player is put before each door and each person instead of walking there, and gets what it calls a
helping hand. Start it from a terminal of its own and through lane.sh: only one New Vegas at a time.
"""
import math
import re
import sys
import time
from collections import deque
from pathlib import Path

from meet_old_worlds import HELD, SIDES, USE, Land, Person, flat, home
from old_world_plugin import AWAY, Plugin
from worlds.classic import quests
from worlds.classic.target import sources
from worlds.crosscountry import records as R

BUTTONS = 'MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_ButtonList'
TURNS = 30                                                 # answers after which a conversation leads nowhere
TRIES = 12                                                 # how often somebody tries something that needs luck
SOMEBODY = ('Strength', 'Perception', 'Endurance', 'Charisma', 'Intelligence', 'Agility', 'Luck')
ABLE = 8                                                   # each of the seven, for the test's player
SKILLED = 80                                               # and every skill that a story needs
FAR = 9999
TOGETHER = 40                                              # scripts that the game is asked about in one go


class Story(Land):
    """One land with one player in it who does what the old quests ask for."""

    def __init__(self, data, minutes, pictures):
        plugin = Plugin(data)
        world = next(w for w in flat.WORLDS if w.plugin == plugin.file.name)
        super().__init__(world, data, minutes)
        flat.HOME = home.WORK/'old-quests-game'
        self.read_story(data, plugin, pictures, flat.GOODSPRINGS)

    def read_story(self, data, plugin, pictures, return_point):
        """Read the same runtime data under either launcher, without touching a profile."""
        self.return_point = return_point
        self.scripts = Path(data)/'NVSE/user_defined_functions'
        self.plugin, self.pictures, self.shots, self.faults, self.helped = plugin, pictures, 0, [], []
        self.base = {ref: base for ref, base, _, _ in plugin.placed}
        self.cell = {ref: cell for ref, _, cell, _ in plugin.placed}
        self.rooms = {name: form for form, name in plugin.names.items() if form in plugin.cells and plugin.cells[form]}
        self.here = None
        self.inventory_forms = {}

    # ---- what the test says
    def check(self, words, true):
        print(f'{"fine " if true else "FAULT"} {words}', flush=True)
        if not true:
            self.faults.append(words)
        return true

    def help(self, words):
        print('      HELPED:', words, flush=True)
        self.helped.append(words)

    def shot(self, name):
        self.shots += 1
        self.picture(self.pictures/f'{self.shots:02}-{name}.jpg')

    # ---- names
    def form(self, number):
        return f'GetFormFromMod "{self.world.plugin}" "{number & 0xffffff:06X}"'

    def person(self, script):
        """Whoever has an old script, first of all those who are there from the beginning."""
        who = self.plugin.speakers(script)
        refs = [(flags & AWAY, ref) for ref, base, _, flags in self.plugin.placed if who & {base, *self.plugin.sides.get(base, ())}]
        return min(refs)[1]

    def thing(self, script):
        """What stands somewhere and has an old script."""
        return next(ref for ref, base, _, _ in self.plugin.placed if self.plugin.names.get(base, '').endswith('_' + script))

    def said(self, ref):
        return Person('', '', f'{ref & 0xffffff:06X}', ())

    def value(self, name):
        return self.number(self.world.key + name)

    def has(self, item):
        # New Vegas discards editor IDs for loose items. Use the same
        # plugin/form pair that the campaign uses for its own checks.
        if item in self.plugin.numbers:
            lookup = self.form(self.plugin.numbers[item])
        else:
            lookup = self.inventory_forms[item]
        result = self.answer(f'let rItem := {lookup}\nSetFunctionValue (player.GetItemCount rItem)', 'ref rItem')
        return int(float(result))

    # ---- ways
    def way(self, goal):
        """The doors and lifts from here to a room, or to the land with nothing as ``goal``."""
        found, todo = {self.here: ()}, deque([self.here])
        while todo:
            cell = todo.popleft()
            if cell == goal or goal is None and not self.plugin.cells.get(cell):
                return found[cell]
            for step, there in self.steps(cell):
                if there not in found:
                    found[there] = (*found[cell], step)
                    todo.append(there)
        raise SystemExit(f'No way from {self.plugin.names.get(self.here, "the land")} to {self.plugin.names.get(goal, "the land")}')

    def steps(self, cell):
        for door, (own, other) in self.plugin.doors.items():
            if own == cell and other in self.plugin.doors:
                yield ('door', door), self.plugin.doors[other][0]
        calls = {name: ref for ref, name in self.plugin.names.items() if ref in self.cell and re.fullmatch(rf'{self.world.key}Lift\d+[a-z]\w*(?<!Out)', name)}
        lines = {name: re.match(r'\w+?Lift\d+', name)[0] for name in calls}
        for name, ref in calls.items():
            if self.cell[ref] == cell:
                for other, place in calls.items():
                    if other != name and lines[other] == lines[name]:
                        yield ('lift', ref, self.plugin.titles.get(self.cell[place], "Entrance")), self.cell[place]

    def go_in(self, room):
        """To a room, through everything that lies between. From the land every door on it counts as near."""
        if self.here is None or not self.plugin.cells.get(self.here):
            self.here = next(cell for cell, _ in self.plugin.doors.values() if not self.plugin.cells.get(cell))
        goal = self.rooms[self.world.key + room] if room else None
        for step in self.way(goal):
            self.through(*step)
        return self.check(f'the way leads to {room or "the land"}', self.inside(goal))

    def through(self, kind, ref, floor=''):
        self.awake()
        if kind == 'door':
            self.put_at(ref, 'player.MoveTo rWho')
            there = self.plugin.doors[self.plugin.doors[ref][1]][0]
            self.awake()
            if not self.inside(there):
                self.help(f'door {ref & 0xffffff:06x} activated beside the player by script')
                self.about(self.said(ref), 'rWho.Activate player 1')
        else:
            self.use(ref, floor)
            there = next(cell for step, cell in self.steps(self.cell[ref]) if step == (kind, ref, floor))
        if not self.until(lambda: self.inside(there), 20):
            self.shot('missed-' + kind)
            raise RuntimeError(f'{kind} {ref & 0xffffff:06x} never reached {self.plugin.names.get(there, "the land")}, '
                               f'menu {self.ask("GetActiveMenuMode")}, state {self.state()}')
        self.settled()
        self.here = there
        print(f'      {kind} {ref & 0xffffff:06x} to {self.plugin.titles.get(there) or "the land"}: {self.inside(there)}', flush=True)

    def inside(self, cell):
        if not self.plugin.cells.get(cell):
            return self.ask(f'player.GetInWorldspace {self.world.key}') == '1'
        return self.answer(f'let rRoom := {self.form(cell)}\nlet iIs := player.GetParentCell == rRoom\nSetFunctionValue iIs', 'ref rRoom\nint iIs') == '1'

    def settled(self):
        if not self.until(lambda: self.alive() and self.state().get('loading') == '0', 40):
            raise RuntimeError('The land did not finish loading')
        time.sleep(1.5)

    def begin_at(self, ref):
        """Puts the player on the land beside something that stands there."""
        self.put_at(ref, 'player.MoveTo rWho 0 150 20')
        self.here = self.cell[ref]

    def put_at(self, ref, how):
        """Load the exterior first. A nonpersistent reference cannot bring us to an unloaded town."""
        cell = self.cell[ref]
        if not self.plugin.cells.get(cell):
            x, y, z = self.plugin.positions[ref]
            inside = self.inside(cell)
            state = self.state()
            if not inside or math.hypot(float(state['x']) - x, float(state['y']) - y) > 4096:
                if inside and not self._jump(*self.return_point):
                    raise RuntimeError('Failed to leave the old land before changing towns')
                if not self._jump(self.world.key, round(x), round(y + 150), round(z + 50)) or not self.inside(cell):
                    raise RuntimeError(f'Failed to load {self.world.key} beside {ref:08X}')
        if self.about(self.said(ref), 'SetFunctionValue (IsReference rWho)') != '1':
            raise RuntimeError(f'Unresolved reference {ref:08X} in {self.state()}')
        self.about(self.said(ref), how)
        self.settled()
        if not self.inside(cell):
            raise RuntimeError(f'Wrong cell after approaching {ref:08X}')
        self.help(f'the player was put at {self.plugin.names.get(self.base[ref], "")} {ref & 0xffffff:06x} in {self.plugin.titles.get(cell) or "the land"} instead of walking there')

    # ---- deeds
    def use(self, ref, *words):
        """Touches something with the key for it, and gives these answers to the boxes that follow."""
        faced = self.aim_at(ref)
        # XP can open a level screen during the approach, after a floor
        # change or a quest reward. Finish spending it before pressing Use.
        if self.ask('GetActiveMenuMode') == '1027':
            self.awake()
            faced = self.aim_at(ref)
        if faced:
            self.press(USE)
        asks = lambda: self.state().get('message') == '1'
        if words and not self.until(asks, 3):
            if self.ask('GetActiveMenuMode') == '1027':
                self.awake()
                if self.aim_at(ref):
                    self.press(USE)
        if words and not self.until(asks, 2):
            self.awake()
            self.help(f'{ref & 0xffffff:06x} was used by a script (under the cross: {faced})')
            self.about(self.said(ref), 'rWho.Activate player 1')
        for word in words:
            if not self.check(f'a box comes that offers "{word}"', self.until(asks, 5)):
                return False
            time.sleep(.6)
            rows = [self.ask(f'GetUIString "{BUTTONS}/*:{n}/ListItemText/string"').strip() or self.ask(f'GetUIString "{BUTTONS}/*:{n}/string"').strip() for n in range(8)]
            row = next((n for n, said in enumerate(rows) if word in said), None)
            self.shot('box-' + re.sub(r'\W+', '-', word))
            if not self.check(f'the box has "{word}": {[r for r in rows if len(r) > 2]}', row is not None):
                self.run('CloseActiveMenu')
                return False
            self.run(f'ClickMenuButton "{BUTTONS}/*:{row}"')
            time.sleep(1)
        return True

    def near(self, ref):
        """Stands before something and looks at it. Says whether the cross is on it."""
        self.help(f'the player was put before {self.plugin.names.get(self.base[ref], "")} {ref & 0xffffff:06x} and turned to it')
        return self.face(self.said(ref))

    def pick_up(self, item):
        """Takes something that lies in this room and that New Vegas calls ``item``."""
        number = next(form for form, row in next(sources()).named(b'MISC') if R.text(dict(row).get(b'EDID', b'')) == item)
        self.inventory_forms[item] = f'GetFormFromMod "FalloutNV.esm" "{number:06X}"'
        ref = next(ref for ref, base, cell, _ in self.plugin.placed if cell == self.here and base == number)
        before = self.has(item)
        # A combatant can break the line of sight between the reticle check
        # and the key. Verify the inventory before attempting a second press.
        for _ in range(2):
            if not self.aim_at(ref):
                continue
            self.press(USE)
            if self.until(lambda: self.has(item) > before, 2):
                return self.check(f'the player has picked up {item}', True)
            if self.state().get('any_menu') == '1':
                self.awake()
                if self.has(item) > before:
                    return self.check(f'the player has picked up {item}', True)
        self.shot('missed-pickup')
        return self.check(f'the player has picked up {item}', False)

    def aim_at(self, ref):
        """Try clear approaches at the object's height, checking the actual reticle."""
        def run(lines):
            return self.about(self.said(ref), lines)
        self.help(f'the player was positioned near {ref & 0xffffff:06x} for the activation key')
        if run('SetFunctionValue (IsReference rWho)') != '1':
            raise RuntimeError(f'Could not resolve {ref:08X}')
        for east, north in SIDES:
            if self.ask('player.GetDead') != '0':
                raise RuntimeError('Player died while approaching the target')
            run(f'player.MoveTo rWho {east} {north} 0')
            time.sleep(.25)
            for height in (4, 28, 56, 90):
                # Read the three offsets, yaw and pitch in a single game
                # frame. Enemies can move the player during a second round trip.
                self.answer(f'''let rWho := GetFormFromMod "{self.world.plugin}" "{self.said(ref).number}"
let fX := (player.GetPos X) - (rWho.GetPos X)
let fY := (player.GetPos Y) - (rWho.GetPos Y)
let fDown := (player.GetPos Z) - (rWho.GetPos Z) + {117 - height}
let fPitch := 57.29578 * (ATan2 fDown (sqrt (fX * fX + fY * fY)))
player.SetAngle Z ((player.GetAngle Z) + (player.GetHeadingAngle rWho))
player.SetAngle X fPitch
SetFunctionValue 1''', 'ref rWho\nfloat fX\nfloat fY\nfloat fDown\nfloat fPitch')
                time.sleep(.12)
                if run('SetFunctionValue (GetCrosshairRef == rWho)') == '1':
                    return True
        return False

    def visit(self, script):
        """To somebody, wherever they are: beside them on the land, or through every door and lift to their room."""
        ref = self.person(script)
        cell = self.cell[ref]
        if self.plugin.cells.get(cell):
            self.go_in(self.plugin.names[cell].removeprefix(self.world.key))
        else:
            self.begin_at(ref)

    def talk(self, script, goal, value):
        """Talks to somebody until a number of the old world is what it should be."""
        ref = self.person(script)
        far = self.distances(script, self.plugin.numbers[self.world.key + goal], value)
        if not self.check(f'aimed at {script}', self.near(ref)):
            self.shot(f'missed-{script}')
            return False
        self.press(USE)
        if not self.check(f'{script} talks', self.until(self.talking, 4)):
            self.shot(f'silent-{script}')
            return False
        for turn in range(TURNS):
            if self.value(goal) == value or not self.until(self.lines, 15):
                break
            lines = self.lines()
            if turn == 0:
                self.shot(f'talk-{script}')
            row, words = min(lines, key=lambda line: far.get(line[1].strip(), FAR))
            print(f'      {script}: "{words[:70]}" of {len(lines)}, {far.get(words.strip(), "no way known")} from the end', flush=True)
            self.reply(row, lines)
            if not self.talking():
                break
        if self.talking():
            self.until(lambda: not self.talking() or self.lines(), 18)
        if self.talking():
            options = self.lines()
            leave = next((n for n, words in options if re.search(r'\b(?:bye|goodbye|farewell)\b', words, re.I)), None)
            if leave is not None:
                self.reply(leave, options)
            else:
                self.run('CloseActiveMenu')
        if self.ask('GetActiveMenuMode') == '1027':
            self.awake()
        if not self.until(lambda: self.state().get('any_menu') == '0', 12):
            self.shot('after-talk-' + script)
            raise RuntimeError(f'Active menu {self.ask("GetActiveMenuMode")} after {script}, '
                               f'talking {self.talking()}, remaining {self.lines()}')
        return self.check(f'{script}: {goal} is {self.value(goal):.0f} and should be {value}', self.value(goal) == value)

    def reply(self, row, current):
        """The old topic list stays visible during part of a spoken response."""
        if self.run(f'ClickMenuButton "DialogMenu/NOGLOW_BRANCH/DM_TopicList/*:{row}"') != '1':
            raise RuntimeError(f'Failed to choose reply {row}')
        time.sleep(.55)
        self.until(lambda: not self.talking() or self.lines() != current, 15)

    def distances(self, script, variable, value):
        """How many answers lie between each thing one can say and the change that is wanted: {words: steps}."""
        who, far = self.plugin.speakers(script), {}
        mine = [one for one in self.plugin.operators if who & set(one.who) and one.after is not None]
        near = {one.after for one in mine if any(form == variable and total == value for form, total in one.sets)}
        for steps in range(TURNS):
            fresh = near - set(far)
            far.update(dict.fromkeys(fresh, steps))
            near = {one.after for one in mine if set(one.offers) & fresh}
        return {self.plugin.topics[topic].strip(): steps for topic, steps in far.items()}

    def able(self, *skills):
        """The player whom the test brings along: clever enough for the old game's rolls."""
        self.run('\n'.join([*(f'player.SetAV {name} {ABLE}' for name in SOMEBODY), *(f'player.SetAV {name} {SKILLED}' for name in skills)]))
        self.help(f'the player has {ABLE} in each of the seven and {SKILLED} in {", ".join(skills)}')

    def journal(self, variable, state):
        """Whether the Pip-Boy lists the task of a number, or has crossed it out. ``state``: Displayed or Completed."""
        towns = quests.tasks('fallout-' + self.world.key[-1]).values()
        quest, goal, words = next((n, at, row[0]) for n, rows in enumerate(towns) for at, row in enumerate(rows, 1) if row[1] == variable)
        lookup = self.form(self.plugin.numbers[f'{self.world.key}Quest{quest:02}'])
        ask = f'let rTask := {lookup}\nSetFunctionValue (GetObjective{state} rTask {goal * 10})'
        start = self.value('QuestTurn')
        # Rewards can open the skill screen a few frames after the last
        # line of dialogue. The town's quest callbacks pause in menus.
        def updated():
            if self.state().get('any_menu') == '1' and self.ask('GetActiveMenuMode') == '1027':
                self.awake()
            return self.answer(ask, 'ref rTask') == '1'

        result = self.until(updated, 70)
        if not result:
            print('Classic journal', lookup, goal * 10, self.answer(ask, 'ref rTask'),
                  'turn', start, self.value('QuestTurn'), 'menu', self.ask('GetActiveMenuMode'), flush=True)
        return self.check(f'the Pip-Boy has "{words}" as {state.lower()}', result)


def compiled(s):
    """The game itself compiles every script of the land. One word it does not know stops a whole script."""
    names = sorted(path.relative_to(s.scripts).as_posix() for path in s.scripts.glob('FCWorlds/*.txt'))
    if not names:
        raise RuntimeError('No scripts to compile')
    for at in range(0, len(names), TOGETHER):
        part = names[at:at + TOGETHER]
        looks = ''.join(f'let rCall := CompileScript "{name}"\nif eval !(IsFormValid rCall)\nlet sBad := sBad + "{n} "\nendif\n' for n, name in enumerate(part))
        bad = s.answer(f'let sBad := " "\n{looks}SetFunctionValue sBad', 'ref rCall\nstring_var sBad')
        if bad == 'no answer':
            raise SystemExit(f'the game does not answer about {part[0]} and those after it')
        if at % (10 * TOGETHER) == 0 or at + len(part) == len(names):
            print('Classic compiled through', at + len(part), 'of', len(names), flush=True)
        for n in bad.split():
            s.check(f'{part[int(n)]} compiles', False)
    print('     ', len(names), 'scripts looked at', flush=True)


def water(s):
    """Fallout 1: the task from the water merchant, the pump and the chip of Necropolis, and the chip to the Overseer."""
    s.able('Repair', 'Science', 'Speech')
    if s.run('let rCash := GetFormFromMod "FalloutNV.esm" "00000F"\nplayer.AddItem rCash 3000', 'ref rCash') != '1':
        raise RuntimeError('Failed to prepare the caravan fare')
    s.help('the player has 3000 caps, since a water caravan costs money')
    pump, computer = s.thing('nh2opump'), s.thing('nh2ocomp')
    s.visit('mstmerch')
    s.talk('mstmerch', 'G101', 1)
    s.journal(101, 'Displayed')
    s.go_in('watrshdL0')
    if not s.pick_up('ScrapElectronics'):
        raise RuntimeError('The player could not take the parts in the sewer')
    s.go_in(None)
    for _ in range(TRIES):
        if s.value('G31') == 2 or not s.has('ScrapElectronics'):
            break
        s.use(pump, 'Use: ')
        s.close_messages(1)
    s.shot('pump')
    s.check('the pump of Necropolis runs', s.value('G31') == 2)
    s.go_in('vaultnecL2')
    for _ in range(TRIES):
        if s.value('G30') == 1:
            break
        s.use(computer, 'Use it')
    s.shot('computer')
    s.check('the vault computer released the chip', s.value('G30') == 1)
    s.check('the player has the water chip', s.has('FCF1Ware055') == 1)
    s.go_in(None)
    s.visit('over')
    s.talk('over', 'G101', 2)
    s.journal(101, 'Completed')
    s.shot('chip-delivered')


STORIES = {'FCF1': {'scripts': compiled, 'water': water}, 'FCF2': {'scripts': compiled}}


def main():
    data, minutes, names = Path(sys.argv[1]).resolve(), float(sys.argv[2]), sys.argv[3:]
    pictures = home.WORK/'old-quests-played'
    for old in pictures.glob('*.jpg'):
        old.unlink()
    with Story(data, minutes, pictures) as game:
        stories = STORIES[game.world.key]
        try:
            game.begin(unhurt=False)
            for name in names:
                print('STORY', name, '|', stories[name].__doc__, flush=True)
                stories[name](game)
        except SystemExit as why:
            game.check(f'stopped: {why}', False)
        print('DONE', 'faults:', game.faults or 'none', '| helped', len(game.helped), 'times', flush=True)
    (flat.GAME/HELD).unlink(missing_ok=True)
    return not game.faults


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
