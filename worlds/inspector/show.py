"""Takes the pictures of a land in the running New Vegas: every square from above, from four sides and from below, what a person sees all round, and every fault the rays found.

It opens the game through ``game.py`` of High Water and never by itself. Started by ``go.sh``, which waits for a turn.
"""
import json
import math
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from notes import SIDES, evidence, picture_set

EYES, WINDOW = 118, 1080                        # units over the feet, and pixels per side
SIGHT = 100                                     # leave overlap at the seams between cube faces
SMALL, DOME = 512, (2048, 1024)                 # one view on a sheet, and the picture of everything round somebody
NOON, MIDNIGHT = 12, 0
SETTLE = .3                                     # seconds: a quick turn leaves a blur
RESERVE = 45                                    # seconds kept for closing
FACES = (('north', 0, 0), ('east', 90, 0), ('south', 180, 0), ('west', 270, 0), ('up', 0, -89), ('down', 0, 89))
BESIDE = (-70000, -2000, 9000)                  # in the Mojave: a way in for games that take no room from the start menu


class Camera:
    def __init__(self, game, wire):
        self.game, self.flies, self.focus = game, False, 0
        self.wire = wire
        for switch in ('tgm', 'tm'):
            game.console(switch)
        game.run('SetNumericGameSetting fVanityModeAutoDelay 1000000\nplayer.SetWeaponOut 0\nToggleFirstPerson 1\nSetNumericINISetting "bDisableAutoVanityMode:General" 1')
        game.console(f'fov {SIGHT}')
        time.sleep(1)

    def fly(self, on):
        if on != self.flies:
            self.game.console('tcl')
            self.flies = on

    def put(self, place, way, down):
        """Eyes at ``place``, looking ``way`` (0 is north, clockwise) and ``down`` degrees."""
        x, y, z = place
        self.game.run(f'player.SetPosEx ({x:.1f}) ({y:.1f}) ({z - EYES:.1f})\nplayer.SetAngle Z {way % 360:.2f}\nplayer.SetAngle X ({down:.2f})')

    def turn(self, way, down):
        self.game.run(f'player.SetAngle Z {way % 360:.2f}\nplayer.SetAngle X ({down:.2f})')

    def picture(self, wait=SETTLE):
        time.sleep(wait)
        said = self.game.picture(self.wire / 'one.png')
        if not isinstance(said, Path):
            raise SystemExit(f'No picture: {said}')
        with Image.open(said) as original:
            if original.size != (WINDOW, WINDOW):
                raise ValueError(f'Expected a square inspection view, got {original.size}')
            return np.asarray(original.convert('RGB'))

    def at(self, place, target):
        """Eyes at ``place``, looking at ``target``."""
        way = np.array(target, float) - place
        self.put(place, math.degrees(math.atan2(way[0], way[1])), -math.degrees(math.atan2(way[2], math.hypot(way[0], way[1]))))

    def measure(self):
        """How wide the camera really sees: two looks that are 30 degrees apart must show the same things where they overlap."""
        self.turn(20, 0)
        first = self.picture(1).astype(np.float32)
        self.turn(50, 0)
        second = self.picture(1).astype(np.float32)
        if np.array_equal(first, second) or min(first.std(), second.std()) < 1:
            raise ValueError('The two calibration views are static or blank')
        side = first.shape[0]
        grid = np.arange(0, side, 4, np.float32)
        x, y = np.meshgrid(grid, grid)
        best = None
        for focus in np.linspace(.34, .8, 93) * side:
            ways = np.stack([x - side / 2, np.full_like(x, focus), side / 2 - y], -1)
            here = _shown(first, ways, 0, 0, focus)
            there, seen = _shown(second, ways, 30, 0, focus, told=True)
            wrong = float(np.abs(here - there)[seen].mean())
            if best is None or wrong < best[0]:
                best = wrong, focus
        self.focus = best[1]
        print(f'the camera sees {math.degrees(2 * math.atan(side / 2 / self.focus)):.1f} degrees, difference {best[0]:.1f}', flush=True)

    def dome(self):
        """Everything round the eyes in one picture: north in the middle, up at the top."""
        wide, tall = DOME
        around, up = np.meshgrid((np.arange(wide) + .5) / wide * 2 * np.pi - np.pi, np.pi / 2 - (np.arange(tall) + .5) / tall * np.pi)
        ways = np.stack([np.cos(up) * np.sin(around), np.cos(up) * np.cos(around), np.sin(up)], -1).astype(np.float32)
        whole = np.zeros((tall, wide, 3), np.float32)
        nearest = np.full((tall, wide), -2., np.float32)
        for _, way, down in FACES:
            self.turn(way, down)
            face = self.picture().astype(np.float32)
            shown, seen = _shown(face, ways, way, down, self.focus, told=True)
            ahead = _turned(ways, way, down)[..., 1]
            better = seen & (ahead > nearest)
            whole[better] = shown[better]
            nearest[better] = ahead[better]
        if np.any(nearest < 0):
            raise ValueError('The measured field of view left gaps in the panorama')
        return whole.astype(np.uint8)


def _turned(ways, way, down):
    """Looks as the camera has them that is turned ``way`` and ``down``: right, ahead, up."""
    a, b = math.radians(way), math.radians(down)
    right = np.array((math.cos(a), -math.sin(a), 0))
    ahead = np.array((math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), -math.sin(b)))
    return ways @ np.stack([right, ahead, np.cross(right, ahead)], 1).astype(np.float32)


def _shown(picture, ways, way, down, focus, told=False):
    """What a picture shows in each of the ways, and whether it shows them at all."""
    side = picture.shape[0]
    right, ahead, up = np.moveaxis(_turned(ways, way, down), -1, 0)
    ahead = np.where(ahead > 1e-3, ahead, np.nan)
    x, y = side / 2 + focus * right / ahead - .5, side / 2 - focus * up / ahead - .5
    seen = np.isfinite(x) & (x > -1) & (y > -1) & (x < side) & (y < side)
    shown = cv2.remap(picture, np.where(seen, x, 0).astype(np.float32), np.where(seen, y, 0).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return (shown, seen) if told else shown


def begin(game, land):
    """From the start menu into the first land."""
    if not game.until(lambda: game.alive() and game.state().get('main_menu') == '1', 150):
        raise SystemExit('The main menu never came')
    time.sleep(6)
    enter(game, land)
    if land.room and not game.until(lambda: _there(game), 25):
        game.run('player.MoveToCell WastelandNV {} {} {}'.format(*BESIDE))
        game.until(lambda: _there(game), 60)
        enter(game, land)
        time.sleep(5)
    if not game.until(lambda: _there(game), 90):
        raise SystemExit(f'Never arrived: {game.state()}')
    time.sleep(3)
    game.close_messages(quiet=8)
    game.run('SetInCharGen 0\nEnablePlayerControls')


def enter(game, land):
    if land.room:
        game.console(f'coc {land.place}')
    else:
        game.run('player.MoveToCell {} {} {} {}'.format(land.place, *land.start[0]))


def _there(game):
    state = game.state()
    return game.alive() and state.get('main_menu') == '0' and state.get('loading') == '0' and state.get('cell', 'no form') != 'no form'


def outside(camera, square, top):
    """A square from above, from eight bearings and from below."""
    low, high, floor = np.array(square['low']), np.array(square['high']), square['floor']
    middle, wide = (low + high) / 2, float(max(high - low))
    camera.fly(True)
    camera.put((*middle, floor + wide * .62), 0, 89)
    views = {'from above': camera.picture(.6)}
    for name, x, y in SIDES:
        eyes = np.array((*(middle + np.array((x, y)) * wide * .72), floor + wide * .3))
        camera.at(eyes, (*middle, floor + wide * .04))
        views[name] = camera.picture()
    camera.put((*middle, floor - wide * .62), 0, -89)
    views['from below'] = camera.picture()
    return views


def standing(camera, spot):
    """Sets a person down and lets go. Gives the dome, and how far they fell."""
    x, y, z = spot
    camera.fly(False)
    camera.put((x, y, z + EYES + 6), 0, 0)
    time.sleep(.9)
    fell = z - float(camera.game.state()['z'])
    if abs(fell) > 40:
        camera.fly(True)
        camera.put((x, y, z + EYES), 0, 0)
    return camera.dome(), fell


def sheet(folder, name, views, day, night):
    """Saves every view of a square, and all of them on one picture."""
    for title, view in (*views.items(), ('by day', day), ('at night', night)):
        if view is not None:
            Image.fromarray(view).save(folder / f'{name} {title}.jpg', quality=88)
    rows = (len(views) + 3) // 4
    whole = Image.new('RGB', (4 * SMALL, (rows + int(day is not None or night is not None)) * SMALL))
    pen = ImageDraw.Draw(whole)
    for k, (title, view) in enumerate(views.items()):
        corner = k % 4 * SMALL, k // 4 * SMALL
        whole.paste(Image.fromarray(view).resize((SMALL, SMALL), Image.LANCZOS), corner)
        _words(pen, corner, f'{name} {title}')
    for title, dome, corner in (('by day' if night is not None else '', day, (0, rows * SMALL)), ('at night', night, (2 * SMALL, rows * SMALL))):
        if dome is not None:
            whole.paste(Image.fromarray(dome).resize((2 * SMALL, SMALL), Image.LANCZOS), corner)
            _words(pen, corner, f'{name} standing, {title}'.strip(', '))
    whole.save(folder / f'{name}.jpg', quality=90)


def _words(pen, corner, text):
    x, y = corner
    pen.text((x + 8, y + 5), text, fill=(255, 235, 120), font_size=22, stroke_width=3, stroke_fill=(0, 0, 0))


def marked(view):
    """The picture of a fault with a ring where it is."""
    picture = Image.fromarray(view)
    ImageDraw.Draw(picture).ellipse([WINDOW * .42, WINDOW * .42, WINDOW * .58, WINDOW * .58], outline=(255, 60, 40), width=3)
    return picture.resize((720, 720), Image.LANCZOS)


def hour(game, now):
    game.run(f'SetGlobalValue GameHour {now}')
    time.sleep(5)


def tour(camera, plan, folder, names, end):
    """All pictures of the wanted squares. Stops in time and says which are done."""
    game = camera.game
    if plan['day']:
        hour(game, NOON)
    first = plan['squares'][next(name for name in plan['squares'] if plan['squares'][name]['eyes'])]
    camera.fly(True)
    camera.put(np.array(first['eyes'][0]['at']) + (0, 0, EYES), 20, 0)
    if not camera.focus:
        camera.measure()
    seen, done = {}, []
    late = lambda: time.time() > end - RESERVE or not game.alive()
    for name in names:
        if late():
            break
        square = plan['squares'][name]
        views = outside(camera, square, plan['top'])
        day, fell = standing(camera, square['eyes'][0]['at']) if square['eyes'] else (None, 0)
        square['fell'] = round(fell, 1)
        for k, fault in enumerate(plan['faults']):
            if fault['square'] != name:
                continue
            if late():
                return done
            camera.fly(True)
            eyes = np.array(fault['camera'], float) + (0, 0, EYES)
            camera.at(eyes, fault['where'])
            marked(camera.picture()).save(folder / f'fault-{k:03d}.jpg', quality=88)
        if not plan['day'] or not square['eyes']:
            sheet(folder, name, views, day, None)
            done.append(name)
        else:
            seen[name] = views, day
    if seen and not late():
        hour(game, MIDNIGHT)
        for name, (views, day) in seen.items():
            if late():
                break
            camera.fly(True)
            camera.put(np.array(plan['squares'][name]['eyes'][0]['at']) + (0, 0, EYES), 0, 0)
            night = camera.dome()
            sheet(folder, name, views, day, night)
            done.append(name)
    return done


def check_views(folder, plan, name):
    """Every sheet, view and close-up of a square has to be a whole picture of its proper size."""
    views = picture_set(plan, name)
    for file in views:
        size = (WINDOW, WINDOW)
        if file == f'{name}.jpg':
            standing = bool(plan['squares'][name]['eyes'])
            size = (4 * SMALL, ((len(SIDES) + 2 + 3) // 4 + standing) * SMALL)
        elif file.startswith('fault-'):
            size = (720, 720)
        elif file.endswith((' by day.jpg', ' at night.jpg')):
            size = DOME
        with Image.open(folder / 'pictures' / file) as picture:
            if picture.format != 'JPEG' or picture.size != size:
                raise ValueError(f'Unexpected view dimensions or format for {file}')
            picture.load()


def record(folder, plan, done):
    """Notes which squares have pictures, and of which state of them."""
    file = folder / 'pictured.json'
    pictured = json.loads(file.read_text()) if file.exists() else {}
    for name in done:
        pictured[name] = plan['squares'][name] | {
            'day': time.strftime('%Y-%m-%d %H:%M'),
            'views': picture_set(plan, name),
            'evidence': evidence(folder, plan, name),
        }
    file.write_text(json.dumps(pictured, indent=1))


def main(wanted, minutes):
    """``wanted``: rows of a land, its folder and the names of its squares. All of them lie in the same plugin."""
    if not wanted:
        print('No changed squares to picture')
        return
    sys.path.append(str(Path(__file__).resolve().parents[2] / 'mods/high-water/trials'))
    import game as games

    end = time.time() + minutes * 60
    first = wanted[0][0]
    games.WIRE = wanted[0][1].parent / 'wire'
    mods = {'Inspected': first.plugin.parent, **{f'Also {k}': path for k, path in enumerate(first.also)}}
    game = games.Game(mods, [*first.plugins, first.plugin.name], minutes, size=(WINDOW, WINDOW), settings=games.WATER)
    games.flat.HOME = games.flat.ROOT / 'work/inspector-game'
    with game:
        begin(game, first)
        camera = Camera(game, games.WIRE)
        for land, folder, names in wanted:
            if land is not first:
                enter(game, land)
                time.sleep(3)
                game.until(lambda: _there(game), 40)
            print(land.title, game.state(), flush=True)
            plan = json.loads((folder / 'plan.json').read_text())
            pictures = folder / 'pictures'
            pictures.mkdir(exist_ok=True)
            done = tour(camera, plan, pictures, names, end)
            record(folder, plan, done)
            print(len(done), 'of', len(names), 'squares pictured', flush=True)
