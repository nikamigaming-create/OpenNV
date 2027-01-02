"""One scan code in this worker's own disposable FCTestPicture keyboard adapter."""
from contextlib import contextmanager
from pathlib import Path
import re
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


def set_key(code, *others, mouse_up=0):
    """Down from now on: this key and any others with it. 0 lets go of all."""
    if type(mouse_up) is not int or abs(mouse_up) > 64:
        raise ValueError('Invalid relative mouse movement')
    if not all(isinstance(one, int) and 0 <= one < 255 for one in (code, *others)):
        raise ValueError('Invalid scan code')
    target = private_game() / 'FCTestKeys.txt'
    fresh = target.with_suffix('.new')
    if target.resolve() != target or fresh.resolve() != fresh:
        raise ValueError('Linked input adapter')
    # Always create the temporary file anew. Replacing the target also
    # leaves any hard-linked source unchanged.
    with fresh.open('x', encoding='ascii') as file:
        file.write(' '.join(map(str, (code, mouse_up, *others))))
    # The private adapter reads on every frame. A short Windows sharing
    # violation must neither leave the next key wedged nor drop a release.
    deadline = time.monotonic() + .35
    try:
        while True:
            try:
                fresh.replace(target)
                break
            except PermissionError as exc:
                if getattr(exc, 'winerror', None) not in (5, 32) or time.monotonic() >= deadline:
                    raise
                time.sleep(.004)
    finally:
        fresh.unlink(missing_ok=True)


@contextmanager
def held(code, *, mouse_up=0):
    set_key(code, mouse_up=mouse_up)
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

    def level_up(self, say, pictures=False):
        """Allocate earned points on the real level-up page of this disposable save."""
        root = 'LevelUpMenu/NOGLOW_BRANCH/LUM_MainRect'

        def caption(child):
            return self.ask(f'GetUIString "{root}/{child}/string"').strip()

        def click(child):
            if self.run(f'ClickMenuButton "{root}/{child}"') != '1':
                raise RuntimeError(f'No response from {child}')

        def counter():
            message = caption('LUM_SelectionInfoRect/LUM_PointCounter')
            value = re.search(r'\d+', message)
            if not value:
                raise RuntimeError(f'No remaining skill count on level-up page {message!r}')
            return int(value[0])

        time.sleep(.5)
        remaining = counter()
        say('level up', remaining, 'points')
        if not 1 <= remaining <= 45:
            raise RuntimeError(f'Unexpected point count {remaining}')
        skills = ('Speech', 'Guns', 'Medicine')
        def invested():
            return sum(self.number('player.GetBaseActorValue ' + key) for key in skills)

        expected = invested() + remaining
        for row in range(13):
            skill = f'LUM_SkillList/*:{row}'
            if caption(skill + '/ListItemText').lower() not in ('guns', 'medicine', 'speech'):
                continue
            say('spend', caption(skill + '/ListItemText'))
            while remaining:
                click(skill + '/LUM_Template_RightArrow')
                time.sleep(.16)
                count = counter()
                if count == remaining:
                    # At zero the label is hidden but retains the previous
                    # text. Check the actual skill total after the screen closes.
                    break
                if count != remaining - 1:
                    raise RuntimeError(f'Unexpected skill total {count}')
                remaining = count
            if not remaining:
                break
        if pictures:
            self.shot('spent')
        done = 'LUM_ButtonRect/LUM_ContinueButton'
        click(done)
        time.sleep(.7)
        if self.ask('MenuMode 1027') == '1':
            if pictures:
                self.shot('perk')
            say('after Continue', caption('LUM_SelectionInfoRect/LUM_PointCounter'))
            choices = []
            for row in range(160):
                perk = f'LUM_PerkList/*:{row}'
                title = caption(perk + '/ListItemText')
                if title.lower() not in ('swift learner', 'lady killer', 'confirmed bachelor', 'black widow',
                                         'cherchez la femme'):
                    continue
                if title.lower() == 'swift learner' and self.number('player.GetAV Intelligence') < 4:
                    continue
                choices.append(title)
                click(perk)
                click(done)
                time.sleep(.6)
                if self.ask('MenuMode 1027') == '0':
                    say('perk', title)
                    break
            else:
                raise RuntimeError(f'No selectable perk from {choices}')
        if self.ask('MenuMode 1027') != '0':
            raise RuntimeError('Level-up screen did not close')
        if not self.until(lambda: invested() == expected, 3):
            raise RuntimeError(f'Expected skill total {expected}, found {invested()}')
        say('returned after level', self.ask('player.GetLevel'))
