"""One scan code in this worker's own disposable FCTestPicture keyboard adapter."""
from contextlib import contextmanager
from pathlib import Path
import time

import wire


def private_game():
    from flat_desktop import guard
    guard()
    game = wire.WIRE.parent / 'game'
    if (game.parent.parent != Path(__file__).resolve().parents[1] or not game.parent.name.startswith('private-wire-')
            or not game.is_dir() or game.resolve() != game):
        raise ValueError('Not the current disposable game')
    return game


def binding(control):
    code = int(float(wire.script(f'GetControl {control}')))
    if not 0 < code < 255:
        raise ValueError(f'No keyboard binding for {control}')
    return code


def set_key(code):
    if not isinstance(code, int) or not 0 <= code < 255:
        raise ValueError('Invalid scan code')
    target = private_game() / 'FCTestKeys.txt'
    fresh = target.with_suffix('.new')
    if target.resolve() != target or fresh.resolve() != fresh:
        raise ValueError('Linked input adapter')
    # Always create the temporary file anew. Replacing the target also
    # leaves any hard-linked source unchanged.
    with fresh.open('x', encoding='ascii') as file:
        file.write(f'{code} 0')
    fresh.replace(target)


@contextmanager
def held(code):
    set_key(code)
    try:
        yield
    finally:
        set_key(0)


def press(code, seconds=.3):
    with held(code):
        time.sleep(seconds)
    time.sleep(.5)


def adapter():
    folder = Path(__file__).resolve().parents[3] / 'ttwvr-seated-controls/build/test-picture'
    if not (folder / 'NVSE/Plugins/FCTestPicture.dll').is_file():
        raise FileNotFoundError('Missing private keyboard adapter')
    return folder


class Controls:
    """Bind shared scenario actions to the private worker, never the regular launcher."""

    def bind_controls(self, forward, use):
        self.game = private_game()
        self.pid = wire.state()['process']
        self.keys = {forward: binding(0), use: binding(5)}

    def __enter__(self):
        raise RuntimeError('Only private_run owns the game')

    def __exit__(self, *_):
        raise RuntimeError('Only private_run owns the game')

    def state(self):
        # During a status file replacement the reader can report a sharing
        # violation as an empty result. Never accept another worker's PID.
        for _ in range(6):
            state = wire.state()
            if state:
                if state.get('process') != self.pid:
                    raise RuntimeError(f'The private game process changed {self.pid!r} to {state.get("process")!r}')
                return state
            time.sleep(.025)
        raise RuntimeError('Missing private game status')

    def alive(self):
        return wire.alive() and self.state().get('process') == self.pid

    def _order(self, kind, text, seconds=15):
        if not self.alive():
            raise RuntimeError('No response from the current private game')
        result = wire.order(kind, text, seconds)
        if result.startswith('no answer'):
            raise RuntimeError(result)
        return result

    def hold(self, key):
        if key and not self.alive():
            raise RuntimeError('Stale player input')
        set_key(self.keys[key] if key else 0)

    def press(self, key, seconds=.3):
        try:
            self.hold(key)
            time.sleep(seconds)
        finally:
            self.hold(0)
        time.sleep(.35)
