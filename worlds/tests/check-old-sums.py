"""Does somebody still think the same of the player once the converter has drawn the many sums of Fallout 2 together?

It makes up players, finds the way each of them takes through a greeting, and works out every number that way remembers,
as the old script does it and as the converted one does. It needs the owner's Fallout 2 and neither New Vegas nor a build.
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.classic import intcode
from worlds.classic.people import THINGS
from worlds.classic.speech import Speech
from worlds.classic.sums import SETS, even_out

PEOPLE = {'acnagor': 'arvillag', 'kctorr': 'klacanyn', 'vccurtis': 'vctydwtn', 'ahelder': 'arvillag', 'gcharold': 'gecksetl'}
PLAYERS, ENOUGH = 400, 200
KARMA = ('global_var', 0)


def value(what, player):
    """A number of the old script for one made-up player."""
    if isinstance(what, (int, float)):
        return what
    if what[0] == 'not':
        return int(not value(what[1], player))
    if what[0] in intcode.DO and len(what) == 3:
        return intcode.DO[what[0]](value(what[1], player), value(what[2], player))
    if what not in player:
        player[what] = random.choice((0, 0, 1, 2, 5, 9))
    return player[what]


def remembered(path, player):
    return [value(step[2], player) for step in path.then if step[0] in SETS]


def main():
    random.seed(1)
    compared = shared = 0
    for script, stem in PEOPLE.items():
        speech = Speech('fallout-2', 'TEST', 0x5000000, {thing: 0x1000 for thing in THINGS.values()}, THINGS)
        speech.talk(script, stem)
        paths = intcode.paths(speech.program, 'talk_p_proc', inline=speech.inline, stop=('end_dialogue',),
                              given=speech.kept, settled=speech.settled)
        before = [path.copy() for path in paths]
        even_out(paths, speech.worth)
        shared += sum(old.then != new.then for old, new in zip(before, paths))
        for _ in range(PLAYERS):
            player = {KARMA: random.randint(-1200, 1200), ('game_time',): random.randint(0, 500) * 864000}
            for old, new in zip(before, paths):
                if all(bool(value(question, player)) == answer for question, answer in old.when):
                    compared += 1
                    if remembered(old, player) != remembered(new, player):
                        raise SystemExit(f'{script} thinks something else of a player: {old.when}')
                    break
    if compared < ENOUGH or not shared:
        raise SystemExit(f'Too little was compared: {compared} players, {shared} ways with a shared sum')
    print(compared, 'players compared,', shared, 'ways with a shared sum')


if __name__ == '__main__':
    main()
