"""Plays the opening of High Water from the dark water to the title, and says for every beat when it came,
how smooth it was and where the player stood. Takes pictures on the way.

python play.py [first beat]        in a game of its own, or ``play.main()`` while another program holds one
"""
import math
import sys
import time

from boat import steering
from game import SCRATCH, Game, said

UNIT, REFS = 70, 0xa00
BOAT, THIEF, GATORS = REFS + 0x0b, REFS + 0x12, range(REFS + 0x16, REFS + 0x1a)
STRIDE = .42                                                            # metres between two places of somebody who walks here
BEATS = ('begins', 'dark water', 'the sign', 'Old Glory', 'to the landing', 'the pelican', 'the walkway', 'the fog', 'done')
WAITING_PLACE, RAFT = (0., -48.), (-4.9, 22.4)                          # metres: where the boat lies while Old Glory swims past; the landing
TO_THE_TERRACE = ((-7.9, 23.), (-8.7, 24.6), (-11., 26.))
TO_THE_ROOF = ((-9.4, 37.9), (-6.5, 38.), (2., 38.), (11.5, 38.), (13.2, 34.), (13.2, 27.6), (15.5, 27.6), (20.5, 34.))


class Player:
    """Somebody who steers the boat and walks. No key is pressed, because the game takes none while another window is in front."""
    LAND = 'HighWater.esp'

    def __init__(self, game):
        self.game, self.start, self.beat, self.shots, self.worst = game, time.time(), -1, 0, 0.

    def value(self, what): return self.game.number(what)
    def at(self): return self.value('player.GetPos X') / UNIT, self.value('player.GetPos Y') / UNIT
    def kept(self, name): return self.value(f'player.AuxVarGetFlt "*HW{name}"')
    def of(self, place, what): return float(self.game.answer(f'let rIt := GetFormFromMod "{self.LAND}" "{place:06X}"\nSetFunctionValue (rIt.{what})', 'ref rIt'))

    def watch(self):
        """Notes a new beat, and the slowest frame of the one before."""
        state = self.game.state()
        self.worst = max(self.worst, float(state.get('slowest_ms', 0)))
        beat = int(self.kept('Beat'))
        if beat != self.beat:
            said(f'{time.time() - self.start:5.0f} s, beat {beat}', f'{BEATS[beat]}, player at {self.at()}, {state.get("fps")} frames, slowest so far {self.worst:.0f} ms')
            self.beat, self.worst = beat, 0.
        return beat

    def picture(self, name):
        self.shots += 1
        self.game.picture(SCRATCH / f'look/play-{self.shots:02d}-{name}.jpg')

    def look(self, way, down=0): self.game.run(f'player.SetAngle Z {way}\nplayer.SetAngle X {down}')
    def look_at(self, x, y, down=0):
        """Turns to a place in metres."""
        here = self.at()
        self.look(math.degrees(math.atan2(x - here[0], y - here[1])), down)

    def wait(self, true, seconds):
        end = time.time() + seconds
        while time.time() < end:
            self.watch()
            if true(): return True
            time.sleep(.15)
        return False

    def steer(self, push, side): steering(self.game, push, side)

    def drive(self, goal, near, seconds=60):
        """Steers the boat to a place."""
        end = time.time() + seconds
        while time.time() < end:
            self.watch()
            x, y, way = self.of(BOAT, 'GetPos X') / UNIT, self.of(BOAT, 'GetPos Y') / UNIT, self.of(BOAT, 'GetAngle Z')
            if math.dist((x, y), goal) < near or self.beat > 4: break
            off = (math.degrees(math.atan2(goal[0] - x, goal[1] - y)) - way + 180) % 360 - 180
            self.steer(1, max(-1, min(1, off / 20)))
        self.steer(0, 0)
        return math.dist((x, y), goal) < near

    def walk(self, places, near=.8, seconds=14):
        """Goes from one place to the next in strides. Walls stop it and steps lift it, as they do with a player. Says where it got stuck."""
        for place in places:
            end = time.time() + seconds
            while math.dist(self.at(), place) > near:
                if time.time() > end: return said('stuck', f'at {self.at()} on the way to {place}, height {self.value("player.GetPos Z"):.0f}')
                self.look_at(*place)
                self.watch()
                (x, y), far = self.at(), math.dist(self.at(), place)
                x, y = (a + (b - a) * min(1, STRIDE / far) for a, b in zip((x, y), place))
                self.game.run(f'player.SetPosEx {x * UNIT} {y * UNIT} ((player.GetPos Z) + 24)')
        return True


def sea(player):
    player.wait(lambda: player.beat == 1, 20)
    time.sleep(3)
    player.look(0), player.picture('dark')
    said('reached the waiting place', player.drive(WAITING_PLACE, 9))
    player.look(0)
    player.wait(lambda: player.beat == 2, 60)
    time.sleep(.6), player.picture('sign-first')
    time.sleep(4.5), player.picture('sign')
    player.wait(lambda: player.beat == 3, 20)
    for n in range(4):
        time.sleep(6)
        player.look_at(player.of(REFS + 0x11, 'GetPos X') / UNIT, player.of(REFS + 0x11, 'GetPos Y') / UNIT, 2), player.picture(f'glory{n}')
    player.wait(lambda: player.beat == 4, 40)
    said('reached the raft', player.drive(RAFT, 3))
    player.wait(lambda: player.beat == 5, 10)


def terrace(player):
    player.picture('landed')
    said('walked up', player.walk(TO_THE_TERRACE))
    player.look_at(player.of(THIEF, 'GetPos X') / UNIT, player.of(THIEF, 'GetPos Y') / UNIT, 8), player.picture('thief')
    came = player.wait(lambda: player.kept('Act') == 2, 45)
    player.picture('snatch')
    player.wait(lambda: player.kept('Act') == 3, 6)
    time.sleep(1.2)
    player.look_at(player.of(THIEF, 'GetPos X') / UNIT, player.of(THIEF, 'GetPos Y') / UNIT), player.picture('flight')
    said('the pelican came', came), said('stolen', player.game.answer('let rGear := player.AuxVarGetRef "*HWGear"\nSetFunctionValue rGear', 'ref rGear'))
    player.wait(lambda: player.beat == 6, 40)


def walkway(player):
    said('walked to the middle', player.walk(TO_THE_ROOF[:3]))
    for n in range(4): time.sleep(2.5), player.picture(f'gators{n}')
    dead = lambda: sum(player.of(g, 'GetDead') for g in GATORS)
    said('the squad killed all', (player.wait(lambda: dead() == 4, 75), dead()))
    player.picture('after')
    if dead() < 4:                                                         # the rest of the story is wanted all the same
        for g in GATORS: player.game.run(f'let rIt := GetFormFromMod "{player.LAND}" "{g:06X}"\nrIt.Kill', 'ref rIt')
    said('walked up to the roof', player.walk(TO_THE_ROOF[3:]))
    time.sleep(1.5), player.look(310, 25), player.picture('dropped')
    player.game.run('let rGear := player.AuxVarGetRef "*HWGear"\nif (player.GetItemCount rGear) == 0\nplayer.AddItem rGear 1 1\nendif', 'ref rGear')      # picking up is a key press that needs an eye
    player.wait(lambda: player.beat == 7, 10)


def fog(player):
    player.walk(((20.5, 39.8),))
    player.look_at(5, 69, 3)
    for name, at in (('one', 5.5), ('five', 9.5), ('thirty', 14.), ('title', 18.)):
        player.wait(lambda: player.kept('Clock') > at, 20)
        player.picture(name)
    player.wait(lambda: player.beat == 8, 20)


def opening(player):
    for scene in (sea, terrace, walkway, fog): scene(player)
    said('ended with beat', int(player.kept('Beat')))


def main():
    game = Game([], [], 0)
    game.console('tgm')
    # Another trial may have used the boat and told the story to keep still.
    game.run(f'let rBoat := GetFormFromMod "{Player.LAND}" "{BOAT:06X}"\nrBoat.SetPosEx 210 -7000 4\nrBoat.SetAngleEx 0 0 0\nrBoat.AuxVarSetFlt "*HWSpeed" 0\nplayer.AuxVarSetFlt "*HWClock" 0\nplayer.AuxVarSetFlt "*HWCrew" 0\nplayer.AuxVarSetFlt "*HWAboard" 0\nplayer.AuxVarSetFlt "*HWBeat" 0', 'ref rBoat')
    said('arrived', game.move('HWMiami', 210, -7000, 60))
    opening(Player(game))


if __name__ == '__main__':
    from hold import MODS, PLUGINS
    with Game(MODS, PLUGINS, 14) as held:
        held.enter('HWMiami', 210, -7000, 60)
        main()
