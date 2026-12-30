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
    for label, who, motion in (('shake', '1C10', '1C66'), ('kneel-boy', '18B0', '1C60'), ('sleeve', '1C12', '1C62')):
        say(label, do(f'let rIt := GetFormFromMod "OpenNV.esp" "00{who}"', f'let rMove := GetFormFromMod "OpenNV.esp" "00{motion}"', 'rIt.PlayIdleEx rMove', refs='ref rIt\nref rMove\n'))
        time.sleep(1)
        hold(3)
        desk.diagnostic_frame(f'hill-front-{label}')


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
            do('TapControl 5')
            pressed = True
        if shots and now >= shots[0]:
            desk.diagnostic_frame(f'hill-{name}-cross-{shots.pop(0)}')
        time.sleep(.05)
    marks_now()
    say('waking', wire.wait('cell', '103DF9 kind 57', 25))
    time.sleep(3)
    look(name + '-woken')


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
    do('TapControl 5')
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
    do('TapControl 5')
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
