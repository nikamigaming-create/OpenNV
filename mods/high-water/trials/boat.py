"""Can the player drive the airboat? Sits the player down in it, steers it, and measures boat and player.

python boat.py        while hold.py holds the game
"""
import math
import time

from game import SCRATCH, Game, said

LAND, BOAT, HERE = 'HighWater.esp', '000A0B', SCRATCH / 'look'
START, TOLD = (210, -7000), 8                                           # out on the open sea; the beat in which nothing happens any more
SEAT = 'Seat'
COURSE = (('away', 1, 0, 5), ('to the left', 1, -1, 4), ('straight', 1, 0, 2), ('to the right', 1, 1, 6), ('let go', 0, 0, 3), ('backwards', -1, 0, 3))      # push, steering, seconds


def steering(game, push, steer):
    """What helm/ makes of it: the boat takes this for the player's keys."""
    game.run(f'player.AuxVarSetFlt "*HWTrialPush" ({push})\nplayer.AuxVarSetFlt "*HWTrialSteer" ({steer})')


class Boat:
    """The real airboat on the real sea, while the story counts as told: then it only sees to the boat."""
    def __init__(self, game):
        self.game = game
        self.do(f'player.AuxVarSetFlt "*HWBeat" {TOLD}\nb.SetPosEx {START[0]} {START[1]} 4\nb.SetAngleEx 0 0 180\nplayer.AuxVarSetRef "*HWBoat" b\nplayer.SyncPos b 0 0 "{SEAT}"\nToggleFirstPerson 1')

    def do(self, body): return self.game.run(f'let b := GetFormFromMod "{LAND}" "{BOAT}"\n{body}', 'ref b')
    def places(self):
        """Boat and player in one moment: x, y, z of each and the way the boat looks."""
        return tuple(map(float, self.game.answer(f'let b := GetFormFromMod "{LAND}" "{BOAT}"\nlet s := $(b.GetPos X) + " " + $(b.GetPos Y) + " " + $(b.GetPos Z) + " " + $(player.GetPos X) + " " + $(player.GetPos Y) + " " + $(player.GetPos Z) + " " + $(b.GetAngle Z)\nSetFunctionValue s', 'ref b\nstring_var s').split()))

    def drive(self, name, push, steer, seconds):
        steering(self.game, push, steer)
        end, before, now = time.time() + seconds, self.places(), None
        turned, off = 0., []
        last = before
        while time.time() < end:
            now = self.places()
            turned += (now[6] - last[6] + 180) % 360 - 180
            off.append(math.dist(now[:2], now[3:5]))
            last = now
        speed = float(self.game.answer(f'let b := GetFormFromMod "{LAND}" "{BOAT}"\nSetFunctionValue (b.AuxVarGetFlt "*HWSpeed")', 'ref b'))
        said(name, f'{math.dist(before[:2], now[:2]):.0f} units, turned {turned:.0f} degrees, speed {speed:.0f}, player {min(off):.0f} to {max(off):.0f} units from the middle of the boat, frames {self.game.state().get("fps")}')


def main():
    game = Game([], [], 0)
    game.console('tgm')
    game.run(f'player.AuxVarSetFlt "*HWBeat" {TOLD}')
    said('arrived', game.move('HWMiami', *START, 60))
    boat = Boat(game)
    time.sleep(1.5)
    said('seated', boat.places())
    said('picture', game.picture(HERE / 'boat0.jpg'))
    for n, leg in enumerate(COURSE):
        boat.drive(*leg)
        if n in (0, 3): game.picture(HERE / f'boat{n + 1}.jpg')
    boat.do('player.SyncPos b 0 0 "Null"\nplayer.AuxVarErase "*HWBoat"')


if __name__ == '__main__': main()
