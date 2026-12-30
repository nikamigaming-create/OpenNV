"""What still holds the player, or follows them, once they have left Miami? Nothing may.

    hold.py 6 leave:boat          leaves from the seat of the boat, as somebody whom the truck takes home in the middle of the story
    hold.py 6 leave:door          goes through a door out of the seat: the boat takes them back, and they go on from there
    hold.py 6 leave:squad         leaves with the squad as companions, by way of the swamp, and comes back
"""
import sys
import time

import night
import play
from game import Game, said
from squad_orders import CREW, DECLARED

HOME = 'WastelandNV', -67600, 3000, 8600                                 # beside the road at Goodsprings
SCRIPTS = [f'FCSquad/{name}' for name in 'Rest Home Watch Tick Join Leave Post'.split()] + [f'HighWater/{name}' for name in 'Away Begin Loose Story Land Guard Nest'.split()]


def compiled(game):
    for name in SCRIPTS:
        result = game.answer(f'let rCall := CompileScript "{name}.txt"\nSetFunctionValue rCall', DECLARED)
        if not result.startswith('form') or result.startswith('form 00000000'):
            raise RuntimeError(f'{name} did not compile: {result}')


def held(game, when):
    """What of the story still has a hand on the player."""
    world = game.answer('let rThing := player.GetParentWorldspace\nSetFunctionValue rThing', DECLARED)
    seat = game.ask('player.AuxVarGetRef "*HWBoat"')
    said(when, f'boat {seat}, an hour takes {game.ask("GetGlobalValue TimeScale")}, health {game.number("player.GetAV Health"):.0f}, world {world}, frames {game.state().get("fps")}')


def soldiers(squad, when):
    for n in range(3):
        teammate, order = (squad.ask(n, '', what) for what in ('rWho.GetPlayerTeammate', 'rWho.AuxVarGetFlt "_FCSqMove"'))
        there = squad.ask(n, 'let rCall := CompileScript "FCSquad/Home.txt"\nlet iGot := Call rCall rWho rWho', 'iGot')
        said(when, f'{CREW[n]}: companion {teammate:.0f}, in their land {there:.0f}, order {order:.0f}, {squad.ask(n, "", "rWho.GetDistance player"):.0f} units away')
    said(when, ('the squad rests', squad.game.ask('player.AuxVarGetFlt "_FCSqRest"')))


def go_home(game):
    """As the drive home does it: whatever holds the player lets go first, and then they are moved."""
    game.run('let rCall := CompileScript "FCSquad/Rest.txt"\nCall rCall 1\nlet rCall := CompileScript "HighWater/Away.txt"\nCall rCall', DECLARED)
    said('gone', game.move(*HOME))
    time.sleep(5)


def boat():
    game = Game([], [], 0)
    compiled(game)
    held(game, 'before')
    play.anew(game)
    said('arrived', game.move('HWMiami', 210, -7000, 60))
    time.sleep(12)
    held(game, 'in the boat')
    go_home(game)
    held(game, 'at home')


def door():
    game = Game([], [], 0)
    play.anew(game)
    said('arrived', game.move('HWMiami', 210, -7000, 60))
    time.sleep(12)
    held(game, 'in the boat')
    said('through the door', game.move('HWGlades', -3800, 7400, 60))
    time.sleep(12)
    held(game, 'afterwards')
    said('the story', [game.ask(f'player.{what}') for what in ('AuxVarGetFlt "_HWBeat"', 'AuxVarGetFlt "*HWSeated"', 'AuxVarGetFlt "_HWAboard"', 'GetPos X', 'GetPos Y')])


def squad():
    player = night.begin(True)
    game, mates = player.game, night.Mates(player.game)
    soldiers(mates, 'on the raft')
    said('to the swamp', game.move('HWGlades', -3800, 7400, 60))
    time.sleep(5)
    soldiers(mates, 'in the swamp')
    go_home(game)
    held(game, 'at home'), soldiers(mates, 'at home')
    said('back', game.move('HWMiami', -455, 1590, 60))
    time.sleep(8)
    held(game, 'in Miami again'), soldiers(mates, 'in Miami again')


def main(part='squad'): {'boat': boat, 'door': door, 'squad': squad}[part]()


if __name__ == '__main__': main(*sys.argv[1:])
