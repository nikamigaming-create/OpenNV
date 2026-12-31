"""The whole first job in one flat TTW: New, license, the hill, the doctor, the bag, Truck 77, the road home and the yard.

FC_FROM starts at a milestone an earlier run reached (licensed, awake, discharged, goodsprings, repaired). The truck is driven with the real walking keys and things
are used with the real Use key. Whatever a player would not have done is an assist: it is named as it happens and counted at the end.
"""
import math
import os
from pathlib import Path
import shutil
import time

import boxes
import hill_wire
import home_wire
import machine_wire as desk
import map_focus
import private_keys
import recovery_wire
import studio_start as seed
import trip_wire
import wire
from locker import query, require
from room import do

PLUGINS, EXTRA_MODS, WISHES = trip_wire.PLUGINS, trip_wire.EXTRA_MODS, trip_wire.WISHES
NATIVE_SOUND = True                          # a spoken line only ends where the game's own sound plays it
KEPT = Path(__file__).resolve().parents[1] / 'asterisk-build/mojave'
VAULT, CAB, HOUSE, YARD = '000800 kind 57', '000A00 kind 57', '103DF9 kind 57', '000D00 kind 57'
MOJAVE = 'out of doors'
FORWARD, BACK, LEFT, RIGHT, USE = 0, 1, 2, 3, 5
EYE = 118                                   # how high the eyes are over the feet
BEGAN = time.monotonic()
assists = []


def prepare(root):
    return {**trip_wire.prepare(root), 'Test keyboard': private_keys.adapter()}


def say(*words):
    print('Mojave', round(time.monotonic() - BEGAN), *words, flush=True)


def assist(what):
    assists.append(what)
    say('ASSIST', len(assists), what)


# --- milestones -------------------------------------------------------------------------------------------------------------------------------

def pair(folder, name):
    return [folder / f'Mojave-{name}{end}' for end in ('.fos', '.nvse')]


def before_launch(profile):
    """Only a milestone of our own goes into the disposable profile."""
    begin = os.environ.get('FC_FROM')
    if not begin:
        return
    for source, target in zip(pair(KEPT, begin), pair(profile / 'saves', begin)):
        if source.resolve() != source or target.exists():
            raise RuntimeError('Expected a fresh profile and a milestone of this trial')
        shutil.copyfile(source, target)


def keep(profile, name):
    """Save as a player does between two stretches of the road, and keep the pair for a later run."""
    say('save', name, wire.order('console', f'save Mojave-{name}', 15))
    time.sleep(4)
    KEPT.mkdir(exist_ok=True)
    for source, target in zip(pair(profile / 'saves', name), pair(KEPT, name)):
        require(source.is_file() and source.stat().st_size > 100, True, 'milestone ' + source.name)
        shutil.copyfile(source, target)


def load(name, cell):
    say('load', name, wire.order('console', f'load Mojave-{name}', 15))
    time.sleep(3)
    require(wire.wait('loading', '0', 90), True, 'loaded ' + name)
    notices()
    there = wire.script('player.IsInInterior') == '0' if cell == MOJAVE else wire.wait('cell', cell, 20)
    require(there, True, 'place of ' + name)
    time.sleep(4)


# --- hands ------------------------------------------------------------------------------------------------------------------------------------

def hold(control, seconds=None):
    """Hold the key a player has on this control. Without a time it stays down until let go."""
    private_keys.set_key(private_keys.binding(control))
    if seconds:
        time.sleep(seconds)
        let_go()


def let_go():
    private_keys.set_key(0)


def stir():
    """Half a step aside and back. The game's own idle camera circles a player who touches nothing for two minutes, and any key ends it."""
    before = wire.script('IsPC1stPerson')
    private_keys.set_key(private_keys.binding(LEFT))
    time.sleep(.1)
    say('the test keyboard is heard', wire.script(f'IsControlPressed {LEFT}'))
    if before != '1':
        say('idle camera', 'after', wire.script('GetNumericINISetting "fAutoVanityModeDelay:Camera"'), 'seconds')
    hold(LEFT, .1)
    hold(RIGHT, .1)
    time.sleep(.4)
    require(wire.script('IsPC1stPerson'), '1', 'the driver sees through his own eyes')


def thing(number, plugin='OpenNV.esp'):
    return f'(GetFormFromMod "{plugin}" "{number}")'


def look_at(number, plugin='OpenNV.esp', up=0):
    """Turn the head to a thing until it is what the Use key would take."""
    it = thing(number, plugin)
    wanted = wire.script(it)
    turn = float(wire.script(f'(player.GetAngle Z) + (player.GetHeadingAngle {it})'))
    away = [float(wire.script(f'({it}.GetPos {axis}) - (player.GetPos {axis})')) for axis in 'XYZ']
    level = math.degrees(math.atan2(EYE - away[2] - up, max(1, math.hypot(*away[:2]))))
    for nod in (0, 4, -4, 8, -8, 13, -13, 19, -19, 26, -26):
        for side in (0, 5, -5, 11, -11):
            do(f'player.SetAngle Z {turn + side:.2f}', f'player.SetAngle X {max(-80, min(80, level + nod)):.2f}')
            time.sleep(.07)
            if wire.script('GetCrosshairRef') == wanted:
                return True
    say('nothing to use there', number, 'away', [round(a) for a in away], 'seen', wire.script('GetCrosshairRef'))
    return False


def use(number, plugin='OpenNV.esp'):
    if look_at(number, plugin):
        hold(USE, .14)
        time.sleep(.55)
        return
    assist(f'{number} used by script')
    do(f'let rIt := {thing(number, plugin)}', 'rIt.Activate player 1', refs='ref rIt\n')
    time.sleep(.55)


def notices(quiet=4, longest=60):
    """The game's and the add-ons' plain messages, each closed with its own button, until none has come for a while."""
    last, end = time.monotonic(), time.monotonic() + longest
    while time.monotonic() - last < quiet and time.monotonic() < end:
        if wire.state().get('message') == '1':
            words = boxes.buttons()
            say('notice', repr(wire.script('GetUIString "MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_MessageText/string"', 4))[:70], words)
            if [w.strip().lower() for w in words] != ['ok']:
                return
            boxes.press(words[0])
            last = time.monotonic()
        time.sleep(.3)


def now(label):
    state = wire.state()
    say(label, 'cell', state.get('cell'), 'at', state.get('x'), state.get('y'), state.get('z'), 'fps', state.get('fps'), 'slowest', state.get('slowest_ms'),
        'trip', desk.value('_FCTripPhase'), 'truck', desk.value('_FCTruckDrive'), 'health', wire.script('player.GetAV Health'))
    desk.diagnostic_frame('mojave-' + label.replace(' ', '-'))


# --- the job ----------------------------------------------------------------------------------------------------------------------------------

def license_signed(profile):
    desk.first()
    desk.through_opening()
    require(desk.card_count(), '0', 'no free card')
    for step in (desk.identify, desk.portrait, desk.dials, desk.printer, desk.pickup):
        step()
        stir()
    now('licensed')
    keep(profile, 'licensed')


def hill(profile):
    """Take the load at the map, drive, stop for the boy, look under the hood, and what waits there."""
    stir()
    map_focus.focus(profile, map_focus.MOJAVE)
    hold(USE, .3)
    assist('set on the map step')
    desk.expect('Take the load')
    require(wire.wait('cell', CAB, 15), True, 'the cab')
    desk.until('player.AuxVarGetFlt "_FCTripPhase"', '3', 12)
    hold(FORWARD)
    time.sleep(6)
    now('road')
    require(float(desk.value('*FCRoadSpeed')) > 100, True, 'the walking key drives the truck')
    end = time.monotonic() + 60
    while float(desk.value('_FCTripLeft')) > 4200 and time.monotonic() < end:
        time.sleep(.1)
    let_go()
    hold(BACK)
    hill_wire.step(1, 30)
    let_go()
    hill_wire.step(2, 9)
    time.sleep(6)
    now('boy at the window')
    do('player.SetAngle Z 303', 'player.SetAngle X 44')
    time.sleep(.6)
    say('door handle', wire.script('GetCrosshairRef'))
    hold(USE, .14)
    time.sleep(.6)
    if desk.value('_FCHillStep') == '2':
        use('001C49')
    hill_wire.step(4, 8)
    time.sleep(1.5)
    now('outside the cab')
    do('player.SetAngle X 16')
    time.sleep(1.5)
    say('lamp', wire.script('GetCrosshairRef'))
    hold(USE, .14)
    time.sleep(.8)
    if desk.value('_FCHillStep') == '4':
        use('0018B0')
    hill_wire.crosses('stop')


def doctor(profile):
    require(wire.wait('cell', HOUSE, 40), True, "the doctor's house")
    require(wire.wait('message', '1', 60), True, 'the first question')
    desk.until('player.AuxVarGetFlt "*FCLPaint"', '3', 60)
    desk.expect('Frankie West')
    trip_wire.review(profile, 'west', None)
    for words in ('Look at the slip', 'my signature', 'get the keys', 'mutt'):
        require(wire.wait('message', '1', 40), True, 'the page before ' + words)
        time.sleep(1.2)
        desk.expect(words)
    trip_wire.tags(diagnostic=False)
    trip_wire.traits(diagnostic=False)
    desk.until('player.AuxVarGetFlt "_FCWestArrival"', '7', 40)
    now('on his feet')
    keep(profile, 'awake')


def bag(profile):
    assist('set beside the bag and the door')
    recovery_wire.take_bag(profile)
    recovery_wire.goodbye()
    now('discharged')
    keep(profile, 'discharged')


def goodsprings(profile):
    recovery_wire.read_note(profile)
    use('103E61', 'FalloutNV.esm')
    if HOUSE in str(wire.state().get('cell')):
        assist('walked to the door by script')
        do(f'let rIt := {thing("103E61", "FalloutNV.esm")}', 'player.MoveTo rIt -90 0 0', refs='ref rIt\n')
        time.sleep(1)
        use('103E61', 'FalloutNV.esm')
    end = time.monotonic() + 30
    while (HOUSE in str(wire.state().get('cell')) or wire.state().get('loading') != '0') and time.monotonic() < end:
        time.sleep(.3)
    require(HOUSE in str(wire.state().get('cell')), False, 'out of the door')
    notices(quiet=12, longest=120)
    now('goodsprings')
    keep(profile, 'goodsprings')


def repair(profile):
    notices(quiet=40, longest=150)                          # the last add-on speaks up some 35 seconds after the one before
    assist('set beside the truck, part after part')
    home_wire.repair('mojave')
    now('repaired')
    keep(profile, 'repaired')


def drive_home():
    home_wire.gates()
    home_wire.beside(home_wire.DOOR)
    use(home_wire.DOOR)
    home_wire.choose('Drive 77 home')
    require(wire.wait('cell', CAB, 15), True, 'in 77')
    time.sleep(3)
    hold(FORWARD)
    end, shown = time.monotonic() + 240, 0
    while YARD not in str(wire.state().get('cell')) and time.monotonic() < end:
        if wire.state().get('message') == '1':
            say('asked on the road', boxes.buttons())
            raise RuntimeError('A question on the way home')
        if time.monotonic() > shown + 15:
            say('home stretch', desk.value('_FCTruckRun'), 'speed', desk.value('*FCRoadSpeed'))
            shown = time.monotonic()
        time.sleep(.5)
    let_go()
    require(wire.wait('cell', YARD, 20), True, 'the yard')
    time.sleep(5)
    now('yard')
    require(query(home_wire.TRUCK, 'GetQuestCompleted rThing'), '1', 'the job is done')


def belongings():
    return {'card': desk.card_count(), 'keys': query(home_wire.KEY, 'player.GetItemCount rThing'), 'caps': wire.script('player.GetItemCount Caps001'),
            'things': wire.script('player.GetNumItems'), 'level': wire.script('player.GetLevel'), 'name': wire.script('player.GetName'),
            'scores': desk.current(), 'job': query(home_wire.TRUCK, 'GetStage rThing'), 'doctor': wire.script(f'GetStage {thing("104C1C", "FalloutNV.esm")}')}


def reloaded(profile):
    before = belongings()
    say('in the yard with', before)
    keep(profile, 'home')
    load('home', YARD)
    after = belongings()
    require(after, before, 'the same driver after a load')
    now('reloaded')


def run(profile):
    begin = os.environ.get('FC_FROM', '')
    legs = [('', lambda: license_signed(profile)), ('licensed', lambda: hill(profile)), ('hill', lambda: doctor(profile)),
            ('awake', lambda: bag(profile)), ('discharged', lambda: goodsprings(profile)), ('goodsprings', lambda: repair(profile)), ('repaired', drive_home), ('yard', lambda: reloaded(profile))]
    names = [name for name, _ in legs]
    if begin:
        from license_wire import notice
        require(wire.wait('main_menu', '1', 70), True, 'start menu')
        time.sleep(8)
        notice()
        load(begin, {'licensed': VAULT, 'awake': HOUSE, 'discharged': HOUSE, 'goodsprings': MOJAVE, 'repaired': MOJAVE}[begin])
    try:
        for name, leg in legs[names.index(begin):]:
            leg()
    except Exception:
        let_go()
        if wire.alive():
            if wire.state().get('message') == '1':
                say('on the screen', boxes.buttons())
            now('stopped')
        raise
    finally:
        say('assists', len(assists), assists)
    say('LOOP COMPLETE')
