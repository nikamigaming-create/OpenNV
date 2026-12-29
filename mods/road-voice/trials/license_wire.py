"""Disposable private_run.py trial. The worker owns the game, wire and profile."""

import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import re
import struct
import sys
import time

VOICE = Path(__file__).resolve().parents[1]
TREE = VOICE.parents[1]
sys.path[:0] = [str(VOICE), str(TREE / "worlds")]

from build_loop import group, rec, string, sub
from check_take import CUES, checked_file, require
from spoken_take import RATE, observe_lines, speech_pcm, stage_cue

PLUGIN = "FCWrenProbe.esp"
PLUGINS = (PLUGIN,)
PILOT = TREE / "tmp" / "road-voice" / "pilot"
FIRST = 0x800


def sound_plugin():
    """Three test-only sounds. No master or pre-existing plugin is opened."""
    # The same non-spatial, dry sound flags used by the project's announcer.
    shape = struct.pack("<BBbBIhBB5hhiii", 20, 40, 0, 0, 0x44, 0, 0, 0,
                        100, 50, 20, 5, 0, 0, 128, 0, 0)
    sounds = []
    for number, name in enumerate(CUES, start=FIRST):
        body = string("EDID", "FCProbe" + name)
        body += sub("OBND", bytes(12))
        body += string("FNAM", rf"fx\FCWrenProbe\{name}.wav")
        body += sub("RNAM", b"\0")
        body += sub("SNDD", shape)
        sounds.append(rec("SOUN", 0x01000000 | number, body))
    header = sub("HEDR", struct.pack("<fII", 1.34, len(sounds) + 1, FIRST + len(sounds)))
    header += string("CNAM", "OpenNV")
    header += string("MAST", "FalloutNV.esm") + sub("DATA", bytes(8))
    return rec("TES4", 0, header) + group(b"SOUN", 0, b"".join(sounds))


def verify_location(root, wire):
    local = Path(wire.__file__).resolve().parents[1]
    require(root.parent == local and re.fullmatch(r"private-wire-[\w-]+", root.name),
            "Needs the disposable private worker")
    require(root.resolve() == root and wire.WIRE == root / "wire" and wire.WIRE.resolve() == wire.WIRE,
            "Unexpected wire location")


def stage(root, pilot):
    target = root / "wren-probe"
    target.mkdir()
    folder = target / "sound" / "fx" / "FCWrenProbe"
    folder.mkdir(parents=True)
    for name in CUES:
        source = checked_file(pilot, name + ".wav", 600_000)
        stage_cue(source, folder / source.name)
    with (target / PLUGIN).open("xb") as stream:
        stream.write(sound_plugin())
    return target


def prepare(root):
    import flat_desktop
    import wire

    flat_desktop.guard()
    verify_location(root, wire)
    return stage(root, PILOT)


def private_window(booth, pid):
    """Read only handles belonging to this child on the worker's non-input desktop."""
    booth.guard()
    desktop = booth.get_desktop(booth.get_tid())
    require(desktop, "No private desktop")
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    enum = booth.api(booth.u, "EnumDesktopWindows", wintypes.BOOL,
                     ctypes.c_void_p, callback, wintypes.LPARAM)
    bounds = booth.api(booth.u, "GetClientRect", wintypes.BOOL,
                       wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    windows = []

    @callback
    def collect(hwnd, context):
        owner = wintypes.DWORD()
        booth.owner(hwnd, ctypes.byref(owner))
        rect = wintypes.RECT()
        if owner.value == pid and booth.visible(hwnd) and bounds(hwnd, ctypes.byref(rect)):
            if rect.right >= 320 and rect.bottom >= 180:
                windows.append(f"hwnd={hwnd}")
        return True

    require(enum(desktop, collect, 0) and len(windows) == 1, "Expected one private game window")
    booth.guard(pid, windows[0])
    return windows[0]


def owned_pid(wire, flat):
    require(wire.alive(), "Stale game wire")
    pid = int(wire.state().get("process", 0))
    require(pid > 0 and pid in flat.games(), "Game not owned by this worker")
    return pid


def play(wire, number):
    require(FIRST <= number < FIRST + len(CUES), "Unexpected cue")
    command = f"""ref rSound
begin function {{}}
    let rSound := GetFormFromMod "{PLUGIN}" "{number:06X}"
    if IsFormValid rSound
        player.PlaySound rSound
        SetFunctionValue 1
    endif
end"""
    require(wire.script(command, 3) in ("1", "1.0"), "Probe sound could not be requested")


def run(profile):
    import flat_desktop as booth
    import flat_game as flat
    import room
    import speech
    import wire

    root = wire.WIRE.parent
    booth.guard()
    verify_location(root, wire)
    require(flat.HOME == root / "organizer" and profile == flat.HOME / "profiles" / "new-vegas"
            and profile.resolve() == profile, "Requires the disposable New Vegas profile")
    pid = owned_pid(wire, flat)
    room.enter()
    require(owned_pid(wire, flat) == pid and wire.wait("cell", "000800 kind 57", 5),
            "Expected the private game in the vault")
    window = private_window(booth, pid)
    expected = {name: speech_pcm(checked_file(PILOT, name + ".wav", 600_000)) for name in CUES}

    def trigger():
        for number, samples in enumerate(expected.values(), start=FIRST):
            require(owned_pid(wire, flat) == pid, "Game changed")
            booth.guard(pid, window)
            play(wire, number)
            time.sleep(len(samples) / RATE + 0.6)

    report = observe_lines(speech, pid, window, expected, trigger)
    require(owned_pid(wire, flat) == pid, "Game changed during pickup")
    print("WREN_PRIVATE_SPEECH_PASS", json.dumps(report), flush=True)
