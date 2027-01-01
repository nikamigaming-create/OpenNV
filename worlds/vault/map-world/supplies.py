"""The cheat menu: everything of ours without earning it, whole or in parts, and every place of ours without the way there.

One table says what there is. From it come two scripts: one shows a page, the other does what was picked. A slip of paper in the driver's bag opens the
first page, flat and in the headset. Whoever never uses it never hears of it again.
"""
import struct
from collections import namedtuple
import bay, gear, own, wear
from folk import DISH, MENU, OWN
from wastes.crosscountry.records import rec, sub

P, SLIP, OURS = struct.pack, 0xE3E, 'OpenNV.esp'
SPEAKERS = object()
Look = namedtuple('Look', 'place')                                         # how the player's own room looks: like that place
KingTide = namedtuple('KingTide', 'what')                                  # what BayGift.txt does for the one car of bay 2
low = lambda number: number & 0xFFFFFF
clothes = lambda *keys: [(OURS, low(wear.NUMBER[key]), 1) for key in keys]
BUTTERCUP, BOWS, TACK = 'Filthy Casual Buttercup.esp', 'FCArchery.esp', 'Filthy Casual Bighorner Tack.esp'

# Each page: what it says and its lines. A line: its words and what it does: another page, a list of things (mod, number, how many), a look for the player's own room, or a place to go to.
# Lines whose mod is not there say so when they are picked.
PAGES = {
    'start': ('LOST AND FOUND%rTake what you need. Nobody counts.', [('Driver clothes', 'driver'), ('What the others wear', 'others'), ('Food of the house', [(OURS, low(DISH + k), 2) for k in range(len(MENU))]), ('Things of our other mods', 'mods'), ('Take me somewhere', 'places'), ('My room', 'room'), ('Caps', [('FalloutNV.esm', 0xF, 500)])]),
    'driver': ('DRIVER CLOTHES', [('Work clothes, cap and shades', [(OURS, k, 1) for k in (gear.OUTFIT, gear.CAP, gear.SHADES)]), ('Road gear, cap and goggles', [(OURS, k + 3, 1) for k in (gear.OUTFIT, gear.CAP, gear.SHADES)]), ('The jacket', [(OURS, gear.JACKET, 1)]), ('Back', 'start')]),
    'others': ('WHAT THE OTHERS WEAR', [("Skillet's", clothes('cook', 'rag')), ("Mags's", clothes('shop')), ("Tully's", clothes('plaid', 'tullycap')), ("June's", clothes('dress')), ("Harlan's", clothes('suit')), ("Dot's", clothes('driver', 'dotcap')), ('Back', 'start')]),
    'mods': ('THINGS OF OUR OTHER MODS', [("Buttercup's four parts", [(BUTTERCUP, k, 1) for k in range(0x803, 0x807)]), ('Bows and arrows', [(BOWS, k, 1) for k in range(0x800, 0x805)] + [(BOWS, k, 50) for k in range(0x810, 0x818)]), ("Kupo's book", [('Filthy Casual Controls Book.esp', 0x800, 1)]), ('Saddle and tack for a bighorner', [(TACK, k, 1) for k in range(0x800, 0x805)]), ('All four ring speakers', SPEAKERS), ('The King Tide', 'kingtide'), ('Back', 'start')]),
    'kingtide': ('THE KING TIDE%rShe lives in bay 2.', [('The car, before her bay', KingTide(1)), ('Everything her sheet asks for', bay.everything()), ('The whole sheet, crossed off', KingTide(2)), ('Back', 'start')]),
    'places': ('TAKE ME SOMEWHERE', [('The stop on the Long Haul', 0xD01), ('The vault under it', 0x801), ('My room', low(own.STAND)), ('The pumps in Goodsprings', 0xB24), ('Back', 'start')]),
    'room': ('MY ROOM%rHow is it to look? What lies in the boxes stays.', [(f'Like {name}', Look(k)) for k, name in own.NAMES.items()] + [('Back', 'start')])}
ANSWERS = '', '%rIt is in your bag.', '%rThat mod is not switched on.'          # what a page says about the line pressed before
NUMBER = {page: k + 1 for k, page in enumerate(PAGES)}

def slip():
    """The paper itself: used like food, but it does nothing to the body, and it is handed back at once."""
    return rec('ALCH', OWN | SLIP, sub('EDID', 'FCLostAndFound') + sub('OBND', bytes(12)) + sub('FULL', 'Lost and Found Slip') + sub('MODL', r'Clutter\Junk\Paper01.NIF') + sub('ICON', r'Interface\Icons\PipboyImages\Items\items_note.dds') + sub('ETYP', P('<i', -1)) + sub('DATA', P('<f', 0))
               + sub('ENIT', P('<i4s3I', 0, b'\1\0\0\0', 0, 0, 0)) + sub('EFID', 0x14E) + sub('EFIT', P('<IIIIi', 0, 0, 0, 0, 0x10)))

def show():
    """Shows the page the player is on."""
    text = '; Written by map-world/supplies.py: one page of the cheat menu.\nfloat fPage\nfloat fTold\nref rPick\nref rSlip\nbegin function {}\n\tlet rSlip := GetFormFromMod "OpenNV.esp" "000E3E"\n\tif player.GetItemCount rSlip == 0\n\t\tplayer.AddItem rSlip 1 1\n\tendif\n\tlet fPage := player.AuxVarGetFlt "*FCPage"\n\tlet fTold := player.AuxVarGetFlt "*FCPageTold"\n\tplayer.AuxVarSetFlt "*FCPageTold" 0\n\tlet rPick := CompileScript "FCVault/SuppliesPick.txt"\n'
    for page, (says, lines) in PAGES.items():
        for told, answer in enumerate(ANSWERS): text += f'\tif fPage == {NUMBER[page]} && fTold == {told}\n\t\tMessageBoxExAlt rPick "{says}{answer}|' + '|'.join(words for words, _ in lines) + '|That is all"\n\tendif\n'
    return text + 'end\n'

def pick():
    """Does what stands on the pressed button. The page to show next is told to Enter.txt, which opens it once this one is gone."""
    text = '; Written by map-world/supplies.py: what a line of the cheat menu does.\nint iButton\nfloat fPage\nfloat fMissing\nref rThing\nbegin function {iButton}\n\tlet fPage := player.AuxVarGetFlt "*FCPage"\n\tplayer.AuxVarSetFlt "*FCPage" 0\n\tlet fMissing := 0\n'
    for page, (_, lines) in PAGES.items():
        for button, (_, does) in enumerate(lines):
            text += f'\tif fPage == {NUMBER[page]} && iButton == {button}\n'
            if isinstance(does, str): text += f'\t\tplayer.AuxVarSetFlt "*FCPageNext" {NUMBER[does]}\n'
            elif does is SPEAKERS:
                text += f'''        if GetModIndex "FCRing.esp" < 255
            player.AuxVarSetFlt "_FCRingSpeakers" 15
        else
            player.AuxVarSetFlt "*FCPageTold" 2
        endif
        player.AuxVarSetFlt "*FCPageNext" {NUMBER[page]}
'''
            elif isinstance(does, Look): text += f'\t\tlet rThing := CompileScript "FCVault/OwnRoom.txt"\n\t\tCall rThing {does.place}\n\t\tplayer.AuxVarSetFlt "*FCPageNext" {NUMBER[page]}\n'
            elif isinstance(does, KingTide): text += f'\t\tlet rThing := CompileScript "FCVault/BayGift.txt"\n\t\tCall rThing {does.what}\n'
            elif isinstance(does, int):
                if does == 0xB24: text += '\t\tif player.AuxVarGetFlt "_FCPlaces" == 0\n\t\t\tlet rThing := CompileScript "FCVault/Places.txt"\n\t\t\tCall rThing\n\t\tendif\n'
                text += f'\t\tlet rThing := GetFormFromMod "{OURS}" "{does:06X}"\n\t\tplayer.MoveTo rThing\n'
            else:
                for mod, number, count in does: text += f'\t\tlet rThing := GetFormFromMod "{mod}" "{number:06X}"\n\t\tif IsFormValid rThing\n\t\t\tplayer.AddItem rThing {count} 1\n\t\telse\n\t\t\tlet fMissing := 1\n\t\tendif\n'
                text += f'\t\tplayer.AuxVarSetFlt "*FCPageTold" (1 + fMissing)\n\t\tplayer.AuxVarSetFlt "*FCPageNext" {NUMBER[page]}\n'
            text += '\tendif\n'
    return text + 'end\n'
USED = '''; Somebody read the slip. The first page opens as soon as the Pip-Boy is shut, and the slip is back in the bag.
ref rWho
ref rItem
begin function {rWho, rItem}
	player.AuxVarSetFlt "*FCPageNext" 1
end
'''
ALWAYS = '\n; The slip that opens the cheat menu.\nref rSlip\nref rUsed\nlet rSlip := GetFormFromMod "OpenNV.esp" "000E3E"\nlet rUsed := CompileScript "FCVault/SuppliesUsed.txt"\nSetOnUseAidItemEventHandler rUsed 1 rSlip\n'

def written(functions, start):
    """``functions``: the folder of the scripts. ``start``: the script that runs when the program starts."""
    for name, text in (('Supplies', show()), ('SuppliesPick', pick()), ('SuppliesUsed', USED)): (functions / f'{name}.txt').write_text(text)
    start.write_text(start.read_text() + ALWAYS)
