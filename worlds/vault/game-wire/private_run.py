"""Run a bounded wire test from lane.sh on a private desktop and disposable profile."""
import argparse
from contextlib import ExitStack
import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
LOCAL = Path(os.environ.get('FC_WIRE_LOCAL', HERE.parent)).resolve()
CAPTURE = LOCAL / 'cast-runtime/tools/OpenNV.FlatCapture'
TESTS = LOCAL.parents[1] / 'ttwvr-seated-controls/tests'
sys.path[:0] = [str(CAPTURE), str(TESTS)]
if (HERE.parents[2] / 'mods/road-voice').is_dir():
    sys.path.append(str(HERE.parents[2] / 'mods/road-voice'))
import flat_desktop as booth
import flat_game as flat
import left_behind
import newest
import slot
import wire


def stage(root, target, hall, trial):
    game = root / 'game'
    game.mkdir()
    base = os.environ.get('FC_TTW_ONLY') == '1'
    if base and (target != 'ttw' or trial.__name__ != 'graphics_wire' or trial.RENDERER or trial.FAR):
        raise ValueError('The TTW comparison requires a separate flat New Vegas slot')
    wrappers = set() if getattr(trial, 'RENDERER', False) else {'dsound.dll', 'd3d9.dll'}
    if getattr(trial, 'DIRECT', False):
        wrappers.discard('d3d9.dll')
    native_sound = getattr(trial, 'NATIVE_SOUND', False) or trial.__name__ == 'opening_flat' or (
        trial.__name__ == 'trip_wire' and os.environ.get('FC_TRIP_NATIVE_SOUND') == '1')
    if native_sound:
        wrappers.discard('dsound.dll')
    for name in slot.rootnames | wrappers:
        source = slot.game / name
        if source.is_file():
            shutil.copyfile(source, game / name)
    if native_sound:
        expect_wrapper = not getattr(trial, 'DIRECT', False)
        if (game / 'dsound.dll').exists() or (game / 'd3d9.dll').is_file() != expect_wrapper:
            raise RuntimeError('Unexpected audio or display wrapper')
        print('Private audio test with native sound, display wrapper', expect_wrapper, flush=True)
    for source in (slot.game / 'Data').rglob('*'):
        if not source.is_file():
            continue
        # The bounded New Game check only needs the choices and first room.
        # Omit the optional movie link from this disposable game only.
        if (trial.__name__ == 'graphics_wire' and getattr(trial, 'TITLE', False)
                and source.relative_to(slot.game).as_posix().lower() == 'data/video/fnvintro.bik'):
            continue
        destination = game / source.relative_to(slot.game)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix.lower() in slot.assets:
            destination.hardlink_to(source)
        elif source.name.lower() == 'nvse_config.ini':
            shutil.copyfile(source, destination)
    flat.HOME = root / 'organizer'
    flat.REAL = LOCAL / 'route-2077/player'
    flat.QA = flat.REAL / 'profiles/Flat TTW'
    mods = {'Wire': getattr(trial, 'WIRE_MOD', HERE / 'mod')}
    if not base:
        mods['OpenNV'] = hall
    if target == 'new-vegas':
        for name in getattr(trial, 'EXTRA_MODS', ()):
            mods[name] = flat.REAL / 'mods' / name
    plugins = [] if base else ['OpenNV.esp']
    if hasattr(trial, 'prepare'):
        prepared = trial.prepare(root)
        if isinstance(prepared, dict):
            mods.update(prepared)
        else:
            mods['Trial'] = prepared
        plugins.extend(trial.PLUGINS)
    if os.environ.get('FC_PLAYER_LOADOUT'):
        if (target != 'ttw' or trial.__name__ != 'graphics_wire' or os.environ['FC_PLAYER_LOADOUT'] != 'OpenNV'
                or not (os.environ.get('FC_ROUND_TRIP') or trial.QUICK)):
            raise ValueError('Expected a private TTW flight or save test')
        import profile_trial
        return profile_trial.stage(root, hall, mods, trial)
    if base:
        # No custom quest, hall or extra LOD on either arm.
        if plugins or set(mods) - {'Wire', 'Stream', 'Smooth Land'}:
            raise ValueError('Unexpected TTW comparison plugin')
    start = '00000000' if base else f'{len(flat.MASTERS[target]):02X}000B00'
    wishes = [('SCharGenQuest', start), ('SLocalSavePath', '__MO_Saves\\\\'),
              ('bMusicEnabled', 0), ('fDefaultMusicVolume', 0), ('fMainMenuMusicVolume', 0),
              ('fDefaultRadioVolume', 0), *getattr(trial, 'WISHES', ())]
    return flat.organizer(target, mods, plugins, {}, {}, wishes=wishes,
                          size=getattr(trial, 'DISPLAY', (1280, 720)))


def faults():
    """Where the game broke, as the wire wrote it down. The folder goes with the run, so it is read before."""
    written = wire.WIRE / 'faults.txt'
    return written.read_text(errors='replace')[-6000:] if written.is_file() else 'no faults written'


def words_shown(number):
    """All that the windows of a program say, the text in an error box too."""
    import ctypes
    from ctypes import wintypes
    user, said = ctypes.windll.user32, []
    each = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def read(window, _):
        text = ctypes.create_unicode_buffer(600)
        user.SendMessageTimeoutW(window, 0x000D, 600, text, 2, 500, None)
        said.append(text.value)
        return True

    def top(window, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(window, ctypes.byref(owner))
        if owner.value == number:
            read(window, 0)
            user.EnumChildWindows(window, each(read), 0)
        return True
    user.EnumWindows(each(top), 0)
    return [text for text in said if text.strip()]


def silent_start(games):
    """Says what is known of a game that started and never spoke: its work, its answer and the faults it wrote down."""
    print('Silent start: games', games, 'state', wire.state(), flush=True)
    for number in games:
        subprocess.run(['powershell', '-NoProfile', '-Command', f'Get-Process -Id {number} | Format-List CPU,Responding,WorkingSet64,MainWindowTitle'], check=False)
        print('Its windows say', words_shown(int(number)), flush=True)
    print(faults(), flush=True)


def worker(args, resources):
    desktop = booth.guard()
    import camera
    camera.probe()
    for _ in range(90):                         # Steam may open a game of its own right after another run; it closes again
        if not flat.games(anyone=True):
            break
        time.sleep(2)
    else:
        raise RuntimeError('A game is already running')
    root = args.root
    wire.WIRE = root / 'wire'
    for name in ('in', 'out'):
        (wire.WIRE / name).mkdir(parents=True)
    import importlib
    sys.path.insert(0, str(args.trials))
    trial = importlib.import_module(args.test)
    newest.use(trial)
    profile = stage(root, args.target, args.hall, trial)
    if hasattr(trial, 'select_graphics'):
        trial.select_graphics(profile, resources)
    if hasattr(trial, 'before_launch'):
        trial.before_launch(profile)
    if hasattr(trial, 'observe_launch'):
        trial.observe_launch(resources)
    env = dict(os.environ, OPENNV_WIRE=str(wire.WIRE), FC_PRIVATE_WIRE='1',
               PATH=flat.STEAM + ';' + os.environ['PATH'])
    env.pop('FC_PRIVATE_RENDERER', None)
    if getattr(trial, 'RENDERER', False):
        if 'private_renderer.seed_native(overlay)' not in (TESTS / 'usvfs_launch.py').read_text():
            raise RuntimeError('Native isolation required for the renderer')
        env = trial.launch_environment(env)
        env['FC_PRIVATE_RENDERER'] = '1'
    cmd = [sys.executable, '-B', '-u', TESTS / 'usvfs_launch.py',
           flat.HOME, root / 'game', args.target, desktop]
    launcher = subprocess.Popen(cmd, env=env)
    flat.FAMILY.add(launcher.pid)
    try:
        deadline = time.monotonic() + getattr(trial, 'START_SECONDS', 75)
        while time.monotonic() < deadline:
            children = flat.games()
            if launcher.poll() is not None:
                raise RuntimeError(f'Launcher ended early {launcher.returncode}')
            current = wire.state()
            pid = int(current.get('process', 0))
            if wire.alive() and pid in children:
                break
            time.sleep(.03)
        else:
            silent_start(children)
            raise RuntimeError('No wire from our own game')
        print('Private wire ready', current, flush=True)
        # Hold query-only access to the verified child so a crash can be
        # distinguished from a slow reply, even after Windows retires its PID.
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.restype = ctypes.c_void_p
        process = ctypes.c_void_p(kernel.OpenProcess(0x1000, False, pid))
        if not process.value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            trial.run(profile)
        finally:
            code = ctypes.c_uint32()
            if kernel.GetExitCodeProcess(process, ctypes.byref(code)):
                status = 'running' if code.value == 259 else f'exited {code.value:08X}'
                print('Private game', status, 'last state', wire.state(), flush=True)
                if code.value != 259:
                    print(faults(), flush=True)
            kernel.CloseHandle(process)
    finally:
        if hasattr(trial, 'report_worker'):
            try:
                trial.report_worker(root)
            except Exception as error:
                print('Worker report failed', error, flush=True)
        for pid in flat.games():
            subprocess.run(['taskkill', '/PID', str(pid), '/F'], check=False)
        launcher.wait(timeout=20)


def leave_nobody():
    """Whatever ends this program, its time limit too, ends the game it started. Two games at once would spoil both."""
    class Limits(ctypes.Structure):
        _fields_ = [('times', ctypes.c_int64 * 2), ('flags', ctypes.c_uint32), ('rest', ctypes.c_size_t * 15)]
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.restype = kernel.GetCurrentProcess.restype = ctypes.c_void_p
    job = ctypes.c_void_p(kernel.CreateJobObjectW(None, None))
    limits = Limits(flags=0x2000)          # everybody in the job goes when its last handle does
    if not (kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), 144 if ctypes.sizeof(ctypes.c_void_p) == 8 else 112)
            and kernel.AssignProcessToJobObject(job, ctypes.c_void_p(kernel.GetCurrentProcess()))):
        raise ctypes.WinError(ctypes.get_last_error())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('test', choices=['locker', 'origin', 'squad_wire', 'crew_walk', 'ring_trip', 'highway_wire', 'mission_wire', 'classic_wire', 'water_wire',
                                        'station', 'arcade_trip', 'license_wire', 'machine_wire', 'rt_trial', 'survey_wire',
                                        'studio_start', 'road_wire', 'camera_wire', 'commission_wire', 'trip_wire', 'clinic_wire', 'discharge_wire', 'bedside_wire', 'use_wire', 'opening_flat', 'hill_wire', 'live_wire', 'birth_wire', 'home_wire', 'second_wire', 'matrix_wire', 'land_wire', 'intro_wire', 'stream_wire', 'mojave_loop', 'graphics_wire', 'cockpit', 'boston_walk', 'boston_quest', 'boston_vr', 'boston_compile', 'boston_self', 'boston_face'])
    parser.add_argument('--trials', type=Path, default=LOCAL.parent / 'mods/king-tide/trials')
    parser.add_argument('--target', choices=['new-vegas', 'ttw'], default='new-vegas')
    parser.add_argument('--hall', type=Path, default=LOCAL / 'map-world/hall')
    parser.add_argument('--root', type=Path)
    args = parser.parse_args()
    leave_nobody()
    if args.root:
        with ExitStack() as resources:
            worker(args, resources)
        return 0
    if os.environ.get('FC_TTW_ONLY') != '1' and not (args.hall / 'OpenNV.esp').is_file():
        parser.error('Missing hall build')
    left_behind.sweep(LOCAL, flat.unlink, flat.clean)
    with tempfile.TemporaryDirectory(dir=LOCAL, prefix='private-wire-') as scratch:
        root = Path(scratch)
        left_behind.sign(root)
        booth.qa = root / 'checks'
        cmd = [sys.executable, '-B', '-u', Path(__file__).resolve(), args.test,
               '--target', args.target, '--hall', args.hall.resolve(), '--root', root,
               '--trials', args.trials.resolve()]
        try:
            result = booth.launch(cmd, True)
            if args.test in ('mojave_loop', 'graphics_wire', 'cockpit'):
                print((booth.qa / 'desktop-test.log').read_text(errors='replace'))
            elif result:
                lines = (booth.qa / 'desktop-test.log').read_text(errors='replace').splitlines()
                print('\n'.join(line for line in lines if not line.startswith('Fly result '))[-2200:])
            elif args.test not in ('stream_wire', 'survey_wire', 'highway_wire', 'mission_wire', 'classic_wire'):
                print((booth.qa / 'desktop-test.log').read_text(errors='replace')[-2200:])
            if args.test in ('rt_trial', 'use_wire', 'trip_wire', 'hill_wire', 'live_wire', 'birth_wire', 'home_wire', 'second_wire', 'matrix_wire', 'land_wire', 'intro_wire', 'stream_wire', 'survey_wire', 'highway_wire', 'mission_wire', 'classic_wire'):
                lines = (booth.qa / 'desktop-test.log').read_text(errors='replace').splitlines()
                for line in lines:
                    if line.startswith(('Classic ', 'Mission ', 'Water ', 'Private game ', 'Hill ', 'Highway ', 'Home ', 'Land ', 'Second ', 'View ', 'Fly ', 'Intro ', 'Preview cadence', 'Game clock', 'Decoded take', 'Recorded mix',
                                        'Captured game peak', 'Moving view', 'View delta', 'Diagnostic ',
                                        'Mix levels', 'Cue', 'Active', 'End ', 'Private audio', 'Signed photograph',
                                        'Private keyboard', 'Reticle', 'Dispatch input', 'Envelope clue',
                                        'Bound Use', 'Plate input', 'Simulator Use', 'Using diagnostic', 'On plate',
                                        'Farewell ', 'Transfer ', 'Driver report', 'Inventory ', 'Dialogue',
                                        'Wake ', 'Walk ', 'Door ', 'Nursery ', 'Capital ', 'On foot outside',
                                        'First road', 'First title', 'First stand', 'Advancing title', 'Table camera',
                                        'Map stage', 'Independent usable', 'Rejected full map', 'Exit ')):
                        print(line)
            if not result and args.test == 'graphics_wire' and os.environ.get('FC_CELL_AUDIT') == '1':
                import cell_audit
                cell_audit.compare(root)
            return result
        finally:
            if (root / 'organizer/mods').is_dir():
                flat.clean(root / 'organizer')


if __name__ == '__main__':
    sys.exit(main())
