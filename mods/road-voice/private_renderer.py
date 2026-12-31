"""Optional 1.3.1 renderer for the disposable private wire worker.

Running this file only checks the archive and simulator. The caller owns the
private temporary directory and process lifetime. Never start a game here.
"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
from zipfile import ZipFile


LOCAL = Path('D:/code/OpenNV/local')
SIM = Path('D:/code/ttwvr-seated-controls/xrsim')
ARCHIVE = 'TTWVR (16).zip'
RELEASE = '70e414b01e25715265904179c58d7fdabeb3a730bddf857ab0086ec8d87b4c24'
SIZE, COUNT = 656227218, 1086
PLUGIN = 'NVSE/Plugins/TTWVR'
INI = PLUGIN + '/TTWVR.ini'
CHECKS = {
    PLUGIN + '.dll': '08d04824c55be265f0cc062180d0e3121e2d312826588b35711b3c58deff7908',
    PLUGIN + '/ttwvr_rt_host.exe': 'ddf880614d90a5be9c9268261b4550201dddb00780ebe45f1c8ca879e695c27a',
    PLUGIN + '/ttwvr_dlss_host.exe': 'c9ee309282cf8a5da33999d11d493e24993e0cbeb6470e843ff52547224791e0',
}
RUNTIME = '7d62234b9d8752cdfd3006d42f8d6536bc758cfcd3d81f9b55674f6bec84c4c7'
SIMULATOR = 'cfc48399d8b27d3f75d9e2a7a798140748efccbe9e28a10f79b6a1e6367ce2d5'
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


def members(archive):
    """Conservative Windows names and the release's exact directory structure."""
    entries = archive.infolist()
    require(len(entries) == COUNT and sum(item.file_size for item in entries) == SIZE,
            'Unexpected distribution dimensions')
    seen = set()
    for item in entries:
        path = item.filename
        clean = path.removesuffix('/')
        pieces = clean.split('/')
        require(path == item.orig_filename and not item.flag_bits & 1 and
                not stat.S_ISLNK(item.external_attr >> 16) and
                not item.external_attr & stat.FILE_ATTRIBUTE_REPARSE_POINT and
                not re.search(r'[\\:<>"|?*\x00-\x1f]', clean) and
                all(part and not part.endswith((' ', '.')) and not PureWindowsPath(part).is_reserved()
                    for part in pieces), 'Unsafe archive member')
        key = clean.casefold()
        require(key not in seen, 'Ambiguous archive member')
        seen.add(key)
        require(path in ('meta.ini', 'music/') or
                path.startswith(('NVSE/', 'menus/', 'meshes/', 'textures/')),
                'Unexpected distribution folder')
    return [item for item in entries if not item.is_dir() and item.filename != 'meta.ini']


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


@contextmanager
def verified(tracing=True):
    """Hash before opening the central directory. Keep the same file handle throughout."""
    require(type(tracing) is bool, 'Expected an explicit ray-tracing switch')
    runtime = simulator()
    source = independent(Path.home() / 'Downloads' / ARCHIVE, file=True)
    with source.open('rb') as stream:
        require(digest(stream) == RELEASE, 'Not the verified TTWVR 1.3.1 distribution')
        stream.seek(0)
        with ZipFile(stream) as archive:
            entries = members(archive)
            versions = [line for line in archive.read('meta.ini').splitlines()
                        if line.lower().startswith(b'version=')]
            require(versions == [b'version=1.3.1'], 'Unexpected renderer version')
            for name, expected in CHECKS.items():
                with archive.open(name) as handle:
                    require(digest(handle) == expected, 'Unexpected renderer component')
            config = settings(archive.read(INI), tracing)
            yield archive, entries, config, runtime


def worker(root):
    root = Path(root)
    require(root.parent == LOCAL and re.fullmatch(r'private-wire-[\w-]+', root.name),
            'Requires a disposable private wire worker')
    for name in ('in', 'out'):
        independent(root / 'wire' / name)
    return root


def _materialize(archive, entries, config, folder):
    """One copy of each verified runtime input, no saved archive and no replacements."""
    folder.mkdir()
    for item in entries:
        path = folder / item.filename
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as target:
            if item.filename == INI:
                target.write(config)
            else:
                with archive.open(item) as source:
                    shutil.copyfileobj(source, target, 1024 * 1024)
                require(target.tell() == item.file_size, 'Incomplete private renderer file')


def prepare(root, *, tracing=True):
    """Call from trial.prepare(root), before creation of the disposable organizer."""
    root = worker(root)
    destination, session = root / 'renderer', root / 'wire/xr'
    require(not (root / 'organizer').exists() and len(str(session)) < 180,
            'Expected a fresh private session')
    with verified(tracing) as (archive, entries, config, runtime):
        session.mkdir()
        _materialize(archive, entries, config, destination)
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
    with verified() as (_, files, _, _):
        print(f'Verified TTWVR 1.3.1 and project x86 simulator, {len(files)} files planned.')
        print('Read only. No files staged. Live renderer not proven.')
