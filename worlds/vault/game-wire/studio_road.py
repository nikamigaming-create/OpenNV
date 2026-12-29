"""Direct a signed driver's first job through ordinary game scripts.

The private fixture, framing at the table and fixed incident are diagnostic.
No arrival stage, skill, stat, cue, key or quest is written by this director.
"""
import time

import boxes
from eye_check import sim, lens, composing
from locker import query, require
import machine_wire as desk
import map_focus
from room import do
from studio_take import record
from studio_walk import check, menus
import trip_wire
import wire


def shot(label, pause=.45):
    with composing():
        check(label, pause)


def wait_for(words, timeout=28):
    end = time.monotonic() + timeout
    labels = []
    while time.monotonic() < end:
        if wire.state().get('message') == '1':
            labels = boxes.buttons()
            hits = [i for i, label in enumerate(labels) if words in label]
            if len(hits) == 1:
                return hits[0]
        time.sleep(.15)
    raise RuntimeError(f'Expected one {words!r} on page, last saw {labels}')


def answer(row):
    require(wire.script(f'ClickMenuButton "{boxes.LIST}/*:{row}"'), '1', 'accept selected row')
    time.sleep(.32)


def aim(profile, film, destination=map_focus.MOJAVE):
    overview, push = map_focus.xr_reveal(destination)
    east = destination == map_focus.CAPITAL
    map_focus.stand(profile)
    sim('hand l grip pose -0.33 0.78 -0.09 12 -53 6',
        'hand r grip pose 0.33 0.78 -0.09 -12 -53 -6',
        'head pose 0 1.55 0 0 0 0', overview)
    lens(19)
    time.sleep(1)
    if film:
        shot('dispatch-east' if east else 'dispatch')
    def activate():
        sim('spectator off', *map_focus.xr_pose(destination))
        lens(16)
        time.sleep(.75)
        print('On plate', wire.script('GetCrosshairRef'), flush=True)
        print('Keyboard control disabled', wire.script('IsControlDisabled 5'), flush=True)
        try:
            print('Plate input', map_focus.press(profile, destination, method='xr'), flush=True)
        except RuntimeError as error:
            print('Simulator Use unavailable', error, flush=True)
            if wire.state().get('message') != '1' and desk.value('_FCTripPhase') == '0':
                print('Using diagnostic activation', flush=True)
                desk.take_action('000C5B' if east else '000C5A')
        require(wire.wait('message', '1', 7), True, 'dispatch offer')
        require(desk.value('_FCTripTo'), str(destination + 1), 'correct board plate')
        do('SetCursorPos 45 45')
    if film:
        with record('CapitalBoard' if east else 'DispatchBoard', 20, keep=True):
            sim(push)
            time.sleep(3.85)
            activate()
            do('SetCursorPos 42 42')
            time.sleep(4)
        shot('load-east' if east else 'load')
    else:
        activate()
    return wait_for('Take the load')


def cab():
    sim('spectator pose 0 1.39 -.06 0 -3 0',
        'head pose 0 1.5 0 0 0 0')
    lens(18)


def approach(row, film, east=False):
    menus()
    answer(row)
    require(wire.wait('cell', '000A00 kind 57', 16), True, 'cab reached')
    require(wire.wait('loading', '0', 12), True, 'cab visible')
    cab()
    if film:
        name = 'LastBridge' if east else 'NightFreight'
        voices = ('WrenCapital', 'WrenBridge') if east else ('WrenGoods', 'WrenSlip', 'WrenLamp')
        with record(name, 34, *voices, keep=True):
            sim('spectator to .07 1.46 -.14 -1 -3 0 5300')
            time.sleep(5.7)
            sim('spectator to .12 1.37 -.22 -5 -2 0 5000')
            time.sleep(5.2)
            sim('spectator to .16 1.37 -.28 -9 -4 0 4800')
            require(wire.wait('message', '1', 13), True, 'approach complete')
            menus()
            do('SetCursorPos 42 42')
            time.sleep(2.1)
    row = wait_for('Get her across' if east else 'Pull over to help')
    print('Approach', desk.value('_FCTripTime'), desk.value('*FCTrapParts'),
          desk.value('*FCTripActors'), desk.value('_FCTripRadio'), flush=True)
    return row


def incident(row, film, east=False):
    def witness():
        answer(row)
        sim('spectator pose .16 1.37 -.28 -9 -4 0')
        lens(20)
        sim('spectator to .13 1.40 -.24 -7 -8 -2 1000')
        time.sleep(1.03)
        sim('spectator to .07 1.33 -.15 -3 -6 2 270')
        time.sleep(.3)
        sim('spectator to .09 1.22 -.30 -6 -14 -7 2450')
        require(wire.wait('message', '1', 13), True, 'after the strike')
        menus(16)
        do('SetCursorPos 42 42')
    if film:
        with record('TheSpan' if east else 'Snare', 20, 'WrenGone', keep=True):
            time.sleep(.65)
            witness()
            time.sleep(4.25)
    else:
        witness()
    return wait_for('Follow the voice' if east else 'Carry it')


def original_photo():
    import base64
    import hashlib
    card = trip_wire.PORTRAIT.read_bytes()
    count = int(wire.script('player.AuxVarSize "_FCLPhotoData"', 3))
    if not 1 <= count <= 48:
        raise ValueError('Invalid photo part count')
    code = ''.join(wire.script(f'player.AuxVarGetStr "_FCLPhotoData" {i}', 3) for i in range(count))
    if not code.startswith('J1:') or base64.b64decode(code[3:], validate=True) != card:
        raise ValueError('Photo does not match the printing desk')
    print('Signed photograph matches print', len(card), hashlib.sha256(card).hexdigest()[:16], flush=True)


def quiet():
    desk.until('player.AuxVarGetFlt "*FCWrenSay"', '0', 6)
    desk.until('player.AuxVarGetFlt "*FCWrenVoice"', '0', 12)
    require(desk.value('*FCNoRadio'), '0', 'game audio available')


def bedside(row):
    menus(16)
    answer(row)
    require(wire.wait('cell', '103DF9 kind 57', 20), True, 'arrived at clinic')
    require(wire.wait('loading', '0', 12), True, 'in clinic')
    sim('hand l grip pose -0.33 0.78 -0.09 12 -53 6',
        'hand r grip pose 0.33 0.78 -0.09 -12 -53 -6',
        'spectator off', 'head pose 0 1.26 -.06 12 -9 0')
    lens(22)
    with record('AtTheBed', 53, keep=True):
        sim('head to -.025 1.22 -.15 23 -9 0 4400')
        time.sleep(5.2)
        print('Wake chair', clinic(), flush=True)
        sim('head to .01 1.23 -.19 4 -6 0 5300')
        time.sleep(6.1)
        print('Wake upright', clinic(), flush=True)
        sim('head to .04 1.22 -.24 1 -4 0 6400')
        lens(25)
        row = wait_for('Frankie West', timeout=32)
        menus(16)
        do('SetCursorPos 42 42')
        desk.until('player.AuxVarGetFlt "*FCLPaint"', '3', 6)
        require(desk.value('_FCTripChoice'), '1', 'stopped to help')
        require(desk.value('_FCClinicMark'), '10', 'native name pause')
        sim('head to 0 1.55 -.22 0 0 0 3100')
        time.sleep(3.4)
    shot('signed-at-clinic')
    original_photo()
    require(desk.score('_FCLScores'), desk.current(), 'identity still matches')
    return row


def clinic():
    from discharge_wire import SPEAKER, STAGE, PIP
    return {'stage': wire.script(STAGE), 'timer': wire.script('GetVariable "bRunTimer" VCG01'),
            'seated': wire.script(SPEAKER + '.GetSitting'), 'speaking': wire.script(SPEAKER + '.IsTalking'),
            'wrist': wire.script(PIP), 'menu': wire.script('GetActiveMenuMode'),
            'step': desk.value('_FCClinicStep'), 'checkpoint': desk.value('_FCClinicMark')}


def interview(row):
    with record('NameAndBuild', 54, keep=True):
        answer(row)
        sim('head pose 0 1.23 -.15 0 -5 0')
        lens(24)
        sim('head to -.05 1.22 -.26 1 -4 0 8600')
        time.sleep(4)
        print('Wake doctor', clinic(), flush=True)
        row = wait_for('Keep my build', timeout=36)
        menus(19)
        do('SetCursorPos 42 42')
        require(desk.value('_FCClinicMark'), '30', 'mirror replaced')
        time.sleep(2.5)
    shot('review')
    return row


def papers(row):
    with record('PatientFile', 37, keep=True):
        answer(row)
        menus(16)
        row = wait_for('Look at the slip')
        do('SetCursorPos 42 42')
        desk.until('GetUIString "MessageMenu/FCVaultChart/Driver/string"', 'Frankie West', 5)
        sim('head to .02 1.55 -.18 -1 0 0 3400')
        time.sleep(3.7)
        answer(row)
        menus(16)
        row = wait_for('my signature')
        do('SetCursorPos 42 42')
        sim('head to -.025 1.55 -.26 -1 0 0 4340')
        require(wire.script('GetUIString "MessageMenu/FCVaultWaybill/Driver/string"'),
                'Frankie West', 'signed waybill')
        time.sleep(4.75)
        answer(row)
        menus(16)
        row = wait_for('get the keys')
        do('SetCursorPos 42 42')
        sim('head to -.04 1.55 -.26 1 0 0 3700')
        time.sleep(1)
        require(wire.script('GetUIString "MessageMenu/FCVaultEnvelope/Route/string"'),
                'Red glass in coat. No parcel.', 'key and road clue')
        time.sleep(3)
    original_photo()
    return row


def statement(row):
    with record('OneQuestion', 55, keep=True):
        answer(row)
        sim('head pose 0 1.22 -.21 0 -6 0')
        lens(23)
        row = wait_for('mutt', timeout=21)
        menus(18)
        do('SetCursorPos 42 42')
        time.sleep(2.9)
        answer(row)
        sim('head pose -.02 1.22 -.16 0 -4 0')
        lens(23)
        sim('head to .03 1.2 -.21 1 -7 0 3700')
        time.sleep(2.3)
        print('Wake history', clinic(), flush=True)
        desk.until('MenuMode 1048', '1', 23)
        menus(16)
        do('SetCursorPos 42 42')
        require(desk.value('_FCClinicMark'), '98', 'background finished')
        time.sleep(1)
    shot('driver-skills')
    require(desk.value('_FCClinicStep'), '9', 'interview completed')


def walked(profile):
    import follow_actor
    from discharge_wire import SPEAKER
    import recovery_wire as cases
    with record('GetYourFeet', 56, keep=True):
        trip_wire.tags(diagnostic=False)
        trip_wire.traits(diagnostic=False)
        sim('head pose 0 1.41 -.08 1 -4 0')
        lens(20)
        print('Wake getting up', clinic(), flush=True)
        desk.until('player.AuxVarGetFlt "_FCWestArrival"', '7', 26)
        sim('head to 0 1.55 0 0 0 0 1400')
        time.sleep(1.6)
        print('Wake standing', clinic(), flush=True)
        require(wire.script(SPEAKER + '.GetSitting'), '0', 'off the chair')
    lens(17)
    shot('ready-walk')
    require(query('001900', 'GetStage rThing'), '20', 'identity case')
    require(query('001901', 'GetStage rThing'), '10', 'recovery case')
    with record('FollowToDoor', 56, keep=True):
        result = follow_actor.to_bag(profile, timeout=46)
        print('Walk to bag', result, flush=True)
        sim('head to 0 1.47 -.10 0 -46 0 1750')
        time.sleep(2.1)
    shot('by-bag')
    print('Looking at', wire.script('GetCrosshairRef'), 'bag', cases.position(cases.BAG), flush=True)
    with record('TheDuffel', 22, keep=True):
        time.sleep(1)
        cases.open_bag()
        menus(16)
        do('SetCursorPos 42 42')
        sim('head to 0 1.55 -.23 0 0 0 2850')
        time.sleep(3.2)
        cases.take_all()
        menus(18)
        time.sleep(1.4)
    shot('bag-taken')


def issue(profile):
    import discharge_wire as exit_line
    import follow_actor
    require(wire.script(exit_line.PIP), '0', 'empty wrist')
    require(wire.script(exit_line.STAGE), '110', 'farewell still pending')
    sim('head pose 0 1.55 0 0 0 0')
    with record('Door', 59, keep=True):
        start = time.monotonic()
        try:
            print('Walk to door', follow_actor.to_door(profile, timeout=12), flush=True)
        except RuntimeError:
            if wire.script(exit_line.STAGE) != '115' or wire.script('MenuMode 1009') != '1':
                raise
            print('Last steps opened the conversation', wire.state(), flush=True)
        sim('head to .025 1.54 -.09 -5 -5 0 3800')
        last = None
        while time.monotonic() - start < 54:
            state = exit_line.status()
            if state != last:
                print('Door stage, menu, count, speaking', state, flush=True)
                last = state
            if state[2] == '1' and state[3] == '0' and exit_line.choices():
                time.sleep(1)
                break
            time.sleep(.30)
    shot('door')
    require(wire.script(exit_line.PIP), '1', 'issued at door')
    for n in ('015038', '025B83'):
        require(wire.script(f'player.GetEquipped (GetFormFromMod "FalloutNV.esm" "{n}")'), '1', 'equipped')
    print('At the door', exit_line.milestones(), exit_line.choices(), flush=True)
    exit_line.rest(profile)
    require(query('001900', 'GetStage rThing'), '30', 'identity report')
    require(query('001901', 'GetStage rThing'), '20', 'truck still needs discovery')
    original_photo()
    leave(profile)


def leave(profile):
    import discharge_wire as exit_line
    from follow_actor import _Private
    require(wire.script(exit_line.STAGE), '200', 'finished in house')
    door = '(GetFormFromMod "FalloutNV.esm" "103E61")'
    sim('head pose 0 1.55 0 0 0 0')
    print('Door', [wire.script(door + '.' + q) for q in (
          'GetPos X', 'GetPos Y', 'GetPos Z', 'GetLocked', 'GetDistance player')],
          'player', wire.state(), flush=True)
    _Private(profile)
    with record('FrontStep', 10, keep=True):
        time.sleep(2.6)
    if wire.script('GetCrosshairRef') == wire.script(door):
        map_focus._simulator(wire)
        require(wire.headset('btn a press 150'), True, 'press at exit')
    else:
        require(do('let rExit := GetFormFromMod "FalloutNV.esm" "103E61"',
                   'rExit.Activate player', refs='ref rExit\n'), '1', 'diagnostic door activation')
    time.sleep(1.2)
    print('House transition', wire.state(), flush=True)
    require(wire.wait('loading', '0', 32), True, 'outside loaded')
    time.sleep(2)
    shot('outdoors')
    with record('Outside', 15, keep=True):
        sim('head to -.05 1.52 -.09 -20 -4 0 4300')
        time.sleep(4.55)
    require(wire.script('player.IsInInterior'), '0', 'outside')
    require(wire.script(exit_line.PIP), '1', 'kept device')
    require(query('001902', 'player.GetItemCount rThing'), '1', 'kept keys')
    require(desk.card_count(), '1', 'kept card')
    print('On foot outside', wire.state(), flush=True)


def shoot(profile, phase):
    require(do('player.AuxVarSetFlt "_FCWestDraw" 1'), '1', 'fixed incident')
    try:
        original_photo()
        row = aim(profile, phase == 'voyage')
        row = approach(row, phase == 'voyage')
        row = incident(row, phase != 'clinic')
        row = bedside(row)
        row = interview(row)
        row = papers(row)
        statement(row)
        walked(profile)
        issue(profile)
    except Exception:
        shot('clinic-trouble')
        print('End walk state', clinic(), wire.state(), flush=True)
        trip_wire.case_report()
        raise
