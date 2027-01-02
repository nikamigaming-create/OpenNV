"""Who lives along the Long Haul, and what they do all day.

Every face, voice, outfit and weapon comes out of the games' own lists, and most of them walk in just as the games made them.
Somebody who needs a day of their own gets a record here: the same list, a name for the trade, and other habits. Habits are
the games' own too. The first one whose hour has come is what they do, so the night comes first.
"""
from dataclasses import dataclass

from .records import P, SELF, rec, sub

FIRST = SELF + 0xe000                           # the records of this page; nothing else uses 0xe000 to 0xe7ff

NIGHT = 0x161409                                # lies down at ten for eight hours, wherever there is a bed near
ROUND = 0x25482                                 # walks from mark to mark
AFTER = 0xe79bd                                 # keeps behind somebody
ABOUT = 0x74fe6                                 # sits, eats, smokes, talks: whatever there is within 512
WIDE = 0x25754                                  # the same within 1024
AT_WORK = 0xcceb6                               # stays within 256 and uses what is there, but never lies down
SEATED = 0x10e197                               # uses the next best seat or tool
PLAYING = 0x1583b4                              # does what the nearest mark for idle hands says

CAMPS = NIGHT, ABOUT
WORKS = NIGHT, AT_WORK
SITS = NIGHT, SEATED, AT_WORK
LEADS = NIGHT, ROUND, ABOUT
FOLLOWS = NIGHT, AFTER, ABOUT
GRAZES = WIDE,
TROTS = AFTER, ABOUT

PROSPECTORS, PROSPECTOR_MEN, TRADERS, REFUGEE_MAN, REFUGEE_WOMAN, REFUGEE_CHILD = 0x163137, 0x162b2f, 0x165026, 0x13734e, 0x13734f, 0x13734d
TROOPERS, RECRUITS, DECANUS, HUNTER, SLAVER, SLAVE = 0x166e00, 0x1657f9, 0x166593, 0x3a586, 0xa5c88, 0x8007fb7
WASTELANDERS, GHOULS, SCAVENGER, KNIGHTS = 0x602e2a4, 0x60942cb, 0x60302ca, 0x6000a87
SECURITRON = 0x112643
BRAHMIN, WATER_BRAHMIN, PACK_BRAHMIN, MONGREL = 0x601cfa2, 0xff5e5, 0xa4e5e, 0x11ece6


@dataclass(frozen=True)
class Folk:
    """One kind of person or animal with habits of their own."""
    like: int                                   # the record or the list of the games that says who they are
    name: str                                   # empty: they keep the name that the games gave them
    habits: tuple
    animal: bool = False


FOLK = {
    'Gambler': Folk(PROSPECTORS, 'Gambler', CAMPS),
    'Salvager': Folk(PROSPECTORS, 'Salvager', WORKS),
    'Drifter': Folk(PROSPECTOR_MEN, 'Drifter', (NIGHT, PLAYING, AT_WORK)),
    'Walker': Folk(PROSPECTORS, 'Prospector', LEADS),
    'WalkersDog': Folk(0xc938b, "Prospector's Dog", TROTS, True),
    'Sergeant': Folk(TROOPERS, '', LEADS),
    'Trooper': Folk(TROOPERS, '', FOLLOWS),
    'Customs': Folk(TROOPERS, '', CAMPS),
    'Digger': Folk(PROSPECTORS, 'Treasure Hunter', WORKS),
    'Decanus': Folk(DECANUS, '', LEADS),
    'Recruit': Folk(RECRUITS, '', FOLLOWS),
    'Mongrel': Folk(MONGREL, '', TROTS, True),
    'Instructor': Folk(DECANUS, '', WORKS),
    'Drilled': Folk(RECRUITS, '', SITS),
    'Deserter': Folk(TROOPERS, 'Deserter', CAMPS),
    'WaterCarrier': Folk(PROSPECTORS, 'Water Carrier', LEADS),
    'WaterHand': Folk(PROSPECTORS, 'Water Carrier', FOLLOWS),
    'WaterBrahmin': Folk(WATER_BRAHMIN, 'Water Brahmin', TROTS, True),
    'Ferryman': Folk(PROSPECTOR_MEN, 'Ferryman', WORKS),
    'Peddler': Folk(WASTELANDERS, 'Peddler', WORKS),
    'Searched': Folk(BRAHMIN, 'Peddler\'s Brahmin', (AT_WORK,), True),
    'Smuggler': Folk(PROSPECTORS, 'Smuggler', CAMPS),
    'Camped': Folk(RECRUITS, '', CAMPS),
    'Father': Folk(REFUGEE_MAN, 'Refugee', WORKS),
    'Mother': Folk(REFUGEE_WOMAN, 'Refugee', CAMPS),
    'Child': Folk(REFUGEE_CHILD, 'Child', CAMPS),
    'Pilgrim': Folk(PROSPECTORS, 'Pilgrim', LEADS),
    'Follower': Folk(PROSPECTORS, 'Pilgrim', FOLLOWS),
    'Hermit': Folk(PROSPECTOR_MEN, 'Hermit', CAMPS),
    'Stargazer': Folk(PROSPECTORS, 'Stargazer', (SEATED, AT_WORK)),
    'LostSecuritron': Folk(SECURITRON, '', (ROUND,), True),
    'Collector': Folk(PROSPECTORS, 'Sign Collector', WORKS),
    'Squatter': Folk(REFUGEE_MAN, 'Squatter', CAMPS),
    'SquatterWife': Folk(REFUGEE_WOMAN, 'Squatter', CAMPS),
    'Trader': Folk(TRADERS, '', WORKS),
    'Drover': Folk(PROSPECTORS, 'Drover', (NIGHT, WIDE)),
    'Herd': Folk(BRAHMIN, 'Brahmin', GRAZES, True),
    'Tethered': Folk(BRAHMIN, 'Stolen Brahmin', (AT_WORK,), True),
    'Farmhand': Folk(PROSPECTORS, 'Farmhand', WORKS),
    'Preacher': Folk(PROSPECTOR_MEN, 'Preacher', LEADS),
    'Flock': Folk(PROSPECTORS, 'Convert', FOLLOWS),
    'Auctioneer': Folk(PROSPECTOR_MEN, 'Auctioneer', WORKS),
    'Bidder': Folk(PROSPECTORS, 'Bidder', WORKS),
    'ForSale': Folk(BRAHMIN, 'Brahmin, Lot 7', (AT_WORK,), True),
    'WellDigger': Folk(PROSPECTORS, 'Well Digger', SITS),
    'Trapper': Folk(HUNTER, 'Trapper', CAMPS),
    'Mechanic': Folk(WASTELANDERS, 'Mechanic', WORKS),
    'Driver': Folk(WASTELANDERS, 'Driver', SITS),
    'Mover': Folk(WASTELANDERS, 'Settler', LEADS),
    'MoverHand': Folk(WASTELANDERS, 'Settler', FOLLOWS),
    'Worshipper': Folk(WASTELANDERS, 'Child of the Glow', (NIGHT, PLAYING, AT_WORK)),
    'Woodcutter': Folk(WASTELANDERS, 'Woodcutter', WORKS),
    'Picnicker': Folk(WASTELANDERS, 'Picnicker', CAMPS),
    'PicnicChild': Folk(REFUGEE_CHILD, 'Child', CAMPS),
    'PackBrahmin': Folk(PACK_BRAHMIN, 'Pack Brahmin', TROTS, True),
    'LeveeHand': Folk(WASTELANDERS, 'Levee Hand', SITS),
    'Foreman': Folk(WASTELANDERS, 'Levee Foreman', WORKS),
    'Fisher': Folk(GHOULS, 'River Ghoul', WORKS),
    'LurkHunter': Folk(HUNTER, 'Lurk Hunter', CAMPS),
    'Mail': Folk(WASTELANDERS, 'Mail Carrier', LEADS),
    'Passenger': Folk(WASTELANDERS, 'Ferry Passenger', CAMPS),
    'Healer': Folk(WASTELANDERS, 'River Doctor', WORKS),
    'Patient': Folk(WASTELANDERS, 'Patient', SITS),
    'SlaverLead': Folk(SLAVER, 'Slaver', LEADS),
    'SlaverRear': Folk(SLAVER, 'Slaver', FOLLOWS),
    'Chained': Folk(SLAVE, 'Captive', FOLLOWS),
    'Flooded': Folk(WASTELANDERS, 'Flooded Farmer', CAMPS),
    'FloodedChild': Folk(REFUGEE_CHILD, 'Farm Child', CAMPS),
    'CoalSlave': Folk(SLAVE, 'Coal Slave', SITS),
    'Runaway': Folk(SLAVE, 'Runaway', (PLAYING, AT_WORK)),
    'Burner': Folk(WASTELANDERS, 'Charcoal Burner', WORKS),
    'Hauler': Folk(WASTELANDERS, 'Coal Picker', WORKS),
    'ShiftBoss': Folk(WASTELANDERS, 'Shift Boss', LEADS),
    'Miner': Folk(WASTELANDERS, 'Miner', FOLLOWS),
    'Mourner': Folk(WASTELANDERS, 'Mourner', (NIGHT, PLAYING, AT_WORK)),
    'SlagPicker': Folk(WASTELANDERS, 'Slag Picker', WORKS),
    'Commuter': Folk(WASTELANDERS, 'Commuter', (SEATED, AT_WORK)),
    'Scavenger': Folk(SCAVENGER, 'Scavenger', WORKS),
    'Evacuee': Folk(WASTELANDERS, 'Evacuee', LEADS),
    'EvacueeBehind': Folk(WASTELANDERS, 'Evacuee', FOLLOWS),
    'Beggar': Folk(WASTELANDERS, 'Beggar', (NIGHT, SEATED, AT_WORK)),
    'Sweeper': Folk(0x1cf8f, '', (ROUND,), True),
    'Militia': Folk(HUNTER, 'Roadside Militia', WORKS),
    'Thirsty': Folk(WASTELANDERS, 'Thirsty Wastelander', WORKS),
    'WaterGuard': Folk(HUNTER, 'Water Guard', WORKS),
    'Knight': Folk(KNIGHTS, '', LEADS),
    'KnightRear': Folk(KNIGHTS, '', FOLLOWS),
}
IDS = {name: FIRST + n for n, name in enumerate(FOLK)}

# Which parts come from the list: all of it but the habits, the script and, for somebody with a name of their own, the name.
SHARED = 0x3ff & ~(0x20 | 0x200)
NAMED = SHARED & ~0x80
MILD = P('<5B3xI4Bi', 0, 2, 50, 50, 0, 0, 0, 0, 0, 0, 0)     # the list has the last word on tempers as well
RETURNS = 0x8                                   # somebody new walks this road a few days after one of them died


def _habits(folk):
    return b''.join(sub('PKID', habit) for habit in folk.habits)


def _person(form, key, folk):
    parts = NAMED if folk.name else SHARED
    return rec('NPC_', form, sub('EDID', f'FCWLife{key}') + sub('OBND', bytes(12)) + (sub('FULL', folk.name) if folk.name else b'') +
               sub('MODL', 'marker_creature.nif') + sub('ACBS', P('<IHHhHHHfhH', 0x00800000 | RETURNS, 50, 0, 1, 0, 0, 100, 0, 35, parts)) +
               sub('VTCK', 0x2d) + sub('TPLT', folk.like) + sub('RNAM', 0x19) + sub('EAMT', P('<H', 255)) +
               sub('AIDT', MILD) + _habits(folk) + sub('CNAM', 0x801) +
               sub('DATA', P('<i7B', 50, *(5,) * 7)) + sub('DNAM', bytes((5,) * 14 + (0,) * 14)) + sub('HCLR', 0x0019324b) +
               sub('NAM4', 6) + sub('NAM5', P('<H', 255)) + sub('NAM6', P('<f', 1)) + sub('NAM7', P('<f', 1)))


def _animal(form, key, folk):
    parts = NAMED if folk.name else SHARED
    return rec('CREA', form, sub('EDID', f'FCWLife{key}') + sub('OBND', bytes(12)) + (sub('FULL', folk.name) if folk.name else b'') +
               sub('EAMT', P('<H', 255)) + sub('NIFT', 0) + sub('ACBS', P('<IHHhHHHfhH', 0x240 | RETURNS, 50, 0, 1, 0, 0, 100, 0, 35, parts)) +
               sub('TPLT', folk.like) + sub('AIDT', MILD) + _habits(folk) +
               sub('DATA', P('<4BhHh7B', 0, 50, 50, 50, 50, 0, 0, *(5,) * 7)) + sub('RNAM', bytes((32,))) + sub('ZNAM', 0x3d) +
               sub('PNAM', 0x1d) + sub('TNAM', P('<f', 0)) + sub('BNAM', P('<f', 1)) + sub('WNAM', P('<f', 3)) + sub('NAM4', 6) + sub('NAM5', 1))


def records():
    """The people and the animals of this page, for the plugin."""
    people = b''.join(_person(IDS[key], key, folk) for key, folk in FOLK.items() if not folk.animal)
    animals = b''.join(_animal(IDS[key], key, folk) for key, folk in FOLK.items() if folk.animal)
    return people, animals
