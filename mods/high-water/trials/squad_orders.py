"""Does the squad do what it is told, every time? Four orders, twenty times each, in the trial world.

In each round the three squads get three of the four orders through the pages of the squad radio. The orders go round, so that every
squad gets every order anew. Then the player is set down somewhere else on the deck, and after a while it is measured who did what.
One soldier of each squad has an order of its own that differs from its squad's. At the end soldiers are sent at an animal.

python squad_orders.py [times each order] [minutes]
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
KNIGHT, SQUADS, FLAMINGO = '034EB6', ('Alpha Squad', 'Bravo Squad', 'Charlie Squad'), '000830'
CHIEF, RADIO, FLAGS, RED_FLAG = '00F73B', '025C12', '01BF1F', '01BF3B'    # quests of the mod, and the flag to go to
BUTTONS = 'MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_ButtonList/MM_Button'
SOLDIERS = 3                                                             # in each squad
FOLLOW, WAIT, MARKER, GUARD = 'follow', 'wait', 'go to the flag', 'secure the area'
ORDERS = (FOLLOW, WAIT, MARKER, GUARD)
PRESSED = {FOLLOW: ('Follow.',), WAIT: ('Wait.',), GUARD: ('Secure my perimeter!',), MARKER: ('Move to marker.', 'Red.')}
ON_A_PAGE = 9                                                            # buttons at most
OWN_ORDER = {FOLLOW: 1, WAIT: 2, MARKER: 10, GUARD: 3}                    # what the mod writes on one soldier
MEASURED_AFTER, ATTACK_LASTS = 14., 8.                                   # seconds
# How far from the right place still counts, in units. The mod's own movements leave a soldier this much room (512, 1024, 1024 for one
# and 2048 for a squad), and a tenth more is allowed. For following, its 256 are to the man in front, so three men in a row get 700.
NEAR_PLAYER, STAYED, AT_FLAG, GUARDED, SQUAD_GUARDED = 700, 560, 1100, 1100, 2250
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

    def press(self, words):
        """Waits for a page of the radio and presses the button with these words. The game lists the buttons from the last to the first.
        A box with nothing but OK is not from the radio."""
        state = self.game.state
        while True:
            if not self.game.until(lambda: state().get('message') == '1', 6): return False
            time.sleep(.35)
            page = self.page()
            if len(page) > 1: break
            self.game.run(f'ClickMenuButton "{BUTTONS}:0" 1')
            time.sleep(.5)
        if words not in page: return False
        self.game.run(f'ClickMenuButton "{BUTTONS}:{page.index(words)}" 1')
        return self.game.until(lambda: state().get('message') == '0', 3) or True

    def page(self):
        """The words on the buttons of the open page."""
        lines = '\n'.join(f'let sWord := GetUIString "{BUTTONS}:{n}/string"\nlet sPage := sPage + sWord + "|"' for n in range(ON_A_PAGE))
        return [word for word in self.game.answer(f'let sPage := ""\n{lines}\nSetFunctionValue sPage', 'string_var sPage\nstring_var sWord').split('|') if word]

    def order(self, squad, order):
        """Through the pages of the radio, as a player does it. Says whether the order has reached the soldiers."""
        self.game.run(f'let rRadio := GetFormFromMod "{ORDERS_MOD}" "{RADIO}"\nResetQuest rRadio\nStartQuest rRadio', 'ref rRadio')
        for words in ('Squad commands.', 'Choose Squad', SQUADS[squad - 1], *PRESSED[order]):
            if not self.press(words): return False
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


def obeyed(row):
    """Whether a soldier is where the order puts it."""
    if row['order'] == FOLLOW: return row['player'] < NEAR_PLAYER
    if row['order'] == MARKER: return row['flag'] < AT_FLAG
    if row['order'] == WAIT: return row['moved'] < STAYED
    return row['moved'] < (GUARDED if row['alone'] else SQUAD_GUARDED)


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
            rows.append(dict(round=number, squad=squad, man=man, alone=alone, order=order, pages=given[squad][1],
                             moved=round(math.dist(before[man], after)), player=round(math.dist(after, goal)), flag=round(math.dist(after, flag))))
    return rows


def attacks(squads, times, end):
    """One soldier after the other is sent at an animal that stands somewhere on the deck. Gives how many did it, and of how many."""
    good = tried = 0
    men = [m for group in squads.men.values() for m in group]
    for n in range(times):
        if time.time() > end: break
        tried += 1
        prey, man = squads.spawn(FLAMINGO, WORLD_MOD, 500), men[n % len(men)]
        squads.game.run(f'let rMan := {the(man)}\nlet rPrey := {the(prey)}\nrMan.StartCombat rPrey', 'ref rMan\nref rPrey')
        good += squads.game.until(lambda: float(squads.of(prey, 'GetDead')) > 0, ATTACK_LASTS)
        squads.tell(prey, 'Disable')
    return good, tried


def told(rows):
    """Counts for each order: how many of how many did it."""
    lines = []
    for alone in (False, True):
        for order in ORDERS:
            did = [obeyed(r) for r in rows if r['order'] == order and r['alone'] == alone]
            lines.append(f'{"one soldier" if alone else "squad":12} {order:16} {sum(did):3} of {len(did):3} soldiers')
    return '\n'.join(lines)


def trial(game, each, end):
    """All rounds, or those that fit in before ``end``. Every round is kept at once, so that a second run can go on where the first one had to stop."""
    kept, chance = SCRATCH / 'squad_orders.jsonl', random.Random(time.time())
    rows = [json.loads(line) for line in kept.read_text().splitlines()] if kept.exists() else []
    game.run('player.SetAV Health 100000')
    squads = Squads(game)
    for number in range(rows[-1]['round'] + 1 if rows else 0, math.ceil(each * len(ORDERS) / len(SQUADS))):
        if time.time() > end: break
        fresh = one_round(squads, number, chance)
        if not game.alive(): return print('The game stopped answering')
        rows += fresh
        with kept.open('a') as file: file.writelines(json.dumps(row) + '\n' for row in fresh)
        print(number, [(r['order'], r['pages'], obeyed(r), r['moved'], r['player'], r['flag']) for r in fresh], flush=True)
    game.picture(SCRATCH / 'squad.jpg')
    print(told(rows), flush=True)
    print('sent at an animal: %d of %d' % attacks(squads, each, end))


def main():
    """What is still missing of the rounds, while hold.py holds the game."""
    game = Game([], [], 0)
    game.move('HWTrial', *ON_DECK)
    trial(game, 20, time.time() + 240)


if __name__ == '__main__':
    each, minutes = int(sys.argv[1]) if len(sys.argv) > 1 else 20, int(sys.argv[2]) if len(sys.argv) > 2 else 12
    end = time.time() + minutes * 60 - 40                                # the game has to be closed before the turn is over
    with Game(MODS, PLUGINS, minutes) as game:
        game.enter('HWTrial', *ON_DECK)
        trial(game, each, end)
