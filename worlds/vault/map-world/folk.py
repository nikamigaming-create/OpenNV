"""Who is at the stop: a cook, somebody with a shop, a driver, two guests and the dog, what they say, and what they sell.

Faces are borrowed from people of New Vegas while building, on the builder's own PC. Names, words, voices and dishes are ours.
"""
import struct, zlib
from collections import namedtuple
from math import radians
from shapes import DATA
from wastes.crosscountry.records import group, rec, sub

P, OWN = struct.pack, 1 << 24
PERSON, HERE, STOCK, STOCK_HERE, VOICE, HANG, DISH, QUEST = (OWN | k for k in (0xE00, 0xE10, 0xE18, 0xE20, 0xE28, 0xE30, 0xE38, 0xE48))
TOPIC, LINE, GREETING, SANDBOX = OWN | 0xE50, OWN | 0xE80, 0xC8, 12
TALK = 'FCHaulTalk'                                                      # ten letters, as the game cuts names of sound files there
CAPS, CLASS, DOG = 0xF, 0x11EB4F, 0x167E46
WOMAN, FOOD, GOODS = 1, 0x34, 0x47F                                     # what a merchant deals in: food, drink and chems, or whatever there is
TRADE = b'\x73\x11\x02\x00\x00\x00'                                    # ShowBarterMenu

# name, woman, face, place and turn, how far they wander, clothes, what they deal in, and their two voices with the mix and the pace
# ``away``: waits unseen until its place is set out in another land, and then keeps to where it was put.
Person = namedtuple('Person', 'name woman face at roams wears deals voice away', defaults=(False,))
FOLK = [Person('Skillet', 0, 0x1532FD, (110, 2100, 40, 90), 160, (0x0EF1CC, 0x073D57), FOOD, ('am_puck', 'am_fenrir', .4, .95)),
        Person('Mags', 1, 0x120B98, (150, 130, 24, 90), 130, (0x0FD561,), GOODS, ('af_sarah', 'af_aoede', .45, .95)),
        Person('Tully', 0, 0x1543C6, (820, -1250, 0, 60), 260, (0x0EF1CB, 0x028FF9), 0, ('am_santa', 'am_onyx', .43, .93)),
        Person('June', 1, 0x120BA8, (360, 1950, 40, 270), 900, (0x01BA00,), 0, ('af_heart', 'af_nova', .22, 1.)),
        Person('Harlan', 0, 0x120B9C, (380, 2450, 40, 270), 900, (0x0EF1CD,), 0, ('am_michael', 'am_echo', .3, .94)),
        Person('Dot', 1, 0x120EAE, (-3000, 0, -600, 0), 200, (0x0EF1CB, 0x028FF9), 0, ('af_kore', 'af_jessica', .3, .95), True)]
DOG_AT, DOG_ROAMS = (30, 290, 24, 90), 500

# What each of them says: the greeting first, then what can be asked. A star opens the shop, an arrow starts a ride:
# > to the stop, < to Goodsprings.
SAID = {'Skillet': [('', "Sit anywhere. If it moves, that's not a chair. That's lunch."),
                    ("What's good today?", "Good is a strong word. The waffles are hot and the gecko is dead. I checked twice."),
                    ('*Let me see the menu.', "Eat it here or eat it on the road. Nobody eats it twice by accident."),
                    ('Has anybody ever died of this?', "Of the food? No. In the middle of it? Twice.")],
        'Mags': [('', "Look who climbed out of the floor. Wren said you'd be along."),
                 ('*What are you selling?', "Whatever people leave behind. Some of them meant to."),
                 ('How do I get out of here?', "Same way as from anywhere. You find somebody with wheels, or you pay for wheels, or you bring your own. Or you walk. People do walk. We keep their mail."),
                 ('Who is Wren?', "Wren runs the place. You'll hear Wren a long time before you see Wren. When the radio talks to you, answer it. That's all Wren asks.")],
        'Tully': [('', "Don't lean on the truck. She leans back."),
                  ('Where are you headed?', "Wherever the gas says. Today the gas says sit down and have a waffle."),
                  ('Is it safe to ride with strangers?', "I've had a preacher, a dentist, and a man with no ears in that seat. It was the dentist who pulled the knife."),
                  ('<Can you take me to Goodsprings?', "Goodsprings it is. Say goodbye to the waffles."),
                  ("What's out there?", "Road, mostly. Then a light where there shouldn't be one. You see a light like that, you don't slow down.")],
        'June': [('', "I only stopped for coffee. That was in the spring."),
                 ('Where are you going?', "East. Everybody says don't. That's how I know there's something there.")],
        'Harlan': [('', "If a fellow in a white car asks, I was never here."),
                   ('Who is in the white car?', "Nobody. That's the trouble with it. It comes up behind you, it's clean as a plate, and there is nobody in it.")],
        'Dot': [('', "If you're selling, no. If you're begging, no. If you're leaving, get in line."),
                ('>Can you take me to the Long Haul?', "Get in. Feet off the dash, and don't touch the radio. It's been touching back."),
                ('What does a ride cost?', "Nothing. Wren pays me in waffles."),
                ('And if I want to go by myself?', "Then bring something with wheels. Or walk. It's only a road. It doesn't care how you come.")]}

# The menu: name, looks like which of New Vegas's dishes and its picture, caps, weight, health each second and for how long, how filling, and rads each second.
Dish = namedtuple('Dish', 'name model icon caps weight heals lasts fills rads')
MENU = [Dish('Gecko and Waffles', r'clutter\food\NVGeckoSteak.NIF', 'items_steak.dds', 14, .8, 3, 25, 120, 0),
        Dish('Fire Ant Popcorn', r'clutter\food\fireantmeat.NIF', 'items_ant_meat.dds', 9, .3, 2, 15, 50, 0),
        Dish('Two-Headed Cheeseburger', r'Clutter\Food\Steak01.NIF', 'items_steak.dds', 18, 1., 4, 25, 160, 0),
        Dish('Truck Stop Sushi', r'Clutter\Food\MirelurkCake01.NIF', 'items_steak.dds', 6, .4, 6, 20, 90, 2),
        Dish('Yesterday', r'Clutter\Food\RatStew01.NIF', 'items_steak.dds', 3, 1., 1, 30, 140, 1),
        Dish("Skillet's Dare", r'Clutter\Food\MoleMeat01.NIF', 'items_ant_meat.dds', 25, 1.2, 8, 30, 200, 4)]
DRINKS = [(0x103B1E, 8), (0x15197, 4), (0x01519D, 3), (0x031949, 3), (0x01519B, 3)]                        # beside the menu: sarsaparilla and what anybody would expect
SHELF = [(0x015169, 5), (0x0151A3, 4), (0x025421, 1), (0x070CD4, 0), (0x174B42, 2), (0x177DAF, 1), (0x17B5F4, 2), (0x17400E, 1), (0x028FF9, 1), (0x0340CD, 1)]

def spoken():
    """Every line: its number, who says it, the topic's name, what is asked, what is said, and what comes of it: * the shop, > or < a ride."""
    k = 0
    for person in FOLK:
        for n, (asked, said) in enumerate(SAID[person.name]):
            topic = f'FCHaul{person.name[:6]:x<6}{n:03}' if asked else 'GREETING'; assert not asked or len(topic) == 15
            yield LINE + k, person, topic, asked.lstrip('*<>'), said, asked[:1] if asked[:1] in ('*', '<', '>') else ''; k += 1

def sound(number, person, topic): return f'fc{person.name.lower()}/{TALK}_{topic}_{number & 0xFFFFFF:08x}_1'.lower()

def _fields(raw):
    at = 0
    while at + 6 <= len(raw): size = struct.unpack_from('<H', raw, at + 4)[0]; yield raw[at:at + 4].decode(), raw[at + 6:at + 6 + size]; at += 6 + size

def _borrowed(kind, numbers):
    """The wanted records of the player's own game, by number."""
    book = (DATA / 'FalloutNV.esm').read_bytes(); at, got = 24 + struct.unpack_from('<I', book, 4)[0], {}
    while at < len(book):
        size, label = struct.unpack_from('<I', book, at + 4)[0], book[at + 8:at + 12]; k = at + 24
        while label == kind and k < at + size and len(got) < len(numbers):
            long, flags, number = struct.unpack_from('<3I', book, k + 4)
            if number in numbers: raw = book[k + 24:k + 24 + long]; got[number] = list(_fields(zlib.decompress(raw[4:]) if flags & 0x40000 else raw))
            k += 24 + (long if book[k:k + 4] != b'GRUP' else long - 24)
        at += size
    return got

EMPTY = sub('SCHR', bytes(18) + b'\1\0')
def _routine(number, name, roams, away):
    """Stays about the place it was put, sits, eats, leans and talks as it pleases."""
    done = b''.join(sub(when, b'') + sub('INAM', 0) + EMPTY + sub('TNAM', 0) for when in ('POBA', 'POEA', 'POCA'))
    return rec('PACK', number, sub('EDID', name) + sub('PKDT', P('<IBBHI', 0, SANDBOX, 0, 0, 0x22 if roams < 200 else 0x02)) + sub('PLDT', P('<iIi', 2 if away else 3, 0, roams)) + sub('PSDT', bytes.fromhex('ffff00ff00000000')) + done)

def _person(k, person, face):
    keep = ('OBND', 'MODL', 'RNAM', 'EAMT', 'DATA', 'DNAM', 'PNAM', 'HNAM', 'LNAM', 'ENAM', 'HCLR', 'ZNAM', 'NAM4', 'FGGS', 'FGGA', 'FGTS', 'NAM5', 'NAM6', 'NAM7'); said = sub('EDID', 'FC' + person.name)
    for tag, data in face:
        if tag == 'ACBS': data = P('<I', 0x12 | person.woman) + data[4:8] + P('<H', 8) + data[10:22] + bytes(2)        # cannot be killed for good, and wears no template
        elif tag == 'AIDT': data = bytes((0, 3, 50, 50, 0, 0, 0, 0)) + P('<I', person.deals) + bytes(8)
        elif tag == 'CNAM': said += sub('PKID', HANG + k); data = P('<I', CLASS)
        elif tag not in keep: continue
        said += sub(tag, data)
        if tag == 'OBND': said += sub('FULL', person.name)
        if tag == 'ACBS': said += sub('VTCK', VOICE + k)
        if tag == 'EAMT': said += b''.join(sub('CNTO', P('<Ii', thing, 1)) for thing in person.wears)
    return rec('NPC_', PERSON + k, said)

def _dog(face):
    drop = ('EDID', 'FULL', 'TPLT', 'INAM', 'PKID', 'SNAM', 'SCRI'); said = sub('EDID', 'FCDog')
    for tag, data in face:
        if tag in drop: continue
        if tag == 'ACBS': data = P('<I', struct.unpack('<I', data[:4])[0] | 2) + data[4:22] + bytes(2)
        if tag == 'AIDT': data = bytes((0, 4, 50, 50, 0, 0, 0, 0)) + bytes(12)
        if tag == 'DATA': said += sub('PKID', HANG + len(FOLK))
        said += sub(tag, data)
        if tag == 'OBND': said += sub('FULL', 'Dog')
    return rec('CREA', PERSON + len(FOLK), said)

def _dish(k, dish):
    effects = [(0x14E, dish.heals, dish.lasts, 0x10), (0x162BCC, dish.fills, 0, 0x4A)] + [(0x20516, dish.rads, dish.lasts, 0x36)] * bool(dish.rads)
    return rec('ALCH', DISH + k, sub('EDID', f'FCDish{k}') + sub('OBND', bytes(12)) + sub('FULL', dish.name) + sub('MODL', dish.model) + sub('ICON', r'Interface\Icons\PipboyImages\Items' '\\' + dish.icon) + sub('ETYP', 12) + sub('DATA', P('<f', dish.weight))
               + sub('ENIT', P('<i4s3I', dish.caps, b'\3\0\0\0', 0, 0, 0x02D48D)) + b''.join(sub('EFID', what) + sub('EFIT', P('<IIIIi', much, 0, lasts, 0, on)) for what, much, lasts, on in effects))

def _talk():
    """The lines as the game wants them: greetings join its own list, each question is a topic of its own."""
    known = _borrowed(b'DIAL', {GREETING})[GREETING]; hello = b''.join(sub(tag, data) + (sub('QSTI', QUEST) if tag == 'EDID' else b'') for tag, data in known if tag not in ('INFC', 'INFX')); greetings = topics = b''
    for k, (number, person, topic, asked, said, does) in enumerate(spoken()):
        is_them = sub('CTDA', P('<IfIIIII', 0, 1., 72, PERSON + FOLK.index(person), 0, 0, 0)); script = sub('SCHR', P('<4IHH', 0, 0, len(TRADE), 0, 0, 1)) + sub('SCDA', TRADE) + sub('SCTX', b'ShowBarterMenu') if does == '*' else EMPTY
        line = rec('INFO', number, sub('DATA', bytes(4)) + sub('QSTI', QUEST) + sub('TRDT', P('<IIIB3xIB3x', 0, 50, 0, 1, 0, 1)) + sub('NAM1', said) + sub('NAM2', '') + sub('NAM3', '') + is_them + script + sub('NEXT', b'') + EMPTY + sub('ANAM', PERSON + FOLK.index(person)))
        if not asked: greetings += line; continue
        topics += rec('DIAL', TOPIC + k, sub('EDID', topic) + sub('QSTI', QUEST) + sub('FULL', asked) + sub('PNAM', P('<f', 60 - int(topic[-3:]))) + sub('DATA', b'\0\2')) + group(TOPIC + k, 7, line)
    return rec('DIAL', GREETING, hello) + group(GREETING, 7, greetings) + topics

def made():
    """The records by kind, in the game's own order, and who stands where."""
    faces = _borrowed(b'NPC_', {p.face for p in FOLK}); people = b''.join(_person(k, p, faces[p.face]) for k, p in enumerate(FOLK)); n = len(FOLK)
    stock = [('Skillet', [(CAPS, 220)] + [(DISH + k, 4) for k in range(len(MENU))] + DRINKS), ('Mags', [(CAPS, 480)] + [s for s in SHELF if s[1]])]; names = [p.name for p in FOLK]
    chests = b''.join(rec('CONT', STOCK + k, sub('EDID', f'FCStock{name}') + sub('OBND', bytes(12)) + sub('FULL', name) + sub('MODL', r'Clutter\Footlocker\Footlocker01.NIF') + b''.join(sub('CNTO', P('<Ii', *thing)) for thing in things) + sub('DATA', b'\2' + bytes(4))) for k, (name, things) in enumerate(stock))
    before = {b'CONT': chests, b'NPC_': people, b'CREA': _dog(_borrowed(b'CREA', {DOG})[DOG]), b'ALCH': b''.join(_dish(k, d) for k, d in enumerate(MENU))}
    quest = rec('QUST', QUEST, sub('EDID', TALK) + sub('FULL', 'The Long Haul') + sub('DATA', P('<BB2xf', 0x11, 50, 0)))
    routines = b''.join(_routine(HANG + k, f'FC{name}Day', roams, away) for k, (name, roams, away) in enumerate([(p.name, p.roams, p.away) for p in FOLK] + [('Dog', DOG_ROAMS, False)]))
    voices = b''.join(rec('VTYP', VOICE + k, sub('EDID', 'FC' + p.name) + sub('DNAM', bytes([1 | 2 * p.woman]))) for k, p in enumerate(FOLK))
    at = lambda kind, number, base, x, y, z, turn, more=b'', away=False: rec(kind, number, sub('NAME', base) + more + sub('DATA', P('<6f', x, y, z, 0, 0, radians(turn))), 0xC00 if away else 0x400)
    here = b''.join(at('ACHR', HERE + k, PERSON + k, *p.at, sub('XMRC', STOCK_HERE + [s[0] for s in stock].index(p.name)) if p.deals else b'', p.away) for k, p in enumerate(FOLK)) + at('ACRE', HERE + n, PERSON + n, *DOG_AT)
    here += b''.join(at('REFR', STOCK_HERE + k, STOCK + k, -3000 - 200 * k, 0, -600, 0) for k in range(len(stock)))
    return b''.join(group(kind, 0, data) for kind, data in before.items()), group('DIAL', 0, _talk()), quest, group('PACK', 0, routines) + group('VTYP', 0, voices), here

def rides():
    """The script that makes the asking for a ride start one. It runs once, when the program starts."""
    lines = ''.join(f'let rLine := GetFormFromMod "OpenNV.esp" "{number & 0xFFFFFF:06X}"\nSetOnDialogTopicEventHandler {"rOut" if does == ">" else "rBack"} 1 rLine\n' for number, *_, does in spoken() if does in ('<', '>'))
    return '; Written by map-world/folk.py: who asks a driver for a ride gets one as soon as the talk is over.\nref rOut\nref rBack\nref rLine\nlet rOut := CompileScript "FCVault/RideOut.txt"\nlet rBack := CompileScript "FCVault/RideBack.txt"\n' + lines
