"""Who is in House Rules: heads reshaped from the game's own, clothes in cloth we dye. Only ever made on the player's PC."""
import struct
from math import radians
import rig                                                              # opens the way to the ring's and the vault's modules
import faces, folk, wear
from faces import AFRICAN, CAUCASIAN, HISPANIC, Face
from wear import Wear, checked, dyed, stained
from wastes.crosscountry.records import rec, sub

P, OWN, PLUGIN = struct.pack, 1 << 24, 'FCHouse.esp'
PERSON, HERE, VOICE = OWN | 0xE00, OWN | 0x860, OWN | 0xE28

def _cardigan(c):
    red = c.mean(2, keepdims=True) / 118
    c[:] = red * (112, 74, 82)
def _collector(c):
    dyed(c, (46, 44, 50), contrast=.7)
    stained(c, (30, 26, 24), 8, .3, .5)
def _tan(c):
    dyed(c, (104, 82, 54), contrast=.8)
    stained(c, (70, 50, 34), 5, .35, .6)
def _green(c):
    dyed(c, (58, 66, 50), contrast=.8)
    checked(c, (30, 34, 28), (0, 0, 1, 1), 34, .35)

SUIT = ('ncr_gambler_m04_d', 'ncr_gambler_f04_d')
CLOTHES = {'cardigan': Wear("Miss Marsh's Good Dress", 0x0CB60F, {'outfitm': _cardigan, 'outfitf': _cardigan}, (30, 120, 1.5, 0)),
           'first': Wear("Collector's Suit, Tan", 0x10E1E0, dict.fromkeys(SUIT, _tan), (60, 90, 2., 1)),
           'second': Wear("Collector's Suit, Green", 0x10E1E0, dict.fromkeys(SUIT, _green), (60, 90, 2., 1)),
           'third': Wear("Collector's Suit, Black", 0x10E1E0, dict.fromkeys(SUIT, _collector), (60, 90, 2., 1))}

def made(places):
    """Records and files of the four, each waiting where the scene begins for them. Nobody is taller than the skeleton, or hands would miss things."""
    crowd = [folk.Person(name, woman, face, (*places[k].at[:2], 2, places[k].turn), 0, (cloth,), 0, None) for k, (name, woman, face, cloth) in enumerate((
        ('Miss Odile Marsh', 1, Face(CAUCASIAN, 1, 1, 9, 1.25, 0x32D37, (176, 174, 170), 0, 0x4256), 'cardigan'),
        ('Mister Tanner', 0, Face(HISPANIC, 0, 0, 3, 1.3, 0x987D8, (40, 30, 24), 0x9F921, 0x4252), 'first'),
        ('Mister Greene', 0, Face(CAUCASIAN, 0, 0, 6, 1.35, 0x987D8, (92, 58, 30), 0, 0x4253), 'second'),
        ('Mister Black', 0, Face(AFRICAN, 0, 0, 2, 1.3, 0x2A185, (22, 20, 20), 0x2E379, 0x4253), 'third')))]
    wear.WEAR, wear.FOLDER, folk.FOLK = CLOTHES, r'FCHouse\Wear', crowd
    wear.NUMBER = {key: OWN | wear.FIRST + k for k, key in enumerate(CLOTHES)}
    files = {}
    write = files.__setitem__
    plain = folk._borrowed(b'NPC_', set(folk.PLAIN.values()))
    garments, cloths, _ = wear.made(write)
    people = b''.join(folk._person(k, p, plain[folk.PLAIN[p.woman]]) for k, p in enumerate(crowd))
    for k, p in enumerate(crowd):
        for path, data in faces.skins(p.face, PLUGIN, PERSON + k): write(path, data)
    voices = b''.join(rec('VTYP', VOICE + k, sub('EDID', f'FCHouseVoice{k}') + sub('DNAM', bytes([1 | 2 * p.woman]))) for k, p in enumerate(crowd))
    waits = b''.join(folk._routine(folk.HANG + k, f'FCHouseWaits{k}', 16, True, 0) for k in range(len(crowd)))
    here = b''.join(rec('ACHR', HERE + k, sub('NAME', PERSON + k) + sub('DATA', P('<6f', *p.at[:3], 0, 0, radians(p.at[3]))), 0x400) for k, p in enumerate(crowd))
    return {'TXST': cloths, 'ARMO': garments, 'NPC_': people, 'PACK': waits, 'VTYP': voices}, here, files
