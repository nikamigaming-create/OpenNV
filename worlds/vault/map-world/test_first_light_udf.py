"""Step the real FirstLight UDF on a synthetic highway. No audio, files or game.

This exercises branches, timing and handoff writes. NVSE compilation, real
input, mesh visibility, camera, sound and the caller's desk latch need a game.
"""
import operator
from pathlib import Path
import re
import unittest


SCRIPT = Path(__file__).with_name('begin').joinpath('FirstLight.txt').read_text(encoding='ascii')
LINES = [s for row in SCRIPT.splitlines() if (s := row.partition(';')[0].strip())]
START = LINES.index('begin function {iAction}')
ROAD, CAB, STAND, WHEEL = 0xA00, 0xA01, 0xA62, 0xA22
FLASH, COLUMN, CROWN, DUST, CAB_FILL, ROAD_FILL = LIGHTS = tuple(range(0x1B10, 0x1B16))
OPS = [{'||': operator.or_}, {'&&': operator.and_},
       {'==': operator.eq, '!=': operator.ne, '<': operator.lt, '>': operator.gt,
        '<=': operator.le, '>=': operator.ge},
       {'+': operator.add, '-': operator.sub}, {'*': operator.mul, '/': operator.truediv}]


class Highway:
    def __init__(self, hour=7.5):
        self.hour = hour
        self.aux = {'_FCLApplication': 1, '*FCLNew': 1, '*FCVaultSeen': 0, '*FCVaultEntered': 1}
        self.y = {11: -360, 12: 1120, 13: 9160}
        self.start = self.y.copy()
        self.missing = set()
        self.moves, self.cues, self.messages, self.pedal = [], [], [], []
        self.lit = set()
        self.scale = dict.fromkeys(LIGHTS, 1)
        self.angle = {}
        self.cell = self.menu = self.fps = self.wheel = 0

    def tick(self, seconds=0, action=0, use='', pad=0):
        local = {s.split()[1]: 0 for s in LINES[:START]}
        local.update(iAction=action, GetSecondsPassed=seconds, GameHour=self.hour, MenuMode=self.menu)
        result = None

        def read(expr):
            expr = expr.removeprefix('eval ')
            if expr in local:
                return local[expr]
            words = expr.split()
            for operators in OPS:
                depth = 0
                for i in reversed(range(len(words))):
                    word = words[i]
                    if not depth and word in operators:
                        left, right = read(' '.join(words[:i])), read(' '.join(words[i+1:]))
                        if word in ('&&', '||'):
                            left, right = bool(left), bool(right)
                        return operators[word](left, right)
                    depth += word.count(')') - word.count('(')
            if expr.startswith('(') and expr.endswith(')'):
                return read(expr[1:-1])
            if expr.startswith('!'):
                return not read(expr[1:])
            if expr == 'player.GetParentCell':
                return self.cell
            if expr == 'GetNumKeysPressed':
                return int(use == 'key')
            if expr == 'GetNumMouseButtonsPressed':
                return int(use == 'mouse')
            if words[0] == 'IsButtonPressed':
                return int(words[1]) == pad
            if m := re.fullmatch(r'GetFormFromMod "OpenNV\.esp" "([0-9A-F]{6})"', expr):
                form = int(m[1], 16)
                return 0 if form in self.missing else form
            if m := re.fullmatch(r'CompileScript "FCVault/(RoadList|Road|ClockTo)\.txt"', expr):
                return 0 if m[1] in self.missing else m[1]
            if expr == 'Call rList' and local['rList'] == 'RoadList':
                self.aux['*FCRoadPieces'] = list(self.y)
                return len(self.y)
            if words[0] == 'IsReference':
                return read(words[1]) in (CAB, STAND, WHEEL, *LIGHTS, *self.y)
            if words[0] == 'IsFormValid':
                return read(words[1]) == ROAD
            if expr.endswith('.GetDisabled'):
                return local[expr.partition('.')[0]] not in self.lit
            if m := re.fullmatch(r'player\.AuxVar(GetFlt|Size|GetRef) "([^"]+)"(?: (\w+))?', expr):
                op, key, index = m.groups()
                val = self.aux.get(key, 0)
                if op == 'Size':
                    return len(val) if isinstance(val, list) else int(key in self.aux)
                return val if index is None else val[read(index)]
            return float(expr)

        active, taken = [True], []
        pc, loop = START + 1, None
        for _ in range(2000):
            line = LINES[pc]
            pc += 1
            cmd, _, rest = line.partition(' ')
            if cmd == 'if':
                active.append(bool(active[-1] and read(rest)))
                taken.append(active[-1])
            elif cmd in ('elseif', 'else'):
                active[-1] = bool(active[-2] and not taken[-1] and (cmd == 'else' or read(rest)))
                taken[-1] |= active[-1]
            elif cmd == 'endif':
                active.pop()
                taken.pop()
            elif not active[-1]:
                continue
            elif cmd == 'while':
                loop = pc - 1
                if not read(rest):
                    pc = LINES.index('loop', pc) + 1
            elif cmd == 'loop':
                pc = loop
            elif cmd in ('end', 'return'):
                return result
            elif cmd == 'let':
                name, op, expr = rest.split(' ', 2)
                val = read(expr)
                if op == '+=':
                    val += local[name]
                elif op != ':=':
                    raise AssertionError(line)
                local[name] = int(val) if name.startswith('i') else val
            elif cmd == 'SetFunctionValue':
                result = int(rest)
            elif cmd == 'player.AuxVarSetFlt':
                key, value = rest.split(' ', 1)
                key = key.strip('"')
                self.aux[key] = read(value)
                if key == '*FCScoreCue':
                    self.cues.append(self.aux[key])
            elif cmd == 'player.AuxVarErase':
                self.aux.pop(rest.strip('"'), None)
            elif cmd == 'set' and rest.startswith('GameHour to '):
                self.hour = read(rest[12:])
            elif cmd == 'player.MoveTo':
                anchor = read(rest)
                self.moves.append(anchor)
                self.cell = {CAB: ROAD, STAND: 0x800}[anchor]
            elif cmd == 'player.SetAngle':
                axis, value = rest.split()
                self.angle[axis] = read(value)
            elif cmd == 'ToggleFirstPerson':
                self.fps = int(rest)
            elif cmd == 'MessageExAlt':
                self.messages.append(rest)
            elif line.startswith('Call rClock ') and local['rClock'] == 'ClockTo':
                self.hour = read(line.removeprefix('Call rClock '))
            elif line == 'Call rDrive fPush 0' and local['rDrive'] == 'Road':
                self.pedal.append(local['fPush'])
                self.wheel = 1
                for piece in self.aux['*FCRoadPieces']:
                    self.y[piece] -= seconds * self.aux['*FCRoadSpeed']
            elif line == 'rPiece.SetPosEx (rPiece.GetPos X) (rPiece.GetStartingPos Y) (rPiece.GetPos Z)':
                self.y[local['rPiece']] = self.start[local['rPiece']]
            elif line == 'rPiece.SetNifBlockRotation "Wheel" 0 0 0 0' and local['rPiece'] == WHEEL:
                self.wheel = 0
            elif m := re.fullmatch(r'(r\w+)\.(SetScale|Enable|Disable)', cmd):
                form = local[m[1]]
                if form not in LIGHTS:
                    raise AssertionError(line)
                if m[2] == 'SetScale':
                    self.scale[form] = read(rest)
                elif m[2] == 'Enable':
                    self.lit.add(form)
                else:
                    self.lit.discard(form)
            else:
                raise AssertionError(line)
        raise AssertionError('UDF did not return')


class FirstLight(unittest.TestCase):
    def enter(self, hour=7.5):
        road = Highway(hour)
        self.assertEqual(road.tick(action=1), 1)
        self.assertEqual(road.moves, [CAB])
        self.assertEqual(road.hour, 18.2)
        self.assertEqual(road.tick(), 1)
        self.assertFalse(road.cues)
        self.assertEqual(road.aux['*FCRoadLoop'], 1)
        self.assertEqual(road.fps, 1)
        self.assertEqual(road.angle, {'Z': 0, 'X': 8})
        return road

    def start(self, hour=7.5):
        road = self.enter(hour)
        for _ in range(20):
            self.assertEqual(road.tick(.1), 1)
        self.assertEqual(road.cues, [1])
        self.assertEqual(road.aux['*FCFirstSync'], 1)
        self.assertEqual(road.aux['*FCFirstTime'], 0)
        return road

    def returned(self, road, hour=7.5):
        self.assertEqual(road.moves, [CAB, STAND])
        self.assertEqual(road.hour, hour)
        self.assertEqual(road.aux['_FCLApplication'], 1)
        self.assertEqual(road.aux['*FCFirstStand'], 1)
        self.assertEqual(road.aux['*FCRoadLoop'], 0)
        self.assertEqual(road.y, road.start)
        self.assertEqual(road.wheel, 0)
        self.assertEqual(road.lit, set())
        self.assertEqual(road.scale, dict.fromkeys(LIGHTS, 1))
        for key in ('*FCFirst', '_FCFirstCab', '_FCFirstHour', '*FCFirstTime', '*FCFirstDown',
                    '*FCFirstWarm', '*FCFirstSync', '*FCFirstStill', '*FCFirstLast', '*FCFirstAge',
                    '*FCRoadCount', '*FCRoadPieces'):
            self.assertNotIn(key, road.aux)
        self.assertEqual(road.tick(action=2), 0)
        self.assertEqual(road.tick(), 0)
        self.assertEqual(road.tick(action=1), 1)  # New retried before Enter takes the stand latch
        self.assertEqual(road.moves, [CAB, STAND])

    def test_postwar_rig_never_replays_the_bomb_or_score(self):
        road = self.enter()
        road.aux['*FCTruckMatch'] = 1
        for i in range(140):
            road.tick(.1)
            self.assertFalse(road.lit)
            if road.moves[-1] == STAND:
                break
        self.assertIn(i, range(98, 103))
        self.assertFalse(road.cues)
        self.assertNotIn('*FCTruckMatch', road.aux)
        self.returned(road)

    def test_skip_the_postwar_drive_with_a_fresh_press(self):
        road = self.enter()
        road.aux['*FCTruckMatch'] = 1
        for _ in range(25):
            road.tick(.1, use='key')
        self.assertEqual(road.moves, [CAB])
        road.tick(.1)
        road.tick(.1, pad=4096)
        self.returned(road)

    def test_any_fresh_key_skips_from_the_first_frame_to_the_last(self):
        presses = [{'use': 'key'}, {'use': 'mouse'}, *({'pad': b} for b in (16, 4096, 8192, 16384, 32768))]
        for i, press in enumerate(presses):
            road = self.enter()
            road.aux['*FCTruckMatch'] = 1
            for _ in range(1 + 15 * i):
                self.assertEqual(road.tick(.1), 1)
            self.assertEqual(road.tick(.1, **press), 0)
            self.assertFalse(road.cues)
            self.returned(road)

    def test_behind_the_wheel_nobody_turns_the_drivers_head(self):
        road = self.enter()
        road.aux['*FCTruckMatch'] = 1
        road.angle = {'Z': 63, 'X': -20}
        for _ in range(60):
            road.tick(.1)
        self.assertEqual(road.angle, {'Z': 63, 'X': -20})
        self.assertFalse(road.messages)

    def test_start_only_for_the_new_unsigned_application(self):
        for invalid in [{'_FCLApplication': 0}, {'_FCLIssued': 1}, {'_FCTripPhase': 2}]:
            road = Highway()
            road.aux.update(invalid)
            original = road.aux.copy()
            self.assertEqual(road.tick(action=1), 0)
            self.assertEqual(road.aux, original)
            self.assertFalse(road.moves)
        for missing in (ROAD, CAB, STAND, *LIGHTS, 'Road', 'RoadList'):
            road = Highway()
            road.missing.add(missing)
            self.assertEqual(road.tick(action=1), 0)
            self.assertFalse(road.moves)
            self.assertEqual(road.hour, 7.5)
            self.assertNotIn('_FCFirstCab', road.aux)

    def test_waits_for_the_free_road_frame_and_only_requests_once(self):
        road = Highway()
        road.tick(action=1)
        road.cell = 0
        road.tick(5)
        road.cell, road.menu = ROAD, 1013
        road.tick(3)
        self.assertFalse(road.cues)
        self.assertFalse(road.pedal)
        road.menu = 0
        road.tick()
        road.tick(action=1)
        road.tick(1.5)
        self.assertAlmostEqual(road.aux['*FCFirstWarm'], .1)
        self.assertNotEqual(road.y, road.start)
        for _ in range(18):
            road.tick(.1)
        self.assertFalse(road.cues)
        road.tick(.1)
        road.tick(3)
        road.menu = 1013
        road.tick(30, use='key')
        self.assertEqual(road.moves, [CAB])
        self.assertEqual(road.cues, [1])
        self.assertEqual(road.aux['*FCFirstTime'], 3)
        self.assertEqual(road.angle, {'Z': 0, 'X': 0})

    def test_fresh_press_after_two_seconds_fades_just_the_opening(self):
        for press in ({'use': 'key'}, {'pad': 4096}):
            road = self.enter()
            for _ in range(20):
                road.tick(.1, **press)
            road.aux.update({'*FCScoreCue': 0, '*FCScoreVoice': 1})
            road.aux['*FCScoreFrames'] = 2400
            road.tick(0.05, **press)
            self.assertEqual(road.moves, [CAB])
            road.tick(0.03)
            self.assertEqual(road.tick(0.03, **press), 0)
            self.assertEqual(road.cues, [1, -1])
            self.assertEqual(len(road.messages), 1)
            self.returned(road)

    def test_skip_on_the_first_eligible_frame_never_posts_a_cue(self):
        road = self.enter()
        for _ in range(19):
            road.tick(.1)
        self.assertEqual(road.tick(.1, use='key'), 0)
        self.assertFalse(road.cues)
        self.assertFalse(road.messages)
        self.assertNotIn('*FCWrenBeat', road.aux)
        self.returned(road)

    def test_unavailable_audio_cannot_delay_impact_or_the_stand(self):
        road = self.start()
        road.tick(20.09)
        self.assertFalse(road.lit)
        self.assertGreater(road.pedal[-1], 0)
        self.assertNotEqual(road.y, road.start)
        road.tick(0.011)
        self.assertEqual(road.lit, set(LIGHTS))
        self.assertLess(road.pedal[-1], 0)
        self.assertAlmostEqual(road.scale[COLUMN], 0.2, places=3)
        self.assertAlmostEqual(road.scale[DUST], 0.15, places=2)
        for t in (20.21, 20.56, 21.99, 22.01, 22.11, 23.61, 23.91):
            road.tick(t - road.aux['*FCFirstTime'])
            self.assertEqual(road.scale[CROWN], road.scale[COLUMN])
            self.assertAlmostEqual(road.scale[CROWN], min(1, 0.2 + 0.8 * (t - 20.1) / 3.5))
            self.assertEqual(road.aux['*FCRoadLoop'], int(t < 22))
            self.assertEqual(FLASH in road.lit, t < 20.55 or t > 23.7)
            self.assertEqual(CAB_FILL in road.lit, t < 20.6 or t >= 23.7)
            self.assertIn(ROAD_FILL, road.lit)
            if t == 20.21:
                self.assertEqual(road.scale[FLASH], 1)
            if t >= 22.11:
                self.assertAlmostEqual(road.scale[DUST], 1.35)
        self.assertEqual(road.angle, {'Z': 0, 'X': -6})
        self.assertGreater(road.scale[FLASH], 1)
        self.assertEqual(road.tick(0.18), 0)
        self.assertEqual(road.cues, [1])
        self.assertNotIn('*FCScoreCue', road.aux)
        self.assertEqual(road.aux['*FCLNew'], 1)
        self.assertEqual(road.aux['*FCWrenBeat'], -12)
        self.returned(road)

    def test_events_stay_within_one_game_frame_at_different_rates(self):
        for fps in (15, 30, 60):
            with self.subTest(fps=fps):
                road = self.start()
                road.aux.update({'*FCScoreCue': 0, '*FCScoreVoice': 1})
                events = []
                previous = (False, True)
                for frame in range(1, 25 * fps):
                    if frame < 24 * fps:
                        road.aux['*FCScoreFrames'] = frame * 48000 // fps
                    else:
                        road.aux['*FCScoreVoice'] = 0
                        road.aux['*FCScoreFrames'] = 0
                    playing = road.tick(1 / fps)
                    current = (FLASH in road.lit, bool(road.aux['*FCRoadLoop']))
                    if current != previous:
                        events.append(frame / fps)
                        previous = current
                    if not playing:
                        break
                for actual, target in zip(events, (20.1, 20.55, 22, 23.7, 24.08), strict=True):
                    self.assertGreaterEqual(actual, target - 1e-6)
                    self.assertLessEqual(actual, target + 1 / fps + 1e-6)
                self.assertEqual(road.cues, [1])
                self.assertEqual(len(road.messages), 1)
                self.returned(road)

    def test_first_played_sample_at_the_impact_and_no_prediction(self):
        road = self.start()
        road.aux.update({'*FCScoreCue': 0, '*FCScoreVoice': 1})
        # The game clock runs fast. A frame also stalls just before impact.
        for frames in (6000, 532800, 900000, 964799):
            road.aux['*FCScoreFrames'] = frames
            road.tick(6)
            self.assertEqual(road.aux['*FCFirstSync'], 2)
            self.assertAlmostEqual(road.aux['*FCFirstTime'], frames / 48000)
            self.assertFalse(road.lit)
        road.tick(1.5)
        self.assertFalse(road.lit)
        self.assertEqual(road.aux['*FCFirstLast'], 964799)
        road.menu = 1013
        road.tick(90)
        road.menu = 0
        road.aux['*FCScoreFrames'] = 964800
        road.tick(1 / 60)
        self.assertEqual(road.lit, set(LIGHTS))
        self.assertAlmostEqual(road.aux['*FCFirstTime'], 20.1)
        self.assertEqual(road.scale[CROWN], .2)
        road.aux['*FCScoreFrames'] = 1056000
        road.tick(1 / 60)
        self.assertEqual(road.aux['*FCRoadLoop'], 0)
        self.assertNotIn(FLASH, road.lit)
        self.assertEqual(road.cues, [1])

    def test_unconsumed_request_does_not_reuse_the_previous_cursor(self):
        road = self.start()
        road.aux.update({'*FCScoreVoice': 1, '*FCScoreFrames': 1000000})
        road.tick(.05)
        self.assertFalse(road.lit)
        self.assertEqual(road.aux['*FCFirstSync'], 1)
        road.aux.update({'*FCScoreCue': 0, '*FCScoreFrames': 1200})
        road.tick(.05)
        self.assertEqual(road.aux['*FCFirstSync'], 2)
        self.assertAlmostEqual(road.aux['*FCFirstTime'], .025)

    def test_absent_failed_stalled_or_invalid_clock_falls_back_once(self):
        for failure in ('absent', 'error', 'stopped', 'reversed', 'past_end'):
            with self.subTest(failure=failure):
                road = self.start()
                if failure != 'absent':
                    road.aux.update({'*FCScoreCue': 0, '*FCScoreVoice': 1, '*FCScoreFrames': 48000})
                    road.tick(.02)
                    self.assertEqual(road.aux['*FCFirstSync'], 2)
                if failure == 'error':
                    road.aux['*FCScoreVoice'] = -5
                elif failure == 'reversed':
                    road.aux['*FCScoreFrames'] = 47999
                elif failure == 'past_end':
                    road.aux['*FCScoreFrames'] = 1152001
                for _ in range(6):
                    road.tick(.1)
                self.assertEqual(road.aux['*FCFirstSync'], 3)
                prior = road.aux['*FCFirstTime']
                road.aux['*FCScoreFrames'] = 1100000
                road.tick(.1)
                self.assertAlmostEqual(road.aux['*FCFirstTime'], prior + .1)
                self.assertFalse(road.lit)
                self.assertEqual(road.tick(24.1), 0)
                self.assertEqual(road.cues.count(1), 1)
                self.returned(road)

    def test_badly_slow_but_increasing_cursor_cannot_prevent_completion(self):
        road = self.start()
        road.aux.update({'*FCScoreCue': 0, '*FCScoreVoice': 1})
        for frame in range(1, 303):
            road.aux['*FCScoreFrames'] = frame
            if not road.tick(.1):
                break
        self.assertFalse(road.lit)
        self.assertEqual(road.cues, [1, -1])
        self.returned(road)

    def test_light_in_cab_falls_while_dust_on_the_highway_is_still_lit(self):
        road = self.start()
        road.aux.update({'*FCScoreCue': 0, '*FCScoreVoice': 1})
        for stamp, near in [(20.12, True), (20.59, True), (20.61, False), (23.69, False), (23.71, True)]:
            road.aux['*FCScoreFrames'] = round(stamp * 48_000)
            road.tick(.02)
            self.assertEqual(CAB_FILL in road.lit, near)
            self.assertIn(ROAD_FILL, road.lit)
        road.tick(action=2)
        self.returned(road)

    def test_interrupted_load_recovers_the_original_hour_and_moved_road(self):
        road = self.start(hour=0)
        road.tick(21.2)
        self.assertTrue(road.lit)
        road.aux = {k: v for k, v in road.aux.items() if k.startswith('_')}
        self.assertEqual(road.tick(), 0)
        self.returned(road, hour=0)

    def test_abort_during_ignition_never_cancels_a_later_request(self):
        road = self.start()
        road.tick(20.25)
        road.aux.update({'*FCScoreVoice': 1, '*FCScoreCue': 2})
        self.assertEqual(road.tick(action=2), 0)
        self.assertEqual(road.aux['*FCScoreCue'], 2)
        self.returned(road)

    def test_failed_road_on_arrival_or_in_motion_returns_immediately(self):
        road = Highway()
        road.tick(action=1)
        road.missing.add('RoadList')
        self.assertEqual(road.tick(), 0)
        self.assertFalse(road.cues)
        self.returned(road)
        road = self.start()
        road.tick(10)
        road.missing.add('Road')
        self.assertEqual(road.tick(), 0)
        self.returned(road)


if __name__ == '__main__':
    unittest.main()
