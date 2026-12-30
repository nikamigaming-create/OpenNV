"""Is the nest in the swamp deadly, but fair? An ordinary driver of the first level, without any help, walks in, wakes the mother, runs, comes
while she is away, and fights her beside the squad.

    hold.py 6 nest:pass+wake        walks in and out again; goes too near, is bitten, and runs
    hold.py 6 nest:away+fight       waits until she is in the water; the squad attacks her
"""
import math
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parents[1] / 'things'), str(Path(__file__).parents[2] / 'squad')]
import swamp
from game import SCRATCH, Game, said
from squad_orders import Squad

UNIT, WALK, RUN, STEP = 70, 1.9, 5.2, .25                                 # metres in a second, seconds
OUTSIDE, PART, FAR = (-24., 47.), (-4.6, 8.4), (-30., 60.)
MOTHER, HOME = '001427', '001444'
FIND = 'ref rIt\nref rCall\nref rTo\nref rOrders\nint iGot'


class Driver:
    def __init__(self):
        self.game, self.at = Game([], [], 0), None
        self.game.run('player.AuxVarSetFlt "_HWBeat" 8')
        self.game.move('HWGlades', OUTSIDE[0] * UNIT, OUTSIDE[1] * UNIT, 150)
        self.at = OUTSIDE
        self.do('let rIt := GetFormFromMod "FalloutNV.esm" "004485"\nplayer.AddItem rIt 240 1\nlet rIt := GetFormFromMod "FalloutNV.esm" "004336"\nplayer.AddItem rIt 1 1\nplayer.EquipItem rIt 0 1')
        said('driver', f'level {self.game.ask("player.GetLevel")}, health {self.health():.0f}')

    def do(self, lines): return self.game.run(lines, FIND)
    def of_her(self, what): return float(self.game.answer(f'let rIt := GetFormFromMod "HighWater.esp" "{MOTHER}"\nSetFunctionValue ({what})', FIND))
    def health(self): return self.game.number('player.GetAV Health')
    def dead(self): return self.game.number('player.GetDead') > 0

    def tell(self, when):
        her = [self.of_her(f'rIt.GetPos {axis}') / UNIT for axis in 'XY']
        anger = self.of_her('rIt.AuxVarGetFlt "*HWAnger"')
        said(when, f'health {self.health():.0f}, she is {self.of_her("player.GetDistance rIt") / UNIT:.0f} m away at {her[0]:.0f} {her[1]:.0f}, fights {self.of_her("rIt.IsInCombat"):.0f}, anger {anger:.2f}, her health {self.of_her("rIt.GetAV Health"):.0f}')

    def go(self, to, speed=WALK, name='on the way'):
        """The feet of the driver: small steps over the ground, as fast as somebody walks or runs."""
        way = math.degrees(math.atan2(to[0] - self.at[0], to[1] - self.at[1]))
        self.do(f'player.SetAngle Z {way:.1f}')
        start, begin, whole = time.time(), self.at, math.dist(self.at, to)
        told = 0
        while (gone := (time.time() - start) * speed) < whole and not self.dead():
            part = gone / whole
            self.at = tuple(a + (b - a) * part for a, b in zip(begin, to))
            self.do(f'player.SetPosEx {self.at[0] * UNIT:.0f} {self.at[1] * UNIT:.0f} {float(swamp.ground(*self.at)) * UNIT + 6:.0f}')
            if time.time() - told > 1.5: told = time.time(); self.tell(name)
            time.sleep(STEP)

    def stay(self, seconds, name):
        end = time.time() + seconds
        while time.time() < end and not self.dead(): self.tell(name); time.sleep(.8)

    def picture(self, name): self.game.picture(SCRATCH / f'look/nest-{name}.jpg')

    def fresh(self):
        """Everybody well again, she at home, and the clock of the nest at its beginning."""
        self.do('player.RestoreAV Health 999\n' + f'let rIt := GetFormFromMod "HighWater.esp" "{MOTHER}"\nrIt.StopCombat\nrIt.ResetHealth\nrIt.RemoveScriptPackage\nlet rTo := GetFormFromMod "HighWater.esp" "{HOME}"\nrIt.MoveTo rTo\nplayer.AuxVarErase "*HWNestAway"\nplayer.AuxVarSetFlt "*HWNestClock" 0')
        time.sleep(1)


def walked(d):
    """To the part, three seconds for taking it, and away again."""
    d.go((-14., 27.), name='comes'); d.picture('comes')
    d.go(PART, name='comes nearer'); d.picture('part')
    d.stay(3, 'takes the part')
    d.go((-20., 40.), name='goes')
    said('pass', 'lives' if not d.dead() else 'DEAD')


def woken(d):
    """Too near on purpose, until she has bitten once, and then away at a run."""
    d.go((-6., 12.), RUN)
    d.go((1.5, 10.), name='too near')
    start, whole = time.time(), d.health()
    while time.time() - start < 20 and d.health() >= whole and not d.dead(): time.sleep(.2)
    d.picture('bitten')
    d.tell(f'first bite after {time.time() - start:.1f} s')
    d.go(FAR, RUN, 'runs')
    d.stay(4, 'far away')
    said('wake', 'lives' if not d.dead() else 'DEAD')


def sneaked(d):
    """Past her on the knees, 5.5 metres away, where she would bite somebody who walks."""
    d.do('player.SetForceSneak 1')
    d.go((-6., 14.), RUN)
    d.go((-1.5, 9.), .9, 'sneaks')
    said('sneaking', f'{d.game.number("player.IsSneaking"):.0f}, she sees the driver {d.of_her("rIt.GetDetected player"):.0f}')
    d.stay(5, 'sits near her'); d.picture('sneak')
    d.go((-20., 40.), .9 * 3, 'goes')
    d.do('player.SetForceSneak 0')
    said('sneak', 'lives' if not d.dead() else 'DEAD')


def mark(d):
    """What somebody sees who comes from the road."""
    for name, at, to in (('far', (-31., 44.), (-13., 22.5)), ('near', (-22., 33.), (-10., 21.)), ('on', (-14.5, 25.), (-4., 17.))):
        d.at = at
        d.do(f'player.SetPosEx {at[0] * UNIT:.0f} {at[1] * UNIT:.0f} {max(float(swamp.ground(*at)), -.6) * UNIT + 8:.0f}\nplayer.SetAngle Z {math.degrees(math.atan2(to[0] - at[0], to[1] - at[1])):.0f}\nplayer.SetAngle X 8\nToggleFirstPerson 1')
        time.sleep(2.5)
        d.picture(f'mark-{name}')


def absent(d):
    """She goes into the channel after a while. The driver has the nest to themselves."""
    d.go((-12., 24.), RUN)
    start = time.time()
    while time.time() - start < 60 and not d.game.number('player.AuxVarGetFlt "*HWNestAway"'): time.sleep(1)
    said('she leaves after', f'{time.time() - start:.0f} s')
    d.stay(12, 'she goes')
    d.go((-2.2, 11.), name='to the nest'); d.picture('away')
    d.stay(4, 'at the nest')
    d.go((-20., 40.), RUN, 'goes')
    said('away', 'lives' if not d.dead() else 'DEAD')


def fought(d):
    """The squad attacks her, and the driver only looks on."""
    d.go((-12., 24.), RUN)
    Squad(d.game)
    time.sleep(2)
    d.do(f'let rTo := GetFormFromMod "HighWater.esp" "{MOTHER}"\nlet rCall := CompileScript "FCSquad/Order.txt"\nlet iGot := Call rCall player 5 rTo')
    start = time.time()
    while time.time() - start < 45 and not d.of_her('rIt.GetDead') and not d.dead(): d.tell('fight'); time.sleep(2)
    d.picture('fight')
    said('fight', f'she is {"dead" if d.of_her("rIt.GetDead") else "alive"} after {time.time() - start:.0f} s, the driver {"DEAD" if d.dead() else "lives"}')


PARTS = {'pass': walked, 'wake': woken, 'away': absent, 'fight': fought, 'sneak': sneaked, 'mark': mark}


def main(names='pass+wake'):
    d = Driver()
    for name in names.split('+'):
        d.fresh()
        PARTS[name](d)


if __name__ == '__main__': main(*sys.argv[1:])
