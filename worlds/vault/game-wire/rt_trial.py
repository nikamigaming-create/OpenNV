"""Test the renderer only inside a fresh, isolated private_run worker."""
import json
import os
from pathlib import Path
import re
import sys
import time

import wire
from room import enter
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'mods/road-voice'))
import private_renderer as renderer

RENDERER = True
PLUGINS = ()
DISPLAY = renderer.DISPLAY
WISHES = (*renderer.WISHES, ('fDefaultMasterVolume', 0))
TRACING = os.environ.get('FC_RAY', 'on') == 'on'
ENV = {}


def prepare(root):
    mods, environment = renderer.prepare(root, tracing=TRACING)
    ENV.update(environment)
    print('Temporary renderer', 'on' if TRACING else 'off', DISPLAY, flush=True)
    return mods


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


def run(profile):
    root = wire.WIRE.parent
    ini = root / 'renderer' / renderer.INI
    if ('Ray Tracing=' + ('On' if TRACING else 'Off')) not in ini.read_text(encoding='cp1252'):
        raise RuntimeError('Wrong worker configuration')
    for path in profile.glob('Fallout*.ini'):
        if re.search(r'(?im)^(?:bMusicEnabled|fDefaultMusicVolume|fMainMenuMusicVolume|fDefaultRadioVolume)\s*=\s*(?!0(?:\.0+)?\s*$)\S', path.read_text(encoding='cp1252')):
            raise RuntimeError('Music must be disabled for this test')
    print('Early simulator', snapshot(root), flush=True)
    enter()
    first = snapshot(root)
    print('Room on entry', first, wire.state(), flush=True)
    time.sleep(4)
    last = snapshot(root)
    if not last.get('sessionRunning') or last.get('layeredFrames', 0) <= first.get('layeredFrames', 0):
        raise RuntimeError('No advancing composed frames in room')
    if not (root / 'organizer/native/FalloutNV/TTWVR.log').stat().st_size:
        raise RuntimeError('No renderer log in worker')
    print('COMPOSED_FRAME_PROGRESS', last, flush=True)
    if os.environ.get('FC_RT_PHASE') == 'lamp':
        from eye_check import kiosk
        kiosk(root, TRACING)
