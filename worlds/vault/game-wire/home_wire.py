"""The bag, the key, the broken truck, the drive home and the yard, in the private flat game with Tale of Two Wastelands.

FC_HOME says from which land: mojave, capital or both. How one gets there has tests of its own, so here the driver is set down in the
land with the marks an arrival leaves. Everything after that is done as a player does it, except for walking.
"""
import os
import time

import boxes
import hill_wire
import machine_wire as desk
import trip_wire
import wire
from locker import query, require
from room import do

PLUGINS, EXTRA_MODS, WISHES = trip_wire.PLUGINS, trip_wire.EXTRA_MODS, trip_wire.WISHES
prepare, before_launch = hill_wire.prepare, trip_wire.before_launch
BAG, MARK, DOOR, GRILLE, REAR = '000B19', '000B1A', '001961', '001962', '001963'
TRUCK, KEY = '001901', '001902'
YARD, ROAD = '000D00 kind 57', '000A00 kind 57'
# Number of the land, the scene that brought one there, what one chose in it, and where the bag waits.
LANDS = {'mojave': (1, 1, 2, ('FalloutNV.esm', '103E61')), 'capital': (2, 3, 1, ('Fallout3.esm', '024720'))}


def say(*words):
    print('Home', *words, flush=True)


def look(label):
    say('state', label, 'stage', query(TRUCK, 'GetStage rThing'), 'fault', desk.value('_FCTruckState'), 'parked', desk.value('_FCTruckParked'),
        'drive', desk.value('_FCTruckDrive'), 'run', desk.value('_FCTruckRun'), 'at', *(wire.script('player.GetPos ' + axis) for axis in 'XYZ'), wire.state().get('fps'))
    desk.diagnostic_frame('home-' + label)


def arrive(name):
    """Diagnostic: the marks an arrival leaves, and the game's own beginning is taken as over."""
    place, scene, choice, (plugin, goal) = LANDS[name]
    marks = {'_FCTripTo': place, '_FCTripDraw': 1, '_FCTripFamily': 0, '_FCTripScene': scene, '_FCTripChoice': choice, '_FCTripPhase': 8}
    say('packed', do(*(f'player.AuxVarSetFlt "{key}" {value}' for key, value in marks.items()),
                     'let rKit := CompileScript "FCVault/Kit.txt"', f'Call rKit {place}',
                     f'player.AuxVarSetFlt "_FCTripOrigin" {place}', 'player.AuxVarSetFlt "_FCTripPhase" 0', 'player.AuxVarErase "_FCTripTo"',
                     f'let rGoal := GetFormFromMod "{plugin}" "{goal}"', 'player.MoveTo rGoal', refs='ref rKit\nref rGoal\n'))
    time.sleep(9)
    require(desk.value('_FCDPacked'), '1', 'bag packed')
    look(name + '-door')
    say('bag', query(BAG, 'rThing.GetDistance player'), 'key in it', query(KEY, f'(GetFormFromMod "OpenNV.esp" "{BAG}").GetItemCount rThing'))


def take_bag(name):
    desk.take_action(BAG)
    desk.until('MenuMode 1008', '1', 6)
    time.sleep(.8)
    look(name + '-bag')
    require(do('ClickMenuButton "ContainerMenu#10"'), '1', 'take all')
    time.sleep(1.2)
    if wire.state().get('message') == '1':
        desk.expect('Yes')
    desk.until('MenuMode 1008', '0', 6)
    time.sleep(1.5)
    require(query(KEY, 'player.GetItemCount rThing'), '1', 'the key')


def beside(part, ahead=0, aside=-120):
    """Next to one part of the truck, looking at it."""
    require(do(f'let rIt := GetFormFromMod "OpenNV.esp" "{part}"', f'player.MoveTo rIt {aside} {ahead} -60',
               'player.SetAngle Z ((player.GetAngle Z) + (player.GetHeadingAngle rIt))', 'player.SetAngle X 8', refs='ref rIt\n'), '1', 'beside ' + part)
    time.sleep(.8)


def use(part, ahead=0, aside=-120):
    beside(part, ahead, aside)
    desk.take_action(part)


def choose(words):
    require(wire.wait('message', '1', 6), True, 'the question before ' + words)
    say('question', boxes.buttons())
    desk.expect(words)
    time.sleep(.8)


def beside_truck():
    do(f'let rIt := GetFormFromMod "OpenNV.esp" "{MARK}"', 'player.MoveTo rIt -420 420 40', 'player.SetAngle Z 135', refs='ref rIt\n')
    time.sleep(9)


def repair(name, use=use):
    """Every step of the repair. ``use`` gets the driver to a part and uses it."""
    look(name + '-truck')
    use(DOOR)
    look(name + '-at-door')
    fault = desk.value('_FCTruckState')
    if fault in '12':
        use(GRILLE, 120, 0)
        choose('Check the rear panel')
    use(REAR, -120, 0)
    look(name + '-rear')
    choose({'1': 'Take the spare', '2': 'Take the jack', '3': 'Drain', '4': 'Keep the bed'}[fault])
    use(GRILLE, 120, 0)
    look(name + '-engine')
    choose({'1': 'Call for a jump', '2': 'Call the wrecker', '3': 'Call the service', '4': 'Call the heater'}[fault])
    time.sleep(3)
    look(name + '-runs')


def gates():
    """Everything TruckReturn.txt asks before it lets the driver in."""
    say('gates', 'phase', desk.value('_FCTripPhase'), 'go', desk.value('*FCTruckGo'), 'drive', desk.value('_FCTruckDrive'), 'stage', query(TRUCK, 'GetStage rThing'),
        'fault', desk.value('_FCTruckState'), 'parked', desk.value('_FCTruckParked'), 'keys', query(KEY, 'player.GetItemCount rThing'),
        'away', query(DOOR, 'player.GetDistance rThing'), 'fight', wire.script('player.IsInCombat'), 'controls off', wire.script('GetPlayerControlsDisabled 1 0 0 0 0 0 0'),
        'goal', wire.script('(player.AuxVarGetRef "_FCDGoal") == (player.AuxVarGetRef "_FCTruckHome")'))


def pieces():
    """The eleven pieces of the truck: hidden or not, and where."""
    say('retry', desk.value('*FCTruckRetry'), 'fixed', desk.value('*FCTruckFixed'))
    for k in range(11):
        number = f'{0x1960 + k:06X}'
        say('piece', number, 'hidden', query(number, 'rThing.GetDisabled'), *(query(number, 'rThing.GetPos ' + axis) for axis in 'XYZ'), query(number, 'rThing.GetAngle Z'))


def drive_home(name):
    use(DOOR)
    gates()
    pieces()
    choose('Drive 77 home')
    if not wire.wait('cell', ROAD, 12):
        gates()
        look(name + '-no-cab')
        raise RuntimeError('The truck did not take the driver in')
    time.sleep(3)
    look(name + '-cab')
    hill_wire.pedal(1)
    end, k = time.monotonic() + 110, 0
    while time.monotonic() < end and YARD not in str(wire.state().get('cell')):
        time.sleep(9)
        k += 1
        if k < 9:
            look(f'{name}-road-{k}')
    hill_wire.pedal(0)
    require(wire.wait('cell', YARD, 20), True, 'the yard')
    time.sleep(4)
    look(name + '-yard')
    say('job done', query(TRUCK, 'GetQuestCompleted rThing'))


def run(profile):
    trip_wire.verify_issued(profile)
    for name in os.environ['FC_HOME'].split():
        say('try', name)
        arrive(name)
        take_bag(name)
        beside_truck()
        repair(name)
        drive_home(name)
