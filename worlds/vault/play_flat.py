"""Interactive playtest for the owner. Without --play this only checks the slot.

The mod and the temporary game are local. The dedicated player profile lasts
across launches and is never cleaned up with the automation's test outputs.
"""
import argparse
from contextlib import contextmanager
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
import re
import shutil
import sys
import time

PROJECT = Path(__file__).resolve().parents[2]
LOCAL = PROJECT / 'local'
BASE = LOCAL / 'asterisk-build'
PLAYER = BASE / 'player-flat'
SOURCE = LOCAL / 'route-2077/player'
GAME = PLAYER / 'game'
PROFILE = PLAYER / 'profile'
MOD = BASE / 'flat'
TESTS = PROJECT.parent / 'ttwvr-seated-controls/tests'
sys.path[:0] = [str(LOCAL / 'game-wire'), str(LOCAL / 'cast-runtime/tools/OpenNV.FlatCapture'), str(TESTS)]
import flat_game as flat
import flat_package
import slot
import usvfs_launch as mo

# The same load order as private_run without any Wire, test script or capture shim.
FILES = tuple(flat.MASTERS['ttw']) + ('OpenNV.esp',)
START = f'{len(FILES)-1:02X}000B00'
MODS = [SOURCE/'mods'/name for name in reversed(flat.TTW)] + [MOD]


def expect(ok, label):
    if not ok:
        raise RuntimeError(label)


def under_player(p):
    expect(p.is_relative_to(PLAYER) and p.resolve() == p, 'Redirected player slot')
    return p


def initialize():
    flat_package.verify()
    expect(all(path.is_dir() for path in MODS), 'Missing a project mod or TTW')
    under_player(PLAYER)
    stamp = PLAYER / 'first-shift.txt'
    if not PLAYER.exists():
        for folder in (GAME/'Data', PROFILE/'saves', PLAYER/'native', PLAYER/'app', PLAYER/'overwrite'):
            folder.mkdir(parents=True)
        for name in ('usvfs_x64.dll','usvfs_x86.dll','usvfs_proxy_x64.exe','usvfs_proxy_x86.exe'):
            shutil.copyfile(SOURCE/name, PLAYER/name)
        for name in slot.rootnames:
            src = slot.game/name
            if src.is_file():
                shutil.copyfile(src, GAME/name)
        for src in (slot.game/'Data').rglob('*'):
            if not src.is_file():
                continue
            dest = GAME/src.relative_to(slot.game)
            if src.suffix.lower() in slot.assets or src.name.lower() == 'nvse_config.ini':
                dest.parent.mkdir(parents=True, exist_ok=True)
                if src.suffix.lower() in slot.assets:
                    dest.hardlink_to(src)
                else:
                    shutil.copyfile(src, dest)
        flat.settings(SOURCE/'profiles/Flat TTW', PROFILE, (1280, 720), (
            ('SCharGenQuest', START), ('SLocalSavePath', '__MO_Saves\\\\'),
            ('bMusicEnabled', 0), ('fDefaultMusicVolume', 0), ('fMainMenuMusicVolume', 0),
            ('fDefaultRadioVolume', 0), ('bDisable360Controller', 1), ('bBackground Keyboard', 0),
            ('fDefaultMasterVolume', .35), ('fDefaultVoiceVolume', .92), ('fDefaultEffectsVolume', .4)))
        # Ordinary foreground play. Never run game input in the background.
        ini = PROFILE / 'Fallout.ini'
        ini.write_text(ini.read_text(encoding='cp1252').replace('bAlwaysActive=1', 'bAlwaysActive=0'), encoding='cp1252')
        flat_package.opening_camera(PROFILE)
        for name in ('plugins.txt', 'loadorder.txt'):
            (PROFILE/name).write_text('\n'.join(FILES)+'\n')
        stamp.write_text('The Long Haul - player profile\n')
    expect(under_player(stamp).is_file() and stamp.read_text().splitlines() == ['The Long Haul - player profile'],
           'Unrecognized folder. No changes made.')
    for folder in (GAME, GAME/'Data', PROFILE, PROFILE/'saves', PLAYER/'native', PLAYER/'app', PLAYER/'overwrite'):
        expect(under_player(folder).is_dir(), 'Incomplete player slot')
    for item in slot.required:
        expect(under_player(GAME/item).is_file(), 'Missing local runtime file')
    for name in ('plugins.txt', 'loadorder.txt'):
        expect(tuple(under_player(PROFILE/name).read_text().splitlines()) == FILES, 'Unexpected load order')
    expect(not any((GAME/name).exists() for name in ('d3d9.dll','dsound.dll','TTWVR.dll')), 'Unexpected wrapper')
    settings = under_player(PROFILE/'settings.ini').read_text(encoding='cp1252')
    expect({'LocalSaves=true','LocalSettings=true'} <= set(settings.splitlines()), 'Missing local settings')
    text = '\n'.join(under_player(PROFILE/name).read_text(encoding='cp1252') for name in flat.SETTINGS[:3])
    paths = re.findall(r'(?im)^\s*SLocalSavePath\s*=\s*(.*?)\s*$', text)
    expect({value.rstrip('\\').lower() for value in paths} == {'__mo_saves'}, 'Wrong save path')
    expect(set(re.findall(r'(?im)^\s*SCharGenQuest\s*=\s*(.*?)\s*$', text)) == {START}, 'Wrong startup quest')
    print('The Long Haul | 1280 x 720 | Flat TTW | isolated settings and saves', flush=True)


@contextmanager
def mount():
    docs = mo.my_documents_falloutnv()
    app = Path(os.environ['LOCALAPPDATA']) / 'FalloutNV'
    expect(docs.is_dir() and app.is_dir(), 'No existing virtual mapping destinations')
    api = mo.bind_usvfs(PLAYER)
    api.usvfsInitLogging(False)
    p = api.usvfsCreateParameters()
    expect(p, 'No virtual file system parameters')
    mounted = False
    try:
        api.usvfsSetInstanceName(p, f'longhaul_player_{os.getpid()}'.encode('ascii'))
        api.usvfsSetDebugMode(p, False)
        api.usvfsSetLogLevel(p, 2)
        api.usvfsSetCrashDumpType(p, 0)
        mounted = api.usvfsCreateVFS(p)
        expect(mounted, 'Could not start a separate mod overlay')
        api.usvfsAddSkipFileSuffix('.mohidden')
        api.usvfsAddSkipDirectory('.git')
        for name in mo.BLACKLIST:
            api.usvfsBlacklistExecutable(name)

        def link(src, dest, flags=mo.LINKFLAG_RECURSIVE):
            if src.is_dir():
                ok = api.usvfsVirtualLinkDirectoryStatic(str(src), str(dest), flags)
            else:
                ok = api.usvfsVirtualLinkFile(str(src), str(dest), 0)
            expect(ok, 'Virtual mapping failed for ' + src.name)

        write = mo.LINKFLAG_CREATETARGET | mo.LINKFLAG_RECURSIVE | mo.LINKFLAG_MONITORCHANGES
        for mod in MODS:
            for part in mod.iterdir():
                if part.name.lower() != 'meta.ini':
                    link(part, GAME/'Data'/part.name)
        link(PLAYER/'overwrite', GAME/'Data', write)
        link(PLAYER/'native', docs, write)
        link(PLAYER/'app', app, write)
        for name in flat.SETTINGS[:3]:
            link(PROFILE/name, docs/name)
        link(PROFILE/'saves', docs/'__MO_Saves', write)
        for name in ('plugins.txt','loadorder.txt'):
            link(PROFILE/name, app/name)
        print('Private file mappings ready.', flush=True)
        yield api
    finally:
        if mounted:
            api.usvfsDisconnectVFS()
        api.usvfsFreeParameters(p)


def play(api):
    expect(not flat.games(anyone=True), 'Another New Vegas game is running')
    expect(not any(os.getenv(flag) for flag in ('OPENNV_WIRE', 'FC_PRIVATE_WIRE',
        'FC_PRIVATE_RENDERER', 'FC_PRIVATE_SESSION', 'FC_RECORDING_DESKTOP', 'FC_QA_PACKAGE')),
        'Do not use an automated test environment for play')
    # Only the child game inherits these process-local values.
    os.environ['SteamAppId'] = '22380'
    os.environ['PATH'] = flat.STEAM + ';' + os.environ.get('PATH', '')
    exe = GAME / 'nvse_loader.exe'
    start = mo.STARTUPINFOW()
    start.cb = c.sizeof(start)
    proc = mo.PROCESS_INFORMATION()
    cmd = c.create_unicode_buffer(f'"{exe}"')
    if not api.usvfsCreateProcessHooked(str(exe), cmd, None, None, False, 0x08000000, None,
                                        str(GAME), c.byref(start), c.byref(proc)):
        raise c.WinError(c.get_last_error())
    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.CloseHandle.argtypes = [w.HANDLE]
    kernel.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    kernel.CloseHandle(proc.hThread)
    print('Keep this window open until you leave the game.', flush=True)
    kernel.WaitForSingleObject(proc.hProcess, 30000)
    kernel.CloseHandle(proc.hProcess)
    seen = False
    empty = 0
    while empty < (12 if seen else 120):
        pids = (w.DWORD * 256)()
        count = c.c_size_t(len(pids))
        ok = api.usvfsGetVFSProcessList(c.byref(count), pids)
        # Never terminate a player process. Keep the overlay mounted if a
        # process-list query fails while a game is active.
        active = (any(pid and pid != os.getpid() for pid in pids[:count.value])
                  if ok else bool(flat.games(anyone=True)))
        if active:
            seen = True
            empty = 0
        else:
            empty += 1
        time.sleep(.25)
    expect(seen, 'The game did not start. Check Steam and your local TTW setup.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--play', action='store_true', help='Open the normal game window for the player')
    args = parser.parse_args()
    if args.play:
        expect(not flat.games(anyone=True), 'Close the other game first')
    initialize()
    with mount() as api:
        if args.play:
            play(api)


if __name__ == '__main__':
    main()
