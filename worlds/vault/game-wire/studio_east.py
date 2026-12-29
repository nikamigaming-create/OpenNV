"""Watch a signed first drive to the Capital in one disposable game.

The road draw and map stance are diagnostic. Only game menus and the
simulator operate the admission and nursery, without granting quest credit.
"""
import time

from eye_check import sim, lens
from locker import require
import machine_wire as desk
import map_focus
import nursery_walk
from room import do
from studio_road import aim, answer, approach, incident, original_photo, quiet, shot, wait_for
from studio_take import record
from studio_walk import menus
import trip_wire
import wire


BIRTH = 'GetStage (GetFormFromMod "FalloutNV.esm" "01F388")'


def admission(row):
    menus(17)
    with record('ProofOfLife', 40, 'WrenMercy', keep=True):
        time.sleep(.85)
        answer(row)
        row = wait_for('Let the medic', 17)
        do('SetCursorPos 42 42')
        desk.until('player.AuxVarGetFlt "*FCLPaint"', '3')
        sim('head to .015 1.55 -.19 0 0 0 3150')
        time.sleep(3.5)
        quiet()
        require(desk.value('_FCTripRadio'), '5', 'last radio direction')
        answer(row)
        row = wait_for('Keep my build', 8)
        do('SetCursorPos 42 42')
        menus(18)
        time.sleep(2.8)
        answer(row)
        menus(16)
        row = wait_for('birth record', 8)
        do('SetCursorPos 42 42')
        sim('head to -.04 1.55 -.20 0 0 0 2550')
        desk.until('GetUIFloat "MessageMenu/FCVaultRecord/Ink/alpha"', '255', 7)
        require(desk.value('*FCChart'), '1', 'signed witness')
        require(desk.value('_FCReaderDone'), '1', 'reader acknowledged')
        require(desk.value('_FCReviewedAt'), '2', 'kept build')
        time.sleep(3.25)
    shot('admission')
    original_photo()
    panel = 'MessageMenu/FCVaultRecord/'
    require(wire.script(f'GetUIString "{panel}Driver/string"'), wire.script('player.GetName'), 'driver copied')
    scores = [int(wire.script(f'GetUIString "{panel}Score{i}/string"')) for i in range(7)]
    require(scores, desk.score('_FCLScores'), 'seven printed scores')
    require(scores, desk.current(), 'same signed build')
    answer(row)
    desk.until('player.AuxVarGetFlt "_FCEastRecord"', '1', 6)
    desk.until('player.AuxVarGetFlt "_FCEastStep"', '2', 20)
    require(wire.wait('loading', '0', 16), True, 'Capital loaded')
    sim('spectator off', 'head pose 0 1.49 0 0 0 0',
        'hand l grip pose -.34 .65 -.08 12 -53 6',
        'hand r grip pose .34 .65 -.08 -12 -53 -6')
    lens(17)


def observe():
    state = wire.state()
    if state.get('loading') != '0' or not state.get('cell', '').endswith('kind 57'):
        return None
    phase = desk.value('_FCTripPhase')
    step = desk.value('_FCEastStep')
    if phase.startswith('-'):
        raise RuntimeError('Capital transition rejected at ' + desk.value('*FCEastGate'))
    return phase, step, wire.script(BIRTH), wire.script('GetStage CG01'), wire.script('GetActiveMenuMode')


def nursery(profile):
    start = time.monotonic()
    previous = None
    tried = False
    while time.monotonic() - start < 145:
        now = observe()
        if now and previous != now:
            print('Capital phase, step, birth, child, menu', now, wire.state(), flush=True)
            previous = now
            if now[3] != '0' and now[-1] == '0':
                print('Nursery state', nursery_walk.probe(profile), flush=True)
        if not now:
            time.sleep(.35)
            continue
        phase, step, birth, child, menu = now
        if phase == '0' and step == '5':
            require(desk.score('_FCLScores'), desk.current(), 'scores at handoff')
            require(desk.card_count(), '1', 'one original license')
            original_photo()
            print('Capital completed handoff', now, flush=True)
            shot('nursery-ready')
            return
        if menu == '1084':
            trip_wire.traits(diagnostic=False)
        elif menu not in ('0', '1'):
            raise RuntimeError('Unexpected Capital menu ' + menu)
        elif child == '10' and step == '3' and not tried:
            state = nursery_walk.probe(profile)
            print('Nursery walk preflight', state, flush=True)
            if not state.native.move_locked and not state.native.look_locked:
                sim('head pose 0 1.55 0 0 0 0')
                shot('nursery-goal')
                with record('FirstSteps', 35, keep=True):
                    time.sleep(.8)
                    print('Nursery walk', nursery_walk.follow(profile), flush=True)
                    time.sleep(4.2)
                tried = True
                shot('nursery-walk')
        if tried and child == '10' and time.monotonic() - start >= 39:
            break
        time.sleep(.7)
    print('Nursery end', nursery_walk.probe(profile), flush=True)
    raise RuntimeError('Capital handoff incomplete')


def shoot(profile, phase):
    film = phase == 'capital'
    require(do('player.AuxVarSetFlt "_FCEastDraw" 1'), '1', 'selected bridge for observation')
    try:
        original_photo()
        row = aim(profile, film, map_focus.CAPITAL)
        row = approach(row, film, east=True)
        row = incident(row, film, east=True)
        require(desk.value('_FCTripChoice'), '1', 'attempt the crossing')
        require(desk.value('_FCTripScene'), '3', 'on the bridge')
        admission(row)
        with record('NewArrival', 38, keep=True):
            start = time.monotonic()
            old = None
            while time.monotonic() - start < 30:
                now = observe()
                if now and now != old:
                    print('Capital entry', now, flush=True)
                    old = now
                if now and now[2] in ('90', '100'):
                    break
                time.sleep(.35)
        nursery(profile)
    except Exception:
        print('Capital end', wire.state(), flush=True)
        if wire.alive() and wire.state().get('loading') == '0':
            shot('capital-trouble')
            trip_wire.case_report()
        raise
