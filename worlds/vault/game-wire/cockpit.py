"""The cockpit: one flat New Vegas held open and driven live, by hand or by a test, over a page on this computer.

The page shows the game's picture, what the rays find around the driver and what he can use. A click walks him there or uses the thing. The same
orders come from a program:  python cockpit.py '{"go": [x, y]}'   see | go | use | press | hold | turn | load | leg | stop | end
FC_FROM names the milestone of mojave_loop to begin with. The address, with its key, stands in local/cockpit.url while the game runs.
"""
import http.server
import importlib
import io
import json
import os
from pathlib import Path
import queue
import secrets
import shutil
import sys
import threading
import time
import traceback

ADDRESS = Path(__file__).resolve().parents[1] / 'cockpit.url'
KEYS = {'forward': 0, 'back': 1, 'left': 2, 'right': 3, 'use': 5, 'jump': 12}
MENU = {'garage': 68, 'enter': 28, 'escape': 1, 'up': 200, 'down': 208, 'west': 203, 'east': 205}          # scan codes, for the boxes a mod draws itself
RELOADED = ('eyes', 'on_foot', 'at_the_wheel', 'recovery_wire', 'home_wire', 'mojave_loop')


class Stopped(Exception):
    pass


class Cockpit:
    def __init__(self, profile):
        import mojave_loop
        self.profile, self.jobs, self.log = profile, queue.Queue(), []
        self.job, self.stop, self.seen, self.buttons, self.jpeg, self.wanted = '', False, {}, [], b'', 0.
        self.over = self.loading = False

    def say(self, *words):
        line = f'{time.strftime("%H:%M:%S")} ' + ' '.join(map(str, words))
        self.log = [*self.log[-199:], line]
        print('Cockpit', line, flush=True)

    # --- what is seen ------------------------------------------------------------------------------------------------------------------------

    def closed(self):
        """Eyes shut while the game loads: it does not finish when it is asked things and read from at the same time."""
        import wire
        state = wire.state()
        return self.loading or state.get('loading') != '0' or state.get('main_menu') != '0'

    def watch(self):
        """The state of things, some ten times a second."""
        import boxes
        import eyes
        while not self.over:
            if self.closed():
                self.seen, self.buttons = {'blind': 'loading'}, []
                time.sleep(.2)
                continue
            began = time.monotonic()
            try:
                seen = eyes.look(things=True)
                self.buttons = boxes.buttons() if seen['menu'] == 1001 else []
                self.seen = seen
            except Exception as error:                      # a loading game sees nothing
                self.seen = {'blind': str(error)[:160]}
            # A look holds the game up. Over a whole town it can cost half a second, so it never gets more than a tenth of the time.
            time.sleep(max(.1, 9 * (time.monotonic() - began)))

    def film(self):
        """Pictures only while somebody looks at them."""
        import wire
        from PIL import Image
        raw = wire.WIRE / 'cockpit.bmp'
        while not self.over:
            if time.monotonic() - self.wanted > 2 or self.closed():
                time.sleep(.1)
                continue
            if wire.order('picture', str(raw), 3) == 'taken':
                out = io.BytesIO()
                Image.open(raw).convert('RGB').resize((960, 540)).save(out, 'JPEG', quality=72)
                self.jpeg = out.getvalue()
            time.sleep(.06)

    # --- what is done ------------------------------------------------------------------------------------------------------------------------

    def place(self):
        import on_foot
        import wire
        cell = wire.state().get('cell', '')[-14:-8]
        return next((name for name, (_, cells) in on_foot.PLACES.items() if any(f'{one:06X}' == cell for one in cells)), None)

    def now(self, order):
        """What cannot wait: keys, turning the head, stopping."""
        import on_foot
        import private_keys
        from room import do
        if 'stop' in order:
            self.stop = True
            on_foot.let_go()
        elif 'hold' in order:
            private_keys.set_key(*[private_keys.binding(KEYS[name]) for name in order['hold'].split()] or [0])
        elif 'tap' in order:
            key = order['tap']
            private_keys.press(MENU[key] if key in MENU else int(key), .12)          # a name, or any scan code
        elif 'turn' in order:
            side, down = map(float, order['turn'])
            do(f'player.SetAngle Z ((player.GetAngle Z) + ({side:.2f}))', f'player.SetAngle X ((player.GetAngle X) + ({down:.2f}))')
        else:
            self.jobs.put(order)

    def act(self, order):
        import boxes
        import mojave_loop
        import on_foot
        verb, what = next(iter(order.items()))
        if verb == 'go':
            return on_foot.walk(self.place(), [*map(float, what[:2]), 0.], near=float(order.get('near', 60)))
        if verb == 'use':
            form = int(what, 16)
            plugin = 'OpenNV.esp' if form >> 24 == 0x12 else 'FalloutNV.esm'
            number = f'{form & 0xFFFFFF:06X}'
            spot = on_foot.where(on_foot.thing(number, plugin))
            on_foot.walk(self.place(), spot, near=float(order.get('near', 110)))
            return on_foot.use(number, plugin)
        if verb == 'press':
            return boxes.press(what)
        if verb == 'load':
            places = {'licensed': mojave_loop.VAULT, 'awake': mojave_loop.HOUSE, 'discharged': mojave_loop.HOUSE,
                      'goodsprings': mojave_loop.MOJAVE, 'repaired': mojave_loop.MOJAVE, 'home': mojave_loop.YARD}
            self.loading = True
            try:
                time.sleep(.5)
                return mojave_loop.load(what, places[what])
            finally:
                self.loading = False
        if verb == 'leg':
            legs = {'hill': mojave_loop.hill, 'doctor': mojave_loop.doctor, 'bag': mojave_loop.bag, 'goodsprings': mojave_loop.goodsprings,
                    'license': mojave_loop.license_signed, 'repair': mojave_loop.repair, 'home': lambda _: mojave_loop.drive_home(), 'reload': mojave_loop.reloaded}
            return legs[what](self.profile)
        if verb == 'end':
            self.over = True
            return
        raise ValueError(f'No such order: {verb}')

    def run(self):
        import on_foot
        import wire
        heard = time.monotonic()
        while not self.over and time.monotonic() - heard < 60:              # a game between two places is quiet, not gone
            if wire.alive():
                heard = time.monotonic()
            try:
                order = self.jobs.get(timeout=.5)
            except queue.Empty:
                continue
            self.stop, self.job = False, json.dumps(order)
            self.say('>', self.job)
            try:
                self.fresh()
                self.say('done', self.act(order))
            except Stopped:
                self.say('stopped')
            except Exception as error:
                self.say('FAILED', error)
                traceback.print_exc()
            finally:
                on_foot.let_go()
                self.job = ''

    def fresh(self):
        """The tests as they are on disk now, so that a change needs no new game. Every look can be stopped."""
        for name in RELOADED:
            importlib.reload(importlib.import_module(name))
        import eyes
        import on_foot
        plain, say = eyes.look, on_foot.say

        def look(*args, **more):
            if self.stop and threading.current_thread() is threading.main_thread():
                raise Stopped
            return plain(*args, **more)

        def told(*words):
            self.log = [*self.log[-199:], f'{time.strftime("%H:%M:%S")} ' + ' '.join(map(str, words))]
            say(*words)
        eyes.look, on_foot.say = look, told


def serve(cockpit):
    key = secrets.token_urlsafe(18)
    page = Path(__file__).with_name('cockpit.html')

    class Door(http.server.BaseHTTPRequestHandler):
        def allowed(self):
            """Only from this computer, by its own name, with the key: another web page must not be able to give orders."""
            host = f'127.0.0.1:{self.server.server_port}'
            if self.headers.get('Host') == host and self.path.partition('?')[2].startswith(key):
                return True
            self.send_error(403)
            return False

        def send(self, kind, what):
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(what)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(what)

        def do_GET(self):
            if not self.allowed():
                return
            name = self.path.partition('?')[0]
            if name == '/':
                self.send('text/html; charset=utf-8', page.read_bytes())
            elif name == '/see':
                self.send('application/json', json.dumps({**cockpit.seen, 'buttons': cockpit.buttons, 'job': cockpit.job, 'log': cockpit.log[-40:]}).encode())
            elif name == '/picture':
                cockpit.wanted = time.monotonic()
                self.send('image/jpeg', cockpit.jpeg)
            else:
                self.send_error(404)

        def do_POST(self):
            if not self.allowed():
                return
            try:
                order = json.loads(self.rfile.read(min(int(self.headers.get('Content-Length', 0)), 4096)))
                cockpit.now(order)
            except Exception as error:
                self.send_error(400, str(error)[:80].replace('\n', ' '))
                return
            self.send('application/json', b'{"heard": true}')

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Door)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    import wire
    ADDRESS.write_text(f'http://127.0.0.1:{server.server_port}/?{key}')
    ADDRESS.with_suffix('.wire').write_text(str(wire.WIRE), encoding='utf-8')          # whose game this is: others may be running theirs
    return server


def run(profile):
    from license_wire import notice
    from locker import require
    import wire
    require(wire.wait('main_menu', '1', 70), True, 'start menu')
    time.sleep(6)
    notice()
    cockpit = Cockpit(profile)
    threading.Thread(target=cockpit.watch, daemon=True).start()
    threading.Thread(target=cockpit.film, daemon=True).start()
    server = serve(cockpit)
    if begin := os.environ.get('FC_FROM'):
        cockpit.jobs.put({'load': begin})
    try:
        cockpit.run()
    finally:
        cockpit.over = True
        server.shutdown()
        ADDRESS.unlink(missing_ok=True); ADDRESS.with_suffix('.wire').unlink(missing_ok=True)


def before_launch(profile):
    import mojave_loop
    for save in mojave_loop.KEPT.glob('Mojave-*'):
        shutil.copyfile(save, profile / 'saves' / save.name)


def prepare(root):
    import mojave_loop
    return mojave_loop.prepare(root)


def __getattr__(name):
    """The mods, plugins and settings are those of the first job."""
    if name in ('PLUGINS', 'EXTRA_MODS', 'WISHES', 'NATIVE_SOUND', 'START_SECONDS'):
        import mojave_loop
        return getattr(mojave_loop, name)
    raise AttributeError(name)


def main():
    """An order from outside. Without one, what is seen."""
    from urllib.request import Request, urlopen
    base, _, key = ADDRESS.read_text().partition('?')
    if len(sys.argv) > 1 and sys.argv[1] != 'see':
        json.loads(sys.argv[1])
        urlopen(Request(f'{base}do?{key}', sys.argv[1].encode(), method='POST'), timeout=10).read()
        time.sleep(.3)
    seen = json.loads(urlopen(f'{base}see?{key}', timeout=10).read())
    things = seen.pop('things', [])
    print(json.dumps({k: v for k, v in seen.items() if k != 'log'}))
    for one in sorted(things, key=lambda one: one['far'])[:14]:
        print(one)
    print('\n'.join(seen.get('log', [])[-12:]))


if __name__ == '__main__':
    main()
