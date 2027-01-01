"""Exercise private Direct3D display/recording and Reset with concurrent managed uploads."""
import argparse
import ctypes
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from measure import HERE, LOCAL, WIRE


def check_headroom():
    # The larger run holds 4.125 GiB of managed texture data and explicitly
    # requests GPU uploads. Reject memory pressure before creating a device.
    class Status(ctypes.Structure):
        _fields_ = [('size', ctypes.c_uint32), ('load', ctypes.c_uint32),
                    ('total', ctypes.c_uint64), ('physical', ctypes.c_uint64),
                    ('limit', ctypes.c_uint64), ('available', ctypes.c_uint64),
                    ('rest', ctypes.c_uint64 * 3)]
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        raise RuntimeError('Use a 64-bit controller for the optional large check')
    memory = Status(ctypes.sizeof(Status))
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise ctypes.WinError()
    gpu = subprocess.check_output(['nvidia-smi', '--query-gpu=memory.free',
                                   '--format=csv,noheader,nounits'], text=True)
    if memory.physical < 8 << 30 or memory.available < 12 << 30 or min(map(int, gpu.split())) < 6500:
        raise RuntimeError('Insufficient free RAM, commit or graphics memory for the large check')


def check_stress(camera, root, label, environment, large):
    sys.path.insert(0, str(WIRE))
    from flight_trace import read
    work = root / label
    work.mkdir()
    env = dict(environment, OPENNV_WIRE=str(work), FC_PRIVATE_WIRE='1', FC_FLIGHT_TRACE='1')
    mib = 4224 if large else 160
    if large:
        check_headroom()
    args = ['--large'] if large else []
    with subprocess.Popen([camera.build / 'present_test.exe', *args], cwd=root, env=env, stdout=subprocess.PIPE,
                          text=True, creationflags=subprocess.CREATE_NO_WINDOW) as test:
        try:
            output, _ = test.communicate(timeout=40)
        except subprocess.TimeoutExpired:
            test.kill()
            test.wait()
            raise
        if test.returncode or f'9 textured readbacks, {mib} MiB verified twice' not in output:
            raise RuntimeError(f'Synthetic graphics check failed at stage {test.returncode}: {output}')
        print(output.strip(), flush=True)
        spans = list(read(work / 'dxvk.events', test.pid, 0., float('inf')))
    if sum(e.label == 'Present' for e in spans) != 270:
        raise ValueError('Missed a synthetic present')
    retries = sum(e.label == 'RetryTextureLock' for e in spans)
    if not large and not retries:
        raise ValueError('The synthetic x86 address pressure did not exercise lock recovery')
    print('Texture lock recoveries attempted', retries, flush=True)
    peaks = {}
    for name in ('TextureAllocated', 'TextureUsed', 'TextureMapped', 'TextureViews'):
        values = [e.detail for e in spans if e.label == name]
        if len(values) != 17:
            raise ValueError(f'Missing x86 texture measurements for {name}')
        peaks[name] = max(values)
    print('Synthetic texture peaks in bytes', peaks, flush=True)
    if not (0 < peaks['TextureMapped'] <= peaks['TextureViews'] < 160 << 20
            and mib << 20 <= peaks['TextureUsed'] <= peaks['TextureAllocated']):
        raise ValueError('Did not exercise mapping a subset of the live textures')
    return peaks['TextureAllocated'], int(re.search(r'models take (-?\d+) MiB', output)[1])


def worker(booth, dll, large):
    booth.guard()
    import camera
    camera.build = HERE.parents[2] / 'local/flat-capture/build'
    root = dll.parent
    if root.parent != LOCAL or not root.name.startswith('opennv-present-') or dll.name != 'FCGraphics.dll':
        raise ValueError('Expected a temporary graphics layer')
    os.environ.update(FC_DIRECT3D=str(dll), FC_UNPACED='1', DXVK_LOG_PATH=str(root),
                      DXVK_SHADER_CACHE_PATH=str(root), DXVK_CONFIG='d3d9.maxFrameRate = 90; d3d9.openNvWaitOutsideLock = True')
    camera.probe()
    reserved = []
    models = []
    for packing, unlock in ((False, False), (True, False), (True, True)):
        booth.guard()
        options = [f'd3d9.openNvWaitOutsideLock = {unlock}', f'd3d9.openNvTexturePacking = {packing}',
                   f'd3d9.openNvBufferFiles = {packing}']
        env = dict(os.environ, DXVK_CONFIG='; '.join(['d3d9.maxFrameRate = 90', *options]))
        print('Texture packing', packing, 'wait outside device lock', unlock, flush=True)
        textures, taken = check_stress(camera, root, f'{packing}-{unlock}', env, large)
        reserved.append(textures)
        models.append(taken)
        config = (root / 'present_test_d3d9.log').read_text(errors='replace')
        if any(flag not in config for flag in options) or 'OpenNV flat' not in config or 'err:' in config:
            raise ValueError('Unexpected DXVK configuration or graphics error')
    if max(reserved[1:]) >= reserved[0]:
        raise ValueError('Texture packing failed to reduce backing allocations')
    if models[0] < 100 or max(models[1:]) > 40:
        raise ValueError(f'Models in files did not free the address space: {models}')
    print('Backing bytes saved', reserved[0] - max(reserved[1:]), flush=True)
    booth.guard()
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dll', type=Path)
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--large', action='store_true')
    args = parser.parse_args()
    sys.path.insert(0, str(LOCAL / 'cast-runtime/tools/OpenNV.FlatCapture'))
    import flat_desktop as booth
    dll = args.dll.resolve(strict=True)
    if args.worker:
        return worker(booth, dll, args.large)
    if not (HERE.parents[2] / 'local/flat-capture/build/present_test.exe').is_file():
        parser.error('Build with test.cmd first')
    with tempfile.TemporaryDirectory(dir=LOCAL, prefix='opennv-present-') as scratch:
        booth.qa = Path(scratch)
        target = booth.qa / 'FCGraphics.dll'
        shutil.copyfile(dll, target)
        extra = ['--large'] if args.large else []
        result = booth.launch([sys.executable, '-B', '-u', Path(__file__).resolve(), target, '--worker', *extra], True)
        log = booth.qa / 'desktop-test.log'
        if log.is_file():
            print(log.read_text(errors='replace')[-3000:])
        return result


if __name__ == '__main__':
    sys.exit(main())
