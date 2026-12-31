"""Read the OpenNV load order into an isolated save or flight test."""
import os
from pathlib import Path
import shutil

import flat_game as flat

HOME = Path('D:/TTWVR/Filthy Flashlight')
PROFILE = HOME / 'profiles/OpenNV'
STEREO = 'TTWVR 1.3.1'


def safe_child(folder, name):
    path = folder / name
    if not name or name in ('.', '..') or Path(name).name != name or path.parent != folder:
        raise ValueError(f'Invalid mod name {name!r}')
    return path


def active(rows):
    if [r[1:] for r in rows if r[1:] == STEREO] != [STEREO]:
        raise ValueError('Expected one pinned TTWVR entry')
    names = [r[1:] for r in rows if r.startswith('+') and r[1:] != STEREO]
    if len(set(n.casefold() for n in names)) != len(names):
        raise ValueError('Duplicate enabled mod')
    if 'TTWVR LOD Medium' not in names:
        raise ValueError('The flight profile requires the same distant land')
    return names


def private_copy(source, destination):
    """Native settings, DLLs and scripts are local. Bulk game data stays read-only."""
    destination.mkdir()
    for item in source.iterdir():
        target = destination / item.name
        if item.is_dir() and item.name.casefold() in ('nvse', 'config', 'mcm', 'uio'):
            shutil.copytree(item, target)
        elif item.is_dir():
            flat.link(target, item)
        elif item.suffix.casefold() in ('.esm', '.esp', '.bsa'):
            target.hardlink_to(item)
        else:
            shutil.copy2(item, target)


def stage(root, hall, mods, trial):
    if (not trial.BUNDLE and not trial.TOTALS) or not trial.FAR or flat.HOME != root / 'organizer' or flat.HOME.exists():
        raise ValueError('A fresh combined-mod simulation is required')
    profile = flat.HOME / 'profiles/ttw'
    folder = flat.HOME / 'mods'
    for path in (folder, profile / 'saves'):
        path.mkdir(parents=True)
    for file in ('usvfs_x64.dll', 'usvfs_x86.dll', 'usvfs_proxy_x64.exe', 'usvfs_proxy_x86.exe'):
        shutil.copyfile(flat.REAL / file, flat.HOME / file)
    rows = (PROFILE / 'modlist.txt').read_text(encoding='utf-8-sig').splitlines()
    names = active(rows)
    for name in names:
        source = safe_child(HOME / 'mods', name)
        if (source / 'NVSE/Plugins/TTWVR.dll').exists():
            raise ValueError('Another VR installation in the active profile')
        private_copy(source, safe_child(folder, name))
    shutil.copytree(HOME / 'overwrite', flat.HOME / 'overwrite')
    if (flat.HOME / 'overwrite/NVSE/Plugins/TTWVR.dll').exists():
        raise ValueError('Unexpected extra renderer')
    # The controller and quest-greeting helper add no ESM/ESP. Retain all
    # player mods, including native components, across both modes.
    extra = ['Wire']
    if os.environ.get('FC_HEADSET_PARTS'):
        import headset_parts
        source = Path(os.environ['FC_HEADSET_PARTS'])
        expected = headset_parts.verify_profile(source, [folder / name for name in names], flat.HOME / 'overwrite')
        destination = folder / headset_parts.FOLDER
        if headset_parts.stage(source, destination) != expected:
            raise RuntimeError('Unexpected headset compatibility build')
        print('Fly companion', expected, flush=True)
        names.insert(0, headset_parts.FOLDER)
    if trial.SMOOTH:
        extra.append('Smooth Land')
    if not os.environ.get('FC_ROUND_TRIP'):
        extra.append('Stream')
    if trial.RENDERER:
        import hashlib
        dll = Path('NVSE/Plugins/TTWVR.dll')
        if hashlib.sha256((mods[STEREO] / dll).read_bytes()).digest() != hashlib.sha256(
                (HOME / 'mods' / STEREO / dll).read_bytes()).digest():
            raise ValueError('The installed TTWVR version differs from the private renderer')
        extra.append(STEREO)
    for name in extra:
        flat.link(folder / name, mods[name])
    script = Path('NVSE/user_defined_functions/FCVault/Gifts.txt')
    (folder / 'Test' / script.parent).mkdir(parents=True)
    shutil.copyfile(hall / script, folder / 'Test' / script)
    (profile / 'modlist.txt').write_text(''.join('+' + name + '\n' for name in ['Test', *extra, *names]),
                                         encoding='utf-8')
    for file in ('loadorder.txt', 'plugins.txt'):
        shutil.copyfile(PROFILE / file, profile / file)
    wishes = [('SLocalSavePath', '__MO_Saves\\\\'), ('bMusicEnabled', 0), ('fDefaultMasterVolume', 0),
              ('fMainMenuMusicVolume', 0), ('fDefaultRadioVolume', 0), *trial.WISHES]
    flat.settings(PROFILE, profile, trial.DISPLAY, wishes)
    print('Fly loadout OpenNV', len(names), 'enabled mods plus diagnostic hooks and renderer',
          len((profile / 'loadorder.txt').read_text(encoding='utf-8-sig').splitlines()), 'load-order lines', flush=True)
    return profile
