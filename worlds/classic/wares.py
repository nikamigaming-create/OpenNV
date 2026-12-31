"""What people carried in the old games, in New Vegas.

What New Vegas has as well is its own thing. Everything else that can be carried becomes a thing of ours, with the name,
weight and worth of the old one, all read from the player's own copy, and the shape of something New Vegas has.
"""
import re
import struct
from functools import lru_cache

from ..crosscountry.records import P, rec, sub, text
from . import owned
from .target import sources

# New Vegas's name for a thing, and the old games' numbers for the same.
SAME = {
    'Caps001': (41, 519), 'Stimpak': (40, 47), 'NVSuperStimpak': 144, 'WeapKnife': (4, 319, 383), 'Jet': 259, 'Ammo12Ga': 95,
    'Weap10mmSubmachineGun': (9, 296), 'ArmorLeather': (1, 74), 'Ammo10mmHollowPoint': 29, 'Ammo10mm': 30, 'WeapNV44Revolver': (18, 313, 398, 404),
    'Weap10mmPistol': 8, 'WeapNVThrowingSpear': (7, 280, 320), 'Whiskey': (125, 311), 'Beer': (124, 310), 'Vodka': 469,
    'WeapNVHuntingShotgun': (94, 242, 268, 354, 385), 'Mutfruit1': 71, 'Ammo44MagnumHollowPoint': 31, 'Ammo44magnum': 111,
    'WeapKnifeCombat': (236, 522), 'NukaCola': 106, 'WeapSledgehammer': 6, 'WeapBrassKnuckles': (21, 234), 'WeapNVThrowingKnife': 45,
    'Ammo5mmHollowPoint': 35, 'Ammo5mmArmorPiercing': 36, 'WeapNVAssaultCarbine': (23, 351, 352, 391, 405), 'ArmorMetal': 2, 'WeapGrenadeFrag': 25,
    'WeapGrenadePlasma': 26, 'WeapGrenadePulse': 27, 'WeapNV127mmPistol': 22, 'Ammo127mm': (33, 357), 'WeapHuntingRifle': (10, 287, 299),
    'WeapTireIron': (5, 20), 'Ammo308': (34, 363), 'ArmorLeatherReinforced': (265, 379), 'WeapMinigun': (12, 350, 389, 395, 518),
    'AmmoMissile': (37, 274), 'AmmoMissileHighExplosive': 14, 'WeapMissileLauncher': 13, 'AmmoMicroFusionCell': (39, 358), 'AmmoSmallEnergyCell': 38,
    'RadAway': 48, 'RadX': 109, 'Buffout': 87, 'Mentats': 53, 'Psycho': 110, 'IguanaOnAStick': 81, 'IguanaBits': 103, 'WeapRipper': 116,
    'WeapNVDynamite': (51, 206), 'WeapLaserRifle': (118, 401), 'WeapGatlingLaser': 28, 'WeapSniperRifle': 143, 'WeapCattleProd': (160, 399),
    'WeapPowerFist': (235, 407), 'Lockpick': 84, 'BookSkillGuns': 102, 'BookSkillScience': 73, 'BookSkillMedicine': 80, 'BookSkillRepair': 76,
    'BookSkillSurvival': 86, '1ELoadedDice': (325, 326), 'ScrapElectronics': 98, 'AmmoBB': 163, 'WeapBBGun': (161, 162),
    'WeapNV127mmSubmachineGun': 283, 'NVDoctorBag': (91, 409), 'NVHealingPowder': 273, 'BrocFlower': 271, 'XanderRoot': 272, 'NVAntivenom': 49,
    'BrahminSteak': 284, 'Ammo5mm': 359, 'ArmorPowerT51b': (3, 232), 'ArmorCombat': 17, 'ArmorCombatReinforced': 239, 'ArmorTeslaPower': 240,
    'ArmorPowerRemnants': (348, 349), 'ArmorMetalReinforced': 380, 'ArmorCombatReinforcedMark2': 381, 'WeapFlamer': (11, 400),
    'WeapPlasmaRifle': (15, 233), 'WeapLaserPistol': (16, 393, 402), 'WeapPlasmaPistol': (24, 406), 'WeapSuperSledge': 115, 'WeapAlienBlaster': 120,
    'WeapNV9mmPistol': 122, 'WeapNVGrenadeIncendiary': 159, 'WeapNVThatGun': 241, 'WeapNVBoxingGloves': (292, 496),
    'WeapNVBoxingGoldenGloves': (293, 497), 'WeapNVSilenced22Pistol': (300, 388), 'WeapNV9mmSubmachineGun': 332, 'WeapNVServiceRifle': 353,
    'WeapNVLightMachineGun': (355, 387), 'WeapBaseballBat': 386, 'WeapNVGaussRifle': 392, 'WeapNVPlasmaDefender': 394, 'WeapNVRechargerPistol': 390,
    'WeapNVPulseGun': 396, 'WeapNVMultiPlasRifle': 397, 'WeapNVMarksmanCarbine': (403, 500), 'WeapNVGrenadeFragHoly': 421,
    'AmmoFlamerFuel': (32, 382), 'Ammo9mm': (121, 360), 'Ammo22LR': 361, 'Ammo22LRHollowPoint': 362, 'StealthBoy': (54, 210),
    'WeapNVC4PlasticExplosive': (85, 209), 'HatNVPsychicNullifier': 123,}
THINGS = {number: name for name, numbers in SAME.items() for number in ([numbers] if isinstance(numbers, int) else numbers)}
FIRST = 0x39F000                                        # the form number of the old thing 0
KNOWN = {56: (0x380010, 'DogTags'), 57: (0x380011, 'Bug'), 104: (0x380012, 'Recorder')}   # Junktown's scripts call these by name
CARRIED = {'armour': 0, 'drug': 2, 'weapon': 3, 'ammunition': 4, 'other': 5, 'key': 6}   # the old games' sorts of things; 1 is furniture that holds something
NEVER = {148, 150, 154, 156, 507, 270, 290, 291, 365, 371, 372, 427, 489, 498, 520, 530, 531}   # furniture that the old lists call loose, and what animals and machines fight with
# What a thing of ours looks like: the first line whose words its name has, and the thing of New Vegas whose shape it borrows.
SHAPES = (
    ('dog tags', 'NCRDogtag'), ("sheriff's badge|ranger pin|coc badge", 'SSHQDeputyBadge'), ('red .*(card|pass)', 'VFSFistoTerminalCard'), ('card$|pass$|badge|keycard|module', 'PassCardBlue'), ('cards', '1ELoadedDice'),
    ('disk|tape$|transmission|records|history|honor code|security code|journal$|enhancer', 'VMQ01NoteObject'), ('plans|map', 'VMS08PlansItem'), ('clipboard|form$|report', 'VMS30MedicalReport'),
    ("paper|letter|note|message|scrip|citizenship", 'HVRangerNoteItem'), ('magazine|issue|have no idea', 'MagazineNVBarter'), ('manual|journals|book', 'BookGeneric05b'), ('briefcase|case$', 'VRRCMisfitsDrugs'), ('key|fob', 'VNovacSouvenirKeyMisc'),
    ('bag|kit|supplies', 'VMS16bMedicalSupplies'), ('golden gecko', 'GeckoGoldenHide'), ('pelt', 'GeckoHide'), ('recorder|radio|bug', 'NVVEFR01NCRGood2Radio'), ('wrench', 'MS18DonovansWrench'), ('tool|lock ?pick', 'MS18DonovansWrench'),
    ('brain|bones|limbs', 'BodyPart05'), ('ear$', 'LegionEar'), ('hand$|toe|eye$', 'JundersPlunkettFinger'), ('tail', 'BarkScorpionPoisonGland'), ('doll|toy|nixon', 'VBSBarnabasBear'), ('flask|oil can', 'CaravanLunch'), ('urn|statuette|trophy', 'GlassPitcher01'),
    ('flower|daisies', 'BrocFlower'), ('antidote|serum|gel|poison$', 'NVAntivenom'), ('hypo', 'VMS31EmptyHydraSyringe'), ('jet canister', 'JetEmpty'), ('pills|healing', 'Buffout'), ('tank|fuel', 'MotorcycleGasTank'), ('noodles', 'Noodles'), ('poofs|cookie|meal', 'BoxDetergent'),
    ('painting', 'MS06Poster'), ('robes|boots', 'GeckoHideTanned'), ('8-ball', 'MS01Lucky8ball'), ('geck|g\\.e\\.c\\.k', 'MQ08GECK'), ('nugget|\\bore$|rock|flint|chunk', 'WhetStone01'), ('shovel|pole|firewood', 'Crutch'), ('gun', 'NukaTruck'), ('lighter|flare', 'CherryBomb'), ('glasses|spectacles|shades', 'Opthalmoscope'),
    ('box$|closed|open', 'Lunchbox'), ('watch|locket|necklace|talisman|tooth', 'NVStarBottleCap'), ('rope', 'SurgicalTubing'), ('chip|sensor|controller|regulator|part|machinery|transformer|switch|interface|motivator|counter|motor', 'AWMFFDoorComponent'))
PLAIN = 'Lunchbox'


@lru_cache(None)
def catalogue(campaign):
    """Every thing of an old game: {its number: (name, sort, weight, worth)}."""
    out, names = {}, owned.kinds(campaign, 'pro_item')
    for number, file in enumerate(owned.read(campaign, 'proto\\items\\items.lst').decode('cp1252').split(), 1):
        raw = owned.read(campaign, 'proto\\items\\' + file)
        if raw and number in names:
            sort, _, _, weight, worth = struct.unpack_from('>5i', raw, 32)
            out[number] = names[number], sort, weight, worth
    return out


@lru_cache(None)
def own(campaign, key, first):
    """The things that become records of ours: {old number: (form, editor name, name)}."""
    out = {}
    for number, (name, sort, *_) in catalogue(campaign).items():
        if number in THINGS or number in NEVER or sort not in CARRIED.values() or name in ('Unused', 'Reserved Item'): continue
        form, editor = KNOWN.get(number, (FIRST + number, f'Ware{number:03}'))
        out[number] = first | form, key + editor, name
    return out


def shape(name):
    """The thing of New Vegas whose shape an old thing borrows."""
    return next((stock for words, stock in SHAPES if re.search(words, name.lower())), PLAIN)


def models(names):
    """Where the shapes of these things of New Vegas are."""
    out = {}
    for tag in (b'MISC', b'BOOK', b'KEYM', b'ALCH', b'NOTE', b'INGR'):
        for _, row in next(sources()).named(tag):
            said = dict(row)
            if text(said.get(b'EDID', b'')) in names: out[text(said[b'EDID'])] = text(said[b'MODL'])
    if names - set(out): raise ValueError(('New Vegas has no such thing', sorted(names - set(out))))
    return out


def records(campaign, key, first):
    """The things of ours, for the plugin."""
    wanted, list_ = own(campaign, key, first), catalogue(campaign)
    shapes = models({shape(name) for _, _, name in wanted.values()})
    out = b''
    for number, (form, editor, name) in sorted(wanted.items()):
        _, _, weight, worth = list_[number]
        out += rec('MISC', form, sub('EDID', editor) + sub('OBND', P('<6h', -4, -4, -1, 4, 4, 1)) + sub('FULL', name) + sub('MODL', shapes[shape(name)]) + sub('DATA', P('<if', max(0, worth), max(.1, weight / 2))))
    return out
