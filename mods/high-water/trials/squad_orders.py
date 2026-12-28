"""Does the squad do what it is told, every time? Four orders, twenty times each, in the trial world.

In each round the three squads get three of the four orders through the pages of the squad radio. The orders go round, so that every
squad gets every order anew. Then the player is set down somewhere else on the deck, and after a while it is measured who did what.
One soldier of each squad has an order of its own that differs from its squad's. At the end soldiers are sent at an animal.

python squad_orders.py [times each order]
"""
import json
import math
import random
import sys
import time

from game import SCRATCH, Game, the
from hold import MODS, ON_DECK, PLUGINS
from water_world import DECK

ORDERS_MOD, WORLD_MOD = 'EnclaveCommanderNV.esm', 'HWTrial.esp'
KNIGHT, SQUADS, FLAMINGO = '034EB6', ('Alpha', 'Bravo', 'Charlie'), '000830'
CHIEF, RADIO, FLAGS, RED_FLAG = '00F73B', '025C12', '01BF1F', '01BF3B'    # quests of the mod, and the flag to go to
BUTTONS = 'MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_ButtonList/MM_Button'
SOLDIERS = 3                                                             # in each squad
FOLLOW, WAIT, MARKER, GUARD = 'follow', 'wait', 'go to the flag', 'secure the area'
ORDERS = (FOLLOW, WAIT, MARKER, GUARD)
PRESSED = {FOLLOW: (1,), WAIT: (2,), GUARD: (3,), MARKER: (5, 0)}         # buttons on the page of a squad
OWN_ORDER = {FOLLOW: 1, WAIT: 2, MARKER: 10, GUARD: 3}                    # what the mod writes on one soldier
MEASURED_AFTER, ATTACK_LASTS = 14., 8.                                   # seconds
NEAR_PLAYER, STAYED, GUARDED, AT_FLAG = 700, 560, 1100, 420              # units. The mod's own waiting circle is 512 wide
EDGE, APART = 700, 2200                                                  # kept free along the rim; between two places in a round


class Squads:
    """The soldiers, and the ways to give them orders."""
    def __init__(self, game):
        self.game, self.men = game, {}
        for squad in range(1, 4):
            self.set_quest(CHIEF, 'iActiveSquad', squad)
            self.men[squad] = [self.spawn(KNIGHT) for _ in range(SOLDIERS)]
        self.set_quest(FLAGS, 'iMarkerRedInGame', 1)
        time.sleep(4)

    def set_quest(self, quest, name, value):
        self.game.run(f'let rQuest := GetFormFromMod "{ORDERS_MOD}" "{quest}"\nSetVariable "{name}" {value} rQuest', 'ref rQuest')

    def spawn(self, kind, mod=ORDERS_MOD, far=250):
        name = self.game.place(f'GetFormFromMod "{mod}" "{kind}"', far)
        time.sleep(1.2)
        return name

    def of(self, man, value):
        """One value of somebody, such as GetAV Variable05."""
        return self.game.answer(f'let rMan := {the(man)}\nSetFunctionValue (rMan.{value})', 'ref rMan')

    def tell(self, man, line): return self.game.run(f'let rMan := {the(man)}\nrMan.{line}', 'ref rMan')
    def place(self, man): return tuple(float(self.of(man, f'GetPos {axis}')) for axis in 'XY')

    def press(self, button):
        """Waits for a page of the radio and presses one of its buttons. A box with nothing but OK is not from the radio."""
        state = self.game.state
        while True:
            if not self.game.until(lambda: state().get('message') == '1', 6): return False
            time.sleep(.35)
            if self.written(1): break
            self.game.run(f'ClickMenuButton "{BUTTONS}:0" 1')
            time.sleep(.5)
        self.game.run(f'ClickMenuButton "{BUTTONS}:{button}" 1')
        return self.game.until(lambda: state().get('message') == '0', 3) or True

    def written(self, button): return self.game.answer(f'let sText := GetUIString "{BUTTONS}:{button}/string"\nSetFunctionValue sText', 'string_var sText')

    def order(self, squad, order):
        """Through the pages of the radio, as a player does it. Says whether the order has reached the soldiers."""
        self.game.run(f'let rRadio := GetFormFromMod "{ORDERS_MOD}" "{RADIO}"\nResetQuest rRadio\nStartQuest rRadio', 'ref rRadio')
        for button in (1, 0, squad, *PRESSED[order]):                    # squad commands, another squad, this one, the order
            if not self.press(button): return False
        time.sleep(.5)
        return True

    def flag(self, x, y):
        self.game.run(f'let rFlag := GetFormFromMod "{ORDERS_MOD}" "{RED_FLAG}"\nrFlag.Disable\nrFlag.MoveTo player\nrFlag.SetPos X {x}\nrFlag.SetPos Y {y}\nrFlag.SetPos Z {ON_DECK[2]}\nrFlag.Enable', 'ref rFlag')


def spots(count, chance):
    """Places on the deck that lie far from each other."""
    found = []
    while len(found) < count:
        spot = chance.uniform(DECK.west + EDGE, DECK.east - EDGE), chance.uniform(DECK.south + EDGE, DECK.north - EDGE)
        if all(math.dist(spot, other) > APART for other in found): found.append(spot)
        elif chance.random() < .02: found.clear()
    return found


def obeyed(order, before, after, player, flag):
    if order == FOLLOW: return math.dist(after, player) < NEAR_PLAYER
    if order == MARKER: return math.dist(after, flag) < AT_FLAG
    return math.dist(after, before) < (STAYED if order == WAIT else GUARDED)


def one_round(squads, number, chance):
    """Gives three orders, moves the player away and measures. One row for each soldier."""
    game, (start, flag, goal) = squads.game, spots(3, chance)
    for man in (m for men in squads.men.values() for m in men): squads.tell(man, 'SetAV Variable03 0')
    squads.flag(*flag)
    given = {}
    for squad in squads.men:
        order = ORDERS[(number + squad) % len(ORDERS)]
        given[squad] = order, squads.order(squad, order)
        loner = squads.men[squad][number % SOLDIERS]
        squads.tell(loner, f'SetAV Variable03 {OWN_ORDER[ORDERS[(number + squad + 2) % len(ORDERS)]]}')
    before = {man: squads.place(man) for men in squads.men.values() for man in men}
    here = float(game.ask('player.GetPos X')), float(game.ask('player.GetPos Y'))
    if math.dist(here, goal) < APART: goal = start
    game.run(f'player.SetPos X {goal[0]}\nplayer.SetPos Y {goal[1]}\nplayer.SetPos Z {ON_DECK[2]}')
    time.sleep(MEASURED_AFTER)
    rows = []
    for squad, men in squads.men.items():
        for n, man in enumerate(men):
            alone = n == number % SOLDIERS
            order = ORDERS[(number + squad + 2) % len(ORDERS)] if alone else given[squad][0]
            after = squads.place(man)
            rows.append(dict(round=number, squad=squad, man=man, alone=alone, order=order, pages=given[squad][1], good=obeyed(order, before[man], after, goal, flag),
                             moved=round(math.dist(before[man], after)), player=round(math.dist(after, goal)), flag=round(math.dist(after, flag))))
    return rows


def attacks(squads, times):
    """One soldier after the other is sent at an animal that stands somewhere on the deck."""
    good = 0
    men = [m for group in squads.men.values() for m in group]
    for n in range(times):
        prey, man = squads.spawn(FLAMINGO, WORLD_MOD, 500), men[n % len(men)]
        squads.game.run(f'let rMan := {the(man)}\nlet rPrey := {the(prey)}\nrMan.StartCombat rPrey', 'ref rMan\nref rPrey')
        good += squads.game.until(lambda: float(squads.of(prey, 'GetDead')) > 0, ATTACK_LASTS)
        squads.tell(prey, 'Disable')
    return good


def told(rows, key):
    """Counts for each order: how many of how many did it."""
    lines = []
    for alone in (False, True):
        for order in ORDERS:
            did = [r[key] for r in rows if r['order'] == order and r['alone'] == alone]
            lines.append(f'{"one soldier" if alone else "squad":12} {order:16} {sum(did):3} of {len(did):3} soldiers')
    return '\n'.join(lines)


if __name__ == '__main__':
    each, chance, rows = int(sys.argv[1]) if len(sys.argv) > 1 else 20, random.Random(7), []
    with Game(MODS, PLUGINS, 19) as game:
        game.enter('HWTrial', *ON_DECK)
        game.run('player.SetAV Health 100000')
        squads = Squads(game)
        for number in range(math.ceil(each * len(ORDERS) / len(SQUADS))):
            fresh = one_round(squads, number, chance)
            rows += fresh
            print(number, [(r['order'], r['good'], r['moved'], r['player'], r['flag']) for r in fresh], flush=True)
            if not game.alive(): print('The game stopped answering'); break
        (SCRATCH / 'squad_orders.json').write_text(json.dumps(rows))
        game.picture(SCRATCH / 'squad.jpg')
        print(told(rows, 'good'), flush=True)
        print('sent at an animal', attacks(squads, each), 'of', each)
