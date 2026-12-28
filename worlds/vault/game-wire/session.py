"""Hold a New Vegas open on the wire. Start it through session.sh, from a terminal.

python session.py <new-vegas|ttw|vr> <minutes> [mod folder with OpenNV.esp] [game: begin with the game's own quest]
vr is Tale of Two Wastelands in TTWVR 1.3.1 with ray tracing on, worn by the simulated headset.
The game is told what to do through wire.py, from anywhere. It ends with the time, or with `wire.py end`.
"""
import ctypes, json, os, re, subprocess, sys, threading, time, shutil
from pathlib import Path
sys.path[:0] = ['D:/code/ttwvr-seated-controls/tests', 'D:/code/ttwvr-seated-controls']
import flat_game as flat
HERE = Path(__file__).resolve().parent; WIRE = HERE / 'wire'
flat.HOME = flat.ROOT / 'work/wire-game'
VR = sys.argv[1] == 'vr'; target, minutes = 'ttw' if VR else sys.argv[1], float(sys.argv[2]); mod = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else None

TTWVR = Path('D:/TTWVR/Filthy Flashlight/mods/TTWVR 1.3.1'); STATE = Path.home() / 'OneDrive/Documents/My Games/FalloutNV/TTWVR.state'
def headset():
    """Our own copy of the settings, and the surroundings of the simulated headset. vr.json may ask for others at each start."""
    asked = json.loads((HERE / 'vr.json').read_text()) if (HERE / 'vr.json').exists() else {}
    said = (TTWVR / 'NVSE/Plugins/TTWVR/TTWVR.ini').read_text(encoding='cp1252')
    for name, value in {'Ray Tracing': 'On', 'Frame Gen': 'Off', 'Fov Render': '100%', 'Upscaler Level': 'Quality', 'Resolution': '100%', **asked.get('settings', {})}.items():
        said, times = re.subn(rf'(?m)^{name}=.*$', f'{name}={value}', said)
        if times != 1: raise SystemExit(f'TTWVR.ini does not say {name} once')
    own = WIRE / 'settings/NVSE/Plugins/TTWVR'; own.mkdir(parents=True, exist_ok=True); (own / 'TTWVR.ini').write_text(said + asked.get('more', ''), encoding='cp1252')
    worn = WIRE / 'xr'; shutil.rmtree(worn, ignore_errors=True); worn.mkdir()
    os.environ.pop('FC_XRSIM_DELIVERY', None)
    return dict(XR_RUNTIME_JSON=str(flat.ROOT / 'xrsim/runtime.json'), BVR_XRSIM_DIR=str(worn), SEATED_TEST_DIR=str(worn), SC_TEST_ISOLATE_BODY='1', XR_API_LAYER_PATH='', XR_ENABLE_API_LAYERS='', **asked.get('around', {}))

def unseen(target, environment):
    """TTWVR draws only full screen and in its own size. So the game gets a desktop of its own, away from the owner's."""
    ui = ctypes.WinDLL('user32', use_last_error=True); ui.CreateDesktopW.restype = ctypes.c_void_p; name = f'OpenNV_{os.getpid()}'
    if not ui.CreateDesktopW(name, None, None, 0, 0x01ff, None): raise ctypes.WinError(ctypes.get_last_error())
    for _ in range(flat.CLOSING):
        if not flat.games(anyone=True): break
        time.sleep(1)
    else: raise SystemExit('New Vegas is already open')
    game = subprocess.Popen([sys.executable, '-B', '-u', str(flat.ROOT / 'tests/usvfs_launch.py'), str(flat.HOME), str(flat.GAME), target, name], env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    flat.FAMILY.clear(); flat.FAMILY.add(game.pid); return game
if VR: flat.launch = unseen

over = threading.Event()
def know():
    """The loader between us and the game lives only for a moment; whoever misses it does not know the game as its own."""
    while not over.wait(.01 if not (WIRE / 'state.txt').exists() else 1): flat.games(); (WIRE / 'games.txt').write_text(' '.join(map(str, flat.games())))

def close():
    """End the game this session opened, by the number it told us itself."""
    try: number = (WIRE / 'state.txt').read_text().split()[1]
    except (OSError, IndexError): return
    if number.isdigit() and 'FalloutNV.exe' in subprocess.run(['tasklist', '/FI', f'PID eq {number}'], capture_output=True, text=True).stdout: subprocess.run(['taskkill', '/F', '/PID', number], capture_output=True)

shutil.rmtree(WIRE, ignore_errors=True)
for name in ('in', 'out'): (WIRE / name).mkdir(parents=True)
flat.clean(flat.HOME)
worn = headset() if VR else {}; kept = STATE.read_bytes() if VR and STATE.is_file() else None
also = {Path(folder).name: Path(folder) for folder in os.environ.get('ALSO', '').split(';') if folder}        # ALSO: folders of other mods of ours, with ; between
mods = {'Wire': HERE / 'mod', **also, **({'OpenNV': mod} if mod else {}), **({'Ray Tracing': WIRE / 'settings', 'TTWVR 1.3.1': TTWVR} if VR else {})}
try:
    flat.organizer(target, mods, ['OpenNV.esp'] if mod else [], {}, {}, size=(2944, 2208) if VR else (1600, 900), wishes=[('bMultiThreadAudio', 0), ('bFull Screen', 1), ('iPresentInterval', 0)] * VR + ([('SCharGenQuest', f'{len(flat.MASTERS[target]):02X}000B00')] if mod and sys.argv[4:] != ['game'] and not os.environ.get('BARE') else []))
    for save in (HERE / 'saves').glob('FCStart.*') if VR else (): shutil.copy2(save, flat.HOME / 'profiles' / target / 'saves')       # TTWVR draws on only in a game that was loaded
    threading.Thread(target=know, daemon=True).start()
    end = time.time() + minutes * 60
    while time.time() < end - 20 and not (WIRE / 'end').exists():       # a game that breaks is started again until the time is up
        (WIRE / 'state.txt').unlink(missing_ok=True); print(time.strftime('%H:%M:%S'), 'start', flush=True)
        if VR: worn = headset()
        flat.play(target, (end - time.time()) / 60, lambda line, number: None, OPENNV_WIRE=str(WIRE), **worn); close(); time.sleep(4)
finally:
    over.set(); close(); time.sleep(1.5); flat.clean(flat.HOME)
    if kept is not None: STATE.write_bytes(kept)       # what TTWVR remembers of the owner's own headset
