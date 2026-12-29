"""Who fights in the Conflict Resolution Room: their heads, clothes and names. The heads are the game's own, reshaped (map-world/faces.py), and the
clothes are its cuts in cloth we dye, stain and print (map-world/wear.py). Nobody looks like somebody known.
"""
import struct, sys
from math import radians
sys.path.insert(0, 'D:/code/OpenNV/local/map-world')
import build                                                            # before the others, which would find the vault's own builder
import faces, folk, wear
from faces import AFRICAN, ASIAN, CAUCASIAN, HISPANIC, Face
from wear import Wear, dyed, printed, stained
from wastes.crosscountry.records import rec, sub

P, PLUGIN = struct.pack, 'FCRing.esp'
OWN = 1 << 24
PERSON, HERE, VOICE = OWN | 0xE00, OWN | 0x860, OWN | 0xE28

COMMITTEE = 'COMMITTEE\nON CONDUCT'
def _minutes(c):
    red = c.mean(2, keepdims=True) / 118
    c[:] = red * (62, 78, 112)
    printed(c, COMMITTEE, (.55, .1, .75, .2), (228, 214, 160))
def _butcher(c):
    dyed(c, (150, 142, 126), (.08, 0, .7, .8), contrast=.7)
    stained(c, (120, 36, 26), 14, .42, .9, (.08, .2, .7, .8))
    dyed(c, (44, 46, 40), (.67, .3, 1, 1))
def _neck(c): dyed(c, (96, 34, 28))
def _boiler(c):
    dyed(c, (118, 66, 30), contrast=.9)
    stained(c, (26, 24, 24), 31, .55, .9)
    printed(c, 'BOILER\nLEVEL 9', (.54, .04, .78, .2), (232, 214, 170))
def _policy(c):
    dyed(c, (104, 128, 122), contrast=.75)
    stained(c, (84, 100, 92), 17, .3, .5)

CLOTHES = {'minutes': Wear('Dress of the Secretary', 0x0CB60F, {'outfitm': _minutes, 'outfitf': _minutes}, (30, 120, 1.5, 0)),
           'butcher': Wear("Ham's Apron", 0x0EF1CC, {'suspender_d1': _butcher, 'bandana': _neck}, (24, 160, 3., 4)),
           'boiler': Wear("Wick's Boiler Suit", 0x13F80F, {'robcojumpsuit': _boiler, 'robcojumpsuitmale': _boiler, 'robcojumpsuitfemale': _boiler}, (35, 170, 2., 5)),
           'policy': Wear('Suit with Full Coverage', 0x10E1E0, {'ncr_gambler_m04_d': _policy, 'ncr_gambler_f04_d': _policy}, (60, 90, 2., 1))}

# They queue in front of the committee's table, behind everything that the picture of a fight looks at. The first in the queue is whoever knows the rules.
# name, woman, face, place and turn, how far they wander, clothes
FIGHTERS = [folk.Person('Agnes Marrow', 1, Face(CAUCASIAN, 1, 1, 5, 1.3, 0x32D37, (150, 146, 140), 0, 0x4256, .96), (100, -590, 4, 270), 0, ('minutes',), 0, None),
            folk.Person('Deacon Ham', 0, Face(AFRICAN, 0, 0, 7, 1.35, 0x2A185, (34, 30, 28), 0x2E379, 0x4253, 1.08), (152, -590, 4, 270), 0, ('butcher',), 0, None),
            folk.Person('Wick', 1, Face(ASIAN, 0, 1, 4, 1.35, 0x5DC6B, (30, 24, 22), 0, 0x4253, .88), (204, -590, 4, 270), 0, ('boiler',), 0, None),
            folk.Person('Mister Pleasant', 0, Face(HISPANIC, 0, 0, 5, 1.3, 0x987D8, (28, 24, 22), 0x9F921, 0x4252, 1.02), (256, -590, 4, 270), 0, ('policy',), 0, None)]

def lend():
    """Lets the tools of the stop work for the ring."""
    wear.WEAR = CLOTHES
    wear.NUMBER = {key: OWN | wear.FIRST + k for k, key in enumerate(CLOTHES)}
    wear.FOLDER = r'FCRing\Wear'
    folk.FOLK = FIGHTERS

def made():
    """The records of the people, of what they wear, and where they wait, and the files that go with them."""
    files = {}
    write = files.__setitem__
    lend()
    plain = folk._borrowed(b'NPC_', set(folk.PLAIN.values()))
    garments, cloths, _ = wear.made(write)
    people = b''.join(folk._person(k, p, plain[folk.PLAIN[p.woman]]) for k, p in enumerate(FIGHTERS))
    for k, p in enumerate(FIGHTERS):
        for path, raw in faces.skins(p.face, PLUGIN, PERSON + k): write(path, raw)
    voices = b''.join(rec('VTYP', VOICE + k, sub('EDID', f'FCRingVoice{k}') + sub('DNAM', bytes([1 | 2 * p.woman]))) for k, p in enumerate(FIGHTERS))
    routines = b''.join(folk._routine(folk.HANG + k, f'FCRingWaits{k}', 16, True, 0) for k in range(len(FIGHTERS)))
    here = b''.join(rec('ACHR', HERE + k, sub('NAME', PERSON + k) + sub('DATA', P('<6f', *p.at[:3], 0, 0, radians(p.at[3]))), 0x400) for k, p in enumerate(FIGHTERS))
    return {'TXST': cloths, 'ARMO': garments, 'NPC_': people, 'PACK': routines, 'VTYP': voices}, here, files
