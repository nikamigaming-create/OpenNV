"""Exercise the Capital handoff UDF against synthetic quest and card state.

This deliberately has no actor, voice, menu or engine simulation. Advance
those inputs explicitly. Only commands this handoff should issue are accepted.
"""
from copy import deepcopy
import operator
from pathlib import Path
import re
import unittest

SOURCE = (Path(__file__).parent / 'begin' / 'ArrivalEast.txt').read_text(encoding='ascii')
TICK = (Path(__file__).parent / 'begin' / 'TripTick.txt').read_text(encoding='ascii')
CALLER = [s for row in TICK.splitlines() if (s := row.partition(';')[0].strip())]
LINES = [s for row in SOURCE.splitlines() if (s := row.partition(';')[0].strip())]
START = LINES.index('begin function {iAction}')
STATS = 'Strength Perception Endurance Charisma Intelligence Agility Luck'.split()
CG00, CG01 = 'GetStage rBirth', 'GetStage rChild'
BIRTH, NURSERY = 'GetQuestRunning rBirth', 'GetQuestRunning rChild'
BOOK = 'GetStageDone rChild 50'
MOVE, LOOK = 'GetPlayerControlsDisabled 1 0 0 0 0 0 0', 'GetPlayerControlsDisabled 0 0 0 0 1 0 0'
STEP = '_FCEastStep'
WAIT = '*FCEastWait'
GATE = '*FCEastGate'
REFUSED = '*FCTripRefused'
POLL = ('*FCEastBirth', '*FCEastBirthRun', '*FCEastChild', '*FCEastChildRun', '*FCEastMenu')
FORMS = {'GetFormFromMod "TaleOfTwoWastelands.esm" "001E0F"': 1,
         'GetFormFromMod "FalloutNV.esm" "01F388"': 2,
         'GetFormFromMod "Fallout3.esm" "014E83"': 7,
         'GetFormFromMod "Fallout3.esm" "039562"': 3,
         'GetFormFromMod "OpenNV.esp" "000A50"': 4,
         'CompileScript "FCVault/Kit.txt"': 5}
BLACK = {'BuildRef (GetModIndex "OpenNV.esp") 8017': 6}      # what the river leaves over the eyes. A hall without it still arrives
OPS = {'==': operator.eq, '!=': operator.ne, '<': operator.lt, '>': operator.gt, '>=': operator.ge}


class Driver:
    def __init__(self):
        scores = [1, 10, 6, 5, 8, 4, 6]
        self.aux = {'_FCLIssued': 1, '_FCLName': 'Southpaw', '_FCLRace': 7,
                    '_FCLPhotoData': ['picture'], '_FCLScores': scores, '*FCKit': 1}
        self.game = {**FORMS, **BLACK, BIRTH: 0, NURSERY: 0, CG00: 0, CG01: 0, BOOK: 0,
                     'GetSecondsPassed': 1 / 60, 'MenuMode': 0, 'player.GetParentCell': 8, 'rCradle.GetParentCell': 9,
                     'player.GetItemCount rCard': 1, 'player.GetRace': 7,
                     'player.GetName': 'Southpaw', MOVE: 0, LOOK: 0}
        self.game.update({f'player.GetBaseAV {k}': v for k, v in zip(STATS, scores)})
        self.events = []
        self.kit_succeeds = True
        self.stage_succeeds = True

    def tick(self, action=1, *, rejected_trip=None):
        """Interpret the small subset used by this source, including numeric guards."""
        variables = {line.split()[1]: 0 for line in LINES[:START]}
        variables['iAction'] = action

        def read(expr):
            expr = expr.removeprefix('eval ')
            for delim, reduce in [(' || ', any), (' && ', all)]:
                if delim in expr:
                    return reduce(read(arg) for arg in expr.split(delim))
            for op, compare in OPS.items():
                if f' {op} ' in expr:
                    left, right = expr.split(f' {op} ')
                    return compare(read(left), read(right))
            if ' + ' in expr:
                return sum(read(part) for part in expr.split(' + '))
            if ' * ' in expr:
                left, right = expr.split(' * ')
                return read(left) * read(right)
            if expr.startswith('(') and expr.endswith(')'):
                return read(expr[1:-1])
            if expr.startswith('!'):
                return not read(expr[1:])
            if expr.lstrip('-').isdigit():
                return int(expr)
            if expr.startswith('"'):
                return expr.strip('"')
            if expr in variables:
                return variables[expr]
            if expr == 'MenuMode 1060':
                return self.game['MenuMode'] == 1060
            if expr == 'GetActiveMenuMode':
                return self.game['MenuMode']
            if expr.startswith(('IsFormValid ', 'IsReference ')):
                return bool(variables[expr.split()[1]])
            if expr.startswith('sv_Length '):
                return len(variables[expr.split()[1]])
            ref = re.fullmatch(r'player\.AuxVar(GetFlt|GetStr|GetRef|Size) "([^"]+)"(?: (\w+))?', expr)
            if ref:
                cmd, key, index = ref.groups()
                if cmd == 'Size':
                    return len(self.aux.get(key, []))
                data = self.aux.get(key, '' if cmd == 'GetStr' else 0)
                return data if index is None else data[read(index)]
            return self.game[expr]

        lines, pc = LINES, START + 1
        if rejected_trip:
            variables = {'iDone': -1, 'iPhase': 8, 'iDest': rejected_trip}
            lines, pc = CALLER, CALLER.index('if iDone < 0')
        stack, active, result = [], True, None
        for _ in range(400):
            line = lines[pc]
            pc += 1
            cmd, _, arg = line.partition(' ')
            if cmd in ('if', 'while'):
                parent = active
                active = parent and read(arg)
                stack.append((parent, active, pc - 1))
            elif cmd == 'elseif':
                parent, taken, start = stack.pop()
                active = parent and not taken and read(arg)
                stack.append((parent, taken or active, start))
            elif cmd in ('endif', 'loop'):
                parent, _, start = stack.pop()
                if cmd == 'loop' and active:
                    pc = start
                active = parent
            elif active:
                if cmd == 'let':
                    name, op, text = arg.split(' ', 2)
                    value = read(text)
                    if op == '+=':
                        value += variables[name]
                    elif op != ':=':
                        raise ValueError(op)
                    variables[name] = int(value) if name.startswith('i') else value
                elif cmd == 'SetFunctionValue':
                    result = int(arg)
                elif cmd in ('end', 'return'):
                    return result
                elif cmd == 'sv_Destruct':
                    for name in arg.split():
                        del variables[name]
                elif rejected_trip and line == 'player.AuxVarSetFlt "_FCTripPhase" (0 - iPhase)':
                    self.aux['_FCTripPhase'] = -variables['iPhase']
                elif rejected_trip and line == 'player.AuxVarSetFlt "*FCRoadLoop" 0':
                    self.aux['*FCRoadLoop'] = 0
                elif rejected_trip and line == 'EnablePlayerControls 1 0 0 0 0 1 1':
                    self.events.append('unlock')
                elif cmd == 'player.AuxVarSetFlt':
                    key, value = arg.split()
                    key = read(key)
                    if key not in (STEP, WAIT, GATE, REFUSED, *POLL):
                        raise ValueError(line)
                    self.aux[key] = read(value)
                elif line == 'player.AuxVarErase "*FCEastWait"':
                    self.aux.pop(WAIT, None)
                elif line == 'Call rKit 2':
                    self.events.append('bag')
                    if self.kit_succeeds:
                        self.aux.update({'*FCKit': 2, '*FCKitPlace': 2})
                elif line == 'player.MoveTo rCradle':
                    self.events.append('move')
                elif line == 'rCradle.SetPosEx 0 (0 - 27000) (0 - 900)':
                    # Only the black of the river may be put away here, and only after the move.
                    if variables['rCradle'] != 6 or 'move' not in self.events:
                        raise ValueError(line)
                elif line == 'player.SetAngle Z 180':
                    self.events.append('face')
                elif line == 'StartQuest rBirth':
                    self.game[BIRTH] = 1
                    self.events.append('start')
                elif line == 'SetStage rBirth 80':
                    self.events.append('traits')
                    if self.stage_succeeds:
                        self.game[CG00] = 80
                elif line == 'SetStage rChild 50':
                    self.events.append('credit')
                    if self.stage_succeeds:
                        self.game.update({CG01: 50, BOOK: 1})
                else:
                    raise ValueError(line)
        raise ValueError('Unbounded UDF loop')


class Capital(unittest.TestCase):
    def unchanged(self, driver, expected, action=1):
        before = deepcopy(vars(driver))
        self.assertEqual(driver.tick(action), expected)
        after = deepcopy(vars(driver))
        if action == 1 and before['aux'].get(STEP) in (2, 3, 4):
            # Only the diagnostic observations may change during these waits.
            # The wait budget, durable receipts, identity and events still match.
            for state in (before, after):
                for key in (GATE, *POLL):
                    state['aux'].pop(key, None)
        self.assertEqual(after, before)

    def test_preflight_cannot_change_a_character(self):
        driver = Driver()
        for _ in range(2):
            self.unchanged(driver, 1, 0)
        for action in (-1, .5, 2):
            self.unchanged(driver, -1, action)
        for key in FORMS:
            driver = Driver()
            driver.game[key] = 0
            self.unchanged(driver, -1, 0)
            self.unchanged(driver, -1)

    def test_wrong_record_or_existing_quest_never_starts(self):
        for key, bad in [(BIRTH, 1), (NURSERY, 1), (CG00, 65), (CG01, 10),
                         ('player.GetItemCount rCard', 0), ('player.GetItemCount rCard', 2),
                         ('player.GetRace', 5), ('player.GetName', 'Eastbound')]:
            driver = Driver()
            driver.game[key] = bad
            self.unchanged(driver, -1)
        for key, bad in [('_FCLIssued', 0), ('_FCLTray', 1), ('_FCLName', ''),
                         ('_FCLRace', 0), ('_FCLPhotoData', []), ('*FCKitPlace', 1),
                         ('*FCKit', 2), (STEP, 1.5), (STEP, 7)]:
            driver = Driver()
            driver.aux[key] = bad
            self.unchanged(driver, -1)

    def test_reject_invalid_signed_points_and_each_mismatched_base(self):
        for scores in [[5] * 6, [5] * 8, [5] * 7, [0, 10] + [6] * 5,
                       [11, 4] + [5] * 5, [7.5, 7.5] + [5] * 5]:
            driver = Driver()
            driver.aux['_FCLScores'] = scores
            for key, value in zip(STATS, scores):
                driver.game[f'player.GetBaseAV {key}'] = value
            self.unchanged(driver, -1)
        for stat in STATS:
            driver = Driver()
            driver.game[f'player.GetBaseAV {stat}'] += 1
            self.unchanged(driver, -1)

    def test_wait_behind_voice_and_player_menus(self):
        for name in ('*FCWrenVoice', '*FCWrenSay', '*FCLMode', '*FCLInspect'):
            driver = Driver()
            driver.aux[name] = 1
            self.unchanged(driver, 0, 0)
            self.unchanged(driver, 0)
        driver = Driver()
        driver.game['MenuMode'] = 1
        self.unchanged(driver, 0)
        driver.game['MenuMode'] = 1060
        self.unchanged(driver, -1)

    def test_failed_voice_is_idle_but_queued_request_still_blocks(self):
        driver = Driver()
        driver.aux['*FCWrenVoice'] = -1
        driver.aux['*FCWrenSay'] = 17
        self.unchanged(driver, 0)
        driver.aux['*FCWrenSay'] = 0
        self.assertEqual(driver.tick(0), 1)
        self.assertEqual(driver.events, [])

    def test_reload_rechecks_driver_before_starting_native_quest(self):
        driver = Driver()
        self.assertEqual(driver.tick(), 0)
        driver.game['player.GetParentCell'] = driver.game['rCradle.GetParentCell']
        driver.game['player.GetName'] = 'Eastbound'
        self.unchanged(driver, -1)
        self.assertEqual(driver.events, ['bag', 'move'])
        driver = self.enter()
        driver.game[BIRTH] = 0
        self.unchanged(driver, -1)

    def enter(self):
        driver = Driver()
        self.assertEqual(driver.tick(), 0)
        self.assertEqual(driver.aux[STEP], 1)
        self.assertEqual(driver.events, ['bag', 'move'])
        self.unchanged(driver, 0)
        # A load during transfer keeps the durable step but loses session values.
        driver.aux = {k: v for k, v in driver.aux.items() if k.startswith('_')}
        driver.game['player.GetParentCell'] = driver.game['rCradle.GetParentCell']
        self.unchanged(driver, 0, 0)
        self.assertEqual(driver.tick(), 0)
        self.assertEqual(driver.aux[STEP], 2)
        self.assertEqual(driver.events, ['bag', 'move', 'face', 'start', 'traits'])
        return driver

    def playroom(self):
        driver = self.enter()
        for stage, menu in ((80, 1), (80, 0), (90, 0), (100, 0)):
            driver.game.update({CG00: stage, 'MenuMode': menu})
            self.unchanged(driver, 0)
        driver.game.update({BIRTH: 0, NURSERY: 1, CG01: 5})
        self.unchanged(driver, 0)
        driver.game[CG01] = 10
        self.assertEqual(driver.tick(), 0)
        self.assertEqual(driver.aux[STEP], 3)
        for stage in (12, 14, 16, 18, 20, 30):
            driver.game[CG01] = stage
            self.unchanged(driver, 0)
        driver.game[CG01] = 40
        return driver

    def test_native_transfer_can_pause_across_quest_and_cell_changes(self):
        driver = self.enter()
        driver.game.update({CG00: 80, 'MenuMode': 1084})
        self.unchanged(driver, 0)
        driver.game.update({CG00: 90, 'MenuMode': 0, BIRTH: 0})
        self.assertEqual(driver.tick(), 0)
        self.assertEqual(driver.aux[GATE], 23)
        self.assertEqual(driver.aux[WAIT], 1)
        for _ in range(150):
            driver.game['MenuMode'] = 1001
            self.unchanged(driver, 0)
        driver.game.update({CG00: 100, CG01: 5, NURSERY: 1, 'MenuMode': 0})
        self.assertEqual(driver.tick(), 0)
        self.assertNotIn(WAIT, driver.aux)
        self.assertEqual(driver.aux[STEP], 2)
        self.assertEqual(tuple(driver.aux[key] for key in POLL), (100, 0, 5, 1, 0))
        driver.aux = {k: v for k, v in driver.aux.items() if k.startswith('_')}
        self.unchanged(driver, 0, 0)
        self.unchanged(driver, 0)
        driver.game[CG01] = 10
        self.assertEqual(driver.tick(), 0)
        self.assertEqual(driver.aux[STEP], 3)
        driver.game[CG01] = 40
        self.assertEqual(driver.tick(), 0)
        self.assertEqual(driver.tick(), 1)
        self.assertEqual(driver.events, ['bag', 'move', 'face', 'start', 'traits', 'credit'])

    def test_late_quest_start_cannot_grant_early_credit(self):
        driver = self.enter()
        driver.game.update({CG00: 95, BIRTH: 0})
        self.assertEqual(driver.tick(), 0)
        self.assertEqual(driver.aux[GATE], 22)
        driver.game[CG00] = 100
        for child in (0, 5, 10):
            driver.game[CG01] = child
            self.assertEqual(driver.tick(), 0)
            self.assertEqual(driver.aux[GATE], 24)
            self.assertEqual(driver.aux[STEP], 2)
            self.assertNotIn('credit', driver.events)
        driver.game[NURSERY] = 1
        self.assertEqual(driver.tick(), 0)
        self.assertEqual(driver.aux[STEP], 3)
        self.assertNotIn(WAIT, driver.aux)

    def test_timeout_and_bad_stages_report_the_rejecting_poll(self):
        driver = self.enter()
        driver.game.update({CG00: 90, BIRTH: 0})
        for attempt in range(1, 121):
            self.assertEqual(driver.tick(), 0)
            self.assertEqual(driver.aux[WAIT], attempt)
        self.unchanged(driver, -1)
        self.assertEqual(driver.aux[GATE], 23)
        self.assertEqual(tuple(driver.aux[key] for key in POLL), (90, 0, 0, 0, 0))
        for stage in (0, 79, 101):
            driver.game[CG00] = stage
            self.unchanged(driver, -1)
            self.assertEqual(driver.aux[GATE], 20)
            self.assertEqual(driver.aux[POLL[0]], stage)
        self.assertEqual(driver.events.count('traits'), 1)
        self.assertNotIn('credit', driver.events)

    def test_active_book_collision_captures_exact_menu_without_advancing(self):
        driver = self.playroom()
        driver.game['MenuMode'] = 1060
        self.unchanged(driver, -1)
        self.assertEqual(driver.aux[GATE], 10)
        self.assertEqual(tuple(driver.aux[key] for key in POLL), (100, 0, 40, 1, 1060))
        self.assertNotIn('credit', driver.events)

    def test_failed_dispatch_releases_its_lock_only_before_native_transfer(self):
        for dest, step, can_unlock in [(1, 0, True), (2, 0, True), (2, 1, True),
                                       (2, 2, False), (2, 3, False), (2, 4, False)]:
            driver = Driver()
            driver.aux.update({STEP: step, '_FCTripPhase': 8, '*FCRoadLoop': 1})
            for _ in range(47):
                driver.tick(rejected_trip=dest)
                self.assertEqual(driver.aux['_FCTripPhase'], 8)  # Another mod may hold the controls for a moment.
            driver.tick(rejected_trip=dest)
            self.assertEqual(driver.aux['_FCTripPhase'], -8)
            self.assertEqual(driver.aux['*FCRoadLoop'], 0)
            self.assertEqual(driver.events, ['unlock'] if can_unlock else [])

    def test_one_native_choice_and_one_credit_with_no_escort_skip(self):
        driver = self.playroom()
        self.assertEqual(driver.tick(), 0)
        self.assertEqual(driver.aux[STEP], 4)
        for lock in (MOVE, LOOK):
            driver.game[lock] = 1
            self.unchanged(driver, 0)
            driver.game[lock] = 0
        self.assertEqual(driver.tick(), 1)
        self.assertEqual(driver.aux[STEP], 5)
        self.assertEqual(driver.events, ['bag', 'move', 'face', 'start', 'traits', 'credit'])
        self.assertEqual(driver.game[CG01], 50)
        # Later age and character changes are wholly outside the handoff.
        driver.game.update({CG01: 100, NURSERY: 0, 'player.GetRace': 11,
                            'player.GetBaseAV Strength': 9})
        self.unchanged(driver, 1)
        self.unchanged(driver, 1, 0)

    def test_ambiguous_book_or_changed_character_never_gets_credit(self):
        for key, bad, gate in [('player.GetItemCount rCard', 0, 50), ('player.GetRace', 12, 51),
                               ('player.GetName', 'Eastbound', 52), ('player.GetBaseAV Luck', 7, 54),
                               (BOOK, 1, 30), (CG01, 50, 30), (NURSERY, 0, 30), ('MenuMode', 1060, 10)]:
            driver = self.playroom()
            driver.game[key] = bad
            self.unchanged(driver, -1)
            self.assertEqual(driver.aux[GATE], gate)
            self.assertNotIn('credit', driver.events)

    def test_partial_calls_do_not_replay_work(self):
        driver = Driver()
        driver.kit_succeeds = False
        self.assertEqual(driver.tick(), -1)
        self.unchanged(driver, -1)
        self.assertEqual(driver.events, ['bag'])
        driver = self.playroom()
        driver.stage_succeeds = False
        self.assertEqual(driver.tick(), 0)
        self.unchanged(driver, -1)
        self.assertEqual(driver.events.count('credit'), 1)
        driver = self.enter()
        driver.game[CG00] = 0
        self.unchanged(driver, -1)
        self.assertEqual(driver.events.count('traits'), 1)


if __name__ == '__main__':
    unittest.main()
