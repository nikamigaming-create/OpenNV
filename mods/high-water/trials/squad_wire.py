"""Private wire diagnostics. No launcher, recordings or desktop input.

The host calls prepare(root) after staging its own game copy, loads PLUGINS
after OpenNV.esp and calls run(profile) on its fresh wire. Only the roster
diagnostic requests a save in that disposable profile.
"""
from contextlib import contextmanager
import mmap
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import zlib

MODS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(MODS / 'squad'))
import squad

SCENE = os.environ.get('HW_SQUAD_TRIAL', 'stop')
if SCENE not in ('stop', 'miami', 'deck', 'roster', 'controls', 'stairs'):
    raise ValueError('HW_SQUAD_TRIAL must be stop, miami, deck, roster, controls or stairs')
MIAMI = SCENE in ('miami', 'stairs')
PLUGINS = ('Squad.esp', 'HighWater.esp' if MIAMI else 'HWCrewTrial.esp')
if SCENE == 'deck':
    PLUGINS += ('HWTrial.esp',)
CREW = ('Brill', 'Pardo', 'Sato')


def validate_ammo(source, soldiers):
    """Check the actual AMMO or FLST named by each equipped weapon."""
    from kit import people

    guns, lists = {}, {}
    with source.open('rb') as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as raw:
        group = 24 + struct.unpack_from('<I', raw, 4)[0]
        while group < len(raw):
            kind, size, name = struct.unpack_from('<4sI4s', raw, group)
            if kind != b'GRUP' or size < 24 or group + size > len(raw):
                raise ValueError('Invalid base group')
            pos, group = group + 24, group + size
            if name not in (b'WEAP', b'FLST'):
                continue
            field = 'NAM0' if name == b'WEAP' else 'LNAM'
            while pos < group:
                kind, size, flags, number = struct.unpack_from('<4sIII', raw, pos)
                if kind != name or pos + 24 + size > group:
                    raise ValueError('Invalid weapon or list record')
                body = raw[pos + 24:pos + 24 + size]
                pos += 24 + size
                if flags & 0x40000:
                    body = zlib.decompress(body[4:])
                ids = [struct.unpack('<I', value)[0] for tag, value in people.fields(body) if tag == field]
                if field == 'NAM0' and ids:
                    guns[number] = ids[0]
                elif field == 'LNAM':
                    lists[number] = ids
    for person in soldiers:
        (gun, _), (ammo, count) = person.holds
        preferred = guns.get(gun)
        if count <= 0 or ammo not in lists.get(preferred, [preferred]):
            raise ValueError(f'Wrong ammo for {person.title}')


def prepare(root):
    # Hold the build gate only while generating the mod. Other workers may
    # build during the game itself. A host already inside the gate omits it.
    gate = os.environ.get('HW_SQUAD_ALONE')
    if gate:
        # Avoid the Windows Subsystem for Linux shim also called bash.exe.
        shell = Path(os.environ.get('GIT_BASH', Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe'))
        if not shell.is_file() or not Path(gate).is_file():
            raise FileNotFoundError('Missing Git Bash or the build gate')
        subprocess.run([shell, Path(gate).resolve().as_posix(), sys.executable, '-B', '-u',
                        Path(__file__).resolve().as_posix(), '--stage', root.resolve().as_posix()],
                       check=True)
        return root / 'squad-trial'
    return build(root)


def build(root):
    import company
    from kit import people
    from kit.records import group, plugin

    source = root / 'game/Data/FalloutNV.esm'
    if not source.is_file():
        raise FileNotFoundError('Missing the staged base master')
    people.GAME = source
    validate_ammo(source, company.THE_SQUAD)
    out = root / 'squad-trial'
    squad.build(out)
    if MIAMI:
        import miami_wire
        miami_wire.prepare(out, trial_helm=SCENE == 'miami', autostart=SCENE != 'stairs')
        return out
    data = group('NPC_', 0, company.crew('HW'))
    with (out / PLUGINS[1]).open('xb') as output:
        output.write(plugin(data, 0x1B13, 'High Water crew trial'))
    people.write_skins(out, PLUGINS[1], dict(enumerate(company.THE_SQUAD, company.SQUAD)))
    if SCENE == 'deck':
        import water_world
        water_world.build(out)
    return out


def query(lines, answer='1', index=0):
    from wire import script

    source = f'''ref rCall
ref rWho
ref rOther
ref rBase
int iResult
array_var aMembers
begin function {{}}
let rWho := player.AuxVarGetRef "*_HWCrewTrial" {index}
{lines}
SetFunctionValue ({answer})
end'''
    result = script(source, 6)
    try:
        return float(result)
    except ValueError:
        raise RuntimeError(f'{lines} -> {answer}: {result}') from None


def expect(label, actual, expected):
    print(label, actual, flush=True)
    if actual != expected:
        raise RuntimeError(f'{label} expected {expected}, received {actual}')


@contextmanager
def held_key(profile, code):
    """One simulated key through the disposable child's in-process input buffer."""
    from wire import WIRE, order

    root = WIRE.resolve().parent
    if not 0 < code < 256 or profile.resolve().parent != (root / 'organizer/profiles').resolve():
        raise ValueError('Expected a private wire profile and an in-game keyboard scan code')
    try:
        devices = order('keys', str(code), 4)
        if 'keys' not in devices.split():
            raise RuntimeError(f'Private keyboard unavailable: {devices}')
        yield
    finally:
        if 'keys' not in order('keys', '', 4).split():
            raise RuntimeError('The private child did not acknowledge key release')


def call(name, args='', index=0):
    return query(f'let rCall := CompileScript "Squad/{name}.txt"\nlet iResult := Call rCall {args}', 'iResult', index)


def report(label):
    from wire import state

    if state().get('any_menu') != '0':
        raise RuntimeError('A menu stopped time')
    positions = []
    for index in range(3):
        positions.append(tuple(round(query('', f'rWho.GetPos {axis}', index)) for axis in 'XYZ'))
    print(label, positions, flush=True)
    return positions


def menu(*choices):
    from boxes import press

    expect('radio', call('Open'), 1)
    time.sleep(.6)
    for choice in choices:
        expect(choice, press(choice), True)


def equip():
    query('''let rBase := GetFormFromMod "FalloutNV.esm" "004485"
player.AddItem rBase 30 1
let rBase := GetFormFromMod "FalloutNV.esm" "004336"
player.AddItem rBase 1 1
player.EquipItem rBase 0 1
let rBase := GetFormFromMod "FalloutNV.esm" "1264FE"
player.AddItem rBase 1 1
player.EquipItem rBase 0 1
rWho.AuxVarSetFlt "_FCSqAllowSwitch" 1
rWho.DamageAV Health 20''')
    time.sleep(1)


def identity(actor):
    from wire import script

    body = 'let rWho := player.AuxVarGetRef "*_HWCrewTrial" 0'
    fields = []
    for result in ('GetRace rBase', 'GetHair rBase', 'GetEyes rBase',
                   f'{actor}.GetEquippedObject 5', f'{actor}.GetEquippedObject 2'):
        value = script(f'''ref rWho
ref rBase
ref rPart
begin function {{}}
{body}
let rBase := {actor}.GetBaseObject
let rPart := {result}
SetFunctionValue rPart
end''', 5)
        fields.append(value)
    return fields, query('', f'{actor}.GetHealthPercentage')


def switched(label, before, now):
    print(label, before, now, flush=True)
    if before[0] != now[0] or abs(before[1] - now[1]) > .04:
        raise RuntimeError(f'{label} appearance, gear or health disagree')


def exchange():
    import company

    def loadout(actor, gun, ammo, count):
        expect(actor + ' weapon', query(f'let rBase := GetFormFromMod "FalloutNV.esm" "{gun:06X}"',
                                        f'({actor}.GetEquippedObject 5) == rBase'), 1)
        expect(actor + ' rounds', query(f'let rBase := GetFormFromMod "FalloutNV.esm" "{ammo:06X}"',
                                       f'{actor}.GetItemCount rBase'), count)

    equip()
    driver = (0x4336, 0x4485, 30)
    leader = (company.LEVER_SHOTGUN, company.SHELLS_20, 80)
    loadout('player', *driver)
    loadout('rWho', *leader)
    mine = identity('player')
    theirs = identity('rWho')
    menu('Brill', 'Take over')
    time.sleep(1.2)
    expect('trade complete', query('', 'player.AuxVarGetFlt "_FCSqStage"'), 0)
    expect('current body', query('let rCall := CompileScript "Squad/Player.txt"', '(Call rCall) == rWho'), 1)
    in_brill = identity('player')
    in_driver = identity('rWho')
    loadout('player', *leader)
    loadout('rWho', *driver)
    expect('orders while traded', call('Order', 'player 2 player'), 3)
    menu('Return to my body')
    time.sleep(1.2)
    expect('back', query('let rCall := CompileScript "Squad/Player.txt"', '(Call rCall) == player'), 1)
    switched('player during', theirs, in_brill)
    switched('soldier during', mine, in_driver)
    switched('player after', mine, identity('player'))
    switched('soldier after', theirs, identity('rWho'))
    loadout('player', *driver)
    loadout('rWho', *leader)


def run(profile):
    from room import enter
    from wire import WIRE

    enter('FCStop')
    # Compile the files staged with this process, even when a new revision
    # is being prepared elsewhere during a long world build.
    scripts = WIRE.parent / 'squad-trial/nvse/user_defined_functions'
    for folder in (('Squad', 'HighWater') if MIAMI else ('Squad',)):
        broken = []
        entry = 'Tick.txt' if folder == 'Squad' else 'Story.txt'
        if not (scripts / folder / entry).is_file():
            raise FileNotFoundError(f'Missing {folder}/{entry}')
        for path in sorted((scripts / folder).glob('*.txt')):
            if query(f'let rCall := CompileScript "{folder}/{path.name}"', 'IsFormValid rCall') != 1:
                broken.append(path.name)
        expect(folder + ' compile failures', broken, [])
    if SCENE == 'stairs':
        import stairs_wire
        stairs_wire.run()
        return
    if MIAMI:
        import miami_wire
        miami_wire.run(profile)
        return
    if SCENE == 'deck':
        import squad_orders
        squad_orders.private_trial(PLUGINS[1], int(os.environ.get('HW_SQUAD_BATCH', 0)),
                                   int(os.environ.get('HW_SQUAD_BATCHES', 1)),
                                   radio=os.environ.get('HW_SQUAD_AIM') == '1')
        return
    query('player.SetPosEx 1580 -1100 10')
    time.sleep(1)
    for index, name in enumerate(CREW):
        expect(name + ' spawn', query(f'''let rBase := GetFormFromMod "{PLUGINS[1]}" "{0x1B10 + index:06X}"
let rWho := player.PlaceAtMe rBase 1 100
player.AuxVarSetRef "*_HWCrewTrial" rWho {index}''', 'IsReference rWho'), 1)
        time.sleep(1.3)
        expect(name + ' join', call('Join', 'rWho', index), index + 1)
    expect('duplicate', call('Join', 'rWho'), 1)
    if SCENE in ('roster', 'controls'):
        import roster_wire
        roster_wire.run(profile, controls_only=SCENE == 'controls')
        return
    menu('Everyone', 'Fire and stance', 'Hold fire')
    expect('crouch', call('Order', 'player 8 player'), 3)
    time.sleep(2)
    for index, name in enumerate(CREW):
        expect(name + ' held', query('', 'rWho.GetCombatDisabled', index), 1)
        expect(name + ' crouching', query('', 'rWho.IsSneaking', index), 1)
    expect('wait', call('Order', 'rWho 2 player', 0), 1)
    expect('guard', call('Order', 'rWho 4 player', 1), 1)
    expect('follow', call('Order', 'rWho 1 player', 2), 1)
    expect('pause', call('Pause'), 1)
    expect('nested pause', call('Pause'), 2)
    expect('still paused', call('Resume'), 1)
    expect('paused order', call('Order', 'player 1 player'), 0)
    expect('resume', call('Resume'), 0)
    expect('stand', call('Order', 'player 9 player'), 3)
    before = report('before move')
    query('player.SetPosEx 1580 300 10')
    time.sleep(10)
    after = report('after move')
    expect('Brill stayed', abs(after[0][1] - before[0][1]) < 200, True)
    expect('Pardo guarded', abs(after[1][1] - before[1][1]) < 500, True)
    expect('Sato followed', query('', 'rWho.GetDistance player', 2) < 400, True)
    expect('split party', call('AllWithin', 'player 500'), 0)
    menu('Mark rendezvous here')
    menu('Everyone', 'Go to rendezvous')
    # Let the whole party arrive. A soldier walking 1500 units can take
    # longer than ten seconds when crossing another soldier's route.
    start = time.monotonic()
    while time.monotonic() - start < 25 and not call('AllWithin', 'player 300'):
        time.sleep(.5)
    print('regroup time', round(time.monotonic() - start, 1), flush=True)
    report('regrouped')
    expect('all arrived', call('AllWithin', 'player 300'), 1)
    expect('weapons free', call('Order', 'player 7 player'), 3)
    expect('safe target', call('Order', 'player 5 rWho'), 0)
    exchange()
    for index, name in enumerate(CREW):
        expect(name + ' leave', call('Leave', 'rWho', index), 1)
        expect(name + ' released', query('', 'rWho.GetPlayerTeammate', index), 0)
    expect('empty roster', query('', 'player.AuxVarSize "_FCSquad"'), 0)


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != '--stage':
        raise SystemExit('Use the private wire host to run the squad diagnostic.')
    destination = Path(sys.argv[2])
    if not (destination / 'wire/in').is_dir():
        raise SystemExit('Expected a disposable wire session.')
    build(destination)
