"""What a driver of the Long Haul owns: the kit, clean and worn by the road, the bag it waits in, Wren's note and the first quest."""
import struct
from wastes.crosscountry.records import group, rec, sub

P, OWN = struct.pack, 1 << 24
UPPER, HEAD, EYES = 0x4, 0x600, 0x4800                                   # what a piece covers
OUTFIT, CAP, SHADES = 0xB10, 0xB11, 0xB12                               # the numbers of the clean ones; the worn ones follow three later
BAG, BAG_HERE, MARK, NOTE, QUEST, NOTE2, JACKET, NOTE3 = 0xB18, 0xB19, 0xB1A, 0xB1B, 0xB1C, 0xB1D, 0xB1E, 0xE50
TAKE, PUT = 0x01954D, 0x01954E                                          # the game's sounds for clothes

# name, what it covers, New Vegas's own model for him and for her with the ones on the ground, its picture, caps, health, weight, armour
CAP_MODEL, SHADES_MODEL = r'Armor\HeadGear\Hat1950sCap\Hat1950sAdultCap', r'Characters\Hair\Shades'
KIT = {
    OUTFIT: ('Long Haul Work Clothes', UPPER, None, 60, 150, 2., 2), CAP: ('Long Haul Cap', HEAD, (CAP_MODEL + '.NIF', CAP_MODEL + 'GO.NIF'), 10, 40, 1., 0),
    SHADES: ('Long Haul Shades', EYES, (SHADES_MODEL + '.NIF', SHADES_MODEL + 'GO.NIF'), 15, 60, 0., 0),
    OUTFIT + 3: ('Long Haul Road Gear', UPPER, None, 180, 250, 8., 8), CAP + 3: ('Long Haul Road Cap', HEAD, (CAP_MODEL + '.NIF', CAP_MODEL + 'GO.NIF'), 15, 60, 1., 1),
    SHADES + 3: ('Long Haul Road Goggles', EYES, None, 25, 80, 1., 0), JACKET: ('Long Haul Jacket', UPPER, None, 120, 180, 4., 4)}
PICTURE = r'Interface\Icons\PipboyImages\Apparel' '\\'

BODY = r'armor\republicans\republican'
# Seen on the driver in the vault: a plaid shirt with braces, jeans and a shoulder bag; black leather with an arm of steel; and a jacket full of patches.
LOOKS = {OUTFIT: ((BODY + '_01.NIF', BODY + '_01_GO.NIF', BODY + 'F_01.NIF', BODY + 'F_01_GO.NIF'), 'apparel_republican_outfit.dds'),
         OUTFIT + 3: ((r'Armor\LeatherArmor\M\OutfitM.NIF', r'Armor\LeatherArmor\M\GO.NIF', r'Armor\LeatherArmor\F\OutfitF.NIF', r'Armor\LeatherArmor\M\GO.NIF'), 'appearal_leather_armor.dds'),
         JACKET: ((r'armor\boomers\Boomer_Outfit02.NIF', r'armor\boomers\Boomer_Outfit02_GO.NIF', r'armor\boomers\Boomer_Outfit02_F.NIF', r'armor\boomers\Boomer_Outfit02_GO.NIF'), 'apperal_red_jumpsuit.dds'),
         SHADES + 3: ((r'Armor\HeadGear\WastelandClothing03\M\gogglesWastelandClothing03.NIF', r'Armor\HeadGear\WastelandClothing03\M\gogglesWastelandClothing03GO.NIF'), 'apperal_slaver_outfit_3_goggles.dds')}

LETTER = """Driver,

They told me you were dead. That is twice now. I said wait and see.

Your things are in the bag. I washed them. The rest does not wash out.

I don't know how much you remember, so here is the short of it. You drive for the Long Haul. You went out with a load and you did not come back with it. Nobody here is asking about the load.

Go to the old gas station. Out of the doctor's door, north and west, up the slope past the houses. It has a round sign and nobody has sold gas there since before your grandmother was born.

Remember this if you remember nothing else. When you have to get out of a place, any place, look for the station. That is how we find each other.

The dog still sleeps at the door.

Come home.

Wren"""

BORN = """Driver,

You will not know this hand. You have never met me, and you have known me for years.

The cap is yours. So is the rest. It has been waiting beside this door since before you could walk, and nobody down there could say who put it here.

You drive for the Long Haul. You went out with two copying machines and one of them got there. She who sat beside you got there too, she says a door opened. The other machine they pulled out of the river still warm. The window on it says COPIES 1, and nobody at the clinic will tell me of what.

I did not ask twice. You sound the same to me.

Seventy-seven is out of the river as well. The sheet in this bag says where she stands. What she needs:

- The tank drained until it runs clear. Half of it is river.
- The contacts cleaned and dried. The distributor is full of grit.
- Somebody who knows which way her door sticks. That is you.

Out there you will not be able to see at first. Give it a minute. Then go down the hill to the houses. They used to call it Springvale. The road runs through it, what is left of it.

The dog still sleeps at the door.

Come home.

Wren"""

# On the workbench of bay 2, before anybody has come for it. K.T. is no person: it is the King Tide, the car in the drowned hotel's garage (worlds/docs/story.md, "Valet Parking").
SLIP = """THE LONG HAUL
BAY 2 - BOOKING

Held for: K. T.
From: October 22, 2077
Until: collected
Paid: yes

Keep it dry. Keep the lights on.
Not over the radio.


Under it, in pencil:

Who is Katie?


And under that, in another hand:

Wrong question."""

def armour(own, name, slots, models, picture, caps, health, weight, holds, bag={}):
    him, his, her, hers = models if len(models) == 4 else (*models, '', '')
    said = sub('EDID', 'FC' + name.replace(' ', '')) + sub('OBND', bytes(12)) + sub('FULL', name) + sub('BMDT', P('<II', slots, 0)) + sub('MODL', him) + (sub('MODS', bag[him.lower()]) if him.lower() in bag else b'') + (sub('MODD', b'\1') if slots != UPPER else b'') + sub('MOD2', his) + sub('ICON', PICTURE + picture)
    if her: said += sub('MOD3', her) + (sub('MO3S', bag[her.lower()]) if her.lower() in bag else b'') + sub('MOD4', hers)
    return rec('ARMO', OWN | own, said + sub('ETYP', P('<i', 7 if slots == UPPER else 8)) + sub('YNAM', P('<I', TAKE)) + sub('ZNAM', P('<I', PUT)) + sub('DATA', P('<IIf', caps, health, weight)) + sub('DNAM', P('<hHfI', 0, 0, holds, 0)))

def quest():
    empty = sub('SCHR', bytes(18) + b'\1\0'); stage = lambda number, ends, log: sub('INDX', P('<h', number)) + sub('QSDT', bytes([ends])) + sub('CNAM', log) + empty
    return rec('QUST', OWN | QUEST, sub('EDID', 'FCBackToTheRoad') + sub('FULL', 'Back to the Road') + sub('DATA', b'\0\x37\0\0' + P('<f', 0))
               + stage(10, 0, 'My things were waiting at the door, with a note from somebody called Wren. I drive for the Long Haul, it says. I am to look for the station.')
               + stage(20, 1, 'This is the way to the road that Wren wrote about.') + sub('QOBJ', P('<i', 10)) + sub('NNAM', 'Get to the old gas station in Goodsprings.') + sub('QSTA', P('<II', OWN | MARK, 0)) + sub('QOBJ', P('<i', 11)) + sub('NNAM', 'Get to the road at Springvale.') + sub('QSTA', P('<II', OWN | MARK, 0)))

def letter(own, name, text, title="Wren's Note", model=r'Clutter\Junk\Paper01.NIF'):
    """A paper that the player can read and keep."""
    return rec('NOTE', OWN | own, sub('EDID', name) + sub('OBND', bytes(12)) + sub('FULL', title) + sub('MODL', model) + sub('DATA', b'\1') + sub('TNAM', text.replace('\n', '\r\n')))

def made(looks, bag):
    """``looks``: for each number of the kit without a model of its own here, the models and the picture. ``bag``: for each model with a shoulder bag, our patch on it. Gives the records by kind and the two things that stand in the vault until they are needed."""
    clothes = b''
    for own, (name, slots, models, *worth) in KIT.items(): clothes += armour(own, name, slots, models or looks[own][0], {CAP: 'apperal_baseball_cap.dds', CAP + 3: 'apperal_baseball_cap.dds', SHADES: 'apperal_shades.dds'}.get(own) or looks[own][1], *worth, bag)
    bag = rec('CONT', OWN | BAG, sub('EDID', 'FCLongHaulBag') + sub('OBND', P('<6h', -20, -10, 0, 20, 10, 16)) + sub('FULL', 'Your Bag') + sub('MODL', r'clutter\junk\dufflebag.NIF')
              + b''.join(sub('CNTO', P('<Ii', form, count)) for form, count in ((OWN | OUTFIT + 3, 1), (OWN | CAP + 3, 1), (OWN | SHADES + 3, 1), (OWN | JACKET, 1), (OWN | 0xE3E, 1), (0x015169, 2), (0x0151A3, 2))) + sub('DATA', bytes(5)) + sub('SNAM', P('<I', PUT)) + sub('QNAM', P('<I', TAKE)))
    away = lambda own, base: rec('REFR', OWN | own, sub('NAME', P('<I', base)) + sub('DATA', P('<6f', 0, -1700, -900, 0, 0, 0)), 0x400)
    return group('ARMO', 0, clothes) + group('CONT', 0, bag) + group('NOTE', 0, letter(NOTE, 'FCWrenMojave', LETTER) + letter(NOTE2, 'FCWrenCapital', BORN) + letter(NOTE3, 'FCBayTwo', SLIP, 'Bay 2 Booking', r'Clutter\Office\Clipboard03.NIF')), quest(), away(BAG_HERE, OWN | BAG) + away(MARK, 0x3B)
