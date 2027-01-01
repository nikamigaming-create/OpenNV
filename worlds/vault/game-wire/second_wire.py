"""The second trip in the private flat game with Tale of Two Wastelands: a land one knows, a land one does not, and 77 lost on the way.

FC_SECOND names the trials, one after another: known, lost, home, capital, mojave. The first trip has tests of its own, so here the driver
gets the marks it leaves. The plate is handed to the map's own function, and the drives are cut short. What comes after is the mod's own.
"""
import math
import os
import time

import birth_wire
import boxes
import hill_wire
import land_wire
import machine_wire as desk
import trip_wire
import wire
from locker import query, require
from room import do

PLUGINS, EXTRA_MODS, WISHES = trip_wire.PLUGINS, trip_wire.EXTRA_MODS, trip_wire.WISHES
prepare, before_launch = hill_wire.prepare, trip_wire.before_launch
ROAD, DOOR, FIRST_TRUCK = '000A00 kind 57', '001961', '001901'
ANCHOR, THERE = '001E26', '001E27'
MARKS = '_FCTripPhase _FCTripTo _FCTripOrigin _FCLandSeen _FCLiveOn _FCLiveLand _FCLandTruck _FCLandWhere _FCLandList _FCLandLists *FCLandHeld *FCLandParked *FCRide'
SCRIPTS = 'LandHere LandCome LandWorld LandSpot LandArrive LandGear LandTruck LandMap TripMap TripTick Travel LiveEnd LiveStart'


def say(*words):
    print('Home', *words, flush=True)


def look(label):
    say(label, ' '.join(f'{k.strip("*_")[2:]}={desk.value(k)}' for k in MARKS.split()), 'at', *(wire.script('player.GetPos ' + axis) for axis in 'XYZ'),
        'cell', wire.state().get('cell'), 'fps', wire.state().get('fps'))
    desk.diagnostic_frame('second-' + label)


def been(first, *others):
    """Diagnostic: the first trip is over, 77 stands at home, and one has seen the others."""
    seen = sum(1 << land for land in others)
    lines = [f'player.AuxVarSetFlt "_FCTripOrigin" {first}', f'player.AuxVarSetFlt "_FCLandSeen" {seen}', 'player.AuxVarSetFlt "_FCTripPhase" 0',
             'player.AuxVarErase "_FCLandTruck"', 'player.AuxVarErase "_FCLiveOn"', f'let rIt := GetFormFromMod "OpenNV.esp" "{FIRST_TRUCK}"',
             'StartQuest rIt', 'CompleteQuest rIt']
    say('been', do(*lines, refs='ref rIt\n'), 'first truck done', query(FIRST_TRUCK, 'GetQuestCompleted rThing'))


def cab():
    if not wire.wait('cell', ROAD, 15):
        look('no-cab')
        say('what the map asked', do('let rIt := CompileScript "FCVault/LandSpot.txt"', 'let rThere := GetFormFromMod "OpenNV.esp" "001E27"', 'player.AuxVarSetFlt "*FCTold" (Call rIt 1 4 rThere)',
                                      refs='ref rIt\nref rThere\n'), 'spot', desk.value('*FCTold'), 'live count', desk.value('_FCLiveCount'), 'to', wire.script('player.AuxVarGetRef "_FCLiveTo"'),
            'at', *(query(THERE, 'rThing.GetPos ' + axis) for axis in 'XYZ'))
        raise RuntimeError('No cab')


def cut_short():
    """On the road, and then at its end: the live road ends by itself once nothing is left of it."""
    cab()
    time.sleep(2)
    look('cab')
    # An encounter that has begun already would want its own end first.
    say('road', *(f'{name} {desk.value(name)}' for name in ('_FCLiveStep', '_FCLiveRow', '_FCLiveCount', '_FCLiveLeft', '_FCLiveNext', '*FCRoadSpeed')))
    do('player.AuxVarSetFlt "_FCLiveRow" (player.AuxVarGetFlt "_FCLiveCount")', 'player.AuxVarSetFlt "_FCLiveLeft" 900', 'player.AuxVarSetFlt "_FCLiveStep" 0')
    hill_wire.pedal(1)
    end = time.monotonic() + 60
    while time.monotonic() < end and ROAD in wire.state().get('cell', ''):
        if wire.state().get('message') == '1':          # the add-ons speak up whenever they like, and the road waits for a click
            answered()
            hill_wire.pedal(1)
        time.sleep(.5)
    hill_wire.pedal(0)
    time.sleep(5)


def end_of_drive(how):
    """Diagnostic: the drive ends as it does after a robbery."""
    cab()
    time.sleep(1.5)
    do('let rEnd := CompileScript "FCVault/LiveEnd.txt"', f'Call rEnd {how}', refs='ref rEnd\n')
    time.sleep(8)


def answered():
    """The game's own notices, such as the one for The Pitt, wait for a click. A player gives it."""
    for _ in range(4):
        if wire.script('MenuMode 1001') != '1':
            return
        say('notice clicked away', boxes.buttons(), wire.script(f'ClickMenuButton "{boxes.LIST}/*:0"'))
        time.sleep(1)


def beside(number, label, away=(-330, -330)):
    require(do(f'let rIt := GetFormFromMod "OpenNV.esp" "{number}"', f'player.MoveTo rIt ({away[0]}) ({away[1]}) 60',
               'player.SetAngle Z ((player.GetAngle Z) + (player.GetHeadingAngle rIt))', 'player.SetAngle X 14', refs='ref rIt\n'), '1', 'beside ' + label)
    time.sleep(4)
    answered()
    do(f'let rIt := GetFormFromMod "OpenNV.esp" "{number}"', 'player.SetAngle Z ((player.GetAngle Z) + (player.GetHeadingAngle rIt))', refs='ref rIt\n')
    time.sleep(.6)
    look(label)


def at_door(label):
    """On the driver's side, whichever way the truck looks."""
    yaw = math.radians(float(query(DOOR, 'rThing.GetAngle Z')))
    beside(DOOR, label, (round(-120 * math.cos(yaw)), round(120 * math.sin(yaw))))


def part(number, label, offset=(-60, -60)):
    """Right before a part, with the eyes on it: does it lie there, and does the game give it to a hand?"""
    beside(number, label, offset)
    drop, away = (float(query(number, f'(player.GetPos {axis}) - (rThing.GetPos {axis})')) for axis in 'ZX')
    side = float(query(number, '(player.GetPos Y) - (rThing.GetPos Y)'))
    do(f'player.SetAngle X {math.degrees(math.atan2(drop + 117, math.hypot(away, side))):.1f}')
    time.sleep(.5)
    look(label)
    say(label, 'eyes over it', round(drop + 117), 'away', round(math.hypot(away, side)), 'crosshair', wire.script('GetCrosshairRef'), 'wanted', number)
    return query(number, 'GetCrosshairRef == rThing') == '1'


def parts(land, name):
    quest = f'{0x1E80 + land:06X}'
    say('list', name, 'stage', query(quest, 'GetStage rThing'), 'running', query(quest, 'GetQuestRunning rThing'),
        'goals', *(query(quest, f'GetObjectiveDisplayed rThing {goal}') for goal in (10, 20, 30)))
    for k in range(3):
        part(f'{0x1E90 + 3 * land + k:06X}', f'{name}-part-{k}')


def pick(number):
    say('plate', number, land_wire.pick(number), 'box', wire.state().get('message'), 'ride', desk.value('*FCRide'))


def known(profile):
    """The Mojave again: the road, 77 at the other end, and home."""
    been(1)
    pick(1)
    cut_short()
    look('known-there')
    beside(ANCHOR, 'known-truck')
    at_door('known-door')
    desk.take_action(DOOR)
    cut_short()
    look('known-home')


def lost(profile):
    """Robbed on the way there: a list, three parts, and all of it a second time."""
    been(1)
    for turn in ('lost', 'again'):
        pick(1)
        end_of_drive(2)
        look(turn + '-there')
        if turn == 'lost':
            parts(1, turn)
        say(turn, 'parts lie', *(wire.script(f'(player.AuxVarGetRef "_FCLandPart" {k}).GetDistance player') for k in range(3)))
        do(*(line for item in ('033BC6', '022102', '13B2B2') for line in (f'let rIt := GetFormFromMod "FalloutNV.esm" "{item}"', 'player.AddItem rIt 1 1')), refs='ref rIt\n')
        beside(ANCHOR, turn + '-truck')
        at_door(turn + '-door')
        desk.take_action(DOOR)
        time.sleep(1.5)
        look(turn + '-fixed')
        desk.take_action(DOOR)
        cut_short()
        look(turn + '-home')


def home(profile):
    """Robbed on the way home: one wakes in the land one left."""
    been(1)
    do('player.AuxVarSetFlt "_FCLiveLand" (0 - 1)', 'player.AuxVarSetFlt "*FCRide" 1')
    end_of_drive(3)
    look('home-back')


def arrival(land, name, scene):
    answered()
    birth_wire.go() if land == 2 else hill_wire.go()
    do('player.AuxVarSetFlt "_FCTripChoice" 1', 'player.AuxVarSetFlt "_FCTripPhase" 7')
    end = time.monotonic() + 60
    while time.monotonic() < end and birth_wire.answer('_FCTripPhase') != '0':
        time.sleep(.5)
    time.sleep(3)
    answered()
    look(name + '-woken')
    parts(land, name)
    beside(ANCHOR, name + '-truck', (-420, 420))


def capital(profile):
    """The Capital for somebody who began in the Mojave: grown up, outside the door of Vault 101."""
    been(1)
    arrival(2, 'capital', 3)
    say('main quest', wire.script('GetStage (GetFormFromMod "Fallout3.esm" "014E87")'), wire.script('GetQuestRunning (GetFormFromMod "Fallout3.esm" "014E87")'))


def mojave(profile):
    """The Mojave for somebody who began in the Capital: at Doc Mitchell's, without his questions."""
    been(2)
    arrival(1, 'mojave', 1)
    say('clinic', wire.script('GetStage (GetFormFromMod "FalloutNV.esm" "104C1C")'))


def run(profile):
    trip_wire.verify_issued(profile)
    say('scripts that do not compile', [name for name in SCRIPTS.split() if wire.script(f'CompileScript "FCVault/{name}.txt"') in ('0', '<null>', 'form 00000000 kind 0', '')])
    for name in os.environ['FC_SECOND'].split():
        say('try', name)
        globals()[name](profile)
