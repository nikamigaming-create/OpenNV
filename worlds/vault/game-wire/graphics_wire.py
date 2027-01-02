"""The same trip through flat TTW on Windows' own Direct3D 9 or on another one, and what each of them costs.

FC_TRAVERSAL_XR=1 takes the same trip in TTWVR and the simulated headset, seen from outside only, through the settings of stream_wire.
FC_GRAPHICS names a 32-bit d3d9.dll for the disposable game (DXVK, for example). Without it the game draws through Windows. Both runs use the
same display layer unless FC_GRAPHICS_DIRECT=1 selects ordinary D3D9 without the 9Ex capture wrapper.
FC_CODE_SEEN names a folder for the game's code of the plain run, to compare with TTWVR's. FC_SMOOTH=1 adds our
Smooth Land. FC_FAR=1 adds the player's own TTWVR far land pack, and FC_GRID=7 loads more
land in full detail. FC_SPLIT=3 draws far land finer from twice the usual 1.5. FC_LOW=600 follows the ground at that height, at 154 km/h. FC_QUICK=5 flies the fast straight five times and nothing else, for a comparison of two such runs. FC_FILM names a folder
for a film of one more such flight. It measures the game's address space, video memory and main-loop intervals, not GPU presentation.
"""
import configparser
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import flight_film
import flight_trace
import heap_route
import redirects
import room
import storage_trace
import gpu_trace
import stream_wire
import wire

FAR = os.environ.get('FC_FAR') == '1'
TTW_ONLY = os.environ.get('FC_TTW_ONLY') == '1'
FAR_LAND = Path('D:/TTWVR/Filthy Flashlight/mods/TTWVR LOD Medium')      # the player's own copy, only read
PLUGINS, EXTRA_MODS = (('TTWVR LOD.esp',) if FAR else ()), ()
DISPLAY = (3840, 2160) if os.environ.get('FC_UHD') == '1' else (1920, 1080)
LOW = int(os.environ.get('FC_LOW', '0'))
SPLIT = os.environ.get('FC_SPLIT', '')
CLEAR = '(GetFormFromMod "FalloutNV.esm" "176574")'
GRID = int(os.environ.get('FC_GRID', '5'))      # squares of land in full detail along each side, with the player in the middle
WISHES = (*stream_wire.WISHES, ('iPresentInterval', 0), ('uGridsToLoad', GRID), ('uExterior Cell Buffer', (GRID + 1) ** 2))
WIRE_MOD = stream_wire.WIRE_MOD
PRIVATE_CONTROLS = os.environ.get('FC_TURN_TEST') == '1'
DOORS = os.environ.get('FC_DOOR_TEST') == '1'
TITLE = os.environ.get('FC_PLAYER_OPENING') == '1'
UHD_REEL = os.environ.get('FC_UHD_REEL') == '1'
LIGHT_FILMS = os.environ.get('FC_LIGHT_FILMS') == '1'
NATIVE_SOUND = TITLE or LIGHT_FILMS and not stream_wire.RENDERER    # the headset run has the game's own sound anyway
TURNS = PRIVATE_CONTROLS and not TITLE and not os.environ.get('FC_ROUND_TRIP')
if PRIVATE_CONTROLS:
    driver = 'reel' if UHD_REEL else 'doors' if DOORS else 'turns'
    WIRE_MOD = stream_wire.WIRE_MOD = Path(__file__).resolve().parent / 'obj' / driver
HERE = Path(__file__).resolve()
REPO = HERE.parents[3] if HERE.parents[1].name == 'vault' else HERE.parents[2]
LAYER = REPO / 'local/flat-capture/build/d3d9.dll'
CHOSEN = os.environ.get('FC_GRAPHICS')
DIRECT = os.environ.get('FC_GRAPHICS_DIRECT') == '1'
TOTALS = os.environ.get('FC_ROUTE_TOTALS') == '1'
START_SECONDS = 180
CODE = os.environ.get('FC_CODE_SEEN')
SMOOTH = REPO / 'worlds/vault/smooth-land/mod' if os.environ.get('FC_SMOOTH') == '1' else None
if SMOOTH and os.environ.get('FC_SMOOTH_MOD'):
    SMOOTH = Path(os.environ['FC_SMOOTH_MOD']).resolve(strict=True)
QUICK = int(os.environ.get('FC_QUICK', '0'))
FILM = os.environ.get('FC_FILM')
TIMED_FILM = bool(FILM) and stream_wire.WALL_CLOCK and TOTALS
SYSTEM_PAIR = os.environ.get('FC_SYSTEM_PAIR') == '1'
FILM_INPUTS = {}
if UHD_REEL and (not TIMED_FILM or not TURNS or stream_wire.RENDERER or DISPLAY != (3840, 2160)
                 or not os.environ.get('FC_HEADSET_PARTS') or not os.environ.get('FC_PLAYER_LOOK')):
    raise ValueError('UHD footage requires a private flat playtest with timing')
if FILM and not UHD_REEL:
    DISPLAY = (1280, 720)                       # the camera copies every picture, and at full size that alone cost more than the game
PLACES = (('Goodsprings', 'cow WastelandNV -18 0'), ('Primm', 'cow WastelandNV -17 -16'), ('Novac', 'cow WastelandNV 8 -11'),
          ('Boulder City', 'cow WastelandNV 17 -1'), ('Outer Vegas', 'cow WastelandNV 3 8'), ('North Vegas', 'cow WastelandNV 0 14'))
JUMP = 'cow WastelandNV -5 15'
FLIGHTS = ((2, 2000, stream_wire.LOOP), (1, 4000, stream_wire.START), (1, 8000, stream_wire.START))
MB = 1 << 20
VIEW_APART = 6                                 # of 255, on average, between the two ends of the straight. A still picture gives under one
KINDS = {0x20000: 'private', 0x40000: 'mapped', 0x1000000: 'image'}
RENDERER = stream_wire.RENDERER
BUNDLE = os.environ.get('FC_GRAPHICS_MOD')
if BUNDLE:
    if DIRECT or CHOSEN or (FILM and not TIMED_FILM):
        raise ValueError('Use the combined mod by itself')
    sys.path.insert(0, str(HERE.parents[1] / 'flat-dxvk'))
    import OpenNVGraphics
    SMOOTH = Path(BUNDLE).resolve(strict=True)
    if not RENDERER:
        DIRECT = True
        CHOSEN = str(SMOOTH / OpenNVGraphics.FLAT)
CONTROLS = next((up / 'ttwvr-seated-controls' for up in Path(__file__).resolve().parents if (up / 'ttwvr-seated-controls').is_dir()), None)
if DIRECT and FILM and not (TIMED_FILM and CHOSEN):
    raise RuntimeError('Direct film requires the private elapsed-time comparison')
SYSTEM_CONTROL = SYSTEM_PAIR and not CHOSEN
if PRIVATE_CONTROLS and (RENDERER or os.environ.get('FC_PRIVATE_KEYS') != 'activate' or LOW
                         or (TURNS and (QUICK != 1 or not stream_wire.WALL_CLOCK))
                         or (not TURNS and not TITLE and os.environ.get('FC_SWITCH_WALK') != '1')):
    raise ValueError('The private turn test requires its own disposable flat run')
if PRIVATE_CONTROLS:
    WISHES = (*WISHES, ('bBackground Mouse', 1), ('bBackground Keyboard', 1), ('bUseJoystick', 0))
if SYSTEM_PAIR and (RENDERER or not TOTALS or not stream_wire.WALL_CLOCK or
                    (SYSTEM_CONTROL and (SMOOTH or DIRECT or any(k in os.environ for k in
                      ('FC_UNPACED', 'FC_DIRECT3D', 'DXVK_CONFIG', 'FC_PROJECTION_POOLS')))) or
                    (not SYSTEM_CONTROL and (not BUNDLE or not DIRECT or
                      os.environ.get('DXVK_CONFIG') != 'd3d9.maxFrameRate = 60'))):
    raise RuntimeError('Unexpected Windows control or modified launch')
if TIMED_FILM and (RENDERER or (not SYSTEM_CONTROL and (not DIRECT or not CHOSEN)) or QUICK != 1 or
                   os.environ.get('FC_FINISH_ROUTE') != '1' or os.environ.get('FC_FLIGHT_TRACE') == '1'):
    raise RuntimeError('Record exactly one complete flat flight without tracing')
if RENDERER:
    if CHOSEN or DIRECT:
        raise RuntimeError('TTWVR brings its own graphics layer')
    DISPLAY, WISHES = stream_wire.DISPLAY, stream_wire.WISHES
    launch_environment = stream_wire.launch_environment
if LIGHT_FILMS:                                                    # quiet, but there to be recorded
    WISHES = (*(wish for wish in WISHES if wish[0] != 'fDefaultMasterVolume'), ('fDefaultMasterVolume', .12))

# Optional controls affect only a disposable INI. Verify what the engine
# actually accepted instead of inferring it from the edited file.
LOADING = {}
for variable, key in (('FC_CELL_BUFFER', 'uExterior Cell Buffer:General'),
                      ('FC_BACKGROUND_IO', 'bUseBackgroundFileLoader:BackgroundLoad'),
                      ('FC_DROP_PLACES', 'bPreemptivelyUnloadCells:General')):
    if variable in os.environ:
        value = int(os.environ[variable])
        if value < 0 or (variable != 'FC_CELL_BUFFER' and value > 1):
            raise ValueError(variable)
        LOADING[key] = value
        WISHES = (*WISHES, (key.split(':')[0], value))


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
    piece = Region()
    try:
        while address < 0xFFFF0000 and kernel.VirtualQueryEx(process, address, ctypes.byref(piece), ctypes.sizeof(piece)):
            if piece.state == 0x10000:
                free += piece.size
                largest = max(largest, piece.size)
            else:
                committed = piece.size if piece.state == 0x1000 else 0
                taken[KINDS[piece.type] if committed else 'reserved'] += piece.size
            address = piece.base + piece.size
    finally:
        kernel.CloseHandle(ctypes.c_void_p(process))
    return {**{kind: size // MB for kind, size in taken.items()}, 'free': free // MB, 'largest_hole': largest // MB}


def processor_ms(pid):
    """What all threads of the game have used so far. A pause between two frames does not count, a busy driver does."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    process = ctypes.c_void_p(kernel.OpenProcess(0x1000, False, pid))
    times = [ctypes.c_uint64() for _ in range(4)]
    if not process.value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not kernel.GetProcessTimes(process, *map(ctypes.byref, times)):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(process)
    return (times[2].value + times[3].value) / 10000


def video_memory():
    """All programs together: Windows does not tell nvidia-smi one program's share."""
    said = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True, check=True)
    return int(said.stdout.split()[0])


def say(*words):
    print('Fly', *words, flush=True)


def prepare(root):
    os.environ.pop('FC_DIRECT3D', None)
    if not RENDERER and not DIRECT:
        shutil.copyfile(LAYER, root / 'game/d3d9.dll')
    if CHOSEN and not BUNDLE:
        (root / 'checks').mkdir(exist_ok=True)
        other = root / 'game' / ('d3d9.dll' if DIRECT else 'FCGraphics.dll')
        shutil.copyfile(CHOSEN, other)
        if not DIRECT:
            os.environ['FC_DIRECT3D'] = str(other)
            say('pools', os.environ.get('FC_PROJECTION_POOLS') or 'managed')
        os.environ.update(DXVK_LOG_PATH=str(root / 'checks'), DXVK_LOG_LEVEL='info',
                          DXVK_SHADER_CACHE_PATH=str(root / 'checks'))
        say('graphics sha256', hashlib.sha256(other.read_bytes()).hexdigest())
    mods = stream_wire.prepare(root)
    if SMOOTH:
        if not (SMOOTH / 'NVSE/Plugins/OpenNVSmoothLand.dll').is_file():
            raise RuntimeError('Build Smooth Land first')
        mods['Smooth Land'] = SMOOTH
    if FAR:
        if not (FAR_LAND / PLUGINS[0]).is_file():
            raise RuntimeError('The far land pack is not installed')
        mods['Far land'] = FAR_LAND
    if RENDERER and not os.environ.get('FC_PLAYER_LOADOUT'):
        # The simulated headset keeps showing the first picture that DLSS made. Our own controls module copies them another way.
        plugins = root / 'controls/NVSE/Plugins'
        plugins.mkdir(parents=True)
        shutil.copyfile(CONTROLS / 'build/SeatedControls.dll', plugins / 'SeatedControls.dll')
        mods['Private controls'] = root / 'controls'
    return mods


def select_graphics(profile, resources):
    """Exercise the same selector a launch from MO2 uses on this disposable mod list."""
    if not BUNDLE:
        return
    organizer = profile.parents[1]
    game = organizer.parent / 'game'
    rows = (profile / 'modlist.txt').read_text(encoding='utf-8-sig').splitlines()
    mods = [organizer / 'overwrite', *(organizer / 'mods' / row[1:] for row in rows if row.startswith('+'))]

    def resolve(name):
        return next((mod / name for mod in mods if (mod / name).is_file()), None)

    launch = OpenNVGraphics.Launch()
    resources.callback(launch.finish)
    rays = os.environ.get('FC_RAY_CHECK') == '1'
    lighting = Path(CHOSEN).parent if rays and CHOSEN and not RENDERER else None
    if rays and lighting is None:
        raise RuntimeError('The lighting worker requires the direct flat renderer')
    mode = launch.begin(game, resolve, lighting)
    say('selected', mode)
    if mode != ('TTWVR' if RENDERER else 'flat'):
        raise RuntimeError('Unexpected renderer from enabled mods')
    if mode == 'flat':
        checks = game.parent / 'checks'
        os.environ.update(DXVK_LOG_PATH=str(checks), DXVK_LOG_LEVEL='info', DXVK_SHADER_CACHE_PATH=str(checks))
        say('graphics sha256', OpenNVGraphics.digest(game / 'd3d9.dll'))
        if rays:
            say('worker sha256', OpenNVGraphics.digest(game / 'OpenNVRay.exe'))


def comparison_inputs(profile):
    """Hash only reproducible inputs, before any game can rewrite its disposable INIs."""
    files = {}
    for name in ('loadorder.txt', 'plugins.txt', 'Fallout.ini', 'FalloutPrefs.ini', 'FalloutCustom.ini', 'settings.ini'):
        path = profile / name
        if path.is_file():
            files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        elif name in ('loadorder.txt', 'plugins.txt', 'Fallout.ini'):
            raise RuntimeError(f'Missing comparison input {name}')
    mods = (profile / 'modlist.txt').read_text(encoding='utf-8-sig').splitlines()
    if mods.count('+Smooth Land') != int(bool(SMOOTH)):
        raise RuntimeError('Unexpected terrain plugin in comparison profile')
    files['mods'] = [row for row in mods if row != '+Smooth Land']
    files['controller'] = hashlib.sha256((WIRE_MOD / 'NVSE/Plugins/OpenNVWire.dll').read_bytes()).hexdigest()
    if os.environ.get('FC_HEADSET_PARTS'):
        import headset_parts
        files['companion'] = headset_parts.digest(profile.parents[1] / 'mods' / headset_parts.FOLDER)
    files['motion'] = hashlib.sha256(stream_wire.wall_script().encode('ascii')).hexdigest()
    files['route'] = [stream_wire.START, stream_wire.HIGH, stream_wire.SOUTH, LOW, DISPLAY, CLEAR, RENDERER, FAR]
    if TURNS:
        import turn_walk
        files['motion'] = turn_walk.signature()
        files['route'] = ['turns', turn_walk.destination(PLACES[0][1]), DISPLAY, CLEAR, FAR]
        if os.environ.get('FC_CORNER_TEST') == '1':
            import corner_walk
            sites = json.loads(os.environ['FC_CORNER_SITES'])
            files['route'] = ['corners', sites, DISPLAY, CLEAR, FAR]
            files['motion'] = corner_walk.signature(sites)
        if DOORS:
            import door_walk
            files['route'] = ['doors', os.environ['FC_DOOR_WORLD'], os.environ['FC_DOOR_RANGE'],
                              os.environ.get('FC_DOOR_ONE_WAY', ''), DISPLAY, CLEAR, FAR]
            files['motion'] = door_walk.signature()
    config = os.environ.get('DXVK_CONFIG', '')
    files['limit'] = 60 if SYSTEM_PAIR else [x.strip() for x in config.split(';') if 'maxFrameRate' in x]
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode('utf-8')).hexdigest()


def before_launch(profile):
    global DOOR_PLAN
    if DOORS:
        import door_walk
        DOOR_PLAN = door_walk.prepare(profile)
    if TTW_ONLY:
        import flat_game
        for name in ('plugins.txt', 'loadorder.txt'):
            if (profile / name).read_text(encoding='utf-8-sig').splitlines() != list(flat_game.MASTERS['ttw']):
                raise RuntimeError('Expected only the TTW masters')
        active = (profile / 'modlist.txt').read_text(encoding='utf-8-sig').splitlines()
        if set(active) - {'+Test', '+Wire', '+Stream', '+Smooth Land'} != {'+' + mod for mod in flat_game.TTW}:
            raise RuntimeError('Unexpected mod in TTW profile')
        say('TTW files', active)
    if TOTALS and stream_wire.WALL_CLOCK:
        key = comparison_inputs(profile)
        say('inputs', key)
        if TIMED_FILM:
            renderer = Path(os.environ['SystemRoot']) / 'SysWOW64/d3d9.dll' if SYSTEM_CONTROL else Path(CHOSEN)
            FILM_INPUTS.update(inputs=key, smooth=bool(SMOOTH), low=LOW, size=DISPLAY, base=TTW_ONLY,
                               renderer=hashlib.sha256(renderer.read_bytes()).hexdigest(),
                               control='windows' if SYSTEM_PAIR else 'dxvk',
                               metres=(stream_wire.START[1] - stream_wire.SOUTH) * stream_wire.METRES,
                               kmh=(3000 if LOW else 8000) * stream_wire.METRES * 3.6)
            if UHD_REEL:
                FILM_INPUTS.update(look=os.environ['FC_PLAYER_LOOK'], rays=os.environ.get('FC_RAY_CHECK') == '1')
            if TURNS:
                import turn_walk
                for key in ('metres', 'kmh', 'low'):
                    FILM_INPUTS.pop(key)
                if DOORS:
                    import door_walk
                    FILM_INPUTS.update(course=door_walk.signature())
                elif os.environ.get('FC_CORNER_TEST') == '1':
                    import corner_walk
                    FILM_INPUTS.update(course=corner_walk.signature(json.loads(os.environ['FC_CORNER_SITES'])))
                else:
                    FILM_INPUTS.update(course=turn_walk.signature())
        if SMOOTH:
            say('settings', hashlib.sha256((SMOOTH / 'NVSE/Plugins/OpenNVSmoothLand.ini').read_bytes()).hexdigest())
    if os.environ.get('FC_ROUND_TRIP'):
        if not BUNDLE:
            raise RuntimeError('The renderer switch requires the combined mod')
        import switch_save
        switch_save.prepare(profile, SMOOTH)


def report_worker(root):
    # Temporary private directories go away when the worker exits. Keep just
    # module names and exception kinds, never register values or addresses.
    faults = wire.WIRE / 'faults.txt'
    if faults.is_file() and not wire.alive():
        for line in faults.read_text(errors='replace').splitlines()[-8:]:
            parts = line.split(', ', 2)
            if len(parts) >= 2 and ' + ' in parts[1]:
                say('exception', parts[0].split()[0], Path(parts[1].rsplit(' + ', 1)[0]).name)
    if os.environ.get('FC_FLIGHT_TRACE') == '1':
        owner = wire.state().get('process')
        for sink in ('land', 'dxvk'):
            path = wire.WIRE / (sink + '.events')
            if path.exists() and owner:
                spans = flight_trace.read(path, int(owner), 0., float('inf'))
                slowest = sorted(spans, key=lambda e: e.end - e.begin, reverse=True)[:6]
                say('whole session', sink, [(e.label, round((e.end - e.begin) * 1000, 2), e.detail) for e in slowest])
    if RENDERER:
        stream_wire.report_worker(root)
        return
    for log in (root / 'checks').glob('*d3d9.log'):
        lines = log.read_text(errors='replace').splitlines()
        for line in lines:
            if any(word in line for word in ('DXVK:', 'Build:', 'Driver', 'NVIDIA', 'err:', 'warn:', 'd3d9.', 'dxvk.', 'Buffer size', 'OpenNV')):
                say('dxvk', line[:420] if 'd3d9.rays' in line else line[:160])


def check_lighting():
    if os.environ.get('FC_RAY_CHECK') != '1':
        return
    files = list((wire.WIRE.parent / 'checks').glob('*d3d9.log'))
    if len(files) != 1:
        raise RuntimeError('Missing renderer log')
    text = files[0].read_text(errors='replace')
    if (f'd3d9.rays ready {DISPLAY[0]}x{DISPLAY[1]}' not in text or 'd3d9.rays disabled' in text
            or 'err:' in text or 'GPU timestamp missing' in text or text.count('d3d9.rays gpu_ms ') < 3):
        raise RuntimeError('The experimental ray pass or its GPU timestamps are missing')
    say('ray samples', text.count('d3d9.rays gpu_ms '))


def measure(pid, place):
    say('memory', json.dumps({'place': place, **address_space(pid), 'video': video_memory(), 'fps': wire.state().get('fps')}))


def observe_launch(resources):
    from observe_modules import Witness
    global observer
    observer = Witness()
    resources.callback(observer.close)


def verified_modules(modules, game, *, renderer, chosen, direct, smooth):
    names = {m['name'].casefold() for m in modules}
    if not {'falloutnv.exe', 'nvse_1_4.dll', 'usvfs_x86.dll'} <= names:
        raise RuntimeError('Incomplete private game')
    if ('opennvsmoothland.dll' in names) != smooth or ('ttwvr.dll' in names) != renderer:
        raise RuntimeError('Unexpected Gamebryo plugin set')
    local_d3d = any(m.get('path') and Path(m['path']) == game / 'd3d9.dll' for m in modules)
    if renderer and (chosen or direct or local_d3d or 'fcgraphics.dll' in names or 'opennvflat.dll' in names):
        raise RuntimeError('Flat layer in stereo process')
    if renderer and not {'ttwvr_dxvk_d3d9.dll', 'vulkan-1.dll'} <= names:
        raise RuntimeError('Missing TTWVR graphics module')
    if not renderer and any('ttwvr' in name and 'd3d9' in name for name in names):
        raise RuntimeError('Stereo layer in flat process')
    if direct and not chosen and not renderer:
        system = Path(os.environ['SystemRoot'])
        expected = {system / sub / 'd3d9.dll' for sub in ('SysWOW64', 'System32')}
        if local_d3d or not any(m.get('path') and Path(m['path']) in expected for m in modules):
            raise RuntimeError('The baseline did not load Windows Direct3D 9')
    if chosen:
        expected = game / ('d3d9.dll' if direct else 'FCGraphics.dll')
        if not any(m.get('path') and Path(m['path']) == expected for m in modules):
            raise RuntimeError(f'Expected graphics module did not load: {expected.name}')
        if 'vulkan-1.dll' not in names:
            raise RuntimeError('Missing Vulkan loader')
    return sorted(name for name in names if any(s in name for s in ('smoothland', 'd3d9', 'fcgraphics', 'opennvflat', 'vulkan', 'ttwvr')))


def windows_control(modules, game, projection, pid):
    names = {m['name'].casefold() for m in modules}
    if any('dxvk' in n for n in names) or names & {'fcgraphics.dll', 'vulkan-1.dll', 'ttwvr.dll', 'opennvsmoothland.dll'}:
        raise RuntimeError('Additional graphics or terrain components in the Windows control')
    system = Path(os.environ['SystemRoot'])
    native = {system / sub / 'd3d9.dll' for sub in ('SysWOW64', 'System32')}
    paths = {Path(m['path']) for m in modules if m['name'].casefold() == 'd3d9.dll' and m.get('path')}
    local = game / 'd3d9.dll'
    created = f'{pid} D3D9Ex windowed 00000000' in projection.splitlines()
    if local not in paths or len(paths) != 2 or not paths & native or not created:
        raise RuntimeError(f'Missing Windows D3D9Ex device or private display. '
                           f'Native {bool(paths & native)}, private {local in paths}, {len(paths)} modules, {created=}')


def loaded_modules(pid):
    session = observer.tool('process_attach', pid=pid, mode='observe')
    try:
        if session['mode'] != 'observe':
            raise RuntimeError('Expected a read-only Win32 observer')
        modules = observer.tool('process_modules', session_id=session['session_id'])
        if os.environ.get('FC_HEADSET_PARTS'):
            import headset_parts
            parts = wire.WIRE.parent / 'organizer/mods' / headset_parts.FOLDER
            say('companion active', headset_parts.verify_private(
                parts, modules, wire.WIRE.parent / 'game', observer, session))
        if SMOOTH and os.environ.get('FC_FLIGHT_TRACE') == '1':
            targets = heap_route.inspect(observer, session, modules, wire.WIRE.parent / 'game')
            say('heap jumps', targets)
            if any('unresolved jump' in names or ('ttwvr.dll' in names) != RENDERER for names in targets.values()):
                raise RuntimeError('The expected allocator routing could not be verified')
    finally:
        observer.tool('process_detach', session_id=session['session_id'])
    said = verified_modules(modules, wire.WIRE.parent / 'game', renderer=RENDERER, chosen=CHOSEN,
                            direct=DIRECT, smooth=bool(SMOOTH))
    if SYSTEM_CONTROL:
        game = wire.WIRE.parent / 'game'
        windows_control(modules, game, (wire.WIRE.parent / 'checks/projection.log').read_text(), pid)
        if (game / 'd3d9.dll').read_bytes() != LAYER.read_bytes():
            raise RuntimeError('Unexpected private display DLL')
        native = Path(os.environ['SystemRoot']) / 'SysWOW64/d3d9.dll'
        say('system 9Ex', hashlib.sha256(native.read_bytes()).hexdigest(),
            'projector', hashlib.sha256(LAYER.read_bytes()).hexdigest())
    log = wire.WIRE.parent / 'game/OpenNVSmoothLand.log'
    if SMOOTH and not log.is_file():
        raise RuntimeError('Smooth Land did not start')
    if SMOOTH:
        say('shared', hashlib.sha256((SMOOTH / 'NVSE/Plugins/OpenNVSmoothLand.dll').read_bytes()).hexdigest())
        if 'land table on FormHeap: ready' not in log.read_text():
            raise RuntimeError('Missing FormHeap initialization')
    return said + (log.read_text().splitlines() if SMOOTH else [])


def check_index(settings, notes, *, skipped=False, audit=False):
    options = configparser.ConfigParser(interpolation=None)
    options.read_string(settings)
    expected = options.getboolean('Smooth Land', 'bIndexCells', fallback=False) and not skipped
    entries = [n for n in notes if n.startswith('cell index: ')]
    if not expected:
        if entries or audit:
            raise RuntimeError('Unexpected cell index state')
        return
    if len(entries) != 1 or not entries[0].startswith('cell index: checked tables '):
        raise RuntimeError('No checked master cell tables')
    parts = entries[0].split()
    for key in ('tables', 'cells', 'bytes'):
        if int(parts[parts.index(key) + 1]) <= 0:
            raise RuntimeError('Empty master cell index')
    if int(parts[parts.index('unpublished') + 1]) or (audit and ' audit written ' not in entries[0]):
        raise RuntimeError('Incomplete cell publication or audit')


def check_shared(*, traversal=True):
    check_lighting()
    if not SMOOTH:
        return
    notes = (wire.WIRE.parent / 'game/OpenNVSmoothLand.log').read_text().splitlines()
    if BUNDLE or os.environ.get('FC_CELL_AUDIT') == '1':
        check_index((SMOOTH / 'NVSE/Plugins/OpenNVSmoothLand.ini').read_text(encoding='utf-8-sig'), notes,
                    skipped=os.environ.get('FC_SKIP_CELL_INDEX') == '1', audit=os.environ.get('FC_CELL_AUDIT') == '1')
    if not all(f'{feature}: on' in notes for feature in
               ('short naps', 'ready textures', 'exact clock', 'loading pictures', 'far blocks in turn', 'no blinking land')):
        raise RuntimeError('A Smooth Land hook is inactive')
    settings = configparser.ConfigParser(interpolation=None)
    settings.read_string((SMOOTH / 'NVSE/Plugins/OpenNVSmoothLand.ini').read_text(encoding='utf-8-sig'))
    pages = ('off in the settings' if not settings.getboolean('Smooth Land', 'bFastPages', fallback=False)
             else 'off, TTWVR keeps its own memory' if RENDERER else 'on')
    if f'fast pages: {pages}' not in notes:
        raise RuntimeError(f'The search for free pages should be {pages}')
    for line in notes:
        if line.startswith('fast pages'):
            say(line)
    status = [line.split(': ')[-1] for line in notes if line.startswith('land table on FormHeap:')]
    say('heap lifetime', status)
    expected = {'tracking'} if traversal else {'ready', 'tracking'}
    if not status or status[-1] not in expected or not set(status) <= {'cleared', 'ready', 'tracking'}:
        raise RuntimeError('Unverified land swap lifetime')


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
    if os.environ.get('FC_HITCHES') == '1':
        # Keep raw addresses in the disposable run. Report time grouped by
        # image, including helper threads observed during the main wait.
        from collections import Counter
        import hitch_report
        rows = notes.read_text()
        frames = hitch_report.frames(rows)
        image = lambda entry: entry.rpartition('+')[0].lower() or 'unknown'
        inside = Counter()
        callers = Counter()
        for ms, stacks in frames:
            for stack in stacks:
                inside[image(stack[0])] += ms / len(stacks)
                for module in set(map(image, stack)):
                    callers[module] += ms / len(stacks)
        others = Counter(image(stack[0]) for group in hitch_report.others(rows).values()
                         for stack in group if stack)
        say('sampled', len(frames), 'long frames', sum(len(s) for ms, s in frames), 'main samples',
            'innermost ms', [(k, round(v, 1)) for k, v in inside.most_common(8)],
            'inclusive ms', [(k, round(v, 1)) for k, v in callers.most_common(8)],
            'worker samples', others.most_common(10))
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
    stream_wire.checked('SetInCharGen 0')
    for _ in range(6):                          # it refuses while the land still settles
        time.sleep(5)
        if wire.state().get('any_menu') == '1':
            room.quiet()
        if wire.state().get('any_menu') != '0':
            raise RuntimeError('A menu is blocking the diagnostic save')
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
    say('profile', hashlib.sha256((profile / 'loadorder.txt').read_bytes()).hexdigest())
    if RENDERER:
        stream_wire.settle(profile)
    opening = os.environ.get('FC_PLAYER_OPENING') == '1'
    if opening:
        import player_start
        shown = player_start.menu(profile)
    else:
        room.enter('Goodsprings')
    pid = int(wire.state()['process'])
    if os.environ.get('FC_UHD') == '1':
        actual = wire.order('resolution', '')
        say('backbuffer', actual)
        if actual != f'{DISPLAY[0]} {DISPLAY[1]}':
            raise RuntimeError('The game did not render at the requested resolution')
    if TTW_ONLY:
        import flat_game
        count = wire.script('GetNumLoadedMods')
        if (not count.isdigit() or int(count) != len(flat_game.MASTERS['ttw']) or
                any(wire.script(f'IsModLoaded "{name}"') != '1' for name in flat_game.MASTERS['ttw'])):
            raise RuntimeError(f'Expected only TTW masters in the running game, got {count} files')
        say('active files', count, 'TTW masters verified')
    say('graphics', 'TTWVR' if RENDERER else CHOSEN or 'Windows', 'direct' if DIRECT else 'wrapped' if not RENDERER else 'stereo', loaded_modules(pid))
    if opening:
        player_start.start(profile, pid, shown)
        check_shared(traversal=False)
        say('complete')
        return
    if os.environ.get('FC_ROUND_TRIP'):
        import switch_save
        switch_save.run(profile, pid, JUMP)
        check_shared(traversal=False)
        say('complete')
        return
    if os.environ.get('FC_LIGHT_STEPS'):
        import grass_calm
        import land_look
        import light_steps
        {'grass': grass_calm, 'lands': land_look}.get(os.environ['FC_LIGHT_STEPS'], light_steps).run(Path(os.environ['FC_LIGHT_VIEWS']).resolve(strict=True), pid, sys.modules[__name__])
        return
    if os.environ.get('FC_LIGHT_VIEWS'):
        import light_views
        light_views.run(pid, sys.modules[__name__])
        return
    if TURNS:
        if DOORS:
            import door_walk
            door_walk.run(profile, pid, sys.modules[__name__])
            return
        if os.environ.get('FC_CORNER_TEST') == '1':
            import corner_walk
            corner_walk.run(profile, pid, sys.modules[__name__])
            return
        import turn_walk
        turn_walk.run(profile, pid, sys.modules[__name__])
        return
    reload = RENDERER or os.environ.get('FC_RESTORE') == '1'
    if reload:
        if stream_wire.WALL_CLOCK:
            # Preserve the same diagnostic immunity while the origin area
            # settles and the disposable starting save is made and restored.
            stream_wire.checked('player.SetGhost 1')
        if 'done:' not in (reply := wire.order('console', JUMP, 60)):
            raise RuntimeError(f'Could not reach the save area: {reply}')
        restored(profile, pid)
    setup = ('SetInCharGen 0', 'ToggleFirstPerson 1', 'player.SetGhost 1', 'DisablePlayerControls 1 1 1 1 1 1 1')
    if stream_wire.WALL_CLOCK:
        stream_wire.checked(*setup)
        if wire.order('flight clock', stream_wire.wall_script(), 10) != 'flight clock ready':
            raise RuntimeError('Could not install the elapsed-time flight script')
    else:
        stream_wire.checked(*setup, f'let rFly := CompileScript "{stream_wire.FLY}"',
                            'SetGameMainLoopCallback rFly 1 1 1', refs='ref rFly\n')
    stream_wire.clock_to(13)
    stream_wire.checked(f'ForceWeather {CLEAR} 1')                     # the game would draw one, and two films would not compare
    if SPLIT:
        stream_wire.checked(f'SetNumericINISetting "fSplitDistanceMult:TerrainManager" {SPLIT}', 'SetFunctionValue 1')
        say('split', wire.script('GetNumericINISetting "fSplitDistanceMult:TerrainManager"'))
    for key, expected in LOADING.items():
        actual = wire.script(f'GetNumericINISetting "{key}"')
        say('setting', key, actual)
        if float(actual) != expected:
            raise RuntimeError(f'Unexpected loading setting {key}={actual}')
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
    if not reload:
        if 'done:' not in (reply := wire.order('console', JUMP, 60)):
            raise RuntimeError(f'Could not reach the start area: {reply}')
        time.sleep(4)
    if 'done:' not in (reply := wire.order('console', 'tcl', 45)):
        raise RuntimeError(f'Could not enable flight: {reply}')
    if TIMED_FILM:
        name = 'flat-after' if SMOOTH else 'flat-before'
        with flight_film.film(Path(FILM), name, stream_wire, eyes=False, timed=FILM_INPUTS):
            values = stream_wire.fly(1, 3000 if LOW else 8000, *stream_wire.START, low=LOW, finish_route=True)
        if float(wire.script(f'GetIsCurrentWeather {CLEAR}')) != 1:
            raise RuntimeError('Comparison weather changed')
        flight_trace.report(wire.WIRE, pid, values, land=False, dxvk=False)
        check_shared()
        say('complete')
        return
    for how, speed, origin in [(1, 3000 if LOW else 8000, stream_wire.START)] * QUICK or FLIGHTS:
        before = processor_ms(pid)
        with (storage_trace.collect(os.environ.get('FC_HOST_STORAGE') == '1') as host,
              gpu_trace.collect(pid, os.environ.get('FC_GPU_ENGINE') == '1') as gpu):
            values = stream_wire.fly(how, speed, *origin, low=LOW if QUICK else 0,
                                     finish_route=how == 1 and os.environ.get('FC_FINISH_ROUTE') == '1')
        if TOTALS or os.environ.get('FC_FLIGHT_TRACE') == '1':
            result = flight_trace.report(wire.WIRE, pid, values, land=bool(SMOOTH) and not TOTALS,
                                         dxvk=bool(CHOSEN) and not TOTALS, host=host, gpu=gpu)
            say('trace', json.dumps(result, separators=(',', ':')))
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
    if CODE or os.environ.get('FC_HITCHES') == '1':
        noted('', fast_straight)
    if QUICK:
        if RENDERER:
            check_view()
        check_shared()
        say('complete')
        return
    fight(pid)
    if CODE and RENDERER:
        see_code(pid, 'after the fight')
    say('complete')
