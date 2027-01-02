"""Every flat run draws through the newest graphics build, and says which one it was.

private_run.py hands every flat trial to ``use``. FC_LIGHT=100 traces the light as the player's launcher does.
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parents[3] if HERE.parents[1].name == 'vault' else HERE.parents[2]
READY = Path(os.environ.get('FC_GRAPHICS_MOD') or REPO / 'local/dxvk/ready')
LIGHT = int(os.environ.get('FC_LIGHT', '0'))
ONE_SHADOW = ('bDrawShadows', 0), ('iActorShadowCountInt', 0), ('iActorShadowCountExt', 0)     # or the light and the game each give everybody one

sys.path.insert(0, str(REPO / 'worlds/vault/flat-dxvk'))
import OpenNVGraphics  # noqa: E402


def sound():
    """What is in the build, as its own list has it. A half copied build is worse than none."""
    told = json.loads((READY / 'OpenNV/Graphics/build.json').read_text())
    for name, digest in told.items():
        if OpenNVGraphics.digest(READY / name) != digest:
            raise RuntimeError(f'{name} is not the one that was built')
    return told[OpenNVGraphics.FLAT]


def provide():
    sound()
    return {'Smooth Land': READY}


def select_graphics(profile, resources):
    """Puts the build beside the private game, the way a launch from Mod Organizer does."""
    game = profile.parents[1].parent / 'game'
    checks = game.parent / 'checks'
    checks.mkdir(exist_ok=True)
    config = 'd3d9.maxFrameRate = 60'
    if LIGHT:
        config += f'; d3d9.openNvRayQueries = True; d3d9.openNvRayView = 5; d3d9.openNvRayStrength = {LIGHT}'
    os.environ.update(DXVK_CONFIG=config, DXVK_LOG_PATH=str(checks), DXVK_LOG_LEVEL='info', DXVK_SHADER_CACHE_PATH=str(checks))
    launch = OpenNVGraphics.Launch()
    resources.callback(launch.finish)
    drawn = launch.begin(game, lambda name: next((file for file in (READY / name,) if file.is_file()), None),
                         READY / 'OpenNV/Graphics' if LIGHT else None)
    if drawn != 'flat':
        raise RuntimeError(f'Expected the flat renderer, got {drawn}')
    said = f'Graphics build {sound()[:12]}, traced light {LIGHT}'
    (REPO / 'local/newest-run.txt').write_text(f'{time.strftime("%F %T")} {said}\n')
    print(said, flush=True)


def use(trial):
    """A flat trial draws through this build. One that picks its own renderer keeps it, and FC_PLAIN=1 asks for none."""
    if getattr(trial, 'RENDERER', False) or hasattr(trial, 'select_graphics') or hasattr(trial, 'DIRECT') or os.environ.get('FC_PLAIN') == '1':
        return
    own = getattr(trial, 'prepare', lambda root: {})

    def prepare(root):
        mods = own(root)
        return {**(mods if isinstance(mods, dict) else {'Trial': mods}), **provide()}

    trial.PLUGINS = getattr(trial, 'PLUGINS', ())
    if LIGHT:
        trial.WISHES = (*getattr(trial, 'WISHES', ()), *ONE_SHADOW)
    trial.DIRECT, trial.select_graphics, trial.prepare = True, select_graphics, prepare     # nothing in between the game and the build
