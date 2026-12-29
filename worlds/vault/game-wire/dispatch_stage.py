"""Stage only authored speech and effects in the disposable game's sound folder."""
import os
from pathlib import Path
import shutil
import sys

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / 'mods/road-voice'))
import mechanical
from check_take import reference
from opening import SCENES

PILOT = ('WrenDispatch', 'WrenPocket', 'WrenLate')
SOUND = Path('sound/fx/FCDispatch')
PLUGIN = Path('NVSE/Plugins/OpenNVRadio.dll')


def sources():
    local = BASE / 'tmp/road-voice'
    shared = Path(os.environ.get('FC_DISPATCH_ROOT', str(local)))
    if shared.resolve() != shared or not shared.is_relative_to(BASE) or shared.parts[-2:] != ('tmp', 'road-voice'):
        raise ValueError('Expected a local road-voice build slot')
    yield shared / 'radio' / PLUGIN, PLUGIN
    for folder, cues in {'pilot': PILOT, **SCENES}.items():
        for name in cues:
            source = (shared if folder == 'pilot' else local) / folder / (name + '.wav')
            yield source, SOUND / source.name


def stage(target):
    import flat_desktop
    import wire
    flat_desktop.guard()
    worker = wire.WIRE.parent
    if (target != worker / 'dispatch' or worker.parent != BASE / 'local'
            or not worker.name.startswith('private-wire-') or target.resolve() != target):
        raise ValueError('Expected an isolated worker')
    target.mkdir()
    (target / SOUND).mkdir(parents=True)
    (target / PLUGIN.parent).mkdir(parents=True)
    for source, relative in sources():
        if source.resolve() != source or not source.is_file() or not 44 < source.stat().st_size < 2_000_000:
            raise ValueError(f'Missing or invalid dispatch input {source.name}')
        if source.suffix == '.wav':
            reference(source)
        shutil.copyfile(source, target / relative)
    mechanical.render(target / SOUND)
    if len(list((target / SOUND).glob('*.wav'))) != 28:
        raise ValueError('Incomplete dispatch library')
    return target
