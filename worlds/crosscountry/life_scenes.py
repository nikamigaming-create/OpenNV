"""Who one meets on each stretch of the Long Haul, from the Vegas end to the D.C. end, and what they are up to.

A scene is seen with the road in front: ``u`` to the right, ``v`` toward the road, in units (70 are a metre). No two
stretches share their cast or their rhythm. Empty road between two meetings is there on purpose, and before anything big
something small gives it away: birds in the air, bones, a wreck that somebody stripped in a hurry.
"""
from .life import BED, LOG, SIT, Bank, Beside, Crater, Stop, Walk

# Things of the games
LAWN_CHAIR, UMBRELLA, CRATE, CRATES, DRUM, TYRES, TYRE_STACK = 0x153553, 0x11a703, 0x137bd9, 0xe2a08, 0x1e009, 0x3ddba, 0xb834d
CAR, CAR2, SMALL_CAR, LORRY, TRUCK, BUS, CART, ENGINE = 0x225e8, 0x225fe, 0x25fdc, 0x17150d, 0x17150c, 0x6014e79, 0x96bc0, 0xcbc8e
BONES, VULTURES, SANDBAGS, SANDBAG, FIRE_BARREL = 0x16192c, 0x125e90, 0x213f2, 0x298e2, 0x1dd62
TENT, LEGION_TENT, TARP, GRILL, WOOD_BARREL = 0x1384b4, 0x128f26, 0x200c630, 0x7c245, 0x10a720
SHELTER, BUS_BENCH, STILL, SPIT, GECKO_SPIT, GORE, GORE_BAG, HIDE = (
    0x14a8b, 0x151502, 0xa00c6f0, 0x125c31, 0x200b437, 0x1faf8, 0x6eece, 0xf1e18)
COAL, GRAVE, BOAT, BOAT2, TRAILER = 0x800b7aa, 0x60a56ae, 0x453bc, 0x45262, 0xbafe6
SACK = 0x167acd                                 # what a travelling merchant of the games has to sell
# Marks for idle hands, and places for busy ones
POWDER_GUN, POWDER_BAT, FIRE_ANT, VICIOUS_DOG, HAM_RADIO, WORSHIP, SMOKE = 0x8d385, 0x8d373, 0x156780, 0x1cfa3, 0xea227, 0xa00fab8, 0x71fed
GUITAR, REPAIR, UNDER_TRUCK, AT_BONNET, RAKING, COWERING, FOLDED, DANCING, BIG_DANCE = (
    0x1674c6, 0x63410, 0x700450a, 0x7004515, 0x66ee4, 0x6c56b, 0x13441e, 0xa0114f0, 0xa0114f1)
IDLE, SMOKING, DRINKING, GRAZING, GNAWING, AT_CORPSE, SCAN = 0x288bd, 0xae8b3, 0x2ae2b, 0xca038, 0x89043, 0x9d8e6, 0x288be
MOURNING = 0x13a7f8
PUSH_UPS, SHOVEL, SHOVEL_LEFT, SHOVEL_RIGHT = 0x175f6b, 0xa010286, 0x800787d, 0x800787e
# The dead
DEAD_MAN, DEAD_GUARD, DEAD_BRAHMIN, DEAD_BRAHMIN2, DEAD_PACK, DEAD_DEER, DEAD_COYOTE, DEAD_RAT, DEAD_ROBOT, DEAD_MUTANT, DEAD_LURK = (
    0xa11f6, 0x10a14f, 0x1d3cd, 0x8ef28, 0x94bce, 0x1405b9, 0x136a45, 0xa3d15, 0xa4426, 0x6023b56, 0xa289f)
# Animals and machines
COYOTE, DEN_MOTHER, GECKO, GOLDEN_GECKO, FIRE_GECKO = 0x156766, 0x156765, 0x15676a, 0x156779, 0x156781
BIGHORNER, CALF, GIANT_SCORPION, BARK_SCORPION, SCORPION = 0x156773, 0x15678e, 0x156782, 0x15678d, 0x15677c
LAKELURK, CAZADOR, MANTIS, NIGHT_STALKER, DEATHCLAW, YOUNG_CLAW = 0x156784, 0x15677d, 0x156778, 0x15677b, 0x156786, 0xe5850
MOLE_RAT, BIG_MOLE_RAT, WILD_DOG, ANT, ANT_SOLDIER, BLOATFLY, ROACH, GIANT_RAT = (
    0x15676e, 0x15677a, 0x15c692, 0x15678a, 0x156772, 0x156764, 0x156770, 0x15676c)
ROTTEN_GHOUL, GLOWING_ONE, EAST_GHOUL, YAO_GUAI, CUB, MIRELURK, LURK_KING = (
    0x168b09, 0x168d0e, 0x603a6fa, 0x2009f5b, 0x200b624, 0x3a6fb, 0x7c6ef)
TROG, BIG_TROG, CENTAUR, GUNNER, MUTANT, MUTANT_BRUTE, BEHEMOTH = 0x94765, 0x9468d, 0x156774, 0x17442f, 0x603a6fd, 0x603a6fe, 0x1cf95
PROTECTRON, SENTRY_BOT, EYEBOT, RANCH_DOG, SALVAGE_DOG, MONGREL_DOG = 0x1cf8f, 0x1cf8a, 0x1cf73, 0xfeb84, 0xc938b, 0x60c48f0
# People just as the games made them
CARAVAN_TRADER, CARAVAN_GUARD, CARAVAN_BRAHMIN, MERCENARY_WOMAN, MERCENARY_MAN = 0x1543bd, 0x1543ca, 0x1621fb, 0x165063, 0x165066
JACKAL_MAN, JACKAL_WOMAN, VIPERS, HUNTER = 0x1689a7, 0x1689a8, (0x15f949, 0x15f94a, 0x15f94b, 0x15f94c), 0x3a586
RAIDER, RAIDER_BAT, RAIDER_LOOKOUT, EAST_RAIDER, EAST_RAIDER_BAT, EAST_RAIDER_RIFLE = 0xcea97, 0x2f6e3, 0x954d0, 0x602f6e2, 0x602f6e3, 0x607f4e5
HILL_MAN, HILL_RIFLE, RIVER_TRIBE, PITT_RAIDER, OUTCAST, TALON = 0xa0107bd, 0xa00c1df, 0xa00c1da, 0x8003e28, 0x602fab0, 0x603d9c5


def grazing(m, form, count, spread):
    """A herd with its heads down."""
    for n in range(3):
        m.use(GRAZING, 170 * n - 170, (-1) ** n * 120, 70 * n)
    m.pack(form, count, spread)


def few(form, count, spread=420):
    """Some of a kind with nothing else to tell: what one sees between two meetings, mostly from far off."""
    def scene(m):
        m.pack(form, count, spread)
    scene.__name__ = f'few_{form}_{count}'
    return scene


# 1, Sandy Valley: the last of the Mojave. Lively near Vegas, then the caravans' country, then one man with a guitar.

def stripped_truck(m):
    """Two who have a whole lorry to themselves and take it apart by the book: the wheels first."""
    m.thing(LORRY, 0, 0, 74)
    m.thing(TYRES, -330, -210, 20)
    m.thing(CRATES, 330, -190, 12)
    m.thing(ENGINE, 250, 170, 50)
    m.use(REPAIR, 220, 90, -60)
    m.use(AT_BONNET, -370, 60, 90)
    m.use(BED, -260, -420, 30)
    m.use(BED, -130, -450, 10)
    m.who('Salvager', 230, 110, -60)
    m.who('Salvager', -390, 70, 90)


def dud_watchers(m):
    """Three in lawn chairs, at what they think is a safe distance, with a bet on who goes up to the bomb and knocks."""
    m.thing(UMBRELLA, 60, -190, 20)
    m.thing(CRATE, -300, -60, 75)
    m.fire(40, 260, seats=(40, 200), beds=(60, 100, 300))
    for n, u in enumerate((-170, 0, 170)):
        m.use(LAWN_CHAIR, u, -60 + 30 * (n % 2), 180 + 10 * (n - 1))
        m.who('Gambler', u, -170, 180)
    m.use(DRINKING, 290, -90, 200)


def bighorners(m):
    grazing(m, BIGHORNER, 6, 620)
    m.who(CALF, 150, -90, 40)
    m.who(CALF, 230, 30, 200)


def coyotes(m):
    """They have eyes on the calves."""
    m.who(DEN_MOTHER, 0, 0, 180)
    m.pack(COYOTE, 4, 420, link=m.round((-700, 200), (0, 480), (700, 150), (100, -380)))


def lost_caravan(m):
    """One sees the birds first, a good way before. The guard did his best."""
    m.thing(VULTURES, 0, 0, over=2700)
    m.thing(CART, 190, 40, 130)
    m.thing(CRATE, 280, -130, 33)
    m.thing(CRATE, -210, 170, 110)
    m.who(DEAD_PACK, 20, 0, 60, dead=True)
    m.who(DEAD_GUARD, -190, -70, 200, dead=True)
    m.who(DEAD_COYOTE, -330, 60, 20, dead=True)
    m.use(GNAWING, 90, 60, 230)
    m.pack(COYOTE, 3, 260)


def jackals(m):
    """A fire where there is no town, and one of them always looks up the road."""
    m.fire(0, 0, seats=(60, 160, 250), beds=(120, 200, 290))
    m.thing(SANDBAGS, 30, 420, 90)
    m.thing(CAR2, -420, 60, 30)
    for n, form in enumerate((JACKAL_MAN, JACKAL_WOMAN, JACKAL_MAN)):
        m.who(form, (-170, 150, 40)[n], (-120, -60, -190)[n], 20 * n, foe=True)
    m.who(JACKAL_WOMAN, 40, 330, 0, link=m.post(40, 340, 0), foe=True)


def geckos(m):
    """They like the glass at the bottom: it keeps the sun's warmth until midnight."""
    m.pack(GECKO, 7, 520)
    m.who(GOLDEN_GECKO, 60, -40, 90)


def scorpion_country(m):
    m.thing(BONES, 150, 210, 40)
    m.who(DEAD_BRAHMIN2, -120, 160, 300, dead=True)
    m.pack(BARK_SCORPION, 5, 380)
    m.who(GIANT_SCORPION, -260, -420, 180)


def drifter(m):
    """One fire, one man, one guitar. He only knows the one song, and who passes at ten finds him asleep."""
    m.fire(0, 0, seats=(150, 240), beds=(200,))
    m.use(GUITAR, 110, 110, 30)
    m.thing(WOOD_BARREL, -230, 120)
    m.who('Drifter', 120, 120, 30)


def caravan(m, way):
    """Crimson Caravan, on the road to the next town with what the last one did not want."""
    trader = m.who(CARAVAN_TRADER, 0, 0, link=way)
    brahmin = m.who(CARAVAN_BRAHMIN, -150, 0, link=trader)
    m.who(CARAVAN_GUARD, -290, 60, link=brahmin)
    m.who(CARAVAN_GUARD, -290, -60, link=brahmin)


def lone_walker(m, way):
    """He talks to the dog. The dog has heard it all."""
    man = m.who('Walker', 0, 0, link=way)
    m.who('WalkersDog', -120, 60, link=man)


def border_patrol(m, way):
    """The Republic ends somewhere about here. They are not sure where, so they walk until it feels like it."""
    first = m.who('Sergeant', 0, 0, link=way)
    second = m.who('Trooper', -150, 60, link=first)
    m.who('Trooper', -290, -50, link=second)


def dynamiters(m):
    """Convicts who learned one trade in prison and practise it on a car."""
    m.thing(CAR, 0, 380, 15, roll=180)
    m.thing(CRATE, -210, 90, 40)
    m.thing(CRATES, 240, 60, 10)
    m.fire(0, -80, seats=(70, 180, 290), beds=(120, 210, 250))
    m.who(POWDER_GUN, -150, 130, 0, foe=True)
    m.who(POWDER_BAT, 120, 150, 340, foe=True)
    m.who(POWDER_GUN, 40, -250, 0, foe=True)


def treasure(m):
    """The map says here. It says so in four places."""
    m.thing(COAL, -210, -120, 30)
    m.thing(CRATE, 250, 60, 15)
    m.use(SHOVEL, -130, -10, 200)
    m.use(SHOVEL, 90, -90, 150)
    m.fire(40, 260, seats=(90, 270), beds=(50, 310))
    m.who('Digger', -130, 50, 200)
    m.who('Digger', 90, -30, 150)
    m.who('Digger', 210, 170, 230)


def customs(m):
    """Anything to declare? In four years nobody ever had."""
    m.thing(SANDBAGS, -190, 250, 90)
    m.thing(SANDBAGS, 190, 250, 90)
    m.thing(CRATES, 340, -60, 10)
    m.fire(0, -210, seats=(70, 200, 290), beds=(120, 160, 240))
    m.use(SCAN, -60, 130, 0)
    m.use(SMOKING, 150, 60, 340)
    for u, v in ((-60, 110), (150, 50), (-180, -40)):
        m.who('Customs', u, v, 0)


# 2, The Colorado: the Legion's road, and those who would rather not be seen from it.

def legion_patrol(m, way):
    """They let a haulier pass who paid. They look at everybody."""
    leader = m.who('Decanus', 0, 0, link=way)
    for n in range(3):
        m.who('Recruit', -160 - 90 * n, 70 * (-1) ** n, link=leader)
    m.who('Mongrel', 130, 90, link=leader)


def lurk_bank(m):
    """Somebody fished here until lately."""
    m.thing(BOAT, 260, 120, 60)
    m.thing(CRATE, 90, 260, 20)
    m.who(DEAD_MAN, 170, 190, 120, dead=True)
    m.pack(LAKELURK, 5, 430)


def water_carriers(m, way):
    """The river is free. Carrying it up the hill is what they charge for."""
    leader = m.who('WaterCarrier', 0, 0, link=way)
    first = m.who('WaterBrahmin', -150, 30, link=leader)
    m.who('WaterBrahmin', -300, -30, link=first)
    m.who('WaterHand', -420, 40, link=first)


def cliff_herd(m):
    grazing(m, BIGHORNER, 7, 700)


def cazadors(m):
    """What the herd keeps away from."""
    m.thing(VULTURES, 0, 0, over=3300)
    m.who(DEAD_DEER, 0, 60, 40, dead=True)
    m.pack(CAZADOR, 3, 360)


def deserters(m):
    """They buried the uniforms, or said so. The fire is where the road cannot see it, which is why one sees the smoke."""
    m.fire(0, 0, seats=(0, 130, 230), beds=(50, 110, 180))
    m.thing(TARP, -390, -260, 200)
    m.thing(CRATE, 330, -200, 40)
    for n, (u, v) in enumerate(((-150, 90), (160, -80), (20, -190))):
        m.who('Deserter', u, v, 110 * n)


def hunting_party(m):
    """And these are the ones who look for them."""
    way = m.round((-900, 200), (-300, 330), (400, 250), (1000, 60), (300, -260), (-500, -200))
    leader = m.who('Decanus', -700, 160, 90, link=way)
    m.who('Recruit', -820, 60, 90, link=leader)


def mantis_holes(m):
    """Green things in a row of round holes."""
    m.pack(MANTIS, 6, 560)


def vipers(m):
    """A tyre wall, a spit and four of them. The wreck in front is there to make one slow down."""
    m.thing(TYRES, -250, 340, 95)
    m.thing(TYRES, 260, 350, 80)
    m.thing(CAR, 30, 470, 24)
    m.fire(0, -40, seats=(90, 180, 260), beds=(130, 210, 300))
    m.who(VIPERS[0], -150, -160, 30, foe=True)
    m.who(VIPERS[1], 170, -140, 330, foe=True)
    m.who(VIPERS[2], 40, -230, 0, foe=True)
    m.who(VIPERS[3], -120, 250, 0, link=m.post(-120, 250, 0), foe=True)


def refugees(m):
    """A family out of Legion country, as far as one wheel of the cart let them."""
    m.thing(CART, 30, 160, 200, roll=24)
    m.thing(CRATE, 150, 190, 80)
    m.thing(TENT, -60, -330, 180)
    m.use(REPAIR, 70, 90, 330)
    m.fire(280, -20, seats=(210, 280, 330))
    m.use(BED, -180, -330, 0)
    m.use(BED, -60, -330, 0)
    m.use(BED, 60, -330, 0)
    m.who('Father', 70, 70, 330)
    m.who('Mother', 250, -140, 20)
    m.who('Child', 130, -120, 100)


def ferryman(m):
    """There is a bridge now. He has an opinion about bridges."""
    m.thing(BOAT2, 210, -60, 70)
    m.use(LAWN_CHAIR, -60, 60, 180)
    m.use(SMOKING, -180, -40, 200)
    m.use(BED, -230, 130, 40)
    m.who('Ferryman', -70, 150, 180)
    m.who(SALVAGE_DOG, 110, 120, 90)


def search(m):
    """They turn a peddler's bags out on the road. He sells toasters. They have never seen so many gods."""
    m.thing(CRATE, 150, 80, 30)
    m.thing(CRATES, 250, -40, 60)
    m.use(FOLDED, -130, 60, 90)
    m.use(REPAIR, 130, -20, 30)
    m.who('Peddler', -130, 50, 90)
    m.who('Searched', 20, -170, 80)
    m.who('Instructor', -10, 150, 200)
    m.who('Drilled', 130, 10, 30)


def golden_geckos(m):
    m.pack(GOLDEN_GECKO, 6, 430)


def legion_camp(m):
    """Four tents in a line so straight that somebody must have been punished for it."""
    for n in range(3):
        m.thing(LEGION_TENT, -660 + 660 * n, -330, 180)
        m.use(BED, -720 + 660 * n, -330, 0)
        m.use(BED, -600 + 660 * n, -330, 0)
    m.fire(0, 120, seats=(40, 120, 200, 290))
    m.use(FOLDED, 260, 230, 200)
    m.who('Instructor', 260, 220, 200)
    for u, v in ((-170, 60), (150, 30), (-60, 290), (-420, 120)):
        m.who('Camped', u, v, 90)
    m.who(0x11ece6, 380, 60, 300)


def smugglers(m):
    """What is in the crates is nobody's business, and they tell everybody so."""
    for n in range(3):
        m.thing(CRATES, -260 + 140 * n, -160 - 40 * (n % 2), 20 * n)
    m.thing(TARP, 330, -140, 160)
    m.fire(40, 130, seats=(60, 170, 280), beds=(110, 220))
    m.who('Smuggler', -180, 20, 30)
    m.who('Smuggler', 220, 90, 260)
    m.who('Smuggler', -60, 260, 150)


# 3, The High Desert: silos that are still guarded, and the one thing that even those keep an eye on.

def pilgrims(m, way):
    """To see the lights of Vegas. They heard of them from somebody who had heard of them."""
    leader = m.who('Pilgrim', 0, 0, link=way)
    first = m.who('Follower', -130, 50, link=leader)
    m.who('Follower', -260, -30, link=first)
    m.who('Follower', -390, 40, link=first)


def wayside_trade(m):
    """A merchant who found out that everybody has to slow down at the same bend."""
    m.thing(CRATES, -230, -60, 12)
    m.thing(CRATES, -240, -190, 50)
    m.thing(TARP, 160, -260, 160)
    m.use(FOLDED, -90, 120, 0)
    m.fire(330, 40, seats=(150, 210, 270), beds=(120, 170, 230))
    chest = m.hidden(SACK)
    m.who('Trader', -90, 110, 0, wares=chest)
    m.who(MERCENARY_WOMAN, 260, 190, 20)
    m.who(MERCENARY_MAN, -380, 150, 340)
    m.who(0xa4e5d, 100, -60, 250)


def silo_guard(m):
    """Nobody ever told them that it is over. They still walk round an empty hole."""
    m.who(DEAD_ROBOT, 330, 260, 60, dead=True)
    m.who(SENTRY_BOT, 0, 420, link=m.round((0, 500), (620, 300), (700, -300), (0, -560), (-700, -260), (-620, 320)))


def silo_watch(m):
    m.who(PROTECTRON, -200, 60, link=m.round((-520, 200), (0, 420), (520, 160), (0, -260)))
    m.who(PROTECTRON, 230, -60, 200)


def fire_geckos(m):
    """They moved into the next silo, where nothing with a gun lives."""
    m.pack(FIRE_GECKO, 5, 420)


def hermit(m):
    """He came up here for the quiet. The dog came for him."""
    m.thing(TRAILER, 0, -220, 96)
    m.thing(GRILL, 260, 60, 20)
    m.use(LAWN_CHAIR, 120, 90, 180)
    m.use(BED, -300, 40, 60)
    m.use(SMOKING, 200, 150, 10)
    m.thing(DRUM, -330, -60)
    m.who('Hermit', 110, 30, 0)
    m.who(SALVAGE_DOG, -60, 130, 40)


def night_stalkers(m):
    m.thing(BONES, 60, 180, 130)
    m.pack(NIGHT_STALKER, 5, 520)


def first_warning(m):
    """A lorry with its doors off, and nobody took anything."""
    m.thing(TRUCK, 0, 0, 118, roll=14)
    m.thing(CRATE, 290, 130, 50)
    m.who(DEAD_MAN, 250, -60, 130, dead=True)


def second_warning(m):
    """Half a brahmin. Then the birds."""
    m.thing(VULTURES, 0, -900, over=3700)
    m.thing(BONES, -150, 60, 30)
    m.who(DEAD_BRAHMIN, 60, 0, 220, dead=True)


def deathclaw(m):
    """One sees it stand up, and is glad of the road."""
    m.thing(BONES, 180, 150, 20)
    m.thing(BONES, -230, -60, 110)
    m.who(DEATHCLAW, 0, 0, 20)
    m.who(YOUNG_CLAW, -240, -160, 80)
    m.who(YOUNG_CLAW, 230, -190, 320)


def drill(m):
    """A decanus with his arms folded and three recruits who count aloud. Nobody has told them how many."""
    m.use(FOLDED, 0, 190, 180)
    m.thing(LEGION_TENT, -60, -470, 176)
    for n, u in enumerate((-190, 0, 190)):
        m.use(PUSH_UPS, u, -20 - 25 * (n % 2), 0)
        m.who('Drilled', u, -110, 0)
    for u in (-230, -60, 110):
        m.use(BED, u, -470, 0)
    m.use(BED, 330, -200, 90)
    m.who('Instructor', 20, 210, 180)


def stargazers(m):
    """By day they sleep in their chairs. There is no better sky between here and the sea."""
    m.use(LAWN_CHAIR, -90, 0, 20)
    m.use(LAWN_CHAIR, 90, -20, 340)
    m.thing(HAM_RADIO, 230, 30, 200, over=104)
    m.thing(CRATE, 230, 30, 20)
    m.fire(0, 250, seats=(120, 240), beds=(70, 290))
    m.who('Stargazer', -90, 100, 20)
    m.who('Stargazer', 90, 90, 340)


def lost_securitron(m, way):
    """It lost the signal from the Strip a week ago and still carries out the last order: patrol."""
    m.who('LostSecuritron', 0, 0, link=way)


def fire_ants(m):
    m.who(DEAD_RAT, 60, 120, 40, dead=True)
    m.pack(FIRE_ANT, 7, 520, link=m.round((-650, 80), (0, 300), (640, 30), (0, -330)))


def big_game(m):
    """Two with one long rifle and a bet. They have been looking at it for three days, and nobody has said that they are afraid."""
    m.thing(SANDBAG, 0, -170, 0)
    m.use(SCAN, -70, -60, 180)
    m.fire(160, 230, seats=(80, 200), beds=(20, 140))
    m.who(MERCENARY_MAN, -70, -50, 180)
    m.who(MERCENARY_WOMAN, 210, 90, 200)


def collectors(m):
    """They have every sign of Route 66 but one, and it is the one that says 66."""
    for n, u in enumerate((-270, -150, -30)):
        m.thing(CRATES, u, -140, 8 * n)
    m.thing(CART, 190, 60, 300)
    m.use(REPAIR, -60, 20, 190)
    m.use(BED, 230, -210, 30)
    m.use(BED, 340, -170, 50)
    m.who('Collector', -50, 50, 190)
    m.who('Collector', 180, 190, 210)


def squatters(m):
    """It was to be for one night. The child was born here."""
    m.thing(TENT, -40, -280, 178)
    m.thing(DRUM, 300, -170)
    m.fire(70, 110, seats=(50, 160, 270))
    for u in (-160, -40, 80):
        m.use(BED, u, -280, 0)
    m.who('Squatter', -140, 70, 60)
    m.who('SquatterWife', 210, 70, 290)
    m.who('Child', 60, 270, 180)


# 4, The High Plains: cattle country round a hole that one can see from one end to the other.

def herd(m):
    """Nine brahmin and eighteen opinions. The dog has the last word."""
    m.fire(40, 760, seats=(100, 220), beds=(60, 260))
    grazing(m, 'Herd', 9, 900)
    m.who('Drover', -520, 330, 90)
    m.who('Drover', 560, 260, 250)
    m.who(RANCH_DOG, 90, 500, 200)


def wild_dogs(m):
    m.pack(WILD_DOG, 6, 460, link=m.round((-600, 0), (0, 350), (650, 60), (0, -350)))


def dog_hunter(m):
    """Paid by the tail. He counts the herd's strays as well, if nobody looks."""
    m.thing(SMALL_CAR, 0, -90, 80)
    m.thing(HIDE, 170, -50, 20)
    m.who(DEAD_COYOTE, 230, 40, 10, dead=True)
    m.who(HUNTER, 0, 90, 0, link=m.post(10, 110, 0))


def mole_rats(m):
    """The field is theirs, and it is full of holes."""
    m.pack(MOLE_RAT, 6, 520)
    m.who(BIG_MOLE_RAT, 0, 0, 120)


def ants(m):
    """They carry the harvest away, one grain at a time, and nobody has found out where to."""
    way = m.round((-820, -120), (-260, 130), (300, -60), (860, 160), (280, 230), (-320, -210))
    m.pack(ANT, 8, 380, link=way)
    m.who(ANT_SOLDIER, 420, 90, 40)
    m.who(ANT_SOLDIER, -460, -60, 260)


def farmhands(m):
    """Three with rakes in a field that has not grown anything since before their mothers were born. This year it will."""
    m.thing(CART, -40, 230, 70)
    m.fire(-20, -430, seats=(0, 90, 270), beds=(50, 140, 220))
    for n, (u, v) in enumerate(((-280, 60), (20, -150), (310, 90))):
        m.use(RAKING, u, v, 60 * n)
        m.who('Farmhand', u + 30, v + 30, 60 * n)


def glowing_hole(m):
    """At night one sees it from the road: a light that walks about."""
    m.who(GLOWING_ONE, 0, 0, 30)
    m.pack(ROTTEN_GHOUL, 7, 900)


def rustlers(m):
    """Two brahmin with somebody else's brand, and three who were on their way to give them back. So they say."""
    m.fire(-60, 0, seats=(30, 130, 250), beds=(90, 170, 300))
    m.thing(SPIT, -330, -190, 60)
    m.thing(TRUCK, 360, -140, 70)
    m.thing(FIRE_BARREL, -360, 210)
    m.who(RAIDER, -190, -130, 30, foe=True)
    m.who(RAIDER_BAT, 110, 110, 220, foe=True)
    m.who(RAIDER_LOOKOUT, -330, 300, 0, link=m.post(-330, 300, 0), foe=True)
    m.who('Tethered', 250, 170, 90)
    m.who('Tethered', 330, 60, 130)


def eyebot(m, way):
    """It follows the white line and plays to nobody."""
    m.who(EYEBOT, 0, 0, link=way)


def lone_herd(m):
    """A small one, and a drover who sleeps by day as well."""
    m.thing(LOG, -360, 250, 20)
    grazing(m, 'Herd', 5, 430)
    m.use(BED, -330, 150, 60)
    m.who('Drover', -330, 120, 0)


def preacher(m, way):
    """He preaches to everything with ears. The brahmin have large ones."""
    first = m.who('Preacher', 0, 0, link=way)
    second = m.who('Flock', -140, -50, link=first)
    m.who('Flock', -280, 50, link=second)


def auction(m):
    """Everybody bids. Nobody has any money. It has been going on since the morning before last."""
    m.thing(CRATE, 0, -60, 90)
    m.thing(FIRE_BARREL, -330, 90)
    m.who('ForSale', -150, -150, 20)
    m.who('ForSale', 190, -190, 340)
    m.who('Auctioneer', 10, 40, 0)
    for n, u in enumerate((-230, -80, 90, 240)):
        m.who('Bidder', u, 230 + 50 * (n % 2), 180)


def well(m):
    """Two hundred feet down and dry. One more, they said, a hundred feet ago."""
    m.thing(COAL, -230, -60, 60)
    m.thing(WOOD_BARREL, 210, -110)
    m.use(SHOVEL, -110, 30, 250)
    m.use(SHOVEL, 90, -40, 120)
    m.fire(60, 290, seats=(80, 250), beds=(30, 130))
    m.who('WellDigger', -100, 90, 250)
    m.who('WellDigger', 90, 30, 120)


# 5, The Ozarks: woods on both sides. Most of what happens here happens behind the trees.

def roadside_repair(m):
    """He is under it. His friend has been telling him since yesterday what the noise was like."""
    m.thing(LORRY, 0, 0, 92)
    m.use(UNDER_TRUCK, 180, 175, 180)
    m.use(LAWN_CHAIR, -130, 290, 170)
    m.thing(TYRE_STACK, 360, 150)
    m.thing(CRATE, 30, 220, 30)
    m.use(BED, -150, -230, 80)
    m.use(BED, 40, -240, 95)
    m.who('Mechanic', 180, 200, 180)
    m.who('Driver', -110, 320, 170)


def trappers(m):
    """Yao guai, they say. What turns there is gecko."""
    m.thing(GECKO_SPIT, -250, 50, 40)
    m.thing(HIDE, 150, -40, 30)
    m.fire(0, 30, seats=(60, 190, 290), beds=(110, 240))
    m.thing(TARP, 330, -240, 150)
    m.who('Trapper', -160, 130, 200)
    m.who('Trapper', 130, -110, 320)
    m.who(MONGREL_DOG, 40, 220, 30)


def burnt_wood(m):
    """Nothing grows back under the flash. Something stands there all the same."""
    m.use(AT_CORPSE, 60, 40, 30)
    m.who(DEAD_MAN, 60, 90, 10, dead=True)
    m.pack(EAST_GHOUL, 8, 760)


def yao_guai(m):
    """A mother and two cubs, well away from the road. The cubs are not the problem."""
    m.who(DEAD_RAT, 90, 120, 20, dead=True)
    m.who(YAO_GUAI, 0, 0, 30)
    m.who(CUB, -160, 90, 70)
    m.who(CUB, -60, 190, 300)


def flies(m):
    """One hears them before one smells it."""
    m.thing(CART, 220, 60, 250, roll=80)
    m.who(DEAD_BRAHMIN, 0, 0, 70, dead=True)
    m.pack(BLOATFLY, 5, 230)


def turnpike_gang(m):
    """It is a turnpike, so somebody has to take the money."""
    m.thing(SANDBAGS, -200, 380, 92)
    m.thing(SANDBAGS, 210, 390, 86)
    m.thing(FIRE_BARREL, 0, 330)
    m.thing(CAR, 420, 90, 110)
    m.fire(0, -130, seats=(80, 200, 300), beds=(120, 180, 240))
    m.who(EAST_RAIDER, -140, 300, 0, link=m.post(-150, 300, 0), foe=True)
    m.who(EAST_RAIDER_BAT, 150, 280, 20, foe=True)
    m.who(EAST_RAIDER, 120, -240, 340, foe=True)
    m.who(EAST_RAIDER_RIFLE, -260, -40, 30, foe=True)


def still(m):
    """Third generation at the same still. It has been on the wrong side of every law there ever was."""
    m.thing(STILL, 0, -90, 180)
    m.thing(WOOD_BARREL, -150, -110)
    m.thing(WOOD_BARREL, -215, -80)
    m.thing(TARP, 330, -190, 170)
    m.use(BIG_DANCE, 60, 130, 20)
    m.use(DANCING, -110, 110, 320)
    m.fire(330, 200, seats=(150, 270))
    m.who(HILL_MAN, 60, 110, 20)
    m.who(HILL_MAN, -110, 90, 320)
    m.who(HILL_RIFLE, 250, -20, 10)


def movers(m, way):
    """Everything they own walks behind them. East, because that is where everybody else comes from."""
    leader = m.who('Mover', 0, 0, link=way)
    cow = m.who('PackBrahmin', -160, 20, link=leader)
    m.who('MoverHand', -320, -50, link=cow)


def mongrels(m):
    m.pack(MONGREL_DOG, 5, 480, link=m.round((-500, 60), (60, 330), (540, -40), (0, -330)))


def worshippers(m):
    """They came to thank the hole. It has answered twice, they say, and both times it said no."""
    m.thing(FIRE_BARREL, -360, -60)
    m.thing(FIRE_BARREL, 360, -60)
    m.fire(0, 320, seats=(80, 190, 280), beds=(40, 140, 240))
    for n, u in enumerate((-220, 0, 220)):
        m.use(WORSHIP, u, -40 - 50 * (n % 2), 180)
        m.who('Worshipper', u, 50, 180)


def woodcutters(m):
    """Good dry wood, and only some of it ticks."""
    for n in range(3):
        m.thing(LOG, -230 + 45 * n, -60, 84 + 7 * n)
    m.thing(CART, 220, 40, 120)
    m.use(REPAIR, -60, 60, 250)
    m.use(SMOKING, 130, 170, 10)
    m.use(BED, 0, -260, 80)
    m.use(BED, 130, -280, 100)
    m.who('Woodcutter', -50, 90, 250)
    m.who('Woodcutter', 140, 190, 10)


def picnic(m):
    """Every Sunday, at the same place, since her grandmother's grandmother. It is always Sunday."""
    m.thing(UMBRELLA, 0, -40, 30)
    m.thing(SMALL_CAR, -330, -130, 60)
    m.thing(GRILL, 220, -70, 10)
    for turn, u, v in ((180, 0, 110), (90, -140, 0), (270, 130, 10)):
        m.use(SIT, u, v, turn)
    m.who('Picnicker', -130, 20, 90)
    m.who('Picnicker', 200, 20, 190)
    m.who('PicnicChild', 20, 170, 180)
    m.who('PicnicChild', -60, 260, 90)


def log_haulers(m):
    """Three trunks, one lorry and no engine. The engine is next week's job."""
    m.thing(TRUCK, 0, -60, 86)
    m.thing(ENGINE, 350, 90, 40)
    m.use(AT_BONNET, 380, -60, 270)
    m.use(SMOKING, -150, 160, 20)
    m.fire(-60, 310, seats=(60, 180, 290), beds=(110, 250))
    m.who('Woodcutter', 400, -40, 270)
    m.who('Woodcutter', -150, 180, 20)
    m.who('Woodcutter', 60, 190, 340)


# 6, The Great Rivers: everybody works against the water, or lives from what it leaves.

def high_ground(m):
    """Two farms that are lakes now, and the one hill between them."""
    m.thing(TENT, -250, -260, 175)
    m.thing(TENT, 430, -230, 190)
    m.fire(60, 90, seats=(20, 110, 200, 290))
    for u in (-370, -250, -130):
        m.use(BED, u, -260, 0)
    for u in (370, 490):
        m.use(BED, u, -230, 0)
    m.thing(CRATE, 230, 210, 30)
    for n, (u, v) in enumerate(((-80, 190), (200, 20), (-260, 20))):
        m.who('Flooded', u, v, 80 * n)
    m.who('FloodedChild', 60, 260, 240)
    m.who('FloodedChild', 150, 280, 320)


def levee(m):
    """It has held for two hundred years. They would like to know who to thank, and who is next."""
    for n in range(5):
        m.thing(SANDBAGS, -620 + 310 * n, -160, 90)
    m.thing(COAL, 700, 60, 30)
    m.fire(-60, 420, seats=(100, 180, 260), beds=(40, 80, 130, 230, 290))
    for n, u in enumerate((-460, -150, 170, 470)):
        m.use(SHOVEL, u, -40 + 30 * (n % 2), 180)
        m.who('LeveeHand', u, 50, 180)
    m.use(FOLDED, 20, 190, 180)
    m.who('Foreman', 30, 200, 180)


def mirelurks(m):
    """The bank moves."""
    m.who(DEAD_LURK, 210, 150, 40, dead=True)
    m.pack(MIRELURK, 6, 520)


def lurk_king(m):
    """Further along, on its own, and nobody else on this bank is so well fed."""
    m.thing(BONES, 120, 60, 80)
    m.who(LURK_KING, 0, 0, 0)


def river_ghouls(m):
    """They were fishing when the bombs fell. They still are."""
    m.thing(BOAT2, -330, -160, 20)
    m.thing(BOAT, 350, -210, 130)
    m.thing(DRUM, 250, -60)
    m.fire(0, 210, seats=(60, 180, 300), beds=(30, 90, 270))
    for n, u in enumerate((-120, 20, 160)):
        m.use(LAWN_CHAIR, u, -130 - 20 * (n % 2), 180)
        m.who('Fisher', u, -40, 180)


def coffle(m, way):
    """A slaver in front, a slaver behind, and three who keep their eyes on the road."""
    leader = m.who('SlaverLead', 0, 0, link=way)
    before = leader
    for n in range(3):
        before = m.who('Chained', -130 * (n + 1), 20 * (-1) ** n, link=before)
    m.who('SlaverRear', -540, 0, link=before)


def rat_wreck(m):
    """A coach that never arrived. It is still full."""
    m.thing(BUS, 0, 0, 24)
    m.thing(BONES, 250, 130, 60)
    m.pack(GIANT_RAT, 7, 330)


def roaches(m):
    m.thing(CAR2, 0, 0, 70)
    m.pack(ROACH, 7, 260)


def river_tribe(m):
    """They came up the river with the punga and do not like to share a bank."""
    m.thing(BOAT, -270, 60, 100)
    m.fire(40, 0, seats=(70, 170, 260), beds=(120, 220, 320))
    m.thing(GECKO_SPIT, 260, -130, 70)
    m.who(RIVER_TRIBE, -120, 140, 10, foe=True)
    m.who(RIVER_TRIBE, 180, -90, 300, foe=True)
    m.who(RIVER_TRIBE, 60, 320, 0, link=m.post(60, 320, 0), foe=True)


def lurk_hunters(m):
    """One is the cook, one is the bait. They draw straws every morning, and the cook cuts the straws."""
    m.thing(GRILL, -230, -40, 100)
    m.fire(0, 60, seats=(60, 180, 290), beds=(100, 240))
    m.thing(DRUM, 330, 120)
    m.who(DEAD_LURK, 210, -60, 30, dead=True)
    m.who('LurkHunter', -160, 130, 20)
    m.who('LurkHunter', 150, 90, 220)


def mail(m, way):
    """Three weeks late with somebody's birthday."""
    m.who('Mail', 0, 0, link=way)


def wet_dogs(m):
    m.pack(MONGREL_DOG, 4, 380)


def ferry_queue(m):
    """The ferry sank. They still have their tickets, and nobody wants to lose the place in the line."""
    for n in range(4):
        m.thing(CRATE, -300 + 200 * n, -110, 15 * n)
    m.thing(TENT, 20, -420, 180)
    m.fire(40, 250, seats=(70, 180, 290))
    for u in (-100, 20, 140):
        m.use(BED, u, -420, 0)
    for n in range(4):
        m.who('Passenger', -290 + 190 * n, 20 + 30 * (n % 2), 80)


def river_doctor(m):
    """River fever, she says to everybody, and everybody is glad that it has a name."""
    m.thing(TENT, 0, -240, 180)
    for u in (-130, 0, 130):
        m.use(BED, u, -240, 0)
    m.thing(CRATE, 290, 30, 60)
    m.use(SIT, -160, 110, 20)
    m.use(SIT, 30, 150, 350)
    m.who('Patient', -160, 170, 20)
    m.who('Patient', 40, 210, 350)
    m.who('Healer', 210, 120, 250)


# 7, Coal Country: everything that comes out of the ground, and those who have to go down after it.

def coal_pickers(m):
    """What falls off other people's wagons. Good years are the ones with bad roads."""
    m.thing(CART, 60, 110, 20)
    m.thing(COAL, -190, -120, 70)
    m.use(REPAIR, -110, -10, 200)
    m.use(SHOVEL, -230, 60, 160)
    m.use(BED, 210, -210, 40)
    m.use(BED, 300, -150, 60)
    m.who('Hauler', -100, 20, 200)
    m.who('Hauler', -240, 90, 160)


def charcoal(m):
    """Two heaps that must neither burn nor go out. They have not slept at the same time for a year."""
    for u in (-240, 240):
        m.thing(COAL, u, -150, 40 + u)
        m.thing(SMOKE, u, -150, over=90)
    m.use(SHOVEL_LEFT, -140, 20, 200)
    m.use(IDLE, 180, 40, 160)
    m.fire(0, 250, seats=(90, 270), beds=(40, 320))
    m.who('Burner', -130, 40, 200)
    m.who('Burner', 180, 60, 160)


def trog_hole(m):
    """The ground fell in. What lived under it came up to look."""
    m.who(DEAD_MAN, 120, 200, 30, dead=True)
    m.pack(TROG, 6, 480)


def trog_brute(m):
    m.thing(BONES, -130, 90, 200)
    m.who(BIG_TROG, 0, 0, 0)
    m.who(TROG, 260, -90, 70)


def press_gang(m):
    """The Pitt needs coal, and it does not ask for volunteers."""
    m.thing(COAL, -300, -130, 0)
    m.thing(COAL, 30, -190, 100)
    m.thing(TRUCK, 380, -60, 84)
    m.fire(190, 290, seats=(110, 210), beds=(40, 90, 150, 200, 260))
    for n, (u, v, tool) in enumerate(((-210, -10, SHOVEL_LEFT), (40, -50, SHOVEL_RIGHT), (-420, 10, SHOVEL_LEFT))):
        m.use(tool, u, v, 180)
        m.who('CoalSlave', u, v + 60, 180)
    m.who(PITT_RAIDER, 200, 120, 200)
    m.who(PITT_RAIDER, -320, 260, 160, link=m.round((-420, 250), (-100, 260), (-120, 190)))


def runaways(m):
    """Somebody is under that lorry. They would like one to drive on."""
    m.thing(LORRY, 0, 110, 86)
    m.use(COWERING, -90, -90, 190)
    m.use(COWERING, 80, -110, 170)
    m.who('Runaway', -90, -110, 190)
    m.who('Runaway', 80, -130, 170)


def lost_shift(m):
    """The last shift never clocked out."""
    m.thing(DRUM, 190, 60)
    m.pack(EAST_GHOUL, 7, 620, link=m.round((-520, 90), (0, 260), (560, 40), (40, -300)))


def big_mole_rats(m):
    m.who(DEAD_RAT, 40, 150, 20, dead=True)
    m.pack(BIG_MOLE_RAT, 4, 380)


def outcasts(m):
    """Four walls of a pump house and something behind it that hums. They were here first, they say, and point."""
    m.thing(CRATE, -230, 60, 20)
    m.thing(CRATE, -250, -130, 70)
    m.thing(SANDBAGS, 40, 290, 90)
    m.use(REPAIR, 130, -120, 200)
    m.use(SCAN, 250, 180, 20)
    m.fire(-20, -260, seats=(50, 180, 300), beds=(110, 250))
    m.who(OUTCAST, 130, -60, 200)
    m.who(OUTCAST, -120, 170, 340)
    m.who(OUTCAST, 250, 170, 20, link=m.round((420, 210), (30, 400), (-420, 190), (0, 120)))


def lookout(m):
    """One big one on a spoil heap, far off, with a big gun. It looks east: from there the others will come."""
    m.thing(DRUM, 130, -60)
    m.who(GUNNER, 0, 0, 180)
    m.who(CENTAUR, -230, -90, 90)
    m.who(CENTAUR, 210, 120, 300)


def next_shift(m, way):
    """They walk to a mine that closed before they were born. The pay is the same."""
    before = m.who('ShiftBoss', 0, 0, link=way)
    for n in range(3):
        before = m.who('Miner', -140 * (n + 1), 50 * (-1) ** n, link=before)


def dump_dogs(m):
    m.thing(TYRES, 120, 60, 30)
    m.pack(WILD_DOG, 5, 420)


def funeral(m):
    """He was the only one who knew where the key of the pump house is."""
    for n in range(4):
        m.thing(GRAVE, -330 + 210 * n, -160, 4 * n - 6)
    m.thing(COAL, 300, -40, 20, scale=.6)
    for n, u in enumerate((-180, -40, 110)):
        m.use(MOURNING, u, 20 + 40 * (n % 2), 180)
        m.who('Mourner', u, 90, 180)


def slag_pickers(m):
    """One bucket of coal to a mountain. They know the mountain by name."""
    m.thing(COAL, -200, -110, 10)
    m.thing(COAL, 70, -170, 130)
    m.thing(CART, 260, 60, 30)
    m.use(REPAIR, -110, 0, 210)
    m.use(SHOVEL_RIGHT, 60, -30, 180)
    m.fire(-40, 280, seats=(80, 200), beds=(40, 130, 280))
    for u, v in ((-100, 40), (70, 30), (230, 180)):
        m.who('SlagPicker', u, v, 180)


# 8, Capital Fringe: the war that nobody called off. It gets louder mile by mile.

def bus_stop(m):
    """They wait for the 7:40. It is late."""
    m.thing(SHELTER, 0, 0, 0)
    m.use(BUS_BENCH, 40, 10, 0)
    m.use(LAWN_CHAIR, 260, 40, 350)
    m.thing(CRATE, -250, 40, 90)
    m.who('Commuter', 20, 130, 0)
    m.who('Commuter', 260, 130, 350)


def scavenger(m):
    """One who knows what a thing is worth, and a dog that knows who means it."""
    m.thing(CAR, 0, 0, 62)
    m.thing(CAR2, -380, -170, 130)
    m.thing(TYRE_STACK, 300, -90)
    m.use(REPAIR, 190, 120, 230)
    m.use(BED, -130, -270, 40)
    m.who('Scavenger', 200, 140, 230)
    m.who(SALVAGE_DOG, 60, 230, 10)


def sleeping_raiders(m):
    """All but one of them are asleep, and that one drinks. Quietly now."""
    m.thing(TARP, -310, -170, 200)
    m.fire(0, 0, seats=(0, 90), beds=(60, 130, 200, 290))
    m.use(DRINKING, 150, 160, 30)
    m.who(EAST_RAIDER_BAT, 150, 150, 30, foe=True)
    m.who(EAST_RAIDER, -200, -60, 60, foe=True)
    m.who(EAST_RAIDER, 60, -220, 90, foe=True)


def behemoth(m):
    """Behind the crater. One takes it for a hill until it gets up."""
    m.thing(CAR, 330, -60, 140, roll=90)
    m.thing(BONES, -190, 120, 70)
    m.thing(BONES, 140, 210, 220)
    m.who(BEHEMOTH, 0, 0, 10)


def mutant_camp(m):
    """Meat in bags, a fire too big for its purpose, and a pet."""
    m.fire(0, 0, seats=(90, 200))
    m.thing(GORE_BAG, -220, -60)
    m.thing(GORE_BAG, -290, 20, 70)
    m.thing(GORE, -160, -130, 30)
    m.thing(CAR2, 260, -260, 30)
    m.who(DEAD_MAN, 220, 160, 50, dead=True)
    m.who(MUTANT, -160, 150, 20)
    m.who(MUTANT_BRUTE, 180, -120, 300)
    m.who(MUTANT, 330, 110, 60)
    m.who(CENTAUR, -60, -260, 180)


def talon_squad(m):
    """They were paid to clear the camp. Nobody has told them about the pet."""
    m.thing(SANDBAGS, 0, -130, 90)
    m.thing(CRATE, 190, 90, 20)
    m.who(DEAD_MUTANT, -330, -230, 70, dead=True)
    m.who(TALON, -130, 20, 180, link=m.round((-420, -260), (0, -420), (420, -260), (0, 60)))
    m.who(TALON, 120, 20, 180)
    m.who(TALON, 10, 120, 170)


def crater_ghouls(m):
    m.use(AT_CORPSE, -60, 30, 90)
    m.who(DEAD_MAN, -60, 80, 200, dead=True)
    m.pack(EAST_GHOUL, 7, 600)


def scorpions(m):
    m.pack(SCORPION, 4, 480)


def knights(m, way):
    """Steel on the road, in step. They nod to lorries and to nothing else."""
    leader = m.who('Knight', 0, 0, link=way)
    first = m.who('KnightRear', -160, 60, link=leader)
    m.who('KnightRear', -310, -60, link=first)


def evacuees(m, way):
    """Out of the city, and not one of them looks back. Everybody else on this road is going the other way."""
    before = m.who('Evacuee', 0, 0, link=way)
    for n in range(3):
        before = m.who('EvacueeBehind', -130 * (n + 1), 45 * (-1) ** n, link=before)


def sweeper(m):
    """The rest stop is gone. The contract is not."""
    m.thing(DRUM, 260, -90)
    m.use(BUS_BENCH, -240, -60, 90)
    m.who('Sweeper', 0, 200, link=m.round((-330, 170), (0, 260), (330, 150), (0, 60)))


def beggar(m):
    """Water, he says, and holds out a cup. It is a very good cup."""
    m.use(SIT, 0, 0, 0)
    m.use(BED, -130, -120, 70)
    m.thing(FIRE_BARREL, 130, -30)
    m.who('Beggar', 0, 90, 0)


def city_dogs(m):
    m.who(DEAD_MAN, 20, 60, 80, dead=True)
    m.pack(VICIOUS_DOG, 5, 330)


def bus_ghouls(m):
    """The 7:40."""
    m.thing(BUS, 0, 0, 84)
    m.pack(ROTTEN_GHOUL, 6, 420)


def militia(m):
    """Four of them hold this hill. They were five, and eight before that, and they do not talk about it."""
    m.thing(SANDBAGS, -230, 190, 80)
    m.thing(SANDBAGS, 90, 230, 92)
    m.thing(SANDBAGS, 360, 130, 110)
    m.thing(CRATE, 250, -90, 40)
    m.use(SCAN, -60, 90, 0)
    m.fire(-20, -210, seats=(50, 160, 280), beds=(90, 130, 200, 240))
    for n, (u, v) in enumerate(((-60, 70), (200, 90), (-240, 60), (60, -60))):
        m.who('Militia', u, v, 30 * n)


def water_queue(m):
    """One cup a head. The man with the gun counts the heads."""
    for u in (-110, -40, 30):
        m.thing(WOOD_BARREL, u, -150)
    m.use(FOLDED, 130, -120, 20)
    m.who('WaterGuard', 130, -110, 20)
    for n in range(4):
        m.who('Thirsty', -60 + 40 * (n % 2), 10 + 120 * n, 180)


WILD = dict(room=3, even=44, roam=1300, clear=150)      # animals: rougher ground will do, and the land stays as it is
FAR = dict(room=3, even=40, roam=1500, clear=260, shift=16000, far=2900)            # well away from every road

STRETCHES = {
    1: (Stop('Truck', Beside(.90, 900), stripped_truck),
        Stop('Dud', Crater('dud', 0, 1050), dud_watchers, room=3),
        Stop('Horn', Beside(.47, 3300), bighorners, **WILD),
        Stop('Coyotes', Beside(.37, 2900), coyotes, **WILD),
        Stop('Lost', Beside(.26, 900), lost_caravan),
        Stop('Jackals', Beside(-.22, 1000), jackals),
        Stop('Geckos', Crater('hit', 0, 900), geckos, **WILD),
        Walk('Caravan', -.42, -.62, caravan),
        Stop('Scorpions', Beside(-.66, 4300), scorpion_country, **FAR),
        Stop('Drifter', Beside(-.88, 850), drifter, room=3),
        Walk('Republic', .74, .46, border_patrol, low=True),
        Stop('Blasters', Beside(.78, 1700), dynamiters),
        Walk('Walker', -.62, -.86, lone_walker, low=True),
        Stop('Treasure', Beside(.15, 2200), treasure),
        Stop('Customs', Beside(.86, 750, low=True), customs),
        Stop('Herd2', Beside(-.50, 2600, low=True), few(BIGHORNER, 5), **WILD),
        Stop('Pups', Beside(.68, 3400), few(COYOTE, 3), **WILD),
        Stop('Geckos2', Beside(-.76, 3000), few(GECKO, 5), **WILD),
        Stop('Geckos3', Beside(.28, 2800, low=True), few(GECKO, 4), **WILD)),
    2: (Walk('Patrol', .88, .62, legion_patrol),
        Stop('Mantis', Crater('stick', 1, 500), mantis_holes, **WILD),
        Stop('Horn', Beside(.44, 3600), cliff_herd, **WILD),
        Stop('Cazadors', Beside(.33, 4200), cazadors, **FAR),
        Stop('Lurks', Bank(2300, 2600), lurk_bank, **WILD),
        Walk('Water', .12, -.04, water_carriers, low=True),
        Stop('Vipers', Beside(-.30, 1000), vipers),
        Stop('Hunters', Beside(-.42, 1500), hunting_party, **WILD),
        Stop('Deserters', Crater('hit', 0, -2700), deserters, room=3),
        Stop('Family', Beside(-.87, 850), refugees),
        Stop('Ferry', Bank(-2500, 3000), ferryman, room=3),
        Stop('Search', Beside(.60, 750, low=True), search, room=3),
        Stop('Gold', Beside(-.62, 2800, low=True), golden_geckos, **WILD),
        Stop('Camp', Beside(.30, 1500, low=True), legion_camp, room=5),
        Stop('Smugglers', Beside(-.20, 1500), smugglers),
        Stop('Herd2', Beside(-.70, 3200), few(BIGHORNER, 6), **WILD),
        Stop('Mantis2', Beside(.73, 2700), few(MANTIS, 4), **WILD),
        Stop('Gold2', Beside(-.34, 2800, low=True), few(GOLDEN_GECKO, 4), **WILD),
        Stop('Herd3', Beside(.80, 2600, low=True), few(BIGHORNER, 4), **WILD)),
    3: (Walk('Pilgrims', .90, .66, pilgrims),
        Stop('Trade', Beside(.57, 900), wayside_trade),
        Stop('SiloB', Crater('silo', 1, 1700), silo_watch, **WILD),
        Stop('SiloA', Crater('silo', 0, 2250), silo_guard, **WILD),
        Stop('SiloC', Crater('silo', 2, 1900), fire_geckos, **WILD),
        Stop('Hermit', Beside(-.14, 3900), hermit, room=4),
        Stop('Stalkers', Beside(-.30, 2600), night_stalkers, **WILD),
        Stop('Warning', Beside(-.43, 850), first_warning),
        Stop('Birds', Beside(-.52, 1300), second_warning, **WILD),
        Stop('Claw', Beside(-.60, 5200), deathclaw, **FAR),
        Stop('Drill', Beside(-.86, 1100), drill),
        Stop('BigGame', Beside(-.56, 1000), big_game, room=3),
        Stop('Stars', Beside(.20, 1100, low=True), stargazers, room=3),
        Walk('Securitron', .80, .48, lost_securitron, low=True),
        Stop('FireAnts', Beside(-.45, 2900, low=True), fire_ants, **WILD),
        Stop('Signs', Beside(.70, 850), collectors, room=3),
        Stop('Squat', Beside(-.24, 900, low=True), squatters),
        Stop('Stalkers2', Beside(.42, 3600, low=True), few(NIGHT_STALKER, 4), **WILD),
        Stop('Ants2', Beside(-.74, 2800), few(FIRE_ANT, 5), **WILD),
        Stop('Coyotes', Beside(.13, 2800), few(COYOTE, 5), **WILD),
        Stop('Barks', Beside(.58, 2700, low=True), few(BARK_SCORPION, 5), **WILD),
        Stop('FireG2', Beside(-.80, 2600, low=True), few(FIRE_GECKO, 4), **WILD),
        Stop('Mantis', Beside(.84, 2600), few(MANTIS, 5), **WILD)),
    4: (Stop('Herd', Beside(.80, 2300), herd, room=5, even=26, roam=1700, clear=240),
        Stop('Dogs', Beside(.66, 2900), wild_dogs, **WILD),
        Stop('Hunter', Beside(.61, 1050), dog_hunter, room=3),
        Stop('Rats', Beside(.42, 1500), mole_rats, **WILD),
        Stop('Ants', Beside(.20, 1700), ants, **WILD),
        Stop('Field', Beside(-.16, 1100, low=True), farmhands),
        Stop('Glow', Crater('great', 0, 1300), glowing_hole, **FAR),
        Walk('Eyebot', -.47, -.72, eyebot),
        Stop('Rustlers', Beside(-.60, 1700), rustlers),
        Stop('LoneHerd', Beside(-.87, 1500), lone_herd, room=4, even=26, roam=1200, clear=240),
        Walk('Preacher', -.34, -.58, preacher, low=True),
        Stop('Auction', Beside(.34, 900, low=True), auction),
        Stop('Well', Beside(.52, 2400), well),
        Stop('Herd3', Beside(-.76, 2600, low=True), few('Herd', 6, 620), **WILD),
        Stop('Rats2', Beside(-.43, 2800), few(MOLE_RAT, 5), **WILD),
        Stop('Ants2', Beside(.72, 2800, low=True), few(ANT, 6), **WILD),
        Stop('Dogs2', Beside(-.72, 3200), few(WILD_DOG, 4), **WILD)),
    5: (Stop('Repair', Beside(.88, 800), roadside_repair),
        Stop('Trappers', Beside(.68, 1300), trappers),
        Stop('Yao', Beside(.55, 4600), yao_guai, **FAR),
        Stop('Burnt', Crater('air', 0, 1500), burnt_wood, **WILD),
        Stop('Flies', Beside(.21, 900), flies, **WILD),
        Walk('Movers', .02, -.22, movers, low=True),
        Stop('Turnpike', Beside(-.42, 950), turnpike_gang),
        Stop('Mongrels', Beside(-.58, 2000), mongrels, **WILD),
        Stop('Still', Beside(-.78, 3000), still),
        Stop('Glow', Crater('hit', 0, 2700), worshippers, room=3),
        Stop('Wood', Beside(.44, 1000, low=True), woodcutters, room=3),
        Stop('Mantis', Beside(.72, 2700, low=True), mantis_holes, **WILD),
        Stop('Picnic', Beside(.30, 1000, low=True), picnic),
        Stop('Haulers', Beside(-.66, 900), log_haulers),
        Stop('Mongrels2', Beside(-.44, 2700, low=True), few(MONGREL_DOG, 4), **WILD),
        Stop('Flies3', Beside(-.62, 2600, low=True), few(BLOATFLY, 4), **WILD),
        Stop('Flies2', Beside(.78, 2600), few(BLOATFLY, 5), **WILD),
        Stop('Burnt2', Beside(-.88, 2700, low=True), few(EAST_GHOUL, 6, 600), **WILD),
        Stop('Mantis2', Beside(-.22, 2600), few(MANTIS, 5), **WILD)),
    6: (Stop('Hill', Beside(.89, 1300), high_ground),
        Stop('Levee', Beside(.62, 1000), levee, room=5),
        Stop('Rats', Beside(.42, 850), rat_wreck),
        Stop('Lurks', Bank(2300, 2500), mirelurks, **WILD),
        Stop('King', Bank(-2400, 4300), lurk_king, **WILD),
        Stop('Tribe', Beside(-.17, 1900), river_tribe),
        Stop('Ghouls', Crater('pond', 0, 3050), river_ghouls, room=3),
        Stop('Roaches', Beside(-.56, 800), roaches, **WILD),
        Walk('Coffle', -.64, -.90, coffle),
        Stop('LurkHunt', Beside(.27, 900, low=True), lurk_hunters, room=3),
        Walk('Mail', -.20, -.46, mail, low=True),
        Stop('Dogs', Beside(-.74, 2600, low=True), wet_dogs, **WILD),
        Stop('Queue', Beside(.33, 900), ferry_queue),
        Stop('Doctor', Beside(-.55, 900, low=True), river_doctor),
        Stop('Roach2', Beside(.74, 2400), few(ROACH, 6), **WILD),
        Stop('Roach3', Beside(-.36, 2500, low=True), few(ROACH, 5), **WILD),
        Stop('Rats2', Beside(.56, 2500, low=True), few(GIANT_RAT, 7), **WILD),
        Stop('Lurk2', Crater('pond', 1, 1700), few(MIRELURK, 3), **WILD),
        Stop('Dogs2', Beside(-.80, 2800), few(MONGREL_DOG, 4), **WILD)),
    7: (Stop('Pickers', Beside(.88, 750), coal_pickers, room=3),
        Stop('Charcoal', Beside(.70, 1900), charcoal),
        Stop('Brute', Crater('sink', 1, 300), trog_brute, **WILD),
        Stop('Trogs', Crater('sink', 0, 700), trog_hole, **WILD),
        Stop('Press', Beside(.14, 1000), press_gang),
        Stop('Runaways', Beside(-.09, 800), runaways, room=3),
        Stop('Rats', Beside(-.33, 1800), big_mole_rats, **WILD),
        Stop('Shift', Beside(-.47, 2300), lost_shift, **WILD),
        Stop('Outcasts', Beside(-.69, 1300), outcasts),
        Stop('Lookout', Beside(-.84, 5200), lookout, **FAR),
        Walk('Shift2', .30, .06, next_shift, low=True),
        Stop('Dump', Beside(.62, 2700, low=True), dump_dogs, **WILD),
        Stop('Funeral', Beside(-.24, 1100, low=True), funeral),
        Stop('Slag', Beside(.56, 1000), slag_pickers),
        Stop('Roaches', Beside(.18, 2600, low=True), few(ROACH, 5), **WILD),
        Stop('Trogs2', Beside(-.60, 2800, low=True), few(TROG, 5), **WILD),
        Stop('Dogs2', Beside(-.56, 2600), few(WILD_DOG, 5), **WILD),
        Stop('Rats2', Beside(.80, 2600), few(BIG_MOLE_RAT, 4), **WILD),
        Stop('Ghouls2', Beside(-.84, 2600, low=True), few(EAST_GHOUL, 6, 600), **WILD)),
    8: (Stop('Bus', Beside(.91, 620), bus_stop, room=2),
        Stop('Scavenger', Beside(.76, 900), scavenger),
        Stop('Sleepers', Beside(.60, 1500), sleeping_raiders),
        Stop('Behemoth', Crater('great', 0, -5400), behemoth, **FAR),
        Stop('Scorpions', Beside(.20, 2100), scorpions, **WILD),
        Stop('Mutants', Beside(-.30, 2400), mutant_camp),
        Stop('Talon', Beside(-.325, 2000), talon_squad, **WILD),
        Stop('Crater', Crater('hit', 2, 1100), crater_ghouls, **WILD),
        Walk('Knights', -.74, -.92, knights),
        Walk('Evacuees', .46, .18, evacuees, low=True),
        Stop('Sweeper', Beside(-.16, 800, low=True), sweeper, room=3),
        Stop('Beggar', Beside(-.66, 620), beggar, room=2),
        Stop('CityDogs', Beside(-.52, 2600, low=True), city_dogs, **WILD),
        Stop('LateBus', Beside(.84, 2500, low=True), bus_ghouls),
        Stop('Militia', Beside(.34, 900), militia),
        Stop('Water', Beside(.62, 850, low=True), water_queue, room=3),
        Stop('Centaurs', Beside(-.46, 3000), few(CENTAUR, 3), **WILD),
        Stop('Scorps2', Beside(-.74, 2700, low=True), few(SCORPION, 4), **WILD),
        Stop('CityDogs2', Beside(.48, 2700), few(VICIOUS_DOG, 5), **WILD),
        Stop('Ghouls2', Beside(-.18, 2400), few(ROTTEN_GHOUL, 5), **WILD),
        Stop('Mutants2', Beside(-.84, 3400), few(MUTANT, 3, 300), **WILD)),
}
