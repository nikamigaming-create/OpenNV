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


def thank_row(options):
    rows = [key for key, text in options.items()
            if text.strip().lower().split(' ', 1)[0].rstrip('.,!') == 'thanks']
    if len(rows) != 1:
        raise RuntimeError('Expected one closing response to the doctor')
    return rows[0]


def close_prompt():
    """Only answer the two-button difficulty prompt, never another message."""
    import boxes
    labels = boxes.buttons()
    norm = [s.strip().lower() for s in labels]
    if len(norm) != 2 or 'yes' not in norm or not any(
            s.startswith('no') and 'recommended' in s for s in norm):
        raise RuntimeError('Unexpected prompt after the conversation')
    index = next(i for i, key in enumerate(norm) if 'recommended' in key)
    if wire.script('MenuMode 1001') != '1' or boxes.buttons() != labels:
        raise RuntimeError('Difficulty choices changed')
    require(wire.script(f'ClickMenuButton "{boxes.LIST}/*:{index}"'), '1', 'choose standard rules')
    print('Farewell standard difficulty selected', flush=True)


def leave_pack_options():
    """Exit the optional four-pack selector without toggling any pack."""
    import boxes
    labels = boxes.buttons()
    norm = [s.strip().lower() for s in labels]
    packs = [s for s in norm if s.startswith('enable ') and ' pack' in s and 'disabled' in s]
    if len(norm) != 5 or len(set(packs)) != 4 or norm.count('done') != 1:
        raise RuntimeError('Unexpected post-discharge message')
    if wire.script('MenuMode 1001') != '1' or boxes.buttons() != labels:
        raise RuntimeError('Pack options changed')
    index = norm.index('done')
    require(wire.script(f'ClickMenuButton "{boxes.LIST}/*:{index}"'), '1', 'keep existing pack rules')
    print('Farewell optional packs unchanged', flush=True)


def completed(*, timeout=19):
    start = time.monotonic()
    prompt = False
    packs = False
    while time.monotonic() - start < timeout:
        stage, menu, pip, speaking = status()
        if menu == '1001' and not prompt:
            close_prompt()
            prompt = True
            time.sleep(.95)
        elif stage == '200' and menu == '1001' and not packs:
            leave_pack_options()
            packs = True
        elif stage == '200' and menu == '0':
            require(pip, '1', 'native transfer')
            for n in ('015038', '025B83'):
                require(wire.script(f'player.GetEquipped (GetFormFromMod "FalloutNV.esm" "{n}")'),
                        '1', 'equipped')
            print('Farewell complete', stage, menu, pip, speaking, flush=True)
            return
        time.sleep(.24)
    raise RuntimeError(f'Farewell did not return control, last state {status()}')


def rest(profile):
    from eye_check import sim
    from studio_road import shot
    from studio_take import record
    import report_reader

    thank = thank_row(choices())
    with record('Advice', 56, keep=True):
        time.sleep(.65)
        require(thank_row(choices()), thank, 'verified response')
        require(wire.script(f'ClickMenuButton "{thank}"'), '1', 'thank doctor')
        sim('head to -.01 1.54 -.12 -4 -6 0 2100')
        start = time.monotonic()
        prev = None
        while time.monotonic() - start < 49:
            s = status()
            if prev != s:
                print('Farewell state', s, flush=True)
                prev = s
            if s[1] == '1001' or (s[0] == '200' and s[1] == '0'):
                break
            time.sleep(.33)
        time.sleep(1)
    shot('advice')
    completed()
    time.sleep(2)
    print('Driver report', report_reader.probe(profile), flush=True)
    try:
        with record('Note', 39, keep=True):
            print('Driver report read', report_reader.read_report(profile), flush=True)
            time.sleep(3.4)
    finally:
        shot('read-note')
        print('Driver report now', report_reader.probe(profile), flush=True)
    require(do('CloseActiveMenu'), '1', 'close Data')
    desk.until('GetActiveMenuMode', '0', 6)
    time.sleep(2)
    print('End on foot', status(), wire.state(), flush=True)
