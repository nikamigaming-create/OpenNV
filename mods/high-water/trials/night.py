"""The first night of High Water, played with the squad: an ordinary player without help, every order once where it is of use.

    hold.py 6 night:sea          from the dark water to the raft, as it comes
    hold.py 6 night:hotel        from the raft to the title. The way there is cut short: the boat begins near the raft
"""
import math
import sys
import time

import play
from game import Game, said
from squad_orders import CREW, DECLARED, Squad

UNIT = play.UNIT
WALKWAY, FAR_END = (-8., 37.9), (11., 38.)                               # where the walkway begins and ends


class Mates(Squad):
    """The three whom the story has brought."""
    def __init__(self, game):
        self.game = game
        for n in range(3): game.answer(f'let rWho := player.AuxVarGetRef "_HWMate" {n}\nplayer.AuxVarSetRef "*Tried" rWho {n}\nSetFunctionValue 1', DECLARED)

    def metres(self, n): return tuple(v / UNIT for v in self.at(n))
    def health(self): return [round(self.ask(n, '', 'rWho.GetHealthPercentage') * 100) for n in range(3)]

    def tell(self, when):
        for n in range(3):
            x, y = self.metres(n)
            order, down, fights = (self.ask(n, '', what) for what in ('rWho.AuxVarGetFlt "_FCSqMove"', 'rWho.GetKnockedState', 'rWho.IsInCombat'))
            said(when, f'{CREW[n]} at {x:.0f} {y:.0f}, order {order:.0f}, down {down:.0f}, fights {fights:.0f}')

    def off(self, n, place): return round(math.dist(self.metres(n), place), 1)

    def order(self, what, *choices):
        """Gives an order through the pages, and says so if they do not open."""
        try: self.radio(*choices)
        except ValueError as wrong: return said(f'NOT GIVEN: {what}', wrong)
        said('order', what)


def fallen(player):
    """The game takes somebody who sits for somebody who falls."""
    said('falls since', f'{player.value("player.GetFallTimeElapsed"):.1f} s, health {player.value("player.GetAV Health"):.0f}')


def begin(short):
    """The story from its beginning. No help for the player, who has a gun and leather on."""
    game = Game([], [], 0)
    game.run(f'let rIt := GetFormFromMod "FalloutNV.esm" "{play.ARMOUR}"\nplayer.AddItem rIt 1 1\nplayer.EquipItem rIt 0 1\nToggleFirstPerson 1', 'ref rIt')
    start = (-343, 560) if short else (210, -7000)
    play.anew(game, *start)
    said('arrived', game.move('HWMiami', *start, 60))
    player = play.Player(game)
    said('health', player.value('player.GetAV Health'))
    if short:
        said('three aboard', player.wait(lambda: player.kept('Aboard') >= 3, 30))
        fallen(player)
        game.run('player.AuxVarSetFlt "*HWClock" 0\nplayer.AuxVarSetFlt "_HWBeat" 4')
        said('reached the raft', player.drive(play.RAFT, 3))
        fallen(player)
        player.wait(lambda: player.beat >= 5, 15)
        time.sleep(2)
        fallen(player)
    return player


def sea():
    player = begin(False)
    play.sea(player)
    time.sleep(3)
    fallen(player)
    said('alive', player.value('player.GetDead') == 0)
    Mates(player.game).tell('on the raft')


def terrace(player, squad):
    """They wait on the raft, are called up, and the pelican comes."""
    squad.order('all wait on the raft', 'Everyone', 'Wait here')
    player.walk(play.TO_THE_TERRACE)
    time.sleep(3)
    squad.tell('waiting')
    squad.order('all follow', 'Everyone', 'Follow me')
    player.wait(lambda: player.kept('Act') >= 2, 40)
    player.picture('night-snatch')
    said('stolen', player.game.answer('let rGear := player.AuxVarGetRef "_HWGear"\nSetFunctionValue rGear', 'ref rGear'))
    player.wait(lambda: player.beat >= 6, 40)
    squad.tell('following')
    said('away from the player', [squad.off(n, player.at()) for n in range(3)])


def walkway(player, squad):
    """Brill goes ahead, Sato guards the near end, all are low and quiet until the gators come."""
    squad.order('all crouch', 'Everyone', 'Fire and stance', 'Crouch')
    squad.order('all hold fire', 'Everyone', 'Fire and stance', 'Hold fire')
    player.walk(((-10., 33.),))
    player.look_at(*WALKWAY, 12)
    squad.order('Brill goes to the walkway', 'Brill', 'Go where I look')
    time.sleep(6)
    said('Brill from there', squad.off(0, WALKWAY))
    player.walk((WALKWAY,))
    squad.order('Sato guards the end', 'Sato', 'Guard this place')
    squad.order('all stand', 'Everyone', 'Fire and stance', 'Stand')
    player.walk(play.TO_THE_ROOF[1:3])
    said('gators', player.wait(lambda: player.kept('Gators') >= 1, 10))
    squad.order('weapons free', 'Everyone', 'Fire and stance', 'Weapons free')
    near = min(play.GATORS, key=lambda g: math.dist(player.at(), (player.of(g, 'GetPos X') / UNIT, player.of(g, 'GetPos Y') / UNIT)))
    player.look_at(player.of(near, 'GetPos X') / UNIT, player.of(near, 'GetPos Y') / UNIT, 14)
    squad.order('Pardo attacks the nearest', 'Pardo', 'Attack that')
    said('Pardo has a target', squad.ask(1, 'let rThing := rWho.AuxVarGetRef "_FCSqTarget"', 'IsReference rThing'))
    player.picture('night-fight')
    dead = lambda: sum(player.of(g, 'GetDead') + player.of(g, 'GetDisabled') > 0 for g in play.GATORS)
    end = time.time() + 75
    while time.time() < end and dead() < 4 and player.value('player.GetDead') == 0:
        for n in range(3):
            if squad.ask(n, '', 'rWho.AuxVarGetFlt "_FCSqDown"') == 1:
                squad.ask(n, 'rWho.Activate player 1', '1')
                said('helped up', CREW[n])
        player.watch(), time.sleep(1)
    said('gators gone', f'{dead()} of 4 after {75 - end + time.time():.0f} s, player {player.value("player.GetAV Health"):.0f} health, squad {squad.health()} percent')
    player.picture('night-after')


def roof(player, squad):
    """Pardo's body for a look round, everybody up to the pelican, the gun back, the fog and the title."""
    squad.order('into Pardo', 'Pardo', 'Take over')
    time.sleep(2)
    said('in the body', player.value('player.AuxVarSize "_FCSqBody"')), player.picture('night-as-pardo')
    squad.order('back', 'Go back')
    time.sleep(2)
    squad.order('all follow', 'Everyone', 'Follow me')
    said('walked up to the roof', player.walk(play.TO_THE_ROOF[2:]))
    time.sleep(1.5), player.look(0, 10), player.picture('night-dropped')
    squad.tell('on the roof')
    player.game.run('let rGear := player.AuxVarGetRef "_HWGear"\nif (player.GetItemCount rGear) == 0\nplayer.AddItem rGear 1 1\nendif', 'ref rGear')      # picking up is a key press that needs an eye
    player.wait(lambda: player.beat >= 7, 15)
    player.look_at(6, 64, 5)
    player.wait(lambda: player.kept('Clock') > 18, 25), player.picture('night-title')
    player.wait(lambda: player.beat == 8, 15)


def hotel():
    player = begin(True)
    squad = Mates(player.game)
    said('joined', player.value('player.AuxVarSize "_FCSquad"'))
    for scene in (terrace, walkway, roof): scene(player, squad)
    said('ended with beat', int(player.kept('Beat')))


PARTS = {'sea': sea, 'hotel': hotel}


def main(part='hotel'): PARTS[part]()


if __name__ == '__main__': main(*sys.argv[1:])
