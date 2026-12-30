"""The last hill, piece by piece, in the private flat game. FC_HILL says what is tried."""
import os
import time

import machine_wire as desk
import trip_wire
import wire
from room import do

PLUGINS = trip_wire.PLUGINS
EXTRA_MODS = trip_wire.EXTRA_MODS
WISHES = trip_wire.WISHES


def prepare(root):
    """Diagnostic FC_HILL_MUTE: a trial before the new lines are recorded, with the sound that is there."""
    if os.environ.get('FC_HILL_MUTE'):
        import dispatch_stage as d
        import mechanical
        import shutil

        def there(target):
            (target / d.SOUND).mkdir(parents=True)
            (target / d.PLUGIN.parent).mkdir(parents=True)
            for source, relative in d.sources():
                if source.is_file():
                    shutil.copyfile(source, target / relative)
            mechanical.render(target / d.SOUND)
            return target
        d._write_new = there
    return trip_wire.prepare(root)


before_launch = trip_wire.before_launch


def say(*words):
    print('Hill', *words, flush=True)


def console(line):
    say(line, '->', wire.order('console', line, 8))


def marks(profile):
    """Does a mark that is never saved outlive a load? And can the driver be doubled?"""
    say('set', do('player.AuxVarSetFlt "*FCProbe" 7', 'player.AuxVarSetFlt "_FCProbe" 7'))
    say('before', desk.value('*FCProbe'), desk.value('_FCProbe'))
    console('load ' + trip_wire.TITLE)
    time.sleep(2)
    wire.wait('loading', '0', 40)
    time.sleep(3)
    say('after a load', desk.value('*FCProbe'), desk.value('_FCProbe'))


def double(profile):
    desk.diagnostic_frame('hill-room')
    console('tgm')
    console('player.placeatme 7 1')
    time.sleep(3)
    say('alive', wire.state())
    console('tfc')
    time.sleep(1)
    desk.diagnostic_frame('hill-double')
    console('tfc')
    for number in ('105855', '10549F', '10B187'):
        console(f'player.placeatme {number} 1')
    time.sleep(2)
    desk.diagnostic_frame('hill-grave')
    console('player.placeatme 101C9B 1')
    time.sleep(3)
    desk.diagnostic_frame('hill-benny')


def compiles():
    folder = 'LastHill HillCross HillStand HillSay HillPin HillUsed HillLamp HillCab HillTruck HillClear TripTick TripDrive TripScene TripMap Kit Fresh ClinicEnvelope'
    bad = [name for name in folder.split() if wire.script(f'CompileScript "FCVault/{name}.txt"') in ('0', '<null>', 'form 00000000 kind 0', '')]
    say('scripts that do not compile', bad)
    if bad:
        raise RuntimeError(f'Last hill scripts failed to compile: {bad}')


def pieces():
    """Scenery that is not where the road has it."""
    count = int(float(desk.value('*FCRoadCount')))
    for k in range(count):
        row = [wire.script(f'(player.AuxVarGetRef "*FCRoadPieces" {k}).GetPos {axis}') for axis in 'XYZ']
        say('piece', k, *row)


def go(left=None):
    """Diagnostic: the first trip begins as if the load had just been taken."""
    say('go', do('player.AuxVarSetFlt "_FCTripTo" 1', 'player.AuxVarSetFlt "_FCTripDraw" 1',
                 'player.AuxVarSetFlt "_FCTripFamily" 0', 'player.AuxVarSetFlt "_FCTripPhase" 2'))
    if not wire.wait('cell', '000A00 kind 57', 20):
        raise RuntimeError('No cab')
    desk.until('player.AuxVarGetFlt "_FCTripPhase"', '3', 8)


def pedal(push, steer=0):
    do('player.AuxVarSetFlt "*FCRoadTrial" 1', f'player.AuxVarSetFlt "*FCRoadTrial" {push} 1', f'player.AuxVarSetFlt "*FCRoadTrial" {steer} 2')


MARKS = '_FCTripPhase _FCHillStep _FCTripTime _FCTripLeft *FCRoadSpeed *FCRoadSide _FCTripChoice _FCTripRadio *FCWrenSay *FCWrenVoice *FCNoRadio *FCHillTruck *FCHillPedal'


def marks_now():
    values = {k: desk.value(k) for k in MARKS.split()}
    say('state', ' '.join(f'{k.strip("*_")[2:]}={v}' for k, v in values.items()), 'at',
        wire.script('player.GetPos X'), wire.script('player.GetPos Y'), wire.script('player.GetPos Z'), wire.state().get('fps'))
    return values


def look(label):
    marks_now()
    desk.diagnostic_frame('hill-' + label)


def step(number, seconds):
    desk.until('player.AuxVarGetFlt "_FCHillStep"', str(number), seconds)


def hold(second, *expressions):
    """The scene stays at one second while it is asked about."""
    said = []
    for what in expressions:
        do(f'player.AuxVarSetFlt "_FCTripTime" {second}')
        said.append(wire.script(what))
    do(f'player.AuxVarSetFlt "_FCTripTime" {second}')
    return said


def hands(profile):
    """The two who have no face: are they there, and where?"""
    go()
    pedal(0)
    do('player.AuxVarSetFlt "_FCTripChoice" 2', 'player.AuxVarSetFlt "_FCTripTime" 0', 'player.AuxVarSetFlt "_FCTripPhase" 5', 'player.AuxVarSetFlt "_FCHillStep" 20')
    time.sleep(6.6)
    for second, who in ((3, '1C10'), (8.2, '1C12')):
        it = f'(GetFormFromMod "OpenNV.esp" "00{who}")'
        say(who, *hold(second, f'{it}.GetDisabled', f'{it}.GetPos X', f'{it}.GetPos Y', f'{it}.GetPos Z', f'{it}.GetNifScale "Bip01" 1',
                       f'{it}.AuxVarGetFlt "*FCHillWait"', f'{it}.AuxVarGetRef "*FCHillMotion"', f'{it}.GetDead', f'{it}.GetNifBlockTranslation "Bip01 R Hand" 0 1', 'IsPC1stPerson'))
        hold(second)
        desk.diagnostic_frame(f'hill-hands-{who}')
        console('tfc')
        hold(second)
        desk.diagnostic_frame(f'hill-hands-{who}-free')
        console('tfc')
    hold(14.2)
    desk.diagnostic_frame('hill-hands-earth1')
    hold(16.6)
    desk.diagnostic_frame('hill-hands-earth3')


def front(profile):
    """The kneeling body from the front. Only with the trial copy of HillCross.txt that puts the eyes there."""
    go()
    pedal(0)
    do('player.AuxVarSetFlt "_FCTripChoice" 2', 'player.AuxVarSetFlt "_FCTripTime" 0', 'player.AuxVarSetFlt "_FCTripPhase" 5', 'player.AuxVarSetFlt "_FCHillStep" 20')
    time.sleep(3)
    it = '(GetFormFromMod "OpenNV.esp" "001C10")'
    hold(3)
    desk.diagnostic_frame('hill-front-kneel')
    say(*hold(3, f'{it}.GetNifScale "Bip01 Head" 1', f'{it}.GetNifScale "Bip01 R Hand" 1', f'{it}.GetScale', f'{it}.GetEquippedObject 2', f'{it}.GetAlpha', f'{it}.IsIdlePlaying'))


def bones(who):
    """Hips, head and right hand of somebody, as he carries them himself: across, ahead and up from his feet."""
    parts = ''.join(f"""let aAt := rIt.GetNifBlockTranslation "{bone}" 1 0
let fA := aAt[0] - rIt.GetPos X
let sAll := sAll + $fA + " "
let fA := aAt[1] - rIt.GetPos Y
let sAll := sAll + $fA + " "
let fA := aAt[2] - rIt.GetPos Z
let sAll := sAll + $fA + " "
""" for bone in ('Bip01 NonAccum', 'Bip01 Head', 'Bip01 R Hand'))
    said = wire.script('float fA\narray_var aAt\nstring_var sAll\nref rIt\nbegin function {}\n'
                       f'let rIt := GetFormFromMod "OpenNV.esp" "00{who}"\nlet sAll := ""\n{parts}SetFunctionValue sAll\nend')
    try:
        return ' '.join(f'{float(v):.0f}' for v in said.split())
    except ValueError:
        return said


def pose(profile):
    """Which bodies take which movements, measured at the bones in the hall, where no script of ours holds anybody."""
    form = lambda number: f'(GetFormFromMod "OpenNV.esp" "00{number}")'

    def order(who, *lines):
        return do(f'let rIt := {form(who)}', *lines, refs='ref rIt\nref rMove\n')

    ahead = 'rIt.MoveTo player (130 * (sin (player.GetAngle Z))) (130 * (cos (player.GetAngle Z))) 0'
    for who in ('1C10', '18B0', '18B3'):
        order(who, 'rIt.Enable 0')
        for turn in range(0, 360, 45):                      # the game moves nobody's limbs out of sight, so there must be nothing between
            do(f'player.SetAngle Z {turn}', 'player.SetAngle X 8')
            order(who, ahead, 'rIt.SetAngle Z ((player.GetAngle Z) + 180)')
            time.sleep(1)
            if wire.script(f'player.GetLOS {form(who)}').startswith('1'):
                break
        else:
            say('pose', who, 'found no open place')
            continue
        time.sleep(1)
        say('pose', who, 'facing', turn, 'rests', bones(who))
        for held in (0, 1):
            order(who, f'rIt.SetRestrained {held}')
            for motion in ('1C60', '18C2'):
                order(who, f'let rMove := {form(motion)}', 'rIt.PlayIdleEx rMove')
                time.sleep(1.2)
                say('pose', who, 'held', held, motion, bones(who))
                desk.diagnostic_frame(f'hill-pose-{who}-{held}-{motion}')
        order(who, 'rIt.Disable 0')


def crosses(name):
    step(20, 12)
    end = time.monotonic() + 40
    shots = [1.6, 7, 13.4, 16]
    pressed = False
    while time.monotonic() < end:
        if desk.value('_FCTripPhase') != '5':
            break
        now = float(desk.value('_FCTripTime'))
        if now > 5.1 and not pressed and name == 'stop':
            press()
            pressed = True
        if shots and now >= shots[0]:
            desk.diagnostic_frame(f'hill-{name}-cross-{shots.pop(0)}')
        time.sleep(.05)
    marks_now()
    say('waking', wire.wait('cell', '103DF9 kind 57', 25))
    time.sleep(3)
    look(name + '-woken')


def press():
    """The use key for as long as a finger is on it. A tap of one frame is less than any person does."""
    do('HoldControl 5')
    time.sleep(.12)
    do('ReleaseControl 5')


def hands(profile):
    """Straight to the crosses: where the driver's double is, and whether it kneels."""
    go()
    do('player.AuxVarSetFlt "_FCTripTime" 0', 'player.AuxVarSetFlt "_FCHillStep" 20', 'player.AuxVarSetFlt "_FCTripPhase" 5')
    who = '1C1' + ('1' if wire.script('player.GetIsSex Female').startswith('1') else '0')
    form = f'(GetFormFromMod "OpenNV.esp" "00{who}")'
    for _ in range(9):
        time.sleep(.5)
        say('double', who, 'at', desk.value('_FCTripTime'), 'hidden', wire.script(form + '.GetDisabled'), 'place', *(wire.script(f'{form}.GetPos {axis}') for axis in 'XYZ'),
            'turn', wire.script(form + '.GetAngle Z'), 'held', wire.script(form + '.GetRestrained'), 'wait', wire.script(form + '.AuxVarGetFlt "*FCHillWait"'),
            'motion', wire.script(form + '.AuxVarGetRef "*FCHillMotion"'), 'bones', bones(who))
    look('hands')


def arms(profile):
    """The double kneels, but its arms hang. Time stands still at the crosses, and one cause after the other is taken away."""
    go()
    pedal(0)
    do('player.AuxVarSetFlt "_FCTripTime" 0', 'player.AuxVarSetFlt "_FCHillStep" 20', 'player.AuxVarSetFlt "_FCTripPhase" 5')
    who = '1C1' + ('1' if wire.script('player.GetIsSex Female').startswith('1') else '0')
    refs = 'ref rIt\nref rMove\n'
    form = lambda number: f'GetFormFromMod "OpenNV.esp" "00{number}"'

    def tried(what, body, *lines, held=True):
        lines = (f'let rIt := {form(body)}', *lines)
        for _ in range(5):
            if held:
                hold(3)
            if lines:
                do(*lines, refs=refs)
                lines = ()
            time.sleep(.3)
        say('arms', what, body, bones(body), 'alpha', wire.script(f'({form(body)}).GetAlpha'), 'motion', wire.script(f'({form(body)}).GetPlayingIdle'))
        desk.diagnostic_frame('hill-arms-' + what)

    tried('double-kneels', who)
    tried('double-wheel', who, f'let rMove := {form("18C2")}', 'rIt.PlayIdleEx rMove')
    tried('double-shake', who, f'let rMove := {form("1C66")}', 'rIt.PlayIdleEx rMove')
    tried('boy-kneels', '18B0', f'let rMove := {form("1C60")}', 'rIt.PlayIdleEx rMove')
    # The script lets go of everybody, and the double stands before the eyes.
    do('player.AuxVarSetFlt "_FCTripPhase" 0', f'let rIt := {form(who)}', 'rIt.SetPosEx 0 (0 - 23800) 0', 'rIt.SetAngle Z 180', refs=refs)
    time.sleep(.5)
    tried('alone', who, f'let rMove := {form("1C60")}', 'rIt.PlayIdleEx rMove', held=False)
    tried('alone-free', who, 'rIt.SetRestrained 0', 'rIt.SetGhost 0', f'let rMove := {form("1C61")}', 'rIt.PlayIdleEx rMove', held=False)


def reach():
    """One game tick for the scene clock, right wrist and parcel in a common space."""
    fields = ['player.AuxVarGetFlt "_FCTripTime"', 'rIt.GetPos X', 'rIt.GetPos Y + 24000',
              'rIt.GetPos Z', 'aAt[0]', 'aAt[1] + 24000', 'aAt[2]',
              'rBox.GetPos X', 'rBox.GetPos Y + 24000', 'rBox.GetPos Z']
    read = ''.join(f'let fA := {field}\nlet sAll := sAll + $fA + " "\n' for field in fields)
    reply = wire.script('float fA\narray_var aAt\nstring_var sAll\nref rIt\nref rBox\nbegin function {}\n'
                        'let rIt := GetFormFromMod "OpenNV.esp" "001C12"\n'
                        'let rBox := GetFormFromMod "OpenNV.esp" "001C44"\n'
                        'let aAt := rIt.GetNifBlockTranslation "Bip01 R Hand" 1 0\n'
                        'let sAll := ""\n' + read + 'SetFunctionValue sAll\nend')
    sample = [round(float(value), 2) for value in reply.split()]
    if len(sample) != len(fields):
        raise RuntimeError(f'Incomplete reach sample: {reply}')
    return sample


def tied(profile):
    """The crosses as they run by themselves: are everybody's arms where the movement has them?"""
    go()
    pedal(0)
    who = '1C1' + ('1' if wire.script('player.GetIsSex Female').startswith('1') else '0')
    do('player.AuxVarSetFlt "_FCTripTime" 0', 'player.AuxVarSetFlt "_FCHillStep" 20', 'player.AuxVarSetFlt "_FCTripPhase" 5')
    deadline = time.monotonic() + 38
    for second in (1.7, 4.5, 7.7, 8.3, 9.2, 11.):
        while (when := float(desk.value('_FCTripTime'))) < second - .08:
            if time.monotonic() > deadline or not wire.alive():
                raise RuntimeError(f'Crosses stalled before {second}s')
            if when < second - .4:
                time.sleep(.05)
        desk.diagnostic_frame(f'hill-tied-{second}')
        say('tied', second, 'clock before picture', when)
        if second in (1.7, 4.5, 11.):
            say('double', bones(who), 'boy', bones('18B0'), 'sleeve', bones('1C12'))
        if when > second + .35:
            raise RuntimeError(f'Late hill picture: wanted {second}, got {when}')


def handoff(profile):
    """Sample the movement independently of picture encoding and game pauses."""
    go()
    pedal(0)
    do('player.AuxVarSetFlt "_FCTripTime" 0', 'player.AuxVarSetFlt "_FCHillStep" 20', 'player.AuxVarSetFlt "_FCTripPhase" 5')
    end = time.monotonic() + 30
    while time.monotonic() < end:
        if float(desk.value('_FCTripTime')) >= 6.8:
            break
        time.sleep(.1)
    while time.monotonic() < end:
        sample = reach()
        say('reach', sample[0], 'actor', *sample[1:4], 'hand', *sample[4:7], 'parcel', *sample[7:])
        if sample[0] >= 10:
            return
    raise RuntimeError('The handoff never finished')


def stop(profile):
    go()
    pedal(.7)
    time.sleep(6)
    look('stop-road')
    end = time.monotonic() + 40
    while float(desk.value('_FCTripLeft')) > 4200 and time.monotonic() < end:
        time.sleep(.1)
    pedal(-.8)
    look('stop-boy-far')
    step(1, 30)
    pedal(0)
    time.sleep(1.2)
    look('stop-walk')
    step(2, 9)
    say('boy scale', wire.script('(GetFormFromMod "OpenNV.esp" "0018B0").GetScale'), wire.script('(GetFormFromMod "OpenNV.esp" "0018B0").GetNifScale "Bip01" 1'))
    if os.environ.get('FC_PIECES'):
        pieces()
    time.sleep(2)
    look('stop-ahead')
    do('player.SetAngle Z 290', 'player.SetAngle X 22')
    time.sleep(.5)
    look('stop-window')
    time.sleep(4)
    do('player.SetAngle Z 303', 'player.SetAngle X 44')
    time.sleep(.6)
    look('stop-handle')
    say('crosshair', wire.script('GetCrosshairRef'))
    press()
    time.sleep(.6)
    if desk.value('_FCHillStep') == '2':
        say('use', do('let rIt := GetFormFromMod "OpenNV.esp" "001C49"', 'rIt.Activate player 1', refs='ref rIt\n'), 'mark', desk.value('*FCHillUsed'))
        time.sleep(.4)
        say('key was not enough, used by script', desk.value('_FCHillStep'))
    if desk.value('_FCHillStep') == '2':
        say('handle was not taken by hand, diagnostic step')
        do('player.AuxVarSetFlt "_FCTripTime" 0', 'player.AuxVarSetFlt "_FCHillStep" 3')
    step(4, 6)
    time.sleep(1.5)
    look('stop-outside')
    say('crosshair', wire.script('GetCrosshairRef'))
    do('player.SetAngle X 16')
    time.sleep(1.5)
    say('crosshair', wire.script('GetCrosshairRef'))
    press()
    time.sleep(.8)
    look('stop-lamp')
    if desk.value('_FCHillStep') == '4':
        say('lamp by script', do('let rIt := GetFormFromMod "OpenNV.esp" "0018B0"', 'rIt.Activate player 1', refs='ref rIt\n'), 'mark', desk.value('*FCHillUsed'))
        time.sleep(.4)
    if desk.value('_FCHillStep') == '4':
        say('lamp was not taken by hand, diagnostic step')
        do('player.AuxVarSetFlt "_FCTripTime" 0', 'player.AuxVarSetFlt "_FCHillStep" 5')
    crosses('stop')


def drive(profile):
    go()
    pedal(.7)
    step(10, 50)
    time.sleep(.5)
    look('drive-cable')
    time.sleep(.4)
    look('drive-hit')
    step(11, 6)
    look('drive-dead')
    pedal(0)
    crosses('drive')


def run(profile):
    trip_wire.verify_issued(profile)
    compiles()
    for name in os.environ['FC_HILL'].split():
        say('try', name)
        globals()[name](profile)
