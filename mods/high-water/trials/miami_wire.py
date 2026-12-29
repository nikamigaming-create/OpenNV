"""Reissue the High Water records in an empty trial folder, using local art.

The test host owns the temporary folder. No mesh, sound, film or prior plugin
is exported. The existing mod is never opened for writing.
"""
import math
import os
from pathlib import Path
import shutil
import struct
import sys
import time

HERE = Path(__file__).resolve().parents[1]
ART = HERE.parents[1] / 'local/high-water/mod'
sys.path.insert(0, str(HERE))

from kit import people

PLUGIN = 'HighWater.esp'


def records(raw, start=0, end=None):
    """Visit child records, checking every boundary in our writer's output."""
    stop = len(raw) if end is None else end
    while start < stop:
        if start + 24 > stop:
            raise ValueError('Truncated record header')
        tag, size, flags, form = struct.unpack_from('<4sIII', raw, start)
        limit = start + size + (0 if tag == b'GRUP' else 24)
        if not start + 24 <= limit <= stop:
            raise ValueError(f'Invalid {tag!r} extent')
        if tag == b'GRUP':
            yield from records(raw, start + 24, limit)
        else:
            yield tag, form, flags, raw[start + 24:limit]
        start = limit


def models(path, fresh=False):
    """Check identities and require unchanged model names, kinds and bounds."""
    seen = set()
    result = {}
    for tag, form, flags, body in records(path.read_bytes()):
        if form in seen:
            raise ValueError(f'Duplicate form {form:08X}')
        seen.add(form)
        if fresh and tag == b'TES4':
            masters = [data for name, data in people.fields(body) if name == 'MAST']
            if masters != [b'FalloutNV.esm\0']:
                raise ValueError('Expected just the base game')
        if fresh and tag != b'TES4' and form >> 24 != 1 and tag != b'NAVI':
            raise ValueError(f'Unexpected master index in {tag!r} {form:08X}')
        if tag in (b'STAT', b'ACTI'):
            if flags & 0x40000:
                raise ValueError('Compressed model record')
            fields = dict(people.fields(body))
            key = form & 0xffffff
            if key in result:
                raise ValueError(f'Duplicate model number {key:06X}')
            result[key] = tag, fields['EDID'], fields['MODL'], fields['OBND']
    if not result:
        raise ValueError('Missing local models')
    return result


def scripts(out, *, trial_helm, autostart):
    # Only the automated voyage uses a simulated helm. The inspector gets
    # the same controls as the player, with no test commands.
    skip = ['Helm.txt'] if trial_helm else []
    if not autostart:
        # The isolated stair trial has no boat or opening cutscene.
        skip.append('gr_HighWater.txt')
    shutil.copytree(HERE / 'data', out, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*skip))
    if trial_helm:
        shutil.copytree(HERE / 'trials/helm', out, dirs_exist_ok=True)


def assets(art):
    """Only immutable art. Never link the old plugin, scripts or NPC skins."""
    for folder in ('meshes', 'textures/highwater', 'menus', 'sound'):
        source = art / folder
        if not source.is_dir():
            raise FileNotFoundError(source.name)
        for asset in source.rglob('*'):
            if asset.is_file() and asset.suffix.lower() in ('.nif', '.kf', '.dds', '.xml', '.wav'):
                yield asset


def prepare(out, *, art=ART, trial_helm=True, autostart=True):
    import land

    started = time.monotonic()
    receipt = measured = None
    if os.environ.get('HW_SQUAD_RECEIPT') == '1':
        from model_receipt import Receipt, measurements
        receipt = Receipt(HERE, art, lambda: [art / PLUGIN, *assets(art)])
    previous = models(art / PLUGIN)
    if receipt:
        measured = measurements(previous, records((art / PLUGIN).read_bytes()))
    reuse = receipt is not None and receipt.reuse
    land.build(out, records_only=True, measured=measured if reuse else None)
    fresh = models(out / PLUGIN, fresh=True)
    if previous != fresh:
        changed = [key for key in previous.keys() | fresh.keys() if previous.get(key) != fresh.get(key)]
        raise RuntimeError(f'Models need a fresh build at {changed[:10]}')
    for _, _, model, _ in fresh.values():
        relative = model.rstrip(b'\0').decode('cp1252')
        if not (art / 'meshes' / relative).is_file():
            raise FileNotFoundError(relative)
    if receipt and measured != measurements(fresh, records((out / PLUGIN).read_bytes())):
        raise RuntimeError('Models or vegetation grid diverged')
    scripts(out, trial_helm=trial_helm, autostart=autostart)
    for asset in assets(art):
        destination = out / asset.relative_to(art)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.hardlink_to(asset)
    if receipt:
        receipt.finish()
    method = 'receipt' if reuse else 'remeasured'
    print(f'Miami trial verified {len(fresh)} models in {time.monotonic() - started:.1f}s ({method})', flush=True)


def inspect_overlay(out, source, art):
    """Use a fresh directory on the art volume for the lifetime of one inspection."""
    if out.parent.parent.resolve() != art.parent.resolve() or not out.parent.name.startswith('inspect-'):
        raise ValueError('Expected a temporary inspector directory beside the art')
    if not source.is_file() or source.name != 'FalloutNV.esm':
        raise FileNotFoundError('Missing the staged test master')
    sys.path.insert(0, str(HERE.parent / 'squad'))
    import squad

    people.GAME = source
    squad.build(out)
    prepare(out, art=art, trial_helm=False)


def run(profile):
    """Drive the actual story and inspect combat. No skips, artificial kills or god mode."""
    from squad_wire import CREW, call, expect, held_key, query, report
    from wire import script, state

    start = time.monotonic()
    last = 0

    def watch():
        nonlocal last
        now = time.monotonic()
        if now - last < 1.25:
            return
        last = now
        current = state()
        if current.get('main_menu') == '1':
            raise RuntimeError(f'Unexpected return to menu at {current}')
        if current.get('loading') == '0':
            values = script('''float fLife
float fClock
float fBeat
float fDead
float fFall
float fBreath
float fVelocity
begin function {}
let fLife := player.GetAV Health
let fDead := player.GetDead
let fFall := player.GetFallTimeElapsed
let fBreath := player.GetActorDiveBreath
let fVelocity := player.GetActorVelocity Z
let fBeat := player.AuxVarGetFlt "*HWBeat"
let fClock := player.AuxVarGetFlt "*HWClock"
SetFunctionValue ("" + $fBeat + " " + $fClock + " hp " + $fLife + " dead " + $fDead + " fall " + $fFall + " breath " + $fBreath + " vz " + $fVelocity)
end''', 5)
            print(f'+{now - start:.1f}s y {current.get("y")} z {current.get("z")} scene {values}', flush=True)
            if ' dead 1 ' in values:
                print('last hit', script('player.GetHitAttacker'), script('player.GetHitHealthDamage'), flush=True)
                raise RuntimeError(f'Driver died during {values}')

    def wait(label, test, timeout):
        deadline = min(start + 260, time.monotonic() + timeout)
        while time.monotonic() < deadline:
            if test():
                print(f'+{time.monotonic() - start:.1f}s {label}', flush=True)
                return
            if label != 'Miami loaded':
                watch()
            time.sleep(.23)
        raise RuntimeError(f'{label} timed out at {state()}')

    def kept(name):
        return query('', f'player.AuxVarGetFlt "*HW{name}"')

    def beat(number, seconds):
        wait(f'beat {number}', lambda: kept('Beat') == number, seconds)

    def check_crew(label):
        values = script('''ref rMate
int iMate
string_var sCrew
begin function {}
let sCrew := "hp/dead/disabled/combat-off/restraint/vz"
while iMate < 3
    let rMate := player.AuxVarGetRef "*HWMate" iMate
    let sCrew := sCrew + " " + $(rMate.GetAV Health) + "/" + $(rMate.GetDead) + "/" + $(rMate.GetDisabled)
    let sCrew := sCrew + "/" + $(rMate.GetCombatDisabled) + "/" + $(rMate.GetRestrained) + "/" + $(rMate.GetActorVelocity Z)
    let iMate += 1
loop
SetFunctionValue sCrew
end''', 5)
        print(label, values, flush=True)

    def steer(push, rudder):
        query(f'player.AuxVarSetFlt "*HWTrialPush" {push}\nplayer.AuxVarSetFlt "*HWTrialSteer" {rudder:.4f}')

    def drive(goal, radius, until):
        deadline = time.monotonic() + 22
        boat = 'let rBase := GetFormFromMod "HighWater.esp" "000A0B"'
        while time.monotonic() < deadline:
            watch()
            if kept('Beat') >= until:
                break
            x, y = (query(boat, f'rBase.GetPos {axis}') for axis in 'XY')
            if math.dist((x, y), goal) < radius:
                break
            angle = math.degrees(math.atan2(goal[0] - x, goal[1] - y))
            off = (angle - query(boat, 'rBase.GetAngle Z') + 180) % 360 - 180
            steer(1, min(1, max(-1, off / 20)))
        steer(0, 0)
        print('boat', tuple(round(query(boat, f'rBase.GetPos {axis}')) for axis in 'XY'), flush=True)

    def walk(points):
        # Change the heading, then rely on native walking and collision. This
        # simulates the game's forward control, never a desktop key.
        key = int(query('', 'GetControl 0'))
        for x, y in points:
            deadline = min(start + 260, time.monotonic() + 16)
            best, stalls = math.inf, 0
            while True:
                here = state()
                dx, dy = x - float(here['x']), y - float(here['y'])
                distance = math.hypot(dx, dy)
                if distance < 54:
                    print('walked', here['cell'], here['x'], here['y'], here['z'], flush=True)
                    break
                if distance < best - 5:
                    best, stalls = distance, 0
                else:
                    stalls += 1
                angle = math.degrees(math.atan2(dx, dy)) % 360
                if time.monotonic() > deadline or stalls >= 3 or here['any_menu'] != '0':
                    raise RuntimeError(f'Blocked on approach to {(x, y)} at {angle:.1f} degrees from {here}')
                query(f'player.SetAngle Z {angle:.3f}')
                with held_key(profile, key):
                    until = time.monotonic() + min(.9, max(.05, (distance - 64) / 180))
                    while time.monotonic() < until:
                        current = state()
                        if current.get('any_menu') == '1':
                            break
                        if current and math.hypot(x - float(current['x']), y - float(current['y'])) < 65:
                            break
                        time.sleep(.025)

    query('player.MoveToCell HWMiami 210 -7000 60')
    wait('Miami loaded', lambda: state().get('loading') == '0' and float(state().get('y', 0)) < -6000, 30)
    expect('in Miami', query('let rBase := GetFormFromMod "HighWater.esp" "000800"', 'player.GetInWorldspace rBase'), 1)
    beat(1, 15)
    wait('all aboard', lambda: kept('Aboard') == 3, 18)
    health = query('', 'player.GetAV Health')
    expect('roster empty on boat', query('', 'player.AuxVarSize "_FCSquad"'), 0)
    check_crew('on board')
    drive((0, -3360), 630, 2)
    beat(2, 30)
    check_crew('sign')
    beat(3, 15)
    beat(4, 50)
    check_crew('approach')
    drive((-343, 1568), 190, 5)
    beat(5, 12)
    expect('driver healthy after ride', query('', 'player.GetAV Health'), health)
    check_crew('on raft')
    expect('landed roster', query('let rCall := CompileScript "Squad/Members.txt"\nlet aMembers := Call rCall',
                                  'ar_Size aMembers'), 3)
    for index, name in enumerate(CREW):
        expect(name + ' landed', query(f'''let rWho := player.AuxVarGetRef "*HWMate" {index}
player.AuxVarSetRef "*_HWCrewTrial" rWho {index}''', 'IsReference rWho'), 1)
        expect(name + ' slot', call('Slot', 'rWho', index), index + 1)
        expect(name + ' survived ride', query('', 'rWho.GetDead', index), 0)
        expect(name + ' free', query('', 'rWho.GetRestrained', index), 0)
        expect(name + ' armed', query('', 'IsFormValid (rWho.GetEquippedObject 5)', index), 1)
        expect(name + ' switchable', query('', 'rWho.AuxVarGetFlt "_FCSqAllowSwitch"', index), 1)
    report('landing')
    expect('hold fire', call('Order', 'player 6 player'), 3)
    bird = 'let rOther := GetFormFromMod "HighWater.esp" "000A12"'
    block = bird + '\nlet rCall := CompileScript "Squad/Spare.txt"'
    was = query(bird, 'rOther.GetIsGhost')
    expect('protect bird', query(block, 'Call rCall rOther 1'), 1)
    expect('bird unharmed', query(bird, 'rOther.GetIsGhost'), 1)
    expect('spared', query(bird + '\nlet rCall := CompileScript "Squad/CanAttack.txt"', 'Call rCall rOther'), 0)
    expect('release bird', query(block, 'Call rCall rOther 0'), 1)
    expect('restored', query(bird, 'rOther.GetIsGhost'), was)

    walk(((-553, 1610), (-609, 1722), (-770, 1820)))
    beat(6, 46)
    expect('weapon stolen', kept('Stolen'), 1)
    expect('missing from player', query('let rBase := player.AuxVarGetRef "*HWGear"', 'player.GetItemCount rBase'), 0)
    report('terrace')
    walk(((-658, 2653), (-455, 2660), (140, 2660)))
    wait('ambush', lambda: kept('Gators') == 1, 5)
    report('walkway')
    orders = '''let rCall := CompileScript "Squad/Order.txt"
let rOther := player.AuxVarGetRef "*HWGator" 0'''
    expect('attack blocked', query(orders, 'Call rCall player 5 rOther'), 0)
    expect('release', call('Order', 'player 7 player'), 3)
    expect('attack', query(orders, 'Call rCall player 5 rOther'), 3)
    wait('target down', lambda: query(orders, 'rOther.GetDead'), 30)
    wait('order released', lambda: query('', 'rWho.GetCombatDisabled') == 0, 4)
    wait('four down', lambda: all(query(f'let rOther := player.AuxVarGetRef "*HWGator" {i}', 'rOther.GetDead') for i in range(4)), 45)
    for index, name in enumerate(CREW):
        expect(name + ' alive', query('', 'rWho.GetDead', index), 0)
    expect('player alive', query('', 'player.GetDead'), 0)
    walk(((805, 2660), (924, 2380), (924, 1932), (1085, 1932), (1183, 2520), (1148, 3010)))
    wait('weapon dropped', lambda: kept('Dropped') == 1, 8)
    time.sleep(.6)
    # Activate only the real dropped item. Never synthesize its replacement.
    expect('picked up actual weapon', query('''let rBase := player.AuxVarGetRef "*HWGear"
let rOther := GetFirstRef 40 1
while IsReference rOther
    if eval (rOther.GetBaseObject) == rBase && (rOther.GetDistance player) < 450
        rOther.Activate player
        let iResult := 1
        break
    endif
    let rOther := GetNextRef
loop''', 'iResult'), 1)
    beat(7, 8)
    wait('title', lambda: kept('Title') == 1, 24)
    expect('flock', kept('Herd'), 30)
    time.sleep(1.9)
    if float(script('GetUIFloat "HUDMainMenu/HWTitle/alpha"', 6)) <= 0:
        raise RuntimeError('Invisible title')
    beat(8, 18)
    report('end of opening')


if __name__ == '__main__':
    if len(sys.argv) != 5 or sys.argv[1] != '--inspect':
        raise SystemExit('Expected --inspect NEW_MOD STAGED_MASTER READ_ONLY_ART')
    inspect_overlay(*(Path(arg) for arg in sys.argv[2:]))
