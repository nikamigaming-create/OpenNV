"""Everybody who has a part in King Tide: the squad in the boat, and the family that skins gators in the swamp."""
from kit.people import ASIAN, BLACK, FACTIONS, HISPANIC, SPELLS, STATS, WHITE, Face, Person, human
from kit.records import OWN
from kit.theirs import RAIDERS, WANDERS

SQUAD, SKINNERS, SISTERS, CLERK, BOAT_PEOPLE = OWN | 0x1b10, OWN | 0x1b00, OWN | 0x1b08, OWN | 0x1b0a, OWN | 0x3600
SETTLER = 0xb8977                          # somebody of Novac, whose strength the sisters have

DARK_BROWN, HAZEL, BLUE, GREEN = 0x4256, 0x4255, 0x4253, 0x4252            # not 0x4254: its picture is missing from the game, and the eyes turn purple
EYEPATCH, MUTTONCHOPS, CHOPPER = 0x73d56, 0x66fd1, 0x66fd6
OLD_BUN, SHAGGY, BEDRAGGLED, THINNING, WASTER, CREST, RIDGE = 0x44529, 0x5dc73, 0x5dc6b, 0x2a185, 0x298cd, 0x6fc19, 0x72e34
OLD_WOMAN, SOLDIERLY_MAN, YOUNG_WOMAN, RAIDER, RAIDER_WOMAN = 0x19fd5, 0x2ab62, 0x2e, 0x94eee, 0x9c468
LEVER_SHOTGUN, SMALL_MACHINE_GUN, HUNTING_RIFLE, SINGLE_SHOTGUN, VARMINT_RIFLE, MACHETE = 0x8ed0c, 0x4321, 0x4333, 0xe393b, 0x7ea24, 0xce569
SHELLS_20, ROUNDS_10MM, ROUNDS_308, ROUNDS_556 = 0xe86f2, 0x4241, 0x6b53c, 0x4240

THE_SQUAD = (
    # She lost the eye to a pelican and does not talk about it.
    Person('Sergeant Odessa Brill', Face(BLACK, True, True, 3, 1.3, (-46, -44, -42), ('spots_of_age', 'bitten'), OLD_BUN, (188, 184, 176), (EYEPATCH,), DARK_BROWN, 1.02),
           OLD_WOMAN, (0x10d8dc, 0xcd270), ((LEVER_SHOTGUN, 1), (SHELLS_20, 80))),
    # He keeps the engine alive, and wears the hard hat because of the pelicans.
    Person('Corporal Hollis Pardo', Face(HISPANIC, False, False, 1, 1.3, (-26, -32, -34), ('sunburn', 'stubble'), THINNING, (44, 34, 28), (MUTTONCHOPS,), DARK_BROWN, 1.08),
           SOLDIERLY_MAN, (0x109a93, 0xe78c6), ((SMALL_MACHINE_GUN, 1), (ROUNDS_10MM, 240))),
    # The best shot of the three. She cannot swim, and has told nobody yet.
    Person('Private Juni Sato', Face(ASIAN, False, True, 5, 1.3, (2, -8, -18), ('freckles', 'goggles'), SHAGGY, (38, 92, 88), (), DARK_BROWN, .94),
           YOUNG_WOMAN, (0x3064d,), ((HUNTING_RIFLE, 1), (ROUNDS_308, 80))))

THE_FAMILY = (
    ('gun', Person('Mother Grist', Face(WHITE, True, True, 2, 1.4, (-12, -20, -26), ('spots_of_age', 'sunburn'), BEDRAGGLED, (204, 198, 186), (), BLUE, .96),
                   OLD_WOMAN, (0xef1cc, 0x10a427), ((SINGLE_SHOTGUN, 1), (SHELLS_20, 40)))),
    ('blade', Person('Cousin Ott', Face(WHITE, False, False, 4, 1.5, (-14, -24, -30), ('sunburn', 'bitten', 'stubble'), WASTER, (142, 92, 48), (CHOPPER,), GREEN, 1.10),
                     RAIDER, (0xcb5fe,), ((MACHETE, 1),))),
    ('rifle', Person('Snapper Dew', Face(BLACK, False, False, 6, 1.4, (-60, -56, -50), ('warpaint',), CREST, (30, 26, 24), (), HAZEL, 1.04),
                     RAIDER, (0xa4731,), ((HUNTING_RIFLE, 1), (ROUNDS_308, 40)))),
    # The lookout at the boat stand.
    ('rifle', Person('Nettie Crow', Face(HISPANIC, False, True, 0, 1.4, (-14, -18, -24), ('mud', 'goggles'), RIDGE, (74, 34, 28), (), HAZEL, .98),
                     RAIDER_WOMAN, (0xa3045,), ((VARMINT_RIFLE, 1), (ROUNDS_556, 60)))))

THE_SISTERS = (
    # The older one has the pump for trucks. She was right about the flood and has not been asked.
    Person('Ardith Hobbs', Face(HISPANIC, True, True, 2, 1.5, (-8, -14, -20), ('spots_of_age', 'lines_of_age'), OLD_BUN, (196, 192, 186), (), DARK_BROWN, 1.),
           OLD_WOMAN, (0x340d1, 0x340cd), ((SINGLE_SHOTGUN, 1), (SHELLS_20, 40))),
    # The younger one has the pump for boats. She was right about the flood too.
    Person('Nell Hobbs', Face(HISPANIC, True, True, 5, 1.3, (-20, -28, -34), ('sunburn', 'lines_of_age'), SHAGGY, (176, 170, 160), (), HAZEL, .95),
           OLD_WOMAN, (0x1ba00, 0x9b189), ((SINGLE_SHOTGUN, 1), (SHELLS_20, 40))))

# He has the night desk of the hotel, and it is always night there.
THE_CLERK = Person('Mr. Ormond Pell', Face(WHITE, True, False, 3, 1.3, (10, 2, -6), ('spots_of_age', 'lines_of_age'), THINNING, (196, 192, 184), (), BLUE, 1.03), SOLDIERLY_MAN, (0xb1056,), ())

# They live on the water of Miami. The first two trade from the steamboat, the third keeps the lamp of the lighthouse, the last two fish from a roof.
THE_BOAT_PEOPLE = (
    Person('Captain Delphine Oakes', Face(BLACK, True, True, 6, 1.3, (-38, -40, -42), ('spots_of_age', 'lines_of_age'), BEDRAGGLED, (170, 166, 158), (), HAZEL, .99), OLD_WOMAN, (0x340d1, 0xcd270), ((LEVER_SHOTGUN, 1), (SHELLS_20, 40))),
    Person('Tobias Reck', Face(WHITE, False, False, 7, 1.3, (-10, -20, -26), ('sunburn', 'stubble'), THINNING, (120, 92, 62), (MUTTONCHOPS,), GREEN, 1.05), SOLDIERLY_MAN, (0x109a93,), ((VARMINT_RIFLE, 1), (ROUNDS_556, 60))),
    Person('Lampkeeper Ines Varga', Face(HISPANIC, False, True, 8, 1.3, (-6, -12, -18), ('freckles', 'goggles'), SHAGGY, (52, 36, 30), (), DARK_BROWN, 1.01), YOUNG_WOMAN, (0x1ba00, 0x9b189), ((HUNTING_RIFLE, 1), (ROUNDS_308, 40))),
    Person('Oriel Finch', Face(ASIAN, True, False, 2, 1.3, (-16, -22, -26), ('sunburn', 'lines_of_age'), THINNING, (150, 146, 140), (), DARK_BROWN, .97), SOLDIERLY_MAN, (0x109a93,), ((MACHETE, 1),)),
    Person('Cass Finch', Face(ASIAN, False, True, 7, 1.3, (-4, -12, -20), ('freckles',), RIDGE, (34, 28, 26), (), HAZEL, .95), YOUNG_WOMAN, (0x340d1,), ((SINGLE_SHOTGUN, 1), (SHELLS_20, 20))))

EVERYBODY = {SQUAD + n: person for n, person in enumerate(THE_SQUAD)} | {SKINNERS + n: person for n, (_, person) in enumerate(THE_FAMILY)} | {SISTERS + n: person for n, person in enumerate(THE_SISTERS)} | {CLERK: THE_CLERK} | {BOAT_PEOPLE + n: person for n, person in enumerate(THE_BOAT_PEOPLE)}


def spoken_by(form):
    """Somebody who has a voice of their own."""
    from talk import SPEAKERS, voice                     # not above, because the talk asks here who is who
    return EVERYBODY[form]._replace(voice=next(voice(s) for s in SPEAKERS if s.form == form))


def records(key):
    """The records of all of them. ``key`` begins the names under which the game's own editor lists them."""
    said = b''.join(human(SQUAD + n, f'{key}Squad{n + 1}', person, None, 0, level=8, health=130) for n, person in enumerate(THE_SQUAD))
    said += b''.join(human(SISTERS + n, f'{key}Sister{n + 1}', spoken_by(SISTERS + n), SETTLER, STATS, (WANDERS,)) for n in range(len(THE_SISTERS))) + human(CLERK, f'{key}Clerk', spoken_by(CLERK), SETTLER, STATS)
    said += b''.join(human(BOAT_PEOPLE + n, f'{key}BoatPeople{n + 1}', spoken_by(BOAT_PEOPLE + n), SETTLER, STATS) for n in range(len(THE_BOAT_PEOPLE)))
    # They are enemies of the player as every raider is. Their mind is their own, or they would shoot at the gators the whole day.
    return said + b''.join(human(SKINNERS + n, f'{key}Skinner{n + 1}', person, RAIDERS[like], STATS | FACTIONS | SPELLS, (WANDERS,)) for n, (like, person) in enumerate(THE_FAMILY))
