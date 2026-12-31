"""Interactive playtest for the owner. Without --play this only checks the slot.

The mod and the temporary game are local. The dedicated player profile lasts
across launches and is never cleaned up with the automation's test outputs.
"""
import argparse
from pathlib import Path
import re
import shutil
import sys

from player_overlay import expect, mount, play

PROJECT = Path(__file__).resolve().parents[2]
LOCAL = PROJECT / 'local'
BASE = LOCAL / 'asterisk-build'
PLAYER = BASE / 'player-flat'
SOURCE = LOCAL / 'route-2077/player'
GAME = PLAYER / 'game'
PROFILE = PLAYER / 'profile'
MOD = BASE / 'flat'
TESTS = PROJECT.parent / 'ttwvr-seated-controls/tests'
sys.path[:0] = [str(LOCAL / 'game-wire'), str(LOCAL / 'cast-runtime/tools/OpenNV.FlatCapture'), str(TESTS)]
import flat_game as flat
import flat_package
import slot
import usvfs_launch as mo

# The same load order as private_run without any Wire, test script or capture shim.
FILES = tuple(flat.MASTERS['ttw']) + ('OpenNV.esp',)
START = f'{len(FILES)-1:02X}000B00'
MODS = [SOURCE/'mods'/name for name in reversed(flat.TTW)] + [MOD]


def under_player(p):
    expect(p.is_relative_to(PLAYER) and p.resolve() == p, 'Redirected player slot')
    return p


def initialize():
    flat_package.verify()
    expect(all(path.is_dir() for path in MODS), 'Missing a project mod or TTW')
    under_player(PLAYER)
    stamp = PLAYER / 'first-shift.txt'
    if not PLAYER.exists():
        for folder in (GAME/'Data', PROFILE/'saves', PLAYER/'native', PLAYER/'app', PLAYER/'overwrite'):
            folder.mkdir(parents=True)
        for name in ('usvfs_x64.dll','usvfs_x86.dll','usvfs_proxy_x64.exe','usvfs_proxy_x86.exe'):
            shutil.copyfile(SOURCE/name, PLAYER/name)
        for name in slot.rootnames:
            src = slot.game/name
            if src.is_file():
                shutil.copyfile(src, GAME/name)
        for src in (slot.game/'Data').rglob('*'):
            if not src.is_file():
                continue
            dest = GAME/src.relative_to(slot.game)
            if src.suffix.lower() in slot.assets or src.name.lower() == 'nvse_config.ini':
                dest.parent.mkdir(parents=True, exist_ok=True)
                if src.suffix.lower() in slot.assets:
                    dest.hardlink_to(src)
                else:
                    shutil.copyfile(src, dest)
        flat.settings(SOURCE/'profiles/Flat TTW', PROFILE, (1280, 720), (
            ('SCharGenQuest', START), ('SLocalSavePath', '__MO_Saves\\\\'),
            ('bMusicEnabled', 0), ('fDefaultMusicVolume', 0), ('fMainMenuMusicVolume', 0),
            ('fDefaultRadioVolume', 0), ('bDisable360Controller', 1), ('bBackground Keyboard', 0),
            ('fDefaultMasterVolume', .35), ('fDefaultVoiceVolume', .92), ('fDefaultEffectsVolume', .4)))
        # Ordinary foreground play. Never run game input in the background.
        ini = PROFILE / 'Fallout.ini'
        ini.write_text(ini.read_text(encoding='cp1252').replace('bAlwaysActive=1', 'bAlwaysActive=0'), encoding='cp1252')
        flat_package.opening_camera(PROFILE)
        for name in ('plugins.txt', 'loadorder.txt'):
            (PROFILE/name).write_text('\n'.join(FILES)+'\n')
        stamp.write_text('The Long Haul - player profile\n')
    expect(under_player(stamp).is_file() and stamp.read_text().splitlines() == ['The Long Haul - player profile'],
           'Unrecognized folder. No changes made.')
    for folder in (GAME, GAME/'Data', PROFILE, PROFILE/'saves', PLAYER/'native', PLAYER/'app', PLAYER/'overwrite'):
        expect(under_player(folder).is_dir(), 'Incomplete player slot')
    for item in slot.required:
        expect(under_player(GAME/item).is_file(), 'Missing local runtime file')
    for name in ('plugins.txt', 'loadorder.txt'):
        expect(tuple(under_player(PROFILE/name).read_text().splitlines()) == FILES, 'Unexpected load order')
    expect(not any((GAME/name).exists() for name in ('d3d9.dll','dsound.dll','TTWVR.dll')), 'Unexpected wrapper')
    settings = under_player(PROFILE/'settings.ini').read_text(encoding='cp1252')
    expect({'LocalSaves=true','LocalSettings=true'} <= set(settings.splitlines()), 'Missing local settings')
    text = '\n'.join(under_player(PROFILE/name).read_text(encoding='cp1252') for name in flat.SETTINGS[:3])
    paths = re.findall(r'(?im)^\s*SLocalSavePath\s*=\s*(.*?)\s*$', text)
    expect({value.rstrip('\\').lower() for value in paths} == {'__mo_saves'}, 'Wrong save path')
    expect(set(re.findall(r'(?im)^\s*SCharGenQuest\s*=\s*(.*?)\s*$', text)) == {START}, 'Wrong startup quest')
    print('The Long Haul | 1280 x 720 | Flat TTW | isolated settings and saves', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--play', action='store_true', help='Open the normal game window for the player')
    args = parser.parse_args()
    if args.play:
        expect(not flat.games(anyone=True), 'Close the other game first')
    initialize()
    with mount(mo, flat, PLAYER, MODS) as api:
        if args.play:
            play(api, mo, flat, GAME)


if __name__ == '__main__':
    main()
