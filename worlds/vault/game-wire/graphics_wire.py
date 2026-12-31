"""The same trip through plain New Vegas on Windows' own Direct3D 9 or on another one, and what each of them costs.

FC_TRAVERSAL_XR=1 takes the same trip in TTWVR and the simulated headset, seen from outside only, through the settings of stream_wire.
FC_GRAPHICS names a 32-bit d3d9.dll for the disposable game (DXVK, for example). Without it the game draws through Windows. Both runs use the
same display layer. It measures the game's address space, video memory and main-loop intervals, not GPU presentation.
"""
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

import room
import stream_wire
import wire

PLUGINS, EXTRA_MODS = (), ()
DISPLAY = (1920, 1080)
WISHES = (*stream_wire.WISHES, ('iPresentInterval', 0))
WIRE_MOD = stream_wire.WIRE_MOD
LAYER = Path(__file__).resolve().parents[1] / 'dxvk-proof/build/d3d9.dll'
CHOSEN = os.environ.get('FC_GRAPHICS')
PLACES = (('Goodsprings', 'cow WastelandNV -18 0'), ('Primm', 'cow WastelandNV -17 -16'), ('Novac', 'cow WastelandNV 8 -11'),
          ('Boulder City', 'cow WastelandNV 17 -1'), ('Outer Vegas', 'cow WastelandNV 3 8'), ('North Vegas', 'cow WastelandNV 0 14'))
FLIGHTS = ((2, 2000, stream_wire.LOOP), (1, 4000, stream_wire.START), (1, 8000, stream_wire.START))
MB = 1 << 20
RENDERER = stream_wire.RENDERER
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
    piece = Region()
    try:
        while address < 0xFFFF0000 and kernel.VirtualQueryEx(process, address, ctypes.byref(piece), ctypes.sizeof(piece)):
            if piece.state == 0x10000:
                free += piece.size
                largest = max(largest, piece.size)
            elif piece.state == 0x2000:
                taken['reserved'] += piece.size
            else:
                taken[{0x20000: 'private', 0x40000: 'mapped', 0x1000000: 'image'}[piece.type]] += piece.size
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
    if RENDERER:
        return stream_wire.prepare(root)
    shutil.copyfile(LAYER, root / 'game/d3d9.dll')
    (root / 'checks').mkdir(exist_ok=True)
    os.environ.pop('FC_DIRECT3D', None)
    if CHOSEN:
        other = root / 'game/FCGraphics.dll'
        shutil.copyfile(CHOSEN, other)
        os.environ.update(FC_DIRECT3D=str(other), DXVK_LOG_PATH=str(root / 'checks'), DXVK_LOG_LEVEL='info')
    return stream_wire.prepare(root)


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
    said = subprocess.run(['powershell', '-NoProfile', '-Command', f'(Get-Process -Id {pid}).Modules.FileName'], capture_output=True, text=True)
    return [name for name in said.stdout.splitlines() if any(word in name.lower() for word in ('d3d9', 'fcgraphics', 'vulkan'))]


def intervals(pid, seconds=6):
    if wire.order('start timing', 'begin function {}\nSetFunctionValue 1\nend', 10) != 'timing':
        raise RuntimeError('Missing timing instrument')
    before = processor_ms(pid)
    time.sleep(seconds)
    used = processor_ms(pid) - before
    row = stream_wire.summary(stream_wire.intervals(wire.order('end timing', 'begin function {}\nSetFunctionValue 1\nend', 10)))
    return {**row, 'processor_ms_a_frame': round(used / row['frames'], 2)}


def run(profile):
    if RENDERER:
        stream_wire.settle(profile)
    room.enter('Goodsprings')
    pid = int(wire.state()['process'])
    say('graphics', 'TTWVR' if RENDERER else CHOSEN or 'Windows', loaded_modules(pid))
    stream_wire.checked('SetInCharGen 0', 'ToggleFirstPerson 1', 'player.SetGhost 1', 'set GameHour to 13', 'DisablePlayerControls 1 1 1 1 1 1 1',
                        f'let rFly := CompileScript "{stream_wire.FLY}"', 'SetGameMainLoopCallback rFly 1 1 1', refs='ref rFly\n')
    measure(pid, 'start')
    for place, command in PLACES:
        say('go', place, wire.order('console', command, 30))
        time.sleep(1)
        if not wire.wait('loading', '0', 60):
            raise RuntimeError('Never loaded ' + place)
        time.sleep(4)
        room.quiet()
        measure(pid, place)
        say('result', json.dumps({'path': 'standing in ' + place, **intervals(pid)}))
    room.do('ToggleFirstPerson 1')
    wire.order('console', 'cow WastelandNV -5 15', 30)
    time.sleep(4)
    wire.order('console', 'tcl', 5)
    for how, speed, origin in FLIGHTS:
        before = processor_ms(pid)
        stream_wire.fly(how, speed, *origin)
        say('processor', how, speed, round((processor_ms(pid) - before) / 1000, 2), 'seconds with settling')
        measure(pid, f'after flight at {speed}')
    say('complete')
