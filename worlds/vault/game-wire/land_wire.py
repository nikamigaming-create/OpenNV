"""The roads to Vault 13, Arroyo, the Midwest and Florida in the private flat game. FC_LAND says which, one after another: vault13, arroyo, midwest, florida.

    python land_wire.py land_wire --target ttw --hall <hall>          run by local/bench/lane.sh

The lands are read where they were built and never copied. They are linked into the private profile for the length of one run.
"""
import argparse
import os
from pathlib import Path
import sys
import time

if __name__ != '__main__':
    import hill_wire
    import machine_wire as desk
    import trip_wire
    import wire
    from room import do
    EXTRA_MODS, WISHES, before_launch = trip_wire.EXTRA_MODS, trip_wire.WISHES, trip_wire.before_launch

TREES = Path('D:/code/OpenNV/.claude/worktrees')
WORLDS = TREES / 'bespoke-towns/local/worlds/built'
LANDS = {'vault13': (3, {'Southern California': WORLDS / 'fallout-1/Data'}, ('FCFallout1.esp',)),
         'arroyo': (4, {'New California': WORLDS / 'fallout-2/Data'}, ('FCFallout2.esp',)),
         'midwest': (5, {'The Midwest': Path('D:/code/OpenNV/local/worlds/built-tactics/Data')}, ('FCTactics.esp',)),
         'florida': (7, {'High Water': Path('D:/code/OpenNV/local/high-water/mod')}, ('HighWater.esp',))}
TRIED = os.environ.get('FC_LAND', 'vault13').split()
MODS = {name: folder for land in TRIED for name, folder in LANDS[land][1].items()}
PLUGINS = tuple(plugin for land in TRIED for plugin in LANDS[land][2])
LAND = TRIED[0]
NUMBER = LANDS[LAND][0]
ROAD = '000A00 kind 57'
MARKS = '_FCTripPhase _FCTripTo _FCLandStep _FCLandBeat _FCTripTime _FCTripLeft *FCRoadSpeed *FCRoadSide _FCLandTruck'


def prepare(root):
    return {**trip_wire.prepare(root), **MODS}


def say(*words):
    print('Land', *words, flush=True)


def value(name):
    return desk.value(name)


def look(label):
    say(label, ' '.join(f'{k.strip("*_")[2:]}={value(k)}' for k in MARKS.split()), 'at', wire.script('player.GetPos X'), wire.script('player.GetPos Y'),
        wire.script('player.GetPos Z'), 'cell', wire.state().get('cell'), 'fps', wire.state().get('fps'))
    desk.diagnostic_frame('land-' + label)


def pick(number):
    """Diagnostic: the plate is handed to the map's own function, without the walk round the table."""
    return do(f'let rPlate := BuildRef (GetModIndex "OpenNV.esp") {2463 + number}', 'let rMap := CompileScript "FCVault/TripMap.txt"', 'Call rMap rPlate',
              refs='ref rPlate\nref rMap\n')


def until(name, wanted, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if float(value(name)) >= wanted:
            return True
        time.sleep(.1)
    say('waited in vain for', name, wanted, 'found', value(name))
    return False


def use(expected):
    seen = wire.script('GetCrosshairRef')
    before = value('_FCLandBeat')
    do('TapControl 5')
    time.sleep(.4)
    say('use of', expected, 'sees', seen, 'beat', before, '->', value('_FCLandBeat'))


def board():
    """What the board says about lands that are not there."""
    for number in sorted({3, 4, 5, 7} - {LANDS[land][0] for land in TRIED}):
        say('plate', number, pick(number), 'menu', wire.script('GetActiveMenuMode'))
        time.sleep(.6)
        look(f'{LAND}-board-{number}')
        do('CloseActiveMenu')
        time.sleep(.6)


def road():
    say('pick', pick(NUMBER))
    if not wire.wait('cell', ROAD, 20):
        raise RuntimeError('No cab')
    until('_FCTripPhase', 3, 8)
    do('player.AuxVarSetFlt "*FCRoadTrial" 1', 'player.AuxVarSetFlt "*FCRoadTrial" .8 1')
    time.sleep(6)
    look(LAND + '-road')
    do('player.AuxVarSetFlt "_FCTripLeft" 3200')
    if NUMBER == 7:
        time.sleep(1.4)
        look(LAND + '-water')
    until('_FCLandStep', 1, 25)


def vault13():
    until('_FCLandBeat', 1, 5)
    time.sleep(1.2)
    look('vault13-night')
    use('door')
    until('_FCLandBeat', 4, 8)
    time.sleep(.6)
    look('vault13-noon')
    use('door')
    until('_FCLandBeat', 7, 8)
    time.sleep(1.5)
    look('vault13-dusk')
    time.sleep(4.4)
    look('vault13-crack')


def arroyo():
    until('_FCLandBeat', 1, 5)
    time.sleep(1.2)
    look('arroyo-load')
    use('load')
    time.sleep(.6)
    look('arroyo-spark')
    time.sleep(5.5)
    look('arroyo-fire')


def midwest():
    for moment in ('far', 'near', 'over'):
        time.sleep(1.7)
        look('midwest-' + moment)
    until('_FCLandBeat', 2, 6)
    time.sleep(1.3)
    look('midwest-chain')
    do('player.SetAngle X 62')
    time.sleep(.5)
    look('midwest-boots')
    do('player.SetAngle X -30')
    hill_wire.pedal(1)
    time.sleep(6)
    look('midwest-climb')
    until('_FCLandBeat', 3, 25)
    hill_wire.pedal(0)


def florida():
    time.sleep(3.2)
    look('florida-sign')
    do('player.SetAngle Z 303', 'player.SetAngle X 22')
    time.sleep(.6)
    look('florida-handle')
    use('handle')


def truck():
    """Diagnostic: straight to the marker, with the parts put into the pockets."""
    marker = {3: '"FCFallout1.esp" "001100"', 4: '"FCFallout2.esp" "001100"', 5: '"FCTactics.esp" "040013"', 7: '"HighWater.esp" "001440"'}[NUMBER]
    import second_wire
    say('objectives', [wire.script(f'GetObjectiveDisplayed (BuildRef (GetModIndex "OpenNV.esp") {7808 + NUMBER}) {n}') for n in (10, 20, 30, 40)])
    do(f'let rMark := GetFormFromMod {marker}', 'player.MoveTo rMark', refs='ref rMark\n')
    time.sleep(5)
    until('*FCLandParked', 1, 12)
    if value('*FCLandParked') == '0':
        say('truck by hand', *(do('let rMark := BuildRef (GetModIndex "OpenNV.esp") 7718', 'let rBody := CompileScript "FCVault/TruckBody.txt"', 'let iParts := Call rBody rMark 1 30',
                                  'player.AuxVarSetFlt "*FCProbe" iParts', refs='ref rMark\nref rBody\nint iParts\n') and value('*FCProbe') for _ in range(4)))
        for n in (7718, *range(6496, 6507)):
            say('part', n, *(wire.script(f'(BuildRef (GetModIndex "OpenNV.esp") {n}).{what}') for what in ('GetPos X', 'GetPos Y', 'GetPos Z', 'GetAngle Z', 'GetDisabled', 'GetParentWorldspace')))
    second_wire.beside('001E26', LAND + '-truck')
    second_wire.at_door(LAND + '-truck-door')
    desk.take_action(second_wire.DOOR)
    say('without the parts', value('_FCLandTruck'))
    for part in ('033BC6', '022102', '13B2B2'):
        do(f'let rPart := GetFormFromMod "FalloutNV.esm" "{part}"', 'player.AddItem rPart 1 1', refs='ref rPart\n')
    time.sleep(1)
    desk.take_action(second_wire.DOOR)
    time.sleep(2)
    say('with them', value('_FCLandTruck'))
    look(LAND + '-truck-runs')
    desk.take_action(second_wire.DOOR)
    second_wire.cut_short()
    look(LAND + '-home')


def back():
    """Diagnostic: the driver stands before the map again."""
    do('let rStand := GetFormFromMod "OpenNV.esp" "000A62"', 'player.MoveTo rStand', refs='ref rStand\n')
    time.sleep(6)


def known():
    """The same plate once more. It is a plain road now, and nobody is given a second bag."""
    say('pick again', pick(NUMBER))
    if not wire.wait('cell', ROAD, 20):
        raise RuntimeError('No cab')
    until('_FCTripPhase', 3, 8)
    do('player.AuxVarSetFlt "_FCTripLeft" 1500')
    end = time.monotonic() + 40
    while time.monotonic() < end and (value('_FCTripPhase') not in ('0', '0.0') or ROAD in str(wire.state().get('cell'))):
        time.sleep(.3)
    time.sleep(3)
    look(LAND + '-known')


def signed(profile):
    """Another mod may open a box after a load. The name on the license comes back as soon as no menu is open."""
    try:
        trip_wire.verify_issued(profile)
    except RuntimeError as wrong:
        if 'preserved name' not in str(wrong):
            raise
        say(wrong, 'menu', wire.script('GetActiveMenuMode'))
        desk.diagnostic_frame('land-loaded')
        do('CloseActiveMenu')
        time.sleep(3)
        say('name', wire.script('player.GetName'), 'cell', wire.state().get('cell'), 'menu', wire.script('GetActiveMenuMode'))


def run(profile):
    global LAND, NUMBER
    signed(profile)
    if os.environ.get('FC_BOARD'):
        board()
    for LAND in TRIED:
        NUMBER = LANDS[LAND][0]
        trip()
        back()
    if os.environ.get('FC_KNOWN'):
        known()


def trip():
    road()
    globals()[LAND]()
    end = time.monotonic() + 45
    while time.monotonic() < end and (value('_FCTripPhase') not in ('0', '0.0') or ROAD in str(wire.state().get('cell'))):
        time.sleep(.3)
    time.sleep(5)
    look(LAND + '-woken')
    say('seen', value('_FCLandSeen'))
    truck()


def main():
    """private_run.py with this file as its worker, so that its list of tests stays as it is."""
    import private_run
    takes = argparse.ArgumentParser.add_argument

    def open_list(parser, *names, **more):
        if names == ('test',):
            more.pop('choices', None)
        return takes(parser, *names, **more)

    argparse.ArgumentParser.add_argument = open_list
    private_run.__file__ = str(Path(__file__).resolve())
    launch = private_run.booth.launch

    def told(*given):
        result = launch(*given)
        log = private_run.booth.qa / 'desktop-test.log'
        if log.is_file():
            print('\n'.join(line for line in log.read_text(errors='replace').splitlines() if line.startswith('Land ')))
        return result

    private_run.booth.launch = told
    return private_run.main()


if __name__ == '__main__':
    sys.exit(main())
