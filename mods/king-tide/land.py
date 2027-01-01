"""King Tide, the land: writes the plugin and everything of it that stands still. The story runs in data/nvse.

python land.py <mod folder> [morning]        with the early morning instead of the night of the story
Animals are written into the same folder by animals/write.py, sounds by kit/sounds.py, materials by kit/surfaces.py.
"""
import shutil
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE / 'things'), str(HERE / 'animals'), str(HERE.parent / 'squad')]
import airboat
import city
import company
import deco
import plastic
import records as animals
import street
import doors
import outskirts
import row
import squad
import swampland
import talk
import valet
from kit import nif, nights, theirs
from kit.building import FOLDER, Build, turn
from kit.creature import family
from kit.models import said, write
from kit.painting import save
from kit.people import write_skins
from kit.records import OWN, P, RIM, field, group, placed, plugin, record, world
from kit.walkable import listing, meshes as walkable, slopes

PLUGIN, KEY = 'KingTide.esp', 'KT'
UNIT, REACH = 70, 3                       # units in a metre; cells from the middle to each side
SEABED = -984
HAZE = 92000.                             # units behind which the night hides everything: where the last towers stand
SEA_LEVEL = 1.                            # the game draws no water in a cell that says 0, or that leaves it to its world
WIDE = 2 * REACH

# Forms. The story asks for them by these numbers, so they never move: places are REFS + their row in places().
WORLD, PERSISTENT, WEATHER, CLIMATE, WATER, TONE, MORNING, FOGGY = (OWN | n for n in range(0x800, 0x808))
THINGS, SOUNDS, LAMPS = OWN | 0x810, OWN | 0x880, OWN | 0x8c0
ANIMALS = {'gator': OWN | 0x900, 'pelican': OWN | 0x910, 'flamingo': OWN | 0x920}        # the animal, then its parts, then its acts from +8
GLORY, YOUNG = OWN | 0x930, OWN | 0x940
FAMILIES = {'gator': OWN | 0x950, 'pelican': OWN | 0x951, 'flamingo': OWN | 0x952}
LYING = OWN | 0x1a00                      # what people left on the roofs
MARKER = 0x3b                             # the game's own point that nobody sees
REFS = OWN | 0xa00
CELLS, MESHES, GROUNDS = (OWN | n for n in (0x1000, 0x1100, 0x1200))
OPEN_SEA = OWN | 0x1c00
ORDERS = OWN | 0x2720                                # what squad.py writes; Land.txt asks for it
TOWN, STANDING, SHINING, LENT = (OWN | n for n in (0x2440, 0x2480, 0x2570, 0x2580))     # the models of the town, where each of them stands, its lights, what the game lends it

TOWN_GLOWS = {'lamplight': nif.Skin(f'{FOLDER}lamplight.dds', f'{FOLDER}lamplight_n.dds', glow=(1., .58, .24)), 'rooms': nif.Skin(f'{FOLDER}rooms.dds', f'{FOLDER}rooms_n.dds', glow=(1., .86, .70))}
PINK, WHITE = (1., .19, .46), (1., .62, .76)
SIGN_AT = street.SIGN + np.array((0, 0, 0))


def cell_number(cell): return (cell[1] + REACH) * WIDE + cell[0] + REACH
def cell_form(cell): return CELLS + cell_number(cell)
def mesh_form(cell): return MESHES + cell_number(cell)
def squares(reach): return ((x, y) for y in range(-reach, reach) for x in range(-reach, reach))


def known_forms(cell):
    """The forms that a square and its ground had before the city grew: first the land of the story, then the open sea round it."""
    if -REACH <= min(cell) and max(cell) < REACH: return cell_form(cell), GROUNDS + cell_number(cell)
    wide = 2 * (REACH + RIM)
    n = (cell[1] + REACH + RIM) * wide + cell[0] + REACH + RIM
    return OPEN_SEA + n, OPEN_SEA + wide ** 2 + n


# ---- the sign ----

def lines_of(word):
    """The tubes of a word on the wall of the sign: rows of (across, up) in metres."""
    foot, size = next((f, s) for w, f, s in street.WORDS if w == word)
    return [line + (0, foot) for _, line in street.lettering(word, size)]


CARD = (-3.9, 2.9, 3.9, 8.5)              # the sheet that carries the glow: west, foot, east, top
DOTS = 128                                # of the glow, in a metre


FADES = .8                                # metres along the edges of a card in which its glow ends


def glow(lines, card, size, foot=FADES):
    """The light round glass tubes as a picture: colour, and how much of it covers what is behind. ``size``: pixels across and down.
    ``foot``: the same as FADES, for the lower edge alone."""
    x0, z0, x1, z1 = card
    x, z = np.meshgrid(np.linspace(x0, x1, size[0]), np.linspace(z1, z0, size[1]))
    far = np.full(x.shape, 9.)
    for line in lines:
        for a, b in zip(line, line[1:]):
            d, long = b - a, max(((b - a) ** 2).sum(), 1e-9)
            t = np.clip(((x - a[0]) * d[0] + (z - a[1]) * d[1]) / long, 0, 1)
            far = np.minimum(far, np.hypot(x - a[0] - t * d[0], z - a[1] - t * d[1]))
    cover = .62 * np.exp(-far / .055) + .26 * np.exp(-far / .30) + .10 * np.exp(-far / .85)
    edge = np.clip(np.minimum(np.minimum(np.minimum(x - x0, x1 - x), z1 - z) / FADES, (z - z0) / foot), 0, 1)
    hot = np.exp(-far / .05)[..., None]
    return np.clip(np.dstack([np.array(PINK) * (1 - hot) + np.array(WHITE) * hot, cover * edge ** 1.5]), 0, 1)


TITLE, SEA = 'KING TIDE', .75            # and how much of the picture is above the water it stands in


def title():
    """The name of the story as glass tubes over black water, with their torn light below them."""
    wide, high = 2048, 512
    above = int(high * SEA)
    lines = [line for _, line in street.lettering(TITLE, 1.)]
    top = glow(lines, (-5.4, -.12, 5.4, 1.9), (wide, above), .1)
    row, column = np.indices((high - above, wide))
    deep = row / (high - above)
    source = np.clip(above - 1 - row * 1.25, 0, above - 1).astype(int)
    moved = np.clip(column + (3 + 26 * deep) * np.sin(row * .55 + 2.2 * np.sin(row * .13)) * np.sin(column * .012 + row * .2), 0, wide - 1).astype(int)
    below = top[source, moved] * (1, 1, 1, 1)
    below[..., 3] *= .62 * (1 - deep) ** 1.3 * (.55 + .45 * np.sin(row * .9))
    return np.uint8(255 * np.concatenate([top, below]))


def track():
    """The way of the light over the water, from the foot of the sign (below) to the eye (above): torn into flakes by the waves."""
    from kit.surfaces import rough, soft
    v, u = (np.indices((1024, 256)) + .5) / (1024, 256)[0]
    u = (np.indices((1024, 256))[1] + .5) / 256
    side, on = (u - .5) * 2, 1 - v
    waves = soft(u, v, 5, 90, 201) * .55 + soft(u, v, 9, 170, 202) * .45 + rough(u, v, 3, 4, 203) * .3
    body = np.exp(-(side / (.22 + .30 * on)) ** 2)
    flakes = np.clip((waves + .75 * body - .35) * 2.4, 0, 1)
    fade = np.clip(on / .04, 0, 1) * np.clip((1 - on) / .25, 0, 1)
    cover = flakes * body * fade * (.75 - .35 * on)
    return np.uint8(255 * np.clip(np.dstack([np.broadcast_to(np.array(PINK) * .9 + .06, (*u.shape, 3)), cover]), 0, 1))


def shining(picture, blend=True): return nif.Skin(f'{FOLDER}{picture}.dds', f'{FOLDER}plain_n.dds', blend=blend, alpha=0 if blend else -1, glow=(1., 1., 1.), colours=True)


def sheet(skin, corners, places):
    """Four corners against the clock with their places on the picture. Seen from both sides."""
    p, n = np.array(corners, float) * UNIT, np.cross(np.subtract(corners[1], corners[0]), np.subtract(corners[2], corners[0]))
    n = np.repeat([n / np.linalg.norm(n)], 4, 0)
    white = np.ones((4, 4))
    return nif.Mesh(skin, np.r_[p, p], np.r_[n, -n], np.r_[places, places].astype(float), np.r_[white, white], np.array([(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6)]))


def lit(word):
    """A word that shines: its tubes, a hair thicker than the dark ones they lie on, and the glow round them."""
    tube = Build()
    for line in lines_of(word): tube.rod('glass', np.c_[line[:, 0], np.full(len(line), -.115), line[:, 1]], .031, 10)
    x0, z0, x1, z1 = CARD
    card = sheet(shining(f'glow_{word.lower()}'), [(x0, -.17, z0), (x1, -.17, z0), (x1, -.17, z1), (x0, -.17, z1)], [(0, 1), (1, 1), (1, 0), (0, 0)])
    return [*tube.meshes({'glass': shining('tube', False)}), card]


def pictures(out):
    folder = out / 'textures' / 'king_tide'
    folder.mkdir(parents=True, exist_ok=True)
    flat = np.zeros((16, 16, 4), 'u1') + np.uint8((128, 128, 255, 0))
    save(folder / 'plain_n.dds', flat), save(folder / 'tube.dds', np.zeros((16, 16, 3), 'u1') + np.uint8(np.array(WHITE) * 255))
    for word, *_ in street.WORDS: save(folder / f'glow_{word.lower()}.dds', np.uint8(255 * glow(lines_of(word), CARD, (1024, 768))))
    save(folder / 'track.dds', track())
    save(folder / 'title.dds', title())
    page = out / 'menus' / 'prefabs' / 'KingTide' / 'title.xml'
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(TITLE_PAGE)


# The title on the screen: 1100 wide, a quarter as high, in the middle and a little above it. Zoom -1 fits the whole
# picture into that; without it the game shows only its empty corner. The story sets its alpha.
TITLE_PAGE = """<image name="KTTitle">
    <filename>KingTide\\title.dds</filename>
    <width>1100</width>
    <height>275</height>
    <x><copy src="screen()" trait="width"/><sub>1100</sub><div>2</div></x>
    <y><copy src="screen()" trait="height"/><mult>0.27</mult></y>
    <zoom>-1</zoom>
    <depth>30</depth>
    <red>255</red>
    <green>255</green>
    <blue>255</blue>
    <alpha>0</alpha>
    <systemcolor>0</systemcolor>
</image>
"""


# ---- things ----

def things(out):
    """Every thing with its record: {name: (kind, bounds)} in the order of their forms. Without bounds it wears a model of the game."""
    frame, tubes = street.sign()
    for tube in tubes.values(): frame.add(tube)
    boat, loose = airboat.airboat()
    nodes = [(name, np.array(at) * UNIT, part.meshes()) for name, (at, part) in loose.items()] + [(name, np.array(at) * UNIT, []) for name, at in airboat.SEATS.items()]
    long, half = 62., 5.2
    way = sheet(shining('track'), [(-half * .35, 0, 0), (half * .35, 0, 0), (half, -long, 0), (-half, -long, 0)][::-1], [(0, 0), (1, 0), (1, 1), (0, 1)])
    return {
        'Hotel': ('STAT', write(out, KEY, 'Hotel', street.hotel())), 'House': ('STAT', write(out, KEY, 'House', street.house())), 'Bridge': ('STAT', write(out, KEY, 'Bridge', street.bridge())),
        'StreetLamps': ('STAT', None), 'Shoal': ('STAT', write(out, KEY, 'Shoal', street.shoal())), 'Sign': ('STAT', write(out, KEY, 'Sign', frame)),
        'Pool': ('ACTI', write(out, KEY, 'Pool', None, lit('POOL'))), 'Open': ('ACTI', write(out, KEY, 'Open', None, lit('OPEN'))), 'Track': ('ACTI', write(out, KEY, 'Track', None, [way])),
        'Boat': ('ACTI', write(out, KEY, 'Boat', boat, nodes=nodes)), 'Plastic': ('STAT', write(out, KEY, 'Plastic', plastic.flamingo(), solid=False))}


NAMES = {'Boat': 'Airboat'}


# ---- sounds: name: (where it begins to fade, where it is gone, does it run on, decibels off) ----

HEARD = {
    'gator_bellow': (700, 7000, False, 0), 'gator_bellow2': (700, 7000, False, 0), 'gator_hiss1': (250, 2200, False, 4), 'gator_hiss2': (250, 2200, False, 4), 'gator_snap1': (300, 3000, False, 0), 'gator_snap2': (300, 3000, False, 0),
    'glory_bellow': (1200, 20000, False, 0), 'glory_deep': (1200, 9000, False, 0), 'pelican_bill1': (250, 2600, False, 3), 'pelican_bill2': (250, 2600, False, 3), 'pelican_croak1': (300, 3000, False, 2), 'pelican_croak2': (300, 3000, False, 2),
    'pelican_wing1': (250, 2400, False, 3), 'pelican_wing2': (250, 2400, False, 3), 'flamingo_honk1': (600, 7000, False, 3), 'flamingo_honk2': (600, 7000, False, 3), 'flamingo_honk3': (600, 7000, False, 3),
    'splash1': (400, 4000, False, 0), 'splash2': (400, 4000, False, 3), 'boat_idle': (400, 5000, True, 6), 'boat_run': (500, 9000, True, 5), 'sign_buzz': (200, 1800, True, 10), 'sign_strike': (600, 6000, False, 0),
    'sea': (6000, 20000, True, 13), 'radio_dies': (300, 2000, False, 2), 'swamp': (6000, 20000, True, 8)}
SOUND = {name: SOUNDS + n for n, name in enumerate(HEARD)}
ATTACKS, HURT, DIES, NEAR = 8, 9, 10, 4                                      # when an animal makes a noise


def voices(*pairs): return tuple((when, SOUND[name]) for when, name in pairs)


VOICES = {'gator': voices((ATTACKS, 'gator_snap1'), (HURT, 'gator_hiss1'), (DIES, 'gator_bellow2'), (NEAR, 'gator_hiss2')),
          'pelican': voices((ATTACKS, 'pelican_bill1'), (HURT, 'pelican_croak2'), (DIES, 'pelican_croak1')),
          'flamingo': voices((ATTACKS, 'flamingo_honk2'), (HURT, 'flamingo_honk1'), (DIES, 'flamingo_honk3'))}


# ---- where everything is, in metres. Order gives the forms of the places: never move one, add at the end ----

def places(forms, lamps):
    """(name, base, place in metres, way it looks, kind, starts away)."""
    x, y, z = SIGN_AT
    face = -street.SIGN_TURN                                               # the game turns with the clock
    front = turn('z', street.SIGN_TURN) @ np.array((0, -1.6, 5.4))
    here, roof = (0, 0, 0), street.ROOF
    _, *lamp = street.street_lamps()[0]                                   # the other lamps are with the town
    return [
        *((name, forms[name], here, 0, 'REFR', False) for name in ('Hotel', 'House', 'Bridge')), ('StreetLamps', forms['StreetLamps'], *lamp, 'REFR', False), ('Shoal', forms['Shoal'], here, 0, 'REFR', False),
        ('Sign', forms['Sign'], (x, y, z), face, 'REFR', False), ('Pool', forms['Pool'], (x, y, z), face, 'REFR', True), ('Open', forms['Open'], (x, y, z), face, 'REFR', True),
        ('Track', forms['Track'], (-7.4, 19.4, .05), 0, 'REFR', True), ('Glow', lamps['Sign'], SIGN_AT + front, 0, 'REFR', True), ('GlowLow', lamps['Terrace'], (-12.5, 25.5, 4.2), 0, 'REFR', True),
        ('Boat', forms['Boat'], (3., -100., 0), 0, 'REFR', False),
        ('Sea', SOUND['sea'], (-2., 20., 1.), 0, 'REFR', False), ('Buzz', SOUND['sign_buzz'], (x, y, z + 5), 0, 'REFR', True),
        ('Plastic', forms['Plastic'], street.PLASTIC, -street.PLASTIC_TURN, 'REFR', False),
        ('EngineIdle', SOUND['boat_idle'], (3., -100., 1.4), 0, 'REFR', True), ('EngineRun', SOUND['boat_run'], (3., -100., 1.4), 0, 'REFR', True),
        ('OldGlory', GLORY, (-47., -10., -3.3), 90, 'ACRE', True),
        # The pelican, the place where it lands to snatch, the far roof it flies to, and where it goes in the end.
        ('Thief', ANIMALS['pelican'], (-12.5, 29.5, street.TOP), 150, 'ACRE', True), ('Snatch', MARKER, (-12., 27., street.TOP), 0, 'REFR', False),
        ('Perch', MARKER, (16.3, 45.6, roof), 0, 'REFR', False), ('Away', MARKER, (9., 112., 6.), 0, 'REFR', False),
        # Two at the foot of each fallen slab, under water.
        *((f'Gator{n + 1}', YOUNG, at, way, 'ACRE', True) for n, (at, way) in enumerate((((-2.6, 41.4, -2.4), 270), ((5.6, 30.8, -2.5), 0), ((-1.4, 42.6, -2.6), 270), ((4.8, 29.4, -2.7), 0)))),
        *((f'Eyes{n + 1}', lamps['Eyes'], (x, y, 1.5), 0, 'REFR', True) for n, (x, y, _) in enumerate(flock()[:6])),
        *((f'Flock{n + 1}', ANIMALS['flamingo'], (x, y, -.22), way, 'ACRE', True) for n, (x, y, way) in enumerate(flock())),
        ('PartRoof', swampland.HEADING, (-17.4, 24.6, street.TOP), 45, 'REFR', False)]          # a part of the truck among the luggage. New places go to the end


HERD, ELBOW_ROOM = 30, 2.6                # flamingos, and metres between two of them
MACHINES = ((-9, 71), (15, 65), (12, 81))                                    # what else stands on the shoal


def flock():
    """Where the flamingos stand and look: the first in the middle of the near edge, then the ones around it, then the rest. Nearly all of
    them look at the roof where the player is."""
    chance, at = np.random.default_rng(12), [(7., 60.)]
    while len(at) < HERD:
        spot = chance.uniform((-14.5, 58.5), (20.5, 85.))
        if min(np.hypot(*(spot - other)) for other in (*at, *MACHINES)) > ELBOW_ROOM: at.append(tuple(spot))
    at[1:] = sorted(at[1:], key=lambda p: np.hypot(p[0] - at[0][0], (p[1] - at[0][1]) * 1.6))
    return [(x, y, np.degrees(np.arctan2(16. - x, 45. - y)) + chance.normal(0, 14) + (150 if n % 9 == 7 else 0)) for n, (x, y) in enumerate(at)]


def belongings():
    """What the last guests and the first scavengers left on the two roofs."""
    top, roof, bar = street.TOP, street.ROOF, street.TOP + 1.14
    guests = [('jukebox', (-26.6, 38.2, top), 90), ('nuka machine', (-27.75, 41.6, top), 90), ('whiskey', (-22.9, 40.1, bar), 0), ('whiskey', (-22.7, 40.3, bar), 60), ('beer', (-21.0, 40.0, bar), 0), ('nuka-cola', (-20.2, 40.2, bar), 0),
              ('till', (-19.4, 40.2, bar), 180), ('suitcase', (-16.2, 25.2, top), 70), ('suitcase', (-23.6, 23.2, top), 10), ('cigarettes', (-15.8, 28.9, top), 0), ('nuka-cola', (-14.2, 27.1, top), 0), ('first aid', (-28.35, 38., top + 1.3), 90)]
    lookout = [('mattress', (21.0, 35.2, roof), 60), ('locker', (22.6, 34.2, roof), 150), ('rounds', (20.0, 34.0, roof), 20), ('rifle', (15.2, 37.0, roof), 85), ('chair', (15.6, 38.4, roof), 270), ('ham radio', (22.9, 35.6, roof), 200),
               ('beer', (16.1, 37.7, roof), 0), ('beer', (16.2, 37.9, roof), 0), ('duffle bag', (20.4, 36.9, roof), 110), ('stimpak', (22.0, 36.2, roof), 40), ('toolbox', (12.6, 45.6, top), 30), ('wooden crate', (11.6, 46.6, top), 5)]
    return guests + lookout


def town(out, still, lamp):
    """The hotels, the causeway and what drifts, by square. Past the squares that the game holds their far models stand in for them."""
    forms, rows = {}, {}
    for n, (name, make) in enumerate(deco.models().items()):
        forms[name] = TOWN + n
        still['STAT'] += said(KEY, name, 'STAT', forms[name], write(out, KEY, name, make(), solid=not name.startswith('Wrack'), skins=TOWN_GLOWS)) if make else theirs.worn(KEY, name, forms[name])
    def lay(form, base, at, way=0.):
        at = outskirts.units(at)
        rows[outskirts.square(at)] = rows.get(outskirts.square(at), b'') + placed(form, base, at, way)
    for n, (name, at, way) in enumerate(deco.standing()): lay(STANDING + n, forms[name], at, -way)
    for n, at in enumerate(deco.LAMPS): lay(SHINING + n, lamp, at)
    return rows, theirs.laid(street.street_lamps()[1:] + deco.lent(), LENT, UNIT, REACH)


def far_town():
    """What of it the far tiles hold as well: (name, model, place in metres, turn). Hotel, house and walkway of the story are drawn round the middle of the land."""
    model = lambda name: theirs.MODELS[name][0] if name in theirs.MODELS else f'KingTide\\{name}.nif'
    return [(name, model(name), at, -way) for name, at, way in deco.standing()] + [(name, model(name), (0., 0., 0.), 0.) for name in ('Hotel', 'House', 'Bridge')]


def linked(names):
    """Which place leads to which: every gator, lamp and flamingo to the next one of its kind, so that a script can go through them."""
    kind = lambda name: name.rstrip('0123456789')
    return {n: n + 1 for n, (a, b) in enumerate(zip(names, names[1:])) if a != b and kind(a) == kind(b) and a != kind(a)}


def light(morning):
    """Tone, weathers, climate and water: the records that make the night of the story, or an early morning."""
    # The fog has the colour of the sky above the water. A darker one would cut the far towers out of the sky, and the game cuts through them.
    dark = dict(high=(9, 17, 33), fog=(50, 73, 92), cloud=(54, 72, 94), shade=(70, 92, 124), light=(146, 176, 222), sun=(176, 196, 224), low=(50, 73, 92), horizon=(50, 73, 92), stars=(214, 224, 240), far=(50, 73, 92))
    clouds = ('sky\\alpha.dds', 'sky\\alpha.dds', 'sky\\alpha.dds', 'sky\\alpha.dds')
    sky = nights.weather(WEATHER, KEY + 'Night', dark, 600., HAZE, (*clouds[:3], 'sky\\wastelandcloudcloudyupper01.dds'), [(30, 39, 54)] * 4, rise=.62)
    dawn = dict(high=(56, 84, 132), fog=(186, 150, 142), cloud=(214, 160, 150), shade=(112, 112, 138), light=(255, 190, 140), sun=(255, 206, 160), low=(186, 150, 142), horizon=(186, 150, 142), far=(160, 146, 150))
    sky += nights.weather(MORNING, KEY + 'Morning', dawn, 1500., HAZE, (*clouds[:3], 'sky\\NVCloudlight.dds'), [(255, 210, 190)] * 4, rise=.7)
    # The fog that the flamingos come out of. It takes the city away and keeps some of their pink.
    fog = dict(dark, high=(26, 24, 36), fog=(64, 46, 62), cloud=(52, 44, 60), low=(64, 46, 62), horizon=(64, 46, 62), far=(64, 46, 62))
    sky += nights.weather(FOGGY, KEY + 'Fog', fog, 120., 4300., (*clouds[:3], 'sky\\wastelandcloudcloudyupper01.dds'), [(52, 44, 60)] * 4, wind=4, rise=.8)
    tone = nights.tone(TONE, KEY + 'Tone', (1., .86, .76), .06, 1.05) if morning else nights.tone(TONE, KEY + 'Tone', (.55, .70, 1.), .12, 1.3)
    sea = ((34, 58, 62), (8, 22, 30), (176, 158, 156)) if morning else ((36, 70, 70), (9, 26, 32), (66, 90, 110))
    return {'IMGS': tone, 'WTHR': sky, 'CLMT': nights.climate(CLIMATE, KEY + 'Climate', [(MORNING if morning else WEATHER, 100)]), 'WATR': nights.water(WATER, KEY + 'Water', *sea, murk=460., chop=4.2, fresnel=.6)}


def write_plugin(out, data):
    raw = plugin(data, outskirts.NEXT, 'King Tide by Filthy Casuals')
    temp = None
    try:
        with NamedTemporaryFile(dir=out, suffix='.part', delete=False) as stream:
            temp = Path(stream.name)
            stream.write(raw)
        temp.replace(out / PLUGIN)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def build(out, morning=False):
    pictures(out)
    forms, still = {}, {'STAT': b'', 'ACTI': b''}
    for n, (name, (kind, bounds)) in enumerate(things(out).items()):
        forms[name] = THINGS + n
        still[kind] += said(KEY, name, kind, forms[name], bounds, NAMES.get(name, '')) if bounds else theirs.worn(KEY, name, forms[name])
    lamps = {'Sign': LAMPS, 'Terrace': LAMPS + 1, 'Eyes': LAMPS + 2}
    lights = nights.lamp(LAMPS, KEY + 'SignLight', (255, 62, 128), 2100, strength=1.6) + nights.lamp(LAMPS + 1, KEY + 'TerraceLight', (255, 74, 138), 1300, strength=1.1) + nights.lamp(LAMPS + 2, KEY + 'EyeLight', (255, 92, 150), 420)
    lights += nights.lamp(LAMPS + 3, KEY + 'WindowLight', (255, 160, 72), 520, flickers=True, strength=1.3)
    sounds = b''.join(nights.sound(SOUND[name], KEY + ''.join(w.capitalize() for w in name.split('_')), f'fx\\king_tide\\{name}.wav', near, far, loops, quiet) for name, (near, far, loops, quiet) in HEARD.items())

    alive = bodies = acts = b''
    for name, form in ANIMALS.items():
        bodies += animals.body(name, form + 1, KEY)
        alive += getattr(animals, name)(form, KEY + name.capitalize(), form + 1, sounds=VOICES[name], factions=(FAMILIES[name],))
        acts += animals.acts(name, form + 8, KEY)[0]
    alive += animals.gator(GLORY, KEY + 'OldGlory', ANIMALS['gator'] + 1, 'Old Glory', size=3.4, health=9000, harm=300, model='gator_aged.nif', factions=(FAMILIES['gator'],))
    # The first fight is against the young ones: three soldiers can win it while the player's hands are empty.
    alive += animals.gator(YOUNG, KEY + 'YoungGator', ANIMALS['gator'] + 1, 'Young Gator', size=.78, health=130, harm=11, sounds=VOICES['gator'], factions=(FAMILIES['gator'],))

    # Those of the swamp attack nobody by themselves: Guard.txt lets them warn first. On land they are slower than somebody who runs.
    swamp_gator = dict(sounds=VOICES['gator'], factions=(FAMILIES['gator'],), speed=75, aggression=1)
    alive += animals.gator(swampland.MOTHER, KEY + 'MotherGator', ANIMALS['gator'] + 1, 'Mother Gator', harm=20, packages=(swampland.TO_THE_NEST,), **swamp_gator)
    alive += animals.gator(swampland.STRAY, KEY + 'SwampGator', ANIMALS['gator'] + 1, health=200, harm=16, **swamp_gator)

    floors, holes = street.ways()
    paths, listed = walkable(slopes([tuple(v * UNIT for v in f) for f in floors], [tuple(v * UNIT for v in h) for h in holes]), WORLD, cell_form, mesh_form)
    cells = outskirts.squares({cell: known_forms(cell) for cell in squares(REACH + RIM)})
    for lot in (paths, theirs.laid(belongings(), LYING, UNIT, REACH), *town(out, still, LAMPS + 3), outskirts.things(KEY, still, out, ANIMALS)):
        for cell, rows in lot.items(): cells[cell] = cells[cell][0], cells[cell][1] + rows
    spots = places(forms, lamps)
    following = linked([name for name, *_ in spots])
    stays = b''.join(placed(REFS + n, base, tuple(np.array(at) * UNIT), way, kind=kind, name=f'{KEY}{name}Place', persistent=True, flags=0x800 if away else 0, more=field('XLKR', REFS + following[n]) if n in following else b'') for n, (name, base, at, way, kind, away) in enumerate(spots)) + doors.at_the_hotel()
    miami = world(WORLD, PERSISTENT, KEY + 'Miami', 'King Tide', (CLIMATE, WATER, TONE), (SEABED, SEA_LEVEL), city.CELLS - RIM, cells, stays, far_water=True)
    glades = swampland.build(out, still, SOUND['swamp'])
    looks, room, words = light(morning), doors.room(out, still, WATER), talk.records()
    garage, garage_ways = valet.cell(WATER, SOUND['boat_idle'])
    still['STAT'] += valet.worn()
    for kind, rows in squad.records(ORDERS, KEY).items(): words[kind] = words.get(kind, b'') + rows
    words['PACK'] += swampland.packages()

    kin = b''.join(family(form, f'{KEY}{name.capitalize()}s') for name, form in FAMILIES.items())
    data = group('FACT', 0, kin) + group('SOUN', 0, sounds + valet.whine()) + group('ACTI', 0, still['ACTI']) + group('STAT', 0, still['STAT']) + group('CREA', 0, alive + valet.robot()) + group('NPC_', 0, company.records(KEY)) + group('LIGH', 0, lights + outskirts.lamps(KEY) + glades.lights + doors.lights() + valet.lights()) + group('DOOR', 0, doors.records())
    data += b''.join(group(kind, 0, rows) for kind, rows in {k: looks.get(k, b'') + glades.looks.get(k, b'') for k in (*looks, *glades.looks)}.items()) + group('CELL', 0, room + garage) + group('NAVI', 0, listing(listed, glades.listed, garage_ways)) + group('WRLD', 0, miami + glades.world)
    data += group('IDLE', 0, acts) + group('BPTD', 0, bodies) + b''.join(group(kind, 0, rows + (row.quest() + valet.quest() if kind == 'QUST' else b'')) for kind, rows in words.items()) + group('MISC', 0, row.page(out) + valet.ticket()) + group('NOTE', 0, valet.plan())
    write_skins(out, PLUGIN, company.EVERYBODY)
    shutil.copytree(HERE / 'data', out, dirs_exist_ok=True)
    squad.ship(out)
    outskirts.horizon(out, KEY + 'Miami', far_town())
    write_plugin(out, data)
    print(f'{PLUGIN}: {len(data) >> 10} KB, {len(paths) + glades.paths + 1} walkable meshes')


if __name__ == '__main__': build(Path(sys.argv[1]), 'morning' in sys.argv[2:])
