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


def wait_for(words):
    require(wire.wait('message', '1', 28), True, words)
    labels = boxes.buttons()
    if not any(words in label for label in labels):
        raise RuntimeError('Wrong page ' + str(labels))
    return next(i for i, label in enumerate(labels) if words in label)


def answer(row):
    require(do(f'ClickMenuButton "{boxes.LIST}/*:{row}"'), '1', 'accept selected row')


def aim(profile, film):
    overview, push = map_focus.xr_reveal(0)
    map_focus.stand(profile)
    sim('hand l grip pose -0.33 0.78 -0.09 12 -53 6',
        'hand r grip pose 0.33 0.78 -0.09 -12 -53 -6',
        'head pose 0 1.55 0 0 0 0', overview)
    lens(19)
    time.sleep(1)
    if film:
        shot('dispatch')
    def activate():
        sim('spectator off', *map_focus.xr_pose(0))
        lens(16)
        time.sleep(.75)
        print('On plate', wire.script('GetCrosshairRef'), flush=True)
        print('Keyboard control disabled', wire.script('IsControlDisabled 5'), flush=True)
        try:
            print('Plate input', map_focus.press(profile, 0, method='xr'), flush=True)
        except RuntimeError as error:
            print('Simulator Use unavailable', error, flush=True)
            if wire.state().get('message') != '1' and desk.value('_FCTripPhase') == '0':
                print('Using diagnostic activation', flush=True)
                desk.take_action('000C5A')
        require(wire.wait('message', '1', 7), True, 'Goodsprings load')
        do('SetCursorPos 45 45')
    if film:
        with record('DispatchBoard', 16, keep=True):
            sim(push)
            time.sleep(3.85)
            activate()
            do('SetCursorPos 42 42')
            time.sleep(4)
        shot('load')
    else:
        activate()
    return wait_for('Take the load')


def cab():
    sim('spectator pose 0 1.39 -.06 0 -3 0',
        'head pose 0 1.5 0 0 0 0')
    lens(18)


def approach(row, film):
    menus()
    answer(row)
    require(wire.wait('cell', '000A00 kind 57', 16), True, 'cab reached')
    require(wire.wait('loading', '0', 12), True, 'cab visible')
    cab()
    if film:
        with record('NightFreight', 29, 'WrenGoods', 'WrenSlip', 'WrenLamp', keep=True):
            sim('spectator to .07 1.46 -.14 -1 -3 0 5300')
            time.sleep(5.7)
            sim('spectator to .12 1.37 -.22 -5 -2 0 5000')
            time.sleep(5.2)
            sim('spectator to .16 1.37 -.28 -9 -4 0 4800')
            require(wire.wait('message', '1', 13), True, 'approach complete')
            menus()
            do('SetCursorPos 42 42')
            time.sleep(2.1)
    row = wait_for('Pull over to help')
    print('Approach', desk.value('_FCTripTime'), desk.value('*FCTrapParts'),
          desk.value('*FCTripActors'), desk.value('_FCTripRadio'), flush=True)
    return row


def incident(row, film):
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
        with record('Snare', 20, 'WrenGone', keep=True):
            time.sleep(.65)
            witness()
            time.sleep(4.25)
    else:
        witness()
    return wait_for('Carry it')


def original_photo():
    import base64
    import hashlib
    from studio_walk import LIGHTING
    card = (LIGHTING / 'rt-portrait.jpg').read_bytes()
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
        'spectator pose -.1 1.12 -.12 -13 -29 -4')
    with record('InMyCoat', 23, 'Doc_104BEE_1', 'Doc_104BF1_1', keep=True):
        sim('spectator to .10 1.52 -.32 -8 -7 0 4120')
        row = wait_for('Frankie West')
        menus(16)
        do('SetCursorPos 42 42')
        desk.until('player.AuxVarGetFlt "*FCLPaint"', '3', 8)
        require(desk.value('_FCTripChoice'), '1', 'stopped to help')
        sim('head to 0 1.55 -.28 0 0 0 4100')
        quiet()
        time.sleep(.95)
    shot('signed-at-clinic')
    original_photo()
    require(desk.score('_FCLScores'), desk.current(), 'identity still matches')
    return row


def interview(row):
    with record('OnTheHill', 30, 'Doc_104BF2_1', 'Doc_104BF3_1', 'Doc_104BF6_1',
                'Doc_10559D_1', keep=True):
        time.sleep(.42)
        answer(row)
        sim('spectator pose .04 1.43 -.13 -13 -13 -2')
        lens(18)
        sim('spectator to -.06 1.46 -.59 -6 -6 0 4650')
        time.sleep(4.75)
        menus(16)
        row = wait_for('Look at the slip')
        do('SetCursorPos 42 42')
        desk.until('GetUIString "MessageMenu/FCVaultChart/Driver/string"', 'Frankie West', 5)
        sim('head to .04 1.55 -.35 -3 0 0 5650')
        desk.until('player.AuxVarGetFlt "_FCClinicStep"', '5', 8)
        time.sleep(2.95)
        sim('head to -.04 1.55 -.24 2 0 0 3480')
        quiet()
        answer(row)
        menus(16)
        row = wait_for('my signature')
        do('SetCursorPos 42 42')
        sim('head to -.025 1.55 -.26 -1 0 0 4340')
        quiet()
        require(wire.script('GetUIString "MessageMenu/FCVaultWaybill/Driver/string"'),
                'Frankie West', 'signed waybill')
        time.sleep(1.15)
    shot('road-receipt')
    return row


def property_bag(row):
    with record('CheckedThread', 17, 'Doc_105575_1', keep=True):
        sim('head to .04 1.55 -.33 -3 0 0 1800')
        time.sleep(1.93)
        answer(row)
        menus(16)
        row = wait_for('My keys')
        do('SetCursorPos 42 42')
        sim('head to -.04 1.55 -.31 2 0 0 3700')
        quiet()
        require(wire.script('GetUIString "MessageMenu/FCVaultEnvelope/Route/string"'),
                'Red glass in coat. No parcel.', 'key and road clue')
        time.sleep(2.5)
    shot('property')
    return row


def statement(row):
    with record('History', 25, 'Doc_15E139_1', 'Doc_10586B_1', 'Doc_10586C_1', keep=True):
        answer(row)
        sim('spectator pose -.13 1.40 -.19 -8 -9 0')
        lens(18)
        sim('spectator to .07 1.51 -.37 10 -21 0 3350')
        time.sleep(3.46)
        sim('spectator to .16 1.37 -.45 -4 -25 0 3000')
        time.sleep(3.10)
        menus(16)
        desk.until('player.AuxVarGetFlt "_FCClinicStep"', '9', 9)
        desk.until('MenuMode 1048', '1', 7)
        sim('head to 0 1.55 -.26 0 0 0 5080')
        quiet()
        time.sleep(.5)
    shot('driver-skills')
    require(desk.value('_FCClinicAnswer'), '1', 'recognized name')
    require(desk.value('_FCClinicAsk'), '1', 'identified signature')


def arrival():
    with record('SteadyHands', 29, keep=True):
        trip_wire.tags(diagnostic=False)
        desk.until('MenuMode 1084', '1', 12)
        trip_wire.traits(diagnostic=False)
        desk.until('player.AuxVarGetFlt "_FCWestArrival"', '7', 6)
        sim('head to 0 1.55 -.08 0 -30 0 2350')
        time.sleep(5.75)
    shot('clinic')
    trip_wire.case_report()
    require(query('001900', 'GetStage rThing'), '20', 'identity case')
    require(query('001901', 'GetStage rThing'), '10', 'recovery case')
    import recovery_wire as cases
    print('Looking at', wire.script('GetCrosshairRef'), 'bag', cases.position(cases.BAG), flush=True)
    with record('BrassTag', 23, keep=True):
        sim('head to 0 1.36 -.27 0 -34 0 1600')
        time.sleep(1.8)
        cases.open_bag()
        menus(16)
        do('SetCursorPos 42 42')
        sim('head to 0 1.55 -.28 0 0 0 3150')
        time.sleep(3.8)
        cases.take_all()
        sim('head to 0 1.58 -.12 0 -13 0 3600')
        time.sleep(4.25)
    shot('bag-taken')


def shoot(profile, phase):
    require(do('player.AuxVarSetFlt "_FCWestDraw" 1'), '1', 'fixed incident')
    try:
        original_photo()
        row = aim(profile, phase == 'voyage')
        row = approach(row, phase == 'voyage')
        row = incident(row, phase != 'clinic')
        row = bedside(row)
        row = interview(row)
        row = property_bag(row)
        statement(row)
        arrival()
    except Exception:
        trip_wire.report()
        trip_wire.case_report()
        shot('clinic-trouble')
        raise
