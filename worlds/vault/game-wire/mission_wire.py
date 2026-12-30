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
from tactics_route import passed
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
        self.read_mission(BUILT, land, LOCAL / 'worlds/built-tactics/voices')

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

    def dress(self):
        """A direct mission entry skips the driver's normal change of clothes."""
        if self.run('let rKit := CompileScript "FCVault/Kit.txt"\nCall rKit 0', 'ref rKit') != '1':
            raise RuntimeError('Driver kit unavailable')
        for number in ('000B10', '000B11', '000B12'):
            if not self.until(lambda: self.ask(
                    f'player.GetEquipped (GetFormFromMod "OpenNV.esp" "{number}")') == '1', 4):
                raise RuntimeError(f'Missing driver equipment {number}')
        say('scripted start, wearing the standard work clothes, cap and shades')

    def advance(self):
        self.level_up(say, pictures=NAME == 'skills')

    def aid(self):
        """Consume only medicine the player has already acquired."""
        if time.monotonic() < getattr(self, '_next_aid', 0):
            return
        self._next_aid = time.monotonic() + 2
        health = self.number('player.GetAV Health')
        if health <= 0:
            raise RuntimeError('Player fell during the mission')
        if health >= self.number('player.GetBaseActorValue Health') * .85:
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
        previous = here
        progressed, trace, tries = time.monotonic(), 0, 0
        blocked = set()
        try:
            self.run('player.SetAngle X 0')
            moving = False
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
                        progressed = time.monotonic()
                    if self.state()['any_menu'] != '0':
                        self.shot('menu')
                        raise RuntimeError(f'Unexpected menu {menu} while walking at {here}')
                    moving = False
                    previous = here
                    continue
                while len(route) > 1 and passed(previous, here, route[0]):
                    route.pop(0)
                    progressed = time.monotonic()
                previous = here
                spot = route[0]
                angle = math.degrees(math.atan2(spot[0] - here[0], spot[1] - here[1])) % 360
                if time.monotonic() - trace > 2:
                    trace = time.monotonic()
                    say('walk pose', here, 'cell', state['cell'], 'next', spot.round(), 'left', len(route))
                    # Do not walk blind while reading or using inventory.
                    if moving:
                        self.hold(0)
                        moving = False
                    self.aid()
                if time.monotonic() - progressed > 3.5:
                    self.hold(0)
                    say('blocked', here, 'facing', state['facing'], 'edge', spot, 'cell', state['cell'])
                    self.shot('blocked')
                    if tries >= 5 or tuple(spot) in blocked:
                        raise RuntimeError('Repeated obstruction on the same edge')
                    tries += 1
                    blocked.add(tuple(spot))
                    # Avoid the blocked portal in either direction for
                    # this walk only. A later trip can retry a moving NPC.
                    self.run(f'player.SetAngle Z {(angle + (120 if tries % 2 else -120)) % 360:.2f}')
                    self.press(story.FORWARD, .37)
                    previous = self.where()
                    route = self.routes.way(previous, goal, blocked)
                    if not route:
                        raise RuntimeError('No walkable detour')
                    progressed = time.monotonic()
                    moving = False
                    continue
                if self.run(f'player.SetAngle Z {angle:.2f}') != '1':
                    raise RuntimeError('Heading input failed')
                if not moving:
                    self.hold(story.FORWARD)
                    moving = True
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
        # Change only movement. Preserve the mission's ceasefire.
        say('regroup after dialogue', self.order(1))

    def goals(self, land, *numbers):
        self.handle_level()
        super().goals(land, *numbers)
        self.handle_level()

    def leave(self, land, button, to):
        self.aid()
        say('escort to exit, weapons free', self.order(7), 'follow', self.order(1),
            'player health', self.ask('player.GetAV Health'))
        if not self.walk(*self.tale.out, exit_button=button):
            raise RuntimeError('Mission exit was not walked')
        for goal in self.tale.goals:
            if not goal.extra and not self.until(lambda: self.goal(land, goal.number), 10):
                raise RuntimeError(f'Missing exit goal {goal.number}')
        self.box(f'{land}-end', button, 45)
        arrived(f'FCT{to:02}')
        say('transition', land, to, 'mortal', self.ask('player.GetDead') == '0')

    def combatants(self, who):
        """A single sample per soldier keeps the observation shorter than the fight."""
        for index in range(self.land + 2):
            result = self.answer(f'''let rActor := player.AuxVarGetRef "_FCSquad" {index}
let rEnemy := GetFormFromMod "{PLUGINS[0]}" "{who.number}"
if eval (IsReference rActor) && (IsReference rEnemy)
    let rWeapon := rActor.GetEquippedObject 5
    let rAmmo := rActor.GetCurrentAmmo
    if eval IsFormValid rAmmo
        let iRounds := rActor.GetItemCount rAmmo
    endif
    SetFunctionValue (sv_Construct "hp %g range %g sees %g target %g combat %g gun %g rounds %g" (rActor.GetAV Health) (rActor.GetDistance rEnemy) (rActor.GetLOS rEnemy) (rActor.GetCombatTarget == rEnemy) (rActor.IsInCombat) (IsFormValid rWeapon) iRounds)
endif''', 'ref rActor\nref rEnemy\nref rWeapon\nref rAmmo\nint iRounds')
            say('soldier', index, result)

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
        for radius in (2900, 1800, 1000, 540):
            if target('rWho.GetDead'):
                break
            if target('rWho.GetDistance player') > radius:
                self.walk(target('rWho.GetPos X'), target('rWho.GetPos Y'), radius)
            status()
            if target('rWho.GetDead'):
                break
            target_form = f'GetFormFromMod "{PLUGINS[0]}" "{who.number}"'
            if radius != 2900:
                # Move before releasing the attack. A wait order retains its
                # post and a weapons-free order alone never moves a soldier.
                say('advance, move orders', self.order(3, target_form), 'weapons free', self.order(7))
                self.aid()
                time.sleep(2)
                status()
                if target('rWho.GetDead'):
                    break
            given = self.order(5, target_form)
            say('squad attack', person, 'orders accepted', given, 'range', target('rWho.GetDistance player'))
            if not int(float(given)):
                say('no current order, checking squad', self.members())
            until = time.monotonic() + (7 if radius > 1000 else 22)
            sample = 0
            while time.monotonic() < until:
                self.handle_level()
                status()
                self.aid()
                if target('rWho.GetDead'):
                    break
                if time.monotonic() > sample:
                    self.combatants(who)
                    say('combat', person, 'health', target('rWho.GetAV Health'),
                        'distance', target('rWho.GetDistance player'), 'player', self.ask('player.GetAV Health'))
                    sample = time.monotonic() + 5
                time.sleep(.5)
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
        game.dress()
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
