"""The roads to Vault 13, Arroyo, the Midwest and Florida in the private flat game. FC_LAND says which, one after another: vault13, arroyo, midwest, florida.

    python land_wire.py land_wire --target ttw --hall <hall>          run by local/bench/lane.sh

The lands are read where they were built and never copied. They are linked into the private profile for the length of one run.
"""
import ctypes
import os
from pathlib import Path
import subprocess
import sys
import time

if __name__ != '__main__':
    import boxes
    import private_keys
    import hill_wire
    import machine_wire as desk
    import trip_wire
    import wire
    from room import do
    EXTRA_MODS, WISHES, before_launch = trip_wire.EXTRA_MODS, trip_wire.WISHES, trip_wire.before_launch

LOCAL = next(parent / 'local' for parent in Path(__file__).resolve().parents if (parent / 'worlds/vault').is_dir())
WORLDS = LOCAL / 'worlds/built'
TACTICS = LOCAL / 'worlds' / ('tactics-stage' if os.environ.get('FC_TACTICS_STAGE') == '1' else 'built-tactics')


def classic_folder(game, name):
    """Choose a specific raw build for a trial or use the normal installed package."""
    if folder := os.environ.get('FC_BUILT'):
        return Path(folder) / game / 'Data'
    return WORLDS / ('OpenNV by Filthy Casuals - ' + name)


LANDS = {'vault13': (3, {'Southern California': classic_folder('fallout-1', 'Southern California')}, ('FCFallout1.esp',)),
         'arroyo': (4, {'New California': classic_folder('fallout-2', 'New California')}, ('FCFallout2.esp',)),
         'midwest': (5, {'The Midwest': TACTICS / 'Data'}, ('FCTactics.esp',)),
         'florida': (7, {'High Water': LOCAL / 'high-water/mod'}, ('HighWater.esp',))}
TRIED = os.environ.get('FC_LAND', 'vault13').split()
MODS = {name: folder for land in TRIED for name, folder in LANDS[land][1].items()}
PLUGINS = tuple(plugin for land in TRIED for plugin in LANDS[land][2])
LAND = TRIED[0]
NUMBER = LANDS[LAND][0]
ROAD = '000A00 kind 57'
MARKS = '_FCTripPhase _FCTripTo _FCLandStep _FCLandBeat _FCTripTime _FCTripLeft *FCRoadSpeed *FCRoadSide _FCLandTruck'


def prepare(root):
    for name in TRIED:
        _, folders, plugins = LANDS[name]
        for plugin in plugins:
            if not any((folder / plugin).is_file() for folder in folders.values()):
                raise FileNotFoundError(f'Missing local {plugin}')
    return {**trip_wire.prepare(root), **MODS, 'Test keyboard': private_keys.adapter()}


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
        try:
            current = float(value(name))
            if (current == 0 if wanted == 0 else current >= wanted):
                return True
        except ValueError:                                  # it loads, or it is gone
            what = pulse()
            if what.startswith('gone'):
                raise RuntimeError(f'The game is {what}, while waiting for {name}') from None
        time.sleep(.1)
    say('waited in vain for', name, wanted, 'found', value(name))
    return False


def use(expected):
    seen = wire.script('GetCrosshairRef')
    before = value('_FCLandBeat')
    press_use()
    time.sleep(.4)
    say('use of', expected, 'sees', seen, 'beat', before, '->', value('_FCLandBeat'))
    if not until('_FCLandBeat', int(float(before)) + 1, 2):
        raise RuntimeError(f'The {expected} did not respond to the private Use key')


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
    after_map()


def after_map():
    """The map or a signed through-ticket has dispatched the same story."""
    if not wire.wait('cell', ROAD, 20):
        raise RuntimeError('No cab')
    if not until('_FCTripPhase', 3, 8) or int(float(value('_FCTripTo'))) != NUMBER:
        raise RuntimeError('Wrong destination or missing story drive')
    do('player.AuxVarSetFlt "*FCRoadTrial" 1', 'player.AuxVarSetFlt "*FCRoadTrial" .8 1')
    time.sleep(6)
    look(LAND + '-road')
    do('player.AuxVarSetFlt "_FCTripLeft" 3200')
    if NUMBER == 7:
        time.sleep(1.4)
        look(LAND + '-water')
    if not until('_FCLandStep', 1, 25):
        raise RuntimeError('Missing destination scene')


def vault13():
    if not until('_FCLandBeat', 1, 5):
        raise RuntimeError('The Vault door never came into view')
    time.sleep(1.2)
    look('vault13-night')
    use('door')
    if not until('_FCLandBeat', 4, 8):
        raise RuntimeError('The first knock never advanced to noon')
    time.sleep(.6)
    look('vault13-noon')
    use('door')
    if not until('_FCLandBeat', 7, 8):
        raise RuntimeError('The second knock never advanced to dusk')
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
    watch(40)


def press_use():
    """Use the binding seen by this private game, without sending any desktop input."""
    private_keys.press(private_keys.binding(5))


def squad_order(order, label):
    """Use the shared G menu so followers stay clear of the truck parts."""
    private_keys.press(34)
    for choice in ('Everyone', label):
        found = boxes.press(choice)
        if found is not True:
            raise RuntimeError(f'No squad order {choice}: {found}')
    commands = [wire.script(f'''ref rMate
begin function {{}}
let rMate := player.AuxVarGetRef "_FCSquad" {n}
SetFunctionValue (rMate.AuxVarGetFlt "_FCSqMove")
end''') for n in range(3)]
    say('squad', label, commands)
    if commands != [str(order)] * 3:
        raise RuntimeError('Squad did not take the order')


def gather():
    """Stand by each part in the diagnostic. Test the bound key before any optional placement help."""
    import second_wire
    missing = []
    say('driver mortal, tgm off')
    for k, base in enumerate(('033BC6', '022102', '13B2B2')):
        held = f'let rPart := GetFormFromMod "FalloutNV.esm" "{base}"'

        def count():
            expression = f'ref rPart\nbegin function {{}}\n{held}\nSetFunctionValue (player.GetItemCount rPart)\nend'
            return int(float(wire.script(expression)))

        before = count()
        number = f'{0x1E90 + 3 * NUMBER + k:06X}'
        for offset in ((-60, -60), (55, 40), (0, -55), (-40, 35)):
            if second_wire.part(number, f'{LAND}-part-{k}', offset):
                press_use()
                break
            say('reticle obstructed, change approach before pressing Use', k, offset)
        after = count()
        say('part', k, 'before', before, 'after', after, 'health', wire.script('player.GetAV Health'))
        if after == before + 1:
            continue
        missing.append(k)
        if after == before and os.environ.get('FC_ASSIST_PARTS') == '1':
            say('ASSISTED part', k, 'added by script to isolate the return')
            do(held, 'player.AddItem rPart 1 1', refs='ref rPart\n')
            if count() == before + 1:
                continue
        raise RuntimeError(f'Part {k} did not enter inventory by key')
    say('parts requiring help', missing)


def killed():
    """The driver dies soon after the arrival. The game has to go on in the same land, not before the trip."""
    time.sleep(6)
    if do('player.Kill') != '1':
        raise RuntimeError('Could not issue death diagnostic')
    observed = False
    end = time.monotonic() + 40
    while time.monotonic() < end:
        if wire.alive():
            dead = wire.script('player.GetDead', 3)
            if dead == '1':
                observed = True
            if observed and dead == '0' and wire.state().get('loading') == '0':
                break
        time.sleep(.2)
    else:
        raise RuntimeError(f'Death and recovery incomplete: {observed=}, {pulse()}')
    time.sleep(3)
    look(LAND + '-after-death')
    say('after a death', 'seen', desk.value('_FCLandSeen'), 'here', wire.state().get('cell'))
    if int(float(desk.value('_FCLandSeen'))) & (1 << NUMBER) == 0:
        raise RuntimeError('Arrival lost on death')


def dock():
    """Skip the story ride, not the landing. The real boat must release its own seat before the parts trial."""
    if not until('*HWSeated', 1, 15):
        raise RuntimeError('The driver did not retake the airboat seat after the load')
    health = float(wire.script('player.GetAV Health'))
    say('diagnostic boat at raft, story skipped', 'health', health, 'tgm off')
    if do('let rBoat := player.AuxVarGetRef "*HWBoat"', 'player.AuxVarSetFlt "_HWBeat" 4',
          'rBoat.SetPosEx -330 1610 4', refs='ref rBoat\n') != '1':
        raise RuntimeError('Could not bring the boat to the raft')
    if not until('_HWBeat', 5, 12):
        raise RuntimeError('The boat did not land at the raft')
    time.sleep(2)
    after = float(wire.script('player.GetAV Health'))
    bound = wire.script('player.AuxVarSize "*HWBoat"')
    say('landed', 'health', after, 'seat', value('*HWSeated'), 'boat handles', bound, wire.state())
    if after <= 0 or float(value('*HWSeated')) != 0 or bound != '0' or float(wire.state()['y']) < 1200:
        raise RuntimeError('Driver did not disembark alive')


def truck():
    """Diagnostic: straight to the marker, then to each part, and back with them."""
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
    if value('_FCLandTruck') != '1':
        raise RuntimeError('Truck must start broken')
    if LAND == 'florida':
        squad_order(2, 'Wait here')
    gather()
    second_wire.at_door(LAND + '-truck-door')
    if LAND == 'florida':
        squad_order(1, 'Follow me')
    desk.take_action(second_wire.DOOR)
    time.sleep(2)
    say('with them', value('_FCLandTruck'))
    if value('_FCLandTruck') != '2':
        raise RuntimeError('Truck repair was not observed')
    look(LAND + '-truck-runs')
    desk.take_action(second_wire.DOOR)
    second_wire.cut_short()
    if not wire.up(40):
        raise RuntimeError("No reply after driving, " + pulse())
    end = time.monotonic() + 40
    while time.monotonic() < end and '000D00' not in str(wire.state().get('cell')):
        time.sleep(.5)
    time.sleep(6)
    if not wire.alive() or '000D00 kind 57' not in str(wire.state().get('cell')):
        raise RuntimeError('NOT at home, ' + pulse())
    look(LAND + '-home')
    say('at home', 'truck lost', value('_FCLiveTruckLost'), 'how', value('_FCLiveResult'))
    if wire.script('player.GetDead') != '0' or value('_FCLiveTruckLost') != '0' or value('_FCLiveResult') != '1':
        raise RuntimeError('The driver and Fleet 77 did not both get home')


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
        trip_wire.verify_identity()


def run(profile):
    signed(profile)
    hold_on()
    try:
        routes()
    finally:
        try:
            if not wire.alive():
                say('end', pulse())
        finally:
            KERNEL.CloseHandle(GAME)


def routes():
    global LAND, NUMBER
    if os.environ.get('FC_BOARD'):
        board()
    if os.environ.get('FC_STRAIGHT'):
        return straight(os.environ['FC_STRAIGHT'].split())
    for index, LAND in enumerate(TRIED):
        NUMBER = LANDS[LAND][0]
        trip()
        if index + 1 < len(TRIED) or os.environ.get('FC_KNOWN'):
            back()
    if os.environ.get('FC_KNOWN'):
        known()


def watch(seconds):
    """Follows the road's own numbers every half second until the land is reached, and says what the game does if it falls silent."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        now = wire.state()
        if not wire.alive() and now.get('loading') != '1':
            time.sleep(6)
            if not wire.alive():
                return say('silent', pulse(), now)
        say('watch', *(value(mark) for mark in ('_FCTripPhase', '_FCLandStep', '_FCLandBeat', '_FCTripTime')), now.get('cell'), now.get('loading'), now.get('frame'))
        if value('_FCTripPhase') in ('0', '0.0'):
            return
        time.sleep(.5)


KERNEL = ctypes.WinDLL('kernel32')
KERNEL.OpenProcess.restype = ctypes.c_void_p


def hold_on():
    """Keeps a hand on the game's process, so that it can still say how it ended after it is gone."""
    global GAME
    GAME = ctypes.c_void_p(KERNEL.OpenProcess(0x1000, False, int(wire.state()['process'])))
    if not GAME:
        raise ctypes.WinError()


def pulse():
    """What the game's process does while it is silent: gone, and with which number, busy or waiting."""
    code = ctypes.c_ulong()
    if not KERNEL.GetExitCodeProcess(GAME, ctypes.byref(code)):
        raise ctypes.WinError()
    if code.value != 259:
        return f'gone with {code.value:08X}'
    number = int(wire.state().get('process', '0'))
    ask = ['powershell', '-NoProfile', '-Command', f'(Get-Process -Id {number} -ErrorAction Stop).CPU']
    spent = []
    for _ in range(2):
        told = subprocess.run(ask, capture_output=True, text=True)
        if told.returncode:
            return 'gone'
        spent.append(float(told.stdout.strip().replace(',', '.')))
        time.sleep(3)
    return f'there, {spent[1] - spent[0]:.1f} s of work in about 3 s'


def straight(ways):
    """Into Florida without the drive: with its story asleep, by a bare move, after the clock was set, by the road's own last step,
    and by that step with the story woken twelve seconds later. Only the first way of a run finds everything untouched."""
    moves = {'asleep': ('player.AuxVarSetFlt "_HWBeat" 8',), 'plain': (), 'clock': ('set GameHour to 12',)}
    for way in ways:
        if way in ('cab', 'cab-asleep'):
            pick(7)
            until('_FCTripPhase', 3, 25)
            time.sleep(3)
            if way == 'cab-asleep':
                do('player.AuxVarSetFlt "_HWBeat" 8')
            do('player.AuxVarSetFlt "_FCTripPhase" 8')
            time.sleep(14)
            say('straight', way, 'alive' if wire.alive() else 'silent, ' + pulse(), wire.state())
            if way == 'cab-asleep' and wire.alive():
                do('player.AuxVarErase "_HWBeat"', 'player.AuxVarErase "*HWClock"')
                time.sleep(14)
                say('straight', 'woken', 'alive' if wire.alive() else 'silent, ' + pulse(), wire.state())
            return
        do('player.AuxVarErase "_HWBeat"', 'player.AuxVarErase "*HWClock"')
        if way in ('phase', 'late'):
            do('let rIt := GetFormFromMod "OpenNV.esp" "000A01"', 'player.MoveTo rIt', refs='ref rIt\n')
            wire.wait('cell', ROAD, 20)
            time.sleep(3)
            do('player.AuxVarSetFlt "_FCTripTo" 7', 'player.AuxVarSetFlt "_FCTripHour" 12', 'player.AuxVarSetFlt "_FCTripPhase" 8',
               *(('player.AuxVarSetFlt "_HWBeat" 8',) if way == 'late' else ()))
            if way == 'late':
                time.sleep(12)
                do('player.AuxVarErase "_HWBeat"', 'player.AuxVarErase "*HWClock"')
        else:
            do(*moves[way], 'let rIt := GetFormFromMod "HighWater.esp" "000A0B"', 'player.MoveTo rIt 0 0 60', refs='ref rIt\n')
        time.sleep(25)
        say('straight', way, 'alive' if wire.alive() else 'silent, ' + pulse(), wire.state())
        if not wire.alive():
            return
        look('florida-' + way)
        do('let rIt := GetFormFromMod "OpenNV.esp" "000A62"', 'player.MoveTo rIt', refs='ref rIt\n')
        time.sleep(12)


def trip(*, dispatched=False):
    if dispatched:
        after_map()
    else:
        road()
    globals()[LAND]()
    end = time.monotonic() + 45
    while time.monotonic() < end and (value('_FCTripPhase') not in ('0', '0.0') or ROAD in str(wire.state().get('cell'))):
        time.sleep(.3)
    time.sleep(5)
    look(LAND + '-woken')
    say('seen', value('_FCLandSeen'))
    if (int(float(value('_FCLandSeen'))) & (1 << NUMBER) == 0
            or value('_FCTripPhase') not in ('0', '0.0') or wire.script('player.GetDead') != '0'):
        raise RuntimeError('Arrival missing or driver dead')
    killed()
    if LAND == 'florida':
        dock()
    truck()


if __name__ == '__main__':
    import private_run
    sys.exit(private_run.main())
