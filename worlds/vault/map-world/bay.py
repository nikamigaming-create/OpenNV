"""Bay 2 at the stop, once the King Tide stands in it: her own garage, and the only place where she can be worked on.

Until then the bay is what ``stop.py`` furnishes, and along its south wall stand the same machines as in the hotel's speed shop, without
current, beside a bare board. ``begin/Bay.txt`` wakes them when she is driven in. The work is the hotel's own sheet, line by line (``WORK_PLANNED`` in
mods/king-tide/valet.py). One table here says what a line takes. From it come two scripts: one shows the sheet, the other begins the work.
What a job does to the car is the business of ``worlds/crosscountry/drivable_king_tide.py``.
"""
import struct
from dataclasses import dataclass

import build as b
from begins import SCRIPT
from wastes.crosscountry.records import group, rec, sub

P, OWN = struct.pack, b.OWN
SHEET, WORKBENCH, LOCKER, RECEIVED, BOARD, LIGHT = (OWN | n for n in range(0x1D00, 0x1D06))
YARD_PLACE, BAY_PLACE, LOCKER_HERE, RADIO_HERE, HUM_HERE, FIRST_LIGHT = (OWN | n for n in range(0x1D10, 0x1D16))
SHEET_HERE, WORKBENCH_HERE, FIRST_THING = OWN | 0x1D20, OWN | 0x1D21, OWN | 0x1D22
AWAY, NEEDS_A_KEY, ARROW = 0x800, 255, 0x3B                               # not there until a script says so
RADIO, HUM = 0x16B668, 0x14EFC0                                           # the one that plays everywhere at the stop, and the game's own hum of a transformer

LATHE, DRILL, GRINDER, WORK_LAMP = 0xCD52F, 0xCD52E, 0xCD530, 0x36C01
# What stands still: the game's number, place and turn. The wall of the hut leans in, so the tall ones stand further from it.
THINGS = [(GRINDER, 525, -2480, -1, 90), (LATHE, 340, -2478, -1, 0), (DRILL, -425, -2400, -1, 180), (WORK_LAMP, 150, -2432, 1, 20), (WORK_LAMP, -300, -2425, 1, 340)]
BOARD_AT = (-65, -2470, 105)
SHEET_AT, SHEET_TURN = (BOARD_AT[0] - 5, BOARD_AT[1] + 5.2, BOARD_AT[2] - 2), (90, 0, 0)    # flat on the cork, its printed side to the room
BENCH_AT, LOCKER_AT, RADIO_AT = (57, -2468, -1), (-197, -2470, -1), (47, -2476, 46)
LIGHTS = [(340, -2390, 170), (0, -2385, 170), (-360, -2340, 170)]        # the lathe first, then the sheet, then the drill
CAR_IN_THE_YARD, CAR_IN_THE_BAY = (1010, -2140, 0, 180), (60, -2140, 0, 0)   # her model looks east: nose to the bay, and then with the nose to the way out

PARTS_RECEIVED = """THE LONG HAUL
BAY 2 - PARTS RECEIVED

For: K. T.
On the account of: the hotel, Miami

Blower, large, 1. Received: blower, leaf, 1. The supplier has been spoken to.
Tyres, tractor, 4. Not received.
Plate. Not received.
Miniguns, 2. Not received. The supplier has asked what for.
Rockets. Reggie is bringing them himself.

Labor: paid, October 22, 2077.
Parts: customer to bring, owing to events.


Under it, in pencil:

Who is Katie?


Under that, in another pencil:

Not who. Listen."""

FALLOUT = 'FalloutNV.esm'
SCRAP, GLUE, TAPE, GAUGE, CONDUCTOR, LEAF_BLOWER, VACUUM, BATTERY, HANDBRAKE = 0x31944, 0x2210A, 0x13B2B2, 0x22112, 0x22102, 0x22100, 0x220FF, 0x33BC6, 0x220FE
MINIGUN, ROUNDS, LAUNCHER, MISSILE, CAPS = 0x433F, 0x6B53D, 0x4340, 0x29383, 0xF
NAMES = {SCRAP: 'Scrap Metal', GLUE: 'Wonderglue', TAPE: 'Duct Tape', GAUGE: 'Steam Gauge Assembly', CONDUCTOR: 'Conductor', LEAF_BLOWER: 'Leaf Blower', VACUUM: 'Vacuum Cleaner',
         BATTERY: 'Fission Battery', HANDBRAKE: 'Motorcycle Handbrake', MINIGUN: 'Minigun', ROUNDS: '5mm Round', LAUNCHER: 'Missile Launcher', MISSILE: 'Missile'}
IN_THE_LOCKER = [(RECEIVED, 1), (LEAF_BLOWER, 1), (SCRAP, 6)]


@dataclass(frozen=True)
class Job:
    line: str                       # as it stands on the sheet
    takes: dict
    repair: int
    done: str                       # what is said when the lights come back
    paid: bool = False              # with the money for what Drivables sells for it: belts for the guns, launchers for the rockets


JOBS = (
    Job('2. Bigger blower. Ordered.', {SCRAP: 10, LEAF_BLOWER: 1, GAUGE: 1}, 25, 'Bigger blower. It touches back harder.'),
    Job('3. Tyres that still hold where the road has stopped.', {SCRAP: 12, GLUE: 4, TAPE: 2}, 30, 'They came off a tractor. It had stopped asking.'),
    Job('4. Plate in the doors. The owner says she is not a tank. The owner has not read the paper.', {SCRAP: 25, GLUE: 2, TAPE: 2}, 40, 'Plate in the doors. She is still not a tank.'),
    Job('5. A ram on the nose. For parking.', {SCRAP: 30, HANDBRAKE: 1}, 45, 'You can park her anywhere now.'),
    Job('6. Two guns, one on each side, so that she pulls straight.', {MINIGUN: 2, ROUNDS: 200, SCRAP: 20}, 55,
        'Two guns. An envelope was taped behind the left one: BELTS, PAID. Fit them like any part: Garage, Customise.', paid=True),
    Job('7. A blower for the blower. Reggie has drawn it. Reggie has been sent home.', {SCRAP: 30, VACUUM: 1, LEAF_BLOWER: 1, GAUGE: 1, CONDUCTOR: 2}, 65, 'Reggie was right. Nobody is ever to tell Reggie.'),
    Job('8. Reggie is back, and he has brought rockets.', {SCRAP: 30, LAUNCHER: 2, MISSILE: 6, BATTERY: 4}, 75,
        'The sheet is done. Reggie left an envelope too: LAUNCHERS, PAID. Do not press Boost indoors.', paid=True),
)
PAYMENT = ((CAPS, 3500), (SCRAP, 5))                                       # what Drivables asks for a part it does not know
FIRST_CAR = 0x848                                                         # in FCRoadCars.esp: the car as she was found. The next seven numbers are she after each job.


def everything():
    """All that the sheet asks for, for the cheat menu."""
    total = {}
    for job in JOBS:
        for item, count in job.takes.items():
            total[item] = total.get(item, 0) + count
    return [(FALLOUT, item, count) for item, count in total.items()]


def sheet_says(done):
    """How far the sheet is, the line that is next, and the one after that."""
    lines = '%r'.join(job.line for job in JOBS[done:done + 2])
    return f'SPEED SHOP. The King Tide. Work planned, in order.%rCrossed off: {done + 1} of {len(JOBS) + 1}.%r%r{lines}'


def thing(item):
    return f'    let rThing := GetFormFromMod "{FALLOUT}" "{item:06X}"\n'


def sheet_script():
    """BaySheet.txt: the next line of the sheet, what it takes, and what the driver has of it."""
    text = '; Written by map-world/bay.py: the sheet over the bench in bay 2.\nref rPick\nref rThing\nfloat fRepair\n' + ''.join(f'float fHas{n}\n' for n in range(5))
    text += 'begin function {}\nlet rPick := CompileScript "FCVault/BayPick.txt"\nlet fRepair := player.GetActorValue Repair\n'
    for done, job in enumerate(JOBS):
        text += f'if player.AuxVarGetFlt "_FCKTJobs" == {done}\n'
        for n, item in enumerate(job.takes):
            text += thing(item) + f'    let fHas{n} := player.GetItemCount rThing\n'
        needs = [f'{NAMES[item]} %.0f of {count}' for item, count in job.takes.items()] + [f'Repair %.0f of {job.repair}']
        values = ' '.join([f'fHas{n}' for n in range(len(job.takes))] + ['fRepair'])
        text += f'    MessageBoxExAlt rPick "{sheet_says(done)}%r%r{"%r".join(needs)}|Do the work|Not today" {values}\nendif\n'
    text += f'if player.AuxVarGetFlt "_FCKTJobs" >= {len(JOBS)}\n    MessageEx "Everything on the sheet is crossed off. Under it somebody has written: now drive her."\nendif\n'
    return text + 'end\n'


def pick_script():
    """BayPick.txt: takes what the line asks for and begins the work. BayWork.txt does the rest."""
    text = '; Written by map-world/bay.py: somebody has pressed a button under the sheet.\nint iButton\nint iMissing\nref rThing\nbegin function {iButton}\n'
    text += 'if iButton != 0 || player.AuxVarGetFlt "_FCBayWork"\n    return\nendif\nlet iMissing := 0\n'
    for done, job in enumerate(JOBS):
        text += f'if player.AuxVarGetFlt "_FCKTJobs" == {done}\n    if player.GetActorValue Repair < {job.repair}\n        MessageEx "You would only make it worse. Repair {job.repair}, the sheet says."\n        return\n    endif\n'
        for item, count in job.takes.items():
            text += thing(item) + f'    if player.GetItemCount rThing < {count}\n        let iMissing := 1\n    endif\n'
        text += '    if iMissing\n        MessageEx "Not everything is here yet. The road has it."\n        return\n    endif\n'
        for item, count in job.takes.items():
            text += thing(item) + f'    player.RemoveItem rThing {count} 1\n'
        text += f'    player.AuxVarSetFlt "*FCBayTime" 0\n    player.AuxVarSetFlt "_FCBayWork" 1\n    return\nendif\n'
    return text + 'end\n'


def done_script():
    """BayDone.txt: the last thing of a job. What is said, and the money for what has to be bought elsewhere."""
    text = '; Written by map-world/bay.py: a line of the sheet is crossed off.\nint iJobs\nref rThing\nbegin function {iJobs}\n'
    for number, job in enumerate(JOBS, 1):
        text += f'if iJobs == {number}\n'
        if job.paid:
            for item, count in PAYMENT:
                text += thing(item) + f'    player.AddItem rThing {count} 1\n'
        text += f'    MessageEx "{job.done}"\nendif\n'
    return text + 'end\n'


def written(functions):
    """``functions``: the folder of the scripts."""
    for name, text in (('BaySheet', sheet_script()), ('BayPick', pick_script()), ('BayDone', done_script())):
        (functions / f'{name}.txt').write_text(text)


def placed():
    """What stands on the floor, as the walking ground wants it: number, place, turn and size."""
    return [(*row, 1.) for row in THINGS] + [(0x127B85, *BENCH_AT, 0, 1.), (0x167AF5, *LOCKER_AT, 180, 1.)]


def made(letter):
    """Everything of the bay. ``letter``: how ``gear.py`` writes a paper. Gives the records by kind, and what stands in the yard: that which scripts call, and the rest."""
    bounds = lambda *size: sub('OBND', P('<6h', *size))
    act = lambda number, name, says, model, *size: rec('ACTI', number, sub('EDID', name) + bounds(*size) + sub('FULL', says) + sub('MODL', model) + sub('SCRI', P('<I', SCRIPT)))
    bases = group('ACTI', 0, act(SHEET, 'FCBaySheet', 'Work Planned: The King Tide', r'Clutter\Junk\BluePrintPaper01.NIF', -12, -19, 0, 18, 19, 8)
                  + act(WORKBENCH, 'FCBayBench', 'Workbench', r'architecture\TheFort\NV_Grinder-Workbench.NIF', -40, -25, 0, 40, 25, 48))
    bases += group('CONT', 0, rec('CONT', LOCKER, sub('EDID', 'FCBayLocker') + bounds(-46, -22, 0, 46, 20, 144) + sub('FULL', 'Bay 2 Locker') + sub('MODL', r'Clutter\LockerCabinet01.NIF')
                                  + b''.join(sub('CNTO', P('<Ii', *row)) for row in IN_THE_LOCKER) + sub('DATA', bytes(5)) + sub('SNAM', P('<I', 0x0293AF)) + sub('QNAM', P('<I', 0x0293B0))))
    bases += group('NOTE', 0, letter(RECEIVED, 'FCBayReceived', PARTS_RECEIVED, 'Bay 2 Parts Received', r'Clutter\Office\Clipboard03.NIF'))
    bases += group('STAT', 0, rec('STAT', BOARD, sub('EDID', 'FCBayBoard') + bounds(-77, -20, -106, 76, 29, 40) + sub('MODL', r'DLCAnch\Clutter\Corkboards\DLCAnchCorkboard02.NIF')))
    bases += group('LIGH', 0, rec('LIGH', LIGHT, sub('EDID', 'FCBayLight') + bounds(*bytes(6)) + sub('DATA', P('<iI4BIffIf', -1, 400, 255, 200, 128, 0, 0, 1., 90., 0, 0.)) + sub('FNAM', P('<f', 1.3))))

    called = b.ref(YARD_PLACE, ARROW, CAR_IN_THE_YARD[:3], CAR_IN_THE_YARD[3], name='FCBayYard', persist=True) + b.ref(BAY_PLACE, ARROW, CAR_IN_THE_BAY[:3], CAR_IN_THE_BAY[3], name='FCBayPlace', persist=True)
    called += b.ref(LOCKER_HERE, LOCKER, LOCKER_AT, 180, persist=True, extra=sub('XLOC', P('<B19x', NEEDS_A_KEY)))
    called += b.ref(RADIO_HERE, RADIO, RADIO_AT, 10, persist=True, flags=AWAY) + b.ref(HUM_HERE, HUM, (340, -2480, 60), persist=True, flags=AWAY)
    called += b''.join(b.ref(FIRST_LIGHT + k, LIGHT, at, persist=True, flags=AWAY) for k, at in enumerate(LIGHTS))
    # Her name stands on the sheet, so the board is bare until she is here.
    called += b.ref(SHEET_HERE, SHEET, SHEET_AT, SHEET_TURN[2], pitch=SHEET_TURN[0], roll=SHEET_TURN[1], scale=1.4, persist=True, flags=AWAY)
    still = b.ref(WORKBENCH_HERE, WORKBENCH, BENCH_AT)
    still += b''.join(b.ref(FIRST_THING + k, base, (x, y, z), turn) for k, (base, x, y, z, turn) in enumerate([*THINGS, (BOARD, *BOARD_AT, 0)]))
    return bases, called, still
