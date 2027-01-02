"""Does the traced light stay on while somebody plays? Real doors, both views, and everything that changes the camera.

The proof of a step is how many pictures of its last second were lit, and how much the picture changes when the light is turned off.
"""
import json
import os
from pathlib import Path
import time

import cv2
import numpy as np

import light_views
import room
import stream_wire
import wire

PLUGIN = 'FalloutNV.esm'
HOUSE_OUT, HOUSE_IN, SALOON_IN, SALOON_OUT = '103E61', '103E69', '10636F', '10618E'          # doors with a place behind them
CHAIR, SUNNY, GECKO = '1059B0', '104E85', '10CD73'
AIM, VIEW, PIP_BOY, VATS = 6, 13, 14, 16                                          # the game's own controls
LEAST = .9                                                              # of the pictures of a second
CHANGE = .8                                                             # of 255, on average over the picture
SETTLED = 3                                                             # of 255: how far the brightness may still move after a change of view


def tallies(text):
    """How many of every sixty pictures were lit, in order."""
    return [int(line.split(' passes ')[1].split()[0]) / 60 for line in text.splitlines() if 'd3d9.rays tally ' in line]


def stories(text):
    return [line.split('d3d9.rays story ', 1)[1] for line in text.splitlines() if 'd3d9.rays story ' in line]


def state():
    """The game writes its state anew all the time, so one look may find nothing."""
    for _ in range(20):
        if now := wire.state():
            return now
        time.sleep(.1)
    raise RuntimeError('The game says nothing')


def ref(number):
    return f'let rOne := GetFormFromMod "{PLUGIN}" "{number}"'


def use(number):
    """What the player's own use key does to it, with everything that follows."""
    stream_wire.checked(ref(number), 'rOne.Activate player 1', refs='ref rOne\n')


def eyes(first):
    stream_wire.checked(f'if IsPC1stPerson != {int(first)}', f'ToggleFirstPerson {int(first)}', 'endif')
    time.sleep(1.5)
    if float(wire.script('IsPC1stPerson')) != first:
        raise RuntimeError('The view did not change')


def tap(control):
    stream_wire.checked(f'TapControl {control}')


def through(number):
    before = state().get('cell')
    use(number)
    until = time.monotonic() + 40
    while time.monotonic() < until:
        now = state()
        if now.get('cell') not in (None, before) and now.get('loading') == '0':
            time.sleep(2.5)
            room.quiet()
            return
        time.sleep(.2)
    raise RuntimeError(f'Door {number} leads nowhere')


class Steps:
    def __init__(self, folder, pid):
        self.folder, self.pid, self.rows = folder, pid, []

    def picture(self, name, mode):
        (wire.WIRE.parent / 'game/rays.txt').write_text(f'{mode} 0')
        time.sleep(1.2)
        target = self.folder / f'{name}-{light_views.NAMES[mode]}.png'
        if wire.sight(target) is not True:
            raise RuntimeError('No picture of ' + name)
        return cv2.imread(str(target))

    def check(self, name, pictures=True):
        """The light as it is now. ``pictures``: the view stands still, so off and on can be compared."""
        if int(state().get('process', 0)) != self.pid:
            raise RuntimeError('Lost the private game')
        seen = len(light_views.renderer_log())
        time.sleep(3.2)
        said = light_views.renderer_log()[seen:]
        row = dict(step=name, view='first' if float(wire.script('IsPC1stPerson')) else 'third', lit=(tallies(said) or [0])[-1])
        if pictures:
            off, on = self.picture(name, light_views.OFF), self.picture(name, light_views.LIGHT)
            row['change'] = round(float(np.abs(on.astype('f4') - off).mean()), 2)
        row['passed'] = row['lit'] >= LEAST and row.get('change', CHANGE) >= CHANGE
        self.rows.append(row)
        print('Light step', json.dumps(row), flush=True)
        if not row['passed'] or os.environ.get('FC_LIGHT_STORIES') == '1':
            for story in stories(said)[-1:]:
                print('Light story', name, story, flush=True)

    def both(self, name):
        for first in (1, 0):
            eyes(first)
            self.check(f'{name}-{"first" if first else "third"}')
        eyes(1)

    def attempt(self, name, step):
        """One step that cannot be set up must not hide what the others show."""
        try:
            step()
        except RuntimeError as reason:
            self.rows.append(dict(step=name, passed=False, reason=str(reason)))
            print('Light step', json.dumps(self.rows[-1]), flush=True)


def first():
    return bool(float(wire.script('IsPC1stPerson')))


def switching(steps):
    """Back and forth between the views on the grass, with the player's own key."""
    eyes(1)
    seen, moved = len(light_views.renderer_log()), []
    shot = steps.folder / 'switch.png'
    for turn in range(8):
        before = first()
        tap(VIEW)
        time.sleep(.5)
        bright = []
        for _ in range(2):
            if wire.sight(shot) is not True:
                raise RuntimeError('No picture while the view changes')
            bright.append(float(cv2.imread(str(shot)).mean()))
            time.sleep(1.5)
        if first() == before:
            raise RuntimeError('The view key did nothing')
        moved.append(round(abs(bright[1] - bright[0]), 2))
    shot.unlink()
    lit = tallies(light_views.renderer_log()[seen:])
    row = dict(step='switching', lit=min(lit, default=0), moved=max(moved), passed=min(lit, default=0) >= LEAST and max(moved) <= SETTLED)
    steps.rows.append(row)
    print('Light step', json.dumps(row), moved, flush=True)
    eyes(1)


def doors_in_third(steps):
    """In and out of the house without ever leaving third person, and nothing touched after the door."""
    eyes(1)
    tap(VIEW)
    time.sleep(1.5)
    for name, number in (('house-from-third', HOUSE_IN), ('goodsprings-from-third', HOUSE_OUT)):
        if first():
            raise RuntimeError('Not in third person before the door to ' + name)
        through(number)
        steps.check(name)
        if first():
            raise RuntimeError('The game went to first person behind the door to ' + name)
    eyes(1)


def menu(steps, name, control):
    tap(control)
    time.sleep(2)
    if state().get('any_menu') == '0':
        raise RuntimeError('No menu opened')
    steps.check(name, pictures=False)
    tap(control)
    time.sleep(1.5)
    steps.check(name + '-closed')


def sit(steps):
    use(CHAIR)
    time.sleep(6)
    steps.check('sitting', pictures=False)
    use(CHAIR)
    time.sleep(5)
    eyes(1)


def talk(steps):
    stream_wire.checked(ref(SUNNY), 'player.MoveTo rOne 90 0 0', refs='ref rOne\n')
    time.sleep(2)
    for _ in range(4):                                                  # somebody busy with somebody else is asked again
        use(SUNNY)
        time.sleep(3)
        if state().get('any_menu') != '0':
            break
    else:
        raise RuntimeError(f'Nobody talks: {state()}')
    steps.check('talk', pictures=False)
    for _ in range(12):
        if state().get('any_menu') == '0':
            break
        room.do('CloseActiveMenu')
        time.sleep(1)
    steps.check('talk-over')


def aim(steps):
    stream_wire.checked('let rOne := GetFormFromMod "FalloutNV.esm" "0E3778"', 'player.AddItem rOne 1 1', 'player.EquipItem rOne 0 1', refs='ref rOne\n')
    time.sleep(3)
    for first in (1, 0):
        eyes(first)
        stream_wire.checked(f'HoldControl {AIM}')
        time.sleep(1.5)
        steps.check(f'aim-{"first" if first else "third"}', pictures=False)
        stream_wire.checked(f'ReleaseControl {AIM}')
        time.sleep(1)
    eyes(1)


def vats(steps):
    stream_wire.checked('let rOne := GetFormFromMod "FalloutNV.esm" "%s"' % GECKO, 'let rWho := player.PlaceAtMe rOne 1 500 0', 'rWho.SetRestrained 1', refs='ref rOne\nref rWho\n')
    time.sleep(3)
    menu(steps, 'vats', VATS)


def load(name):
    print('Load', wire.order('console', 'load ' + name, 60), flush=True)
    time.sleep(2)
    if not wire.wait('loading', '0', 60):
        raise RuntimeError(f'Never loaded {name}: alive {wire.alive()}, {state()}')
    time.sleep(4)
    room.quiet()


def again(steps):
    """A save loaded in the running game."""
    print('Save', wire.order('console', 'save LightSteps', 40), flush=True)
    load('LightSteps')
    steps.both('loaded')


def close(steps):
    """Right before the exit of the house, a wall of wood, and the floor: next to nothing is drawn there."""
    through(HOUSE_OUT)
    through(HOUSE_IN)                                                   # the game puts the player before the door, with their back to it
    eyes(1)
    away = float(wire.script('player.GetAngle Z'))
    for name, turn, down in (('exit', 180, 0), ('exit-low', 180, 45), ('floor', 0, 88), ('side-wall', 90, 0), ('other-wall', 270, 0)):
        stream_wire.checked(f'player.SetAngle Z {(away + turn) % 360:.2f}', f'player.SetAngle X {down}')
        time.sleep(1)
        steps.check(name)
    stream_wire.checked('player.SetAngle X 0')


def sky(steps):
    eyes(1)
    stream_wire.checked('player.SetAngle X -88')
    time.sleep(1)
    steps.check('sky')
    stream_wire.checked('player.SetAngle X 0')


def water(steps, name, place):
    """Water makes the game leave the world's picture for a while and come back to it."""
    wire.order('console', 'cow WastelandNV ' + place, 60)
    time.sleep(2)
    if not wire.wait('loading', '0', 60):
        raise RuntimeError(f'Never loaded the water: alive {wire.alive()}, {state()}')
    time.sleep(4)
    room.quiet()
    steps.both(name)


ONLY = os.environ.get('LIGHT_STEPS_ONLY', '').split()                   # some parts, while one of them is being worked on


def wanted(part):
    return not ONLY or part in ONLY


def run(folder, pid, trial):
    steps = Steps(folder, pid)
    (wire.WIRE.parent / 'game/rays.txt').write_text(f'{light_views.LIGHT} 0')
    trial.say('go', wire.order('console', 'coc GSDocMitchellHouse', 60))
    time.sleep(2)
    if not wire.wait('loading', '0', 60):
        raise RuntimeError('Never loaded the house')
    time.sleep(3)
    room.quiet()
    stream_wire.checked('SetInCharGen 0', 'player.SetGhost 1', 'EnablePlayerControls')
    if wanted('house'):
        steps.both('house')
        steps.attempt('pip-boy', lambda: menu(steps, 'pip-boy', PIP_BOY))
        steps.attempt('sitting', lambda: sit(steps))
    if wanted('close'):
        steps.attempt('close', lambda: close(steps))
    for name, number in (('goodsprings', HOUSE_OUT), ('saloon', SALOON_IN), ('goodsprings-again', SALOON_OUT)):
        if name == 'saloon':
            eyes(0)                                                     # through this door in third person, and nothing touched afterwards
        through(number)
        if wanted('doors'):
            steps.check(name + '-arrived')
            steps.both(name)
        if name == 'saloon' and wanted('talk'):
            steps.attempt('talk', lambda: talk(steps))
    for name, step in (('switching', switching), ('third-doors', doors_in_third), ('sky', sky), ('aim', aim), ('vats', vats), ('loaded', again), ('river', lambda it: water(it, 'river', '18 -12')), ('lake', lambda it: water(it, 'lake', '14 10'))):
        if wanted(name):
            steps.attempt(name, lambda: step(steps))
    for line in light_views.renderer_log().splitlines():
        if 'light stopped' in line or 'light back' in line or 'rays disabled' in line:
            print(line, flush=True)
    failed = [row['step'] for row in steps.rows if not row['passed']]
    print('Light steps', len(steps.rows) - len(failed), 'of', len(steps.rows), 'passed, not', failed, flush=True)
    trial.check_shared(traversal=False)
    if ONLY:
        print('Only', *ONLY, flush=True)
    if failed:
        raise RuntimeError('The light went out in: ' + ', '.join(failed))
    trial.say('complete')
