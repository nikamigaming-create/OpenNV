"""A short film of the boat and the animals in Miami, from the running game.

python clip.py hold <minutes> [shots]  opens the game in the morning, films, and keeps it open (through lane.sh)
python clip.py <names of shots>        films them in the open game: driver outside gator mutant pelican flamingos neon
"""
import subprocess
import sys
import time

from boat import BOAT, LAND, SEAT, TOLD, steering
from game import SCRATCH, WIRE, Game, flat, said
from squad_orders import CHIEF, KNIGHT, ORDERS_MOD

UNIT, HERE = 70, SCRATCH / 'clip'
SIZE = 1920, 1080
WATER = (('bUseWaterReflections', 1), ('bUseWaterDepth', 1), ('bUseWaterDisplacements', 1), ('bAutoWaterSilhouetteReflections', 0), ('iWaterReflectWidth', 1024), ('iWaterReflectHeight', 1024), ('bForceHighDetailReflections', 1))
GATOR, GLIDE, GLORY, THIEF, PERCH, FLOCK, HERD, NIGHT = '000A16', '000909', '000A11', '000A12', '000A14', 0xa20, 30, '000802'
SIGN = (6, 7, 8, 9, 10, 13)
EVERYTHING = 'ref rBoat\nref rIt\nref rMod\nref rTo\nref rStart'


def of_land(form, name='rIt'): return f'let {name} := GetFormFromMod "{LAND}" "{form if isinstance(form, str) else f"{form:06X}"}"\n'


class Camera:
    def __init__(self):
        self.game = Game([], [], 0)

    def do(self, lines): return self.game.run(lines, EVERYTHING)

    def take(self):
        """Makes the player the camera: not hurt, held by nothing, with no menus on the picture. Once for every game, as those are switches."""
        taken = WIRE / 'camera'
        if not taken.exists():
            for switch in ('tgm', 'tcl', 'tm'): self.game.console(switch)
            taken.touch()
        # Two minutes without a key and the game would show the player from outside, with a view that wanders round.
        self.do(f'SetNumericGameSetting fVanityModeAutoDelay {10 ** 6}\nSetGlobalValue TimeScale 1\nplayer.SetAV Speedmult 100\nToggleFirstPerson 1\nlet rStart := CompileScript "HighWaterTrial/Film.txt"\nSetGameMainLoopCallback rStart 1 1 3')

    def eye(self, start, end, seconds, at=None, high=0):
        """From one place to another in metres, looking at something of the land. ``high``: units above its feet."""
        numbers = dict(zip(('X', 'Y', 'Z', 'ToX', 'ToY', 'ToZ'), (v * UNIT for v in (*start, *end))), High=high, Time=0, Lasts=seconds)
        self.do((of_land(at) + 'player.AuxVarSetRef "*HWEyeAt" rIt\n' if at else '') + '\n'.join(f'player.AuxVarSetFlt "*HWEye{name}" ({value})' for name, value in numbers.items()))

    def film(self, name, seconds):
        """Begins to record the game's window, and nothing but it. Ends by itself."""
        if (device := self.game.state().get('device', '0')) != '0': raise SystemExit(f'The game does not draw any more: {device}')
        flat.FAMILY.add(int(self.game.state()['process']))               # a program beside the one that opened the game may film it too
        window = next(h for h, words in flat.windows() if words == 'Fallout: New Vegas')
        HERE.mkdir(exist_ok=True)
        order = ['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', f'gfxcapture=hwnd={window}:capture_cursor=0:max_framerate=60', '-t', str(seconds), '-vf', 'hwdownload,format=bgra,fps=60', '-c:v', 'h264_nvenc', '-preset', 'p5', '-cq', '17', '-pix_fmt', 'yuv420p', str(HERE / f'{name}.mp4')]
        self.lasts = seconds
        self.tape = subprocess.Popen(order, stderr=subprocess.PIPE, text=True)
        time.sleep(1)

    def taped(self):
        """Waits for the end of a film and gives its complaints. When the game stops drawing it would never end."""
        try: return self.tape.communicate(timeout=self.lasts + 25)[1]
        except subprocess.TimeoutExpired:
            self.tape.kill()
            raise SystemExit(f'The film has stopped, the device says {self.game.state().get("device")}')

    def cut(self, name):
        said(name, self.taped() or 'filmed')
        steering(self.game, 0, 0)

    def boat(self, x, y, way):
        self.do(of_land(BOAT, 'rBoat') + f'rBoat.SetPosEx {x * UNIT} {y * UNIT} 4\nrBoat.SetAngleEx 0 0 {way}\nrBoat.AuxVarSetFlt "*HWSpeed" 0\nrBoat.AuxVarSetFlt "*HWRudder" 0\nplayer.AuxVarSetRef "*HWBoat" rBoat')

    def leave_boat(self): self.do(of_land(BOAT, 'rBoat') + 'player.SyncPos rBoat 0 0 "Null"\nplayer.AuxVarSetFlt "*HWAhead" 0')


def ready(camera):
    """Clears the picture of everything that is not the land."""
    game = camera.game
    camera.take()
    camera.eye((2, -90, 2), (4, -90, 2), 1, BOAT)
    if not game.until(lambda: abs(float(game.state()['x']) - 4 * UNIT) < 5, 5): raise SystemExit('The camera does not move')


def knight(c, drawer):
    """A knight of the squad, kept under the name that the script of the boat looks for."""
    c.do(f'let rMod := GetFormFromMod "{ORDERS_MOD}" "{CHIEF}"\nSetVariable "iActiveSquad" 1 rMod\nlet rMod := GetFormFromMod "{ORDERS_MOD}" "{KNIGHT}"\nlet rIt := player.PlaceAtMe rMod 1 100\nrIt.SetRestrained 1\nplayer.AuxVarSetRef {drawer}')
    time.sleep(1)


def driver(c):
    """What the driver sees, from the open sea into the street."""
    c.boat(1, -100, 0)
    c.do('player.AuxVarSetFlt "*HWEyeLasts" 0\nplayer.AuxVarSetFlt "*HWAhead" 1\n' + of_land(BOAT, 'rBoat') + f'player.SyncPos rBoat 0 0 "{SEAT}"')
    knight(c, '"*HWMate" rIt 0'), knight(c, '"*HWMate" rIt 1')
    time.sleep(1.5)
    c.film('driver', 12)
    steering(c.game, 1, 0), time.sleep(6)
    steering(c.game, 1, .35), time.sleep(1.2)
    steering(c.game, 1, -.35), time.sleep(1.2)
    steering(c.game, .3, 0)
    c.cut('driver')
    c.leave_boat()


def outside(c):
    """The boat passes the hotel. The camera stands on the water, a few metres beside its way."""
    c.leave_boat()
    if c.game.answer('SetFunctionValue (IsReference (player.AuxVarGetRef "*HWRider"))') != '1': knight(c, '"*HWRider" rIt')
    c.eye((2, -4.6, 1.9), (-1, -4.2, 1.7), 12, BOAT, 75)
    c.boat(46, 1, 270)
    time.sleep(1)
    c.film('outside', 10)
    steering(c.game, 1, 0)
    c.cut('outside')


def swim(c, form, start, end, seconds, deep):
    """Moves an animal along a line in the water, in metres. ``deep``: units from the water down to its feet."""
    way = dict(FromX=start[0] * UNIT, FromY=start[1] * UNIT, ToX=end[0] * UNIT, ToY=end[1] * UNIT, Time=0, Lasts=seconds, Deep=-deep)
    c.do(of_land(form) + 'rIt.Enable 0\nrIt.SetAV Aggression 0\nrIt.SetRestrained 1\nrIt.SetActorGravityMult 0\n' + '\n'.join(f'rIt.AuxVarSetFlt "*HW{k}" ({v})' for k, v in way.items()) + '\nplayer.AuxVarSetRef "*HWSwims" rIt')
    time.sleep(1)
    c.do(of_land(form) + of_land(GLIDE, 'rMod') + 'rIt.PlayIdle rMod')


def gator(c):
    c.boat(60, -60, 0)
    c.eye((2.5, 7.5, 1.1), (3.5, 7.7, 1.), 10, GATOR, 14)
    swim(c, GATOR, (-5, 11.5), (10, 10.2), 11, 21)
    c.film('gator', 9)
    c.cut('gator')


def mutant(c):
    """The gator on the terrace of the hotel: by day, then at night by the light of its own wounds and of the sign. Pictures and a few seconds of film."""
    c.do('player.AuxVarSetRef "*HWSwims" player\n' + of_land(THIEF) + 'rIt.Disable 0')
    c.do(of_land(GATOR) + 'rIt.Enable 0\nrIt.SetAV Aggression 0\nrIt.SetRestrained 1\nrIt.SetPosEx -875 1960 106\nrIt.SetAngleEx 0 0 150')
    views = dict(near=(-9.6, 22.6, 3.0), side=(-7.0, 29.5, 3.4), far=(-9.0, 16.5, 3.8))
    for light in ('day', 'night'):
        if light == 'night': c.do(of_land(NIGHT, 'rMod') + 'ForceWeather rMod 1\n' + ''.join(of_land(0xa00 + n) + 'rIt.Enable 0\n' for n in SIGN))
        for name, at in views.items():
            c.eye(at, at, 1, GATOR, 62)
            time.sleep(2.5)
            said(f'{light} {name}', c.game.picture(HERE / f'mutant-{light}-{name}.jpg'), c.game.state())
        c.eye(views['near'], (-10.4, 21.8, 2.6), 8, GATOR, 66)
        c.film(f'mutant-{light}', 8)
        c.cut(f'mutant-{light}')


def pelican(c):
    """It sits on the terrace, then flies over the street to the far roof."""
    c.eye((-16, 25, 3.), (-15.5, 25.2, 3.), 12, THIEF, 45)
    c.do(of_land(THIEF) + 'rIt.Enable 0\nrIt.SetAV Aggression 0\nrIt.SetRestrained 1\nrIt.SetPosEx -875 2065 106\nrIt.SetAngleEx 0 0 100\n' + '\n'.join(of_land(form, 'rMod') + f'rIt.AuxVarSetRef "*HW{name}" rMod' for name, form in (('Leave', '000918'), ('Arrive', '000919'), ('Fly', '00091A'))))
    time.sleep(2)
    c.film('pelican', 12)
    time.sleep(2.5)
    c.do(of_land(THIEF) + of_land(PERCH, 'rTo') + 'let rStart := CompileScript "HighWater/FlyStart.txt"\nCall rStart rIt rTo')
    c.cut('pelican')


def flamingos(c):
    c.do('player.AuxVarSetRef "*HWSwims" player')
    for n in range(HERD): c.do(of_land(FLOCK + n) + 'rIt.Enable 0\nrIt.SetAV Aggression 0\nrIt.SetRestrained 1')
    c.eye((8, 62.5, 1.9), (2, 63, 1.7), 9, FLOCK, 70)
    time.sleep(2)
    c.eye((8, 62.5, 1.9), (2, 63, 1.7), 9, FLOCK, 70)
    c.film('flamingos', 9)
    c.cut('flamingos')


def neon(c):
    """At night, under the sign: Old Glory swims through its light."""
    c.do(of_land(NIGHT, 'rMod') + 'ForceWeather rMod 1\n' + ''.join(of_land(0xa00 + n) + 'rIt.Enable 0\n' for n in SIGN))
    c.boat(4.5, -5, 335)
    c.eye((2, -13, 2.8), (1, -11.5, 2.6), 17, 0xa06, 60)
    time.sleep(3)
    swim(c, GLORY, (-24, 6), (26, 8), 17, 118)
    c.film('neon', 14)
    c.cut('neon')


SHOTS = {f.__name__: f for f in (driver, outside, gator, mutant, pelican, flamingos, neon)}


def hold(minutes, *names):
    from hold import MODS, PLUGINS
    with Game({'Morning': SCRATCH / 'morning', **MODS}, PLUGINS, minutes, SIZE, WATER) as game:
        game.enter('HWMiami', 210, -7000, 60, f'player.AuxVarSetFlt "*HWBeat" {TOLD}')
        said('entered', game.state())
        ready(Camera())
        said('ready', game.picture(HERE / 'ready.jpg'))
        shoot(names or SHOTS)
        end = time.time() + minutes * 60 - 150
        while time.time() < end and game.until(game.alive, 20) and not (WIRE / 'end').exists(): time.sleep(1)


def shoot(names):
    camera = Camera()
    for name in names: SHOTS[name](camera)


if __name__ == '__main__':
    if sys.argv[1] == 'hold': hold(float(sys.argv[2]), *sys.argv[3:])
    else: shoot(sys.argv[1:])
