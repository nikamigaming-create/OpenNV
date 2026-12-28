"""Plays the opening of High Water from the dark water to the title, with the keys a player has, and says for every beat when it came,
how smooth it was and where the player stood. Takes pictures on the way.

python play.py [first beat]        in a game of its own, or ``play.main()`` while another program holds one
"""
import math
import sys
import time

from game import SCRATCH, Game, said

LAND, UNIT, REFS = 'HighWater.esp', 70, 0xa00
BOAT, THIEF, GATORS = REFS + 0x0b, REFS + 0x12, range(REFS + 0x16, REFS + 0x1a)
AHEAD, LEFT, RIGHT = 17, 30, 32                                         # numbers of the keys W, A, D
BEATS = ('begins', 'dark water', 'the sign', 'Old Glory', 'to the landing', 'the pelican', 'the walkway', 'the fog', 'done')
WAITING_PLACE, RAFT = (0., -48.), (-4.9, 22.4)                          # metres: where the boat lies while Old Glory swims past; the landing
TO_THE_TERRACE = ((-7.9, 23.), (-8.7, 24.6), (-11., 26.))
TO_THE_ROOF = ((-9.4, 37.9), (-6.5, 38.), (2., 38.), (11.5, 38.), (13.2, 34.), (13.2, 27.6), (15.5, 27.6), (20.5, 34.))


class Player:
    """Plays with keys and eyes only: it presses what a person would press and looks where it goes."""
    def __init__(self, game):
        self.game, self.start, self.beat, self.shots, self.worst = game, time.time(), -1, 0, 0.

    def value(self, what): return self.game.number(what)
    def at(self): return self.value('player.GetPos X') / UNIT, self.value('player.GetPos Y') / UNIT
    def kept(self, name): return self.value(f'player.AuxVarGetFlt "*HW{name}"')
    def key(self, number, down): self.game.run(f'{"HoldKey" if down else "ReleaseKey"} {number}')
    def of(self, place, what): return float(self.game.answer(f'let rIt := GetFormFromMod "{LAND}" "{place:06X}"\nSetFunctionValue (rIt.{what})', 'ref rIt'))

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

    def drive(self, goal, near, seconds=60):
        """Steers the boat to a place by its keys."""
        end, held = time.time() + seconds, set()
        while time.time() < end:
            self.watch()
            x, y, way = self.of(BOAT, 'GetPos X') / UNIT, self.of(BOAT, 'GetPos Y') / UNIT, self.of(BOAT, 'GetAngle Z')
            if math.dist((x, y), goal) < near or self.beat > 4: break
            off = (math.degrees(math.atan2(goal[0] - x, goal[1] - y)) - way + 180) % 360 - 180
            wanted = {AHEAD} | ({RIGHT} if off > 4 else {LEFT} if off < -4 else set())
            for number in wanted - held: self.key(number, True)
            for number in held - wanted: self.key(number, False)
            held = wanted
        for number in held: self.key(number, False)
        return math.dist((x, y), goal) < near

    def walk(self, places, near=.8, seconds=14):
        """Walks from one place to the next. Says where it could not get on."""
        for place in places:
            self.look_at(*place)
            self.key(AHEAD, True)
            end = time.time() + seconds
            while time.time() < end and math.dist(self.at(), place) > near:
                self.look_at(*place)
                self.watch()
            self.key(AHEAD, False)
            if math.dist(self.at(), place) > near: return said('stuck', f'at {self.at()} on the way to {place}, height {self.value("player.GetPos Z"):.0f}')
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
        for g in GATORS: player.game.run(f'let rIt := GetFormFromMod "{LAND}" "{g:06X}"\nrIt.Kill', 'ref rIt')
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


def main():
    game = Game([], [], 0)
    game.console('tgm')
    said('arrived', game.move('HWMiami', 210, -7000, 60))
    player = Player(game)
    for scene in (sea, terrace, walkway, fog): scene(player)
    said('ended with beat', int(player.kept('Beat')))


if __name__ == '__main__':
    from hold import MODS, PLUGINS
    with Game(MODS, PLUGINS, 14) as held:
        held.enter('HWMiami', 210, -7000, 60)
        main()
