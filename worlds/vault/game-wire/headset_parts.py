"""Stage only matching local headset plugins. The original mod still supplies its settings and assets."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct


PARTS = ('FilthyCasualEnclave', 'FilthyCasualPool', 'FilthyCasualSettlements', 'FilthyCasualVehicles',
         'FilthyFieldComfort', 'SeatedControls')
FOLDER = 'OpenNV Headset Compatibility'


def plugins(root):
    return [root / 'NVSE/Plugins' / (part + '.dll') for part in PARTS]


def digest(root):
    values = sha256()
    for file in plugins(root):
        values.update(sha256(file.read_bytes()).digest())
    return values.hexdigest()


def stage(source, destination):
    """Build a new six-DLL overlay. Never bring in the companion project's simulated host."""
    expected = digest(source)
    destination.mkdir(parents=True, exist_ok=False)
    try:
        (destination / 'NVSE/Plugins').mkdir(parents=True)
        for src, dst in zip(plugins(source), plugins(destination), strict=True):
            shutil.copyfile(src, dst)
        if expected != digest(destination):
            raise ValueError('Headset binaries changed during staging')
    except BaseException:
        shutil.rmtree(destination)
        raise
    return expected


def verify_profile(source, layers, overwrite):
    for file in plugins(source):
        relative = file.relative_to(source)
        if (overwrite / relative).exists() or not any((mod / relative).is_file() for mod in layers):
            raise RuntimeError(f'Expected a compatible existing profile for {file.name}')
    return digest(source)


def image_matches(file, module, read_header):
    # USVFS reports the in-game path even to an outside module enumeration.
    # Match the complete PE header, including linker stamp and section table.
    with file.open('rb') as dll:
        head = dll.read(4096)
    if len(head) < 64 or head[:2] != b'MZ':
        return False
    nt = struct.unpack_from('<I', head, 60)[0]
    if nt + 88 > len(head) or head[nt:nt+6] != b'PE\0\0\x4c\x01':
        return False
    image, size = struct.unpack_from('<II', head, nt+80)
    if image != module.get('size') or not nt+88 <= size <= len(head):
        raise RuntimeError(f'Unexpected {file.name} image size {module.get("size")}, expected {image}')
    got = read_header(module['base'], size)
    # The WOW64 loader can replace ImageBase with its actual ASLR address.
    # This is the only mutable field. Accept the preferred or observed base.
    if len(got) == size and struct.unpack_from('<I', got, nt+52)[0] == module['base']:
        got = got[:nt+52] + head[nt+52:nt+56] + got[nt+56:]
    if got != head[:size]:
        delta = [n - nt for n, (a, b) in enumerate(zip(got, head)) if a != b]
        raise RuntimeError(f'Different {file.name} linker metadata at header offsets {delta[:12]}')
    return True


def verify_loaded(root, modules, game=None, read_header=None):
    for file in plugins(root):
        matches = [m for m in modules if m['name'].casefold() == file.name.casefold()]
        if len(matches) != 1 or not matches[0].get('path'):
            raise RuntimeError(f'Missing or duplicate companion {file.name}')
        path = Path(matches[0]['path'])
        if path.is_file() and file.samefile(path):
            continue
        if (not game or path != game / 'Data' / file.relative_to(root) or not read_header
                or path.exists() or not image_matches(file, matches[0], read_header)):
            raise RuntimeError(f'Wrong headset library for {file.name}, '
                               f'physical file {path.exists()}, virtual path {game and path == game / "Data" / file.relative_to(root)}')
    return digest(root)


def verify_private(root, modules, game, observer, session):
    if session['mode'] != 'observe' or not any(
            m.get('path') and Path(m['path']) == game / 'FalloutNV.exe' for m in modules):
        raise RuntimeError('Expected the observed private game')

    def header(address, size):
        result = observer.ask('tools/call', dict(name='process_read',
                              arguments=dict(session_id=session['session_id'], addr=hex(address), size=size)))
        if result.get('isError'):
            raise RuntimeError('Observer could not read the companion image header')
        reply = json.loads(result['content'][0]['text'])
        if reply.get('error') or reply['va'] != address or reply['bytes_read'] != size:
            raise RuntimeError('Short companion header read')
        return bytes(reply['bytes'])

    return verify_loaded(root, modules, game, header)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='headset-parts build from the companion project')
    parser.add_argument('mods', type=Path, help='local build slot mods directory')
    args = parser.parse_args()
    target = args.mods.resolve(strict=True) / FOLDER
    print(stage(args.source.resolve(strict=True), target), target)
