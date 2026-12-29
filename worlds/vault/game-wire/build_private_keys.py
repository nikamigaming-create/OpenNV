"""Test the opt-in private keyboard and compile both x86 wires in disposable scratch.

--stage keeps only the private build under tmp/wire-input/mod. Supply that path
as trial.WIRE_MOD in private_run. In the worker environment FC_PRIVATE_KEYS must
be observe or activate. Neither mode is available in the normal build.
"""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT / "tmp/wire-input"


def build(controls, stage):
    setup = ROOT / "worlds/vault/map-world/stage/msvc32.cmd"
    if not (controls / "flat_script.hpp").is_file():
        raise ValueError("Supply the controls source tree with --controls")
    if WORK.resolve() != WORK:
        raise ValueError("Redirected test output")
    WORK.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        scratch = Path(directory)
        (scratch / "ordinary").mkdir()
        command = scratch / "compile.cmd"
        command.write_text(f'''@echo off
setlocal
call "{setup}"
if errorlevel 1 exit /b 1
set "FLAGS=/nologo /std:c++17 /EHsc /W4 /WX /O2 /MT"
cl %FLAGS% "{HERE / 'test_private_keys.cpp'}" /Fe:check.exe
if errorlevel 1 exit /b 1
check.exe
if errorlevel 1 exit /b 1
cl %FLAGS% /LD /I"{controls}" "{HERE / 'plugin.cpp'}" /Fe:ordinary\\OpenNVWire.dll /link dxguid.lib winmm.lib /DEF:"{HERE / 'plugin.def'}" /IMPLIB:ordinary.lib
if errorlevel 1 exit /b 1
cl %FLAGS% /LD /DOPENNV_PRIVATE_KEYS /I"{controls}" /I"{ROOT / 'tools/OpenNV.FlatCapture'}" "{HERE / 'plugin.cpp'}" /Fe:OpenNVWire.dll /link dxguid.lib dinput8.lib user32.lib winmm.lib /DEF:"{HERE / 'plugin.def'}" /IMPLIB:wire.lib
exit /b %errorlevel%
''', encoding="ascii")
        subprocess.run([os.environ["COMSPEC"], "/d", "/c", command.name], cwd=scratch, check=True)
        for name in ("ordinary/OpenNVWire.dll", "OpenNVWire.dll"):
            data = (scratch / name).read_bytes()
            offset, = struct.unpack_from("<I", data, 60)
            if data[offset:offset+6] != b"PE\0\0L\x01":
                raise ValueError("Expected an x86 DLL")
            opt_in = "FC_PRIVATE_KEYS".encode("utf-16le") in data
            if opt_in != (name == "OpenNVWire.dll"):
                raise ValueError("Private keyboard missing or present in normal build")
        print("Both x86 builds passed. Private keyboard is separate.")
        if stage:
            plugins = WORK / "mod/NVSE/Plugins"
            if plugins.resolve() != plugins:
                raise ValueError("Redirected staging path")
            plugins.mkdir(parents=True, exist_ok=False)
            with (plugins / "OpenNVWire.dll").open("xb") as target:
                target.write(data)
            print("WIRE_MOD", WORK / "mod")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controls", type=Path, default=ROOT.parent / "ttwvr-seated-controls")
    parser.add_argument("--stage", action="store_true")
    args = parser.parse_args()
    build(args.controls.resolve(), args.stage)
