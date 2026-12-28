"""Everything that lives in the swamp in one fight at the boat stand: our three animals, the skinners, and creatures of New Vegas itself.
Who stands where and who goes for whom is set; how they fight is their own doing. The camera jumps from one to the next, low and close.

python brawl.py        while hold.py holds the game
"""
import sys
import time

from game import said, the
from wild import LAND, UNIT, Wild

WORLD, VEGAS = 'HWGlades', 'FalloutNV.esm'
DEATHROLL, SNATCH = '000908', '00091B'
SHACK = 25., -13.

# Who they are: their form, how high one looks at them (units), how large they are, and how much they can take.
KINDS = {'gator': (LAND, '000900', 60, 1., 1600), 'mother': (LAND, '000900', 80, 1.3, 3000), 'pelican': (LAND, '000910', 80, 1., 700), 'flamingo': (LAND, '000920', 130, 1., 500),
         'skinner': (LAND, '001B00', 85, 1., 900), 'gunner': (LAND, '001B01', 85, 1., 130), 'butcher': (LAND, '001B02', 85, 1., 260),
         'lakelurk': (VEGAS, '14F44B', 90, 1., 300), 'ghoul': (VEGAS, '09FAFA', 80, 1., 160), 'bloatfly': (VEGAS, '09189C', 110, 1., 60)}
# Name: what, where in metres, whom it goes for.
CAST = {'mother': ('mother', 11.5, -5., 'butcher'), 'butcher': ('butcher', 15.5, -7.5, 'mother'), 'skinner': ('skinner', 17.5, -4.5, 'mother'), 'gunner': ('gunner', 19., -8., 'pelican'),
        'gator': ('gator', 8., -2., 'lurk'), 'lurk': ('lakelurk', 10.5, .5, 'gator'), 'gator2': ('gator', 13., -11., 'lurk2'), 'lurk2': ('lakelurk', 15.5, -13., 'gator2'),
        'pelican': ('pelican', 16., -2., 'gunner'), 'pelican2': ('pelican', 12., 2.5, 'ghoul'), 'ghoul': ('ghoul', 14.5, 3., 'pelican2'),
        'flamingo': ('flamingo', 20., 1., 'ghoul2'), 'flamingo2': ('flamingo', 22., 2.5, 'ghoul2'), 'flamingo3': ('flamingo', 18., 3.5, 'ghoul3'), 'flamingo4': ('flamingo', 21., -2., 'skinner'),
        'ghoul2': ('ghoul', 19.5, 4.5, 'flamingo'), 'ghoul3': ('ghoul', 16., 5.5, 'flamingo3'), 'fly': ('bloatfly', 17., 0., 'flamingo4'), 'fly2': ('bloatfly', 12., -8., 'gator2')}


class Brawl(Wild):
    def __init__(self):
        super().__init__('brawl')
        self.lines = {}

    def who(self, name, called='rIt'): return self.lines[name].replace('rIt', called)

    def cast(self):
        """Puts everybody in their place. They wait there."""
        for name, (kind, x, y, foe) in CAST.items():
            mod, form, _, size, health = KINDS[kind]
            self.lines[name] = f'let rIt := {the(self.game.place(f"GetFormFromMod {chr(34)}{mod}{chr(34)} {chr(34)}{form}{chr(34)}"))}\n'
            self.do(self.who(name) + f'rIt.SetAV Aggression 0\nrIt.SetRestrained 1\nrIt.SetScale {size}\nrIt.SetAV Health {health}\nrIt.SetAV Confidence 4\nrIt.SetPosEx {x * UNIT} {y * UNIT} 30')
            self.face(name, *CAST[foe][1:3])

    def face(self, name, x, y):
        here = CAST[name][1:3]
        self.do(self.who(name) + f'let fTurn := 57.29578 * (ATan2 {x - here[0]} {y - here[1]})\nrIt.SetAngleEx 0 0 fTurn')

    def go(self):
        """All at the same moment."""
        self.do(''.join(self.who(name) + self.who(foe, 'rTo') + 'rIt.SetRestrained 0\nrIt.SetAV Aggression 2\nrIt.StartCombat rTo\n' for name, (*_, foe) in CAST.items()))

    def place(self, name):
        x, y = (float(self.game.answer(self.who(name) + f'SetFunctionValue (rIt.GetPos {axis})', 'ref rIt')) / UNIT for axis in 'XY')
        return x, y

    def on(self, name, away, along, high, seconds):
        """Cuts to one of them. ``away``: from it to the camera in metres; ``along``: how the camera slides meanwhile. ``high``: over the mud."""
        x, y = self.place(name)
        self.do(self.who(name) + 'player.AuxVarSetRef "*HWEyeAt" rIt')
        self.eye((x + away[0], y + away[1], high), (x + away[0] + along[0], y + away[1] + along[1], high), seconds, high=KINDS[CAST[name][0]][2])

    def lives(self, name): return self.game.answer(self.who(name) + 'SetFunctionValue (rIt.GetDead)', 'ref rIt') == '0'
    def slow(self, much): self.do(f'SetGlobalTimeMultiplier {much}')

    def roll(self, name, victim):
        """The gator takes somebody and rolls with them. The game's own wounds do the rest."""
        x, y = self.place(victim)
        self.do(self.who(name) + self.who(victim, 'rTo') + f'rIt.SetPosEx {(x - 1.5) * UNIT} {(y + .8) * UNIT} 20\nlet fTurn := 118\nrIt.SetAngleEx 0 0 fTurn\nlet rMod := GetFormFromMod "{LAND}" "{DEATHROLL}"\nrIt.PlayIdleEx rMod')

    def gone(self):
        for name in self.lines: self.do(self.who(name) + 'rIt.Disable 0\nrIt.MarkForDelete')


# When, on whom, from where, how the camera slides, how high, for how long. The sun stands in the north-east, so the camera does too.
CUTS = ((0, 'mother', (4.8, 4.2), (-1.4, .4), 1.6), (3.5, 'butcher', (1.5, 5.6), (.8, -.6), 1.4), (7, 'flamingo', (3., 7.), (-1.6, 0.), 1.6), (10.5, 'pelican', (2.4, 4.6), (-1., 0.), 1.3),
        (14, 'lurk', (2., 5.2), (1., -.2), 1.4), (16.5, 'roll', (1.4, 4.), (-1., -.4), 1.1), (24.5, 'gator2', (3., 5.6), (-1.2, .2), 1.9), (28.5, 'pelican2', (2.2, 4.4), (-1., 0.), 1.4), (32, 'mother', (3., 9.), (2., -1.), 3.2))
LONG = 38


def direct(c):
    """The camera's way through the fight."""
    start = time.time()
    c.go()
    for at, name, *how in CUTS:
        time.sleep(max(0, start + at - time.time()))
        if name == 'roll':
            prey = next((n for n in ('skinner', 'butcher', 'gunner', 'ghoul', 'ghoul2') if c.lives(n)), 'ghoul3')
            c.on(prey, *how, 8)
            hunter = next((n for n in ('gator', 'gator2') if c.lives(n)), 'mother')
            c.roll(hunter, prey)
            time.sleep(.9)
            c.slow(.4)
            c.do(c.who(hunter, 'rTo') + c.who(prey) + 'rIt.KillActor rTo 6')
            time.sleep(3.2)
            c.slow(1)
        else: c.on(name, *how, 5)
    said('dead', {name: c.game.answer(c.who(name) + 'SetFunctionValue (rIt.GetDead)', 'ref rIt') for name in CAST})


def main():
    c = Brawl()
    c.arrive(WORLD, 13 * UNIT, -4 * UNIT, 200) if 'here' not in sys.argv else c.take()
    for form in ('001427', '001428', '001429', '00142A', '00142B', '00142E', '00142F', '001430', '001431'): c.do(c.find(form) + 'rIt.Disable 0')                 # those who live here would join in
    c.cast()
    time.sleep(1.5)
    c.on('butcher', (-9., 3.5), (0., 0.), 1.1, 1)
    time.sleep(1.5)
    c.game.console('tcl')                                                  # what helps the camera through walls also keeps the dead from falling
    c.shoot('all', LONG, lambda: direct(c))
    c.game.console('tcl')
    said('frames a second', c.game.state().get('fps'))
    if 'keep' not in sys.argv: c.gone()


if __name__ == '__main__': main()
