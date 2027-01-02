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


def player_copy(folder):
    """The mods of an installed playtest in its own order. The trial brings the first two itself, in the same build."""
    rows = (folder / 'profile/modlist.txt').read_text(encoding='utf-8-sig').splitlines()
    names = [row[1:] for row in rows if row.startswith('+')]
    if names[:2] != ['OpenNV Smooth Land', 'OpenNV Headset Compatibility'] or STEREO in names:
        raise ValueError('Unexpected order in the playtest')
    return names[2:]


def newest_save(folder):
    """The newest save and what belongs to it."""
    last = max(folder.glob('*.fos'), key=lambda file: file.stat().st_mtime)
    return [file for file in (last, last.with_suffix('.nvse')) if file.is_file()]


def added_mod(source, folder, profile):
    """One more mod on top of the player's own, last in the order, tried before it goes into their copy."""
    plugins = sorted(file.name for file in source.glob('*.esp'))
    name = 'Added ' + source.name
    private_copy(source, safe_child(folder, name))
    for order in ('loadorder.txt', 'plugins.txt'):
        lines = (profile / order).read_text(encoding='utf-8-sig').splitlines()
        if not plugins or {line.casefold() for line in lines} & {plugin.casefold() for plugin in plugins}:
            raise ValueError('Expected a mod with plugins that the player does not have yet')
        (profile / order).write_text('\n'.join([*lines, *plugins]) + '\n', encoding='utf-8')
    print('Added mod', source.name, plugins, flush=True)
    return name


def private_copy(source, destination):
    """Native settings, DLLs and scripts are local. Bulk game data stays read-only."""
    destination.mkdir()
    for item in source.iterdir():
        target = destination / item.name
        if item.is_dir() and item.name.casefold() in ('nvse', 'config', 'mcm', 'uio'):
            # These are private writable copies. Preserving a source's Windows
            # read-only attribute also prevents cleanup after a failed launch.
            shutil.copytree(item, target, copy_function=shutil.copyfile)
        elif item.is_dir():
            flat.link(target, item)
        elif item.suffix.casefold() in ('.esm', '.esp', '.bsa'):
            target.hardlink_to(item)
        else:
            shutil.copyfile(item, target)


def stage(root, hall, mods, trial):
    if (not trial.BUNDLE and not trial.TOTALS) or not trial.FAR or flat.HOME != root / 'organizer' or flat.HOME.exists():
        raise ValueError('A fresh combined-mod simulation is required')
    profile = flat.HOME / 'profiles/ttw'
    folder = flat.HOME / 'mods'
    for path in (folder, profile / 'saves'):
        path.mkdir(parents=True)
    for file in ('usvfs_x64.dll', 'usvfs_x86.dll', 'usvfs_proxy_x64.exe', 'usvfs_proxy_x86.exe'):
        shutil.copyfile(flat.REAL / file, flat.HOME / file)
    home, origin = HOME, PROFILE
    if theirs := os.environ.get('FC_PLAYER_COPY'):
        home, origin = Path(theirs), Path(theirs) / 'profile'
        names = player_copy(home)
        for file in newest_save(origin / 'saves'):
            shutil.copyfile(file, profile / 'saves' / file.name)
    else:
        names = active((PROFILE / 'modlist.txt').read_text(encoding='utf-8-sig').splitlines())
    for name in names:
        source = safe_child(home / 'mods', name)
        if (source / 'NVSE/Plugins/TTWVR.dll').exists():
            raise ValueError('Another VR installation in the active profile')
        private_copy(source, safe_child(folder, name))
    shutil.copytree(home / 'overwrite', flat.HOME / 'overwrite', copy_function=shutil.copyfile)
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
    opening = os.environ.get('FC_PLAYER_OPENING') == '1'
    if not os.environ.get('FC_ROUND_TRIP') and not opening:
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
    if not opening:
        script = Path('NVSE/user_defined_functions/FCVault/Gifts.txt')
        (folder / 'Test' / script.parent).mkdir(parents=True)
        shutil.copyfile(hall / script, folder / 'Test' / script)
        extra.insert(0, 'Test')
    for file in ('loadorder.txt', 'plugins.txt'):
        shutil.copyfile(origin / file, profile / file)
    if theirs and os.environ.get('ADDED_MOD'):
        names.insert(0, added_mod(Path(os.environ['ADDED_MOD']).resolve(strict=True), folder, profile))
    import ordered_plugins
    layers = [flat.HOME / 'overwrite', *(folder / n for n in [*extra, *names]), root / 'game/Data']
    if ordered_plugins.stage(profile, layers, folder / ordered_plugins.FOLDER):
        extra.insert(0, ordered_plugins.FOLDER)
    (profile / 'modlist.txt').write_text(''.join('+' + name + '\n' for name in [*extra, *names]),
                                         encoding='utf-8')
    wishes = [('SLocalSavePath', '__MO_Saves\\\\'), ('bMusicEnabled', 0), ('fDefaultMasterVolume', 0),
              ('fMainMenuMusicVolume', 0), ('fDefaultRadioVolume', 0), *trial.WISHES]
    flat.settings(origin, profile, trial.DISPLAY, wishes)
    if look := os.environ.get('FC_PLAYER_LOOK'):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'flat-dxvk'))
        import flat_options
        modes = [mode for mode in os.environ.get('FC_LIGHT_MODES', '').split() if os.environ.get('FC_LIGHT_VIEWS')]
        traced = bool(modes) and all(mode.lstrip('-').isdigit() and int(mode) >= 2 for mode in modes)       # as the player's ray light entry
        for file in flat.SETTINGS[:3]:
            ini = profile / file
            ini.write_text(flat_options.edit(ini.read_text(encoding='cp1252'), flat_options.wishes(look, traced)),
                           encoding='cp1252')
        print('Fly picture preset', look, flush=True)
    print('Fly loadout OpenNV', len(names), 'enabled mods plus diagnostic hooks and renderer',
          len((profile / 'loadorder.txt').read_text(encoding='utf-8-sig').splitlines()), 'load-order lines', flush=True)
    return profile
