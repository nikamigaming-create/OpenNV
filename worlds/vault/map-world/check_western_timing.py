"""Estimate the road radio queue from the UDFs and authored WAV lengths.

Run with Python -B and three project directories, for example
  check_western_timing.py local/map-world/begin mods/road-voice tmp/road-voice
Use --effects-dir to check a freshly rendered, isolated mechanical fixture.
Use --all-routes to include both eastern starts and every optional warning.
Use --synthetic-effects to read only the 21 original dispatch WAV headers
and substitute the nominal effect durations from mechanical.py.
Handoff here means the road radio is clear. The signed record, any revision
and actual transfer to the doctor or medic still require player input.

This synthetic clock assumes a neutral pedal, immediate button selection, one
audio poll per rendered frame and no stalls. No game, decoder or output files.
It cannot establish actual mixer levels, timing in the renderer or a film pass.
"""
import argparse
import ast
from collections import Counter
import operator
from pathlib import Path
import re
import wave


DISPATCH = {'eval Call rSay iNext': 'iNext', 'eval Call rDispatch iLine': 'iLine'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def key(name):
    return name.replace('*', 'temp_')


def formula(text):
    text = re.sub(r'player\.AuxVarGetFlt "([^"]+)"', lambda m: key(m[1]), text)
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
    raise ValueError(ast.dump(node))


def script(path):
    """Read just the branches and numeric commands that set road and radio timing."""
    for raw in path.read_text('ascii').splitlines():
        line = raw.partition(';')[0].strip()
        if path.stem == 'Road' and line.startswith('let iCount :='):
            break  # Scenery positions follow the speed and distance writes.
        if not line or line.startswith(('begin ', 'ref ', 'rPiece.SetNifBlockRotation ', 'let rPiece := ')):
            continue
        op, _, args = line.partition(' ')
        if op == 'let':
            name, method, text = args.split(' ', 2)
            if text.startswith('CompileScript '):
                binding = {'rSay': 'Dispatch', 'rDispatch': 'Dispatch',
                           'rRoad': 'Road', 'rScene': 'TripScene'}[name]
                require(text == f'CompileScript "FCVault/{binding}.txt"', 'Changed script binding')
                continue
            args = name, method, formula(text)
        elif op in ('if', 'elseif', 'SetFunctionValue') and args not in DISPATCH:
            args = formula(args)
        elif op == 'player.AuxVarSetFlt':
            name, text = args.split(' ', 1)
            args = key(name.strip('"')), formula(text)
        yield op, args


def execute(programs, script_name, aux, **inputs):
    """Run the small arithmetic subset. No script text runs as Python."""
    local = Counter({**aux, **inputs})
    result = 0
    stack, active = [], True

    def read(expr):
        if expr in DISPATCH:
            return execute(programs, 'Dispatch', aux, iCue=local[DISPATCH[expr]])
        return number(expr, local)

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
            execute(programs, 'Road', aux, fPush=local['fPush'], fSteer=local['fSteer'],
                    GetSecondsPassed=local['GetSecondsPassed'])
            for var, val in aux.items():
                local[var] = val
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
    towing = scene == 1 and choice == 2
    effect = effects[7 if towing else 2 if scene == 4 else 6]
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
    expected_offset = 0 if towing else strike
    require(abs(offset - expected_offset) <= 1 / fps + 1e-6, f'{effect} out of sync')
    overlap = start[effect] + durations[effect] - start['WrenGone']
    if towing:
        require(overlap <= 0, 'Winch masks radio reply')
    cut = durations['RoadHorn'] - (start['RoadImpact'] - start['RoadHorn']) if horn else 0
    slip = f"slip {start[speech[10]]:4.2f}  " if west else ''
    print(f"{scene}/{family}/{choice} {warning:10} {fps:2} fps  load {start[expected[0]]:4.2f}  {slip}"
          f'warning {start[warning]:5.2f}  stop {stopped:5.2f}  '
          f'choice {picked:5.2f}  wait {picked-stopped:4.2f}  {effect}/voice {max(0, overlap):4.2f}  '
          f'horn cut {max(0, cut):4.2f}  result {result:5.2f}  handoff {now:5.2f}')


def check(begin, voice, audio, effects_dir=None, all_routes=False, synthetic_effects=False):
    programs = {name: list(script(begin / (name + '.txt')))
                for name in ('TripDrive', 'Road', 'TripSound', 'TripPick', 'Dispatch')}
    header = (voice / 'radio/cues.hpp').read_text('utf8')

    def names(table):
        source = re.search(table + r'\[\]\s*=\s*\{([^}]*)\}', header)[1]
        return re.findall(r'"(\w*)"', source)

    speech, effects = names('speech'), names('effects')
    require(len(speech) == 22 and len(set(speech)) == 22 and not speech[0], 'Review directed radio slots')
    require(effects[5:8] == ['RoadHorn', 'RoadImpact', 'RoadTow'], 'Unexpected road effect identifiers')
    require(not synthetic_effects or effects_dir is None, 'Select either an effects fixture or synthetic effects')
    durations = {cue: seconds(audio / 'dispatch' / (cue + '.wav')) for cue in speech[1:]}
    if synthetic_effects:
        durations.update(DeskShutter=.6, RoadHorn=1.32, RoadImpact=2.4, RoadTow=1.32)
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
    incident = (begin / 'Ambush.txt').read_text('ascii')
    stride = int(re.search(r'SetGameMainLoopCallback rEnter 1 (\d+) 3', boot)[1])
    strike = float(re.search(r'let fAfter := fBeat - ([\d.]+)', incident)[1])
    initial = {}
    for name in ('_FCTripTime', '_FCTripLeft', '*FCRoadSpeed'):
        command = re.search(r'AuxVarSetFlt "' + re.escape(name) + r'" (.+)', tick)
        initial[key(name)] = number(formula(command[1]), {})
    if initial['_FCTripTime'] < 0:
        require('if iPhase == 3 && player.AuxVarGetFlt "_FCTripTime" < 0' in tick, 'Check engine pre-roll gate')
    for fps in (24, 60):
        for scene in range(1, 5 if all_routes else 3):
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
