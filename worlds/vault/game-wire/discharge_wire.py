"""Check the game's own handoff in an isolated New Vegas profile."""
import os
import time

import machine_wire as desk
import recovery_wire
from locker import require
from room import do
import wire

HOUSE = 'form 00103DF9 kind 57'
SPEAKER = '(GetFormFromMod "FalloutNV.esm" "104C0F")'
PIP = 'player.GetItemCount (GetFormFromMod "FalloutNV.esm" "015038")'
STAGE = 'GetStage (GetFormFromMod "FalloutNV.esm" "104C1C")'
LIST = 'DialogMenu/NOGLOW_BRANCH/DM_TopicList'
PLUGINS = ()
WISHES = (('fDefaultMasterVolume', 0), ('bMultiThreadAudio', 0), ('bDisable360Controller', 1))
before_launch = recovery_wire.seed


def prepare(root):
    mods = desk.prepare(root)
    watch = root / 'handoff'
    folder = watch / 'NVSE/user_defined_functions/FCVault'
    folder.mkdir(parents=True)
    (folder / 'ExitWatch.txt').write_text('''ref rLine
ref rWho
begin function {rLine, rWho}
    player.AuxVarSetRef "*FCExitLine" rLine
    player.AuxVarSetFlt "*FCExitCount" (1 + (player.AuxVarGetFlt "*FCExitCount"))
end
''', encoding='ascii')
    mods['Local arrival observation'] = watch
    return mods


def listen():
    calls = []
    for n in ('107222','107223','10558F','1057E8','1057E4','1057E5','1057E6','1057E7',
              '10721E','10721F','15E139','104BEE','104BEF','104BF0','104BF1','104BF2',
              '104BF3','104BF6','104BF7','10586A','10586B','10586C','1057EE','1057EF'):
        calls.extend([f'let rLine := GetFormFromMod "FalloutNV.esm" "{n}"',
                      'SetOnDialogTopicEventHandler rWatch 1 rLine'])
    require(do('let rWatch := CompileScript "FCVault/ExitWatch.txt"', *calls,
               refs='ref rLine\nref rWatch\n'), '1', 'watch dialogue')


def status():
    return (wire.script(STAGE), wire.script('GetActiveMenuMode'), wire.script(PIP),
            wire.script(SPEAKER + '.IsTalking'))


def milestones():
    return [wire.script(q) for q in ('GetObjectiveCompleted VCG01 40', 'GetObjectiveCompleted VCG01 50',
            'player.GetHasNote (GetFormFromMod "FalloutNV.esm" "105BCD")',
            'VCG01.bGiveTest', 'VCG01.bBeganTest', 'GetStage VCG01Test')]


def choices():
    result = {}
    if wire.script('MenuMode 1009') != '1':
        return result
    for i in range(9):
        row = f'{LIST}/*:{i}'
        value = wire.script(f'GetUIString "{row}/string"', 4)
        if value.startswith(('does not', 'did not', 'no answer')):
            raise RuntimeError('Cannot read response')
        if len(value.strip(' 0.')) > 2:
            result[row] = value
    return result


def run(profile):
    recovery_wire.load(profile)
    listen()
    print('At load', milestones(), flush=True)
    if os.environ.get('FC_MACHINE') in ('exam', 'word'):
        require(desk.value('_FCClinicStep'), '9', 'bedside exam complete')
        require(desk.value('_FCWestArrival'), '7', 'skills and traits complete')
        require(do('SetObjectiveCompleted VCG01 40 1'), '1', 'diagnostic bedside credit')
        print('With credit', milestones(), flush=True)
    if os.environ.get('FC_MACHINE') == 'word':
        require(do('let rActor := GetFormFromMod "FalloutNV.esm" "104C0F"',
                   'let rTopic := GetFormFromMod "FalloutNV.esm" "0000C8"',
                   'SetVariable "bGiveTest" 1 VCG01',
                   'rActor.SayTo player rTopic', refs='ref rActor\nref rTopic\n'), '1', 'seated word question')
        time.sleep(1)
        print('Test selected', wire.script('player.AuxVarGetRef "*FCExitLine"'), milestones(), flush=True)
        require(wire.script('player.AuxVarGetRef "*FCExitLine"'), 'form 0010558F kind 70', 'real word association')
        desk.until(SPEAKER + '.IsTalking', '0', 18)
    recovery_wire.open_bag()
    recovery_wire.take_all()
    recovery_wire.farewell()
    start = time.monotonic()
    previous = None
    while time.monotonic() - start < 44:
        stamp = (status(), wire.script('player.AuxVarGetRef "*FCExitLine"'), desk.value('*FCExitCount'))
        if previous != stamp:
            print('Exit', round(time.monotonic() - start, 1), stamp, 'milestones', milestones(), flush=True)
            previous = stamp
        rows = choices()
        if stamp[1].endswith(('107223 kind 70', '10558F kind 70')) and time.monotonic() - start > 7:
            break
        if rows or stamp[0][1] == '1001':
            print('Awaiting decision', rows, flush=True)
            break
        time.sleep(.66)
    desk.diagnostic_frame('farewell-state')
    print('Final status', status(), milestones(), flush=True)


def observe(profile):
    from eye_check import sim
    from studio_walk import menus
    from studio_road import shot
    from studio_take import record
    from recovery_wire import open_bag, take_all
    require(wire.state().get('cell'), HOUSE, 'in clinic')
    require(wire.script(STAGE), '110', 'ready for native handoff')
    require(wire.script(PIP), '0', 'no Pip-Boy in pocket')
    menus(16)
    sim('hand l grip pose -0.33 0.78 -0.09 12 -53 6',
        'hand r grip pose 0.33 0.78 -0.09 -12 -53 -6')
    require(do('SetObjectiveCompleted VCG01 40 1','SetVariable "bGiveTest" 1 VCG01',
               'let rActor := GetFormFromMod "FalloutNV.esm" "104C0F"',
               'let rTopic := GetFormFromMod "FalloutNV.esm" "0000C8"',
               'rActor.SayTo player rTopic', refs='ref rActor\nref rTopic\n'), '1', 'diagnostic bedside question')
    time.sleep(.65)
    desk.until(SPEAKER + '.IsTalking', '0', 19)
    open_bag()
    take_all()
    print('Before', milestones(), flush=True)
    print('Actor', [wire.script(SPEAKER + '.' + q) for q in
                    ('GetPos X', 'GetPos Y', 'GetPos Z', 'GetAngle Z', 'GetSitting', 'GetCurrentAIPackage')], flush=True)
    with record('IssueAgain', 57, keep=False):
        require(do('player.SetPosEx 2230 1690 7362', 'player.SetAngle Z 122', 'player.SetAngle X 0'),
                '1', 'diagnostic approach to exit')
        sim('head to .025 1.54 -.09 -5 -5 0 3800')
        time.sleep(4.35)
        print('Initial', status(), flush=True)
        sim('head to -.09 1.47 -.15 4 -3 0 4870')
        time.sleep(5.2)
        print('Middle', status(), 'options', choices(), flush=True)
        sim('head to 0 1.54 -.18 0 0 0 6300')
        time.sleep(8.4)
        print('End introduction', status(), 'options', choices(), flush=True)
        sim('head to .02 1.54 -.09 -6 -4 0 3800')
        last = None
        until = time.monotonic() + 31
        while time.monotonic() < until:
            state = status()
            if state != last:
                print('Inventory transfer', state, milestones(), flush=True)
                last = state
            options = choices()
            if options or state[1] == '1001' or state[0] == '200':
                print('Dialogue ready', options, flush=True)
                time.sleep(1)
                break
            time.sleep(.28)
    shot('native-farewell')
    print('End menu state', status(), 'options', choices(), milestones(), flush=True)
    print('Inventory equipped', [wire.script(f'player.GetEquipped (GetFormFromMod "FalloutNV.esm" "{n}")')
                                 for n in ('015038', '025B83')], flush=True)
    require(wire.script(PIP), '1', 'Pip-Boy issued')
    for n in ('015038', '025B83'):
        require(wire.script(f'player.GetEquipped (GetFormFromMod "FalloutNV.esm" "{n}")'), '1', 'equipped')
    rest(profile)


def rest(profile):
    import boxes
    from eye_check import sim
    from studio_road import shot
    from studio_take import record
    import report_reader
    thank, = (key for key, value in choices().items() if value.lower().startswith('thanks'))
    with record('Advice', 56, keep=True):
        time.sleep(.65)
        require(do(f'ClickMenuButton "{thank}"'), '1', 'thank doctor')
        sim('head to -.01 1.54 -.12 -4 -6 0 2100')
        start = time.monotonic()
        prev = None
        while time.monotonic()-start < 49:
            s = status()
            if prev != s:
                print('Farewell state', s, flush=True)
                prev = s
            if s[1] == '1001':
                print('Farewell prompt', boxes.buttons(), flush=True)
                break
            if s[0]=='200' and s[1]!='1009':
                break
            if s[1]=='1009' and s[3]=='0' and time.monotonic()-start > 3:
                opts = choices()
                if opts:
                    print('Farewell reply', opts, flush=True)
                    break
            time.sleep(.33)
        time.sleep(1)
    shot('advice')
    if wire.script('MenuMode 1001') == '1' and len([s for s in boxes.buttons() if s.startswith('No')]) == 1:
        desk.expect('No')
    for _ in range(20):
        if wire.script(STAGE) == '200':
            break
        if wire.script('MenuMode 1001')=='1':
            print('Farewell next', boxes.buttons(), flush=True)
            break
        time.sleep(.48)
    print('Farewell final', status(), 'options', choices(), flush=True)
    require(wire.script(STAGE), '200', 'native completion')
    time.sleep(2)
    print('Driver report', report_reader.probe(profile), flush=True)
    try:
        print('Driver report read', report_reader.read_report(profile), flush=True)
    finally:
        shot('read-note')
        print('Driver report now', report_reader.probe(profile), flush=True)
    require(do('CloseActiveMenu'), '1', 'close Data')
    time.sleep(2)
    print('End on foot', status(), wire.state(), flush=True)
