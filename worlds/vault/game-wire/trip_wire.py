"""First dispatch after signing. Only ever uses a private disposable profile."""
from pathlib import Path
import os
import shutil
import time

import boxes
import machine_wire as desk
import studio_start as seed
import wire
from locker import query, require
from room import do

PLUGINS = ()
EXTRA_MODS = desk.EXTRA_MODS
WISHES = (('fDefaultMasterVolume', .03), ('bMultiThreadAudio', 0), ('bDisable360Controller', 1))
FIELD = '*FCLMode *FCLSlide _FCTripTo _FCTripDraw _FCTripScene _FCTripPhase _FCTripTime _FCTripLeft *FCTripParts *FCTripActors _FCTripRadio *FCWrenSay *FCWrenVoice _FCTripChoice _FCReaderDone _FCWestArrival _FCEastStep *FCChart *FCChartPaint _FCEastRecord _FCDPacked _FCTripOrigin *FCKitPlace _FCClinicStep _FCClinicAnswer _FCClinicAsk *FCNoRadio _FCClinicMark _FCClinicWord *FCClinicWatch *FCClinicWait *FCWestWait *FCEastGate *FCEastWait *FCEastBirth *FCEastBirthRun *FCEastChild *FCEastChildRun *FCEastMenu _FCReviewedAt _FCRevision *FCRevisePage *FCLReassign *FCLConfirm *FCScoreVoice'
FRESH = bool(os.environ.get('FC_RT_PHASE')) and os.environ.get('FC_FIRST_SHIFT') == '1'
ISSUED = seed.SEED.with_name('issued-dispatch' if os.environ.get('FC_RT_PHASE') else 'licensed')
if FRESH:
    ISSUED = seed.SEED.with_name('first-shift')
PORTRAIT = ISSUED / 'portrait.jpg' if FRESH else ISSUED.with_name('rt-portrait.jpg')
TITLE = 'FCDispatchSigned'
FIRST_ANSWER = 90                               # seconds


def prepare(root):
    from dispatch_stage import stage
    import discharge_wire
    mods = discharge_wire.prepare(root)
    mods['Dispatch'] = stage(root / 'dispatch')
    return mods


def paths(folder):
    return [folder / (TITLE + suffix) for suffix in ('.fos', '.nvse')]


def seed_issued(profile):
    if profile.name != 'ttw' or ISSUED.resolve() != ISSUED:
        raise RuntimeError('Wrong trial')
    source = paths(ISSUED)
    if (ISSUED / 'pair.sha256').read_text().splitlines() != [seed.digest(p) for p in source]:
        raise RuntimeError('Check the signed driver fixture')
    for orig, dest in zip(source, paths(profile / 'saves')):
        if dest.exists() or orig.resolve() != orig:
            raise RuntimeError('Expected a fresh private profile')
        shutil.copyfile(orig, dest)


def before_launch(profile):
    if os.environ.get('FC_MACHINE') == 'recovery':
        import recovery_wire
        recovery_wire.seed(profile)
    elif ISSUED.exists():
        seed_issued(profile)
    else:
        seed.seed(profile)


def save(profile):
    if ISSUED.exists() or any(p.exists() for p in paths(profile / 'saves')):
        raise RuntimeError('Refusing to overwrite existing fixture')
    print(wire.order('console', 'save ' + TITLE, 15), flush=True)
    time.sleep(4)
    source = paths(profile / 'saves')
    require(all(p.is_file() and p.stat().st_size > 100 for p in source), True, 'private signed pair')
    if FRESH:
        photo = wire.WIRE.parent / 'portrait.jpg'
        if not photo.is_file() or photo.resolve() != photo:
            raise RuntimeError('No matching first-shift print')
    ISSUED.mkdir()
    if FRESH:
        shutil.copyfile(photo, PORTRAIT)
    for orig, dest in zip(source, paths(ISSUED)):
        shutil.copyfile(orig, dest)
    (ISSUED / 'pair.sha256').write_text(chr(10).join(seed.digest(p) for p in paths(ISSUED)))
    print('Saved signed driver', ISSUED.name, [p.stat().st_size for p in paths(ISSUED)], flush=True)


def load(profile):
    from license_wire import notice
    require(wire.wait('main_menu', '1', 65), True, 'private menu')
    # Avoid rebuilding the eyes while the new renderer is compiling its initial scene.
    time.sleep(10 if os.environ.get('FC_RT_PHASE') else 4)
    notice()
    print(wire.order('console', 'load ' + TITLE, 12), flush=True)
    require(wire.wait('cell', '000800 kind 57', 45) and wire.wait('loading', '0', 18), True, 'private signed load')
    time.sleep(3)
    # The first start with new files can stand still for long. Say how long, and do not take it for a fault of the save.
    began = time.monotonic()
    answer = wire.script('1', FIRST_ANSWER)
    print('first answer after the save', answer, round(time.monotonic() - began, 1), 's', flush=True)
    verify_identity()


def verify_identity():
    require(desk.card_count(), '1', 'restored one card')
    require(desk.current(), [6]*5 + [5]*2, 'preserved actor')
    require(wire.script('player.GetName'), 'Frankie West', 'preserved name')
    require(int(wire.script('player.AuxVarSize "_FCLPhotoData"')) > 0, True, 'signed photo data reloaded')


def report():
    print('Trip', wire.state().get('cell'), wire.script('GetActiveMenuMode'),
          {key: desk.value(key) for key in FIELD.split()}, flush=True)


def verify_issued(profile):
    if paths(profile / 'saves')[0].exists():
        load(profile)
        return
    seed.load(profile)
    desk.identify()
    desk.portrait()
    desk.dials()
    desk.printer()
    desk.pickup()
    save(profile)


def click(target):
    require(do(f'ClickMenuButton "{target}"'), '1', 'click ' + target)
    time.sleep(.52)


def tags(*, diagnostic=True):
    desk.until('MenuMode 1048', '1', 15)
    menu = 'CharGenMenu/NOGLOW_BRANCH/CGM_MainRect/CGM_ItemList'
    found = set()
    for k in range(13):
        row = f'{menu}/*:{k}'
        skill = wire.script(f'GetUIString "{row}/ListItemText/string"', 4).strip()
        print('tag', k, skill, flush=True)
        if skill in ('Speech', 'Medicine', 'Repair'):
            click(row)
            found.add(skill)
    require(len(found), 3, 'driver skills')
    if diagnostic:
        desk.diagnostic_frame('tagged')
    click('CharGenMenu#6')
    desk.until('MenuMode 1048', '0', 6)


def traits(*, diagnostic=True):
    desk.until('MenuMode 1084', '1', 10)
    time.sleep(1)
    if diagnostic:
        desk.diagnostic_frame('traits')
    click('TraitMenu#6')
    time.sleep(1)
    if wire.state().get('message') == '1':
        print('trait prompt', boxes.buttons(), flush=True)
        desk.expect('Yes')
    desk.until('MenuMode 1084', '0', 6)



def review(profile, mode, original):
    require(wire.wait('message', '1', 46), True, 'arrival build options')
    before = desk.current()
    if 'revise' not in mode:
        desk.expect('Keep my build')
        require(desk.current(), before, 'kept build')
        return
    from dial_check import signed, _identity
    desk.expect('license machine')
    require(wire.wait('cell', '000800 kind 57', 20), True, 'return to original station')
    desk.until('player.AuxVarGetFlt "*FCLReassign"', '1', 14)
    desk.until('player.AuxVarGetFlt "*FCLRedraw"', '0', 8)
    time.sleep(2)
    desk.diagnostic_frame('revision')
    scores = signed(profile, method='tap' if 'tap' in mode else 'direct')
    desk.diagnostic_frame('reallocated')
    desk.take_action('000A6C')
    require(desk.current(), before, 'lever confirmation still a draft')
    cancel = 'cancel' in mode
    desk.expect('Discard' if cancel else 'Sign the new scores')
    end = '000A00 kind 57' if mode.startswith('east') else '103DF9 kind 57'
    require(wire.wait('cell', end, 20), True, 'returned to patient')
    desk.until('player.AuxVarGetFlt "_FCRevision"', '0', 10)
    require(desk.current(), before if cancel else scores, 'confirmed build')
    require(desk.current(), desk.score('_FCLScores'), 'card updated')
    require(desk.card_count(), '1', 'same single card')
    require(wire.script('player.GetName'), 'Frankie West', 'same driver name')
    require(_identity(wire, 3) == original, True, 'same signed photograph as this save')
    print('End revision', desk.current(), 'result', desk.value('_FCLResult'), flush=True)


def record_admission():
    panel = 'MessageMenu/FCVaultRecord/'
    require(wire.wait('message', '1', 9), True, 'medical record')
    desk.until(f'GetUIFloat "{panel}Ink/alpha"', '255', 7)
    kind = '1' if desk.value('_FCTripScene') == '3' and desk.value('_FCTripFamily') == '0' else '2'
    require(desk.value('*FCChart'), kind, 'admission route')
    require(desk.value('*FCWrenVoice'), '0', 'radio quiet')
    require(desk.value('*FCNoRadio'), '0', 'dispatcher available')
    require(wire.script(f'GetUIString "{panel}Driver/string"'), wire.script('player.GetName'), 'driver copied')
    values = [int(wire.script(f'GetUIString "{panel}Score{i}/string"')) for i in range(7)]
    require(values, desk.score('_FCLScores'), 'all seven scores copied')
    desk.diagnostic_frame('admission-' + kind)
    desk.expect('birth record' if kind == '1' else 'recovery record')
    desk.until('player.AuxVarGetFlt "_FCEastRecord"', kind, 5)
    require(desk.value('*FCChart'), '0', 'form closed')


def watch_east():
    import nursery_walk
    birth = '(GetFormFromMod "FalloutNV.esm" "01F388")'
    deadline = time.monotonic() + 91
    previous = None
    frames = set()
    while time.monotonic() < deadline:
        state = wire.state()
        if state.get('loading') != '0':
            time.sleep(.5)
            continue
        menu = wire.script('GetActiveMenuMode')
        phase, step = desk.value('_FCTripPhase'), desk.value('_FCEastStep')
        start = wire.script('GetStage ' + birth)
        child = wire.script('GetStage CG01')
        observation = (phase, step, start, child, menu, state.get('cell'))
        if observation != previous:
            print('Capital phase step birth child menu cell', observation, flush=True)
            if child != '0' and menu == '0':
                try:
                    print('Nursery state', nursery_walk.probe(), flush=True)
                except (ValueError, RuntimeError) as error:
                    print('Nursery observation unavailable', error, flush=True)
            previous = observation
        if phase.startswith('-'):
            raise RuntimeError('Capital handoff rejected')
        moment = (step, start, child, menu)
        if moment not in frames and len(frames) < 12:
            frames.add(moment)
            desk.diagnostic_frame('east-' + '-'.join(moment))
        if menu == '1084':
            traits()
        elif menu == '1001':
            print('Capital interruption', boxes.buttons(), flush=True)
            break
        elif phase == '0' and step == '5':
            require(desk.score('_FCLScores'), desk.current(), 'signed stats preserved')
            require(desk.card_count(), '1', 'retained license')
            return
        time.sleep(.65)
    print('Capital reached', previous, 'controls', wire.script('GetPlayerControlsDisabled'), flush=True)
    desk.diagnostic_frame('capital-stop')
    raise RuntimeError('Capital handoff incomplete')


def case_report():
    for form in ('001900', '001901', '000B1C'):
        print('case', form, query(form, 'GetStage rThing'), query(form, 'GetQuestRunning rThing'), flush=True)
    print('clinic', wire.script('GetStage (GetFormFromMod "FalloutNV.esm" "104C1C")'),
          'bag', query('000B19', 'rThing.GetParentCell'), 'keys', query('001902', 'player.GetItemCount rThing'),
          'card', desk.card_count(), 'truck', desk.value('_FCTruckState'), desk.value('_FCTruckParked'), flush=True)


def run(profile):
    try:
        mode = os.environ['FC_MACHINE']
        if mode == 'recovery':
            import recovery_wire
            recovery_wire.load(profile)
            recovery_wire.run(profile)
            return
        verify_issued(profile)
        from dial_check import _identity
        original = _identity(wire, 3)
        place, draw = (2 if mode.startswith('east') else 1), int(mode[-1])
        var = '_FCEastDraw' if place == 2 else '_FCWestDraw'
        if draw:
            require(do(f'player.AuxVarSetFlt "{var}" {draw}'), '1', 'diagnostic fixed draw')
        import map_focus
        print('Truck activation script', wire.script('CompileScript "FCVault/TruckInspect.txt"'), flush=True)
        try:
            print('Real activation', map_focus.focus(profile, place-1, press=True, method='keys'), flush=True)
        except RuntimeError as error:
            print('First-person issue', error, flush=True)
            if desk.value('_FCTripPhase') == '0':
                print('Direct diagnostic activation', flush=True)
                desk.take_action('000C5A' if place == 1 else '000C5B')
        desk.expect('Take the load')
        require(wire.wait('cell', '000A00 kind 57', 15), True, 'real cab')
        time.sleep(2)
        desk.diagnostic_frame('road-start')
        require(wire.wait('message', '1', 30), True, 'road choice')
        desk.diagnostic_frame('road-choice')
        options = boxes.buttons()
        if len(options) != 2:
            raise RuntimeError('Expected two decisions')
        alternative = 'other' in mode
        desk.expect(options[0] if alternative else options[-1])
        require(desk.value('_FCTripChoice'), '2' if alternative else '1', 'driver decision')
        time.sleep(1)
        desk.diagnostic_frame('road-impact')
        require(wire.wait('message', '1', 14), True, 'consequence')
        desk.expect('Carry it' if place == 1 and desk.value('_FCTripFamily') == '0' else 'Follow the voice')
        if place == 1:
            require(wire.wait('cell', '103DF9 kind 57', 15), True, 'first room')
            time.sleep(1)
            print('clinic ready', wire.state(), 'clock', wire.script('GameHour'),
                  'compile', wire.script('CompileScript "FCVault/Clinic.txt"'), flush=True)
            print('speaker', [wire.script(f'(GetFormFromMod "FalloutNV.esm" "104C0F").{field}') for field in
                             ('GetDisabled', 'GetDead', 'GetParentCell', 'IsTalking')], flush=True)
        desk.until('player.AuxVarGetFlt "*FCLPaint"', '3', 48)
        desk.diagnostic_frame('road-id')
        if place == 1:
            desk.expect("don't remember" if alternative else "Frankie West")
            review(profile, mode, original)
        else:
            desk.expect("Let the medic")
            review(profile, mode, original)
            record_admission()
            watch_east()
            report()
            case_report()
            return
        if place == 1:
            require(wire.wait('message', '1', 38), True, 'clinic chart')
            desk.until('GetUIString "MessageMenu/FCVaultChart/Driver/string"', 'Frankie West', 7)
            desk.diagnostic_frame('patient')
            desk.expect("Look at the slip")
            require(wire.wait('message', '1', 9), True, 'courier receipt')
            time.sleep(1.6)
            desk.diagnostic_frame('receipt')
            desk.expect("That pattern" if alternative else "my signature")
            require(wire.wait('message', '1', 9), True, 'key envelope')
            time.sleep(.65)
            desk.diagnostic_frame('envelope')
            target = '2' if alternative else '1'
            require(desk.value('_FCClinicAnswer'), target, 'name response')
            require(desk.value('_FCClinicAsk'), target, 'slip response')
            print('Envelope clue', wire.script('GetUIString "MessageMenu/FCVaultEnvelope/Route/string"'), flush=True)
            desk.expect('get the keys')
            require(wire.wait('message', '1', 25), True, 'association')
            desk.expect('dog barking' if alternative else 'mutt')
            desk.until('MenuMode 1048', '1', 36)
        time.sleep(5)
        desk.diagnostic_frame('arrival')
        if place == 1:
            tags()
        traits()
        if place == 1:
            desk.until('player.AuxVarGetFlt "_FCWestArrival"', '7', 36)
        time.sleep(1)
        desk.diagnostic_frame('aftertraits')
        report()
        case_report()
        if place == 1:
            require(desk.value('_FCWestArrival'), '7', 'completed handoff')
            require(desk.value('_FCTripOrigin'), '1', 'persistent route')
            import recovery_wire
            recovery_wire.run(profile)
    except Exception:
        print('End clinic', [wire.script(q) for q in ('GetStage VCG01', 'GetStageDone VCG01 0',
                  'GetVariable "bRunTimer" VCG01', 'GetVariable "bGiveTest" VCG01',
                  'GetVariable "bBeganTest" VCG01', 'GetActiveMenuMode',
                  '(GetFormFromMod "FalloutNV.esm" "104C0F").GetSitting', 'GetPlayerControlsDisabled')], flush=True)
        print('clinic UDF', wire.script('CompileScript "FCVault/Clinic.txt"'), 'step', desk.value('_FCClinicStep'), flush=True)
        desk.diagnostic_frame('trip-error')
        report()
        case_report()
        raise
