"""Private inspection of the two quests through the original engine's actual menus."""
import time
from pathlib import Path
import shutil

import boxes
from locker import require, query
import machine_wire as desk
from room import do
import studio_start as source
import wire


CLINIC = source.SEED.with_name('clinic')
TITLE = 'FCInTheHouse'
STORY = '001900'
TRUCK = '001901'
BAG = '000B19'
KEY = '001902'
DOOR, GRILLE, REAR = ('001961', '001962', '001963')


def pair(folder):
    return [folder / (TITLE + ext) for ext in ('.fos', '.nvse')]


def identity_stage():
    signed = (desk.value('_FCTripOrigin') == '1' and desk.value('_FCClinicStep') == '9' and
              desk.value('_FCReaderDone') == '1' and desk.value('_FCClinicAnswer') in ('1', '2') and
              desk.value('_FCClinicAsk') in ('1', '2'))
    return '20' if signed else '10'


def snapshot(profile):
    if CLINIC.exists():
        return
    if any(p.exists() for p in pair(profile / 'saves')):
        raise RuntimeError('Existing clinic fixture')
    require(wire.state().get('any_menu'), '0', 'clinic gameplay')
    require(query(STORY, 'GetStage rThing'), identity_stage(), 'identity started')
    require(query(TRUCK, 'GetStage rThing'), '10', 'recovery started')
    print(wire.order('console', 'save ' + TITLE, 10), flush=True)
    time.sleep(4)
    originals = pair(profile / 'saves')
    if not all(p.is_file() and p.stat().st_size > 100 for p in originals):
        print('Clinic save unavailable', [(p.name, p.stat().st_size) for p in (profile / 'saves').iterdir()],
              wire.script('GetPlayerControlsDisabled'), wire.script('IsInCharGen'), flush=True)
        return
    CLINIC.mkdir()
    for orig, dest in zip(originals, pair(CLINIC)):
        if orig.resolve() != orig or dest.parent.resolve() != CLINIC:
            raise RuntimeError('Invalid private slot')
        shutil.copyfile(orig, dest)
    (CLINIC / 'pair.sha256').write_text(chr(10).join(source.digest(p) for p in pair(CLINIC)))


def seed(profile):
    if profile.name != 'ttw' or CLINIC.resolve() != CLINIC:
        raise RuntimeError('Expected a disposable TTW game')
    if (CLINIC / 'pair.sha256').read_text().splitlines() != [source.digest(p) for p in pair(CLINIC)]:
        raise RuntimeError('Unexpected clinic fixture')
    for orig, dest in zip(pair(CLINIC), pair(profile / 'saves')):
        if orig.resolve() != orig or dest.exists():
            raise RuntimeError('Bad clinic slot')
        shutil.copyfile(orig, dest)


def load(profile):
    from license_wire import notice
    require(wire.wait('main_menu', '1', 70), True, 'main menu')
    import os
    time.sleep(12 if os.environ.get('FC_RT_PHASE') else 5)
    notice()
    print(wire.order('console', 'load ' + TITLE, 16), flush=True)
    require(wire.wait('cell', '103DF9 kind 57', 45), True, 'clinic')
    require(wire.wait('loading', '0', 20), True, 'loaded')
    time.sleep(4)
    require(wire.script('player.GetName'), 'Frankie West', 'recognised')
    require(desk.score('_FCLScores'), desk.current(), 'retained identity')
    require(query(STORY, 'GetStage rThing'), identity_stage(), 'identity open')
    require(query(TRUCK, 'GetStage rThing'), '10', 'truck open')


def count(container, key=KEY):
    return query(container, f'rThing.GetItemCount (GetFormFromMod "OpenNV.esp" "{key}")')


def inspect():
    require(desk.card_count(), '1', 'carried license')
    require(do('let rID := GetFormFromMod "OpenNV.esp" "000A50"', 'player.EquipItem rID',
               refs='ref rID\n'), '1', 'use license')
    desk.until('player.AuxVarGetFlt "*FCLPaint"', '3', 10)
    desk.diagnostic_frame('case-license')
    desk.expect('Put away')
    require(desk.card_count(), '1', 'license remains')
    require(query(STORY, 'GetStage rThing'), '20', 'photo clue')
    require(query(TRUCK, 'GetStage rThing'), '10', 'independent truck')


def open_bag():
    require(count(BAG), '1', 'one key in the bag')
    require(query(KEY, 'player.GetItemCount rThing'), '0', 'no issued key in pocket')
    require(query(BAG, 'rThing.GetItemCount (player.AuxVarGetRef "_FCDReport")'), '1', 'one report')
    desk.take_action(BAG)
    print('Bag menu', wire.script('GetActiveMenuMode'), 'enabled', query(BAG, 'rThing.GetDisabled'), flush=True)
    desk.until('MenuMode 1008', '1', 5)
    time.sleep(.8)


def take_all():
    require(do('ClickMenuButton "ContainerMenu#10"'), '1', 'take all')
    time.sleep(1.25)
    if wire.state().get('message') == '1':
        desk.expect('Yes')
    desk.until('MenuMode 1008', '0', 6)
    require(count(BAG), '0', 'bag empty of keys')
    require(query(KEY, 'player.GetItemCount rThing'), '1', 'ignition key')
    require(wire.script('player.GetHasNote (player.AuxVarGetRef "_FCDReport")'), '1', 'dispatch slip')
    require(query(TRUCK, 'GetStage rThing'), '20', 'truck marked')
    print('Report', wire.script('player.AuxVarGetRef "_FCDReport"'),
          wire.script('GetNoteRead (player.AuxVarGetRef "_FCDReport")'),
          query(STORY, 'GetStage rThing'), flush=True)


def position(number):
    return [query(number, 'rThing.GetPos ' + axis) for axis in 'XYZ']


def run(profile):
    take_bag(profile)
    finish(profile)


def take_bag(profile):
    print('Arrival', wire.state(), 'bag', position(BAG), query(BAG, 'rThing.GetDistance player'),
          'controls', wire.script('GetPlayerControlsDisabled 1 0 0 0 0 0 0'), flush=True)
    desk.diagnostic_frame('case-room')
    if desk.value('_FCTripScene') in ('1', '2'):
        snapshot(profile)
    inspect()
    require(do('player.SetPosEx 2034 1548 7364', 'player.SetAngle Z 101', 'player.SetAngle X 49'),
            '1', 'diagnostic approach to return bag')
    time.sleep(1)
    print('At duffle', wire.script('GetCrosshairRef'), 'want', wire.script('GetFormFromMod "OpenNV.esp" "000B19"'),
          'distance', query(BAG, 'rThing.GetDistance player'), flush=True)
    desk.diagnostic_frame('duffle')
    open_bag()
    desk.diagnostic_frame('case-bag')
    take_all()
    time.sleep(2)
    desk.diagnostic_frame('case-taken')
    print('handoff', wire.state(), 'stage', wire.script('GetStage (GetFormFromMod "FalloutNV.esm" "104C1C")'),
          'door', position(DOOR), 'rear', position(REAR), 'grille', position(GRILLE), flush=True)
    import discharge_wire
    discharge_wire.listen()
    print('Dialogue before approach', discharge_wire.milestones(), flush=True)
    farewell()


def finish(profile):
    goodbye()
    read_note(profile)


def goodbye():
    import discharge_wire as discharge
    start = time.monotonic()
    seen = None
    sample = 0
    while time.monotonic() - start < 86:
        stage, menu, pip, talking = discharge.status()
        elapsed = round(time.monotonic() - start, 1)
        line = wire.script('player.AuxVarGetRef "*FCExitLine"')
        count = desk.value('*FCExitCount')
        options = discharge.choices() if menu == '1009' else {}
        stamp = (menu, stage, pip, talking, line, count, len(options))
        if stamp != seen or elapsed >= sample:
            state = wire.state()
            print('Dialogue status', elapsed, state.get('frame'), state.get('fps'), stamp,
                  discharge.milestones(), flush=True)
            seen = stamp
            sample = elapsed + 9
        if stage == '200' or menu == '1001':
            break
        if pip == '1' and talking == '0' and options:
            desk.diagnostic_frame('exit-options')
            thank = discharge.thank_row(options)
            require(discharge.thank_row(discharge.choices()), thank, 'response still available')
            require(wire.script(f'ClickMenuButton "{thank}"'), '1', 'thank doctor')
            print('Farewell reply at', elapsed, flush=True)
            break
        time.sleep(.24)
    else:
        desk.diagnostic_frame('exit-block')
        raise RuntimeError('Native farewell did not complete')
    discharge.completed(timeout=55)
    time.sleep(2)


def read_note(profile):
    import report_reader
    print('Driver report', report_reader.probe(profile), flush=True)
    try:
        print('Driver report read', report_reader.read_report(profile), flush=True)
    finally:
        desk.diagnostic_frame('dispatch-note')
        print('Driver report now', report_reader.probe(profile), flush=True)
    require(do('CloseActiveMenu'), '1', 'close Data')
    desk.until('GetActiveMenuMode', '0', 6)
    time.sleep(2)
    require(query(STORY, 'GetStage rThing'), '30', 'identity confirmed')
    require(query(TRUCK, 'GetStage rThing'), '20', 'truck still missing')
    print('Driver report advanced only the identity case', flush=True)


def farewell():
    require(do('player.SetPosEx 2230 1690 7362', 'player.SetAngle Z 96', 'player.SetAngle X 33'),
            '1', 'diagnostic approach to bag')
    time.sleep(2)
    desk.diagnostic_frame('pack-close')
    print('Bag reticle', wire.script('GetCrosshairRef'), 'distance', query(BAG, 'rThing.GetDistance player'), flush=True)
    for i in range(8):
        time.sleep(2)
        stage = wire.script('GetStage (GetFormFromMod "FalloutNV.esm" "104C1C")')
        menu = wire.script('GetActiveMenuMode')
        print('Farewell', stage, menu, wire.script('GetPlayerControlsDisabled'), flush=True)
        if menu == '1001':
            print('choices', boxes.buttons(), flush=True)
            desk.diagnostic_frame('clinic-prompt')
            break
        if menu == '1009':
            desk.diagnostic_frame('clinic-dialogue')
            break
        if i == 1 and stage == '110':
            require(do('player.SetPosEx 2350 1570 7362', 'player.SetAngle Z 282', 'player.SetAngle X 0'),
                    '1', 'diagnostic approach to exit')
        if i in (3, 7):
            desk.diagnostic_frame('clinic-trigger')
    print('After approach', wire.state(), wire.script('GetStage (GetFormFromMod "FalloutNV.esm" "104C1C")'),
          wire.script('player.GetItemCount (GetFormFromMod "FalloutNV.esm" "015038")'), flush=True)
