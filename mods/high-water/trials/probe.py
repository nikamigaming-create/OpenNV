"""Does the seat of the boat pull the player back? Only for finding out."""
import sys
import time
import leave, play
from game import Game, said
D = 'ref rIt\nref rCall\nref rPlace\nref rBoat'
WAYS = {
    'MoveTo the swamp': 'let rIt := GetFormFromMod "HighWater.esp" "001440"\nplayer.MoveTo rIt',
    'MoveToCell the Mojave': 'player.MoveToCell WastelandNV -67600 3000 8600',
    'let go, then MoveToCell the Mojave': 'let rCall := CompileScript "HighWater/Away.txt"\nCall rCall\nplayer.MoveToCell WastelandNV -67600 3000 8600'}
def seat():
    g = Game([], [], 0)
    for name, way in WAYS.items():
        play.anew(g)
        g._jump('HWMiami', 210, -7000, 60)
        time.sleep(7)
        said(name, 'seat ' + g.ask('player.AuxVarGetRef "*HWBoat"'))
        g.run(way, D)
        for _ in range(12):
            said('   ', [g.answer('let rPlace := player.GetParentWorldspace\nSetFunctionValue rPlace', D), *(g.ask(f'player.GetPos {a}') for a in 'XYZ'), g.ask('player.AuxVarGetRef "*HWBoat"'), g.ask('player.GetInWorldspace HWMiami')])
            time.sleep(.4)


WATCHED = ('player.GetAV Health', 'player.GetPos X', 'player.GetPos Y', 'player.GetPos Z', 'rBoat.GetPos Y', 'rBoat.GetPos Z', 'rBoat.AuxVarGetFlt "*HWSpeed"',
           'player.GetFallTimeElapsed', 'player.GetDead', 'player.GetCauseofDeath', 'player.IsInWater', 'player.IsInCombat')


def dead():
    """Drives from the beginning of the story and notes what happens to the player."""
    g = Game([], [], 0)
    play.anew(g)
    said('arrived', g.move('HWMiami', 210, -7000, 60))
    player = play.Player(g)
    player.wait(lambda: player.beat >= 1 and player.kept('Aboard') >= 3, 40)
    said('watched', WATCHED)
    ask = 'let rBoat := GetFormFromMod "HighWater.esp" "000A0B"\nlet rCall := player.GetKiller\nSetFunctionValue ("" + ' + ' + " " + '.join(f'$({what})' for what in WATCHED) + ' + " killer " + $rCall)'
    begin, last = time.time(), None
    while time.time() - begin < 60:
        got = g.answer(ask, D)
        said(f'{time.time() - begin:5.2f}', got)
        if got == 'did not run' or got.split()[8:9] == ['1']: break
        play.steering(g, 1, 0)
        time.sleep(.1)
    play.steering(g, 0, 0)


TRIES = {
    'as it is': ('', ''),
    'no gravity': ('player.SetActorGravityMult 0', 'player.SetActorGravityMult 1'),
    'a ghost': ('player.SetGhost 1', 'player.SetGhost 0'),
    'boat without a body': ('rBoat.ToggleObjectCollision 0', 'let rBoat := GetFormFromMod "HighWater.esp" "000A0B"\nrBoat.ToggleObjectCollision 1'),
}


def hurt():
    """The same drive under several conditions, by somebody with so much health that they live. Where does it go?"""
    g = Game([], [], 0)
    g.run('player.SetAV Health 100000')
    for name, (on, off) in TRIES.items():
        play.anew(g)
        g._jump('HWMiami', 210, -7000, 60)
        player = play.Player(g)
        player.wait(lambda: player.beat >= 1 and player.kept('Aboard') >= 3, 40)
        g.run('let rBoat := GetFormFromMod "HighWater.esp" "000A0B"\n' + on, D)
        before, longest, blows = g.number('player.GetAV Health'), 0., []
        end = time.time() + 6
        play.steering(g, 1, 0)
        while time.time() < end:
            now, fall, x, y, z = map(float, g.answer('SetFunctionValue ("" + $(player.GetAV Health) + " " + $(player.GetFallTimeElapsed) + " " + $(player.GetPos X) + " " + $(player.GetPos Y) + " " + $(player.GetPos Z))', D).split())
            if now < before - .5: blows.append((round(before - now), x, y, z))
            before, longest = now, max(longest, fall)
        play.steering(g, 0, 0)
        said(name, f'blows (health, place) {blows}, longest fall {longest:.2f} s, boat at ' + g.answer('let rBoat := GetFormFromMod "HighWater.esp" "000A0B"\nSetFunctionValue ("" + $(rBoat.GetPos Y) + " player " + $(player.GetPos Y) + " " + $(player.GetPos Z))', D))
        if off: g.run(off, D)


def main(part='seat'): {'seat': seat, 'dead': dead, 'hurt': hurt}[part]()


if __name__ == '__main__': main(*sys.argv[1:])
