"""The same trip through flat TTW on Windows' own Direct3D 9 or on another one, and what each of them costs.

FC_TRAVERSAL_XR=1 takes the same trip in TTWVR and the simulated headset, seen from outside only, through the settings of stream_wire.
FC_GRAPHICS names a 32-bit d3d9.dll for the disposable game (DXVK, for example). Without it the game draws through Windows. Both runs use the
same display layer. FC_CODE_SEEN names a folder for the game's code of the plain run, to compare with TTWVR's. FC_SMOOTH=1 adds our
Smooth Land. FC_FAR=1 adds the player's own TTWVR far land pack, and FC_GRID=7 loads more
land in full detail. FC_SPLIT=3 draws far land finer from twice the usual 1.5. FC_LOW=600 follows the ground at that height, at 154 km/h. FC_QUICK=5 flies the fast straight five times and nothing else, for a comparison of two such runs. FC_FILM names a folder
for a film of one more such flight. It measures the game's address space, video memory and main-loop intervals, not GPU presentation.
"""
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

import flight_film
import redirects
import room
import stream_wire
import wire

FAR = os.environ.get('FC_FAR', '')
FAR_LAND = Path('D:/TTWVR/Filthy Flashlight/mods/TTWVR LOD Medium')      # the player's own copy, only read
PLUGINS, EXTRA_MODS = (('TTWVR LOD.esp',) if FAR else ()), ()
DISPLAY = (1920, 1080)
LOW = int(os.environ.get('FC_LOW', '0'))
SPLIT = os.environ.get('FC_SPLIT', '')
CLEAR = '(GetFormFromMod "FalloutNV.esm" "176574")'
GRID = int(os.environ.get('FC_GRID', '5'))      # squares of land in full detail along each side, with the player in the middle
WISHES = (*stream_wire.WISHES, ('iPresentInterval', 0), ('uGridsToLoad', GRID), ('uExterior Cell Buffer', (GRID + 1) ** 2))
WIRE_MOD = stream_wire.WIRE_MOD
LAYER = Path(__file__).resolve().parents[1] / 'dxvk-proof/build/d3d9.dll'
CHOSEN = os.environ.get('FC_GRAPHICS')
CODE = os.environ.get('FC_CODE_SEEN')
SMOOTH = Path(__file__).resolve().parents[2] / 'worlds/vault/smooth-land/mod' if os.environ.get('FC_SMOOTH') == '1' else None
QUICK = int(os.environ.get('FC_QUICK', '0'))
FILM = os.environ.get('FC_FILM')
if FILM:
    DISPLAY = (1280, 720)                       # the camera copies every picture, and at full size that alone cost more than the game
PLACES = (('Goodsprings', 'cow WastelandNV -18 0'), ('Primm', 'cow WastelandNV -17 -16'), ('Novac', 'cow WastelandNV 8 -11'),
          ('Boulder City', 'cow WastelandNV 17 -1'), ('Outer Vegas', 'cow WastelandNV 3 8'), ('North Vegas', 'cow WastelandNV 0 14'))
JUMP = 'cow WastelandNV -5 15'
FLIGHTS = ((2, 2000, stream_wire.LOOP), (1, 4000, stream_wire.START), (1, 8000, stream_wire.START))
MB = 1 << 20
VIEW_APART = 6                                 # of 255, on average, between the two ends of the straight. A still picture gives under one
KINDS = {0x20000: 'private', 0x40000: 'mapped', 0x1000000: 'image'}
RENDERER = stream_wire.RENDERER
CONTROLS = next((up / 'ttwvr-seated-controls' for up in Path(__file__).resolve().parents if (up / 'ttwvr-seated-controls').is_dir()), None)
if RENDERER:
    if CHOSEN:
        raise RuntimeError('TTWVR brings its own graphics layer')
    DISPLAY, WISHES = stream_wire.DISPLAY, stream_wire.WISHES
    launch_environment = stream_wire.launch_environment


class Region(ctypes.Structure):
    _fields_ = [('base', ctypes.c_uint64), ('allocation', ctypes.c_uint64), ('allocated', ctypes.c_uint32), ('partition', ctypes.c_uint32),
                ('size', ctypes.c_uint64), ('state', ctypes.c_uint32), ('protect', ctypes.c_uint32), ('type', ctypes.c_uint32), ('pad', ctypes.c_uint32)]


def address_space(pid):
    """Every piece of the game's 4 GB: what is taken, what is free and the largest hole left."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.VirtualQueryEx.argtypes = ctypes.c_void_p, ctypes.c_uint64, ctypes.POINTER(Region), ctypes.c_size_t
    kernel.VirtualQueryEx.restype = ctypes.c_size_t
    process = kernel.OpenProcess(0x410, False, pid)
    if not process:
        raise ctypes.WinError(ctypes.get_last_error())
    taken = {'private': 0, 'mapped': 0, 'image': 0, 'reserved': 0}
    free = largest = address = 0
    blocks = {}
    piece = Region()
    try:
        while address < 0xFFFF0000 and kernel.VirtualQueryEx(process, address, ctypes.byref(piece), ctypes.sizeof(piece)):
            if piece.state == 0x10000:
                free += piece.size
                largest = max(largest, piece.size)
            else:
                committed = piece.size if piece.state == 0x1000 else 0
                taken[KINDS[piece.type] if committed else 'reserved'] += piece.size
                block = blocks.setdefault(piece.allocation, [0, 0, KINDS[piece.type]])
                block[0] += piece.size
                block[1] += committed
            address = piece.base + piece.size
    finally:
        kernel.CloseHandle(ctypes.c_void_p(process))
    return {**{kind: size // MB for kind, size in taken.items()}, 'free': free // MB, 'largest_hole': largest // MB,
            'blocks': [[f'{base:08X}', size // MB, used // MB, kind] for base, (size, used, kind) in
                       sorted(blocks.items(), key=lambda b: -b[1][0])[:12]]}


def processor_ms(pid):
    """What all threads of the game have used so far. A pause between two frames does not count, a busy driver does."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    process = ctypes.c_void_p(kernel.OpenProcess(0x1000, False, pid))
    times = [ctypes.c_uint64() for _ in range(4)]
    if not process.value or not kernel.GetProcessTimes(process, *map(ctypes.byref, times)):
        raise ctypes.WinError(ctypes.get_last_error())
    kernel.CloseHandle(process)
    return (times[2].value + times[3].value) / 10000


def video_memory():
    """All programs together: Windows does not tell nvidia-smi one program's share."""
    said = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True, check=True)
    return int(said.stdout.split()[0])


def say(*words):
    print('Fly', *words, flush=True)


def prepare(root):
    if not RENDERER:
        shutil.copyfile(LAYER, root / 'game/d3d9.dll')
        (root / 'checks').mkdir(exist_ok=True)
        os.environ.pop('FC_DIRECT3D', None)
    if CHOSEN:
        other = root / 'game/FCGraphics.dll'
        shutil.copyfile(CHOSEN, other)
        os.environ.update(FC_DIRECT3D=str(other), DXVK_LOG_PATH=str(root / 'checks'), DXVK_LOG_LEVEL='info')
    mods = stream_wire.prepare(root)
    if SMOOTH:
        if not (SMOOTH / 'NVSE/Plugins/OpenNVSmoothLand.dll').is_file():
            raise RuntimeError('Build Smooth Land first')
        mods['Smooth Land'] = SMOOTH
    if FAR:
        if not (FAR_LAND / PLUGINS[0]).is_file():
            raise RuntimeError('The far land pack is not installed')
        mods['Far land'] = FAR_LAND
    if RENDERER:
        # The simulated headset keeps showing the first picture that DLSS made. Our own controls module copies them another way.
        plugins = root / 'controls/NVSE/Plugins'
        plugins.mkdir(parents=True)
        shutil.copyfile(CONTROLS / 'build/SeatedControls.dll', plugins / 'SeatedControls.dll')
        mods['Private controls'] = root / 'controls'
    return mods


def report_worker(root):
    if RENDERER:
        stream_wire.report_worker(root)
        return
    for log in (root / 'checks').glob('*d3d9.log'):
        lines = log.read_text(errors='replace').splitlines()
        for line in lines:
            if any(word in line for word in ('DXVK:', 'Driver', 'NVIDIA', 'err:', 'warn:')):
                say('dxvk', line[:160])


def measure(pid, place):
    say('memory', json.dumps({'place': place, **address_space(pid), 'video': video_memory(), 'fps': wire.state().get('fps')}))


def loaded_modules(pid):
    game = redirects.Game(pid)
    game.close()
    said = [name for _, _, name in game.modules if any(word in name.lower() for word in ('smoothland', 'd3d9', 'fcgraphics', 'vulkan'))]
    log = wire.WIRE.parent / 'game/OpenNVSmoothLand.log'
    if SMOOTH and not log.is_file():
        raise RuntimeError('Smooth Land did not start')
    return said + (log.read_text().splitlines() if SMOOTH else [])


def intervals(pid, seconds=6):
    if wire.order('start timing', 'begin function {}\nSetFunctionValue 1\nend', 10) != 'timing':
        raise RuntimeError('Missing timing instrument')
    before = processor_ms(pid)
    time.sleep(seconds)
    used = processor_ms(pid) - before
    row = stream_wire.summary(stream_wire.intervals(wire.order('end timing', 'begin function {}\nSetFunctionValue 1\nend', 10)))
    return {**row, 'processor_ms_a_frame': round(used / row['frames'], 2)}


def noted(kind, flight):
    """A flight that also notes what its long frames were doing. Not a measured one."""
    stream_wire.INSTRUMENT = 'hitches'
    try:
        flight()
    finally:
        stream_wire.INSTRUMENT = 'timing'
    notes = wire.WIRE / 'hitches.txt'
    if CODE and notes.is_file():
        shutil.copyfile(notes, Path(CODE, f"hitches-{'ttwvr' if RENDERER else 'flat'}{'-smooth' if SMOOTH else ''}{kind}.txt"))


def fast_straight():
    if LOW:
        stream_wire.fly(1, 3000, *stream_wire.START, low=LOW)
    else:
        stream_wire.fly(1, 8000, *stream_wire.START)


def restored(profile, pid):
    """Save and load once, so TTWVR starts from a loaded game as a player does."""
    save = profile / 'saves/FlightStart.fos'
    if save.exists():
        raise RuntimeError('Expected a profile without this save')
    for _ in range(6):                          # it refuses while the land still settles
        time.sleep(5)
        say('save', wire.order('console', 'save ' + save.stem, 30))
        time.sleep(4)
        if save.is_file():
            break
    else:
        raise RuntimeError('No save in the private profile')
    say('load', wire.order('console', 'load ' + save.stem, 30))
    time.sleep(7)
    if not wire.up(60) or not wire.wait('loading', '0', 60) or int(wire.state()['process']) != pid:
        raise RuntimeError('The private save did not load')
    time.sleep(4)


def seen_from(x, y):
    from PIL import Image
    stream_wire.checked(f'player.AuxVarSetFlt "*FCFlyX" {x}', f'player.AuxVarSetFlt "*FCFlyY" {y}', 'player.AuxVarSetFlt "*FCFly" 3')
    time.sleep(4)
    picture = wire.WIRE.parent / 'checks/seen.png'
    if wire.eyes(picture) is not True:
        raise RuntimeError('No picture from the headset')
    return Image.open(picture.with_name('seen-left.png')).convert('L').resize((64, 64))


def check_view():
    """The headset has to show another place at the other end of the flight. Run it last: a captured picture ends the measuring."""
    from PIL import ImageChops, ImageStat
    x, y = stream_wire.START
    apart = ImageStat.Stat(ImageChops.difference(seen_from(x, y), seen_from(x, stream_wire.SOUTH))).mean[0]
    say('view apart', round(apart, 1))
    if apart < VIEW_APART:
        raise RuntimeError('The picture in the headset did not follow the flight. These numbers do not count.')


def fight(pid):
    """Six armed powder gangers fall beside the player and each loses a limb: what blood and gore cost."""
    wire.order('console', 'tcl', 5)
    wire.order('console', PLACES[0][1], 30)
    time.sleep(4)
    room.quiet()
    for limb in range(6):
        placed = room.do('let rBase := GetFormFromMod "FalloutNV.esm" "16BA6A"', f'let rWho := player.PlaceAtMe rBase 1 {200 + 40 * limb} {limb % 2}',
                         f'player.AuxVarSetRef "_FCGore" rWho {limb}', refs='ref rBase\nref rWho\n')
        if placed not in ('1', '1.0'):
            raise RuntimeError(f'Nobody came for the fight: {placed}')
    time.sleep(3)
    measure(pid, 'before the fight')
    for limb in range(6):
        room.do(f'let rWho := player.AuxVarGetRef "_FCGore" {limb}', f'rWho.KillActor player {limb} 1', refs='ref rWho\n')
    say('result', json.dumps({'path': 'the fight', **intervals(pid)}))
    say('fallen', [wire.script(f'(player.AuxVarGetRef "_FCGore" {limb}).GetDead') for limb in range(6)])
    measure(pid, 'after the fight')


def see_code(pid, moment='start'):
    """The run through Windows' graphics keeps the game's code, the run with TTWVR lists what changed."""
    if not RENDERER:
        redirects.keep(pid, CODE)
        return
    rows = redirects.compare(pid, CODE)
    Path(CODE, f'redirects-{moment}.json').write_text(json.dumps(rows))
    say('redirected', moment, json.dumps(redirects.report(rows)))


def run(profile):
    if RENDERER:
        stream_wire.settle(profile)
    room.enter('Goodsprings')
    pid = int(wire.state()['process'])
    say('graphics', 'TTWVR' if RENDERER else CHOSEN or 'Windows', loaded_modules(pid))
    if RENDERER:
        wire.order('console', JUMP, 30)
        restored(profile, pid)
    stream_wire.checked('SetInCharGen 0', 'ToggleFirstPerson 1', 'player.SetGhost 1', 'set GameHour to 13', 'DisablePlayerControls 1 1 1 1 1 1 1',
                        f'let rFly := CompileScript "{stream_wire.FLY}"', 'SetGameMainLoopCallback rFly 1 1 1', refs='ref rFly\n')
    stream_wire.checked(f'ForceWeather {CLEAR} 1')                     # the game would draw one, and two films would not compare
    if SPLIT:
        stream_wire.checked(f'SetNumericINISetting "fSplitDistanceMult:TerrainManager" {SPLIT}', 'SetFunctionValue 1')
        say('split', wire.script('GetNumericINISetting "fSplitDistanceMult:TerrainManager"'))
    measure(pid, 'start')
    if CODE:
        see_code(pid)
    for place, command in () if QUICK or RENDERER else PLACES:
        say('go', place, wire.order('console', command, 30))
        time.sleep(1)
        if not wire.wait('loading', '0', 60):
            raise RuntimeError('Never loaded ' + place)
        time.sleep(4)
        room.quiet()
        measure(pid, place)
        say('result', json.dumps({'path': 'standing in ' + place, **intervals(pid)}))
    room.do('ToggleFirstPerson 1')
    if not RENDERER:
        wire.order('console', JUMP, 30)
        time.sleep(4)
    wire.order('console', 'tcl', 5)
    for how, speed, origin in [(1, 8000, stream_wire.START)] * QUICK or FLIGHTS:
        before = processor_ms(pid)
        stream_wire.fly(how, speed, *origin)
        say('processor', how, speed, round((processor_ms(pid) - before) / 1000, 2), 'seconds with settling')
        measure(pid, f'after flight at {speed}')
    if FILM:
        with flight_film.film(Path(FILM), f"{'vr' if RENDERER else 'flat'}-{'after' if SMOOTH else 'before'}", stream_wire, eyes=RENDERER):
            noted('-film', fast_straight)
        say('still our weather', wire.script(f'GetIsCurrentWeather {CLEAR}'))
        if RENDERER:
            check_view()
        say('complete')
        return
    noted('', fast_straight)
    if QUICK:
        if RENDERER:
            check_view()
        say('complete')
        return
    fight(pid)
    if CODE and RENDERER:
        see_code(pid, 'after the fight')
    say('complete')
