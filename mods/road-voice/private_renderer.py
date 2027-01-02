"""Optional 1.3.1 renderer for the disposable private wire worker.

Running this file only checks the renderer's files and the simulator. The caller owns the
private temporary directory and process lifetime. Never start a game here.
"""
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat


LOCAL = Path('D:/code/OpenNV/local')
SIM = Path('D:/code/ttwvr-seated-controls/xrsim')
RELEASE = LOCAL / 'ttwvr-1.3.1'                      # the release's files, unpacked, in our own folder
TREE = '6e3c274132e11cd0053373b2efc7652b9706346913c7772afa4f4a09e8edf65a'
PLUGIN = 'NVSE/Plugins/TTWVR'
INI = PLUGIN + '/TTWVR.ini'
CHECKS = {
    PLUGIN + '.dll': '08d04824c55be265f0cc062180d0e3121e2d312826588b35711b3c58deff7908',
    PLUGIN + '/ttwvr_rt_host.exe': 'ddf880614d90a5be9c9268261b4550201dddb00780ebe45f1c8ca879e695c27a',
    PLUGIN + '/ttwvr_dlss_host.exe': 'c9ee309282cf8a5da33999d11d493e24993e0cbeb6470e843ff52547224791e0',
}
RUNTIME = '7d62234b9d8752cdfd3006d42f8d6536bc758cfcd3d81f9b55674f6bec84c4c7'
SIMULATOR = '56b4416b7cba58c04dd948d5b85b2dbe9431962d471bcd799f47f94e807e7974'
DISPLAY = (2944, 2208)
WISHES = (('bMultiThreadAudio', 0), ('bFull Screen', 1), ('iPresentInterval', 0))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def independent(path, *, file=False):
    """Check every existing ancestor before opening a local input or worker folder."""
    require(path.is_absolute() and '..' not in path.parts and
            re.fullmatch('[A-Za-z]:', path.drive), 'Not an absolute local path')
    for item in (*reversed(path.parents), path):
        info = item.lstat()
        require(not (info.st_file_attributes & (stat.FILE_ATTRIBUTE_REPARSE_POINT |
                                                stat.FILE_ATTRIBUTE_OFFLINE)),
                'Linked or offline path refused')
        if item == path and file:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                    'Expected a single independent file')
        else:
            require(stat.S_ISDIR(info.st_mode), 'Expected a local directory')
    return path


def digest(stream):
    checksum = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        checksum.update(chunk)
    return checksum.hexdigest()


def simulator():
    manifest = independent(SIM / 'runtime.json', file=True)
    with manifest.open('rb') as source:
        require(digest(source) == RUNTIME, 'Unexpected project simulator manifest')
        source.seek(0)
        runtime = json.load(source)['runtime']
    require(runtime == {'name': 'bvr-xrsim', 'library_path': r'build\bvr_xrsim32.dll'},
            'Wrong simulator selection')
    library = independent(SIM / 'build/bvr_xrsim32.dll', file=True)
    with library.open('rb') as source:
        require(digest(source) == SIMULATOR, 'Unexpected 32-bit simulator build')
    return manifest


def tree(folder):
    """The release's files with one checksum over all their names and contents. Its settings file is ours to change and not part of it."""
    checksum, files = hashlib.sha256(), []
    for path in sorted(p for p in independent(folder).rglob('*') if not p.is_dir()):
        name = independent(path, file=True).relative_to(folder).as_posix()
        files.append(name)
        if name != INI:
            with path.open('rb') as handle:
                checksum.update(f'{name} {digest(handle)}\n'.encode())
    return checksum.hexdigest(), files


def settings(raw, tracing):
    """Only the disposable copy is changed. Voice input and synthetic frames stay off."""
    wanted = {'Ray Tracing': 'On' if tracing else 'Off', 'Frame Gen': 'Off',
              'Fov Render': '100%', 'Resolution': '100%', 'Upscaler Level': 'Quality',
              'Upscaler': 'DLSS', 'Voice': 'Off', 'Camera Tracking': 'Off'}
    text = raw.decode('cp1252')
    for name, value in wanted.items():
        text, count = re.subn(r'(?im)^[ \t]*' + re.escape(name) + r'[ \t]*=[^\r\n]*',
                              f'{name}={value}', text)
        require(count == 1, f'Unexpected setting count for {name}')
    return text.encode('cp1252')


def verified(tracing=True):
    """The names of the release's files, our settings for it and the simulator, all checked."""
    require(type(tracing) is bool, 'Expected an explicit ray-tracing switch')
    runtime = simulator()
    checksum, files = tree(RELEASE)
    for name, expected in CHECKS.items():
        with independent(RELEASE / name, file=True).open('rb') as handle:
            require(digest(handle) == expected, 'Unexpected renderer component')
    require(checksum == TREE, 'The files of TTWVR 1.3.1 have changed')
    return files, settings((RELEASE / INI).read_bytes(), tracing), runtime


def worker(root):
    root = Path(root)
    require(root.parent == LOCAL and re.fullmatch(r'private-wire-[\w-]+', root.name),
            'Requires a disposable private wire worker')
    for name in ('in', 'out'):
        independent(root / 'wire' / name)
    return root


def _materialize(files, config, folder):
    """One copy of each checked file, and no replacements."""
    folder.mkdir()
    for name in files:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as target:
            if name == INI:
                target.write(config)
                continue
            with (RELEASE / name).open('rb') as source:
                shutil.copyfileobj(source, target, 1024 * 1024)
            require(target.tell() == (RELEASE / name).stat().st_size, 'Incomplete private renderer file')


def prepare(root, *, tracing=True):
    """Call from trial.prepare(root), before creation of the disposable organizer."""
    root = worker(root)
    destination, session = root / 'renderer', root / 'wire/xr'
    require(not (root / 'organizer').exists() and len(str(session)) < 180,
            'Expected a fresh private session')
    files, config, runtime = verified(tracing)
    session.mkdir()
    _materialize(files, config, destination)
    env = dict(XR_RUNTIME_JSON=str(runtime), BVR_XRSIM_DIR=str(session),
               SEATED_TEST_DIR=str(session), SC_TEST_ISOLATE_BODY='1',
               XR_API_LAYER_PATH='', XR_ENABLE_API_LAYERS='')
    return {'TTWVR 1.3.1': destination}, env


def child_environment(inherited, simulator_env):
    """Return a launch dictionary. Neither this process nor the machine is reconfigured."""
    excluded = {'FC_XRSIM_DELIVERY', *(key.upper() for key in simulator_env)}
    result = {key: value for key, value in inherited.items() if key.upper() not in excluded}
    result.update(simulator_env)
    return result


def seed_native(overlay):
    """Call after the wire launcher creates its empty native overlay, before USVFS maps it."""
    overlay = Path(overlay)
    root = worker(overlay.parents[2])
    require(overlay == root / 'organizer/native/FalloutNV', 'Unexpected native overlay')
    independent(root / 'renderer' / INI, file=True)
    independent(root / 'wire/xr')
    require(not any(independent(overlay).iterdir()), 'Expected empty native overlay')
    for name in ('TTWVR.state', 'TTWVR.log', 'TTWVR-prev.log', 'NVVR-cmd.txt'):
        with (overlay / name).open('xb'):
            pass


if __name__ == '__main__':
    print(f'Verified TTWVR 1.3.1 and project x86 simulator, {len(verified()[0])} files planned.')
    print('Read only. No files staged. Live renderer not proven.')
