"""The two questions a driver asks after the crash.

made(out) writes original key art and the DriverQuests UDF into a fresh hall.
Append its KEYM, NOTE and QUST groups before hall.ordered. The hall owns the
arrival bag and supplies the actual persistent truck and home references.
"""
from pathlib import Path
from struct import pack

from PIL import Image, ImageDraw
import numpy as np

import build as b
import gear
import license_machine as enamel
from wastes.crosscountry.records import group, rec, sub


WHO, TRUCK, KEY, FIRST_REPORT = 0x1900, 0x1901, 0x1902, 0x1904
MESH = r'OpenNV\Fleet77Key.nif'
ICON = r'Interface\Icons\OpenNV\Fleet77Key.dds'
SMALL = r'Interface\Icons\OpenNV\Fleet77KeySmall.dds'
FUNCTION = 'nvse/user_defined_functions/FCVault/DriverQuests.txt'

# Each destination has four possible accounts for a human driver. The other
# drivers have their own crossroads instead, regardless of the random draw.
ROUTES = (
    ('Mojave', 'Goodsprings / One pool table', (
        'You stopped for a boy with a lamp. A cable brought the post down on your hood. '
        'The boy saw two men take 77. When we found it they had pulled the battery.',
        'The tow ticket has no name on it. The boy remembered where they dropped 77. '
        'Check the battery cutoff before you try to start it.',
        'You swerved to miss a white car. Three slabs of slate came loose. '
        'The front of 77 folded in on the fan. There should be a jack in the rear locker.',
        'The bride heard your horn. She says 77 rolled to a stop with the cutoff tripped. '
        'She tore a strip off her veil for your arm.',
    )),
    ('Capital', 'Capital Wasteland / Two copiers', (
        'You got the woman in labor to the far bank. Then the span gave way under 77. '
        'The clinic dried your card under a lamp and put your name on a surrogate birth record.',
        'You sent the woman back to the clinic with your wallet. The bridge went down with you in the cab. '
        'A medic copied all seven scores off your card onto a surrogate chart.',
        'You opened the failing cold bed. The woman got out and the emergency seal shut you in. '
        'Two centuries went by before a salvage crew found the release on the outside of 77.',
        'You split the power between both cold beds. When the crew hooked up a generator, '
        'only one alarm came back on. They found your license taped to the frost on the glass.',
    )),
)
CROSSROADS = (
    'You showed the toll clerk your old license. She had the carbon in her booth. '
    'When the roof fell, she hauled you out by the belt. She says the two of you used to have noses.',
    'You let the toll clerk take the wheel through the fallout. A tire blew and she carried you the last mile. '
    'Those teeth marks on the card are hers. She says you owe her a new hat.',
    'You pulled the door off the prison truck for six people. That set off a rifle wired to the empty seat. '
    'The one who took you for a guard pinned your license to your coat before the stretcher came.',
    'You traded 77 for six prisoners. The guard drove off with the truck. '
    'The six dug you out of the wreck. One of them remembers your face from before you grew so big.',
    'You gave the salvage beacon your name instead of your serial number. The register came back marked LIVING. '
    'The crew crossed out the price of your parts and called an ambulance.',
    'You cut the wire to the salvage beacon. The last battery ran flat in traffic. '
    'The tow mechanic found your license in the fuse box and signed for a driver as well as a truck.',
)
MOJAVE_COPY = (
    "The clip held two jobs. The slate stayed with 77. You took the sealed parcel up the hill on foot. "
    "The second slip is signed Courier Six, in the same hand as your license. "
    "Somebody in a checkered coat asked after that parcel in Goodsprings. "
    "Whoever dug you out left the license in your coat. The parcel was gone."
)
SIGNATURE = ("I pulled the first bill of lading we ever wrote for 77. Your driver file was stapled to the back. "
             "Same name as the card in your hand. Same seven scores. The signature is two hundred years old.\n\n"
             "You drove for the Long Haul then. You still do.\n\nWren")


def reports():
    for destination, (slug, route, accounts) in enumerate(ROUTES):
        for n, account in enumerate(accounts + CROSSROADS):
            number = FIRST_REPORT + destination * 10 + n
            if destination == 0:
                account += '\n\n' + MOJAVE_COPY
            text = f'ACROSS AMERICA   /   PLATE 77\n{route}\n\n{account}\n\n{SIGNATURE}'
            data = sub('EDID', f'FCDispatch77{slug}{n}') + sub('OBND', bytes(12))
            data += sub('FULL', 'Dispatch Report - Plate 77') + sub('DATA', b'\1')
            yield rec('NOTE', b.OWN | number, data + sub('TNAM', text.replace('\n', '\r\n')))


def key_model():
    """Brass ignition key, with the same enamel and lettering as the license machine."""
    key = enamel.Cabinet()
    key.panel(1.55, .16, 4.8, .9, .16, .13, .26, enamel.BRASS, 'metal')
    key.panel(1.54, .3, 4.5, .14, .05, .14, .03, enamel.STEEL, 'metal')
    for x, length in ((.3, .32), (1.35, .62), (2.1, .38), (3.25, .55)):
        key.panel(x, -.26 - length / 2, .52, length + .09, .1, .11, .22, enamel.BRASS, 'metal')
    key.panel(-2.1, 0, 3.8, 3., .86, .23, .46, enamel.BRASS, 'metal')
    key.panel(-2.1, 0, 3.36, 2.58, .69, .25, .1, enamel.TEAL)
    key.label('77', -1.88, 0, 1.93, 1.55, .265, enamel.IVORY)
    key.dial(-3.34, 0, [(.26, .24, enamel.BRASS), (.24, .28, enamel.BRASS), (.18, .28, enamel.DARK)])
    parts = key.pieces()
    for piece in parts:
        for mesh in piece.meshes:
            for v in (mesh.v, mesh.n):
                v[:, 1], v[:, 2] = v[:, 2].copy(), -v[:, 1]
    return b.model('FCFleet77Key', parts)


def key_icon():
    image = Image.new('RGBA', (128, 128))
    ink = ImageDraw.Draw(image)
    ink.rounded_rectangle((3, 38, 60, 89), radius=12, fill='white')
    ink.ellipse((8, 60, 15, 67), fill=0)
    for x in (19, 38):
        ink.line([(x, 51), (x + 13, 51), (x + 4, 77)], fill=0, width=5)
    ink.rectangle((59, 54, 124, 68), fill='white')
    for x, depth in ((64, 75), (81, 81), (94, 75), (111, 79)):
        ink.rectangle((x, 68, x + 7, depth), fill='white')
    return image


def ignition():
    data = sub('EDID', 'FCFleet77Key') + sub('OBND', pack('<6h', -4, -2, -1, 4, 2, 1))
    data += sub('FULL', 'Fleet 77 Ignition Key') + sub('MODL', MESH)
    data += sub('ICON', ICON) + sub('MICO', SMALL) + sub('DATA', bytes(8))
    return rec('KEYM', b.OWN | KEY, data)


def quest(number, name, title, stages, objectives):
    data = sub('EDID', name) + sub('FULL', title) + sub('DATA', b'\0\x37' + bytes(6))
    for stage, log in stages.items():
        data += sub('INDX', pack('<h', stage)) + sub('QSDT', bytes([stage == max(stages)]))
        data += sub('CNAM', log) + sub('SCHR', bytes(18) + b'\1\0')
    for objective, text in objectives.items():
        data += sub('QOBJ', pack('<i', objective)) + sub('NNAM', text)
        # JIP replaces this one target before displaying the objective. A
        # report already in the Pip-Boy needs no pointer to an empty bag.
        if number != WHO or objective != 21:
            data += sub('QSTA', pack('<II', b.OWN | gear.BAG_HERE, 0))
    return rec('QUST', b.OWN | number, data)


def questions():
    identity = quest(WHO, 'FCWhoAmI', 'Who Am I?', {
        10: "I've got an Across America driver's license. I need a good look at it.",
        20: "That's my face on the license. My bag might tell me what happened.",
        30: "Wren matched my license to a bill of lading from two hundred years ago. I drove truck 77 for the Long Haul.",
    }, {
        10: "Examine your Across America driver's license in the Aid tab.",
        20: "Find the dispatch report for plate 77 in your bag.",
        21: "Read Dispatch Report - Plate 77 once you have a Pip-Boy.",
    })
    truck = quest(TRUCK, 'FCWheresMyTruck', 'Where’s My Truck?', {
        10: "There's a brass key in the bottom of my bag. The tag says 77.",
        20: "I've got the ignition key. Somewhere out there is a truck with 77 on the plate.",
        30: "That's my truck. I'll need to get it running before I can take it home.",
        40: "I got the engine running. Time to take 77 home.",
        45: "I had help getting 77 running again. I owe them a ride.",
        50: "I brought 77 home under its own power.",
    }, {
        10: "Take the Fleet 77 ignition key from your bag.",
        20: "Find the missing truck with plate 77.",
        30: "Get truck 77 running yourself or arrange for help.",
        40: "Drive truck 77 home.",
    })
    return identity + truck


def made(out, *, include_script=True):
    out = Path(out)
    icon = key_icon()
    files = {
        'meshes/' + MESH.replace('\\', '/'): key_model(),
        'textures/' + ICON.replace('\\', '/'): b.dds(np.asarray(icon)),
        'textures/' + SMALL.replace('\\', '/'): b.dds(np.asarray(icon.resize((32, 32)))),
    }
    if include_script:
        files[FUNCTION] = (Path(__file__).with_name('begin') / 'DriverQuests.txt').read_bytes()
    data = group('KEYM', 0, ignition()) + group('NOTE', 0, b''.join(reports()))
    data += group('QUST', 0, questions())
    if any((out / path).exists() for path in files):
        raise FileExistsError('Build driver quests into an empty slot')
    for relative, payload in files.items():
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(payload)
    return data
