"""Build the x86 plugin in temporary compiler scratch. Keep only the DLL in an empty slot."""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TMP = ROOT / 'tmp/road-voice'
PLUGIN = TMP / 'radio-33/NVSE/Plugins/OpenNVRadio.dll'                    # 33 lines; one slot for each list of lines


def build(test_only=False):
    TMP.mkdir(parents=True, exist_ok=True)
    if TMP.resolve() != TMP:
        raise RuntimeError('Redirected build folder')
    with tempfile.TemporaryDirectory(dir=TMP) as scratch:
        stage = Path(scratch)
        setup = ROOT / 'worlds/vault/map-world/stage/msvc32.cmd'
        cmd = stage / 'compile.cmd'
        cmd.write_text(f'''@echo off
setlocal
call "{setup}"
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT "{HERE / 'test_radio.cpp'}" /Fe:test_radio.exe
if errorlevel 1 exit /b 1
test_radio.exe
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT "{HERE / 'test_score.cpp'}" /Fe:test_score.exe
if errorlevel 1 exit /b 1
test_score.exe
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT "{HERE / 'test_score_radio.cpp'}" /Fe:test_score_radio.exe /link xaudio2.lib user32.lib
if errorlevel 1 exit /b 1
test_score_radio.exe
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT "{HERE / 'test_hold.cpp'}" /Fe:test_hold.exe /link xaudio2.lib user32.lib ole32.lib
if errorlevel 1 exit /b 1
test_hold.exe
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT /LD "{HERE / 'radio.cpp'}" /Fe:OpenNVRadio.dll /link /DEF:"{HERE / 'radio.def'}" /IMPLIB:radio.lib xaudio2.lib user32.lib
exit /b %errorlevel%
''', encoding='ascii')
        subprocess.run([os.environ['COMSPEC'], '/d', '/c', str(cmd)], cwd=stage, check=True)
        dll = (stage / 'OpenNVRadio.dll').read_bytes()
        offset, = struct.unpack_from('<I', dll, 60)
        if dll[offset:offset+6] != b'PE\0\0L\x01':
            raise RuntimeError('Expected an x86 plugin')
        if test_only:
            print("Synthetic radio checks and x86 build passed")
            return
        PLUGIN.parent.mkdir(parents=True, exist_ok=True)
        if PLUGIN.parent.resolve() != PLUGIN.parent:
            raise RuntimeError('Unexpected output directory')
        with PLUGIN.open('xb') as target:
            target.write(dll)
        print('OpenNVRadio.dll x86', len(dll), 'bytes')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--test', action='store_true', help='Test and compile without keeping the DLL')
    build(test_only=cli.parse_args().test)
