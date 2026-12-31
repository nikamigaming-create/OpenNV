"""Foreground-only TTW file mappings shared by the isolated player profiles."""
from contextlib import contextmanager
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
import time


def expect(ok, label):
    if not ok:
        raise RuntimeError(label)


@contextmanager
def mount(mo, flat, player, mods):
    game, profile = player / 'game', player / 'profile'
    docs = mo.my_documents_falloutnv()
    app = Path(os.environ['LOCALAPPDATA']) / 'FalloutNV'
    expect(docs.is_dir() and app.is_dir(), 'No existing virtual mapping destinations')
    api = mo.bind_usvfs(player)
    api.usvfsInitLogging(False)
    p = api.usvfsCreateParameters()
    expect(p, 'No virtual file system parameters')
    mounted = False
    try:
        api.usvfsSetInstanceName(p, f'opennv_player_{os.getpid()}'.encode('ascii'))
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
        for mod in mods:
            for part in mod.iterdir():
                if part.name.lower() != 'meta.ini':
                    link(part, game/'Data'/part.name)
        link(player/'overwrite', game/'Data', write)
        link(player/'native', docs, write)
        link(player/'app', app, write)
        for name in flat.SETTINGS[:3]:
            link(profile/name, docs/name)
        link(profile/'saves', docs/'__MO_Saves', write)
        for name in ('plugins.txt','loadorder.txt'):
            link(profile/name, app/name)
        print('Private file mappings ready.', flush=True)
        yield api
    finally:
        if mounted:
            api.usvfsDisconnectVFS()
        api.usvfsFreeParameters(p)


def play(api, mo, flat, game):
    expect(not flat.games(anyone=True), 'Another New Vegas game is running')
    expect(not any(os.getenv(flag) for flag in ('OPENNV_WIRE', 'FC_PRIVATE_WIRE',
        'FC_PRIVATE_RENDERER', 'FC_PRIVATE_SESSION', 'FC_RECORDING_DESKTOP', 'FC_QA_PACKAGE')),
        'Do not use an automated test environment for play')
    # Only the child game inherits these process-local values.
    os.environ['SteamAppId'] = '22380'
    os.environ['PATH'] = flat.STEAM + ';' + os.environ.get('PATH', '')
    exe = game / 'nvse_loader.exe'
    start = mo.STARTUPINFOW()
    start.cb = c.sizeof(start)
    proc = mo.PROCESS_INFORMATION()
    cmd = c.create_unicode_buffer(f'"{exe}"')
    if not api.usvfsCreateProcessHooked(str(exe), cmd, None, None, False, 0x08000000, None,
                                        str(game), c.byref(start), c.byref(proc)):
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
                  if ok and count.value <= len(pids) else bool(flat.games(anyone=True)))
        if active:
            seen = True
            empty = 0
        else:
            empty += 1
        time.sleep(.25)
    expect(seen, 'The game did not start. Check Steam and your local TTW setup.')
