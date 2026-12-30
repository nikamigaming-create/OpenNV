"""Private Tactics checks using the real mission scripts and bound controls.

The launcher owns the process, files and lifetime. Only the read-only mission
metadata and the interaction methods of the shared trial are used here.
"""
import importlib
import math
import os
import re
from pathlib import Path
import sys
import time

import boxes
import machine_wire as desk
import room
import private_keys
from survey_wire import BUILT, DISPLAY, LOCAL, PLUGINS, WISHES, arrived

TESTS = LOCAL.parent / 'worlds/tests'
sys.path.insert(0, str(TESTS))
story = importlib.import_module('play-tactics-land')
from worlds.tactics.tales import POWDER, STIMPAK
NAME = os.environ.get('FC_MISSION', 'bridge')
NATIVE_SOUND = NAME != 'bridge'
WIRE_MOD = Path(__file__).resolve().parent / 'obj/timing'


def prepare(root):
    return {'The Midwest': BUILT / 'Data', 'Test keyboard': private_keys.adapter()}


def say(*words):
    print('Mission', *words, flush=True)


class PrivateMission(private_keys.Controls, story.Missions):
    def __init__(self, land):
        self.bind_controls(story.FORWARD, story.USE)
        self.read_mission(BUILT, land)

    def check(self, words, true):
        say('OK' if true else 'FAILED', words)
        if not true:
            self.faults.append(words)
        return true

    def shot(self, name):
        say(name, 'cell', self.state()['cell'], 'position', self.where().round(), self.memory())
        if os.environ.get('FC_DIAGNOSTICS') == 'current-mission' and self.shots < 8:
            self.shots += 1
            desk.diagnostic_frame(f'mission-{self.shots}-{name}')

    def stand(self, *args):
        raise RuntimeError(f'Walk failed, no placement at {args}')

    def by(self, *args):
        raise RuntimeError(f'Walk failed, no shortcut to {args}')

    def running(self, land):
        if not self.until(lambda: self.flag('player.AuxVarGetFlt "*FCTLand"') == land, 8):
            raise RuntimeError(f'No mission loop in world {land}')

    def box(self, name, press, seconds=25):
        if not self.until(lambda: self.state().get('message') == '1', seconds):
            raise RuntimeError(f'No {name} box')
        time.sleep(.6)
        result = boxes.press(press)
        self.check(f'{name} / {press}', result is True)
        if result is not True:
            raise RuntimeError(result)

    def open(self, land):
        self.compiled()
        self.running(land)
        self.box('briefing', 'Go on')
        self.box('orders', 'Understood')
        time.sleep(4)
        members = self.members()
        self.check(f'{land} squad {members}', len(members) == land + 2)
        self.shot('start')

    def advance(self):
        """Allocate earned points on the real level-up page of this disposable save."""
        root = 'LevelUpMenu/NOGLOW_BRANCH/LUM_MainRect'

        def caption(child):
            return self.ask(f'GetUIString "{root}/{child}/string"').strip()

        def click(child):
            if self.run(f'ClickMenuButton "{root}/{child}"') != '1':
                raise RuntimeError(f'No response from {child}')

        def counter():
            message = caption('LUM_SelectionInfoRect/LUM_PointCounter')
            value = re.search(r'\d+', message)
            if not value:
                raise RuntimeError(f'No remaining skill count on level-up page {message!r}')
            return int(value[0])

        time.sleep(.5)
        remaining = counter()
        say('level up', remaining, 'points')
        if not 1 <= remaining <= 45:
            raise RuntimeError(f'Unexpected point count {remaining}')
        skills = ('Speech', 'Guns', 'Medicine')
        def invested():
            return sum(self.number('player.GetBaseActorValue ' + key) for key in skills)

        expected = invested() + remaining
        for row in range(13):
            skill = f'LUM_SkillList/*:{row}'
            if caption(skill + '/ListItemText').lower() not in ('guns', 'medicine', 'speech'):
                continue
            say('spend', caption(skill + '/ListItemText'))
            while remaining:
                click(skill + '/LUM_Template_RightArrow')
                time.sleep(.16)
                count = counter()
                if count == remaining:
                    # At zero the label is hidden but retains the previous
                    # text. Check the actual skill total after the screen closes.
                    break
                if count != remaining - 1:
                    raise RuntimeError(f'Unexpected skill total {count}')
                remaining = count
            if not remaining:
                break
        if NAME == 'skills':
            self.shot('spent')
        done = 'LUM_ButtonRect/LUM_ContinueButton'
        click(done)
        time.sleep(.7)
        if self.ask('MenuMode 1027') == '1':
            if NAME == 'skills':
                self.shot('perk')
            say('after Continue', caption('LUM_SelectionInfoRect/LUM_PointCounter'))
            choices = []
            for row in range(160):
                perk = f'LUM_PerkList/*:{row}'
                title = caption(perk + '/ListItemText')
                if title.lower() not in ('swift learner', 'lady killer', 'confirmed bachelor', 'black widow',
                                         'cherchez la femme'):
                    continue
                if title.lower() == 'swift learner' and self.number('player.GetAV Intelligence') < 4:
                    continue
                choices.append(title)
                click(perk)
                click(done)
                time.sleep(.6)
                if self.ask('MenuMode 1027') == '0':
                    say('perk', title)
                    break
            else:
                raise RuntimeError(f'No selectable perk from {choices}')
        if self.ask('MenuMode 1027') != '0':
            raise RuntimeError('Level-up screen did not close')
        if not self.until(lambda: invested() == expected, 3):
            raise RuntimeError(f'Expected skill total {expected}, found {invested()}')
        say('returned after level', self.ask('player.GetLevel'))

    def aid(self):
        """Consume only medicine the player has already acquired."""
        if time.monotonic() < getattr(self, '_next_aid', 0):
            return
        self._next_aid = time.monotonic() + 5
        health = self.number('player.GetAV Health')
        if health <= 0:
            raise RuntimeError('Player fell during the mission')
        if health >= self.number('player.GetBaseAV Health') * .75:
            return
        for item in (story.play.THINGS[POWDER], STIMPAK):
            result = self.answer(f'''let rDose := GetFormFromMod "FalloutNV.esm" "{item:06x}"
let iHad := player.GetItemCount rDose
if iHad > 0
    player.EquipItem rDose
endif
SetFunctionValue iHad''', 'ref rDose\nint iHad')
            if float(result) > 0:
                say('used carried medicine', f'{item:06x}', 'from', result, 'at health', health)
                break

    def walk(self, x, y, radius=130, exit_button=None):
        """Follow actual NAVM edges with Forward. Only the view angle is scripted."""
        began = time.monotonic()
        land = f'FCT{self.land:02}'
        if self.ask(f'player.GetInWorldspace {land}') != '1' or not self.state()['world'].startswith('form '):
            raise RuntimeError('Wrong land before walking')
        start = self.state()
        goal = (x, y)
        here = self.where()
        route = self.routes.way(here, goal)
        if not route:
            raise RuntimeError(f'No linked NAVM route {start} to {goal}')
        say('walk', land, 'from', here, 'to', goal, 'edges', len(route), 'cell', start['cell'])
        last = here
        moved, trace, tries = time.monotonic(), 0, 0
        seen = set()
        try:
            self.hold(story.FORWARD)
            while time.monotonic() - began < 85:
                state = self.state()
                if state['world'] != start['world'] or state['loading'] != '0':
                    raise RuntimeError(f'Walk interrupted {state}')
                here = [float(state[axis]) for axis in 'xyz']
                if math.dist(goal, here[:2]) < radius:
                    say('walked', here, 'elapsed', round(time.monotonic() - began, 1),
                        'replans', tries, 'cell', state['cell'])
                    return True
                if state['any_menu'] != '0':
                    self.hold(0)
                    menu = self.ask('GetActiveMenuMode')
                    labels = boxes.buttons() if menu == '1001' else ()
                    say('menu on foot', menu, labels, 'at', here)
                    if exit_button and exit_button in labels and math.dist(goal, here[:2]) < 800:
                        return True
                    if menu == '1027':
                        self.advance()
                        moved = time.monotonic()
                    if self.state()['any_menu'] != '0':
                        self.shot('menu')
                        raise RuntimeError(f'Unexpected menu {menu} while walking at {here}')
                    self.hold(story.FORWARD)
                    continue
                while len(route) > 1 and math.dist(route[0][:2], here[:2]) < 68:
                    route.pop(0)
                spot = route[0]
                angle = math.degrees(math.atan2(spot[0] - here[0], spot[1] - here[1])) % 360
                if math.dist(last[:2], here[:2]) > 45:
                    last, moved = here, time.monotonic()
                if time.monotonic() - trace > 3:
                    trace = time.monotonic()
                    say('walk pose', here, 'cell', state['cell'], 'next', spot.round(), 'left', len(route))
                    if self.ask('player.GetDead') != '0':
                        raise RuntimeError('Player died on the route')
                    self.aid()
                if time.monotonic() - moved > 2.5:
                    self.hold(0)
                    blocked = tuple(round(v / 55) for v in (*here, *spot[:2]))
                    say('blocked', here, 'facing', state['facing'], 'edge', spot, 'cell', state['cell'])
                    self.shot('blocked')
                    if tries >= 5 or blocked in seen:
                        raise RuntimeError('Repeated obstruction on the same edge')
                    tries += 1
                    seen.add(blocked)
                    self.run(f'player.SetAngle Z {(angle + (77 if tries % 2 else -77)) % 360:.2f}')
                    self.press(story.FORWARD, .45)
                    here = self.where()
                    route = self.routes.way(here, goal)
                    if not route:
                        raise RuntimeError('No walkable detour')
                    last, moved = here, time.monotonic()
                    self.hold(story.FORWARD)
                    continue
                if self.run(f'player.SetAngle Z {angle:.2f}') != '1':
                    raise RuntimeError('Heading input failed')
                time.sleep(.05)
            raise RuntimeError('Timed out before reaching the goal')
        finally:
            self.hold(0)

    def bridge(self):
        self.open(1)
        self.walk(-1300, -3100)
        self.shot('gorge')
        self.check('Gorge goal 10', self.until(lambda: self.goal(1, 10), 5))
        self.walk(*self.tale.out)
        self.shot('west-exit')
        say('physical approach only, journal 50', self.goal(1, 50))

    def handle_level(self):
        if self.state()['any_menu'] == '1' and self.ask('MenuMode 1027') == '1':
            self.advance()

    def speak(self, land, person, *answers):
        self.handle_level()
        say('squad wait for conversation', self.order(2))
        super().speak(land, person, *answers)
        self.handle_level()

    def goals(self, land, *numbers):
        self.handle_level()
        super().goals(land, *numbers)
        self.handle_level()

    def leave(self, land, button, to):
        if not self.walk(*self.tale.out, exit_button=button):
            raise RuntimeError('Mission exit was not walked')
        for goal in self.tale.goals:
            if not goal.extra and not self.until(lambda: self.goal(land, goal.number), 10):
                raise RuntimeError(f'Missing exit goal {goal.number}')
        self.box(f'{land}-end', button, 45)
        arrived(f'FCT{to:02}')
        say('transition', land, to, 'mortal', self.ask('player.GetDead') == '0')

    def finish(self, land, person):
        """Observe an actual squad attack. No scripted hits or kills."""
        self.handle_level()
        who = self.who(land, person)
        def target(query):
            return float(self.about(who, f'let fTurn := {query}\nSetFunctionValue fTurn'))

        def status():
            state = self.state()
            if (state.get('loading') != '0' or state.get('world') != world
                    or self.ask('player.GetDead') != '0' or self.number('player.GetAV Health') <= 0):
                raise RuntimeError(f'Lost the player during combat {state}')
            if self.flag('player.AuxVarGetFlt "*FCTLand"') != land:
                raise RuntimeError('Mission was reset')

        world = self.state()['world']
        if world == 'no form':
            raise RuntimeError('Missing mission world')
        status()
        for radius in (2900, 1800, 1000):
            if target('rWho.GetDead'):
                break
            if target('rWho.GetDistance player') > radius:
                self.walk(target('rWho.GetPos X'), target('rWho.GetPos Y'), radius)
            status()
            if target('rWho.GetDead'):
                break
            given = self.order(5, f'GetFormFromMod "{PLUGINS[0]}" "{who.number}"')
            say('squad attack', person, 'orders accepted', given, 'range', target('rWho.GetDistance player'))
            if not int(float(given)):
                say('no current order, checking squad', self.members())
            until = time.monotonic() + 24
            while time.monotonic() < until:
                self.handle_level()
                status()
                self.aid()
                if target('rWho.GetDead'):
                    break
                say('combat', person, 'health', target('rWho.GetAV Health'),
                    'distance', target('rWho.GetDistance player'), 'squad in range', self.members(),
                    'player', self.ask('player.GetAV Health'))
                time.sleep(2)
        status()
        if not self.check(f'{person} fell in combat', target('rWho.GetDead') == 1):
            for index in range(land + 2):
                say('soldier', self.soldier(who, index))
            raise RuntimeError('Unresolved combat')
        self.how[land, person] = 'observed dead, no scripted damage'
        self.order(1)


def run(profile):
    if profile.name != 'new-vegas':
        raise RuntimeError('Expected private New Vegas')
    land = {'skills': 1, 'bridge': 1, 'wood': 1, 'freeport': 2, 'falls': 3}[NAME]
    room.enter('Goodsprings')
    game = PrivateMission(land)
    try:
        game.run('SetInCharGen 0\nToggleFirstPerson 1')
        if NAME == 'skills':
            say('diagnostic XP award in the starting town, no mission credit')
            game.run('player.RewardXP 225')
            if not game.until(lambda: game.ask('MenuMode 1027') == '1', 20):
                raise RuntimeError('No advancement after the award')
            game.advance()
            game.shot('after')
            game.check('level 2', game.ask('player.GetLevel') == '2')
            if game.faults:
                raise RuntimeError(game.faults)
            say('finished', NAME)
            return
        for name in ('FCSquad', 'FCTactics'):
            game.run(f'RunBatchScript "Data/NVSE/plugins/scripts/gr_{name}.txt"')
        start = game.places[land - 1]['start']
        xyz = ' '.join(str(round(v)) for v in start['at'])
        say(NAME, 'scripted mission entry, tgm off, collision on, bound keys', game.keys)
        if NAME != 'bridge':
            say('speaker approaches are staged, combat and route approaches require walking')
        game.run(f'player.MoveToCell FCT{land:02} {xyz}')
        arrived(f'FCT{land:02}')
        game.run(f'player.SetAngle Z {start["yaw"]}')
        action = {'bridge': game.bridge, 'wood': game.brahmin_wood,
                  'freeport': game.freeport, 'falls': game.rock_falls}[NAME]
        action()
        if game.faults or game.ask('player.GetDead') != '0':
            raise RuntimeError(f'Unfinished mission checks {game.faults}')
        say('finished', NAME)
    finally:
        game.hold(0)
