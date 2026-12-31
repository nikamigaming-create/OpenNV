"""Only the project private_run.py launcher may start this silent interior inspection."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import private_views as views
from show import WINDOW


DISPLAY = (WINDOW, WINDOW)
PLUGINS = ()
WISHES = (('fDefaultMasterVolume', 0), ('bMultiThreadAudio', 0))


def inputs(root):
    import flat_desktop
    import wire

    flat_desktop.guard()
    views.worker(root, wire)
    views.require('--hall' in sys.argv, 'An explicit private hall is required')
    hall = Path(sys.argv[sys.argv.index('--hall') + 1])
    views.require(hall.is_relative_to(root.parent) and hall.resolve() == hall,
                  'Use a project-local hall build')
    folder = views.slot(os.environ.get('FC_INSPECT_SLOT', ''))
    return folder, hall / 'OpenNV.esp', os.environ.get('FC_INSPECT_SQUARES', '')


def prepare(root):
    views.request(*inputs(root))
    return {}


def run(profile):
    import flat_desktop
    import flat_game
    import room
    import wire

    root = wire.WIRE.parent
    request = inputs(root)
    views.require(flat_game.HOME == root / 'organizer'
                  and profile == flat_game.HOME / 'profiles/new-vegas',
                  'Expected the disposable flat profile')
    pid = int(wire.state()['process'])
    views.require(pid in flat_game.games(), 'The worker does not own this process')
    views.inspect(wire, room, flat_desktop.guard, pid, *request)
