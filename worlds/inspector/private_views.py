"""Capture one registered hall interior with the private wire and a fresh local plan."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import time

from lands import LANDS
from notes import Notes, picture_set
import show


SLOTS = Path(__file__).resolve().parents[2] / 'tmp/inspector'
LIMIT = 192 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def supported(land):
    """The private launcher activates OpenNV.esp without the hall's optional patches."""
    return (land.room and not land.day and not land.also and not land.plugins
            and land.plugin.name.casefold() == 'opennv.esp')


def slot(name):
    require(re.fullmatch(r'[a-zA-Z0-9_-]{1,40}', name), 'Use a simple view slot name')
    folder = SLOTS / name
    require(folder.resolve() == folder, 'Redirected view slot')
    return folder


def independent(file):
    require(file.resolve() == file and file.is_file() and file.stat().st_nlink == 1,
            'Expected a local, independent file')
    return file.read_bytes()


def request(folder, plugin, squares):
    """Bind the exact ESP scanned by the rays and choose only planned squares."""
    require(folder.resolve() == folder and folder.is_dir(), 'Missing private view slot')
    require({item.name for item in folder.iterdir()} == {'plan.json'}, 'Use a fresh plan')
    plan = json.loads(independent(folder / 'plan.json'))
    target = plan['capture']
    available = {land.place: land for land in LANDS.values() if supported(land)}
    require(target['place'] in available, 'Unknown hall interior')
    require(0 < target['cell'] <= 0xffffff, 'Missing room number')
    require(sha256(independent(plugin)).hexdigest() == target['plugin'], 'The hall build changed')
    require(plan['build'] == target['plugin'][:16] and not plan['day'], 'Expected an interior plan')
    for name, expected in target['meshes'].items():
        mesh = plugin.parent / name
        require(mesh.is_relative_to(plugin.parent) and mesh.resolve() == mesh, 'Unexpected model path')
        actual = sha256(independent(mesh)).hexdigest()[:16] if mesh.is_file() else None
        require(actual == expected, 'The hall geometry changed')
    names = squares.split(',') if squares else list(plan['squares'])
    require(names and len(set(names)) == len(names), 'Choose distinct squares')
    for name in names:
        require(re.fullmatch(r'[A-Z]+[1-9][0-9]*', name) and name in plan['squares'], 'Unknown square')
    return plan, names


def worker(root, wire):
    local = Path(wire.__file__).resolve().parents[1]
    require(root.parent == local and root.resolve() == root
            and re.fullmatch(r'private-wire-[\w-]+', root.name)
            and wire.WIRE == root / 'wire' and wire.WIRE.resolve() == wire.WIRE,
            'Use an isolated private worker')
    for key, expected in (('FC_FLAT_GAME', local / 'cast-runtime/local/flat-capture/game'),
                          ('FC_FLAT_STUDIO', local / 'route-2077')):
        require(Path(os.environ.get(key, '')) == expected, 'Expected the project test copy')


class Room:
    """The camera cannot proceed in a menu, a different room or a replacement process."""

    def __init__(self, wire, guard, pid, index, cell):
        self.wire = wire
        self.guard = guard
        self.pid = pid
        require(0 < index < 255 and 0 < cell <= 0xffffff, 'Invalid room identity')
        self.cell = f'form {index:02X}{cell:06X} kind 57'

    def state(self):
        self.guard()
        value = self.wire.state()
        require(self.wire.alive() and value.get('process') == str(self.pid), 'Worker changed')
        require(value.get('cell') == self.cell, 'Wrong room')
        require(all(value.get(key) == '0' for key in ('loading', 'main_menu', 'any_menu')),
                'A menu or load obscures the room')
        return value

    def alive(self):
        self.state()
        return True

    def console(self, command):
        self.state()
        require(self.wire.order('console', command) == 'done: ' + command, 'Camera command refused')

    def run(self, lines):
        self.state()
        result = self.wire.script('begin function {}\n' + lines + '\nSetFunctionValue 1\nend')
        require(result in ('1', '1.0'), 'Camera script refused')

    def picture(self, path):
        self.state()
        require(path == self.wire.WIRE / 'one.png', 'Use the private wire scratch file')
        require(self.wire.sight(path) is True, 'The worker did not supply a picture')
        self.state()
        return path


def complete(folder, plan, names):
    """Require every view before the worker can keep any diagnostic pictures."""
    pictures = folder / 'pictures'
    expected = {view for name in names for view in picture_set(plan, name)}
    require({file.name for file in pictures.iterdir()} == expected, 'Incomplete picture set')
    require(sum((pictures / name).stat().st_size for name in expected) <= LIMIT,
            'Inspection exceeded its scratch budget')
    for name in names:
        show.check_views(folder, plan, name)
    show.record(folder, plan, names)
    notes = Notes(folder)
    require(all(notes.current(name) for name in names), 'Unverified picture set')


def inspect(wire, room, guard, pid, folder, plugin, squares):
    plan, names = request(folder, plugin, squares)
    target = plan['capture']
    room.enter(target['place'])
    index = int(float(wire.script('GetModIndex "OpenNV.esp"')))
    game = Room(wire, guard, pid, index, target['cell'])
    require(wire.wait('cell', game.cell, 15), 'No private room arrival')
    game.run('SetInCharGen 0\nEnablePlayerControls')
    camera = show.Camera(game, wire.WIRE)
    work = wire.WIRE / 'inspection'
    work.mkdir()
    (work / 'plan.json').write_text(json.dumps(plan), encoding='utf-8')
    pictures = work / 'pictures'
    pictures.mkdir()
    done = show.tour(camera, plan, pictures, names, time.time() + 420)
    require(done == names, 'Not all requested squares were photographed')
    game.state()
    complete(work, plan, done)
    # A rebuild or an occupied destination invalidates this disposable run.
    current, _ = request(folder, plugin, squares)
    require(current == json.loads((work / 'plan.json').read_bytes()), 'The survey changed')
    pictures.rename(folder / 'pictures')
    (work / 'pictured.json').rename(folder / 'pictured.json')
    print('PRIVATE_ROOM_VIEWS', target['place'], 'squares', *done, flush=True)
