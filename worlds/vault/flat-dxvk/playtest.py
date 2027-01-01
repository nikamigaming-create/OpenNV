"""Install or verify a local TTW playtest. Only --play opens the owner's game."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

from flat_options import Options, SIZES, edit, wishes
import OpenNVGraphics as graphics

HERE = Path(__file__).resolve().parent
INSTALLED = HERE.name == 'launcher'
SMOOTH = 'OpenNV Smooth Land'
MANIFEST = 'opennv-player.json'
SETTINGS = Path('NVSE/Plugins/OpenNVSmoothLand.ini')
ENTRY = 'Play TTW 4K.cmd'
RAY_ENTRY = 'Play TTW 4K - Ray tracing.cmd'
ORDERS = ('plugins.txt', 'loadorder.txt')


def expect(ok, message):
    if not ok:
        raise RuntimeError(message)


def checked(folder, path):
    if not path.is_relative_to(folder) or path.resolve() != path:
        raise ValueError(f'Unexpected folder redirection for {path.name}')
    return path


def rows(path):
    return [v for v in path.read_text(encoding='utf-8-sig').splitlines() if v and not v.startswith('#')]


def check_orders(profile, masters):
    names = rows(profile / ORDERS[0])
    expect(names == rows(profile / ORDERS[1]), 'Active plugins and load order differ')
    expect(names[:len(masters)] == list(masters), 'Expected New Vegas, Fallout 3, DLC and TTW masters')
    expect(len({name.casefold() for name in names}) == len(names), 'Duplicate plugin')
    for name in names:
        expect(Path(name).name == name and Path(name).suffix.lower() in ('.esp', '.esm'),
               'Unexpected plugin name')
    return names


def update_file(path, text):
    original = path.read_text(encoding='cp1252')
    if text != original:
        tmp = path.with_suffix('.opennv-tmp')
        with tmp.open('x', encoding='cp1252') as writer:
            writer.write(text)
        tmp.replace(path)


def restore_then_edit(current, original, options):
    # Only graphics keys under Flat.ini control are reset when switching presets.
    # Leave the user's other game settings intact.
    reset = []
    for key, _ in wishes('quality'):
        values = re.findall(rf'(?im)^{re.escape(key)}[ \t]*=([^\r\n]*)', original)
        if values and len(set(values)) == 1:
            reset.append((key, values[0]))
    return edit(current, (*reset, *options.display()))


def configure(player, options, ini_files):
    profile = player / 'profile'
    settings = checked(player, profile / 'settings.ini').read_text(encoding='cp1252')
    expect({'LocalSaves=true', 'LocalSettings=true'} <= set(settings.splitlines()), 'Expected local saves and settings')
    values = {}
    for name in ini_files:
        path = checked(player, profile / name)
        original = checked(player, player / 'initial' / name).read_text(encoding='cp1252')
        values[path] = restore_then_edit(path.read_text(encoding='cp1252'), original, options)
    text = '\n'.join(values.values())
    def entries(key):
        return {s.strip().rstrip('\\').lower() for s in re.findall(rf'(?im)^{re.escape(key)}\s*=(.*)$', text)}
    expect(entries('SLocalSavePath') == {'__mo_saves'}, 'Save path outside the isolated profile')
    for key in ('iSize W', 'iSize H', 'bFull Screen', 'iPresentInterval'):
        expect(entries(key) == {str(dict(options.display())[key])}, f'Wrong {key} in player profile')
    for path, value in values.items():
        update_file(path, value)


def scripts(destination):
    source = HERE.parent
    for file in (HERE / 'playtest.py', HERE / 'flat_options.py', HERE / 'OpenNVGraphics.py',
                 source / 'game-wire/headset_parts.py', source / 'game-wire/profile_trial.py',
                 source / 'game-wire/ordered_plugins.py',
                 source / 'player_overlay.py', HERE / 'player.sh'):
        shutil.copyfile(file, destination / 'launcher' / file.name)
    shutil.copyfile(HERE / ENTRY, destination / ENTRY)
    if (destination / 'lighting/ray.json').is_file():
        shutil.copyfile(HERE / RAY_ENTRY, destination / RAY_ENTRY)


def replace_folder(target, files):
    """Put a complete new folder in place of the old one. Whatever fails on the way, the old one stays or comes back."""
    with tempfile.TemporaryDirectory(dir=target.parent, prefix='install-') as staging:
        new, old = Path(staging) / 'new', Path(staging) / 'old'
        for name, file in files.items():
            (new / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, new / name)
        if target.exists():
            target.rename(old)
        try:
            new.rename(target)
        except OSError:
            if old.exists():
                old.rename(target)
            raise


def mod_files(player, mod):
    """The files of the new mod, but the settings that the player has changed since the last install."""
    files = {file.relative_to(mod): file for file in mod.rglob('*') if file.is_file()}
    theirs = player / 'mods' / SMOOTH / SETTINGS
    shipped = json.loads((player / MANIFEST).read_text(encoding='utf-8')).get('settings')
    if shipped and theirs.is_file() and graphics.digest(theirs) != shipped:
        files[SETTINGS] = theirs
        print('Kept the changed settings in', theirs.name, flush=True)
    return files


def note_settings(player, mod):
    """Remember how the settings came, to know later whether the player changed them."""
    receipt = json.loads((player / MANIFEST).read_text(encoding='utf-8'))
    receipt['settings'] = graphics.digest(mod / SETTINGS)
    (player / MANIFEST).write_text(json.dumps(receipt, indent=2), encoding='utf-8')


def install_lighting(player, source, mod=None):
    """Publish a complete light build, and the matching mod if one is given. Settings and saves stay."""
    expect(not INSTALLED and (player / MANIFEST).is_file(), 'Install the regular player first')
    target = checked(player, player / 'lighting')
    replace_folder(target, {file.name: file for file in (*graphics.lighting_files(source), source / 'ray.json')})
    graphics.lighting_files(target)
    if mod is not None:
        expect(graphics.package(lambda name: mod / name if (mod / name).is_file() else None) is not None,
               'Incomplete renderer')
        replace_folder(checked(player, player / 'mods' / SMOOTH), mod_files(player, mod))
        note_settings(player, mod)
    scripts(player)


def install(player, *parts):
    """Build the whole player beside its place and move it there when it is complete, so a broken install can be repeated."""
    expect(not INSTALLED, 'Use the source tree for installation')
    expect(not os.path.lexists(player), 'An existing playtest is preserved. Use --check to verify it.')
    unfinished = player.with_name(player.name + '-unfinished')
    if unfinished.exists():
        shutil.rmtree(unfinished)       # the game files in it are links, so the game itself stays
    fill(unfinished, *parts)
    unfinished.rename(player)


def fill(player, mod, parts, flat, slot, source, companion):
    title = source.PROFILE
    files = check_orders(title, flat.MASTERS['ttw'])
    names = source.active(rows(title / 'modlist.txt'))
    layers = [source.safe_child(source.HOME / 'mods', name) for name in names]
    signature = companion.verify_profile(parts, layers, source.HOME / 'overwrite')
    expect(graphics.package(lambda name: mod / name if (mod / name).is_file() else None) is not None,
           'Incomplete renderer')
    expect(all((flat.GAME / name).is_file() for name in slot.required), 'Missing installed New Vegas runtime')
    game = player / 'game'
    profile = player / 'profile'
    for folder in ('launcher', 'game/Data', 'mods', 'initial', 'profile/saves', 'app', 'native'):
        (player / folder).mkdir(parents=True)
    for name in ('usvfs_x64.dll', 'usvfs_x86.dll', 'usvfs_proxy_x64.exe', 'usvfs_proxy_x86.exe'):
        shutil.copyfile(source.HOME / name, player / name)
    for name in slot.rootnames:
        src = flat.GAME / name
        if src.is_file():
            shutil.copyfile(src, game / name)
    for src in (flat.GAME / 'Data').rglob('*'):
        if not src.is_file():
            continue
        target = game / src.relative_to(flat.GAME)
        if src.suffix.lower() in slot.assets:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.hardlink_to(src)
        elif src.name.casefold() == 'nvse_config.ini':
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
    for name, folder in zip(names, layers, strict=True):
        source.private_copy(folder, player / 'mods' / name)
    shutil.copytree(source.HOME / 'overwrite', player / 'overwrite', copy_function=shutil.copyfile)
    shutil.copytree(mod, player / 'mods' / SMOOTH, copy_function=shutil.copyfile)
    expect(companion.stage(parts, player / 'mods' / companion.FOLDER) == signature, 'Companion changed')
    selected = [SMOOTH, companion.FOLDER, *names]
    for name in (*ORDERS, *flat.SETTINGS):
        shutil.copyfile(title / name, profile / name)
    for name in flat.SETTINGS[:3]:
        shutil.copyfile(profile / name, player / 'initial' / name)
    (profile / 'modlist.txt').write_text(''.join(f'+{name}\n' for name in selected), encoding='utf-8')
    shutil.copyfile(HERE / 'Flat.ini', player / 'Flat.ini')
    scripts(player)
    receipt = dict(version=1, files=files, mods=selected, companion=signature,
                   game={name: graphics.digest(game / name) for name in slot.required if '/' not in name})
    (player / MANIFEST).write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    note_settings(player, mod)


def verify(player, flat, slot, source, companion, light=False):
    receipt = json.loads(checked(player, player / MANIFEST).read_text(encoding='utf-8'))
    game, profile = player / 'game', player / 'profile'
    for item in ('profile/saves', 'app', 'native', 'overwrite', 'game/Data'):
        expect(checked(player, player / item).is_dir(), f'Missing {item}')
    for item in slot.required:
        path = checked(player, game / item)
        expect(path.is_file(), f'Missing {item}')
        if '/' not in item:
            expect(receipt['game'][item] == graphics.digest(path), 'Runtime files changed')
    expect(not any(os.path.lexists(game / f) for f in ('TTWVR.dll', 'dsound.dll', 'dxvk.conf')),
           'Unexpected renderer or test file')
    expect(receipt['version'] == 1 and check_orders(profile, flat.MASTERS['ttw']) == receipt['files'],
           'The saved playtest load order changed')
    names = receipt['mods']
    expect(rows(profile / 'modlist.txt') == ['+' + name for name in names] and
           names[:2] == [SMOOTH, companion.FOLDER] and source.STEREO not in names,
           'Unexpected player overlay order')
    mods = [checked(player, source.safe_child(player / 'mods', name)) for name in names]
    expect(companion.verify_profile(mods[1], mods[2:], player / 'overwrite') == receipt['companion'],
           'Wrong companion version')
    import ordered_plugins
    order = player / 'order'
    if ordered_plugins.stage(profile, [player / 'overwrite', *mods, game / 'Data'], order):
        if any((player / 'overwrite' / file.name).exists() for file in order.iterdir()):
            raise RuntimeError('An overwrite file would mask the ordered plugin')
        mods.insert(2, order)

    def resolve(name):
        return next((base / name for base in [player / 'overwrite', *mods, game / 'Data']
                     if (base / name).is_file()), None)

    for name in receipt['files']:
        expect(resolve(name), f'Missing active plugin {name}')
    for file in companion.plugins(mods[1]):
        expect(file.samefile(resolve(file.relative_to(mods[1]))), 'Unexpected companion overlay')
    expect(not any(resolve(name) for name in (graphics.VR, 'NVSE/Plugins/OpenNVWire.dll',
               'NVSE/Plugins/OpenNVStream.dll', 'NVSE/user_defined_functions/FCStream/Fly.txt')),
           'A test driver or VR renderer was found')
    renderer, stereo = graphics.package(resolve)
    expect(not stereo and renderer.samefile(mods[0] / graphics.FLAT), 'Flat graphics pair missing')
    expect((mods[0] / graphics.LAND).with_suffix('.ini').samefile(resolve(str(Path(graphics.LAND).with_suffix('.ini')))),
           'Unexpected Smooth Land settings')
    options = Options.load(checked(player, player / 'Flat.ini'))
    if light:
        options = options.with_light(options.light or 100)
    configure(player, options, flat.SETTINGS[:3])
    print(f'OpenNV flat playtest | {len(receipt["files"])} files | {len(names)} mods | '
          f'{SIZES[options.resolution]} | {options.look} | {options.fps} FPS', flush=True)
    print('Saves', profile / 'saves', flush=True)
    return mods[::-1], resolve, options


def tidy(player):
    """A launcher that was closed before its game leaves its links behind. Only links to our own files go."""
    for name in {'d3d9.dll', *graphics.RAY_FILES}:
        left = player / 'game' / name
        ours = (player / 'lighting' / name, player / 'mods' / SMOOTH / 'OpenNV/Graphics' / name)
        if left.is_file() and any(own.is_file() and left.samefile(own) for own in ours):
            left.unlink()
            print('Removed what the last session left behind:', name, flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--install', action='store_true', help='create a new local player profile')
    group.add_argument('--install-lighting', type=Path, help='put a checked light build into the local player, and --mod with it')
    group.add_argument('--play', action='store_true', help='open the normal foreground game')
    group.add_argument('--check', action='store_true', help='verify only, never start the game')
    parser.add_argument('--local', type=Path, default=HERE.parents[2] if INSTALLED else Path('D:/code/OpenNV/local'))
    parser.add_argument('--mod', type=Path)
    parser.add_argument('--headset-parts', type=Path)
    parser.add_argument('--light', action='store_true', help='ray-traced light without changing Flat.ini')
    args = parser.parse_args(argv)
    local = args.local.resolve(strict=True)
    player = local / 'dxvk/playtest'
    checked(local, player)
    sys.path[:0] = [str(local / 'cast-runtime/tools/OpenNV.FlatCapture'),
                    str(local.parents[1] / 'ttwvr-seated-controls/tests')]
    if not INSTALLED:
        sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'game-wire')]
    import flat_game as flat
    import slot
    import usvfs_launch as mo
    import profile_trial
    import headset_parts
    import player_overlay
    if not flat.games(anyone=True):
        tidy(player)
    expect(not os.path.lexists(player / 'game/d3d9.dll'), 'Player already active or an existing d3d9.dll was found')
    if args.play:
        expect(not flat.games(anyone=True), 'Another game is active. Please let it finish.')
    if args.install:
        bundle = local / 'dxvk/current/mods'
        install(player, args.mod or bundle / SMOOTH, args.headset_parts or bundle / headset_parts.FOLDER,
                flat, slot, profile_trial, headset_parts)
    if args.install_lighting:
        install_lighting(player, args.install_lighting.resolve(strict=True), args.mod)
    mods, resolve, options = verify(player, flat, slot, profile_trial, headset_parts,
                                    light=args.light or bool(args.install_lighting))
    lighting = None
    if options.light:
        lighting = checked(player, player / 'lighting')
        print('Ray-traced light at', options.light, 'percent', flush=True)
    with ExitStack() as resources:
        api = resources.enter_context(player_overlay.mount(mo, flat, player, mods))
        launch = graphics.Launch()
        resources.callback(launch.finish)
        expect(launch.begin(player / 'game', resolve, lighting=lighting) == 'flat', 'Expected flat graphics')
        if args.play:
            location = str(player / 'app')
            os.environ.update(options.renderer(), DXVK_LOG_PATH=location,
                              DXVK_SHADER_CACHE_PATH=location, DXVK_LOG_LEVEL='info')
            player_overlay.play(api, mo, flat, player / 'game')
    print('Player overlay closed. Settings and saves retained.')


if __name__ == '__main__':
    main()
