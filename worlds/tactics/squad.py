"""The five who go along: people of the Brotherhood of the Midwest, each with a face, a voice and something to say.

Three are there from the start, one joins at Freeport and one at Rock Falls. How they obey orders is the business of
``mods/squad``, which every land shares.
"""
import sys
from collections import namedtuple
from pathlib import Path

from ..classic.target import OWN
from ..crosscountry.records import P, sub
from .people import PLAYER

HERE = Path(__file__).resolve().parents[2] / 'mods/squad'
if str(HERE) not in sys.path: sys.path.append(str(HERE))
import squad as orders                    # adds the folder of the people kit to the path as well
from kit.people import ASIAN, BLACK, HISPANIC, STATS, WHITE, Face, Person, human

ORDERS, PEOPLE, PLACED = OWN | 0x900, OWN | 0x950, OWN | 0x958
INITIATE = 0xe27e7                        # somebody of the Mojave's Brotherhood, whose strength they have
LASER, CELLS, RIFLE, ROUNDS_308, LEVER, RIOT, SHELLS, REPEATER, ROUNDS_357 = 0x4336, 0x4485, 0x4333, 0x6b53c, 0x8ed0c, 0x8ed0a, 0x8ecf5, 0x8f21a, 0x8ed02
OLD_BUN, SHAGGY, BEDRAGGLED, THINNING, WASTER, CREST = 0x44529, 0x5dc73, 0x5dc6b, 0x2a185, 0x298cd, 0x6fc19
MUTTONCHOPS, DARK_BROWN, HAZEL, BLUE, GREEN = 0x66fd1, 0x4256, 0x4255, 0x4253, 0x4252

Recruit = namedtuple('Recruit', 'joins folder spoken person')
"""``joins``: the mission from which on they are there. ``folder``: the game's name for the voice. ``spoken``: how the studio designs it."""
SQUAD = (
    # She has led four squads and still writes to the families.
    Recruit(1, 'FemaleAdult03', 'A Black American woman of about fifty, an army corporal. Level, dry, unhurried, a voice people obey. Close microphone, no music.',
            Person('Corporal Wilma Stroud', Face(BLACK, False, True, 6, 1.3, (-40, -38, -36), ('bitten',), OLD_BUN, (92, 88, 84), (), DARK_BROWN, 1.03), 0, (0x10d8dc,), ((LASER, 1), (CELLS, 240)))),
    # A farmer's son who counts everything, because at home somebody always took one.
    Recruit(1, 'MaleAdult02', 'A young American farm boy of about twenty. Earnest, a little slow, precise with numbers, midwestern. Close microphone, no music.',
            Person('Initiate Tobias Reck', Face(WHITE, False, False, 2, 1.3, (-8, -16, -22), ('freckles', 'sunburn'), WASTER, (176, 132, 78), (), BLUE, 1.09), 0, (0x20423,), ((RIFLE, 1), (ROUNDS_308, 80)))),
    # A doctor for cattle. The Brotherhood asked for a doctor, and he did not correct them until it was too late.
    Recruit(1, 'MaleOld01', 'An American country veterinarian of about sixty five. Kind, gravelly, matter of fact, a smile in it. Close microphone, no music.',
            Person('Doc Ansel Pruitt', Face(WHITE, True, False, 7, 1.3, (-14, -20, -24), ('spots_of_age', 'lines_of_age', 'stubble'), THINNING, (198, 194, 186), (MUTTONCHOPS,), HAZEL, .97), 0, (0xa3045,), ((LEVER, 1), (SHELLS, 80)))),
    # She had a ferry.
    Recruit(2, 'FemaleAdult04', 'A Hispanic American woman of about thirty five who ran a river ferry. Quick, wry, a raw edge. Close microphone, no music.',
            Person('Ines Calder', Face(HISPANIC, False, True, 3, 1.3, (-18, -24, -28), ('sunburn', 'goggles'), SHAGGY, (52, 38, 32), (), HAZEL, .98), 0, (0xc7c54,), ((REPEATER, 1), (ROUNDS_357, 120)))),
    # Nine and a half fingers, and no regrets about the half.
    Recruit(3, 'FemaleAdult05', 'An Asian American woman of about forty, a demolitions expert, cheerful and slightly deaf, so a little too loud. Close microphone, no music.',
            Person('Mags Ottoway', Face(ASIAN, False, True, 1, 1.4, (-6, -16, -24), ('mud', 'bitten'), BEDRAGGLED, (150, 60, 40), (), GREEN, .95), 0, (0x3064d,), ((RIOT, 1), (SHELLS, 100)))))


def records(voices):
    """The recruits and what the shared squad needs, by kind. ``voices``: the forms of the game's voices by name."""
    people = b''
    for n, recruit in enumerate(SQUAD):
        made = human(PEOPLE + n, f'FCTacticsRecruit{n + 1}', recruit.person._replace(voice=voices[recruit.folder]), INITIATE, STATS)
        voice = sub('VTCK', voices[recruit.folder])
        whole = made[24:].replace(voice, sub('SNAM', P('<IB3x', PLAYER, 0)) + voice, 1)
        people += made[:4] + P('<I', len(whole)) + made[8:24] + whole
    return {'NPC_': people} | shared()


def shared():
    """The orders of the shared squad, which only keeps farther away here: the player has room to talk even when all five came through a door."""
    made = orders.records(ORDERS, 'Tac')
    usual, farther = (orders.package(ORDERS + 1, 'TacSquadFollow', orders.FOLLOW, distance, orders.SWIM | orders.RUN) for distance in (300, 500))
    if not made['PACK'].startswith(usual): raise ValueError('The shared squad follow package has changed')
    return made | {'PACK': farther + made['PACK'][len(usual):]}
