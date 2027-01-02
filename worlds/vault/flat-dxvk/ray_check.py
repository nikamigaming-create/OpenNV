"""Exercise default, enabled and missing-worker HDR draws on the isolated x86 device."""
import argparse
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from measure import HERE, LOCAL, LANE, preflight


class Process(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD), ('heap', ctypes.c_size_t),
                ('module', wintypes.DWORD), ('threads', wintypes.DWORD), ('parent', wintypes.DWORD), ('priority', wintypes.LONG),
                ('flags', wintypes.DWORD), ('name', wintypes.WCHAR * 260)]


def helper_of(parent):
    """The number of the lighting helper that this very process has started, or None."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.Process32FirstW.argtypes = kernel.Process32NextW.argtypes = wintypes.HANDLE, ctypes.POINTER(Process)
    kernel.CloseHandle.argtypes = wintypes.HANDLE,
    shot = kernel.CreateToolhelp32Snapshot(2, 0)
    entry = Process(size=ctypes.sizeof(Process))
    try:
        more = kernel.Process32FirstW(shot, ctypes.byref(entry))
        while more:
            if entry.parent == parent and entry.name == 'OpenNVRay.exe':
                return entry.pid
            more = kernel.Process32NextW(shot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(shot)


def stop_helper(parent, how):
    """Ends the helper as a crash would, or only freezes it."""
    pid = helper_of(parent)
    if not pid:
        raise RuntimeError('The helper never ran')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.TerminateProcess.argtypes = wintypes.HANDLE, wintypes.UINT
    kernel.CloseHandle.argtypes = wintypes.HANDLE,
    handle = kernel.OpenProcess(0x0801, False, pid)             # end it, or freeze it
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    if how == 'killed':
        done = kernel.TerminateProcess(handle, 99)
    else:
        freeze = ctypes.WinDLL('ntdll').NtSuspendProcess
        freeze.argtypes = wintypes.HANDLE,
        done = freeze(handle) == 0
    kernel.CloseHandle(handle)
    if not done:
        raise RuntimeError(f'The helper was not {how}')


def lose(booth, test, how, after):
    """The pictures go on without the helper. Says whether they did."""
    booth.guard()
    root = test.parent
    env = dict(os.environ, DXVK_CONFIG='d3d9.openNvRayQueries = True', DXVK_LOG_PATH=str(root), DXVK_SHADER_CACHE_PATH=str(root))
    run = subprocess.Popen([test, 'lost'], cwd=root, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        time.sleep(after)
        stop_helper(run.pid, how)
        said = run.communicate(timeout=30)[0]
    except subprocess.TimeoutExpired:
        run.kill()
        run.communicate()
        print('Helper', how, 'after', after, 's: STUCK, no picture for 30 seconds', flush=True)
        return False
    finally:
        if run.poll() is None:
            run.kill()
        # A frozen helper does not notice that its game has gone.
        if helper_of(run.pid):
            stop_helper(run.pid, 'killed')
            time.sleep(1)
    log = (root / 'test_rays_d3d9.log').read_text(errors='replace')
    why = next((line for line in log.splitlines() if 'd3d9.rays disabled' in line), 'the light was never switched off')
    print('Helper', how, 'after', after, 's:', said.strip().replace('\n', ' | '), '|', why[:160], flush=True)
    return run.returncode == 0 and 'outlived the helper' in said and 'd3d9.rays disabled' in why


def worker(booth, test, lost=False):
    booth.guard()
    import camera
    camera.build = HERE.parents[2] / 'local/flat-capture/build'
    root = test.parent
    if root.parent != LOCAL or not root.name.startswith('opennv-rays-') or test.name != 'test_rays.exe':
        raise ValueError('Expected the disposable lighting test')
    camera.probe()
    if lost:
        # Different moments, for the helper may be anywhere in its work.
        went = [lose(booth, test, *case) for case in (('killed', 3.), ('killed', 4.013), ('killed', 5.007), ('frozen', 4.))]
        if not all(went):
            raise RuntimeError(f'The picture did not outlive the helper: {went}')
        return 0
    for status in ('off', 'on', 'missing'):
        if status == 'missing':
            # Only the test directory owns this copy. The same readbacks
            # must succeed with the original unshaded colour and alpha.
            (root / 'OpenNVRay.exe').rename(root / 'withheld-worker')
        args = ['d3d9.maxFrameRate = 60', 'd3d9.openNvRayTiming = True',
                f'd3d9.openNvRayQueries = {status != "off"}']
        env = dict(os.environ, DXVK_CONFIG='; '.join(args), DXVK_LOG_PATH=str(root), DXVK_SHADER_CACHE_PATH=str(root))
        booth.guard()
        print('Ray queries', status, flush=True)
        run = subprocess.run([test, 'on' if status == 'on' else 'off'], cwd=root, env=env, text=True, capture_output=True,
                             timeout=55, creationflags=subprocess.CREATE_NO_WINDOW)
        print(run.stdout.strip(), run.stderr[-350:], flush=True)
        log = (root / 'test_rays_d3d9.log').read_text(errors='replace')
        for line in log.splitlines():
            if any(x in line for x in ('d3d9.rays', 'err:', 'warn:', 'd3d9.openNvRay', 'Build:')):
                print(line[:230], flush=True)
        if run.returncode or '96 HDR passes' not in run.stdout or 'err:' in log or 'OpenNV flat' not in log:
            raise RuntimeError(f'Lighting test failed at stage {run.returncode}')
        if status == 'on':
            if (log.count('d3d9.rays ready ') != 3 or log.count('d3d9.rays gpu_ms ') != 4
                    or 'd3d9.rays ready 3840x2160' not in log or 'd3d9.rays disabled' in log):
                raise RuntimeError('Missing resolution change or GPU timing')
        elif status == 'missing':
            if (log.count('d3d9.rays disabled: missing local OpenNVRay.exe') != 1
                    or 'd3d9.rays ready ' in log or 'd3d9.rays gpu_ms ' in log):
                raise RuntimeError('Missing worker did not cleanly disable the pass')
        elif 'd3d9.rays' in log:
            raise RuntimeError('Lighting must not run by default')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dll', type=Path)
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--lost', action='store_true', help='stop the helper while it works. The pictures have to go on')
    parser.add_argument('--queued', action='store_true')
    args = parser.parse_args()
    sys.path.insert(0, str(LOCAL / 'cast-runtime/tools/OpenNV.FlatCapture'))
    import flat_desktop as booth
    source = args.dll.resolve(strict=True)
    if args.worker:
        return worker(booth, source, args.lost)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('FC_', 'DXVK_', 'OPENNV_WIRE'))}
    if not args.queued:
        bash = Path(os.environ['ProgramFiles']) / 'Git/bin/bash.exe'
        return subprocess.call([bash, LANE.as_posix(), '18', '4', Path(sys.executable).as_posix(), '-B', '-u',
                                Path(__file__).resolve().as_posix(), source.as_posix(), '--queued', *['--lost'] * args.lost], env=env)
    if not (LOCAL / 'bench/lane.running/pid').is_file():
        raise RuntimeError('Use the private test queue')
    preflight(env)
    with tempfile.TemporaryDirectory(dir=LOCAL, prefix='opennv-rays-') as scratch:
        booth.qa = Path(scratch)
        test = booth.qa / 'test_rays.exe'
        shutil.copyfile(source, booth.qa / 'd3d9.dll')
        shutil.copyfile(source.with_name('OpenNVRay.exe'), booth.qa / 'OpenNVRay.exe')
        shutil.copyfile(HERE.parents[2] / 'local/flat-capture/build/test_rays.exe', test)
        result = booth.launch([sys.executable, '-B', '-u', Path(__file__).resolve(), test, '--worker', *['--lost'] * args.lost], True)
        log = booth.qa / 'desktop-test.log'
        if log.is_file():
            print(log.read_text(errors='replace')[-4500:])
        return result


if __name__ == '__main__':
    sys.exit(main())
