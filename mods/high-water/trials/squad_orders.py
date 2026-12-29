"""Stress the standalone orders with the actual crew on the trial deck.

The private wire host enters through private_trial. Under the old trial
host use python squad_orders.py [times per order] [minutes] [first batch].
Each round the whole squad gets an order through the radio. One named
soldier gets a different order. Results come from this session only.
"""
import math
import random
import sys
import time

from water_world import DECK

WORLD_MOD = 'HWTrial.esp'
CREW = ('Brill', 'Pardo', 'Sato')
FLAMINGO = '000830'
BUTTONS = 'MessageMenu/NOGLOW_BRANCH/MM_MainRect/MM_ButtonList/*'
FOLLOW, WAIT, MARKER, GUARD = 'Follow me', 'Wait here', 'Go to rendezvous', 'Guard my position'
ORDERS = (FOLLOW, WAIT, MARKER, GUARD)
ON_A_PAGE = 9
MEASURED_AFTER, ATTACK_LASTS = 14., 8.
NEAR_PLAYER, STAYED, AT_FLAG, GUARDED = 480, 160, 300, 500
EDGE, APART = 700, 2200
ON_DECK = ((DECK.east + DECK.west) // 2, (DECK.north + DECK.south) // 2, DECK.height + 12)


def the(name):
    return f'player.AuxVarGetRef "{name}"'


class Squad:
    def __init__(self, game, mod):
        self.game = game
        self.men = []
        for index, name in enumerate(CREW):
            member = self.spawn(f'{0x1B10 + index:06X}', mod)
            if self.call('Join', the(member)) != index + 1:
                raise RuntimeError(f'{name} could not join')
            self.men.append(member)

    def spawn(self, kind, mod, far=250):
        name = self.game.place(f'GetFormFromMod "{mod}" "{kind}"', far)
        time.sleep(1.2)
        return name

    def of(self, actor, value):
        return float(self.game.answer(
            f'let rMan := {the(actor)}\nSetFunctionValue (rMan.{value})', 'ref rMan'
        ))

    def call(self, script, who='player', order=None, target='player'):
        body = f'let rCall := CompileScript "Squad/{script}.txt"\nlet rWho := {who}\nlet rTarget := {target}\n'
        if order is not None:
            args = f'rWho {order} rTarget'
        elif script == 'Join':
            args = 'rWho'
        else:
            args = ''
        return int(float(self.game.answer(
            body + f'SetFunctionValue (Call rCall {args})', 'ref rCall\nref rWho\nref rTarget'
        )))

    def place(self, man):
        return tuple(self.of(man, f'GetPos {axis}') for axis in 'XY')

    def press(self, words):
        state = self.game.state
        if not self.game.until(lambda: state().get('message') == '1', 6):
            raise RuntimeError(f'No menu for {words}')
        time.sleep(.4)
        for index in range(ON_A_PAGE):
            label = self.game.ask(f'GetUIString "{BUTTONS}:{index}/string"')
            if not label.strip():
                label = self.game.ask(f'GetUIString "{BUTTONS}:{index}/ListItemText/string"')
            if words in label:
                self.game.run(f'ClickMenuButton "{BUTTONS}:{index}"')
                time.sleep(.6)
                return
        raise RuntimeError(f'Missing radio button {words}')

    def radio(self, *choices):
        if self.call('Open') != 1:
            raise RuntimeError('Radio refused')
        for words in choices:
            self.press(words)
        if not self.game.until(lambda: self.game.state().get('any_menu') == '0', 3):
            raise RuntimeError('Radio did not close')


def spots(count, chance):
    """Places on the deck that lie far from each other."""
    found = []
    while len(found) < count:
        spot = chance.uniform(DECK.west + EDGE, DECK.east - EDGE), chance.uniform(DECK.south + EDGE, DECK.north - EDGE)
        if all(math.dist(spot, other) > APART for other in found): found.append(spot)
        elif chance.random() < .02: found.clear()
    return found


def obeyed(row):
    if row['order'] == FOLLOW:
        return row['player'] < NEAR_PLAYER
    if row['order'] == MARKER:
        return row['flag'] < AT_FLAG
    if row['order'] == WAIT:
        return row['moved'] < STAYED
    return row['post'] < GUARDED


def one_round(squad, number, chance):
    game = squad.game
    post, flag, goal = spots(3, chance)
    order = ORDERS[number % len(ORDERS)]
    alone = number % len(CREW)
    own_order = ORDERS[(number + 2) % len(ORDERS)]
    if MARKER in (order, own_order):
        game.run(f'player.SetPosEx {flag[0]} {flag[1]} {ON_DECK[2]}')
        squad.radio('Mark rendezvous here')
    game.run(f'player.SetPosEx {post[0]} {post[1]} {ON_DECK[2]}')
    squad.radio('Everyone', order)
    squad.radio(CREW[alone], own_order)
    before = [squad.place(man) for man in squad.men]
    game.run(f'player.SetPosEx {goal[0]} {goal[1]} {ON_DECK[2]}')
    time.sleep(MEASURED_AFTER)
    if not game.alive() or game.state().get('any_menu') != '0':
        raise RuntimeError('The game did not stay in play')
    rows = []
    for index, man in enumerate(squad.men):
        after = squad.place(man)
        individual = index == alone
        rows.append(dict(
            round=number, man=CREW[index], alone=individual, order=own_order if individual else order,
            moved=round(math.dist(before[index], after)), player=round(math.dist(after, goal)),
            flag=round(math.dist(after, flag)), post=round(math.dist(after, post))
        ))
    return rows


def attacks(squad, times, end):
    """Send one soldier at a time, with the others under a hold-fire order."""
    good = tried = 0
    for n in range(times):
        if time.time() >= end:
            break
        if squad.call('Order', order=6) != len(CREW):
            raise RuntimeError('Group hold fire failed')
        who = the(squad.men[n % len(CREW)])
        prey = squad.spawn(FLAMINGO, WORLD_MOD, 500)
        try:
            if squad.call('Order', who, 7) != 1 or squad.call('Order', who, 5, the(prey)) != 1:
                raise RuntimeError('Attack order refused')
            tried += 1
            good += squad.game.until(lambda: squad.of(prey, 'GetDead') > 0, ATTACK_LASTS)
        finally:
            squad.game.run(f'let rPrey := {the(prey)}\nrPrey.Disable\nrPrey.MarkForDelete', 'ref rPrey')
    return good, tried


def told(rows):
    """Counts for each order: how many of how many did it."""
    lines = []
    for alone in (False, True):
        for order in ORDERS:
            did = [obeyed(r) for r in rows if r['order'] == order and r['alone'] == alone]
            lines.append(f'{"one soldier" if alone else "squad":12} {order:16} {sum(did):3} of {len(did):3} soldiers')
    return '\n'.join(lines)


def trial(game, each, end, batch=0, mod='HighWater.esp'):
    if batch < 0 or each < 1:
        raise ValueError('Choose a nonnegative first batch and at least one of each order')
    rows = []
    chance = random.Random(1307)
    squad = Squad(game, mod)
    # Advance to this batch's own seeded destinations. No previous logs needed.
    first = batch * len(ORDERS)
    for _ in range(first):
        spots(3, chance)
    for number in range(first, first + each * len(ORDERS)):
        if time.time() >= end:
            break
        fresh = one_round(squad, number, chance)
        rows.extend(fresh)
        print(number, [(r['man'], r['order'], obeyed(r)) for r in fresh], flush=True)
    print(told(rows), flush=True)
    good, tried = attacks(squad, each, end)
    print(f'sent at an animal: {good} of {tried}', flush=True)
    if len(rows) != each * len(ORDERS) * len(CREW) or good != each or not all(map(obeyed, rows)):
        raise RuntimeError('Squad trial incomplete or diverged')


def private_trial(mod, batch):
    """Use only the active host's private wire. Never start, stop or record a game."""
    import wire

    class PrivateGame:
        state = staticmethod(wire.state)
        alive = staticmethod(wire.alive)

        def until(self, test, seconds):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                if test():
                    return True
                time.sleep(.15)
            return False

        def ask(self, expr):
            return wire.script(expr, 6)

        def answer(self, body, declared=''):
            return wire.script(f'{declared}\nbegin function {{}}\n{body}\nend', 6)

        def run(self, body, declared=''):
            result = self.answer(body + '\nSetFunctionValue 1', declared)
            if result not in ('1', '1.0'):
                raise RuntimeError(f'{body} failed with {result}')

        def place(self, base, far):
            name = f'*FCSqDeck{time.time_ns()}'
            value = self.answer(f'''let rNew := player.PlaceAtMe ({base}) 1 {far}
player.AuxVarSetRef "{name}" rNew
SetFunctionValue (IsReference rNew)''', 'ref rNew')
            if value not in ('1', '1.0'):
                raise RuntimeError(f'Could not place {base}')
            return name

    game = PrivateGame()
    game.run('player.MoveToCell HWTrial ' + ' '.join(map(str, ON_DECK)))
    if not game.until(lambda: abs(float(game.state().get('x', 0)) - ON_DECK[0]) < 200
                      and game.state().get('loading') == '0', 30):
        raise RuntimeError('Trial deck did not load')
    time.sleep(1)
    trial(game, 1, time.time() + 270, batch, mod)


def main(each=20, minutes=18, batch=0):
    from game import Game

    game = Game([], [], 0)
    if not game.move('HWTrial', *ON_DECK):
        raise RuntimeError('Did not reach the trial deck')
    trial(game, each, time.time() + minutes * 60 - 40, batch)


if __name__ == '__main__':
    main(*(int(value) for value in sys.argv[1:]))
