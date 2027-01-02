"""Play one mission of the finished Fallout Tactics land from the first word to the last, in the running flat game.

    python worlds/tests/play-tactics-land.py D:/.../built-tactics 1 3.6
    python worlds/tests/play-tactics-land.py D:/.../built-tactics 1 7 --lines

The first number is the mission, the second how many minutes the game gets. Boxes are clicked and people are spoken to with the
key for talking. The player walks to the places the goals name and to the way out. Some things are shortened, and the GOAL lines say
for each goal which: the player is put beside whoever they speak to or fight, a leader whom the squad has not killed on order after
a while is killed by a script, and whoever does not come along on foot is put beside the player. Pictures go to ``played``, the views of ``walk-tactics-land`` among them.
Start it from a terminal of its own and through lane.sh: only one New Vegas at a time.
"""
import argparse
import ctypes
import importlib
import json
import math
import shutil
import sys
import time
from pathlib import Path

from meet_old_worlds import FORWARD, HELD, USE, Land, flat, home
import numpy as np
import psutil
import soundfile
from tactics_route import Routes, surfaces
from worlds.tactics import play, squad
from worlds.tactics.build import BLOCK, PLUGIN, TITLE, WORLD
from worlds.tactics.tales import TALES, Bring, Flag, Kill, Line, Reach
from worlds.crosscountry import records as R

BUTTONS = 'MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_ButtonList'
QUESTS = 0xc00
KERNEL = ctypes.WinDLL('kernel32')
KERNEL.OpenProcess.restype = ctypes.c_void_p
RUNNING = 259                              # what Windows answers for a program that has not ended
AROUND = .4                                # minutes that go by before the game starts and after it ends
FIGHT = 40                                 # seconds the squad gets to kill the leaders of a mission
VIEWS = importlib.import_module('walk-tactics-land').VIEWS


def talking_spots(triangles, feet):
    """Up to three ways to stand beside somebody, with room on their floor for both feet."""
    near = triangles - feet
    near = near[((near.min(1) < (140, 140, 32)) & (near.max(1) > (-140, -140, -32))).all(1)]
    rim = np.arange(8) * math.pi / 4
    foot = np.vstack(([0, 0], 20 * np.column_stack((np.cos(rim), np.sin(rim)))))
    choices = []
    for distance in (95, 72, 115):
        for angle in np.arange(16) * math.pi / 8:
            at = distance * np.array([math.cos(angle), math.sin(angle)])
            # The footprint and the way up to the speaker must all lie on paths.
            points = np.vstack((foot + at, at * np.arange(.25, 1, .125)[:, None]))
            x, y = (near[None, :, :, :2] - points[:, None, None, :]).transpose(3, 0, 1, 2)
            area = x * np.roll(y, -1, 2) - y * np.roll(x, -1, 2)
            inside = (area.min(2) >= -.01) | (area.max(2) <= .01)
            height = (area * np.roll(near[:, :, 2], 1, 1)).sum(2)
            level = np.abs(height) < 32 * np.abs(area.sum(2))
            if (inside & level).any(1).all(): choices.append(at)
    used = []
    while choices and len(used) < 3:
        best = max(choices, key=lambda at: min((np.linalg.norm(at - old) for old in used), default=0))
        used.append(best)
        choices = [at for at in choices if np.linalg.norm(at - best) > 24]
    return used


class Missions(Land):
    def __init__(self, built, land, minutes):
        super().__init__(flat.World(TITLE, PLUGIN, 'FCT'), built / 'Data', minutes)
        flat.HOME = home.WORK / 'tactics-game'
        self.read_mission(built, land)
        self.pictures.mkdir(exist_ok=True)
        for old in self.pictures.glob(f'{land}-*'): old.unlink()

    def read_mission(self, built, land, recordings=None):
        """Read only the mission script, actors and the land's own travel graph."""
        self.places = json.loads((built / 'built.json').read_text())
        self.recordings = recordings or built / 'voices'
        self.pictures, self.faults, self.shots = built / 'played', [], 0
        self.built, self.land, self.tale = built, land, TALES[f'mission{land:02}']
        self.routes = Routes(surfaces(built / 'Data' / PLUGIN, land))
        self.refs, self.how, self.heard = {}, {}, []
        self.spoken = json.loads((built / 'lines.json').read_text(encoding='utf8'))
        raw = (built / 'Data' / PLUGIN).read_bytes()
        self.exits = {}                    # a door of every house, by the cell it leads out of
        for tag, form, flags, at, size, where in R.records(raw, tops=(b'WRLD', b'CELL')):
            if tag == b'REFR' and where[0][1] == b'CELL' and b'XTEL' in dict(R.fields(R.body(raw, flags, at, size))): self.exits[R.ui(where[-1][1]) & 0xffffff] = form & 0xffffff
            if tag == b'ACHR': self.refs[R.text(dict(R.fields(R.body(raw, flags, at, size))).get(b'EDID', b''))] = f'{form & 0xffffff:06x}'

    def check(self, words, true):
        print(f'{"fine " if true else "FAULT"} {words}', flush=True)
        if not true: self.faults.append(words)

    def enter(self, *place):
        """Keeps a hand on the game's process from the start, so that it can still say how it ended once it is gone."""
        super().enter(*place)
        self.process = ctypes.c_void_p(KERNEL.OpenProcess(0x1000, False, int(self.state()['process'])))

    def ending(self):
        """How the game ended: C0000005 is a crash, 0 an ordinary end, 1 somebody who closed it."""
        if not getattr(self, 'process', None): return 'nobody held its process'
        code = ctypes.c_ulong()
        KERNEL.GetExitCodeProcess(self.process, ctypes.byref(code))
        return 'still running' if code.value == RUNNING else f'ended with {code.value:08X}'

    def memory(self):
        """The game is a program of 32 bits: how much of the room it can ever have is taken, in millions of bytes."""
        try: used = psutil.Process(int(self.state()['process'])).memory_info()
        except (KeyError, ValueError, psutil.Error): return 'gone'
        return f'{used.private >> 20} private, {used.rss >> 20} in use'

    def shot(self, name):
        self.shots += 1
        print(f'      picture {name}: memory {self.memory()}', flush=True)
        self.picture(self.pictures / f'{self.land}-{self.shots:02}-{name}.jpg')

    def flag(self, name): return float(self.ask(name) or 0)
    def goal(self, land, number, what='Completed'):
        return self.answer(f'let rQuest := {self.form(land, QUESTS)}\nlet iIs := GetObjective{what} rQuest {number}\nSetFunctionValue iIs', 'ref rQuest\nint iIs') == '1'
    @staticmethod
    def form(land, number): return f'GetFormFromMod "{PLUGIN}" "{land * 0x40000 + number:06x}"'

    def journal(self, land):
        goals = [goal.number for goal in TALES[f'mission{land:02}'].goals]
        print('      journal: shown', [n for n in goals if self.goal(land, n, 'Displayed')], 'done', [n for n in goals if self.goal(land, n)], flush=True)

    def members(self):
        return [n for n in range(5) if self.answer(f'let rWho := player.AuxVarGetRef "_FCSquad" {n}\nif eval IsReference rWho\nif eval (rWho.GetDistance player) < 2500\nSetFunctionValue 1\nendif\nendif', 'ref rWho') == '1']

    def box(self, name, press, seconds=25):
        """Waits for a box, takes its picture, and presses the button that says ``press``."""
        if not self.until(lambda: self.state().get('message') == '1', seconds): return self.check(f'the box "{name}" comes', False)
        time.sleep(1)
        self.shot(name)
        words = []
        for n in range(6):
            said = self.ask(f'GetUIString "{BUTTONS}/*:{n}/string"').strip()
            words.append(said or self.ask(f'GetUIString "{BUTTONS}/*:{n}/ListItemText/string"').strip())
        row = next((n for n, said in enumerate(words) if press in said), None)
        self.check(f'the box "{name}" has the button "{press}": {[w for w in words if len(w) > 2]}', row is not None)
        self.run(f'ClickMenuButton "{BUTTONS}/*:{row or 0}"')
        time.sleep(1.5)

    def about(self, person, lines):
        """Lines of a script about one person, who is called rWho in them."""
        return self.answer(f'let rWho := GetFormFromMod "{PLUGIN}" "{person.number}"\n{lines}', 'ref rWho\nref rBase\nref rCall\nint iGiven\nfloat fTurn\nstring_var sSaid')

    def who(self, land, person): return type('Who', (), {'number': self.refs[f'FCT{land:02}Person{person}Ref']})

    def shut(self):
        """Closes whatever page or box is open: the land's own script stands still behind it."""
        for _ in range(4):
            if self.state().get('any_menu') != '1' and self.state().get('message') != '1': return
            self.run('CloseActiveMenu')
            time.sleep(1)

    def hear(self, who, person, words):
        """How long somebody speaks after an answer, beside the length of the recording, with a picture of the open mouth."""
        line = next((line.answer for speaker in self.tale.speakers if speaker.person == person for line in speaker.lines if line.asked == words), '')
        take = next((row['take'] for row in self.spoken if row['words'] == line), None)
        speaks = lambda: self.about(who, 'SetFunctionValue (rWho.IsTalking)') == '1'
        self.until(speaks, 3)
        begun = time.time()
        time.sleep(.8)
        self.shot(f'speaks-{person}')
        self.until(lambda: not speaks(), 16)
        self.heard.append((line, time.time() - begun))
        print(f'      {person} spoke for {time.time() - begun:.1f} s, the recording has {soundfile.info(self.recordings / take).duration if take else 0:.1f} s: {line[:50]}', flush=True)

    def between(self, land, person):
        """Everything that could keep somebody from talking, as the game itself answers it."""
        who = self.who(land, person)
        asks = dict(dead='rWho.GetDead', disabled='rWho.GetDisabled', unconscious='rWho.GetUnconscious', knocked='rWho.GetKnockedState', restrained='rWho.GetRestrained', fights='rWho.IsInCombat', against_player='rWho.GetCombatTarget == player',
                    player_fights='player.IsInCombat', likes='rWho.GetDisposition player', talked='rWho.GetTalkedToPC', talks='rWho.IsTalking', sits='rWho.GetSitting', sleeps='rWho.GetSleeping', sees='rWho.GetLOS player', seen='player.GetLOS rWho',
                    away='rWho.GetDistance player', x='rWho.GetPos X', y='rWho.GetPos Y', courage='rWho.GetAV Confidence', helps='rWho.GetAV Assistance', height='rWho.GetPos Z - player.GetPos Z', package='rWho.GetCurrentAIPackage', quest=f'GetQuestRunning (GetFormFromMod "{PLUGIN}" "{play.TALK & 0xffffff:06x}")')
        said = [f'{name} {self.about(who, f"let fTurn := {what}{chr(10)}SetFunctionValue fTurn")}' for name, what in asks.items()]
        said.append('cross on ' + self.about(who, 'let rBase := GetCrosshairRef\nif eval IsReference rBase\nlet sSaid := GetName rBase\nendif\nSetFunctionValue sSaid'))
        speaker = next(speaker for speaker in self.tale.speakers if speaker.person == person)
        flags = dict.fromkeys(name for line in speaker.lines for name, _ in line.when)
        now = {name: self.flag(f'FCT{land:02}{name}') for name in flags}
        fits = [line.asked or 'greeting' for line in speaker.lines if all(now[name] == value for name, value in line.when)]
        print(f'      {person}:', ', '.join(said), '| flags', now, '| fits', fits, flush=True)

    def beside(self, who):
        """The speaker's present floor, even if they have left their own house."""
        feet = np.array([float(self.about(who, f'SetFunctionValue (rWho.GetPos {side})')) for side in 'XYZ'])
        if self.about(who, f'let rBase := {self.form(self.land, WORLD)}\nSetFunctionValue ((rWho.GetParentWorldspace) == rBase)') == '1':
            return talking_spots(np.array(list(self.routes.corners.values())), feet)
        for cell in self.exits:
            if self.about(who, f'let rBase := GetFormFromMod "{PLUGIN}" "{cell:06x}"\nSetFunctionValue ((rWho.GetParentCell) == rBase)') != '1': continue
            meshes = surfaces(self.built / 'Data' / PLUGIN, cells=(cell,))
            return talking_spots(np.array(list(Routes(meshes).corners.values())), feet)
        return []

    def speak(self, land, person, *answers):
        """Talks to somebody and gives these answers, one after the other."""
        who = self.who(land, person)
        faced = opened = False
        # As a player would: no talk in the middle of a fight, and five soldiers wait instead of standing in between.
        self.until(lambda: self.answer('SetFunctionValue (player.IsInCombat)') != '1', 30)
        self.order(2)
        for attempt in range(6):
            spots = self.beside(who)           # people walk about, so the way to them is looked up again each time
            if not spots: continue
            east, north = spots[attempt % len(spots)]
            self.about(who, f'player.MoveTo rWho {east:.2f} {north:.2f} 10')
            time.sleep(1)
            if not attempt: self.between(land, person)
            tries = []
            for _ in range(5):
                # People shift on their feet, so a player looks at them again before every press.
                self.about(who, 'let fTurn := player.GetAngle Z + player.GetHeadingAngle rWho\nplayer.SetAngle Z fTurn\nplayer.SetAngle X 0')
                time.sleep(.2)
                faced = self.about(who, 'SetFunctionValue (GetCrosshairRef == rWho)') == '1'
                tries.append('seen' if faced else 'not seen')
                if not faced: continue
                self.press(USE)
                opened = self.until(self.talking, 2)
                if opened: break
            away = self.about(who, 'let fTurn := rWho.GetDistance player\nSetFunctionValue fTurn')
            print(f'      {person}, place {attempt}: {", ".join(tries)}, {away} away, {"talks" if opened else "silent"}', flush=True)
            if opened: break
            self.shut()
        self.check(f'{person} talks (seen: {faced})', opened)
        if not opened:
            self.shot(f'silent-{person}')
            self.between(land, person)
            self.shut()
            return self.order(1)
        for words in answers:
            self.until(lambda: any(words in line for _, line in self.lines()), 14)
            lines = self.lines()
            if words == answers[0]: self.shot(f'talk-{person}')
            row = next((n for n, line in lines if words in line), None)
            self.check(f'{person} can be told "{words}": {[line for _, line in lines]}', row is not None)
            if row is None:
                break
            self.run(f'ClickMenuButton "DialogMenu/NOGLOW_BRANCH/DM_TopicList/*:{row}"')
            self.hear(who, person, words)
        self.until(lambda: self.lines(), 14)
        self.run('CloseActiveMenu')
        time.sleep(1.5)
        self.order(1)

    def stand(self, x, y):
        """Puts the player somewhere on the ground. With MoveTo: a long SetPos ends the game, in the Mojave as well."""
        east, north, _ = self.places[self.land - 1]['start']['at']
        self.run(f'let rSpot := {self.form(self.land, 0x10)}\nplayer.MoveTo rSpot {x - east} {y - north} 300', 'ref rSpot')
        time.sleep(2)
        self.run('let fHigh := GetTerrainHeight (player.GetPos X) (player.GetPos Y)\nplayer.SetPos Z (fHigh + 60)', 'float fHigh')
        time.sleep(1.5)

    def hold(self, key):
        """Presses a key and keeps it down, 0 lets go."""
        fresh = flat.GAME / (HELD + '.new')
        fresh.write_text(f'{key} 0')
        fresh.replace(flat.GAME / HELD)

    def where(self, turn=None):
        """Where the player stands. ``turn``: which way they look from now on."""
        look = f'player.SetAngle X 0\nplayer.SetAngle Z {turn:.1f}\n' if turn is not None else ''
        if look: self.run(look)
        return np.array([self.number(f'player.GetPos {side}') for side in 'XYZ'])

    def walk(self, x, y):
        """The player walks there with the key for forward, over the plugin's own path triangles. Answers whether they arrive."""
        self.shut()
        self.step_out()
        begun, here, tries = time.time(), self.where(), 0
        first = here
        way, last, moved = self.routes.way(here, (x, y)), here, time.time()
        while way:
            while len(way) > 1 and np.hypot(*(way[0] - here)[:2]) < 70: way.pop(0)
            if np.hypot(*(np.array([x, y]) - here[:2])) < 130:
                self.hold(0)
                print(f'      walked from {first.round()} to {here.round()} in {time.time() - begun:.0f} s, {tries} times stuck', flush=True)
                return True
            self.hold(FORWARD)
            here = self.where(math.degrees(math.atan2(*(way[0] - here)[:2])))
            if np.hypot(*(here - last)[:2]) > 60: last, moved = here, time.time()
            elif time.time() - moved > 3:
                # Somebody or something is in the way: a few steps to the side, and a new way from there.
                tries += 1
                self.hold(0)
                self.shut()
                print(f'      stuck at {here.round()} on the way to {way[0].round()}', flush=True)
                if tries in (1, 5): self.shot(f'stuck-{tries}')
                if tries > 8: break
                self.where(math.degrees(math.atan2(*(way[0] - here)[:2])) + (70 if tries % 2 else -70))
                self.press(FORWARD, 1)
                here = self.where()
                way, last, moved = self.routes.way(here, (x, y)), here, time.time()
        self.hold(0)
        print(f'      did not get there on foot: {here.round()}, {"no way" if way is None else str(len(way)) + " spots left"}', flush=True)
        return False

    def step_out(self):
        """Leaves the house in which the player is, if they are in one, through its own door."""
        if self.ask(f'player.GetInWorldspace FCT{self.land:02}') == '1': return
        form = lambda number: f'GetFormFromMod "{PLUGIN}" "{number:06x}"'
        for cell, door in self.exits.items():
            if self.answer(f'let rHere := player.GetParentCell\nlet rHome := {form(cell)}\nif eval rHere == rHome\nSetFunctionValue 1\nendif', 'ref rHere\nref rHome') != '1': continue
            self.run(f'let rDoor := {form(door)}\nrDoor.Activate player 1', 'ref rDoor')
            self.check(f'the door of the house {cell:06x} leads out', self.until(lambda: self.ask(f'player.GetInWorldspace FCT{self.land:02}') == '1', 20))
            return

    def by(self, land, number, east=0, north=0):
        """Puts the player at one of the plugin's own markers."""
        self.run(f'let rSpot := {self.form(land, number)}\nplayer.MoveTo rSpot {east} {north} 20', 'ref rSpot')
        time.sleep(3)

    def compiled(self):
        """Has the game itself compile every script of this land and of the squad: one word it does not know stops a whole script."""
        for path in sorted((self.built / 'Data/NVSE/user_defined_functions').glob('FC*/*.txt')):
            name = f'{path.parent.name}/{path.name}'
            good = self.answer(f'let rCall := CompileScript "{name}"\nif eval IsFormValid rCall\nSetFunctionValue 1\nendif', 'ref rCall') == '1'
            if not good: self.check(f'{name} compiles', False)
        if self.faults: raise SystemExit('scripts that do not compile, so nothing else is worth a try')
        print('      every script compiles', flush=True)

    def running(self, land):
        """Says why the land's own script does not run, if it does not, and starts it another way."""
        looks = lambda: self.ask('player.AuxVarGetFlt "*FCTLand"')
        if self.until(lambda: float(looks() or 0) == land, 3): return print('      the script runs by itself', flush=True)
        tick = f'CompileScript "{play.FOLDER}/Tick.txt"'
        print('      the script does not run. In a menu:', self.ask('MenuMode'), 'main menu:', self.ask('MenuMode 1013'), '| compiles:', self.answer(f'let rCall := {tick}\nlet iIs := IsFormValid rCall\nSetFunctionValue iIs', 'ref rCall\nint iIs'),
              '| land known:', self.ask(f'player.GetInWorldspace FCT{land:02}'), '| state', self.state(), flush=True)
        self.run(f'let rCall := {tick}\nCall rCall', 'ref rCall')
        print('      called once by hand: land', looks(), flush=True)
        self.run(f'let rCall := {tick}\nSetGameMainLoopCallback rCall 1 {play.PACE} 3', 'ref rCall')
        time.sleep(2)
        print('      as a loop that runs in menus too: looks', self.ask('player.AuxVarGetFlt "*FCTWait"'), flush=True)
        before = self.number('player.GetPos X'), self.number('player.GetPos Y')
        self.press(FORWARD, 1.)
        print('      the keys move the player:', before, (self.number('player.GetPos X'), self.number('player.GetPos Y')), flush=True)

    def open(self, land):
        """The briefing, and the squad that comes with it."""
        time.sleep(1)
        print('      before the briefing: state', self.ask(f'FCT{land:02}State'), 'land', self.ask('player.AuxVarGetFlt "*FCTLand"'), 'looks', self.ask('player.AuxVarGetFlt "*FCTWait"'), flush=True)
        talk = f'GetFormFromMod "{PLUGIN}" "{play.TALK & 0xffffff:06x}"'
        running = self.answer(f'let rQuest := {talk}\nlet iIs := GetQuestRunning rQuest\nStartQuest rQuest\nSetFunctionValue iIs', 'ref rQuest\nint iIs')
        print('      the talk was running by itself:', running, flush=True)
        self.compiled()
        self.running(land)
        self.box(f'{land}-briefing', 'Go on', 30)
        self.box(f'{land}-orders', 'Understood')
        time.sleep(4)
        self.check(f'the squad of mission {land}: {self.members()}', len(self.members()) == land + 2)
        self.journal(land)
        self.shot(f'{land}-start')
        time.sleep(8)
        print('      remarks', self.flag(f'FCT{land:02}Beat'), flush=True)
        self.shot(f'{land}-later')

    def watch(self, land, person, seconds=0):
        """Where somebody is, how they are, whom they fight, and who fights them, once and then every two seconds."""
        who, end = self.who(land, person), time.time() + seconds
        while True:
            ask = lambda what: self.about(who, f'let fTurn := {what}\nSetFunctionValue fTurn')
            said = ' '.join(f'{name} {ask(what)}' for name, what in (('x', 'rWho.GetPos X'), ('y', 'rWho.GetPos Y'), ('health', 'rWho.GetAV Health'), ('fights', 'rWho.IsInCombat'), ('unconscious', 'rWho.GetUnconscious')))
            for kind in (42, 43):
                said += self.answer(f'''let rWho := GetFormFromMod "{PLUGIN}" "{who.number}"
let rFoe := rWho.GetCombatTarget
if eval IsReference rFoe
let sSaid := " against " + (GetName rFoe)
endif
let rOther := GetFirstRef {kind} 2
while eval IsReference rOther
let rFoe := rOther.GetCombatTarget
if eval rFoe == rWho
let sSaid := sSaid + ", attacked by " + (GetName rOther)
endif
let rOther := GetNextRef
loop
SetFunctionValue sSaid''', 'ref rWho\nref rFoe\nref rOther\nstring_var sSaid')
            print(f'      {time.strftime("%H:%M:%S")} {person} {said}', flush=True)
            if time.time() >= end: return
            time.sleep(2)

    def order(self, number, target='player'):
        """An order for the whole squad, by its number. Answers how many obey."""
        return self.answer(f'let rTarget := {target}\nlet rCall := CompileScript "FCSquad/Order.txt"\nlet iGiven := Call rCall player {number} rTarget\nSetFunctionValue iGiven', 'ref rCall\nref rTarget\nint iGiven')

    def soldier(self, who, n):
        """How far a soldier is from their target, whether they fight and see it, and what they shoot with."""
        ask = lambda what, before='': self.about(who, f'let rBase := player.AuxVarGetRef "_FCSquad" {n}\n{before}let fTurn := {what}\nSetFunctionValue fTurn')
        arms = self.about(who, f'let rBase := player.AuxVarGetRef "_FCSquad" {n}\nlet rCall := rBase.GetEquippedObject 5\nlet sSaid := GetName rCall\nSetFunctionValue sSaid')
        rounds = ask('rBase.GetItemCount rCall', 'let rCall := rBase.GetCurrentAmmo\n')
        return f"{n}: {ask('rBase.GetDistance rWho')} away{', fights' if ask('rBase.IsInCombat') == '1' else ''}{', sees them' if ask('rBase.GetLOS rWho') == '1' else ''}, {arms} {rounds}"

    def fight(self, who, seconds):
        """Watches the squad attack somebody and says every few seconds how it goes. Answers whether they fell."""
        end = time.time() + seconds
        while time.time() < end:
            if self.about(who, 'SetFunctionValue (rWho.GetDead)') == '1': return True
            health = self.about(who, 'let fTurn := rWho.GetAV Health\nSetFunctionValue fTurn')
            print(f'      health {health}', *(self.soldier(who, n) for n in self.members()), sep=' | ', flush=True)
            time.sleep(3)
        return self.about(who, 'SetFunctionValue (rWho.GetDead)') == '1'

    def finish(self, land, person):
        """The squad is told to attack somebody. Only if they are still alive after a while, a script ends it."""
        who = self.who(land, person)
        self.about(who, 'player.MoveTo rWho 260 0 20')
        for n in self.members(): self.run(f'let rMate := player.AuxVarGetRef "_FCSquad" {n}\nrMate.MoveTo player {60 * n - 120} 90 10', 'ref rMate')
        time.sleep(3)
        self.about(who, 'let fTurn := player.GetAngle Z + player.GetHeadingAngle rWho\nplayer.SetAngle Z fTurn\nplayer.SetAngle X 0')
        time.sleep(.5)
        self.shot(f'{land}-leader-{person}')
        early = self.about(who, 'SetFunctionValue (rWho.GetDead)') == '1'
        given = self.order(5, f'GetFormFromMod "{PLUGIN}" "{who.number}"')
        fallen = self.fight(who, FIGHT / (sum(len(goal.how.people) for goal in self.tale.goals if isinstance(goal.how, Kill) and not goal.extra) or 1))
        self.shot(f'{land}-fight-{person}')
        if not fallen:
            self.about(who, 'let rBase := rWho.GetBaseObject\nSetEssential rBase 0\nrWho.Kill player')
            time.sleep(1.5)
        self.how[land, person] = 'WITH HELP: a script killed them' if not fallen else 'in play: fell before any order, in a fight of the squad' if early else 'in play: the squad killed them on order'
        print(f'      {person}: {given} of the squad attack, {self.how[land, person]}', flush=True)

    def goals(self, land, *numbers):
        self.shut()
        time.sleep(2.5)
        for number in numbers: self.check(f'mission {land}, goal {number}', self.goal(land, number))
        self.journal(land)

    def views(self, land):
        print('      hour of the day:', self.ask('GameHour'), flush=True)
        self.run('set GameHour to 11')
        for title, east, north, yaw, down in VIEWS[f'mission{land:02}']:
            self.stand(east, north)
            self.run(f'player.SetAngle Z {yaw}\nplayer.SetAngle X {down}')
            time.sleep(1.5)
            self.shot('view-' + title.replace(' ', '-').replace(',', '').replace("'", ''))

    def told(self):
        """For each goal whether it was reached, and what was shortened on the way."""
        for goal in self.tale.goals:
            how = '; '.join(self.how.get((self.land, who), 'nobody tried') for who in goal.how.people) if isinstance(goal.how, Kill) else \
                'in play: said in the talk' if isinstance(goal.how, Flag) else self.how.get((self.land, 'bring'), 'nobody tried') if isinstance(goal.how, Bring) else self.how.get((self.land, 'reach', goal.number), 'nobody tried')
            print('GOAL', self.land, goal.number, 'reached' if self.goal(self.land, goal.number) else 'NOT reached', '|', goal.words, '|', how, flush=True)

    def leave(self, land, button, to):
        """On foot to the way out, with whoever has to come along, then the box at the end, twice: the first time one stays for the views."""
        needed = [goal for goal in self.tale.goals if not goal.extra]
        walked = self.walk(*self.tale.out)
        if not walked: self.by(land, play.OUT)
        for goal in needed:
            if isinstance(goal.how, Reach) and (land, 'reach', goal.number) not in self.how: self.how[land, 'reach', goal.number] = 'in play: walked there' if walked else 'WITH HELP: the player was put there'
        done = self.until(lambda: self.state().get('message') == '1' or all(self.goal(land, goal.number) for goal in needed), 40)
        for goal in needed:
            if not isinstance(goal.how, Bring): continue
            self.how[land, 'bring'] = 'in play: they followed on foot' if done and walked else 'WITH HELP: the person was put beside the player'
            if not done:
                who = self.who(land, goal.how.person)
                print('      they are', self.about(who, 'let fTurn := rWho.GetDistance player\nSetFunctionValue fTurn'), 'away', flush=True)
                self.about(who, 'rWho.MoveTo player 90 0 10')
        self.box(f'{land}-end', 'Stay a while', 60)
        self.told()
        self.views(land)
        self.by(land, play.OUT)
        self.box(f'{land}-end-again', button, 60)
        key = f'FCT{to:02}'
        self.check(f'the road leads to {key}', self.until(lambda: self.alive() and self.state().get('loading') == '0' and self.ask(f'player.GetInWorldspace {key}') == '1', 45))

    def brahmin_wood(self):
        self.open(1)
        self.watch(1, 673, 20)
        self.speak(1, 673, 'Who is Horus?')
        self.watch(1, 673)
        self.speak(1, 167, 'Can you help us?')
        walked = self.walk(-1300, -3100)
        if not walked: self.stand(-1300, -3100)
        self.how[1, 'reach', 10] = 'in play: walked over the bridge' if walked else 'WITH HELP: the player was put there'
        self.goals(1, 10)
        self.watch(1, 673)
        self.shot('1-over-the-gorge')
        self.finish(1, 480)
        self.goals(1, 20)
        self.watch(1, 673)
        self.speak(1, 673, 'Horus is dead.')
        self.goals(1, 40)
        for guard in (173, 947): self.finish(1, guard)
        self.goals(1, 30)
        self.leave(1, 'On to Freeport', 2)

    def freeport(self):
        self.open(2)
        self.speak(2, 419, 'Where is Charon?')
        self.speak(2, 111, 'Go. The way out is north-east.')
        print('      alarm before Charon is free:', self.flag('FCT02Calm'), flush=True)
        self.speak(2, 76, 'We are getting you out.', 'Follow me.')
        self.goals(2, 10, 20, 40)
        print('      alarm after it:', self.flag('FCT02Calm'), flush=True)
        self.finish(2, 420)
        self.goals(2, 50)
        self.about(self.who(2, 76), 'player.MoveTo rWho 90 0 10')
        time.sleep(3)
        self.leave(2, 'On to Rock Falls', 3)

    def rock_falls(self):
        self.open(3)
        for goal in TALES['mission03'].goals:
            if isinstance(goal.how, Kill): self.finish(3, goal.how.people[0])
        self.goals(3, 10, 11, 12, 13)
        self.speak(3, 553, "Give me the arm", 'Follow me.')
        self.goals(3, 20)
        self.speak(3, 51, 'You can go home.')
        self.goals(3, 40)
        self.about(self.who(3, 553), 'player.MoveTo rWho 90 0 10')
        time.sleep(3)
        self.leave(3, 'Back to Brahmin Wood', 1)
        self.shot('3-back')

    def every_line(self):
        """Everybody says everything that was recorded for them, while nobody fights. For each line: how long they really spoke."""
        land, key = self.land, f'FCT{self.land:02}'
        self.open(land)
        self.console('tcai')
        self.order(6)
        tale = self.tale
        said = [(self.refs[f'{key}Person{speaker.person}Ref'], speaker.person, line) for speaker in tale.speakers for line in speaker.lines]
        said += [(self.refs[f'{key}Person{shout.person}Ref'], shout.person, Line('', shout.answer)) for shout in tale.shouts]
        said += [(f'{squad.PLACED + bark.recruit & 0xffffff:06x}', f'soldier {bark.recruit}', Line('', bark.answer)) for bark in (*tale.arrive, *tale.done)]
        greetings = sum(len(speaker.lines) for speaker in tale.speakers)
        last = None
        for serial, (form, person, line) in enumerate(said):
            who = type('Who', (), {'number': form})
            if last != person:
                self.about(who, 'player.MoveTo rWho 110 0 10')
                time.sleep(1.5)
                self.face(who)
                last = person
            for flag, value in line.when: self.run(f'set {key}{flag} to {value}')
            if serial < greetings and not line.asked:
                # A greeting has no topic of its own: the game picks it by the flags.
                self.press(USE)
                self.until(self.talking, 4)
            else:
                topic = play.OWN | land * BLOCK | play.TOPICS + serial
                self.about(who, f'let rBase := GetFormFromMod "{PLUGIN}" "{topic & 0xffffff:06x}"\nrWho.Say rBase')
            self.length(who, person, line.answer, picture=serial == 0 or said[serial - 1][1] != person)
            self.shut()

    def length(self, who, person, words, picture):
        take = next((row['take'] for row in self.spoken if row['words'] == words), None)
        recorded = soundfile.info(self.recordings / take).duration if take else 0
        speaks = lambda: self.about(who, 'SetFunctionValue (rWho.IsTalking)') == '1'
        self.until(speaks, 4)
        begun = time.time()
        if picture:
            time.sleep(.5)
            self.shot(f'says-{person}')
        self.until(lambda: not speaks(), 18)
        spoke = time.time() - begun
        self.check(f'{person} spoke {spoke:.1f} s of {recorded:.1f}: {words[:60]}', take and abs(spoke - recorded) < 1.5)
        time.sleep(.5)


def main():
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument('built', type=Path)
    ask.add_argument('mission', type=int)
    ask.add_argument('minutes', type=float)
    ask.add_argument('--lines', action='store_true', help='everybody says every line, instead of playing the mission')
    ask = ask.parse_args()
    game = Missions(ask.built.resolve(), ask.mission, ask.minutes - AROUND)
    with game:
        try:
            game.enter(*flat.GOODSPRINGS)
            game.console('tgm')
            game.run('ToggleFirstPerson 1')
            for name in ('FCSquad', 'FCTactics'): game.run(f'RunBatchScript "Data/NVSE/plugins/scripts/gr_{name}.txt"')      # the way in from the main menu drops the loops that began there
            game.run(f'player.MoveToCell FCT{ask.mission:02} ' + ' '.join(str(round(v)) for v in game.places[ask.mission - 1]['start']['at']))
            game.run(f"player.SetAngle Z {game.places[ask.mission - 1]['start']['yaw']}")
            game.every_line() if ask.lines else (game.brahmin_wood, game.freeport, game.rock_falls)[ask.mission - 1]()
        except SystemExit as why: game.faults.append(f'stopped: {why}, {game.ending()}')
    (flat.GAME / HELD).unlink(missing_ok=True)
    print('faults:', game.faults, flush=True)
    return not game.faults


if __name__ == '__main__': sys.exit(0 if main() else 1)
