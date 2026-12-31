"""Stage only authored speech and effects in the disposable game's sound folder."""
from pathlib import Path
import shutil
import sys
import wave

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / 'mods/road-voice'))
import mechanical
from check_take import reference
from direction import BEATS

SOUND = Path('sound/fx/FCDispatch')
PLUGIN = Path('NVSE/Plugins/OpenNVRadio.dll')


def sources():
    local = BASE / 'tmp/road-voice'
    yield local / 'radio-33' / PLUGIN, PLUGIN
    for name in BEATS:
        source = BASE / 'mods/road-voice/takes' / (name + '.wav')
        yield source, SOUND / source.name


def stage(target):
    import flat_desktop
    import wire
    flat_desktop.guard()
    worker = wire.WIRE.parent
    if (target != worker / 'dispatch' or worker.parent != BASE / 'local'
            or not worker.name.startswith('private-wire-') or target.resolve() != target):
        raise ValueError('Expected an isolated worker')
    return _write_new(target)


def _write_new(target):
    target.mkdir()
    (target / SOUND).mkdir(parents=True)
    (target / PLUGIN.parent).mkdir(parents=True)
    for source, relative in sources():
        if source.resolve() != source or not source.is_file() or not 44 < source.stat().st_size < 2_000_000:
            raise ValueError(f'Missing or invalid dispatch input {source.name}')
        if source.suffix == '.wav':
            # On the last hill somebody answers with one word.
            reference(source, .7 if source.stem.startswith('Hill') else 1)
        shutil.copyfile(source, target / relative)
    mechanical.render(target / SOUND)
    if len(list((target / SOUND).glob('*.wav'))) != 42:
        raise ValueError('Incomplete dispatch library')
    # A locally composed score is optional. Never start music from the
    # archive, the desktop or a user library to fill a missing slot.
    score = BASE / 'outputs/asterisk/Linehaul.wav'
    if score.exists():
        if score.resolve() != score or not score.is_file() or score.stat().st_size != 21_120_044:
            raise ValueError('Unexpected Linehaul master')
        with wave.open(str(score), 'rb') as music:
            if music.getparams()[:5] != (2, 2, 48_000, 5_280_000, 'NONE'):
                raise ValueError('Expected the stereo 110-second master')
        shutil.copyfile(score, target / SOUND / score.name)
    return target
