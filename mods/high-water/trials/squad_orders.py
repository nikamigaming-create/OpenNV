"""Does the squad do what it is told? Every order several times, on the trial deck, with the three soldiers of High Water.

The orders are given through the pages, as a player gives them, and measured in the game: where everybody is, whom they shoot at, how they
stand. One soldier has another order than the rest in every round.

python squad_orders.py [part+part]     while hold.py holds the game; the parts are at the end of this file. hold.py takes them as squad_orders:part+part
"""
import math
import random
import sys
import time

from game import SCRATCH, Game, said
from hold import ON_DECK
from water_world import DECK

CREW = ('Brill', 'Pardo', 'Sato')
BUTTONS = 'MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_ButtonList/MM_Button'
FOLLOW, WAIT, LOOK, GUARD = 'Follow me', 'Wait here', 'Go where I look', 'Guard this place'
ORDERS = FOLLOW, WAIT, LOOK, GUARD
WORLD_MOD = 'HWTrial.esp'
FLAMINGO = f'GetFormFromMod "{WORLD_MOD}" "000830"'
WALK, SHOOT = 16., 12.                                   # seconds for a way across the deck, and for a flamingo
NEAR = {FOLLOW: 520, WAIT: 200, LOOK: 320, GUARD: 520}   # units from the right place that still count
EYE = 118                                                # units over the feet, as in Look.txt
DECLARED = 'ref rWho\nref rThing\nref rCall\nint iGot\nstring_var sText'


class Squad:
    def __init__(self, game):
        self.game = game
        for n in range(5):                                 # whoever an earlier trial has left behind
            game.answer(f'let rWho := player.AuxVarGetRef "_FCSquad" {n}\nif eval IsReference rWho\nlet rCall := CompileScript "FCSquad/Leave.txt"\nCall rCall rWho\nrWho.Disable\nendif\nSetFunctionValue 1', DECLARED)
        self.men = [self.man(f'let rCall := GetFormFromMod "HighWater.esp" "00{0x1b10 + n:04X}"\nlet rWho := player.PlaceAtMe rCall 1 200', n) for n in range(3)]
        time.sleep(4)
        for n in range(3):
            place = self.ask(n, 'let rThing := GetFormFromMod "HighWater.esp" "002720"\nlet rCall := CompileScript "FCSquad/Join.txt"\nlet iGot := Call rCall rWho rThing', 'iGot')
            if place != n + 1: raise ValueError(f'{CREW[n]} got place {place}')

    def man(self, made, n):
        self.game.answer(f'{made}\nplayer.AuxVarSetRef "*Tried" rWho {n}\nSetFunctionValue 1', DECLARED)
        time.sleep(1.2)
        return n

    def ask(self, n, lines, answer):
        """Runs lines in which rWho is one of the soldiers, and gives a number."""
        return float(self.game.answer(f'let rWho := player.AuxVarGetRef "*Tried" {n}\n{lines}\nSetFunctionValue ({answer})', DECLARED))

    def at(self, n): return tuple(self.ask(n, '', f'rWho.GetPos {axis}') for axis in 'XY')
    def stand(self, x, y): self.game.run(f'player.SetPosEx {x} {y} {ON_DECK[2]}')

    def gather(self):
        """Everybody stands before the player again, and follows."""
        self.stand(*ON_DECK[:2])
        self.radio('Everyone', FOLLOW)
        for n in range(3): self.ask(n, f'rWho.MoveTo player {150 * n - 150} 250 0', '1')
        time.sleep(2)

    def page(self):
        """The words on the buttons of the open page, from the first to the last."""
        lines = '\n'.join(f'let sWord := GetUIString "{BUTTONS}:{n}/string"\nlet sText := sText + sWord + "|"' for n in range(10))
        words = [word for word in self.game.answer(f'let sText := ""\n{lines}\nSetFunctionValue sText', DECLARED + '\nstring_var sWord').split('|') if word]
        return words

    def press(self, *choices):
        for words in choices:
            if not self.game.until(lambda: any(words in word for word in self.page()), 5): raise ValueError(f'No button "{words}": {self.page()}')
            time.sleep(.3)
            row = next(n for n, word in enumerate(self.page()) if words in word)
            self.game.run(f'ClickMenuButton "{BUTTONS}:{row}" 1')
            time.sleep(.5)

    def radio(self, *choices):
        """Opens the pages. The game of the trial hears no keyboard, so this does what the squad's Tick.txt does when G is pressed."""
        self.game.run('player.AuxVarSetFlt "*_FCSqNext" 1')
        if not self.game.until(lambda: self.game.state().get('message') == '1', 4): raise ValueError('The orders do not open')
        self.press(*choices)

    def look(self, x, y):
        """Turns the eye to a place on the deck."""
        state = self.game.state()
        east, north = x - float(state['x']), y - float(state['y'])
        self.game.run(f'player.SetAngle Z {math.degrees(math.atan2(east, north)) % 360:.2f}\nplayer.SetAngle X {math.degrees(math.atan2(EYE, math.hypot(east, north))):.2f}')
        time.sleep(.3)


def spot(chance): return chance.uniform(DECK.west + 700, DECK.east - 700), chance.uniform(DECK.south + 700, DECK.north - 700)


def far_from(chance, others, much=1800):
    while True:
        found = spot(chance)
        if all(math.dist(found, other) > much for other in others): return found


def one_round(squad, number, chance):
    """Everybody gets one order and one soldier another. Then the player goes elsewhere, and it is measured who is where."""
    home = spot(chance)
    goal = far_from(chance, [home])
    mark = next(m for m in iter(lambda: spot(chance), None) if 700 < math.dist(m, home) < 2000)
    squad.stand(*home)
    time.sleep(1)
    alone, orders = number % 3, [ORDERS[number % 4]] * 3
    orders[alone] = ORDERS[(number + 2) % 4]
    squad.look(*mark)
    squad.radio('Everyone', ORDERS[number % 4])
    squad.look(*mark)
    squad.radio(CREW[alone], orders[alone])
    before = [squad.at(n) for n in range(3)]
    squad.stand(*goal)
    time.sleep(WALK)
    right = {FOLLOW: lambda n: goal, WAIT: lambda n: before[n], LOOK: lambda n: mark, GUARD: lambda n: home}
    return [(orders[n], n == alone, round(math.dist(squad.at(n), right[orders[n]](n)))) for n in range(3)]


def standing(squad, times):
    """Hold fire and crouch, weapons free and stand, for everybody."""
    good = 0
    for _ in range(times):
        for low, words in ((1, ('Hold fire', 'Crouch')), (0, ('Weapons free', 'Stand'))):
            for word in words: squad.radio('Everyone', 'Fire and stance', word)
            time.sleep(1.5)
            good += sum(squad.ask(n, '', 'rWho.IsSneaking') == low and squad.ask(n, '', 'rWho.GetCombatDisabled') == low for n in range(3))
    said('hold, crouch, release and stand', f'{good} of {times * 6}')


def attacks(squad, times):
    """A flamingo stands before the player, one soldier is told to shoot it, and the others hold their fire."""
    good = 0
    for number in range(times):
        n = number % 3
        squad.gather()
        squad.radio('Everyone', 'Fire and stance', 'Hold fire')
        prey = squad.game.place(FLAMINGO, 350)
        time.sleep(1.5)
        bird = f'let rThing := player.AuxVarGetRef "{prey}"\n'
        x, y = (squad.ask(n, bird, f'rThing.GetPos {axis}') for axis in 'XY')
        squad.look(x, y)
        squad.radio(CREW[n], 'Attack that')
        if not squad.ask(n, bird, '(rWho.AuxVarGetRef "_FCSqTarget") == rThing'):      # the bird did not stand under the crosshair: the order itself
            said('the crosshair missed', CREW[n])
            squad.ask(n, bird + 'let rCall := CompileScript "FCSquad/Order.txt"\nlet iGot := Call rCall rWho 5 rThing', 'iGot')
        dead = squad.game.until(lambda: squad.ask(n, bird, 'rThing.GetDead') == 1, SHOOT)
        held = all(squad.ask(other, '', 'rWho.GetCombatDisabled') == 1 for other in range(3) if other != n)
        good += dead and held
        said('attack', (CREW[n], 'dead' if dead else 'alive', 'the others held' if held else 'the others did not hold'))
        squad.ask(n, bird + 'rThing.Disable', '1')
    squad.radio('Everyone', 'Fire and stance', 'Weapons free')
    said('attacks', f'{good} of {times}')


def falls(squad, times):
    """Somebody falls, stays down for longer than the game would let them, and stands up when the player uses them."""
    good = 0
    for number in range(times):
        n = number % 3
        squad.gather()
        squad.ask(n, 'rWho.DamageAV Health 9999', '1')
        time.sleep(14)
        down = squad.ask(n, '', '(rWho.AuxVarGetFlt "_FCSqDown") == 1 && (rWho.GetDead) == 0 && (rWho.GetKnockedState)')
        squad.game.picture(SCRATCH / f'look/squad-down-{n}.jpg')
        squad.ask(n, 'rWho.Activate player 1', '1')
        time.sleep(6)
        squad.game.picture(SCRATCH / f'look/squad-up-{n}.jpg')
        up = squad.ask(n, '', '(rWho.AuxVarGetFlt "_FCSqDown") == 0 && (rWho.GetKnockedState) == 0 && (rWho.GetPlayerTeammate)')
        good += down and up
        said('fall', (CREW[n], 'lies' if down else 'does not lie', 'stands again' if up else 'does not stand', squad.ask(n, '', 'rWho.GetAV Health')))
        if squad.game.state().get('any_menu') != '0': said('a menu is open after the help', squad.page())
    said('falls', f'{good} of {times}')


def trades(squad, times):
    """The player takes over a body and goes back to their own."""
    good = 0
    who = lambda n: (squad.at(n), squad.ask(n, '', 'rWho.GetHealthPercentage'), squad.game.answer(f'let rWho := player.AuxVarGetRef "*Tried" {n}\nlet rThing := rWho.GetEquippedObject 5\nSetFunctionValue rThing', DECLARED))
    for number in range(times):
        n = number % 3
        squad.gather()
        place, _, gun = who(n)
        squad.radio(CREW[n], 'Take over')
        time.sleep(2)
        state = squad.game.state()
        mine = squad.game.answer('let rThing := player.GetEquippedObject 5\nSetFunctionValue rThing', DECLARED)
        there = math.dist((float(state['x']), float(state['y'])), place) < 250 and mine == gun
        squad.game.picture(SCRATCH / f'look/squad-as-{n}.jpg')
        squad.radio('Go back')
        time.sleep(2)
        back = who(n)[2] == gun and squad.ask(n, '', 'player.AuxVarSize "_FCSqBody"') == 0
        good += there and back
        said('trade', (CREW[n], 'in their body' if there else 'not in their body', 'back' if back else 'not back'))
    said('trades', f'{good} of {times}')


def going(squad, times):
    """Everybody goes where the player looks. Also says how far the mark lay from the place that was looked at."""
    chance, good = random.Random(41), 0
    for _ in range(times):
        squad.gather()
        mark = next(m for m in iter(lambda: spot(chance), None) if 700 < math.dist(m, ON_DECK[:2]) < 1800)
        squad.look(*mark)
        squad.radio('Everyone', LOOK)
        point = [squad.ask(0, 'let rThing := player.AuxVarGetRef "_FCSqPoint"', f'rThing.GetPos {axis}') for axis in 'XY']
        time.sleep(WALK)
        off = [round(math.dist(squad.at(n), mark)) for n in range(3)]
        good += sum(d < NEAR[LOOK] for d in off)
        for n in range(3):
            if off[n] >= NEAR[LOOK]: said('strayed', (CREW[n], 'stands at', [round(v) for v in squad.at(n)], 'the mark', [round(v) for v in mark], 'the player', ON_DECK[:2], 'order', squad.ask(n, '', 'rWho.AuxVarGetFlt "_FCSqMove"'), 'fights', squad.ask(n, '', 'rWho.IsInCombat')))
        said('go', (f'the mark is {math.dist(point, mark):.0f} off', off))
    said(LOOK, f'{good} of {times * 3}')


def places(squad, times):
    """Every order that has a place, for everybody and for one."""
    chance, rows = random.Random(1307), []
    for number in range(times):
        rows += one_round(squad, number, chance)
        said(f'round {number}', rows[-3:])
    for order in ORDERS:
        far = [d for name, _, d in rows if name == order]
        said(order, f'{sum(d < NEAR[order] for d in far)} of {len(far)}')


def talks(squad, times):
    """A soldier stands between the player and Ardith. Whoever uses the soldier wants to talk to her, and with nobody behind the orders open."""
    good = 0
    for number in range(times):
        n = number % 3
        squad.gather()
        squad.game.run('player.SetAngle Z 0\nplayer.SetAngle X 0')
        time.sleep(.3)
        her = squad.game.place('GetFormFromMod "HighWater.esp" "001B08"', 230)
        squad.ask(n, f'let rThing := player.AuxVarGetRef "{her}"\nrThing.MoveTo player 0 230 0', '1')
        time.sleep(1.5)
        for behind in (True, False):
            if not behind: squad.ask(n, f'let rThing := player.AuxVarGetRef "{her}"\nrThing.Disable', '1')
            squad.ask(n, 'rWho.MoveTo player 0 110 0', '1')
            time.sleep(.6)
            squad.ask(n, 'rWho.Activate player 1', '1')
            time.sleep(1.5)
            talk, page = (squad.ask(n, '', f'MenuMode {menu}') for menu in (1009, 1001))
            good += (talk, page) == ((1, 0) if behind else (0, 1))
            said('use', (CREW[n], 'she is behind' if behind else 'nobody behind', f'talk {talk:.0f}, orders {page:.0f}'))
            squad.game.picture(SCRATCH / f'look/squad-use-{n}-{int(behind)}.jpg')
            if page: squad.press('Never mind')
            else: squad.game.run('CloseAllMenus')
            time.sleep(1)
    said('uses', f'{good} of {times * 2}')


PARTS = {'stand': (standing, 2), 'places': (places, 4), 'go': (going, 2), 'attack': (attacks, 3), 'fall': (falls, 3), 'body': (trades, 3), 'talk': (talks, 2)}


def main(names=''):
    """``names``: parts with a plus between them, or nothing for all."""
    game = Game([], [], 0)
    game.run('player.AuxVarSetFlt "_HWBeat" 8')
    game.move('HWTrial', *ON_DECK)
    squad = Squad(game)
    said('joined', CREW)
    for name in names.split('+') if names else PARTS:
        part, times = PARTS[name]
        part(squad, times)


if __name__ == '__main__': main(*sys.argv[1:])
