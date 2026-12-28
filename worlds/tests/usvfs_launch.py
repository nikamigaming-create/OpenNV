"""Direct USVFS profile launcher for MO2 TTW/FNV profiles without CREATE_BREAKAWAY_FROM_JOB.

Uses the installed MO2 usvfs_x64.dll and reads the MO2 profile directly so the
game runs inside the caller's Windows Job Object without modifying MO2.
"""
import ctypes as c
from ctypes import wintypes as w
import os
import sys
import time
from pathlib import Path

LINKFLAG_FAILIFEXISTS = 0x00000001
LINKFLAG_MONITORCHANGES = 0x00000002
LINKFLAG_CREATETARGET = 0x00000004
LINKFLAG_RECURSIVE = 0x00000008

BLACKLIST = (
    'Chrome.exe', 'Firefox.exe', 'TSVNCache.exe', 'TGitCache.exe',
    'Steam.exe', 'GameOverlayUI.exe', 'Discord.exe', 'GalaxyClient.exe',
    'Spotify.exe', 'Brave.exe', 'vrmonitor.exe', 'vrserver.exe', 'vrwebhelper.exe',
)


class STARTUPINFOW(c.Structure):
    _fields_ = [
        ('cb', w.DWORD), ('lpReserved', w.LPWSTR), ('lpDesktop', w.LPWSTR), ('lpTitle', w.LPWSTR),
        ('dwX', w.DWORD), ('dwY', w.DWORD), ('dwXSize', w.DWORD), ('dwYSize', w.DWORD),
        ('dwXCountChars', w.DWORD), ('dwYCountChars', w.DWORD), ('dwFillAttribute', w.DWORD),
        ('dwFlags', w.DWORD), ('wShowWindow', w.WORD), ('cbReserved2', w.WORD),
        ('lpReserved2', c.c_void_p), ('hStdInput', w.HANDLE), ('hStdOutput', w.HANDLE), ('hStdError', w.HANDLE),
    ]


class PROCESS_INFORMATION(c.Structure):
    _fields_ = [
        ('hProcess', w.HANDLE), ('hThread', w.HANDLE),
        ('dwProcessId', w.DWORD), ('dwThreadId', w.DWORD),
    ]


def job_forbids_breakaway():
    """Return True if this process is inside a Windows Job Object that forbids breakaway."""
    k32 = c.WinDLL('kernel32', use_last_error=True)
    k32.GetCurrentProcess.restype = w.HANDLE
    k32.IsProcessInJob.argtypes = [w.HANDLE, w.HANDLE, c.POINTER(w.BOOL)]
    k32.IsProcessInJob.restype = w.BOOL
    k32.QueryInformationJobObject.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.POINTER(w.DWORD)]
    k32.QueryInformationJobObject.restype = w.BOOL
    in_job = w.BOOL(0)
    if not k32.IsProcessInJob(k32.GetCurrentProcess(), None, c.byref(in_job)) or not in_job.value:
        return False
    buf = (c.c_byte * 144)()
    ret = w.DWORD(0)
    # JobObjectExtendedLimitInformation = 9; LimitFlags is DWORD at offset 16
    if not k32.QueryInformationJobObject(None, 9, c.byref(buf), 144, c.byref(ret)):
        return False
    flags = c.c_uint32.from_buffer(buf, 16).value
    JOB_OBJECT_LIMIT_BREAKAWAY_OK = 0x00000800
    JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK = 0x00001000
    return (flags & (JOB_OBJECT_LIMIT_BREAKAWAY_OK | JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK)) == 0


def bind_usvfs(mo_dir: Path):
    os.add_dll_directory(str(mo_dir))
    dll = c.WinDLL(str(mo_dir / 'usvfs_x64.dll'), use_last_error=True)
    dll.usvfsInitLogging.argtypes = [c.c_bool]
    dll.usvfsInitLogging.restype = None
    dll.usvfsGetLogMessages.argtypes = [c.c_char_p, c.c_size_t, c.c_bool]
    dll.usvfsGetLogMessages.restype = c.c_bool
    dll.usvfsCreateParameters.restype = c.c_void_p
    dll.usvfsFreeParameters.argtypes = [c.c_void_p]
    dll.usvfsSetInstanceName.argtypes = [c.c_void_p, c.c_char_p]
    dll.usvfsSetDebugMode.argtypes = [c.c_void_p, w.BOOL]
    dll.usvfsSetLogLevel.argtypes = [c.c_void_p, c.c_int]
    dll.usvfsSetCrashDumpType.argtypes = [c.c_void_p, c.c_int]
    dll.usvfsCreateVFS.argtypes = [c.c_void_p]
    dll.usvfsCreateVFS.restype = w.BOOL
    dll.usvfsDisconnectVFS.argtypes = []
    dll.usvfsAddSkipFileSuffix.argtypes = [w.LPCWSTR]
    dll.usvfsAddSkipDirectory.argtypes = [w.LPCWSTR]
    dll.usvfsBlacklistExecutable.argtypes = [w.LPCWSTR]
    dll.usvfsVirtualLinkFile.argtypes = [w.LPCWSTR, w.LPCWSTR, c.c_uint]
    dll.usvfsVirtualLinkFile.restype = w.BOOL
    dll.usvfsVirtualLinkDirectoryStatic.argtypes = [w.LPCWSTR, w.LPCWSTR, c.c_uint]
    dll.usvfsVirtualLinkDirectoryStatic.restype = w.BOOL
    dll.usvfsCreateProcessHooked.argtypes = [
        w.LPCWSTR, w.LPWSTR, c.c_void_p, c.c_void_p, w.BOOL, w.DWORD,
        c.c_void_p, w.LPCWSTR, c.c_void_p, c.c_void_p,
    ]
    dll.usvfsCreateProcessHooked.restype = w.BOOL
    dll.usvfsGetVFSProcessList.argtypes = [c.POINTER(c.c_size_t), c.POINTER(w.DWORD)]
    dll.usvfsGetVFSProcessList.restype = w.BOOL
    return dll


def active_mods(profile_dir: Path):
    """Return enabled mod names in lowest-to-highest priority order (reverse of modlist.txt)."""
    lines = (profile_dir / 'modlist.txt').read_text(encoding='utf-8-sig').splitlines()
    mods = [line[1:].strip() for line in lines if line.startswith('+')]
    if os.environ.get('FC_TTR_VERSION')=='1.3' and profile_dir.name=='FC Private Playtest':
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
        import ttr_release
        # Only substitute the mounted host for the isolated fixture. The
        # on-disk MO2 selection and all headset profiles stay unchanged.
        if (os.environ.get('FC_QA_PRIVATE_VFS')!='1' or
            not (profile_dir/'.fc-private-fixture').is_file() or
            mods.count('TTWVR 1.2')!=1 or any(p[0] in mods for p in ttr_release.PATCHES.values())):
            raise RuntimeError('Unexpected QA host selection')
        mods[mods.index('TTWVR 1.2')]=ttr_release.HOST
    mods.reverse()
    return mods


def link_mod_contents(dll, src_dir: Path, dst_data: Path, flags: int):
    for child in src_dir.iterdir():
        if child.name.lower() == 'meta.ini':
            continue
        target = dst_data / child.name
        if child.is_dir():
            dll.usvfsVirtualLinkDirectoryStatic(str(child), str(target), flags)
        else:
            dll.usvfsVirtualLinkFile(str(child), str(target), 0)


def my_documents_falloutnv() -> Path:
    shell32 = c.WinDLL('shell32', use_last_error=True)
    buf = c.create_unicode_buffer(260)
    # CSIDL_PERSONAL = 5 (Documents, including OneDrive redirection)
    if shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:
        return Path(buf.value) / 'My Games' / 'FalloutNV'
    return Path(os.environ['USERPROFILE']) / 'Documents' / 'My Games' / 'FalloutNV'


def run_profile(mo_dir: Path, game_dir: Path, profile_name: str, desktop: str | None = None,
                exe_name: str = 'nvse_loader.exe'):
    profile_dir = mo_dir / 'profiles' / profile_name
    mods_dir = mo_dir / 'mods'
    overwrite_dir = mo_dir / 'overwrite'
    data_dir = game_dir / 'Data'
    docs = my_documents_falloutnv()
    local_app = Path(os.environ['LOCALAPPDATA']) / 'FalloutNV'
    local_app.mkdir(parents=True, exist_ok=True)
    docs.mkdir(parents=True, exist_ok=True)

    dll = bind_usvfs(mo_dir)
    dll.usvfsInitLogging(False)
    params = dll.usvfsCreateParameters()
    instance = f'fc_usvfs_{os.getpid()}'.encode('ascii')
    dll.usvfsSetInstanceName(params, instance)
    dll.usvfsSetDebugMode(params, False)
    dll.usvfsSetLogLevel(params, 2)
    dll.usvfsSetCrashDumpType(params, 0)

    if not dll.usvfsCreateVFS(params):
        dll.usvfsFreeParameters(params)
        raise RuntimeError('usvfsCreateVFS failed')

    try:
        dll.usvfsAddSkipFileSuffix('.mohidden')
        dll.usvfsAddSkipDirectory('.git')
        for exe in BLACKLIST:
            dll.usvfsBlacklistExecutable(exe)

        for mod_name in active_mods(profile_dir):
            mod_path = mods_dir / mod_name
            if mod_path.is_dir():
                link_mod_contents(dll, mod_path, data_dir, LINKFLAG_RECURSIVE)

        if overwrite_dir.is_dir():
            dll.usvfsVirtualLinkDirectoryStatic(
                str(overwrite_dir), str(data_dir), LINKFLAG_CREATETARGET | LINKFLAG_RECURSIVE
            )

        settings_text = (profile_dir / 'settings.ini').read_text(encoding='utf-8-sig') if (profile_dir / 'settings.ini').is_file() else ''
        if 'LocalSettings=true' in settings_text:
            for ini in ('Fallout.ini', 'FalloutPrefs.ini', 'FalloutCustom.ini', 'GECKCustom.ini', 'GECKPrefs.ini'):
                src_ini = profile_dir / ini
                if src_ini.is_file():
                    dll.usvfsVirtualLinkFile(str(src_ini), str(docs / ini), 0)

        if 'LocalSaves=true' in settings_text:
            saves_dir = profile_dir / 'saves'
            saves_dir.mkdir(parents=True, exist_ok=True)
            if not dll.usvfsVirtualLinkDirectoryStatic(
                str(saves_dir), str(docs / '__MO_Saves'), LINKFLAG_CREATETARGET | LINKFLAG_RECURSIVE
            ):
                raise RuntimeError('Could not map the private saves')

        for txt in ('plugins.txt', 'loadorder.txt'):
            src_txt = profile_dir / txt
            if src_txt.is_file():
                dll.usvfsVirtualLinkFile(str(src_txt), str(local_app / txt), 0)

        os.environ['SteamAppId'] = '22380'
        exe_path = game_dir / exe_name
        peers = os.environ.get('FC_QA_PEERS') == '2'
        if peers:
            if profile_name != 'FC Private Playtest' or not (profile_dir/'.fc-private-fixture').is_file():
                raise RuntimeError('Use the private profile for simulated peers')
            exe_path = Path(sys.executable)
        si = STARTUPINFOW()
        si.cb = c.sizeof(si)
        if desktop:
            si.lpDesktop = desktop
        pi = PROCESS_INFORMATION()
        args = f'"{exe_path}"'
        if peers:
            args += f' -B -u "{Path(__file__).with_name("qa-peers.py")}"'
        cmd = c.create_unicode_buffer(args)
        CREATE_NO_WINDOW = 0x08000000
        if not dll.usvfsCreateProcessHooked(
            str(exe_path), cmd, None, None, False, CREATE_NO_WINDOW, None, str(game_dir), c.byref(si), c.byref(pi)
        ):
            error = c.WinError(c.get_last_error())
            line = c.create_string_buffer(2048)
            problems = []
            for _ in range(8192):
                if not dll.usvfsGetLogMessages(line, len(line), False):
                    break
                if any(w in line.value.lower() for w in (b'proxy', b'failed', b'error', b'failure', b'exception')):
                    problems.append(line.value[:260])
            print('USVFS startup',problems[-8:],flush=True)
            raise error

        print(f'USVFS direct launch PID {pi.dwProcessId} profile={profile_name}', flush=True)
        k32 = c.WinDLL('kernel32', use_last_error=True)
        k32.CloseHandle.argtypes = [w.HANDLE]
        k32.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
        k32.WaitForSingleObject.restype = w.DWORD
        k32.CloseHandle(pi.hThread)
        # Wait for nvse_loader.exe to finish spawning FalloutNV.exe
        k32.WaitForSingleObject(pi.hProcess, 500 if peers else 30000)
        k32.CloseHandle(pi.hProcess)

        # Keep VFS alive while any hooked game process remains in the VFS process list
        # and while our parent launcher process is still alive.
        SYNCHRONIZE = 0x00100000
        PROCESS_TERMINATE = 0x0001
        k32.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        k32.OpenProcess.restype = w.HANDLE
        k32.TerminateProcess.argtypes = [w.HANDLE, w.UINT]
        k32.TerminateProcess.restype = w.BOOL
        parent_h = k32.OpenProcess(SYNCHRONIZE, False, os.getppid())
        pids = (w.DWORD * 64)()
        idle_ticks = 0
        try:
            while True:
                count = c.c_size_t(64)
                ok = dll.usvfsGetVFSProcessList(c.byref(count), pids)
                active = [pids[i] for i in range(min(count.value, 64))] if ok else []
                others = [p for p in active if p != os.getpid()]
                if parent_h and k32.WaitForSingleObject(parent_h, 0) == 0:
                    for p in others:
                        h = k32.OpenProcess(PROCESS_TERMINATE, False, p)
                        if h:
                            k32.TerminateProcess(h, 1)
                            k32.CloseHandle(h)
                    break
                if others:
                    idle_ticks = 0
                else:
                    idle_ticks += 1
                    if idle_ticks >= 10:
                        break
                time.sleep(0.25)
        finally:
            if parent_h:
                k32.CloseHandle(parent_h)
    finally:
        dll.usvfsDisconnectVFS()
        dll.usvfsFreeParameters(params)


if __name__ == '__main__':
    if len(sys.argv) < 4:
        print('Usage: usvfs_launch.py <mo_dir> <game_dir> <profile_name> [desktop_name]', file=sys.stderr)
        sys.exit(2)
    run_profile(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        sys.argv[3],
        sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] else None,
    )
