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

    def trace(self, man):
        """Read the actual order, package, motion and marker in the same frame."""
        return self.game.answer(f'''let rWho := {the(man)}
let rPost := rWho.AuxVarGetRef "_FCSqPost"
let rPack := rWho.AuxVarGetRef "_FCSqPackage"
let iActive := (rWho.GetCurrentStablePackage) == rPack
let sTrace := "order " + $(rWho.AuxVarGetFlt "_FCSqMove") + " active " + $iActive
let sTrace := sTrace + " xyz " + $(rWho.GetPos X) + " " + $(rWho.GetPos Y) + " " + $(rWho.GetPos Z)
let sTrace := sTrace + " speed " + $(rWho.GetActorVelocity X) + " " + $(rWho.GetActorVelocity Y)
if eval IsReference rPost
    let sTrace := sTrace + " marker " + $(rPost.GetPos X) + " " + $(rPost.GetPos Y) + " " + $(rPost.GetPos Z)
endif
let sTrace := sTrace + " combat " + $(rWho.IsInCombat) + " dead " + $(rWho.GetDead)
SetFunctionValue sTrace''', 'ref rWho\nref rPost\nref rPack\nint iActive\nstring_var sTrace')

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

    def offset(self, prey):
        """The bird can move. Take all three coordinates in the same frame."""
        value = self.game.answer(f'''let rPrey := {the(prey)}
let sText := "" + $((rPrey.GetPos X) - (player.GetPos X)) + " " + $((rPrey.GetPos Y) - (player.GetPos Y))
SetFunctionValue (sText + " " + $((rPrey.GetPos Z) - (player.GetPos Z)))''', 'ref rPrey\nstring_var sText')
        return tuple(map(float, value.split()))

    def sight(self, prey):
        return self.game.answer(f'''let rPrey := {the(prey)}
let rEx := GetCrosshairRefEx
let rPick := GetCrosshairRef
let iMatch := rPick == rPrey
let sText := "first " + $(IsPC1stPerson) + " angles " + $(player.GetAngle Z) + " " + $(player.GetAngle X)
let sText := sText + " range " + $(GetNumericGameSetting "iActivatePickLength") + " distance " + $(player.GetDistance rPrey)
let sText := sText + " los " + $(player.GetLOS rPrey) + " extended " + $(IsReference rEx)
SetFunctionValue (sText + " current " + $(IsReference rPick) + " match " + $iMatch)''',
                                'ref rPrey\nref rEx\nref rPick\nint iMatch\nstring_var sText')

    def aim(self, prey):
        """Try the real sight line. Never write the radio's captured target."""
        self.game.run('if IsPC1stPerson == 0\nToggleFirstPerson 1\nendif')
        for height in (54, 65, 42, 75, 32, 20, 85):
            dx, dy, dz = self.offset(prey)
            yaw = math.degrees(math.atan2(dx, dy)) % 360
            pitch = math.degrees(math.atan2(118 - dz - height, math.hypot(dx, dy)))
            self.game.run(f'player.SetAngle Z {yaw:.2f}\nplayer.SetAngle X {pitch:.2f}')
            time.sleep(.13)
            if self.matches(prey, 'GetCrosshairRefEx'):
                print('on target', round(yaw, 1), round(pitch, 1), flush=True)
                return True
            print('sight', (dx, dy, dz), 'wanted', round(yaw, 1), round(pitch, 1), self.sight(prey), flush=True)
        return False

    def matches(self, prey, expression):
        result = self.game.answer(f'''let rPrey := {the(prey)}
let rSeen := {expression}
SetFunctionValue ((IsReference rPrey) && rSeen == rPrey)''', 'ref rPrey\nref rSeen')
        return float(result) == 1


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
    if WAIT in (order, own_order):
        for index, man in enumerate(squad.men):
            if (own_order if index == alone else order) == WAIT:
                print('wait at', number, CREW[index], squad.trace(man), flush=True)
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
    for index, row in enumerate(rows):
        if not obeyed(row):
            print('miss at', number, row['man'], 'from', before[index], squad.trace(squad.men[index]), flush=True)
    return rows


def drills(squad, times):
    """Measure actual crouch and fire state on each soldier, each transition."""
    actors = '\n'.join(f'''let rWho := {the(member)}
if eval (rWho.IsSneaking) == iWant && (rWho.GetCombatDisabled) == iWant
    let iSaw += 1
endif''' for member in squad.men)
    for cycle in range(times):
        for want in (1, 0):
            commands = f'''let rCall := CompileScript "Squad/Order.txt"
let iAccepted := Call rCall player {7 - want} player
let iAccepted += Call rCall player {9 - want} player
SetFunctionValue iAccepted'''
            accepted = squad.game.answer(commands, 'ref rCall\nint iAccepted')
            if int(float(accepted)) != 2 * len(squad.men):
                raise RuntimeError(f'Drill {cycle + 1} acceptance count {accepted}')

            def observed():
                count = squad.game.answer(f'let iWant := {want}\n{actors}\nSetFunctionValue iSaw',
                                           'ref rWho\nint iWant\nint iSaw')
                return int(float(count)) == len(squad.men)

            if not squad.game.until(observed, 3):
                raise RuntimeError(f'Drill {cycle + 1} failed, expected crouch and hold {want}')
        print('crouch, hold and release', cycle + 1, 'of', times, flush=True)


def regroup(squad):
    """An independent return after walking, including release of guard posts."""
    squad.game.run('player.SetPosEx ' + ' '.join(map(str, ON_DECK)))
    if squad.call('Order', order=1) != len(CREW):
        raise RuntimeError('Could not issue follow to the squad')
    start = time.monotonic()
    next_sample = 0

    def together():
        nonlocal next_sample
        distances = [squad.of(m, 'GetDistance player') for m in squad.men]
        elapsed = time.monotonic() - start
        if elapsed >= next_sample:
            print(f'after {elapsed:.1f}s', distances, 'from', squad.game.state().get('cell'), flush=True)
            next_sample += 5
        return all(d < 500 for d in distances)

    arrived = squad.game.until(together, 25)
    for name, member in zip(CREW, squad.men):
        active = squad.game.answer(f'let rWho := {the(member)}\nSetFunctionValue (rWho.GetCurrentStablePackage)',
                                   'ref rWho')
        cell = squad.game.answer(f'let rWho := {the(member)}\nSetFunctionValue (rWho.GetParentCell)', 'ref rWho')
        print('regroup', name, cell, (*squad.place(member), squad.of(member, 'GetPos Z')),
              'velocity', tuple(squad.of(member, f'GetActorVelocity {axis}') for axis in 'XY'),
              'distance', squad.of(member, 'GetDistance player'),
              active, 'combat', squad.of(member, 'IsInCombat'), 'dead', squad.of(member, 'GetDead'), flush=True)
    return arrived


def shot(squad, shooter, prey):
    """Keep target acquisition and damage distinct from the kill deadline."""
    observed = []
    source = f'''let rWho := {the(squad.men[shooter])}
let rBird := {the(prey)}
let rAim := rWho.GetCombatTarget
let iAiming := rAim == rBird
let sText := "" + $(rBird.GetDead) + " " + $(rBird.GetAV Health) + " " + $(rWho.IsInCombat)
let sText := sText + " " + $iAiming + " " + $(rWho.GetLOS rBird) + " " + $(rWho.GetDistance rBird)
SetFunctionValue sText'''

    def down():
        value = squad.game.answer(source, 'ref rWho\nref rBird\nref rAim\nint iAiming\nstring_var sText')
        if len(value.split()) != 6:
            raise RuntimeError(f'Missing attack sample from {CREW[shooter]}: {value}')
        observed.append(tuple(map(float, value.split())))
        return observed[-1][0] == 1

    killed = squad.game.until(down, ATTACK_LASTS)
    print('attack', CREW[shooter], 'first and last dead/hp/combat/aim/los/distance',
          observed[0], observed[-1], 'on target', sum(row[3] == 1 for row in observed),
          'of', len(observed), flush=True)
    return killed


def attacks(squad, times, end, first, radio):
    """Send one soldier at a time from the initial muster. Check the others hold fire."""
    good = tried = 0
    for n in range(times):
        if time.time() >= end:
            break
        if squad.call('Order', order=6) != len(CREW):
            raise RuntimeError('Group hold fire failed')
        shooter = (first + n) % len(CREW)
        who = the(squad.men[shooter])
        prey = squad.spawn(FLAMINGO, WORLD_MOD, 105 if radio else 500)
        try:
            if squad.call('Order', who, 5, the(prey)):
                raise RuntimeError('Hold fire did not block an attack')
            if squad.call('Order', who, 7) != 1:
                raise RuntimeError('Release refused')
            shield = f'''let rCall := CompileScript "Squad/Spare.txt"
let rTarget := {the(prey)}
Call rCall rTarget'''
            squad.game.run(shield + ' 1', 'ref rCall\nref rTarget')
            if not squad.of(prey, 'GetIsGhost') or squad.call('Order', who, 5, the(prey)):
                raise RuntimeError('Protection did not block an attack')
            squad.game.run(shield + ' 0', 'ref rCall\nref rTarget')
            if squad.of(prey, 'GetIsGhost'):
                raise RuntimeError('Protection did not end')
            if radio:
                if not squad.aim(prey):
                    # Keep the failed attempt in the total. The movement
                    # rounds are independent and can still report results.
                    tried += 1
                    print('radio target not proven, the bird never came under the crosshair', flush=True)
                    continue
                squad.radio(CREW[shooter], 'Attack that')
                if not squad.matches(prey, 'player.AuxVarGetRef "*_FCSqAim"'):
                    raise RuntimeError('The radio did not capture the bird under the crosshair')
                print('radio target verified for', CREW[shooter], flush=True)
            elif squad.call('Order', who, 5, the(prey)) != 1:
                raise RuntimeError('Attack order refused')
            tried += 1
            good += shot(squad, shooter, prey)
            for index, member in enumerate(squad.men):
                if index != shooter and squad.of(member, 'GetCombatDisabled') != 1:
                    raise RuntimeError('An uncommanded soldier was released')
        finally:
            squad.game.run(f'let rPrey := {the(prey)}\nrPrey.Disable\nrPrey.MarkForDelete', 'ref rPrey')
    if squad.call('Order', order=7) != len(CREW):
        raise RuntimeError('Could not release fire after the attack')
    return good, tried


def told(rows):
    """Counts for each order: how many of how many did it."""
    lines = []
    for alone in (False, True):
        for order in ORDERS:
            did = [obeyed(r) for r in rows if r['order'] == order and r['alone'] == alone]
            lines.append(f'{"one soldier" if alone else "squad":12} {order:16} {sum(did):3} of {len(did):3} soldiers')
    return '\n'.join(lines)


def trial(game, each, end, batch=0, mod='HighWater.esp', cycles=0, radio=False):
    if batch < 0 or each < 1:
        raise ValueError('Choose a nonnegative first batch and at least one of each order')
    rows = []
    chance = random.Random(1307)
    squad = Squad(game, mod)
    drills(squad, cycles)
    good, tried = attacks(squad, each, end, batch, radio)
    print(f'sent at an animal: {good} of {tried}', flush=True)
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
        for row in fresh:
            if not obeyed(row):
                print('miss', row, flush=True)
    print(told(rows), flush=True)
    arrived = regroup(squad)
    if len(rows) != each * len(ORDERS) * len(CREW) or good != each or not arrived or not all(map(obeyed, rows)):
        raise RuntimeError('Squad trial incomplete or diverged')


def private_trial(mod, batch, each, radio=False):
    """Use only the active host's private wire. Never start, stop or record a game."""
    import wire

    if batch < 0 or not 1 <= each <= 3 or batch + each > 20:
        raise ValueError('Choose one to three consecutive batches in the twenty-batch sweep')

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
    trial(game, each, time.time() + 300 * each, batch, mod, cycles=20 if batch == 0 else 1, radio=radio)


def main(each=20, minutes=18, batch=0):
    from game import Game

    game = Game([], [], 0)
    if not game.move('HWTrial', *ON_DECK):
        raise RuntimeError('Did not reach the trial deck')
    trial(game, each, time.time() + minutes * 60 - 40, batch)


if __name__ == '__main__':
    main(*(int(value) for value in sys.argv[1:]))
