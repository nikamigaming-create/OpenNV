"""Test the renderer only inside a fresh, isolated private_run worker."""
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

import wire
from room import do, enter
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'mods/road-voice'))
import private_renderer as renderer

RENDERER = True
PLUGINS = ()
DISPLAY = renderer.DISPLAY
WISHES = (*renderer.WISHES, ('fDefaultMasterVolume', 0))
TRACING = os.environ.get('FC_RAY', 'on') == 'on'
ENV = {}
PHASE = os.environ.get('FC_RT_PHASE', 'probe')
CAPITAL = PHASE in ('capital', 'nursery')
ROAD = CAPITAL or PHASE in ('voyage', 'incident', 'clinic')
IGNITION = PHASE in ('ignition', 'highway', 'intro')
DISCHARGE = PHASE == 'discharge'
WAKE = PHASE == 'wake'
COLD = ROAD or WAKE or DISCHARGE or PHASE in ('clinic_sound', 'reel', 'cold', 'lighting', 'coldstart', 'sound', 'sequence', 'measure', 'detail', 'slow')
STUDIO = COLD or IGNITION or PHASE in ('photo', 'start')
RECORD = IGNITION or ROAD or WAKE or DISCHARGE or PHASE in ('clinic_sound', 'sound', 'sequence', 'reel')
if RECORD:
    WISHES = (*renderer.WISHES, ('fDefaultMasterVolume', .35),
              ('fDefaultEffectsVolume', .25), ('fDefaultVoiceVolume', .92))


def prepare(root):
    mods, environment = renderer.prepare(root, tracing=TRACING)
    ENV.update(environment)
    if IGNITION or PHASE in ('sequence', 'clinic_sound') or ROAD or WAKE or DISCHARGE:
        path = root / 'renderer' / renderer.INI
        config = path.read_bytes()
        if config.count(b'Resolution=100%') != 1:
            raise ValueError('Unrecognized film settings')
        path.write_bytes(config.replace(b'Resolution=100%', b'Resolution=75%'))
    elif os.environ.get("FC_STUDIO_WIDE") == '1':
        path = root / 'renderer' / renderer.INI
        config = path.read_bytes()
        if config.count(b'Resolution=100%') != 1:
            raise ValueError('Unrecognized film settings')
        path.write_bytes(config.replace(b'Resolution=100%', b'Resolution=80%') +
                         b'\r\n[DLSS]\r\nbEnabled=1\r\n')
        ENV['FC_XRSIM_DELIVERY'] = '3'
    elif os.environ.get("FC_STUDIO_NATIVE") == '1':
        path = root / 'renderer' / renderer.INI
        config = path.read_bytes()
        if config.count(b'Upscaler=DLSS') != 1:
            raise ValueError('Unrecognized upscaler')
        path.write_bytes(config.replace(b'Upscaler=DLSS', b'Upscaler=Off'))
    if PHASE in ('sound', 'detail', 'lighting', 'measure'):
        path = root / 'renderer' / renderer.INI
        with path.open('ab') as config:
            config.write(b'\r\n[General]\r\niLogLevel=3\r\n')
    if STUDIO:
        from machine_wire import CONTROLS, PHOTO
        if os.environ.get('FC_STUDIO_CORE') == '1':
            # The same alternate DLSS output path as the working pinball
            # reel. Only our local 1.3.1-compatible controls module.
            import hashlib
            core = CONTROLS / 'build/SeatedControls.dll'
            if (core.resolve() != core or hashlib.sha256(core.read_bytes()).hexdigest() !=
                    '5c84aa298cf1b1aee82695f2391181b83aa9a727e9bc193e45800cf7a5aa2e2a'):
                raise RuntimeError('Recheck the local 1.3.1 controls build')
            plugins = root / 'controls/NVSE/Plugins'
            plugins.mkdir(parents=True)
            shutil.copyfile(core, plugins / core.name)
            mods['Private controls'] = root / 'controls'
        source = CONTROLS / 'build/license-studio/mod' / PHOTO
        target = root / 'portrait' / PHOTO
        target.parent.mkdir(parents=True)
        shutil.copyfile(source, target)
        mods['Private portrait'] = root / 'portrait'
        ENV['FC_STUDIO_PORTRAIT'] = '1'
    if WAKE:
        import bedside_wire
        mods['Local arrival observation'] = bedside_wire.prepare(root)['Local arrival observation']
    if IGNITION and TRACING:
        ENV['FC_STAGE_CAMERA'] = '1'
    if RECORD:
        from dispatch_stage import stage
        mods['Dispatch'] = stage(root / 'dispatch')
        ENV['FC_DISPATCH_RECORD'] = '1'
    print('Temporary renderer', 'on' if TRACING else 'off', DISPLAY, flush=True)
    return mods


def before_launch(profile):
    if PHASE == 'clinic_sound' or DISCHARGE:
        import recovery_wire
        recovery_wire.seed(profile)
    elif ROAD or WAKE:
        from trip_wire import seed_issued
        seed_issued(profile)
    elif COLD:
        from studio_start import seed
        seed(profile)


def launch_environment(env):
    if not ENV:
        raise RuntimeError('Renderer not prepared')
    return renderer.child_environment(env, ENV)


def snapshot(root):
    path = root / 'wire/xr/state.json'
    if not path.is_file():
        return {}
    for _ in range(6):
        try:
            state = json.loads(path.read_bytes())
            fields = ('frame', 'sessionRunning', 'sessionState', 'layeredFrames', 'paceMode',
                      'refreshHz', 'lastCmdError', 'actionsAttached', 'cmdSeq')
            return {key: state[key] for key in fields if key in state}
        except (ValueError, OSError):
            time.sleep(.05)
    return {}


def report_worker(root):
    native = root / 'organizer/native/FalloutNV'
    print('XR progress', snapshot(root), flush=True)
    stage = root / 'game/OpenNVStage.log'
    if stage.is_file():
        print('Map stage', [l for l in stage.read_text(errors='replace').splitlines()
              if 'Users' not in l and ':\\' not in l][-10:], flush=True)
    for path in (root / 'game/SeatedControls.log', root / 'game/FCLicensePhoto.log', root / 'wire/dispatch.log'):
        if path.is_file():
            print(*path.read_text(errors='replace').splitlines()[-9:], sep='\n', flush=True)
    if native.is_dir():
        print('Isolated native outputs', {p.name: p.stat().st_size for p in native.iterdir()
                                         if p.is_file() and p.name.startswith(('TTWVR', 'NVVR'))}, flush=True)
    log = native / 'TTWVR.log'
    if log.is_file():
        lines = log.read_text(errors='replace').splitlines()
        matches = [line[:165] for line in lines if re.search(
            r'DXR|ray trac|xrsim|failed|error|RT host|rt_host|initializ.*OpenXR', line, re.I)
            and not re.search(r'Users[\\/]|OneDrive', line, re.I)]
        print('Renderer messages', *matches[:5], *matches[5:][-5:], sep='\n', flush=True)


def settled_title(root):
    """Never queue a load while the first renderer handshake is blocked."""
    end = time.monotonic() + 175
    first = None
    while time.monotonic() < end:
        state = wire.state()
        view = snapshot(root)
        if (wire.alive() and state.get('main_menu') == '1' and view.get('sessionRunning')
                and view.get('layeredFrames', 0) > 0):
            if first is None:
                first = (int(state['frame']), view['layeredFrames'])
            elif int(state['frame']) >= first[0] + 18 and view['layeredFrames'] >= first[1] + 18:
                print('Advancing title', first, state['frame'], view['layeredFrames'], flush=True)
                return
        else:
            first = None
        time.sleep(.16)
    raise RuntimeError('No advancing title in this simulator')


def wait_for_renderer(root, ini):
    # The simulator can present the menu before its separate DXR helper
    # starts. Wait for the whole pipeline to settle before a save load.
    from check_take import check_lighting
    settings = ini.read_text(encoding='cp1252')
    deadline = time.monotonic() + 108
    stable = None
    native = root / 'organizer/native/FalloutNV/TTWVR.log'
    while time.monotonic() < deadline:
        try:
            check_lighting(settings, native.read_text(errors='replace'))
        except ValueError as error:
            if str(error) != 'No renderer readiness evidence':
                raise
        else:
            now = time.monotonic()
            if not wire.alive():
                stable = None
            elif stable is None:
                stable = now, snapshot(root).get('layeredFrames', 0)
            elif now - stable[0] >= 16 and snapshot(root).get('layeredFrames', 0) >= stable[1] + 200:
                print('Private title and DXR stable', flush=True)
                return
        time.sleep(.5)
    raise RuntimeError('No steady DXR title')


def run(profile):
    root = wire.WIRE.parent
    ini = root / 'renderer' / renderer.INI
    if ('Ray Tracing=' + ('On' if TRACING else 'Off')) not in ini.read_text(encoding='cp1252'):
        raise RuntimeError('Wrong worker configuration')
    for path in profile.glob('Fallout*.ini'):
        if re.search(r'(?im)^(?:bMusicEnabled|fDefaultMusicVolume|fMainMenuMusicVolume|fDefaultRadioVolume)\s*=\s*(?!0(?:\.0+)?\s*$)\S', path.read_text(encoding='cp1252')):
            raise RuntimeError('Music must be disabled for this test')
    print('Early simulator', snapshot(root), flush=True)
    if ROAD or WAKE or DISCHARGE or IGNITION:
        settled_title(root)
        if TRACING:
            wait_for_renderer(root, ini)
    if IGNITION:
        import ignition_wire
        ignition_wire.begin(profile)
    elif PHASE == 'clinic_sound' or DISCHARGE:
        from recovery_wire import load
        load(profile)
    elif ROAD or WAKE:
        from trip_wire import load
        load(profile)
    elif COLD:
        from studio_start import load
        if PHASE == 'slow' or os.environ.get('FC_STUDIO_PACE') == '1':
            wire.wait('main_menu', '1', 60)
            time.sleep(18)
            print('Limit XR to 30 Hz', wire.headset('pace free 30'), flush=True)
        load(profile)
    elif PHASE == 'start':
        from license_wire import first as new
        new()
    else:
        enter()
    first = snapshot(root)
    print('Room on entry', first, wire.state(), flush=True)
    time.sleep(4)
    last = snapshot(root)
    if not last.get('sessionRunning') or last.get('layeredFrames', 0) <= first.get('layeredFrames', 0):
        raise RuntimeError('No advancing composed frames in room')
    log = (root / 'organizer/native/FalloutNV/TTWVR.log').read_text(errors='replace')
    if "runtime 'bvr-xrsim'" not in log:
        raise RuntimeError('No renderer log in worker')
    if os.environ.get('FC_STUDIO_CORE') == '1':
        core_log = (root / 'game/SeatedControls.log').read_text(errors='replace')
        if 'TTR 1.3.1 alternate DLSS output copy installed' not in core_log:
            raise RuntimeError('The tested output copy was not selected')
        print('Private 1.3.1 alternate output copy confirmed', flush=True)
    if TRACING:
        from check_take import check_lighting
        check_lighting(ini.read_text(encoding='cp1252'), log)
    print('COMPOSED_FRAME_PROGRESS', last, flush=True)
    if PHASE in ('lamp', 'photo'):
        from eye_check import kiosk
        # This renderer can stop drawing on fresh entry. Use the same local
        # save/load boundary for both diagnostic lighting conditions.
        name = 'LampTrial'
        destination = profile / 'saves' / (name + '.fos')
        if destination.exists() or not wire.state().get('cell', '').endswith('000800 kind 57'):
            raise RuntimeError('Expected an empty profile and the vault')
        do('player.AuxVarSetFlt "_FCLApplication" 1')
        print(wire.order('console', 'save ' + name), flush=True)
        time.sleep(4)
        if not destination.is_file():
            raise RuntimeError('No save in the private profile')
        print(wire.order('console', 'load ' + name), flush=True)
        time.sleep(7)
        if not wire.wait('cell', '000800 kind 57', 25) or not wire.wait('loading', '0', 20):
            raise RuntimeError('The private lighting setup did not restore')
        if wire.script('player.AuxVarGetFlt "*FCLMode"') == '0':
            from license_wire import call
            if call(1) != '1':
                raise RuntimeError('Could not start the room application')
        print('Restored lamp view', wire.state(), snapshot(root), flush=True)
        if PHASE == 'lamp':
            kiosk(root, TRACING)
    if PHASE in ('cold', 'detail', 'slow'):
        from studio_walk import motion
        motion(TRACING)
    if PHASE in ('lighting', 'measure'):
        from eye_check import kiosk
        kiosk(root, TRACING)
    if PHASE in ('start', 'photo', 'coldstart'):
        from studio_walk import run
        run(profile)
    if PHASE == 'ignition':
        ignition_wire.controls(profile)
    if PHASE == 'clinic_sound':
        from clinic_wire import listen
        listen()
    if WAKE:
        from bedside_wire import shoot
        shoot()
    if DISCHARGE:
        from discharge_wire import observe
        observe(profile)
    if CAPITAL:
        from studio_east import shoot
        shoot(profile, PHASE)
    elif ROAD:
        from studio_road import shoot
        shoot(profile, PHASE)
    if PHASE in ('sequence', 'highway'):
        from studio_sequence import issue
        from trip_wire import FRESH, ISSUED, save
        if PHASE == 'highway' and not FRESH:
            raise RuntimeError('Use the first-shift slot for the title-to-wallet run')
        issue(profile, signed_in=PHASE == 'highway')
        if not ISSUED.exists():
            save(profile)
        if FRESH:
            from studio_road import original_photo
            original_photo()
    if PHASE == 'reel':
        from studio_reel import opening
        opening()
    if PHASE == 'sound':
        from studio_walk import audio_trial
        audio_trial(profile)
