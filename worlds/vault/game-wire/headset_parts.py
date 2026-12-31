"""Stage only matching local headset plugins. The original mod still supplies its settings and assets."""
from hashlib import sha256
from pathlib import Path
import shutil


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


def verify_loaded(root, modules):
    for file in plugins(root):
        matches = [m for m in modules if m['name'].casefold() == file.name.casefold()]
        if len(matches) != 1 or not matches[0].get('path') or not file.samefile(matches[0]['path']):
            raise RuntimeError(f'Wrong headset library for {file.name}')
    return digest(root)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='headset-parts build from the companion project')
    parser.add_argument('mods', type=Path, help='local build slot mods directory')
    args = parser.parse_args()
    target = args.mods.resolve(strict=True) / FOLDER
    print(stage(args.source.resolve(strict=True), target), target)
