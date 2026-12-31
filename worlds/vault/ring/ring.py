"""Builds the fighting ring's own mod into mod/: python ring.py

FCRing.esp has one place, the Conflict Resolution Room: hardly wider than a person, with a long window, and behind the glass the dark room of the
committee that watched. Along x runs the line on which people fight, y is the depth of the room, and the committee sits towards -y.
"""
import pickle, re, struct
from pathlib import Path
import numpy as np
import cast
import build as b
import letters, machines, movements, props, puffs, tricks
from wastes.crosscountry.records import group, rec, sub

P, OWN, OUT = struct.pack, cast.OWN, Path(__file__).with_name('mod')
CELL, STAND, ROOM, ROOM_HERE, BELL, BELL_HERE, LAMP, LAMP_HERE, IDLE, FROST, NEXT = OWN | 0x800, OWN | 0x801, OWN | 0x810, OWN | 0x811, OWN | 0x812, OWN | 0x813, OWN | 0x820, OWN | 0x830, OWN | 0x880, OWN | 0x8F0, 0x1000
SOUND = OWN | 0x900

LONG, DEEP, HIGH = 300., 62., 270.                                       # half the room's length, half its depth, and its height
WATCH, WALL = 640., 14.                                                  # how deep the committee's room is, and how thick a wall
SILL, LINTEL, FRAME = 14., 214., 262.                                    # the window: lower and upper edge, and half its width

# What one does with the whole body, in the order of ring::Act in fight.hpp: the game's own files, and in movements.py what is made of them.
# The number says how often it goes on, 255 for ever.
SEEN = 'IdleAnims\\'
ACTS = (('HitHead', SEEN + 'mt_hittorso', 0), ('HitJaw', SEEN + 'mt_hittorsob', 0), ('HitBelly', SEEN + 'mt_hittorsoc', 0),
        ('Sways', SEEN + 'specialidle_nvdrunkwalk', 255), ('Cheers', SEEN + 'cheeringbotharmsup', 255), ('Laughs', SEEN + 'jollylaughter', 0), ('Points', SEEN + 'laughandpoint', 0),
        ('Weeps', SEEN + 'cryingstandinga', 255), ('Heart', SEEN + 'handsonheart', 0), ('Slap', SEEN + 'backhandslapa', 0),
        ('Calm', r'locomotion\mtidle', 0), ('Falls', movements.FALL, 255), ('Rises', movements.RISE, 0),
        ('Stance', 'h2haim', 255), ('Forward', r'locomotion\h2hforward', 255), ('Backward', r'locomotion\h2hbackward', 255), ('Ducked', 'sneakh2haim', 255), ('InTheAir', 'mtjumploop', 0), ('Guard', 'mtblockidle', 255), ('Blocked', 'mtblockhit', 0),
        ('Jab', 'h2hattackleft_b', 0), ('Cross', 'h2hattackright_b', 0), ('Haymaker', 'h2hattackrightpower', 0), ('LowKick', 'h2hstomp', 0),
        ('LegionAssault', 'h2hattackforwardpower', 0), ('RangerTakedown', 'h2hattackbackpower', 0), ('KhanTrick', 'h2hattackleftpower', 0),
        ('FromBehind', movements.BEHIND, 0), ('FullSteam', movements.STEAM, 0), ('ColdBlast', movements.COLD, 0), ('Shoots', movements.SHOT, 0), ('Frozen', movements.ICE, 255))

LAMPS = (('Ring', (255, 236, 200), 430, .95, ((-190, -30, 232), (0, -30, 232), (190, -30, 232))),
         ('Front', (255, 242, 222), 330, .38, ((-170, -165, 118), (0, -165, 118), (170, -165, 118))),        # on the faces: whoever watches stands on this side
         ('Watch', (150, 160, 190), 420, .6, ((-80, -480, 230),)))

def room():
    """What one sees is drawn in shapes/room.py. What one stands on and runs into are plain boxes."""
    x, y, z, w = LONG, DEEP, HIGH, WALL
    wall = lambda low, high: b.box(low, high, (0, 0, 0))
    solid = [wall((-x - w, y - 5, 0), (x + w, y + w, z)), wall((-x - w, -WATCH - w, 0), (-x, y, z)), wall((x, -WATCH - w, 0), (x + w, y, z)), wall((-x, -WATCH - w, 0), (x, -WATCH, z)), wall((-x - w, -WATCH - w, -w), (x + w, y + w, 0)),
             wall((-x, -y - w, 0), (x, -y, SILL)), wall((-x, -y - w, LINTEL), (x, -y, z)), wall((-x, -y - w, 0), (-FRAME, -y, z)), wall((FRAME, -y - w, 0), (x, -y, z)),
             wall((-245, -WATCH, 0), (77, -WATCH + 107, 10)), wall((-220, -WATCH + 54, 0), (52, -WATCH + 97, 66))]        # the last two: the committee's step and table
    return b.model('FCRingRoom', [b.Piece([mesh]) for _, _, mesh in props.parts('room', 1.45)] + [b.Piece([b.box((at - 60, -14, z - 9), (at + 60, 14, z - 5), (1, .95, .82)) for at in (-190, 0, 190)], bright=True)], b.together(solid))

def bell():
    return b.model('FCRingBell', [b.Piece([mesh]) for _, _, mesh in props.parts('bell')], b.together([b.box((-12, -9, 0), (12, 9, 10), (0, 0, 0))]))

ORDER = 'TXST SOUN ACTI ARMO LIGH STAT NPC_ CELL IDLE PACK EFSH VTYP'.split()               # as New Vegas's own editor writes them

def is_ours(act): return not act[1].startswith(SEEN)

def acts():
    file = lambda act: movements.OURS + act[0] if is_ours(act) else act[1]
    return b''.join(rec('IDLE', IDLE + k, sub('EDID', f'FCRing{act[0]}') + sub('MODL', rf'Characters\_Male\{file(act)}.kf') + sub('ANAM', bytes(8)) + sub('DATA', bytes((0x47, act[2], act[2], 0, 0, 0, 0, 0)))) for k, act in enumerate(ACTS))

def lamps():
    things = refs = b''
    count = 0
    for k, (name, colour, reach, strength, places) in enumerate(LAMPS):
        things += rec('LIGH', LAMP + k, sub('EDID', f'FCRing{name}Light') + sub('OBND', bytes(12)) + sub('DATA', P('<iI4BIffIf', -1, reach, *colour, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', strength)))
        for at in places:
            refs += b.ref(LAMP_HERE + count, LAMP + k, at)
            count += 1
    return things, refs

def sounds():
    """Everything in sounds_made.hpp, heard as if through headphones: what is spoken has a file, and what is a blow or a cry a folder to choose from."""
    names = re.findall(r'^    \{"(\w+)"', Path(__file__).with_name('sounds_made.hpp').read_text(encoding='utf8'), re.M)
    in_both_ears, no_echo = 0x40, 0x04
    how = P('<BBbBIhBB5hhiii', 20, 40, 0, 0, in_both_ears | no_echo, 0, 0, 0, 100, 50, 20, 5, 0, 0, 128, 0, 0)
    folder = OUT / 'sound/fx/FCRing'
    file = lambda name: rf'fx\FCRing\{name}' + ('\\' if (folder / name).is_dir() else '.wav')
    return b''.join(rec('SOUN', SOUND + k, sub('EDID', f'FCRingSound_{name}') + sub('OBND', bytes(12)) + sub('FNAM', file(name)) + sub('RNAM', b'\0') + sub('SNDD', how)) for k, name in enumerate(names))

def crew():
    """The fighters, made anew only after a change: reading the game's clothes takes most of a minute."""
    kept = Path(__file__).with_name('obj') / 'crew.pickle'
    if props.older(kept, Path(cast.__file__)):
        kept.parent.mkdir(exist_ok=True)
        kept.write_bytes(pickle.dumps(cast.made()))
    return pickle.loads(kept.read_bytes())

def made():
    (OUT / 'meshes/FCRing').mkdir(parents=True, exist_ok=True)
    b.FOLDER = 'FCRing'
    b.textures(OUT / 'textures/FCRing')
    def write(path, raw):
        file = OUT / path.replace('\\', '/')
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(raw)
    if props.older(OUT / 'meshes/FCRing/Room.nif', props.HERE / 'shapes/room.npz', Path(__file__)):
        (OUT / 'meshes/FCRing/Room.nif').write_bytes(room())
    if props.older(OUT / 'meshes/FCRing/Bell.nif', props.HERE / 'shapes/bell.npz'): (OUT / 'meshes/FCRing/Bell.nif').write_bytes(bell())
    for name, make in (('Ice', tricks.ice), ('Tracer', tricks.tracer)):
        if props.older(OUT / f'meshes/FCRing/{name}.nif', Path(tricks.__file__)): (OUT / f'meshes/FCRing/{name}.nif').write_bytes(make())
    ours = OUT / 'meshes/characters/_male/idleanims/FCRing'
    if props.older(ours / 'KhanTrick.kf', Path(movements.__file__), Path(__file__)): movements.written(ours, [act for act in ACTS if is_ours(act)])
    [of.written(OUT / 'meshes/FCRing', OUT / 'textures/FCRing', props.older) for of in (letters, machines, puffs)]
    props.written(OUT / 'meshes/FCRing')
    lists, here, files = crew()
    lights, shine = lamps()
    for path, raw in files.items(): write(path, raw)
    stats = rec('STAT', ROOM, sub('EDID', 'FCRingRoom') + sub('OBND', P('<6h', -320, -660, -20, 320, 80, 290)) + sub('MODL', r'FCRing\Room.nif'))
    rung = rec('ACTI', BELL, sub('EDID', 'FCRingBell') + sub('OBND', P('<6h', -12, -9, 0, 12, 9, 11)) + sub('FULL', 'Bell for a Decision') + sub('MODL', r'FCRing\Bell.nif'))
    light = bytes((40, 40, 44, 0)) + bytes((0, 0, 0, 0)) + bytes((20, 20, 24, 0)) + P('<2f2i3f', 400, 4000, 0, 0, 1., 4000, 1.)
    said = sub('EDID', 'FCRing') + sub('FULL', 'Conflict Resolution') + sub('DATA', b'\1') + sub('XCLL', light)
    place = rec('CELL', CELL, said) + group(CELL, 6, group(CELL, 8, b.ref(STAND, 0x34, (0, -300, 4), name='FCRingStand', persist=True) + b.ref(BELL_HERE, BELL, (-29, 82 - WATCH, 66), name='FCRingBellHere', persist=True) + here) + group(CELL, 9, b.ref(ROOM_HERE, ROOM, (0, 0, 0)) + shine))
    number = CELL & 0xffffff
    lists |= {'STAT': stats, 'ACTI': rung, 'LIGH': lights, 'SOUN': sounds(), 'IDLE': acts(), 'EFSH': tricks.frost(FROST), 'CELL': group(number % 10, 2, group(number // 10 % 10, 3, place))}
    data = b''.join(group(kind, 0, lists[kind]) for kind in ORDER)
    count = sum(1 for _ in b.every(data))
    head = sub('HEDR', P('<fII', 1.34, count, NEXT)) + sub('CNAM', 'Filthy Casuals') + sub('SNAM', 'Conflict Resolution, by Filthy Casuals') + sub('MAST', 'FalloutNV.esm') + sub('DATA', bytes(8))
    (OUT / cast.PLUGIN).write_bytes(rec('TES4', 0, head, 1) + data)
    print(cast.PLUGIN, count, 'records')

if __name__ == '__main__': made()
