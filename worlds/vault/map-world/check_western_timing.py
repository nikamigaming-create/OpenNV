"""Estimate the road radio queue from the UDFs and authored WAV lengths.

Run with Python -B and three project directories, for example
  check_western_timing.py local/map-world/begin mods/road-voice tmp/road-voice
Use --effects-dir to check a freshly rendered, isolated mechanical fixture.
Use --all-routes to include the older eastern road and every optional warning.
Use --synthetic-effects to read only the dispatch WAV headers
and substitute the nominal effect durations from mechanical.py.
Handoff here means the road radio is clear. The signed record, any revision
and actual transfer to the doctor or medic still require player input.

This synthetic clock assumes a neutral pedal, immediate button selection, one
audio poll per rendered frame and no stalls. The Mojave always ends on the last
hill. It has no buttons, so its trials are kinds of drivers instead: whoever
stops, whoever waits, whoever leaves the boy at the window, whoever never brakes.
The Capital always takes the bridge and the river, with its own kinds of drivers. No game, decoder or output files.
It cannot establish actual mixer levels, timing in the renderer or a film pass.
"""
import argparse
import ast
from collections import Counter
import math
import operator
from pathlib import Path
import re
import wave


DISPATCH = {'eval Call rSay iNext': 'iNext', 'eval Call rDispatch iLine': 'iLine', 'eval Call rSay iCue': 'iCue'}
SAY = re.compile(r'(?:eval )?Call rSay (\d+) (\d+)')
HILL = 'LastHill', 'HillCross', 'BirthRoad'
# What the last hill and the river move and shows. None of it changes the clock or the radio.
STAGE = {'HillStand', 'HillLamp', 'HillPin', 'HillCab', 'HillTruck', 'Hazard', 'Ambush', 'Cast', 'Crossing'}
SCENERY = re.compile(r'(?:r\w+\.|player\.SetAngle |EnablePlayerControls |DisablePlayerControls |MessageEx |ToggleFirstPerson 1|'
                     r'PlaySound rThing|player\.PlaySound3D rThing|let fTurn := player\.GetAngle Z|let rThing := GetFormFromMod |'
                     r'let r\w+ := BuildRef |let iPkg := |let iWoman := )')
# The lines of the hill: place in the scene and number on the radio.
LINES = [(1, 9), (2, 10), (3, 22), (4, 23), (5, 24), (6, 25), (7, 26), (8, 27), (11, 28), (12, 29), (12, 30), (13, 31), (14, 32)]
RIVER = [(1, 14), (2, 15), (3, 13)]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def key(name):
    return name.replace('*', 'temp_')


def formula(text):
    text = re.sub(r'player\.AuxVarGetFlt "([^"]+)"', lambda m: key(m[1]), text)
    text = re.sub(r'\b(sin|cos|abs) (\w+|(?=\())', lambda m: f'{m[1]}({m[2]})' if m[2] else m[1], text)
    text = re.sub(r'IsControlPressed (\d)', r'press_\1', text)
    text = text.replace('&&', ' and ').replace('||', ' or ').replace('^', '**')
    return ast.parse(text, mode='eval').body


def number(node, values):
    if isinstance(node, ast.Name):
        return values[node.id]
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp):
        fn = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
              ast.Div: operator.truediv, ast.Pow: operator.pow}[type(node.op)]
        return fn(number(node.left, values), number(node.right, values))
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        fn = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt,
              ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}[type(node.ops[0])]
        return fn(number(node.left, values), number(node.comparators[0], values))
    if isinstance(node, ast.BoolOp):
        test = all if isinstance(node.op, ast.And) else any
        return test(number(child, values) for child in node.values)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and len(node.args) == 1:
        value = number(node.args[0], values)
        return abs(value) if node.func.id == 'abs' else getattr(math, node.func.id)(math.radians(value))
    raise ValueError(ast.dump(node))


def script(path):
    """Read just the branches and numeric commands that set road and radio timing."""
    if path.stem in HILL:
        yield from hill_script(path)
        return
    scene = None
    for raw in path.read_text('ascii').splitlines():
        line = raw.partition(';')[0].strip()
        if path.stem == 'Road' and line.startswith('let iCount :='):
            break  # Scenery positions follow the speed and distance writes.
        if not line or line.startswith(('begin ', 'ref ', 'rPiece.SetNifBlockRotation ', 'let rPiece := ')):
            continue
        if line.startswith('let r'):
            name, _, text = line[4:].split(' ', 2)
            binding = {'rSay': ('Dispatch',), 'rCaption': ('Caption',), 'rDispatch': ('Dispatch',),
                       'rRoad': ('Road',), 'rScene': ('TripScene', 'LastHill', 'LandDrive', 'BirthRoad')}[name]
            require(text in [f'CompileScript "FCVault/{one}.txt"' for one in binding], 'Changed script binding')
            if name == 'rScene':
                scene = re.search(r'/(\w+)\.', text)[1]
            continue
        if line == 'Call rCaption iCue':
            continue  # Words in the corner take no time.
        if line == 'Call rScene fPush fSteer':
            yield scene, None
            continue
        yield command(line)


def command(line):
    op, _, args = line.partition(' ')
    if op == 'let':
        name, method, text = args.split(' ', 2)
        args = name, method, formula(text)
    elif op in ('if', 'elseif', 'SetFunctionValue') and args not in DISPATCH and not SAY.fullmatch(args):
        args = formula(args)
    elif op == 'player.AuxVarSetFlt':
        name, text = args.split(' ', 1)
        args = key(name.strip('"')), formula(text)
    return op, args


def hill_script(path):
    """The clock, the drive and the radio of the last hill, without what is moved about in it."""
    bound, inside = {}, False
    for raw in path.read_text('ascii').splitlines():
        line = raw.partition(';')[0].strip()
        if not line or line.startswith(('begin ', 'ref ')):
            continue
        if inside or line.startswith('while '):
            inside = line != 'loop'
            require('Aux' not in line and 'rSay' not in line, 'A loop of the hill touches the clock or the radio')
            continue
        made = re.fullmatch(r'let (r\w+) := CompileScript "FCVault/(\w+)\.txt"', line)
        if made:
            bound[made[1]] = made[2]
            require((made[1] == 'rSay') == (made[2] == 'HillSay'), 'Changed script binding')
            require(made[2] in STAGE | {'HillSay', 'Road', 'HillCross'}, 'Unknown script on the hill')
            continue
        if SCENERY.match(line):
            continue
        if re.match(r'if eval \(IsControlPressed 5\) && ', line):
            yield 'if', formula('0')  # A hand on the door or the lamp comes in as its mark.
            continue
        call = re.fullmatch(r'(if )?(?:eval )?Call (r\w+) (.+)', line)
        if call and call[2] != 'rSay':
            if bound[call[2]] in STAGE:
                if call[1]:
                    yield 'if', formula('0')
                continue
            if bound[call[2]] == 'Road':
                push, steer = call[3].split(' ', 1)
                yield 'Road', (formula(push), formula(steer))
                continue
            require((bound[call[2]], call[3]) == ('HillCross', 'fTime'), 'Changed call')
            yield 'HillCross', None
            continue
        yield command(line)


def execute(programs, script_name, aux, **inputs):
    """Run the small arithmetic subset. No script text runs as Python."""
    local = Counter({**aux, **inputs})
    result = 0
    stack, active = [], True

    def read(expr):
        if isinstance(expr, str) and SAY.fullmatch(expr):
            line, cue = map(int, SAY.fullmatch(expr).groups())
            return follow('HillSay', iLine=line, iCue=cue)
        if expr in DISPATCH:
            return follow('Dispatch', iCue=local[DISPATCH[expr]])
        return number(expr, local)

    def follow(name, **given):
        """Another script, and what it left behind."""
        value = execute(programs, name, aux, **{**inputs, **given})
        for var, val in aux.items():
            local[var] = val
        return value

    for op, args in programs[script_name]:
        if op in ('int', 'float'):
            local[args] = inputs.get(args, 0)
        elif op == 'if':
            selected = active and read(args)
            stack.append((active, selected))
            active = selected
        elif op in ('elseif', 'else'):
            parent, used = stack.pop()
            active = parent and not used and (op == 'else' or read(args))
            stack.append((parent, used or active))
        elif op == 'endif':
            active, _ = stack.pop()
        elif not active:
            continue
        elif op in ('return', 'end'):
            break
        elif op == 'let':
            name, method, expr = args
            fn = {':=': lambda _, v: v, '+=': operator.add, '-=': operator.sub}[method]
            local[name] = fn(local[name], read(expr))
        elif op == 'player.AuxVarSetFlt':
            name, expr = args
            aux[name] = local[name] = read(expr)
        elif op == 'player.AuxVarErase':
            name = key(args.strip('"'))
            aux[name] = local[name] = 0
        elif op == 'SetFunctionValue':
            result = read(args)
        elif op == 'Call' and args == 'rRoad fPush fSteer':
            follow('Road', fPush=local['fPush'], fSteer=local['fSteer'])
        elif op == 'Road':
            follow('Road', fPush=number(args[0], local), fSteer=number(args[1], local))
        elif op in ('LastHill', 'BirthRoad'):
            follow(op, fPush=local['fPush'], fSteer=local['fSteer'])
        elif op == 'HillCross':
            follow('HillCross', fTime=local['fTime'])
        elif op == 'Call' and SAY.fullmatch('Call ' + args):
            read('Call ' + args)
        elif op == 'Call' and args == 'rScene iScene fDistance fLane fBeat':
            continue
        else:
            raise ValueError((script_name, op, args))
    return result


def seconds(path, stereo=False):
    with wave.open(str(path), 'rb') as clip:
        channels, width, rate, count, *_ = clip.getparams()
        require(channels in ((1, 2) if stereo else (1,)) and (width, rate) == (2, 44100)
                and count > 0 and clip.getcomptype() == 'NONE', f'Invalid cue {path.name}')
        return clip.getnframes() / clip.getframerate()


# Each kind of driver: when the brake goes down, seconds at the window before the door or the pedal, seconds before the lamp, and the key.
# Whoever is quick misses what the boy had yet to say; 'misses' names those lines and no others.
DRIVERS = {
    'stops': dict(brake=2400, door=6., lamp=2., key=True),
    'hurries': dict(brake=2400, door=0., lamp=0., key=False, misses=(24, 25, 26)),
    'waits': dict(brake=1500, door=20., lamp=None, key=True),
    'leaves': dict(brake=2400, pedal=3., key=False, misses=(25,)),
    'rolls': dict(key=False),
    'races': dict(foot=1., key=True),
}
BEAT = re.compile(r'if fTime >= ([\d.]+) && fTime < ([\d.]+)$')


def spoken(path):
    """Place in the scene and radio number of every line, as the script has them."""
    return [tuple(map(int, found)) for found in re.findall(r'Call rSay (\d+) (\d+)', path.read_text('ascii'))]


def windows(path):
    """From which second to which each line among the crosses may begin."""
    opened, rows = None, []
    for raw in path.read_text('ascii').splitlines():
        line = raw.partition(';')[0].strip()
        beat = BEAT.search(line)
        if beat:
            opened = float(beat[1]), float(beat[2])
        said = SAY.fullmatch(line)
        if said:
            require(opened is not None, 'A line without its second')
            rows.append((int(said[2]), *opened))
    return rows


def fit(rows, speech, durations, dark):
    """Every line is over before the next one may begin, and the last one is still in the air when the shot falls."""
    begins = sorted({begin for _, begin, _ in rows})
    for cue, begin, end in rows:
        over = begin + durations[speech[cue]]
        later = [other for other in begins if other > begin]
        require(begin < end, f'{speech[cue]} has no time to begin')
        if later:
            require(over <= later[0], f'{speech[cue]} ends at {over:.2f}, the next line begins at {later[0]:.2f}')
        else:
            require(-.05 <= dark - over <= .2, f'{speech[cue]} ends at {over:.2f}, the shot falls at {dark:.2f}')


def last_hill(programs, speech, effects, durations, initial, shot, dark, rows, fps, who):
    """One driver from the first light on the road to the doctor. Everything is counted in rendered frames."""
    kind = DRIVERS[who]
    aux = Counter(initial, _FCTripPhase=3, _FCTripScene=1, _FCTripTo=1, temp_FCRoadLoop=1)
    start, voice_end, sound_end, step, since, other = {}, 0, 0, 0, 0, None
    for frame in range(1, fps * 120):
        now = frame / fps
        if now >= voice_end:
            aux['temp_FCWrenVoice'] = 0
        if aux['_FCHillStep'] != step:
            step, since = aux['_FCHillStep'], now
            if step == 20:
                other = now
        push = kind.get('foot', 0)
        if step == 0 and aux['_FCTripLeft'] < kind.get('brake', 0):
            push = -1
        if step == 2 and now - since >= kind.get('pedal', 1e9):
            push = 1
        for at, key_ in ((2, 'door'), (4, 'lamp')):
            if step == at and kind.get(key_) is not None and now - since >= kind[key_]:
                aux['temp_FCHillUsed'] = 1
        press = step == 20 and kind['key'] and 5.2 < aux['_FCTripTime'] < 5.4
        execute(programs, 'TripDrive', aux, GetSecondsPassed=1 / fps, fPush=push, press_4=press, IsPC1stPerson=1)
        if aux['_FCTripPhase'] == 7:
            break
        for name, table in (('temp_FCWrenSay', speech), ('temp_FCDeskFX', effects)):
            idx = aux[name]
            if idx:
                cue = table[idx]
                require(cue not in start, f'Repeated {cue}')
                start[cue], aux[name] = now, 0
                if table is speech:
                    require(now >= voice_end, 'One line cut off another')
                    voice_end = now + durations[cue]
                    aux['temp_FCWrenVoice'] = idx
                else:
                    require(now >= sound_end, f'{cue} cut off another sound')
                    sound_end = now + durations[cue]
    else:
        raise ValueError('The hill has no end within two minutes')

    stopped = 'brake' in kind
    away = not stopped or 'pedal' in kind
    require(aux['_FCTripChoice'] == (2 if away else 1), 'The driver did something else')
    require(not aux['temp_FCRoadLoop'], 'Engine left running')
    said = [cue for cue in start if cue in speech]
    order = [9, 10, 22] + [23, 24, 25] * stopped + ([27] if away else [26]) + [28, 29 if kind['key'] else 30, 31, 32]
    order = [speech[cue] for cue in order]
    missed = {speech[cue] for cue in kind.get('misses', ())}
    require(said == [cue for cue in order if cue in start] and set(order) - set(said) <= missed,
            f'Lines of the hill {said}')
    sounds = [cue for cue in start if cue in effects]
    require(sounds == [effects[6 if away else 9], effects[8]], f'Sounds of the hill {sounds}')
    require(start[speech[9]] >= -initial['_FCTripTime'], 'Radio began during the engine lead-in')
    for cue, begin, _ in rows:
        if speech[cue] in start:
            late = start[speech[cue]] - other - begin
            require(-2 / fps <= late <= 3 / fps + .02, f'{speech[cue]} waits {late:.2f} for the line before it')
    falls = start[effects[8]] + shot - other
    require(abs(falls - dark) <= 3 / fps, f'The shot falls at {falls:.2f}, the picture goes at {dark:.2f}')
    ends = start[speech[32]] + durations[speech[32]] - other
    require(-.05 - 3 / fps <= falls - ends <= .2, f'The shot falls {falls - ends:.2f} after the last word')
    require(sound_end >= now - 3 / fps, 'The long sound ends before the hill does')
    print(f"hill {who:8} {fps:2} fps  kid {start[speech[22]]:5.2f}  "
          f"{'gone' if away else 'door'} {start[sounds[0]]:5.2f}  blow {start[effects[8]]:5.2f}  other hill {other:5.2f}  "
          f'last word {ends:5.2f}  shot {falls:5.2f}  doctor {now - other:5.2f}')


# On the way to the Capital: when the brake goes down, how hard the foot is, and seconds afloat before her door.
RIDERS = {
    'brakes': dict(brake=3000, door=5.),
    'stops': dict(brake=6000, door=3.),
    'quick': dict(brake=3000, door=0.),
    'talks': dict(door=1.3),
    'rolls': dict(door=2.),
    'waits': dict(),
    'races': dict(foot=1., door=8.),
}


def river(programs, speech, effects, durations, initial, stride, strike, lamp, fps, who):
    """One driver from the first light on the road to the medic, and a few seconds more of the black."""
    kind = RIDERS[who]
    aux = Counter(initial, _FCTripPhase=3, _FCTripScene=3, _FCTripTo=2, temp_FCRoadLoop=1)
    start, begun, voice_end, sound_end, cut, last = [], {0: 0}, 0, 0, 0, None
    for frame in range(1, fps * 120):
        now = frame / fps
        if now >= voice_end:
            aux['temp_FCWrenVoice'] = 0
        step = aux['_FCBirthStep']
        if aux['_FCTripPhase'] == 7:
            last = last or now
            # The black stays, and nothing of the road may speak into it.
            if frame % stride == 0:
                execute(programs, 'TripSound', aux, iPhase=7)
            if now > last + 3:
                break
        else:
            begun.setdefault(step, now)
            push = kind.get('foot', 0)
            if step == 0 and aux['_FCTripLeft'] < kind.get('brake', 0):
                push = -1
            if step == 3 and 'door' in kind and now - begun[3] >= kind['door']:
                aux['temp_FCBirthUsed'] = 1
            execute(programs, 'TripDrive', aux, GetSecondsPassed=1 / fps, fPush=push, IsPC1stPerson=1)
        for name, table in (('temp_FCWrenSay', speech), ('temp_FCDeskFX', effects)):
            idx = aux[name]
            if idx:
                cue = table[idx]
                start.append((cue, now))
                aux[name] = 0
                if table is speech:
                    require(now >= voice_end, 'One line cut off another')
                    voice_end = now + durations[cue]
                    aux['temp_FCWrenVoice'] = idx
                else:
                    cut = max(cut, sound_end - now)
                    sound_end = now + durations[cue]
    else:
        raise ValueError('The river has no end within two minutes')

    require(sorted(begun) == [0, 1, 2, 3, 4, 5], f'Steps of the river {sorted(begun)}')
    require(aux['_FCReaderDone'] and aux['_FCEastRecord'], 'The medic still wants the card')
    require(aux['_FCTripChoice'] == (1 if 'door' in kind else 2), 'The driver did something else')
    require(not aux['temp_FCRoadLoop'] and not aux['temp_FCRoadSpeed'], 'Truck left running')
    said = [(cue, at) for cue, at in start if cue in speech]
    order = [speech[cue] for cue in (14, 15, 13)]
    # Only whoever has her door open before Wren calls does not hear the call.
    if kind.get('door', 9) < 1:
        order.pop()
    require([cue for cue, _ in said] == order, f'Lines of the river {[cue for cue, _ in said]}')
    at = dict(said)
    require(at[order[0]] >= -initial['_FCTripTime'], 'Radio began during the engine lead-in')
    require(at[order[1]] < begun[1] + strike, 'She shouts after the bridge is gone')
    require(at[order[1]] + durations[order[1]] <= begun[3], 'The shout is still in the air on the river')
    ends = max(begin + durations[cue] for cue, begin in said)
    require(ends <= begun[5] + lamp, f'The radio talks {ends - begun[5] - lamp:.2f} into the machine')
    sounds = [(cue, at) for cue, at in start if cue in effects]
    require([cue for cue, _ in sounds] == [effects[6], effects[9], effects[9]], f'Sounds of the river {sounds}')
    require(abs(sounds[0][1] - begun[1] - strike) <= 3 / fps, 'RoadImpact out of sync')
    require(all(abs(sounds[k][1] - begun[k + 1]) <= 3 / fps for k in (1,)) and abs(sounds[2][1] - begun[4]) <= 3 / fps,
            'A door out of sync')
    print(f'river {who:7} {fps:2} fps  bridge {at[order[1]]:5.2f}  stop {begun[1]:5.2f}  impact cut {cut:4.2f}  '
          f'afloat {begun[3]:5.2f}  her door {begun[4]:5.2f}  dark {begun[5]:5.2f}  '
          f'radio into the dark {max(0, ends - begun[5]):4.2f}  medic {last:5.2f}')


def simulate(programs, speech, effects, durations, stride, initial, strike, scene, choice, fps, family=0):
    west = scene <= 2
    aux = Counter(initial, _FCTripPhase=3, _FCTripScene=scene, _FCTripFamily=family,
                  _FCTripTo=1 if west else 2, temp_FCRoadLoop=1)
    start = {}
    voice_end = 0
    stopped = picked = result = None
    for frame in range(1, fps * 40):
        now = frame / fps
        if now >= voice_end:
            aux['temp_FCWrenVoice'] = 0
        execute(programs, 'TripDrive', aux, GetSecondsPassed=1 / fps)
        phase = aux['_FCTripPhase']
        if phase == 4 and stopped is None:
            stopped = now
        if frame % stride == 0 and aux['_FCTripTime'] >= 0:
            ready = execute(programs, 'TripSound', aux, iPhase=phase)
            if phase == 4 and ready:
                picked = now
                execute(programs, 'TripPick', aux, iButton=choice - 1)
            if phase == 6 and ready:
                require(not aux['temp_FCRoadLoop'], 'Engine left running')
                result = now
                execute(programs, 'TripPick', aux, iButton=0)
            if phase == 7 and ready:
                break
        for name, table in (('temp_FCWrenSay', speech), ('temp_FCDeskFX', effects)):
            idx = aux[name]
            if idx:
                cue = table[idx]
                require(cue not in start, f'Repeated {cue}')
                start[cue] = now
                aux[name] = 0
                if table is speech:
                    require(now >= voice_end, 'One transmission cut off another')
                    voice_end = now + durations[cue]
                    aux['temp_FCWrenVoice'] = idx
    else:
        raise ValueError('No handoff within 40 simulated seconds')
    warning = speech[18 + family if family else (11, 12, 15, 16)[scene - 1]]
    expected = list(speech[9:11]) if west else [speech[14]]
    expected.append(warning)
    horn = scene == 2 and choice == 2
    if horn:
        expected.append('RoadHorn')
    effect = effects[2 if scene == 4 else 6]
    expected.extend([effect, 'WrenGone'])
    if not west:
        expected.append(speech[17])
    require(list(start) == expected, f'Unexpected audio events {start}')
    require(start[expected[0]] >= -initial['_FCTripTime'], 'Radio began during the engine lead-in')
    require(start[warning] < stopped, 'Warning after vehicle stopped')
    require(picked >= start[warning] + durations[warning], 'Choice over radio')
    require(result >= start['WrenGone'] + durations['WrenGone'], 'Consequence over radio')
    require(now >= voice_end, 'Handoff over radio')
    offset = start[effect] - picked
    require(abs(offset - strike) <= 1 / fps + 1e-6, f'{effect} out of sync')
    overlap = start[effect] + durations[effect] - start['WrenGone']
    cut = durations['RoadHorn'] - (start['RoadImpact'] - start['RoadHorn']) if horn else 0
    slip = f"slip {start[speech[10]]:4.2f}  " if west else ''
    print(f"{scene}/{family}/{choice} {warning:10} {fps:2} fps  load {start[expected[0]]:4.2f}  {slip}"
          f'warning {start[warning]:5.2f}  stop {stopped:5.2f}  '
          f'choice {picked:5.2f}  wait {picked-stopped:4.2f}  {effect}/voice {max(0, overlap):4.2f}  '
          f'horn cut {max(0, cut):4.2f}  result {result:5.2f}  handoff {now:5.2f}')


def check(begin, voice, audio, effects_dir=None, all_routes=False, synthetic_effects=False):
    programs = {name: list(script(begin / (name + '.txt')))
                for name in ('TripDrive', 'Road', 'TripSound', 'TripPick', 'Dispatch', 'LastHill', 'HillSay', 'HillCross', 'BirthRoad')}
    header = (voice / 'radio/cues.hpp').read_text('utf8')

    def names(table):
        source = re.search(table + r'\[\]\s*=\s*\{([^}]*)\}', header)[1]
        return re.findall(r'"(\w*)"', source)

    speech, effects = names('speech'), names('effects')
    require(len(speech) == 33 and len(set(speech)) == 33 and not speech[0], 'Review directed radio slots')
    require(effects[5:8] == ['RoadHorn', 'RoadImpact', 'RoadTow'] and effects[8:] == ['HillBed', 'HillDoor'], 'Unexpected road effect identifiers')
    require(not synthetic_effects or effects_dir is None, 'Select either an effects fixture or synthetic effects')
    durations = {cue: seconds(voice / 'takes' / (cue + '.wav')) for cue in speech[1:]}
    if synthetic_effects:
        durations.update(DeskShutter=.6, RoadHorn=1.32, RoadImpact=2.4, RoadTow=1.32, HillBed=21.7, HillDoor=1.2)
        print('Using synthetic effect lengths. Only the dispatch WAV headers were checked.')
    else:
        effects_dir = effects_dir or audio / 'mechanical'
        durations.update({cue: seconds(effects_dir / (cue + '.wav')) for cue in effects[1:]})
        seconds(effects_dir / 'RoadEngine.wav', stereo=True)
    tick = (begin / 'TripTick.txt').read_text('ascii')
    require('let iReady := Call rCall iPhase' in tick, 'Review trip radio gate')
    require('if iPhase == 3 || iPhase == 5 || iReady == 0' in tick, 'Trip pages no longer wait for speech')
    require('player.AuxVarSetFlt "*FCRoadLoop" 1' in tick, 'Missing engine start')
    require('player.AuxVarSetFlt "*FCScoreCue" (iDest + 2)' in tick, 'Review road score selection')
    boot = (begin / 'gr_FCVault.txt').read_text('ascii')
    require(spoken(begin / 'LastHill.txt') + spoken(begin / 'HillCross.txt') == LINES, 'Review the order of the hill')
    require(spoken(begin / 'BirthRoad.txt') == RIVER, 'Review the order of the river')
    own = r' && \(player\.AuxVarGetFlt "_FCTripScene" == 1 \|\| player\.AuxVarGetFlt "_FCTripScene" == 3\)\s+(?:;.*\s+)?return\s+endif'
    require(all(re.search(f'if iPhase == {phase}' + own, tick) for phase in (3, 5)),
            'Trip pages and the older lines reach the hill or the river')
    chosen = (begin / 'TripMap.txt').read_text('ascii')
    require(re.search(r'if iPlace == 1\s+(?:;.*\s+)?let iFamily := 0\s+player\.AuxVarSetFlt "_FCWestDraw" 1\s+endif', chosen),
            'The Mojave no longer always takes the hill')
    require(re.search(r'if iPlace == 2\s+(?:;.*\s+)?let iFamily := 0\s+player\.AuxVarSetFlt "_FCEastDraw" 1\s+endif', chosen),
            'The Capital no longer always takes the bridge')
    lamp = float(re.search(r'let fPart := \(fTime - ([\d.]+)\) / 1\.7', (begin / 'BirthRoad.txt').read_text('ascii'))[1])
    made = ast.parse((voice / 'hill_sound.py').read_text('utf-8')).body
    shot, = (row.value.elts[0].value for row in made if isinstance(row, ast.Assign)
             and isinstance(row.targets[0], ast.Tuple) and row.targets[0].elts[0].id == 'SHOT')
    dark = float(re.search(r'let iBlind := .*\(fTime >= ([\d.]+) &&', (begin / 'HillCross.txt').read_text('ascii'))[1])
    rows = windows(begin / 'HillCross.txt')
    fit(rows, speech, durations, dark)
    incident = (begin / 'Ambush.txt').read_text('ascii')
    stride = int(re.search(r'SetGameMainLoopCallback rEnter 1 (\d+) 3', boot)[1])
    strike = float(re.search(r'let fAfter := fBeat - ([\d.]+)', incident)[1])
    initial = {}
    for name in ('_FCTripTime', '_FCTripLeft', '*FCRoadSpeed'):
        command = re.search(r'AuxVarSetFlt "' + re.escape(name) + r'" (.+)', tick)
        initial[key(name)] = number(formula(command[1]), {})
    if initial['_FCTripTime'] < 0:
        require('if iPhase == 3 && player.AuxVarGetFlt "_FCTripTime" < 0' in tick, 'Check engine pre-roll gate')
    far, bank = (re.search(rf'if iScene == {scene}\s+(?:;.*\s+)?player\.AuxVarSetFlt "_FCTripLeft" (\d+)', tick) for scene in (1, 3))
    require(far and bank, 'Review the length of the road to the hill and to the river')
    for fps in (24, 60):
        for who in DRIVERS:
            try:
                last_hill(programs, speech, effects, durations, {**initial, '_FCTripLeft': int(far[1])}, shot, dark, rows, fps, who)
            except ValueError as exc:
                raise ValueError(f'hill, driver who {who}, at {fps} fps: {exc}') from exc
        for who in RIDERS:
            try:
                river(programs, speech, effects, durations, {**initial, '_FCTripLeft': int(bank[1])}, stride, strike, lamp, fps, who)
            except ValueError as exc:
                raise ValueError(f'river, driver who {who}, at {fps} fps: {exc}') from exc
        # No new trip draws these two. One saved on the way still ends on them.
        for scene in (2, 4) if all_routes else (2,):
            for family in range(4 if all_routes else 1):
                for choice in (1, 2):
                    try:
                        simulate(programs, speech, effects, durations, stride, initial, strike,
                                 scene, choice, fps, family)
                    except ValueError as exc:
                        raise ValueError(f'{scene}/{family}/{choice} at {fps} fps: {exc}') from exc


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for folder in ('begin', 'voice', 'audio'):
        parser.add_argument(folder, type=Path)
    effects = parser.add_mutually_exclusive_group()
    effects.add_argument('--synthetic-effects', action='store_true', help='Use nominal effect durations')
    effects.add_argument('--effects-dir', type=Path, help='Use this effects fixture instead of audio/mechanical')
    parser.add_argument('--all-routes', action='store_true', help='Also check eastern and optional routes')
    check(**vars(parser.parse_args()))
