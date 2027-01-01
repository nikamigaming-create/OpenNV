"""The lands of the Long Haul: five to eight to a stretch, each with its own ground, colour and growth.

A driver should know from one look out of the window which of them he is in. So neighbours differ in light and in hue, closed
country follows open country, and the last land of a stretch is related to the first one behind the tunnel. Nobody sees where a
land ends: it runs out into the next one in tongues and patches, and not at the same place on both sides of the road.

Roads, yards and floors keep their own paint. Everything here is a texture or a model of the games themselves.
"""
import math
from typing import NamedTuple

import numpy as np

from .landforms import bands, fade
from .records import SELF, rec, sub
from .tunnels import overhead

# Whether the engine grows grass by itself on the ground that a land names for it. Off: bare ground between the plants.
GRASS = True

MOST = 6                                        # layers over the base of a quarter cell: the games' own lands have no more
HARD = 'steep', 'beds'                          # bare rock ends at an edge. Everything else runs out into the ground round it
BANK, SHALLOW = 1700, 78                        # how long the bank of a flood is, and how deep the water on it stands at most
FAINT = .02                                     # a texture that covers less than this does not show
PASSES = 6                                      # a soil that comes up in the next quarter may be one too many there; the road's lands settle within three
# The skies of the east give little light. The open ground there has to make up for it.
LIGHT = 1.2, 1.2, 1.2, 1.2, 1.4, 1.4, 1.4, 1.4
EDGE = 2200, 3600                               # how long it takes for one land to turn into the next
TWINS, GROWING = SELF + 0x1c00, SELF + 0x1d00   # the numbers of our ground records: without grass, and with it

# --- the ground, by what it looks like ---
CRACKED, GYPSUM, PALE_SAND, DIRT, LIME = 0x357b8, 0x143abf, 0x20524, 0xa0d, 0xe7460
ASH, GREY_ASH, FROST = 0x143ac4, 0x143ac0, 0x143ac1
GRAVEL, WET_SAND, GREY_SAND, YELLOW = 0x103ff4, 0x103ff7, 0xa003763, 0x200b8a9
RED_ROCK, RED_EARTH, BRICK, MUCK, OCHRE, RUST = 0x200b8a7, 0x1356b2, 0x9565c, 0x34133, 0x15456, 0x357bc
WASTE, STRAW, SCRUB, ROOTS, LOOSE, LITTER = 0x357ba, 0x357be, 0x2fae3, 0x357b4, 0x357b6, 0x15457
# The games have darker ones, but a hillside of those reads as a hole. These are the darkest that still show what they are.
MUD, DARK_MUD, BLACK, PEAT, CINDER, TAR = 0x1545f, 0x357b6, 0x38a26, 0x34133, 0x1545f, 0x171ce6
RUBBLE, BLUE_CLAY, SLIME, MOSS = 0x171ce6, 0x3a764, 0x3412d, 0x103ff9

# --- the grass that the engine would grow there ---
DRY_GRASS, PALE_GRASS, SPARSE = (0x17753, 0x2a4c1, 0x61eb1), (0x61ead, 0x61eb0, 0x63a8b), (0x112816, 0x112817, 0x112818)
GREEN_GRASS, REEDS, MARSH_GRASS = (0x16acc9, 0x16accb, 0x16accc), (0x103ffb, 0x103ffd, 0xa008813), (0xa008812, 0xa008813)

# --- what grows ---
JOSHUA = 0x8d47c, 0x8d47d, 0x8d47e, 0x8d47f
YUCCA, AGAVE = (0xe8a9b, 0xe8aa1, 0xe8b32), (0xec010, 0xec011, 0xec012)
CACTUS, DEAD_CACTUS = (0xec014, 0xec015, 0xec017, 0xec01a), (0xec019, 0xec016)
CREOSOTE, GOLD_BUSH, RUST_BUSH = (0xec8d2, 0xec8d3), (0x200f168, 0x200f16b, 0x200f16d), (0x200f16a, 0x200f16b)
SAGE, STRAW_BUSH, TUMBLEWEED = (0x11650c,), (0x200f16d, 0x200f16b), (0xcd5ae,)
LEAFY_YELLOW, LEAFY_PALE = (0x200f16f, 0x200f170), (0x200a2de, 0x200a2df)
JUNIPER, LOW_JUNIPER = (0x1479e1, 0x1479e2, 0x1479e3), (0x3014b93,)
CEDAR, BROWN_CEDAR, BURNT_CEDAR = (0x200f175, 0x200f176, 0x200f177), (0x200f178, 0x200f179, 0x200f17a), (0x200f17b, 0x200f17c, 0x200f17d)
COTTONWOOD, AMBER, FLAME, CRIMSON = (0x200f15f, 0x200f161, 0x200f163), (0x2008842, 0x2008844, 0x2008846), (0x200f156, 0x200f158, 0x200f15a), (0x200883c, 0x200883e, 0x2008840)
BARE_BROADLEAF = 0x200f167, 0x200f15b, 0x200aacb
DEAD_BIRCH = 0x116b66, 0x116b67
SASSAFRAS, DEAD_SASSAFRAS = (0x116b6c, 0x116b6d), (0x116b6e, 0x116b70, 0x116b71)
CYPRESS, DEAD_CYPRESS = (0x116b68, 0x116b69), (0x116b6a, 0x116b6b)
SWAMP_TREE = 0xa006440, 0xa006449, 0xa00644c
DEAD_TREE, HARDWOOD, BURNT_PINE = (0x155a9, 0x155ab, 0x155ad, 0x15448), (0x86998,), (0x7df7a, 0x7df7b)
CATTAIL, GREEN_CORN, DEAD_CORN = (0xa004215, 0xa00421a, 0xa00421d), (0xea07f,), (0xea07e, 0xe9390)
FERN = 0xf9dc5, 0xf9dc4
FUNGUS, MUSHROOM = (0x2811a,), (0x3c82c, 0x3d3e6)
STUMP, LOG, BRANCHES = (0x5dac9, 0x192b0, 0x15444), (0x607df7c, 0x5cba9), (0x5de9e,)

# --- and what does not ---
GREY_ROCK, RED_STONE = (0x11988a, 0x11987b, 0x11987c, 0x119883), (0x200a53d, 0x200a542, 0x200a543, 0x20094ef)
DARK_RED_ROCK, LAVA, LAVA_BITS = (0x12fc55, 0x12fc57, 0x12fc5c, 0x12fc63), (0x120f34, 0x120f36, 0x120f3b, 0x120f42), (0x120f46, 0x120f3f)
PALE_ROCK, LIMESTONE = (0x70020e6, 0x70020db), (0xe9b62, 0xe9b63, 0xe9b65)
COAL_ROCK, DRIFT = (0x70019c5, 0x70019c8, 0x70019b6), (0x144789, 0x14478a, 0x14478b)
SPOIL, RED_SPOIL = (0x119895, 0x119897, 0x119898), (0x12fc69, 0x12fc6b)
HOUSE_RUBBLE, CHIMNEY = (0x41384, 0x41385, 0x41386, 0x41387), (0x60155b8,)
CITY_RUBBLE, SLABS, RUIN = (0xa31, 0xa33, 0x6038a3a), (0xa39, 0xa3a, 0x15043, 0x317b6, 0x317a6), (0x606e78d, 0x606f8f5, 0xa38)

# Pieces of cliff, the large ones and last the small one, for the walls that are too steep to show the ground (cliffs.py).
RED_CLIFF, CANYON_CLIFF = (0x12fc51, 0x12fc52, 0x12fc53, 0x12fc54), (0x20094fa, 0x20094f9, 0x20094f8, 0x20094f7)
BROWN_CLIFF, BLACK_CLIFF = (0x11988e, 0x11988d, 0x11988c, 0x11988b), (0x120f30, 0x120f31, 0x120f32, 0x120f33)
GREY_CLIFF, PALE_CLIFF = (0x6036f49, 0x603a769, 0x603c8b5, 0x6035a60), (0x144ba4, 0x144ba5, 0x144ba6, 0x11988b)
MOSSY_CLIFF = 0xa00b2a5, 0xa00b2ac, 0xa00b2ad, 0xa00b2b1


class Growth(NamedTuple):
    """One kind of thing that stands in a land, and where."""
    models: tuple
    apart: float                                # between one and the next, where they stand
    share: float                                # of the land that they take
    size: tuple = (.8, 1.25)
    where: str = 'groves'
    near: float = 560                           # from the middle of a road to the first one
    row: float = 0                              # planted in rows so far apart
    fallen: float | None = None                 # lies with its top towards this bearing
    rock: bool = False
    low: bool = False                           # hides nothing from somebody in a truck
    far: float = 1100                           # as far from a road it stands as thick as beside it
    thins: float = 2400                         # and so much further out nobody makes out a low plant at all


def wood(trees, apart, share, size=(.9, 1.3), **more): return Growth(trees, apart, share, size, **more)
def brush(plants, apart, share, size=(.75, 1.3), where='clumps', near=470): return Growth(plants, apart, share, size, where, near, low=True)
def wash(plants, apart, share, size=(.9, 1.4), near=520): return Growth(plants, apart, share, size, 'hollows', near, low=True)
def rocks(models, apart, share, size=(.6, 2.2), where='stones', near=900): return Growth(models, apart, share, size, where, near, rock=True)
def rows(plants, apart, row, share, size=(.8, 1.1), near=560, low=True): return Growth(plants, apart, share, size, 'fields', near, row=row, low=low)


class Land(NamedTuple):
    name: str
    tile: float                                 # where it begins for somebody who goes south. It ends where the next one does
    soil: int
    second: tuple                               # another texture, where it lies, and how much of the land it takes
    cover: tuple                                # the same for what grows on the ground or lies under the trees
    tint: tuple                                 # the colour over the soil
    other: tuple                                # and over the second texture. Several: beds of rock, one on top of the other
    plants: tuple
    grass: tuple = ()                           # what grows on the cover by itself. Nothing does on rock, dunes or ash
    bed: float = 210                            # how thick each bed is
    flood: float = 0                            # how much of the open ground lies under shallow water, and what grows there stands in it
    crag: tuple = BROWN_CLIFF                   # the stone of its walls
    sheer: bool = False                         # its walls are meant to be there. In the other lands they lie down to a slope

    @property
    def scrub(self):
        """What grows beside a house or along a yard here."""
        return [model for growth in self.plants if growth.low for model in growth.models]

    @property
    def fringe(self):
        """Small growth right beside the road, where the rain runs off it."""
        return brush(tuple(dict.fromkeys(self.scrub)) or TUMBLEWEED, 235, .42, (.45, .95), near=400)._replace(far=800, thins=420)


LANDS = (
    (   # 1 Sandy Valley
        Land('the red fan', 84, RED_ROCK, (RED_EARTH, 'patches', .3), (SCRUB, 'hollows', .2), (236, 196, 170), (246, 204, 176),
             (brush(AGAVE, 360, .16), brush(TUMBLEWEED, 420, .12),
              brush(CREOSOTE, 320, .26), brush(YUCCA, 300, .14), rocks(RED_STONE, 760, .2, (.4, 1.4))), SPARSE, crag=RED_CLIFF),
        Land('the dry lake', 63, CRACKED, (PALE_SAND, 'streaks', .16), (GRAVEL, 'patches', .06), (255, 252, 240), (250, 236, 214),
             (brush(DEAD_CACTUS, 420, .03), rocks(PALE_ROCK, 1300, .08, (.3, .8)))),
        Land('the Joshua tree forest', 45, PALE_SAND, (DIRT, 'patches', .35), (STRAW, 'clumps', .45), (226, 200, 156), (230, 210, 174),
             (wood(JOSHUA, 560, .6, (.95, 1.9)), brush(SAGE, 290, .2), brush(YUCCA, 340, .12)), DRY_GRASS),
        Land('the burnt flat', 18.5, CINDER, (BLACK, 'patches', .35), (GREY_ASH, 'streaks', .12), (176, 168, 166), (190, 176, 170),
             (wood(BURNT_CEDAR, 430, .12, (.4, .75)), brush(DEAD_CACTUS, 330, .2), rocks(LAVA, 800, .2, (.5, 1.5)))),
        Land('the cactus garden', -4, YELLOW, (OCHRE, 'patches', .35), (GRAVEL, 'hollows', .2), (244, 210, 160), (240, 198, 150),
             (brush(CACTUS, 260, .3, (.9, 1.7)), brush(AGAVE, 320, .14), wash(GOLD_BUSH, 400, .25), rocks(DARK_RED_ROCK, 860, .16)), SPARSE),
        Land('the sand sea', -33, YELLOW, (PALE_SAND, 'streaks', .45), (CRACKED, 'hollows', .2), (255, 240, 206), (255, 244, 218),
             (brush(GOLD_BUSH, 420, .1), brush(TUMBLEWEED, 600, .1))),
        Land('the juniper rocks', -56, RED_EARTH, (RED_ROCK, 'steep', .4), (ROOTS, 'clumps', .3), (250, 210, 186), (246, 194, 164),
             (wood(JUNIPER, 560, .42, (.55, 1.)), brush(SAGE, 300, .2), rocks(RED_STONE, 760, .3, (.6, 2.2))), SPARSE, crag=RED_CLIFF),
    ), (  # 2 The Colorado
        Land('the red canyon', 88, RED_ROCK, (RED_EARTH, 'beds', .45), (GRAVEL, 'hollows', .2), (246, 190, 158),
             ((250, 184, 150), (222, 142, 118), (250, 210, 178), (230, 156, 128)),
             (brush(YUCCA, 320, .2), brush(GOLD_BUSH, 340, .18),
              brush(SAGE, 360, .14), wood(LOW_JUNIPER, 560, .14, (.8, 1.4)), rocks(RED_STONE, 700, .36, (.6, 2.6))), crag=CANYON_CLIFF, sheer=True),
        Land('the lava field', 57, BLACK, (CINDER, 'patches', .45), (TAR, 'streaks', .2), (210, 204, 214), (176, 172, 184),
             (rocks(LAVA, 540, .44, (.5, 1.9), near=700), wood(LAVA_BITS, 560, .25), brush(DEAD_CACTUS, 420, .1)), crag=BLACK_CLIFF),
        Land('the cottonwood wash', 35, WET_SAND, (GRAVEL, 'hollows', .35), (STRAW, 'clumps', .4), (255, 240, 206), (255, 246, 226),
             (wood(COTTONWOOD, 520, .4, (1.7, 2.8)), wood(AMBER, 760, .2, (1.6, 2.5)), brush(LEAFY_YELLOW, 330, .18)), PALE_GRASS),
        Land('the yellow hills', 3, WASTE, (OCHRE, 'steep', .3), (STRAW, 'patches', .55), (250, 226, 164), (250, 208, 150),
             (brush(GOLD_BUSH, 270, .3), brush(YUCCA, 340, .16), rocks(DARK_RED_ROCK, 900, .14)), DRY_GRASS),
        Land('the bleached shore', -24.5, FROST, (CRACKED, 'hollows', .4), (GREY_ASH, 'streaks', .2), (255, 252, 244), (255, 246, 228),
             (wood(DEAD_SASSAFRAS, 470, .12, (.5, .9)), brush(DEAD_CACTUS, 420, .08), rocks(PALE_ROCK, 900, .18)), crag=PALE_CLIFF),
        Land('the juniper rim', -42, RED_EARTH, (BRICK, 'steep', .4), (ROOTS, 'clumps', .4), (240, 176, 160), (230, 162, 150),
             (wood(JUNIPER, 520, .58, (.6, 1.1)), brush(SAGE, 320, .16), rocks(RED_STONE, 860, .24)), SPARSE, crag=CANYON_CLIFF),
        Land('the sage table', -63, BLUE_CLAY, (DIRT, 'patches', .35), (SCRUB, 'clumps', .4), (230, 234, 210), (226, 224, 202),
             (brush(SAGE, 255, .39, (.9, 1.5)), brush(CREOSOTE, 420, .16), wood(LOW_JUNIPER, 620, .08)), PALE_GRASS),
    ), (  # 3 The High Desert
        Land('the grey sage', 96, DIRT, (BLUE_CLAY, 'patches', .3), (SCRUB, 'clumps', .4), (216, 218, 194), (216, 226, 206),
             (brush(SAGE, 245, .39, (.9, 1.5)), wood(LOW_JUNIPER, 560, .16), rocks(GREY_ROCK, 1000, .12)), PALE_GRASS),
        Land('the white dunes', 77, GYPSUM, (FROST, 'streaks', .3), (GREY_ASH, 'hollows', .08), (200, 197, 190), (196, 194, 192),
             (brush(YUCCA, 420, .07, (.8, 1.2)), wood(DRIFT, 900, .16, (.8, 1.8)))),
        Land('the painted desert', 50, LIME, (RED_ROCK, 'beds', .5), (GREY_ASH, 'hollows', .15), (240, 196, 180),
             ((240, 166, 150), (206, 198, 206), (246, 214, 196), (200, 142, 140)),
             (brush(GOLD_BUSH, 420, .14), brush(TUMBLEWEED, 480, .12),
              brush(DEAD_CACTUS, 480, .06), rocks(DARK_RED_ROCK, 1000, .16)), bed=170, crag=RED_CLIFF),
        Land('the burnt pinyon wood', 25, BLACK, (GREY_ASH, 'patches', .3), (CINDER, 'streaks', .3), (196, 188, 184), (186, 182, 180),
             (wood(BURNT_CEDAR, 500, .58, (.45, .95)), wood(STUMP, 700, .2), brush(DEAD_CACTUS, 480, .1))),
        Land('the rabbitbrush flats', -2, RED_EARTH, (OCHRE, 'patches', .4), (STRAW, 'clumps', .4), (250, 208, 166), (250, 216, 166),
             (brush(GOLD_BUSH, 255, .42, (.8, 1.3)), brush(AGAVE, 420, .1), rocks(RED_STONE, 1000, .1)), PALE_GRASS, crag=RED_CLIFF, sheer=True),
        Land('the blue clay', -23.5, BLUE_CLAY, (ASH, 'beds', .45), (GREY_SAND, 'hollows', .15), (228, 234, 244),
             ((222, 230, 246), (184, 190, 206), (244, 240, 236), (198, 194, 210)),
             (brush(SAGE, 520, .06), wood(LOG, 560, .1, (.4, .9)), rocks(SPOIL, 1000, .12, (.3, .7))), bed=190, crag=PALE_CLIFF),
        Land('the juniper wood', -46, LITTER, (ROOTS, 'patches', .35), (RED_EARTH, 'steep', .25), (226, 200, 168), (212, 194, 162),
             (wood(JUNIPER, 520, .72, (.7, 1.25)), wood(DEAD_SASSAFRAS, 560, .14, (.8, 1.2)), brush(SAGE, 380, .14)), SPARSE),
        Land('the short grass', -71, WASTE, (PALE_SAND, 'streaks', .12), (STRAW, 'patches', .7), (255, 234, 180), (255, 230, 186),
             (brush(STRAW_BUSH, 300, .2), wood(DEAD_TREE, 520, .08),
              brush(GOLD_BUSH, 420, .12), brush(SAGE, 340, .14), brush(YUCCA, 460, .08)), PALE_GRASS),
    ), (  # 4 The High Plains
        Land('the gold grass', 100, WASTE, (YELLOW, 'streaks', .25), (STRAW, 'patches', .75), (255, 226, 158), (255, 226, 168),
             (brush(GOLD_BUSH, 320, .22), brush(STRAW_BUSH, 300, .24, (.4, .8))), DRY_GRASS),
        Land('the oil flats', 69, DARK_MUD, (TAR, 'patches', .35), (CRACKED, 'hollows', .14), (200, 192, 186), (194, 190, 192),
             (brush(DEAD_CACTUS, 420, .1), wood(DEAD_TREE, 430, .07, (.7, 1.1)), brush(TUMBLEWEED, 600, .12))),
        Land('the dust bowl', 47, PALE_SAND, (YELLOW, 'streaks', .45), (CRACKED, 'hollows', .2), (250, 228, 194), (250, 236, 202),
             (wood(DEAD_TREE, 430, .05, (.6, 1.)), brush(TUMBLEWEED, 420, .16))),
        Land('the dead corn', 20, ROOTS, (LOOSE, 'patches', .3), (STRAW, 'streaks', .25), (244, 218, 182), (236, 212, 178),
             (brush(STRAW_BUSH, 300, .08), rows(DEAD_CORN, 190, 330, .4, (1.05, 1.5)), rows(GREEN_CORN, 175, 310, .04, (1., 1.3)),
              wood(DEAD_TREE, 430, .05)), SPARSE),
        Land('the black prairie', -10, CINDER, (BLACK, 'patches', .35), (ROOTS, 'streaks', .1), (178, 176, 182), (198, 194, 194),
             (wood(BURNT_PINE, 430, .06, (.5, .8)), brush(DEAD_CACTUS, 420, .12), rocks(COAL_ROCK, 1200, .08, (.3, .7)))),
        Land('the poisoned hollow', -42, SLIME, (MUD, 'patches', .25), (MOSS, 'hollows', .3), (249, 244, 151), (249, 238, 161),
             (brush(MUSHROOM, 300, .18, (1.5, 3.4)), brush(FUNGUS, 420, .1, (1., 2.2)), wood(DEAD_SASSAFRAS, 520, .34, (.7, 1.2))), DRY_GRASS),
        Land('the red breaks', -67, RED_ROCK, (RED_EARTH, 'beds', .45), (ROOTS, 'clumps', .25), (244, 200, 172),
             ((244, 190, 164), (222, 156, 134), (244, 208, 184)),
             (brush(GOLD_BUSH, 320, .2),
              wood(CEDAR, 520, .4, (.5, .95)), brush(SAGE, 350, .16), rocks(DARK_RED_ROCK, 860, .16)), SPARSE, 150, crag=RED_CLIFF),
    ), (  # 5 The Ozarks
        Land('the cedar wood', 88, RED_EARTH, (ROOTS, 'patches', .4), (LITTER, 'clumps', .3), (236, 204, 182), (222, 206, 178),
             (wood(BROWN_CEDAR, 510, .74, (.7, 1.25)), wood(BURNT_CEDAR, 760, .2), brush(RUST_BUSH, 380, .14)), SPARSE, crag=GREY_CLIFF),
        Land('the white glades', 62, LIME, (CRACKED, 'patches', .4), (STRAW, 'hollows', .25), (252, 250, 232), (250, 248, 230),
             (wood(CEDAR, 520, .07, (.4, .7)), rocks(LIMESTONE, 860, .24, (.4, 1.1)), brush(GOLD_BUSH, 380, .18)), PALE_GRASS),
        Land('the laid-down wood', 45, WASTE, (LOOSE, 'patches', .4), (LITTER, 'streaks', .3), (222, 206, 190), (212, 200, 182),
             (brush(RUST_BUSH, 320, .12), wood(DEAD_TREE, 530, .6, (1., 1.7), fallen=250.), wood(DEAD_BIRCH, 760, .35, (.6, .9), fallen=250.),
              wood(STUMP, 640, .3)), SPARSE),
        # The ridge before it took the burst. Behind it the trees died on their feet.
        Land('the standing dead', 19, PEAT, (DARK_MUD, 'patches', .35), (LITTER, 'clumps', .35), (178, 169, 159), (171, 166, 156),
             (wood(DEAD_CYPRESS, 560, .7, (.8, 1.25)), wood(DEAD_SASSAFRAS, 520, .5, (1.1, 1.9)), wood(HARDWOOD, 1400, .2, (.8, 1.1)), brush(RUST_BUSH, 420, .1), wood(LOG, 900, .1)),
             SPARSE),
        Land('the yellow bottoms', -8, YELLOW, (MUD, 'hollows', .3), (STRAW, 'clumps', .35), (244, 212, 138), (226, 208, 150),
             (wood(AMBER, 540, .46, (1.8, 3.)), wood(DEAD_BIRCH, 760, .26, (.7, 1.1)), brush(LEAFY_YELLOW, 330, .2)), PALE_GRASS),
        Land('the orchards', -30, LITTER, (OCHRE, 'patches', .3), (STRAW, 'patches', .45), (222, 232, 164), (196, 206, 166),
             (rows(BARE_BROADLEAF, 440, 560, .5, (1., 1.35), 640, low=False), brush(STRAW_BUSH, 300, .16)), PALE_GRASS),
        Land('the clay hills', -47, MUCK, (RUST, 'beds', .45), (OCHRE, 'hollows', .25), (250, 186, 132),
             ((250, 180, 126), (246, 156, 104), (250, 206, 158)),
             (brush(RUST_BUSH, 420, .1), wood(DEAD_TREE, 430, .06), rocks(RED_SPOIL, 1000, .1, (.3, .8))), bed=130),
        Land('the red hollow', -66, LITTER, (MUCK, 'patches', .25), (BRICK, 'clumps', .4), (176, 142, 134), (200, 140, 130),
             (brush(STRAW_BUSH, 320, .18),
              brush(RUST_BUSH, 440, .1), wood(CRIMSON, 520, .64, (1.9, 3.1)), wood(FLAME, 860, .24, (1.7, 2.7)), wood(BRANCHES, 700, .12)), SPARSE, crag=GREY_CLIFF),
    ), (  # 6 The Great Rivers
        Land('the loess banks', 96, YELLOW, (PALE_SAND, 'steep', .35), (STRAW, 'clumps', .45), (250, 230, 184), (252, 236, 194),
             (wood(FLAME, 620, .22, (1.7, 2.7)), brush(GOLD_BUSH, 340, .2)), PALE_GRASS, crag=GREY_CLIFF),
        Land('the mud flats', 70, CRACKED, (MUD, 'hollows', .45), (WET_SAND, 'streaks', .2), (182, 182, 182), (169, 167, 164),
             (wood(LOG, 620, .08, (.5, .9)), wood(BRANCHES, 700, .1), brush(CATTAIL, 300, .06)), flood=.28),
        Land('the drowned wood', 45, DARK_MUD, (PEAT, 'patches', .4), (MOSS, 'hollows', .2), (210, 210, 192), (216, 212, 194),
             (brush(CATTAIL, 300, .1), wood(DEAD_CYPRESS, 530, .66, (.8, 1.3)), wood(SWAMP_TREE, 860, .26, (.7, 1.)), wood(STUMP, 760, .16)),
             MARSH_GRASS, flood=.55),
        Land('the reed marsh', 19, SLIME, (WET_SAND, 'streaks', .25), (MOSS, 'hollows', .55), (160, 179, 120), (171, 181, 141),
             (brush(CATTAIL, 240, .42, (1., 1.6)), brush(STRAW_BUSH, 340, .1)), REEDS, flood=.75),
        Land('the cotton fields', -8, RED_EARTH, (MUCK, 'patches', .4), (ROOTS, 'streaks', .25), (255, 178, 144), (255, 166, 130),
             (brush(STRAW_BUSH, 320, .1), rows(LEAFY_PALE, 260, 460, .36, (.34, .5)), wood(DEAD_TREE, 430, .05)), SPARSE),
        Land('the yellow ponds', -29, YELLOW, (SLIME, 'hollows', .3), (CRACKED, 'patches', .25), (246, 246, 160), (232, 240, 150),
             (wood(DEAD_BIRCH, 480, .2, (.5, .9)), brush(MUSHROOM, 320, .1, (1.4, 2.6)))),
        Land('the sandbars', -47, GREY_SAND, (PALE_SAND, 'streaks', .4), (WET_SAND, 'hollows', .2), (255, 252, 244), (255, 246, 226),
             (brush(STRAW_BUSH, 300, .16),
              wood(LOG, 560, .1, (.4, .8)), brush(LEAFY_PALE, 420, .1), wood(BRANCHES, 620, .1))),
        Land('the strangled bluffs', -70, ROOTS, (DARK_MUD, 'hollows', .25), (LITTER, 'clumps', .45), (196, 180, 150), (190, 176, 156),
             (brush(STRAW_BUSH, 300, .2),
              wood(SWAMP_TREE, 760, .36, (.7, 1.)), wood(DEAD_SASSAFRAS, 500, .62, (1., 1.7)), brush(RUST_BUSH, 360, .2), wood(BRANCHES, 700, .12)), SPARSE, crag=GREY_CLIFF),
    ), (  # 7 Coal Country
        # The one green place on the whole road. The burst went over this hollow, and its springs come from deep in the mountain.
        Land('the laurel hollow', 100, PEAT, (DARK_MUD, 'patches', .35), (MOSS, 'clumps', .4), (232, 232, 200), (224, 228, 198),
             (brush(LEAFY_PALE, 300, .24), wood(LOG, 700, .14), rocks(GREY_ROCK, 900, .14),
              wood(SASSAFRAS, 560, .7, (.9, 1.35)), wood(CYPRESS, 760, .3, (.8, 1.2)), brush(FERN, 380, .25)), GREEN_GRASS, crag=MOSSY_CLIFF),
        Land('the ash slopes', 78, ASH, (FROST, 'streaks', .3), (CINDER, 'hollows', .14), (204, 204, 210), (212, 212, 218),
             (brush(TUMBLEWEED, 380, .16), wood(STUMP, 560, .16), wood(BRANCHES, 620, .14),
              wood(DEAD_BIRCH, 480, .2, (.5, .9)), brush(DEAD_CACTUS, 520, .05), rocks(COAL_ROCK, 1000, .12, (.3, .8)))),
        Land('the coal fields', 55, BLACK, (TAR, 'beds', .5), (CINDER, 'patches', .2), (220, 220, 230),
             ((214, 214, 226), (150, 150, 162), (240, 236, 236)),
             (brush(TUMBLEWEED, 620, .06), rocks(COAL_ROCK, 640, .36, (.4, 1.3)), wood(STUMP, 560, .1)), bed=170, crag=BLACK_CLIFF),
        Land('the rust creek', 34, RUST, (MUCK, 'hollows', .4), (YELLOW, 'streaks', .12), (246, 190, 134), (246, 170, 110),
             (wood(DEAD_SASSAFRAS, 500, .22, (.7, 1.2)), brush(RUST_BUSH, 380, .14), rocks(SPOIL, 900, .16, (.3, .9))), crag=RED_CLIFF, sheer=True),
        Land('the birch wood', 8.5, ROOTS, (LITTER, 'hollows', .2), (STRAW, 'clumps', .45), (232, 226, 180), (224, 226, 176),
             (wood(DEAD_BIRCH, 490, .66, (.7, 1.15)), wood(COTTONWOOD, 620, .34, (1.7, 2.8)), brush(LEAFY_YELLOW, 380, .16)), PALE_GRASS),
        Land('the red dog', -10, BRICK, (RED_ROCK, 'streaks', .4), (CINDER, 'patches', .25), (255, 167, 141), (255, 160, 134),
             (brush(RUST_BUSH, 340, .2), wood(BRANCHES, 640, .12),
              wood(DEAD_TREE, 430, .05), rocks(DARK_RED_ROCK, 800, .26, (.5, 1.6)), brush(TUMBLEWEED, 620, .06))),
        Land('the stripped benches', -33, LIME, (WASTE, 'beds', .45), (OCHRE, 'hollows', .2), (250, 236, 204),
             ((250, 230, 188), (202, 190, 174), (252, 244, 218), (226, 198, 158)),
             (brush(STRAW_BUSH, 300, .22), wood(DEAD_TREE, 520, .1),
              rocks(SPOIL, 860, .2, (.4, 1.2)), brush(GOLD_BUSH, 460, .12), wood(STUMP, 560, .1)), SPARSE, 190),
        Land('the autumn mountain', -67, LITTER, (ROOTS, 'patches', .3), (BRICK, 'clumps', .35), (232, 200, 166), (244, 184, 144),
             (brush(LEAFY_YELLOW, 320, .22), wood(LOG, 700, .14),
              brush(RUST_BUSH, 440, .1), wood(FLAME, 540, .58, (1.9, 3.1)), wood(AMBER, 700, .36, (1.8, 2.8)), wood(BRANCHES, 700, .1)), SPARSE, crag=GREY_CLIFF),
    ), (  # 8 The Capital Fringe
        Land('the grey wood', 88, LITTER, (DARK_MUD, 'hollows', .25), (ROOTS, 'clumps', .35), (222, 214, 200), (214, 206, 192),
             (brush(RUST_BUSH, 320, .2), wood(LOG, 700, .14),
              wood(DEAD_BIRCH, 470, .68, (.75, 1.2)), wood(HARDWOOD, 1300, .3, (.8, 1.1)), wood(BRANCHES, 700, .16),
              brush(STRAW_BUSH, 400, .1, (.5, .9))), SPARSE, crag=GREY_CLIFF),
        Land('the pale lots', 67, DIRT, (CRACKED, 'patches', .35), (STRAW, 'clumps', .3), (244, 238, 220), (250, 242, 222),
             (brush(LEAFY_PALE, 320, .18), wood(BARE_BROADLEAF, 900, .2, (1., 1.5)),
              brush(STRAW_BUSH, 280, .2), rocks(HOUSE_RUBBLE, 760, .3, (.8, 1.4)), rocks(SLABS, 620, .26, (.7, 1.2), where='patches'),
              wood(CHIMNEY, 1500, .2, (.9, 1.1))), PALE_GRASS),
        Land('the burnt park', 34.5, BLACK, (GREY_ASH, 'patches', .3), (CINDER, 'streaks', .3), (206, 200, 196), (190, 186, 184),
             (wood(LOG, 640, .16), brush(TUMBLEWEED, 380, .14),
              wood(BURNT_PINE, 500, .62, (.6, 1.1)), wood(STUMP, 640, .2), brush(RUST_BUSH, 480, .08), wood(BRANCHES, 760, .12)), crag=BLACK_CLIFF, sheer=True),
        Land('the dead lawns', 6, WASTE, (DIRT, 'patches', .2), (STRAW, 'patches', .7), (255, 236, 176), (244, 232, 196),
             (brush(LEAFY_PALE, 320, .18),
              rows(BARE_BROADLEAF, 760, 1500, .5, (1.5, 2.3), 700, low=False), brush(STRAW_BUSH, 290, .12),
              rocks(HOUSE_RUBBLE, 900, .16, (.7, 1.1))), PALE_GRASS, crag=GREY_CLIFF),
        Land('the trench ground', -13, MUCK, (DARK_MUD, 'patches', .45), (MUD, 'streaks', .25), (150, 146, 148), (142, 140, 146),
             (brush(STRAW_BUSH, 300, .16), wood(BRANCHES, 560, .2), rocks(HOUSE_RUBBLE, 900, .16, (.6, 1.)),
              brush(TUMBLEWEED, 520, .08), wood(STUMP, 560, .3, (.8, 1.5)), wood(DEAD_TREE, 430, .1, (.6, 1.)))),
        Land('the red maples', -36, LITTER, (STRAW, 'patches', .25), (BRICK, 'clumps', .45), (255, 200, 152), (255, 170, 128),
             (brush(RUST_BUSH, 320, .2), wood(BRANCHES, 640, .14), wood(LOG, 700, .12),
              wood(CRIMSON, 540, .54, (1.9, 3.1)), brush(STRAW_BUSH, 320, .12)), PALE_GRASS),
        Land('the grey rubble', -54, ASH, (RUBBLE, 'patches', .42), (GREY_SAND, 'streaks', .2), (238, 236, 232), (224, 220, 218),
             (wood(DEAD_TREE, 520, .12), brush(TUMBLEWEED, 380, .12), rocks(HOUSE_RUBBLE, 760, .22, (.7, 1.2)),
              brush(STRAW_BUSH, 340, .08), rocks(CITY_RUBBLE, 720, .36, (.7, 1.3)), rocks(SLABS, 520, .34, (.8, 1.7), where='patches'),
              rocks(RUIN, 1700, .3, (.8, 1.2), where='patches'))),
        Land('the scorched gate', -73, TAR, (BLACK, 'patches', .35), (GREY_ASH, 'streaks', .18), (214, 210, 212), (206, 198, 196),
             (rocks(HOUSE_RUBBLE, 800, .22, (.7, 1.2)), wood(STUMP, 560, .14), brush(TUMBLEWEED, 400, .14),
              brush(DEAD_CACTUS, 480, .06), rocks(CITY_RUBBLE, 860, .3, (.6, 1.2)), rocks(SLABS, 600, .26, (.7, 1.5), where='patches'),
              wood(BURNT_PINE, 470, .1, (.5, .8))), crag=GREY_CLIFF),
    ),
)

TEXTURES = sorted({texture for lands in LANDS for land in lands for texture in (land.soil, land.second[0], land.cover[0])})
# The games hang grass on some of these textures. Ours are the same pictures without it, so nothing grows through a porch.
TWIN = {texture: TWINS + n for n, texture in enumerate(TEXTURES)}
MEADOWS = sorted({(land.cover[0], land.grass) for lands in LANDS for land in lands if land.grass})
MEADOW = {meadow: GROWING + n for n, meadow in enumerate(MEADOWS)}


def soils(files):
    """The records of our ground: the games' own textures, each once without grass and, if the engine may grow it, once with."""
    found = {number: (source, dict(fields)) for source in files for number, fields in source.named(b'LTEX') if number in TWIN}
    out = bytearray()
    def ground(number, texture, name, grass=()):
        source, fields = found[texture]
        out.extend(rec('LTEX', number, sub('EDID', name) + sub('TNAM', source.form(fields[b'TNAM'])) + sub('HNAM', fields[b'HNAM']) +
                       sub('SNAM', fields[b'SNAM']) + b''.join(sub('GNAM', number.to_bytes(4, 'little')) for number in grass)))
    for texture, number in TWIN.items():
        ground(number, texture, f'FCWGround{texture:07X}')
    if GRASS:
        for n, ((texture, grass), number) in enumerate(MEADOW.items()):
            ground(number, texture, f'FCWMeadow{n}', grass)
    return bytes(out)


def cloud(r, shape, seed, *layers):
    """Noise with the same spread everywhere: (how strong, how wide, how deep) for each layer of it."""
    clouds = bands(shape, 100003 * r.seed + seed)
    field = sum(strong * clouds(wide, deep) for strong, wide, deep in layers)
    return field / field.std()


def weights(surface, shape):
    """How much each land of a stretch has of every point. Together they have all of it."""
    r = surface.r
    # Far from the road the edges swing out further. Near it they keep to the scenes that belong to a land.
    swing = 900 + 1900 * fade((surface.onroad - 1500) / 7000)
    wander = swing * cloud(r, shape, 1, (1, 7600, 6000)) + 820 * cloud(r, shape, 2, (1, 2900, 2300), (.6, 900, 760))
    along = -surface.axis[:, None] + wander
    frayed = .22 * cloud(r, shape, 3, (1, 620, 560), (.7, 270, 250))
    rng = np.random.default_rng(r.seed * 29 + 7)
    begun = [np.ones(shape, 'f4')]
    for land in LANDS[r.number - 1][1:]:
        into = (along + 1024 * land.tile) / rng.uniform(*EDGE) + .5
        mixed = 4 * np.clip(into, 0, 1) * (1 - np.clip(into, 0, 1))
        begun.append(fade(into + frayed * mixed).astype('f4'))
    return [begun[n] * (1 - begun[n + 1]) if n + 1 < len(begun) else begun[n] for n in range(len(begun))]


def sheer(surface, shape):
    """Where a wall beside the road is meant to be one."""
    return sum(weight * land.sheer for land, weight in zip(LANDS[surface.r.number - 1], weights(surface, shape))) > .35


def flood(surface, bed):
    """Lets the river into the low ground beside the road: wide and shallow, with banks that one can walk and drive out of.

    No road, yard or scene gets wet feet, and no hill is cut down for it.
    """
    r = surface.r
    if not any(land.flood for land in LANDS[r.number - 1]):
        return
    gorge = fade((np.abs(surface.axis[:, None] - r.bridge) - 4600) / 1800)          # the river has its own bed under the bridge
    for n, (land, weight) in enumerate(zip(LANDS[r.number - 1], weights(surface, bed.shape))):
        if not land.flood:
            continue
        field = cloud(r, bed.shape, 5000 + n, (1, 6200, 5200), (.35, 2600, 2400))
        pool = fade((field - np.quantile(field[::3, ::3], 1 - land.flood)) / 1.3 + .5)
        room = fade((np.minimum(surface.onroad - 760, np.minimum(surface.parcel, surface.lots) - 200)) / BANK)
        low = fade((r.water + 900 - blurred(bed, 3)) / 600)
        floor = r.water - SHALLOW * (.75 + .25 * np.clip(field, -1, 1))
        # The bank aims deeper than the floor, so that the water begins well up on it and the floor is wide.
        wet = np.maximum(bed + np.minimum(0, floor - 240 - bed) * pool * room * low * gorge * fade(blurred(weight, 7) * 1.4), floor)
        np.minimum(bed, wet, out=bed)


class Country:
    """Where the lands of one stretch lie, and what their ground looks like at every point of it."""

    def __init__(self, surface):
        self.t, self.lands = surface, LANDS[surface.r.number - 1]
        self.shape = surface.heights.shape
        self.high = surface.heights.astype('f4') * 8
        self.weights = weights(surface, self.shape)
        # Behind the arch the road is inside the mountain, and nothing of it shows in what lies on top.
        off = surface.onroad + 1500 * overhead(surface.r, surface.axis[:, None])
        self.wild = fade((off - 290) / 130) * fade(surface.parcel / 370) * fade(surface.lots / 370)
        self.beside = fade((1500 - off) / 800)

    def where(self, kind, share, seed):
        """A mask over the stretch that takes about so much of the ground, in the shape that belongs to the kind."""
        rough = cloud(self.t.r, self.shape, seed, (1, 900, 840), (.6, 330, 300))
        if kind in ('patches', 'groves'):
            field = cloud(self.t.r, self.shape, seed + 1, (1, 2700, 2500), (.5, 1000, 940)) + .3 * rough
        elif kind == 'clumps':
            field = cloud(self.t.r, self.shape, seed + 1, (1, 760, 700), (.7, 2600, 2400)) + .25 * rough
        elif kind == 'streaks':                 # the wind blows across the road, and somewhat down it
            field = cloud(self.t.r, self.shape, seed + 1, (1, 5200, 1150), (.45, 2100, 520))
            rows, columns = np.indices(self.shape)
            field = field[(rows + columns // 3) % self.shape[0], columns] + .35 * rough
        elif kind == 'hollows':                 # where the water goes
            field = blurred(self.high, 9) - self.high
            field = field / field.std() + .55 * rough
        elif kind == 'steep':
            field = np.hypot(*np.gradient(self.high, 128))
            field = field / field.std() + .4 * rough
        elif kind == 'beds':                    # bare rock on every slope
            field = np.hypot(*np.gradient(self.high, 128))
            field = field / field.std() + .8 * cloud(self.t.r, self.shape, seed + 1, (1, 2700, 2500))
        elif kind == 'stones':
            field = cloud(self.t.r, self.shape, seed + 1, (1, 4200, 3900), (.9, 1300, 1200))
        elif kind == 'fields':                  # squares of land, some of them planted
            rows, columns = np.indices(self.shape)
            lots = np.random.default_rng(seed + self.t.r.seed).random((self.shape[0] // 40 + 1, self.shape[1] // 26 + 1))
            return ((lots[rows // 40, columns // 26] < share) & (rows % 40 > 2) & (columns % 26 > 2)).astype('f4')
        else:
            raise ValueError(kind)
        edge = np.quantile(field[::3, ::3], 1 - share)
        return fade((field - edge) / (1.5 if kind in HARD else 2.3) + .5).astype('f4')

    def paint(self, shade, paved, burnt):
        """The share of every texture, and the colour over them all. What is ``paved`` keeps the colour of the stretch."""
        self.shares = {}
        colour = np.zeros((*self.shape, 3), 'f4')
        for n, (land, weight) in enumerate(zip(self.lands, self.weights)):
            seed = 1000 * n
            second = self.where(land.second[1], land.second[2], seed + 10)
            cover = self.where(land.cover[1], land.cover[2], seed + 20)
            if land.grass:                      # water runs off a road, so its two sides are the greenest of the land
                cover = np.maximum(cover, self.beside * fade(.75 + .5 * cloud(self.t.r, self.shape, seed + 40, (1, 620, 900), (.5, 260, 300))))
            cover = cover * (1 - burnt)
            growing = cover * self.wild if GRASS and land.grass else 0 * cover
            for number, share in ((TWIN[land.soil], (1 - second) * (1 - cover)), (TWIN[land.second[0]], second * (1 - cover)),
                                  (TWIN[land.cover[0]], cover - growing), (MEADOW.get((land.cover[0], land.grass)), growing)):
                if share.any():
                    self.shares[number] = self.shares.get(number, 0) + weight * share
            over = self.strata(land, seed) if isinstance(land.other[0], tuple) else np.array(land.other, 'f4')
            colour += weight[..., None] * (np.array(land.tint, 'f4') + second[..., None] * (over - np.array(land.tint, 'f4')))
        colour *= LIGHT[self.t.r.number - 1]
        road = np.array(ROAD[self.t.r.number - 1], 'f4')
        colour += paved[..., None] * (road - colour)
        return np.clip(shade[..., None] * colour, 24, 255)

    def strata(self, land, seed):
        """Beds of rock: each has its colour and keeps its height along a whole slope, with a little sag."""
        level = (self.high + 60 * cloud(self.t.r, self.shape, seed + 30, (1, 3000, 2800), (.3, 700, 650))) / land.bed
        colours = np.array(land.other, 'f4')
        below = np.floor(level).astype(int)
        mix = fade((level - below - .62) / .38)[..., None]
        return colours[below % len(colours)] * (1 - mix) + colours[(below + 1) % len(colours)] * mix

    def too_many(self, window, paved):
        """The soils of a quarter cell beyond what the game can lay there, those with least of it."""
        here = {number: share[window].max() for number, share in self.shares.items()}
        seen = sorted((most, number) for number, most in here.items() if most > FAINT)
        return [number for _, number in seen[:max(0, len(seen) - (MOST + 1 - paved))]]

    def settle(self, paved, *others):
        """Takes the soils that are too many out of each quarter cell, on its rim too, so that its neighbours run out of them there.

        What lies there instead is the soil that has most of the spot, or else of the quarter. ``others`` are more shares, which change alike.
        ``paved`` says how many kinds of road a window of the land has.
        """
        rows, columns = ((size - 3) // 16 for size in next(iter(self.shares.values())).shape)
        windows = [np.s_[1 + 16 * j:18 + 16 * j, 1 + 16 * i:18 + 16 * i] for j in range(rows) for i in range(columns)]
        roads = [paved(window) for window in windows]
        for _ in range(PASSES):
            changed = False
            for window, lanes in zip(windows, roads):
                for number in self.too_many(window, lanes):
                    changed = True
                    for shares in (self.shares, *others):
                        kept = [one for one in sorted(shares) if one != number and shares[one][window].max() > FAINT]
                        if not kept or number not in shares:
                            continue
                        stand = np.stack([shares[one][window] + 1e-3 * shares[one][window].mean() for one in kept])
                        heir, left = stand.argmax(0), shares[number][window].copy()
                        shares[number][window] = 0
                        for n, one in enumerate(kept):
                            shares[one][window] += left * (heir == n)
            if not changed:
                return
        raise ValueError('The soils of the land do not settle')

    def quarter(self, window, paved):
        """(texture, how far it covers what lies under it) for a quarter cell, from the bottom up.

        The textures lie in the same order everywhere. So the two sides of a seam come out alike.
        """
        here = [(number, share[window]) for number, share in sorted(self.shares.items()) if share[window].max() > FAINT]
        if self.too_many(window, paved):
            raise ValueError('More soils than the game can lay in a quarter cell')
        total, layers = 0, []
        for number, share in here:
            total = total + share
            layers.append((number, share / np.maximum(total, 1e-6)))
        return layers

    def at(self, x, y):
        """The land that has most of a spot."""
        return self.lands[int(np.argmax([self.t.at(weight, x, y) for weight in self.weights]))]


# The colour over the roads, yards and streets of each stretch.
ROAD = (251, 236, 212), (247, 218, 201), (248, 234, 215), (241, 233, 209), (214, 231, 223), (224, 230, 229), (215, 223, 233), (228, 223, 216)


def blurred(field, reach):
    """The mean of everything within so many points, along both ways."""
    for axis in (0, 1):
        padded = np.concatenate([np.repeat(np.take(field, [0], axis), reach + 1, axis), field, np.repeat(np.take(field, [-1], axis), reach, axis)], axis)
        sums = np.cumsum(padded, axis, dtype='f8')
        size = field.shape[axis]
        field = (np.take(sums, range(2 * reach + 1, 2 * reach + 1 + size), axis) - np.take(sums, range(size), axis)) / (2 * reach + 1)
    return field


def views(surface):
    """Where nothing tall may stand: between a road and each of its scenes, and along the road on both sides of one that is over it."""
    shut = np.zeros(surface.heights.shape, bool)
    x = surface.x0 + 128 * (np.arange(shut.shape[1]) - 1)[None, :]
    y = surface.axis[:, None]
    for spot, px, py, turn in surface.stages:
        line = (surface.branch if spot.low else surface.main)[:, None]
        far = abs(px - surface.route(py, spot.low)[0])
        if not spot.off:
            shut |= (np.abs(y - py) < 4500) & (np.abs(x - line) < 1150)
            continue
        side = math.copysign(1, px - surface.route(py, spot.low)[0])
        way = (x - line) * side / far                          # 0 at the road, 1 at the scene
        wide = min(5200, spot.room + 1.4 * far)
        shut |= (way > 0) & (way < 1) & (np.abs(y - py) < wide + (spot.room - wide) * np.clip(way, 0, 1))
    return shut
