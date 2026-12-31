"""Finish the project's current mod in place. No installation or user profile access."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import shutil

import dispatch_stage as audio


LOCAL = Path(__file__).resolve().parents[1]
BUILD = LOCAL / 'asterisk-build'
ROOM = BUILD / 'flat'
SOURCE = BUILD / 'revised'
PHOTO = Path('nvse/plugins/FCLicensePhoto.dll')


def digest(path):
    if not path.is_file() or path.resolve() != path:
        raise RuntimeError('Missing or redirected build file ' + path.name)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def opening_camera(profile):
    """Only when constructing a new project-local profile. Leave the installed INIs alone."""
    ini = profile / 'Fallout.ini'
    qa = (profile.is_relative_to(LOCAL) and profile.parent.name == 'profiles'
          and profile.parents[1].name == 'organizer' and profile.parents[2].parent == LOCAL
          and profile.parents[2].name.startswith('private-wire-'))
    if (not qa and profile != BUILD / 'player-flat/profile') or ini.resolve() != ini or ini.stat().st_nlink != 1:
        raise RuntimeError('Unexpected profile for the opening camera')
    text = ini.read_text(encoding='cp1252')
    if ('[Camera]' in text or 'bDisableAutoVanityMode=' in text
            or text.count('[General]') != 1 or 'SLocalSavePath=__MO_Saves' not in text):
        raise RuntimeError('Expected a fresh local TTW profile')
    # New includes a two-minute hands-off introduction. The orbit must not
    # take control of the road or the player's first view of the switches.
    text = text.replace('[General]', '[General]\nbDisableAutoVanityMode=1')
    ini.write_text(text.rstrip() + '\n\n[Camera]\nfAutoVanityModeDelay=600.0000\n', encoding='cp1252')


def finish():
    if ROOM.resolve() != ROOM or SOURCE.resolve() != SOURCE:
        raise RuntimeError('Redirected build')
    if not ROOM.exists():
        files = [f for f in SOURCE.rglob('*') if f.is_file()]
        if (not (SOURCE / 'OpenNV.esp').is_file() or any(f != f.resolve() for f in SOURCE.rglob('*'))
                or sorted(f.name for f in files if f.suffix.lower() == '.dll') != ['OpenNVStage.dll']
                or {f.suffix.lower() for f in files} - {'.bin','.dds','.dll','.esp','.kf','.lip','.nif','.ogg','.txt','.xml'}):
            raise RuntimeError('Unexpected files in the generated hall')
        shutil.copytree(SOURCE, ROOM)
    source = LOCAL.parent.parent / 'ttwvr-seated-controls/build/license-photo/mod' / PHOTO
    if not source.is_file():
        raise RuntimeError('Build the flat license plugin first')
    with TemporaryDirectory(dir=BUILD) as temp:
        stage = audio._write_new(Path(temp) / 'dispatch')
        needed = [(item, ROOM / item.relative_to(stage)) for item in stage.rglob('*') if item.is_file()]
        needed.append((source, ROOM / PHOTO))
        for item, target in needed:
            if target.resolve() != target or (target.exists() and digest(target) != digest(item)):
                raise RuntimeError('Would replace a different file ' + target.name)
        for item, target in needed:
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                with item.open('rb') as src, target.open('xb') as out:
                    shutil.copyfileobj(src, out)
            if digest(target) != digest(item):
                raise RuntimeError('Failed local copy')
    verify()


def verify():
    files = [item for item in ROOM.rglob('*') if item.is_file()]
    if any(item.resolve() != item or item.suffix.lower() in ('.ini', '.exe', '.fos', '.nvse', '.log')
           for item in files):
        raise RuntimeError('Unexpected output in mod')
    plugins = [item for item in files if item.suffix.lower() == '.dll']
    if sorted(item.name for item in plugins) != ['FCLicensePhoto.dll', 'OpenNVRadio.dll', 'OpenNVStage.dll']:
        raise RuntimeError('Wrong flat plugins')
    for item in plugins:
        print(item.name, digest(item)[:16])
    for name in ('Opening', 'FirstLight', 'Enter', 'LicenseDesk', 'RevisePick', 'TripTick', 'ArrivalWest', 'ArrivalEast'):
        if digest(ROOM / 'nvse/user_defined_functions/FCVault' / (name+'.txt')) != digest(LOCAL / 'map-world/begin' / (name+'.txt')):
            raise RuntimeError('Stale ' + name)
    if digest(ROOM / 'nvse/plugins/OpenNVStage/plays/opening.txt') != digest(LOCAL / 'map-world/stage/plays/opening.txt'):
        raise RuntimeError('Stale map play')
    waves = list((ROOM / audio.SOUND).glob('*.wav'))
    if len(waves) != 43 or digest(ROOM / audio.SOUND / 'Linehaul.wav') != digest(LOCAL.parent / 'outputs/asterisk/Linehaul.wav'):
        raise RuntimeError('Missing dispatch mix')
    print('Local mod', len(files), 'files', sum(f.stat().st_size for f in files), 'bytes')


if __name__ == '__main__':
    finish()
