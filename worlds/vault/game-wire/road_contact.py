"""Per-tick physical evidence, scoped to the private Drivables road test.

The probe never writes the car or controls. A wheel centre in world space
and a ray into the static road are sampled together. Preserve the body
origin separately because the camera, mesh, seat and Havok can disagree.
"""
import math
import statistics
import time

import private_keys
import room
import wire

SAMPLE = 'FCRoadTest/Observe.txt'
REPORT = 'FCRoadRide.txt'
AXLES = ('FL', 'FR', 'RL', 'RR')
HEAD = ('tick', 'phase', 'dt', 'y', 'speed', 'root', 'mesh', 'seat', 'pitch', 'roll')
LIMIT = 2400


def source():
    fields = ['iFrame', 'iLeg', 'fStep', 'fY', 'fSpeed', 'fRoot', 'fMesh', 'fRider', 'fPitch', 'fRoll']
    declarations = ['int iFrame', 'int iLeg', 'ref rCar', 'array_var aAt', 'float fX', 'float fB']
    names = []
    lines = []
    for key in AXLES:
        centre, floor = 'fHub' + key, 'fFloor' + key
        names += [centre, floor]
        lines += [f'let aAt := rCar.GetNifBlockTranslation "Wheel{key}" 1 0',
                  'if eval (ar_Size aAt) != 3', '    player.AuxVarSetFlt "*FCRoadTestTick" -1', '    return', 'endif',
                  'let fX := aAt[0]', 'let fB := aAt[1]', f'let {centre} := aAt[2]',
                  f'let {floor} := GetP2PRayCastRange fX fB ({centre} + 6) fX fB ({centre} - 380) 6',
                  f'let {floor} := {centre} - 380 + {floor}']
    fields.extend(names)
    declarations.extend('float ' + f for f in fields[2:])
    return '\n'.join(declarations + [
        'begin function {}',
        'let rCar := player.AuxVarGetRef "*FCCompare"',
        'let iFrame := player.AuxVarGetFlt "*FCRoadTestTick"',
        f'if eval iFrame < 0 || iFrame >= {LIMIT} || !(IsReference rCar) || !(rCar.HasLoaded3D)',
        '    SetGameMainLoopCallback (GetCurrentScript) 0',
        '    player.AuxVarSetFlt "*FCRoadTestTick" -1',
        '    return',
        'endif',
        'let iFrame += 1',
        'player.AuxVarSetFlt "*FCRoadTestTick" iFrame',
        'let iLeg := player.AuxVarGetFlt "*FCRoadTestTickLeg"',
        'let fStep := GetSecondsPassed',
        'let fY := rCar.GetPos Y',
        'let fSpeed := rCar.DrvGetVehicleSpeed',
        'let fRoot := rCar.GetPos Z',
        'let fRider := player.GetPos Z',
        'let fPitch := rCar.GetAngle X',
        'let fRoll := rCar.GetAngle Y',
        'let aAt := rCar.GetNifBlockTranslation "Body" 1 0',
        'if eval (ar_Size aAt) != 3',
        '    player.AuxVarSetFlt "*FCRoadTestTick" -1',
        '    return',
        'endif',
        'let fMesh := aAt[2]', *lines,
        'WriteStringToFile "' + REPORT + '" 1 "' + ' '.join(['%.0f', '%.0f', '%.5f'] +
            ['%.3f'] * (len(fields) - 3)) + '" ' + ' '.join(fields),
        'end', ''])


def prepare(bare):
    dest = bare / 'nvse/user_defined_functions' / SAMPLE
    dest.parent.mkdir(parents=True)
    with dest.open('x', encoding='ascii') as output:
        output.write(source())


def phase(index):
    if room.do(f'player.AuxVarSetFlt "*FCRoadTestTickLeg" {index}') != '1':
        raise RuntimeError('Could not mark road observation')


def begin():
    game = private_keys.private_game()
    path = game / REPORT
    if path.exists() or path.resolve() != path:
        raise ValueError('Expected a fresh private ride report')
    if room.do('player.AuxVarSetFlt "*FCRoadTestTick" 0', 'player.AuxVarSetFlt "*FCRoadTestTickLeg" 0',
               f'let rWatch := CompileScript "{SAMPLE}"', 'SetGameMainLoopCallback rWatch 1 1 1',
               refs='ref rWatch\n') != '1':
        raise RuntimeError('No contact probe')
    time.sleep(.45)
    tick = wire.script('player.AuxVarGetFlt "*FCRoadTestTick"')
    print('Highway Ride observation', tick, path.is_file(), flush=True)
    if float(tick) <= 0 or not path.is_file():
        raise RuntimeError('Missing suspension samples')


def end():
    path = private_keys.private_game() / REPORT
    if room.do(f'let rWatch := CompileScript "{SAMPLE}"', 'SetGameMainLoopCallback rWatch 0',
               refs='ref rWatch\n') != '1':
        raise RuntimeError('Could not stop road observation')
    ticks = int(float(wire.script('player.AuxVarGetFlt "*FCRoadTestTick"')))
    if path.resolve() != path or path.stat().st_size > 1024 * 1024:
        raise RuntimeError('Unexpected ride report')
    data = [list(map(float, row.split())) for row in path.read_text().splitlines() if row.strip()]
    if (len(data) != ticks or ticks < 200 or ticks >= LIMIT or any(
            len(row) != len(HEAD) + 8 or i != row[0] or not all(map(math.isfinite, row))
            for i, row in enumerate(data, 1))):
        raise RuntimeError(f'Incomplete contact trace {ticks} ticks {len(data)} rows')
    return data


def report(data, radius):
    for phase_id, label in enumerate(('settle', 'rest', 'drive', 'coast', 'brake')):
        samples = [row for row in data if row[1] == phase_id]
        if len(samples) < 10:
            raise RuntimeError(f'Missing samples in {label}')
        # Compare the chassis and four wheel centres with a common ground datum.
        # Avoid folding a hill or compression of the near wheel into seat bounce.
        def shape(seq):
            deltas = [abs(a - b) for a, b in zip(seq, seq[1:])]
            return [round(f, 2) for f in (min(seq), statistics.median(seq), max(seq),
                                          statistics.quantiles(deltas, n=20)[-1])]

        floors = [statistics.mean(row[11::2]) for row in samples]
        offsets = [[row[i] - ref for row, ref in zip(samples, floors)] for i in (5, 6, 7)]
        tyres = [[row[i] - row[i + 1] - radius for row in samples] for i in (10, 12, 14, 16)]
        speed = [row[4] for row in samples]
        print('Highway Ride', label, len(samples), 'root/mesh/driver', *map(shape, offsets), 'road', shape(floors),
              'speed', round(max(speed), 2), 'm/s', flush=True)
        print('Highway Contact', label, *map(shape, tyres), flush=True)
        if label == 'rest':
            print('Highway Idle Z', ' '.join(str(round(row[5], 1)) for row in samples[:32]), flush=True)
    print('Highway Ride observed', len(data), 'ticks', round(sum(row[2] for row in data), 2), 's', flush=True)


def validate(data, radius, grade=False):
    parked = [row for row in data if row[1] == 1]
    running = [row for row in data if row[1] in (2, 3)]
    # One unit is 1/70 m in the vehicle solver. Keep even the driver's
    # render position within two units peak-to-peak at rest. Never accept
    # the same test running at a crawl or with the vehicle stuck.
    if len(data) < 600 or len(parked) < 90 or len(running) < 300:
        raise RuntimeError('Insufficient ride sampling')
    for index in (5, 6, 7):
        z = [row[index] for row in parked]
        if max(z) - min(z) > 2.:
            raise RuntimeError(f'Stationary {HEAD[index]} bounce {max(z) - min(z):.2f}')
    if max(row[4] for row in parked) > .1 or max(row[4] for row in running) < 5.:
        raise RuntimeError('Need a stationary interval and sustained movement')
    if running[0][3] - running[-1][3] < 2000:
        raise RuntimeError('Insufficient road travel')
    surfaces = [statistics.mean(row[11::2]) for row in running]
    if grade and max(surfaces) - min(surfaces) < 500.:
        raise RuntimeError('Did not traverse a ramp')
    if not grade and max(surfaces) - min(surfaces) > .25:
        raise RuntimeError('Uneven road on the straight control')
    for group in (parked, running):
        for i, axle in enumerate(AXLES):
            residual = [row[10 + i * 2] - row[11 + i * 2] - radius for row in group]
            if not all(-20. < v < 20. for v in residual):
                raise RuntimeError(f'Tire out of suspension range at {axle}')
            if not -1. <= statistics.median(residual) <= 3.:
                raise RuntimeError(f'Tire resting above or below pavement at {axle}')
            if not grade and max(map(abs, residual)) > 7.:
                raise RuntimeError(f'Tire over 10 cm out of contact at {axle}')


def drive(controls, read, observe, radius, *, grade=False, crossing=None):
    """Stay hands off initially. No ignition toggle based on velocity."""
    begin()
    try:
        observe(2.)
        phase(1)
        observe(3.)
        read('stationary')
        phase(2)
        with private_keys.held(controls[0]):
            observe(8.)
            moving = read('under load')
            if crossing is not None:
                until = time.monotonic() + 9
                while moving[1] > crossing + 1450 and time.monotonic() < until:
                    observe(.1)
                    moving = read('crossing')
        phase(3)
        observe(2.5 if crossing is None else .65)
        read('rolling')
        phase(4)
        with private_keys.held(controls[1]):
            observe(.8 if crossing is None else 1.4)
            brake = read('braking')
            if crossing is not None:
                limit = time.monotonic() + 3.
                while abs(brake[4]) > .9 and time.monotonic() < limit:
                    observe(.08)
                    brake = read('braking')
        if crossing is not None:
            observe(1.25)
            brake = read('far bank')
    finally:
        data = end()
    report(data, radius)
    validate(data, radius, grade)
    if crossing is not None:
        deck = [row for row in data if crossing < row[3] < crossing + 5120]
        if (len(deck) < 60 or brake[1] >= crossing - 135 or abs(brake[0]) > 108. or brake[5] < 99.
                or abs(brake[4]) > 1.):
            raise RuntimeError('Incomplete bridge crossing or damaged vehicle')
        print('Highway bridge body range, contact samples', min(r[6] for r in deck),
              max(r[6] for r in deck), len(deck), flush=True)
