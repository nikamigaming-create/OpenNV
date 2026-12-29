"""Measure the native opening in a disposable private game."""
import os
import time

import discharge_wire as exit_check
from locker import require
from room import do
import machine_wire as desk
import trip_wire
import wire

PLUGINS = ()
WISHES = (*exit_check.WISHES, ('bGeneralSubtitles', 1), ('bDialogueSubtitles', 1))
before_launch = trip_wire.seed_issued


def prepare(root):
    mods = exit_check.prepare(root)
    folder = root / 'handoff/NVSE/user_defined_functions/FCVault'
    (folder / 'ObserveStage.txt').write_text('''ref rQuest
int iStage
begin function {rQuest, iStage}
    player.AuxVarSetFlt "*FCWatchStage" iStage
    SetVariable "bRunTimer" 0 rQuest
end
''', encoding='ascii')
    return mods


def stats():
    actor = exit_check.SPEAKER
    return (wire.script(exit_check.STAGE), wire.script('GetActiveMenuMode'),
            wire.script(actor + '.IsTalking'), wire.script(actor + '.GetSitting'),
            wire.script('player.AuxVarGetRef "*FCExitLine"'), wire.script('GetVariable "bRunTimer" VCG01'))


def log(seconds, prefix='wake'):
    start = time.monotonic()
    last = None
    step = 0
    while time.monotonic() - start < seconds:
        now = stats()
        if now != last:
            print('Observed stage menu speech sitting info timer', round(time.monotonic() - start, 2), now, flush=True)
            desk.diagnostic_frame(prefix + '-' + str(step))
            step += 1
            last = now
        if now[1] not in ('0', '1') or now[0] in ('10', '30'):
            break
        time.sleep(.1)
    return last


def at_bed():
    exit_check.listen()
    require(do('let rStart := GetFormFromMod "FalloutNV.esm" "103E6B"',
               'StopQuest (GetFormFromMod "OpenNV.esp" "000B00")',
               'player.MoveTo rStart', refs='ref rStart\n'), '1', 'diagnostic move to native start')
    require(wire.wait('cell', '103DF9 kind 57', 16), True, 'in house')
    require(wire.wait('loading', '0', 12), True, 'loaded house')
    require(do('player.SetAngle Z 180', 'player.SetAngle X 0', 'StartQuest VCG01'), '1', 'orient at bed')
    time.sleep(1.5)
    print('In clinic', stats(), 'player', wire.state(), flush=True)
    print('Doctor', [wire.script(exit_check.SPEAKER + '.' + q) for q in
                     ('GetPos X', 'GetPos Y', 'GetPos Z', 'GetAngle Z', 'GetCurrentAIPackage')], flush=True)


def intercept():
    for stage in (10, 30):
        require(wire.script(f'SetOnQuestStageEventHandler (CompileScript "FCVault/ObserveStage.txt") 1 VCG01 {stage} 1'),
                '1', 'substitute signed record at ' + str(stage))


def shoot():
    from studio_road import shot
    from studio_take import record
    from eye_check import sim, lens
    at_bed()
    intercept()
    sim('hand l grip pose -0.33 0.78 -0.09 12 -53 6',
        'hand r grip pose 0.33 0.78 -0.09 -12 -53 -6',
        'spectator off', 'head pose 0 1.22 0 0 -10 0')
    lens(18)
    shot('bed-seat')
    for step, label, angle in ((0, 'WakeListen', -7), (15, 'ComfortListen', -3)):
        with record(label, 30, keep=True):
            require(do(f'SetStage VCG01 {step}'), '1', 'native greeting')
            sim(f'head to -.055 1.2 -.05 14 {angle} 0 4200')
            previous = None
            started = time.monotonic()
            while time.monotonic() - started < 26:
                state = (wire.script(exit_check.STAGE), wire.script(exit_check.SPEAKER + '.IsTalking'),
                         wire.script('player.AuxVarGetRef "*FCExitLine"'))
                if state != previous:
                    print('Live greeting', round(time.monotonic() - started, 3), state, flush=True)
                    previous = state
                if state[0] == ('10' if step == 0 else '30') and state[1] == '0':
                    time.sleep(1)
                    break
                time.sleep(.18)
        shot('seated-' + str(step))
        print('Native end', stats(), flush=True)
        if desk.value('*FCWatchStage') != ('10' if step == 0 else '30'):
            break


def run(profile):
    trip_wire.load(profile)
    at_bed()
    desk.diagnostic_frame('initial-chair')
    if os.environ.get('FC_MACHINE') == 'say':
        require(do('let rDoc := GetFormFromMod "FalloutNV.esm" "104C0F"',
                   'let rTopic := GetFormFromMod "FalloutNV.esm" "104BDD"',
                   'rDoc.Say rTopic 1', refs='ref rDoc\nref rTopic\n'), '1', 'single native line')
        log(7)
    else:
        intercept()
        require(do('SetStage VCG01 0'), '1', 'native wake')
        log(42)
        print('First checkpoint', desk.value('*FCWatchStage'), stats(), flush=True)
        if desk.value('*FCWatchStage') == '10' and wire.state().get('any_menu') == '0':
            time.sleep(2)
            require(do('SetStage VCG01 15'), '1', 'diagnostic introduction')
            log(34, 'intro')
            print('Second checkpoint', desk.value('*FCWatchStage'), stats(), flush=True)
    print('At end', stats(), 'player', wire.state(), flush=True)
    desk.diagnostic_frame('last-chair')
