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
        'Driver stopped for a boy with a lamp and got out. No word after that. '
        '77 was run down to the pumps. Battery pulled and sold. Lamp left in the cab, glass missing.',
        'Driver did not stop for the boy with the lamp. There was a cable across the road with a post on the end of it. '
        'Front of 77 folded in on the fan. Should be a jack in the rear locker.',
        'Driver swerved to miss a white car. Three slabs of slate came loose. '
        'Front of 77 folded in on the fan. Should be a jack in the rear locker.',
        'The bride heard the horn. Says 77 rolled to a stop with the cutoff tripped. '
        "She tied up the driver's arm with her veil.",
    )),
    ('Capital', 'Capital Wasteland / Two copiers', (
        'Bridge gave way under 77. Driver opened the passenger door from the inside and the passenger walked home. '
        'One copier delivered, dry. The other came up with the truck, still warm. Its window says COPIES 1.',
        'Bridge gave way under 77. River opened the passenger door. The passenger got to the bank. '
        'One copier delivered, dry. The other came up with the truck, still warm. Its window says COPIES 1.',
        'Driver opened the failing cold bed. The woman got out. The emergency seal shut with the driver inside. '
        'Salvage crew found the release. It was on the outside.',
        'Driver split the power between both cold beds. Crew hooked up a generator. '
        'Only one alarm came back on. License was taped to the glass, under the frost.',
    )),
)
CROSSROADS = (
    'Driver showed the toll clerk an old license. She had the carbon in her booth. '
    'Roof fell. She pulled the driver out by the belt. Says they both used to have noses.',
    'Driver let the toll clerk take the wheel through the fallout. A tire blew. She carried the driver the last mile. '
    'Teeth marks on the license are hers. She wants a new hat.',
    'Driver pulled the door off the prison truck for six people. There was a rifle wired to the empty seat. '
    'One of the six took the driver for a guard. He pinned the license to the coat before the stretcher came.',
    'Driver traded 77 for six prisoners. Guard left with the truck. '
    'The six dug the driver out of the wreck. One of them knew the face. Says it used to be smaller.',
    'Driver gave the salvage beacon a name instead of a serial number. Register came back LIVING. '
    'Crew crossed out the price of the parts and sent for an ambulance.',
    'Driver cut the wire to the salvage beacon. Last battery ran flat in traffic. '
    'Tow mechanic found the license in the fuse box. Signed for one truck, one driver.',
)
MOJAVE_COPY = (
    'Two jobs on the clip. Slate stayed with 77. Sealed parcel went up the hill on foot, signed for by Courier Six. '
    'Same hand as the license.\n\n'
    'A man in a checkered coat was asking after that parcel in Goodsprings. '
    'License was still on the driver. Parcel was not.'
)
SIGNATURE = ('I pulled the first bill of lading written for 77. Your driver file is stapled to it. '
             'Same name as your license. Same seven scores. The staple has rusted through.\n\n'
             'Far as I know you still work here. Bring back my truck.\n\n-Wren')


def reports():
    for destination, (slug, route, accounts) in enumerate(ROUTES):
        for n, account in enumerate(accounts + CROSSROADS):
            number = FIRST_REPORT + destination * 10 + n
            if destination == 0:
                account += '\n\n' + MOJAVE_COPY
            text = f'ACROSS AMERICA DISPATCH\nPLATE 77\nLoad: {route}\nStatus: Overdue\n\n{account}\n\n{SIGNATURE}'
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
        30: "Wren has my driver file, stapled to the first bill of lading for truck 77. I drove for the Long Haul.",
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
