"""Miami round the town of the story: where every house, road, wreck and lamp of the drowned city stands.

Metres, the water at 0, north is up. The town in the middle (deco.py) stands in fourteen metres of water. North and west of it the ground
rises: there lie the boulevard and the old quarters, where one sees cars and street lamps four metres under the keel. South and east is sea.

What ends the city for a boat is the expressway. It runs round the north and the west, and the half of it that fell lies in front of the
half that stands. Out at sea the piles of the channel stand in a line, and behind them the swell turns every small boat back (Edge.txt).

Nearly all of it wears models of Fallout 3, New Vegas and their packs. Nothing of them is copied: the plugin only says where they lie.
"""
from typing import NamedTuple

import numpy as np

UNIT = 70
TOWN = 186.                                # from the middle to the end of the ground that the story has always had
SEA_FLOOR, RIDGE = -984 / UNIT, -4.3       # how deep the water is in the town, and over the boulevard
CELLS = 9                                  # squares from the middle to each side in which things stand that one can reach or nearly reach
NEAR = CELLS * 4096 / UNIT
WEST, EAST, SOUTH, NORTH = -386., 392., -388., 378.        # the expressway on two sides, the last piles on the others


class Piece(NamedTuple):
    """A model of the games: its lowest and highest corner in units, and how the horizon draws it (see faraway.py)."""
    model: str
    low: tuple
    high: tuple
    shape: str = 'solid'


URBAN, NOSO, GENERIC, ROADS, DIVIDE = ('Architecture\\Urban\\', 'Architecture\\NoSo\\', 'Architecture\\Generic\\', 'Architecture\\Wasteland\\Highway\\', 'NVDLC04\\Architecture\\')
PIECES = {
    # Houses that stand in rows. Their fronts look south.
    'RowDeco': Piece(NOSO + 'RowHouse02_NV.NIF', (-387, -570, -45), (390, 433, 1132)),
    'RowBrick': Piece(NOSO + 'RowHouseBaseBRed01_NV.NIF', (-392, -521, -78), (392, 562, 1033)),
    'RowRed': Piece(NOSO + 'RowHouseBaseCRed01_NV.NIF', (-403, -577, -23), (374, 488, 1043)),
    'ShopGreen': Piece(URBAN + 'OldTown\\OTBldg01.NIF', (-261, -480, -638), (390, 436, 565)),
    'ShopGable': Piece(URBAN + 'OldTown\\OTBldg04.NIF', (-256, -531, -639), (389, 441, 605)),
    'Deco1': Piece(URBAN + 'ArtDeco\\ArtDeco01.NIF', (-519, -614, 0), (520, 496, 1243)),
    'Deco2': Piece(URBAN + 'ArtDeco\\ArtDeco02.NIF', (-527, -626, 0), (525, 515, 1528)),
    'Deco3': Piece(URBAN + 'ArtDeco\\ArtDeco03.NIF', (-262, -636, 0), (261, 512, 1526)),
    'Deco4': Piece(URBAN + 'ArtDeco\\ArtDeco04.NIF', (-512, -593, 0), (512, 516, 1334)),
    'DecoRound': Piece(URBAN + 'ArtDeco\\ArtDecoCor02.NIF', (-518, -588, 0), (589, 519, 1526)),
    'DecoPrism': Piece(URBAN + 'ArtDeco\\ArtDecoDupontCorner01.NIF', (-502, -684, -1), (553, 840, 1526)),
    # Houses that stand alone.
    'GrandHotel': Piece(URBAN + 'HotelBld3x5.NIF', (-1284, -772, -1252), (1284, 847, 1532)),
    'Arcade': Piece(URBAN + 'BuildingsComplete\\ClassicBldCMall01.NIF', (-1473, -1118, -4), (1473, 1089, 1316)),
    'Turquoise': Piece(NOSO + 'NV_NoSo_Apartments01.NIF', (-960, -1148, -38), (824, 1347, 672)),
    'Ochre': Piece(NOSO + 'NV_NoSo_Apartments02.NIF', (-1408, -1176, -363), (1345, 1164, 282)),
    'Flats': Piece(GENERIC + 'ApartmentPre02.NIF', (-1079, -100, 0), (1080, 1576, 786)),
    'BurntFlats': Piece(GENERIC + 'ApartmentPre03.NIF', (-1150, -126, 0), (1150, 1661, 805)),
    'Gables': Piece('Architecture\\Primm\\BisonSteveHotel.NIF', (-1315, -1804, -673), (1314, 1804, 790)),
    'Bank': Piece('Architecture\\Primm\\CasinoBoarded01.NIF', (-917, -1445, -4), (1019, 1451, 1592)),
    'Theatre': Piece('Architecture\\Strip\\Michaelangelos.NIF', (-2423, -3248, -256), (736, 48, 992)),
    'Hospital': Piece('Architecture\\Suburban\\Hospital.NIF', (-2446, -1148, 0), (2446, 1147, 1275)),
    'Offices': Piece('Architecture\\RepconHQ\\OfficeBldg02.NIF', (-1462, -1049, -8), (1504, 1004, 846)),
    'Gutted': Piece(DIVIDE + 'BgBld\\NVDLC04BgBld01.NIF', (-775, -777, -1501), (776, 775, 1614)),
    'GuttedHigh': Piece(DIVIDE + 'BgBld\\NVDLC04BgBld02.NIF', (-1193, -1056, -1991), (800, 1078, 2372)),
    'Concrete': Piece(DIVIDE + 'FallenBuilding\\NVDLC04FallenBuildB01.NIF', (-1130, -1025, -1), (1025, 1057, 3021)),
    'Broken1': Piece(DIVIDE + 'FallenBuilding\\NVDLC04FallenBuildA01.NIF', (-625, -841, 0), (576, 832, 1170)),
    'Broken2': Piece(DIVIDE + 'FallenBuilding\\NVDLC04FallenBuildA03.NIF', (-1137, -1022, -778), (1014, 1022, 1215)),
    'Broken3': Piece(DIVIDE + 'FallenBuilding\\NVDLC04FallenBuildA04.NIF', (-1157, -879, -834), (1043, 865, 362)),
    # Towers that are only ever seen from far away.
    'Tops': Piece('Architecture\\Strip\\NV_TheTops-WL.NIF', (-2744, -2725, 688), (1260, 486, 4992)),
    'Brim': Piece('Architecture\\Strip\\Gamorrah01_WL.NIF', (-2048, -1554, 494), (1483, 1554, 3566)),
    'Sail': Piece('Architecture\\Strip\\UltraLuxHotel_WL.NIF', (-2453, -4302, 553), (2482, -145, 5085)),
    'Dome': Piece(GENERIC + 'Dome.NIF', (-3120, -4195, -635), (3120, 3120, 2057)),
    'ControlTower': Piece('Architecture\\McCarran\\NV_McCarran_Terminal05.NIF', (-515, -741, 0), (497, 737, 3051)),
    # Roads, cranes, and what people built by the sea.
    'Expressway': Piece(ROADS + 'OverpassSection01.NIF', (-2525, -893, -512), (2525, 868, 2144), 'open'),
    'Slab': Piece(ROADS + 'OverpassRoad03.NIF', (-1526, -805, -144), (1526, 806, 118)),
    'Pillar': Piece(ROADS + 'OverpassPillar02.NIF', (-320, -512, -512), (320, 513, 1246), 'open'),
    'Crane': Piece('Architecture\\Wasteland\\CraneStatic01.NIF', (-1680, -1024, -1046), (2545, 719, 2168), 'open'),
    'WaterTower': Piece('Architecture\\Wasteland\\WaterTower01.NIF', (-597, -618, -1010), (598, 618, 1009), 'open'),
    'Lighthouse': Piece('DLC04\\Architecture\\Lighthouse\\DLC04Lighthouse01.NIF', (-772, -760, -834), (771, 760, 4195)),
    'Coaster': Piece('Architecture\\Primm\\ElDiabloCoaster.NIF', (-1188, -4845, -207), (4452, 6219, 2950), 'open'),
    'PierRound': Piece('Architecture\\Wasteland\\Docks\\PotDockPylon01.NIF', (-71, -71, -200), (71, 71, 135), 'none'),
    'Steamboat': Piece('DLC04\\Architecture\\Steamboat\\DLC04SteamBoat01.NIF', (-957, -339, -190), (1044, 339, 749)),
    # Palms that have learned to drink salt. They have no far model: the game always draws the whole tree (see outskirts.py).
    'PalmHigh': Piece('Landscape\\Trees\\NVDatePalm03.nif', (-230, -204, 0), (221, 238, 831), 'none'),
    'PalmLow': Piece('Landscape\\Trees\\NVDatePalm02.nif', (-235, -215, 0), (185, 199, 719), 'none'),
    'PalmQueen': Piece('Landscape\\Trees\\NVQueenPalm01.nif', (-359, -283, -1), (329, 320, 747), 'none'),
    # Wrecks.
    'Barge': Piece('DLC04\\Vehicles\\DLC04BargeOzymandias.nif', (-352, -768, -249), (349, 811, 671)),
    'Trawler1': Piece('Vehicles\\Boat01a.NIF', (-325, -778, -257), (344, 779, 671)),
    'Trawler2': Piece('Vehicles\\Boat01c.NIF', (-325, -778, -257), (344, 779, 671)),
    'Launch1': Piece('Vehicles\\Boat02a.NIF', (-143, -306, -107), (144, 306, 107), 'none'),
    'Launch2': Piece('Vehicles\\Boat02d.NIF', (-143, -306, -107), (144, 306, 107), 'none'),
    'Dinghy': Piece('Vehicles\\Boat03d.NIF', (-61, -125, -27), (62, 125, 27), 'none'),
    'Lorry': Piece('Vehicles\\TruckHulk01.NIF', (-301, -142, -2), (300, 137, 228), 'none'),
    'Trailer': Piece('Vehicles\\TruckTrailer01.NIF', (-502, -85, -7), (502, 187, 312), 'none'),
    'Saloon': Piece('Vehicles\\CarHulk01.NIF', (-231, -127, -56), (230, 126, 64), 'none'),
    'Coupe': Piece('Vehicles\\CarHulk03.NIF', (-347, -211, -58), (315, 158, 108), 'none'),
    'CityBus': Piece('Vehicles\\Bus01.NIF', (-126, -457, -8), (126, 522, 268), 'none'),
    'Poster1': Piece('Clutter\\Billboards\\Billboard01b.NIF', (0, -513, -167), (52, 512, 258), 'none'),
    'Poster2': Piece('Clutter\\Billboards\\Billboard04b.NIF', (0, -513, -167), (52, 512, 258), 'none'),
    # What drifts against the walls is the wrack of deco.py.
    **{f'Wrack{kind}': Piece(f'KingTide\\Wrack{kind}.nif', (-277, -344, -27), (326, 300, 54), 'none') for kind in range(11)},
}
PALMS = 'PalmHigh', 'PalmLow', 'PalmQueen'


class Stand(NamedTuple):
    """Where something stands: metres, and its turns with the clock round all three axes."""
    name: str
    at: tuple
    turn: tuple = (0., 0., 0.)


def ease(x): return np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))


def ground(x, y):
    """How high the bottom lies."""
    north, west = ease((y - TOWN - 4) / 50), ease((-x - TOWN - 4) / 50)
    up = np.maximum(north, west) * (1 - ease((x - 236) / 70)) * ease((y + 330) / 90)
    bumps = .35 * np.sin(x / 17 + 1.3 * np.sin(y / 29)) + .3 * np.sin(y / 13 + x / 41)
    return SEA_FLOOR + (RIDGE - SEA_FLOOR + bumps) * up


def size(name):
    """Width, depth and the height of the foot of a piece, in metres."""
    low, high = np.array(PIECES[name].low) / UNIT, np.array(PIECES[name].high) / UNIT
    return high - low, low, high


class Plan:
    """The ground that is taken. What is put down by hand comes first, and the rows of houses go round it."""

    def __init__(self, seed):
        self.chance, self.stands, self.taken = np.random.default_rng(seed), [], []

    def box(self, name, x, y, way):
        """Outline of a piece in its place, as the square round it."""
        _, low, high = size(name)
        a = np.radians(way)
        corners = np.array([(u, v) for u in (low[0], high[0]) for v in (low[1], high[1])]) @ ((np.cos(a), -np.sin(a)), (np.sin(a), np.cos(a)))
        return *(corners.min(0) + (x, y)), *(corners.max(0) + (x, y))

    def free(self, box, room=.6):
        return not any(box[0] < b[2] - room and box[2] > b[0] + room and box[1] < b[3] - room and box[3] > b[1] + room for b in self.taken)

    def put(self, name, x, y, way=0., sunk=0., lean=(0., 0.), z=None, keep=True):
        """Sets a piece on the bottom, or at the height ``z`` of its middle."""
        _, low, _ = size(name)
        height = float(ground(x, y)) - low[2] - sunk if z is None else z
        self.stands.append(Stand(name, (float(x), float(y), float(height)), (*lean, float(way))))
        if keep: self.taken.append(self.box(name, x, y, way))

    def row(self, kinds, start, end, line, looks, gaps=.1, deep=(0., 1.2)):
        """Houses side by side along a street. ``line``: where their fronts stand. ``looks``: the side they look to, n, e, s or w."""
        way = {'s': 0., 'w': 90., 'n': 180., 'e': 270.}[looks]
        along, chance = start, self.chance
        while True:
            fitting = [k for k in kinds if size(k)[0][0] <= end - along]
            if not fitting: return
            name = fitting[chance.integers(len(fitting))]
            (wide, _, _), low, high = size(name)
            if looks in 'sw': first = along - low[0] if looks == 's' else along + high[0]
            else: first = along + high[0] if looks == 'n' else along - low[0]
            back = -low[1]
            x, y = {'s': (first, line + back), 'n': (first, line - back), 'w': (line + back, first), 'e': (line - back, first)}[looks]
            turned = way + chance.normal(0, .8)
            twin = any(s.name == name and np.hypot(s.at[0] - x, s.at[1] - y) < 24 for s in self.stands)
            if not twin and chance.random() > gaps and self.free(self.box(name, x, y, way)):
                self.put(name, x, y, turned, chance.uniform(*deep), (chance.normal(0, .5), chance.normal(0, .5)))
                along += wide + chance.choice((.1, .1, .3, 2.5))
            else: along += 1.5 if twin else 3.


DOWNTOWN = ('RowDeco', 'Deco1', 'Deco2', 'Deco3', 'Deco4', 'RowRed', 'RowBrick', 'DecoPrism')
OLD_TOWN = ('ShopGreen', 'ShopGable', 'RowRed', 'RowBrick', 'RowDeco', 'ShopGreen')
BEACH = ('Deco2', 'Deco4', 'Deco1', 'Deco3', 'RowDeco')


def landmarks(p):
    """What is known by its name, each thing once or twice."""
    for name, x, y, way in (
            # Along the boulevard.
            ('GrandHotel', -62, 250, 0), ('Arcade', 84, 252, 0), ('Bank', -168, 258, 0), ('Concrete', 176, 262, 0), ('Gutted', 12, 260, 0), ('Theatre', -268, 288, 0),
            # Behind it, up to the expressway.
            ('Gables', -18, 334, 90), ('GuttedHigh', 148, 334, 0), ('Flats', -128, 318, 0), ('Hospital', 72, 332, 180), ('Gutted', -184, 334, 90), ('Concrete', -330, 334, 90),
            # The old quarters in the west.
            ('Turquoise', -256, 118, 90), ('Ochre', -262, -38, 90), ('Turquoise', -336, -52, 270), ('BurntFlats', -326, 28, 90), ('Flats', -252, 46, 270), ('Gables', -336, 128, 0),
            ('Offices', -262, -150, 90), ('BurntFlats', -338, -150, 90), ('Gutted', -256, 196, 0),
            # Behind the expressway, where only its wreck lets one look through.
            ('GrandHotel', -120, 452, 0), ('GuttedHigh', 20, 448, 90), ('Concrete', 110, 462, 0), ('GuttedHigh', -250, 470, 180), ('GrandHotel', -470, 120, 90), ('GuttedHigh', -462, -40, 0), ('Concrete', -474, 250, 90),
            ('Gutted', 196, 440, 90), ('Concrete', -452, 400, 0), ('Gutted', -450, -190, 0)):
        p.put(name, x, y, way)
    p.put('Broken2', 222, 318, 40, 2.), p.put('Broken3', -222, 372, 20, 1.5), p.put('Broken1', -306, -226, 65, 3.)
    p.put('WaterTower', -300, 76, 15), p.put('Crane', 262, 418, 200, 1.), p.put('Crane', -440, 40, 60, 1.)
    p.put('Coaster', -268, -318, 62, 1.5, keep=False)


def quarters(p):
    """The rows of houses between the landmarks."""
    avenues = (-380, -318), (-296, -230), (-202, -140), (-124, -54), (-34, 34), (50, 112), (130, 200)          # between two streets that run north
    for west, east in avenues:
        for south, looks in ((234, 's'), (292, 'n'), (308, 's'), (360, 'n')): p.row(DOWNTOWN, west, east, south, looks)
    for west, east in ((-520, -400), (-380, -230), (-202, -54), (-34, 112), (130, 214)):
        for line, looks in ((418, 's'), (478, 'n'), (494, 's')): p.row(DOWNTOWN, west, east, line, looks, .06)
    for south, north in ((-244, -178), (-160, -98), (-66, -18), (4, 62), (80, 142), (158, 226)):                # between two canals that run west
        for line, looks in ((-228, 'e'), (-292, 'w'), (-308, 'e'), (-366, 'w')): p.row(OLD_TOWN, south, north, line, looks)
        for line, looks in ((-424, 'e'), (-486, 'w'), (-500, 'e')): p.row(OLD_TOWN, south, north, line, looks, .06)
    for south, north in ((-52, 20), (34, 104), (118, 186), (236, 300), (316, 372)):                              # the drive by the beach
        foot = (-1.5, 1.) if south > 200 else (-6., -3.5)                                                   # the southern half stands on a bank, or only its roofs would be dry
        for line, looks, gaps in ((236, 'e', .06), (262, 'w', .06), (297, 'e', .1)): p.row(BEACH, south, north, line, looks, gaps, foot)
    p.row(BEACH, 400, 520, 262, 'e', .05), p.row(BEACH, 400, 520, 228, 'w', .1)


def expressway(p):
    """The half that stands, and before it the half that fell. Its slabs lie against each other from one end to the other."""
    chance, long = p.chance, 70.
    for n, x in enumerate(np.arange(-372, NEAR, long)):
        if n not in (3, 8): p.put('Expressway', x, NORTH + 20, 180 * (n % 2), z=-20.5 + chance.normal(0, .25), keep=False)
    for n, y in enumerate(np.arange(330, -420, -long)):
        if n not in (2, 6): p.put('Expressway', WEST - 20, y, 90 + 180 * (n % 2), z=-20.5 + chance.normal(0, .25), keep=False)
    for x, y in ((-162, NORTH + 20), (-150, NORTH + 20), (188, NORTH + 20), (WEST - 20, 190), (WEST - 20, -90)): p.put('Pillar', x, y, 90 * (abs(y) < 200), z=-11.5, lean=(chance.normal(0, 3), chance.normal(0, 3)), keep=False)
    step = 34.                                               # less than a slab is long, so that no gap is left between two of them
    for x in np.arange(WEST + 6, EAST + 20, step): fallen(p, x, NORTH, 0)
    for y in np.arange(NORTH - 20, SOUTH - 20, -step): fallen(p, WEST, y, 90)


def fallen(p, x, y, way):
    """One slab of the road, broken off at the joints and lying on what is under it."""
    chance = p.chance
    across, along = chance.normal(0, 6), np.clip(chance.normal(0, 2.4), -3.2, 3.2)               # how far it tips. The turns are round the axes of the land
    p.put('Slab', x + chance.normal(0, .8), y + chance.normal(0, .8), way + 180 * chance.integers(2) + chance.normal(0, 3.5), lean=(along, across) if way else (across, along), z=chance.uniform(.1, 1.2), keep=False)


def drowned_street(p):
    """What the water closed over on the boulevard and on the avenue: one sees it under the boat."""
    chance = p.chance
    kinds = ('Saloon', 'Coupe', 'Saloon', 'Lorry', 'Coupe', 'CityBus', 'Saloon', 'Trailer')
    for n, x in enumerate(np.arange(-366, 214, 9.5)):
        lane = (207., 212., 219., 224.)[chance.integers(4)]
        if chance.random() < .8: p.put(kinds[chance.integers(len(kinds))], x + chance.normal(0, 2), lane, (0 if lane < 215 else 180) + chance.normal(0, 14) + 90 * 0, .1, (chance.normal(0, 2), chance.normal(0, 2)), keep=False)
    for y in np.arange(-250, 190, 12.5):
        if chance.random() < .7: p.put(kinds[chance.integers(5)], -215 + chance.choice((-6, -2, 3, 7)), y, 90 + chance.normal(0, 16), .1, keep=False)
    for x, y, way, tip in ((-96, 226, 12, 4), (58, 205, 160, -7), (-214, 92, 94, 6)): p.put('Poster1' if x < 0 else 'Poster2', x, y, way, z=1.4, lean=(tip, 0), keep=False)


def harbour(p):
    """The bay in the south with what the storms left there, and the piles that mark where it ends."""
    for name, x, y, way, lean, z in (
            ('Trawler1', -128, -236, 35, (0, 24), -.6), ('Trawler2', 176, -196, 140, (-6, -31), -.9), ('Launch1', 62, -214, 70, (0, 150), .1), ('Launch2', -40, -262, 20, (52, 0), .6), ('Dinghy', -176, -214, 110, (4, 172), .1),
            ('Trawler1', 318, -58, 190, (9, 17), -.5), ('Launch2', 300, 96, 250, (-64, 0), .4), ('Dinghy', 226, -148, 30, (0, 8), .1)): p.put(name, x, y, way, lean=lean, z=z, keep=False)
    p.put('Steamboat', *MARKET[:2], MARKET[2], z=MARKET_DECK, keep=False)
    p.put('Lighthouse', *LIGHTHOUSE, 20, z=-1.5, keep=False)
    for x, y in piles():
        p.put('PierRound', x, y, p.chance.uniform(0, 360), z=.6, lean=(p.chance.normal(0, 4), p.chance.normal(0, 4)), keep=False)


def bay(p):
    """What stands and lies out in the water of the bay: towers that outlived their streets, barges, and the causeway that led on to the beach."""
    for name, x, y, way, lean, z in (
            ('Concrete', 226, -232, 24, (0, 2.5), -17.), ('Gutted', 128, -318, 62, (-6, 9), -6.), ('GuttedHigh', -58, -338, 8, (2, 0), -4.), ('Broken2', 300, -176, 130, (0, 4), -9.), ('Turquoise', 26, -268, 15, (3, -5), -7.2),
            ('Bank', 334, 52, 90, (0, -4), -15.), ('Arcade', 336, 246, 90, (3, 0), -13.), ('Barge', -158, -152, 55, (0, 2), .5), ('Barge', 196, -292, 205, (-5, 14), -.2), ('Crane', 338, -232, 320, (0, 5), -6.)):
        p.put(name, x, y, way, lean=lean, z=z)
    p.put('Flats', *AWASH[:2], AWASH[2], z=-784 / UNIT - .22)
    for x in (196, 216, 292, 312, 352, 372): p.put('Pillar', x, -82, 90, z=-14.2 + p.chance.uniform(-3, .5), lean=(p.chance.normal(0, 4), p.chance.normal(0, 4)), keep=False)
    for x, tip in ((206, 11), (302, -6), (362, 8)): p.put('Slab', x, -82, p.chance.normal(0, 4), z=p.chance.uniform(-.4, 1.6), lean=(p.chance.normal(0, 5), tip), keep=False)


def palms(p):
    """Along the kerbs of the boulevard, in front of the western houses and on the drive by the beach. Only where their crowns clear the water."""
    chance = p.chance
    places = [*((x, y) for y in (203.5, 229.5) for x in np.arange(-370, 212, 23.)), *((-228., y) for y in np.arange(-236, 190, 31.)), *((250., y) for y in np.arange(214, 372, 19.))]
    for x, y in places:
        x, y = x + chance.normal(0, 1.6), y + chance.normal(0, .5)
        name = PALMS[chance.integers(3)]
        if chance.random() < .4 or ground(x, y) + size(name)[2][2] < 4.2: continue
        p.put(name, x, y, chance.uniform(0, 360), .2, (chance.normal(0, 5), chance.normal(0, 5)), keep=False)


def wrack(p):
    """Weed and boards, where the current pushes them against a front."""
    chance, fronts = p.chance, [s for s in p.stands if PIECES[s.name].shape == 'solid' and s.name != 'Slab' and WEST < s.at[0] < EAST and SOUTH < s.at[1] < NORTH]
    for n in range(64):
        wall = fronts[chance.integers(len(fronts))]
        (wide, _, _), low, _ = size(wall.name)
        x, y, _ = on((*wall.at[:2], wall.turn[2]), chance.uniform(-.45, .45) * wide, low[1] - chance.uniform(.4, 2.2), 0)
        p.put(f'Wrack{n % 11}', x, y, chance.uniform(0, 360), z=0., keep=False)


AWASH = -92., -286., 20                                      # a house whose flat roof lies a hand under the water. The flamingos stand on it
MARKET, MARKET_DECK = (-196., -176., 62.), 1.1              # the steamboat of the traders, moored where the avenue meets the bay
LIGHTHOUSE = 352., -318.                                     # on the last reef. Somebody keeps its lamp


def piles():
    """Every third one carries a lamp."""
    return [*((EAST, y) for y in np.arange(360, SOUTH, -44.)), *((x, SOUTH) for x in np.arange(EAST - 20, WEST, -44.))]


def shore(x, y):
    """Is there a city? The coast of the drowned land, far past what a boat can reach: nothing ends along a straight line."""
    key = abs(x - 745 - 60 * np.sin(y / 260)) < 74 + 16 * np.sin(y / 90) and -720 < y < 930          # the long island on the other side of the bay
    port = (x - 60) ** 2 / 350 ** 2 + (y + 800 + .2 * x) ** 2 / 120 ** 2 < 1                           # the harbour island in the south
    if key or port: return True
    beach = 262 + 90 * np.sin(y / 410 + .4) + 34 * np.sin(y / 97)
    south = -330 - 150 * np.sin(x / 330 + .7) - 60 * np.sin(x / 83)
    return x < beach and (y > 0 or x < -300) and y > south


TALL = ('Tops', 'Brim', 'Gutted', 'GuttedHigh', 'Concrete', 'GrandHotel', 'Sail', 'GuttedHigh', 'Tops', 'Brim')
LOW = ('Flats', 'Arcade', 'Bank', 'Gables', 'Deco2', 'DecoPrism', 'RowDeco', 'Offices', 'Theatre', 'Concrete')
SIGHTS = ('Dome', -700., 610., 20), ('ControlTower', -1020., -120., 0), ('Crane', -610., 330., 30), ('Crane', 90., 690., 110), ('Crane', -820., 260., 250), ('WaterTower', -560., -120., 0), ('Sail', 200., 720., 30), ('Sail', -930., 820., 150), ('Crane', -120., -720., 190), ('Crane', 40., -740., 170), ('Crane', 190., -770., 200), ('WaterTower', 752., 300., 0), ('Sail', 730., 120., 90), ('Dome', 700., -560., 40)
FAR = 1330.                                                 # metres to the last towers. The sky takes them there


def beyond():
    """The rest of the city, which only the far tiles hold. It is high where its middle was, and thins out towards the land."""
    p = Plan(77)
    for name, x, y, way in SIGHTS: p.put(name, x, y, way)
    chance = p.chance
    for x in np.arange(538, 760, 70.):                                                                 # the expressway went on to the long island
        if x != 608: p.put('Expressway', x, NORTH + 20, z=-20.5, keep=False)
    for _ in range(11000):
        x, y = chance.uniform(-FAR, 900), chance.uniform(-960, FAR)
        if max(abs(x), abs(y)) < NEAR + 6 or not shore(x, y): continue
        away = np.hypot(x + 120, y - 120) / FAR
        middle = np.exp(-((x + 60) ** 2 + (y - 760) ** 2) / 330 ** 2) + .8 * np.exp(-((x + 800) ** 2 + (y - 330) ** 2) / 300 ** 2)
        if chance.random() > (.75 if x > 560 or y < -600 else .4 + .9 * middle - .3 * away): continue
        name = TALL[chance.integers(len(TALL))] if chance.random() < .2 + .8 * middle else LOW[chance.integers(len(LOW))]
        way = 90. * chance.integers(4) + chance.normal(0, 1.5) + 24 * (x < -640)
        if not p.free(p.box(name, x, y, way), -7.): continue
        low = size(name)[1][2]
        # The towers among the far models have no foot: what is missing of them stands under water.
        p.put(name, x, y, way, z=(-low - chance.uniform(2, 14) if low > 1 else RIDGE - low - chance.uniform(0, 5)))
    return p.stands


def near():
    """All that stands in the squares that the game can load, in the order of its forms: whoever adds something adds it at the end."""
    p = Plan(41)
    half = TOWN + 2
    p.taken.append((-half, -half, half, 198.)), p.taken.append((-400, 200, 226, 232)), p.taken.append((-228, -260, -202, 400))
    landmarks(p), bay(p), quarters(p), expressway(p), drowned_street(p), harbour(p), palms(p), wrack(p)
    return [s for s in p.stands if max(abs(s.at[0]), abs(s.at[1])) < NEAR]


ROOF = -256., 118., 90                                       # the Turquoise, whose flat roof lies a storey over the water
ROOF_HIGH, UPPER_DECK, GALLERY = 560 / UNIT, 264 / UNIT, 3096 / UNIT       # of its model, of the steamboat and of the lighthouse


def on(place, across, along, up):
    """A spot on a thing that stands at ``place`` (x, y, way) as seen from its middle."""
    a = np.radians(place[2])
    return place[0] + across * np.cos(a) + along * np.sin(a), place[1] - across * np.sin(a) + along * np.cos(a), up


def deck(across, along, over=0.): return on(MARKET, across, along, MARKET_DECK + UPPER_DECK + over)
def roof(across, along, over=0.): return on(ROOF, across, along, float(ground(*ROOF[:2])) + 38 / UNIT + ROOF_HIGH + over)
def gallery(across, along, over=0.): return on((*LIGHTHOUSE, 20), across, along, -1.5 + GALLERY + over)


def people():
    """(which of the boat people, place, the way they look)."""
    return [(0, deck(-3.2, .6), 62 + 200), (1, deck(3.4, -1.9), 62 + 90), (2, gallery(-5.2, 4.6), 300), (3, roof(-6., -4.), 150), (4, roof(-7.6, -6.6), 30)]


def belongings():
    """What they have with them: (name in kit/theirs.py, place of its foot, the way it looks)."""
    trade = [('counter', deck(-4.4, -1.4), 62), ('storm lantern', deck(-4.3, -1.3, 1.02), 0), ('soda crate', deck(-6.3, 2.2), 80), ('wooden crate', deck(-7.2, 1.6), 20), ('wooden crate', deck(-7.1, 1.5, .48), 50), ('barrel', deck(-7.9, -2.3), 0),
             ('duffle bag', deck(1.2, 2.9), 110), ('lawn chair', deck(2.2, 1.6), 300), ('radio', deck(-4.6, -1.9, 1.02), 90), ('suitcase', deck(5.2, 2.6), 15), ('toolbox', deck(5.6, -2.5), 30), ('fuel tank', deck(7.2, 1.4), 62)]
    lamp = [('bedroll', gallery(4.8, -5.), 40), ('ham radio', gallery(5.9, -3.4), 250), ('storm lantern', gallery(-5.9, 3.6), 0), ('rifle', gallery(-6.4, 2.6), 20)]
    camp = [('campfire', roof(-7.8, -4.6), 0), ('bedroll', roof(-4.8, -8.4), 20), ('bedroll', roof(-3.2, -7.8), 65), ('lawn chair', roof(-9.4, -4.2), 250), ('grill', roof(-5.6, -1.6), 0), ('soda crate', roof(-3.8, -2.2), 15), ('storm lantern', roof(-9.6, -6.4), 0), ('barrel', roof(-9.9, -8.8), 0)]
    return trade + lamp + camp


def animals():
    """Who else lives here: (animal, place, the way it looks). Pelicans sit on the piles and on the lighthouse, flamingos stand on the roof that lies awash."""
    pelicans = [(x, y, 2.55) for n, (x, y) in enumerate(piles()) if n in (1, 4, 9, 14, 21, 27)]
    return [*(('pelican', at, 40. * n) for n, at in enumerate(pelicans)), *(('pelican', on((*LIGHTHOUSE, 20), *at, -1.5 + GALLERY), 70.) for at in ((1.2, 7.), (2.6, 6.6))),
*(('flamingo', on(AWASH, *at, -.2), way) for at, way in (((-4., 6.), 20), ((-1.5, 8.5), 75), ((3., 5.), 140), ((6.5, 11.), 250), ((-7., 13.), 310)))]


WINDOWS = 110                                                # far rooms in which somebody still has a light


def windows():
    """Lights in the towers that nobody reaches: (place, way out of the wall, width, height). The same people do not live in every house, so they
    come in twos and threes, and most houses are dark."""
    chance, towers = np.random.default_rng(12), [s for s in beyond() if size(s.name)[0][2] > 20 and s.name not in ('Crane', 'Dome')]
    found = []
    while len(found) < WINDOWS:
        house = towers[chance.integers(len(towers))]
        (wide, deep, _), low, high = size(house.name)
        a = np.radians(house.turn[2])
        sides = [np.array((np.cos(t), -np.sin(t))) for t in (a, a + np.pi / 2, a + np.pi, a - np.pi / 2)]
        k = int(np.argmin([side @ np.array(house.at[:2]) for side in sides]))          # the wall that looks to the middle of the town
        middle = on((*house.at[:2], house.turn[2]), (low[0] + high[0]) / 2, (low[1] + high[1]) / 2, 0)
        along, out = np.array((-sides[k][1], sides[k][0])), (wide if k % 2 == 0 else deep) / 2 + .5
        top, half = house.at[2] + high[2], (deep if k % 2 == 0 else wide) / 2 - 2
        across, up = chance.uniform(-half, half), chance.uniform(5, .85 * top)
        for n in range(chance.integers(1, 4)):
            spot = np.array(middle[:2]) + sides[k] * out + along * np.clip(across + 5.4 * n, -half, half)
            found.append(((*spot, up), sides[k], chance.uniform(2.4, 4.6), chance.uniform(1.7, 2.5)))
    return found


def lamps():
    """Where somebody has a light: (place, kind)."""
    red = [((x, y, 2.9), 'Pile') for n, (x, y) in enumerate(piles()) if n % 3 == 1]
    return [*red, (deck(-4.2, -1.2, 1.9), 'Market'), (deck(4.5, 1.2, 1.9), 'Market'), (gallery(0, 0, 4.6), 'Beacon'), (roof(-7.8, -4.6, .9), 'Lantern')]
