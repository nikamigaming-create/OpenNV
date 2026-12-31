"""Create the single cold-start fixture for the private lighting and camera tests."""
import hashlib
from pathlib import Path
import shutil
import time

import wire
from license_wire import first, exits
from locker import require, query

SEED = Path(__file__).resolve().parents[1] / 'asterisk-build/lighting/seed'
TITLE = 'AcrossAmericaStart'
WISHES = (('fDefaultMasterVolume', 0), ('bMultiThreadAudio', 0))


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def paths(folder):
    return tuple(folder / (TITLE + suffix) for suffix in ('.fos', '.nvse'))


def run(profile):
    if profile.name != 'ttw' or SEED.exists():
        raise RuntimeError('Needs an empty studio fixture slot and private TTW')
    first()
    require(exits(), ['1'] * 3, 'pre-issue locks')
    require(query('000A50', 'player.GetItemCount rThing'), '0', 'no card yet')
    require(wire.script('player.AuxVarGetFlt "_FCLApplication"'), '1', 'real New')
    require(wire.script('player.GetEquippedObject 2 != 0'), '1', 'dressed')
    require(wire.script('player.AuxVarGetFlt "*FCLSlide"'), '1', 'at the name plate')
    print(wire.order('console', 'save ' + TITLE), flush=True)
    time.sleep(5)
    sources = paths(profile / 'saves')
    if not all(x.is_file() and x.stat().st_size > 60 for x in sources):
        raise RuntimeError('Missing private game save pair')
    SEED.mkdir()
    for source, destination in zip(sources, paths(SEED)):
        shutil.copyfile(source, destination)
    (SEED / 'studio.sha256').write_text('\n'.join(digest(p) for p in paths(SEED)))
    print('Created temporary studio fixture from New', [p.stat().st_size for p in paths(SEED)], flush=True)


def seed(profile):
    if profile.name != 'ttw' or SEED != SEED.resolve():
        raise RuntimeError('Unexpected fixture location or target')
    if (SEED / 'studio.sha256').read_text().splitlines() != [digest(p) for p in paths(SEED)]:
        raise RuntimeError('Stale private fixture')
    for source, destination in zip(paths(SEED), paths(profile / 'saves')):
        if destination.exists() or source.resolve() != source:
            raise RuntimeError('Expected an empty private profile and a direct source')
        shutil.copyfile(source, destination)


def load(profile):
    if not all(p.exists() for p in paths(profile / 'saves')):
        raise RuntimeError('Fixture missing in worker')
    require(wire.wait('main_menu', '1', 65), True, 'title screen')
    time.sleep(5)
    from license_wire import notice
    notice()
    print(wire.order('console', 'load ' + TITLE), flush=True)
    require(wire.wait('cell', '000800 kind 57', 45), True, 'loaded our own private save')
    require(wire.wait('loading', '0', 25), True, 'finished loading')
    time.sleep(5)
    require(wire.script('player.AuxVarGetFlt "_FCLApplication"'), '1', 'pending application')
