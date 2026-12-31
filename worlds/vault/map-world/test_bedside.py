"""Follow the signed driver's first bedside visit through the actual UDFs.

Only the game's events, license rendering, sound, kit and native menu results
are synthetic. This cannot prove the engine's stage order, audio or inputs.
"""
from pathlib import Path
import re
import unittest

from test_arrival_west import ACTIONS, ON_HIS_FEET, RELEASE, RISE, SCORES, Trip, number


ROOT = Path(__file__).with_name('begin')
SCRIPTS = {name: [s for row in (ROOT / (name + '.txt')).read_text('ascii').splitlines()
                  if (s := row.partition(';')[0].strip())]
           for name in ('TripTick', 'TripRescue', 'Clinic', 'ClinicStage', 'ClinicPick', 'Revise', 'RevisePick',
                        'License', 'LicenseStats', 'LicenseShow', 'LicensePick')}
QUEST = 0x104C1C
HOUSE = 2
TIMER = 'GetVariable "bRunTimer" rClinic'
GIVE = 'GetVariable "bGiveTest" rClinic'
BEGAN = 'GetVariable "bBeganTest" rClinic'
MOVE = 'GetPlayerControlsDisabled 1 0 0 0 0 0 0'
LOOK = 'GetPlayerControlsDisabled 0 0 0 1 0 0 0'


class Visit(Trip):
    def __init__(self):
        super().__init__()
        self.saved.update(_FCTripPhase=7, _FCTripHour=11)
        self.query.update({'rDoc.GetParentCell': HOUSE, 'rReturn.GetParentCell': HOUSE,
                           'rDoc.GetSitting': 3, 'rDoc.GetDisabled': 0, 'rDoc.GetDead': 0,
                           'rBag.GetItemCount rCard': 0, 'player.AuxVarSize "_FCLPhotoData"': 8,
                           'rPlace.GetParentCell': HOUSE,
                           'rDoc.IsTalking': 0, 'player.IsTalking': 0, GIVE: 0, TIMER: 1,
                           'GetModIndex "TaleOfTwoWastelands.esm"': 255})
        self.calls, self.events = [], []
        self.watch = set()
        self.pending = None
        self.hour = 20
        self.sound_ready = 1

    def tick(self, menu=0, count=1):
        for _ in range(count):
            self.run('TripTick', menu=menu)

    def native(self, stage):
        self.query['GetStage rClinic'] = stage
        self.query[TIMER] = 1
        if stage in self.watch:
            self.run('ClinicStage', QUEST, stage)

    def pick(self, button):
        callback, self.pending = self.pending, None
        self.run(callback, button)

    def run(self, script, *args, menu=0):
        self.calls.append((script, *args))
        if script == 'ArrivalWest':
            return self.call(*args, menu=menu)
        if script == 'TripSound':
            return self.sound_ready
        if script == 'Kit':
            self.saved.update({'_FCDPacked': 1, '*FCKit': 2, '*FCKitPlace': args[0]})
            return 0
        if script == 'ClockTo':
            self.hour = args[0]
            return 0
        if script in ('TripScene', 'ClinicPaper'):
            return 1
        lines = SCRIPTS[script]
        local, handles = {}, {}
        result = 0

        def form(match):
            value = int(match[1], 16)
            return str(1 if value == 0xA00 else value)

        def read(expr):
            expr = expr.removeprefix('eval ')
            if one := re.fullmatch(r'Call (\w+) \((.+)\)', expr):
                return self.run(handles[one[1]], read(one[2]), menu=menu)
            if expr.startswith('Call '):
                _, handle, *params = expr.split()
                return self.run(handles[handle], *(read(v) for v in params), menu=menu)
            expr = re.sub(r'GetFormFromMod "(?:OpenNV\.esp|FalloutNV\.esm)" "([0-9A-F]{6})"', form, expr)
            if expr == '!(Call rRead 0)':
                return not read('Call rRead 0')
            if ' iIndex' in expr:
                expr = expr.replace(' iIndex', ' ' + str(local['iIndex']))
            queries = dict(self.query)
            queries.update({'MenuMode': int(bool(menu)), 'MenuMode 1001': int(menu == 1001)})
            queries['player.AuxVarSize "_FCTripHour"'] = int('_FCTripHour' in self.saved)
            expr = re.sub(r'player\.AuxVarGetFlt "(\*FCL\w+)" ([0-6])',
                          lambda m: str(self.saved.get(m[1], {}).get(int(m[2]), 0)), expr)
            return number(expr, local, queries, self.saved)

        active, taken = [True], []
        pc, loop = 0, None
        for _ in range(600):
            line = lines[pc]
            pc += 1
            op, _, rest = line.partition(' ')
            if op in ('int', 'float', 'ref', 'string_var'):
                local[rest] = 0
            elif op == 'begin':
                local.update(zip(re.findall(r'\w+', rest.partition('{')[2]), args, strict=True))
            elif op == 'if':
                active.append(bool(active[-1] and read(rest)))
                taken.append(active[-1])
            elif op in ('elseif', 'else'):
                active[-1] = bool(active[-2] and not taken[-1] and (op == 'else' or read(rest)))
                taken[-1] |= active[-1]
            elif op == 'endif':
                taken.pop()
                active.pop()
            elif not active[-1]:
                continue
            elif op == 'while':
                loop = pc - 1
                if not read(rest):
                    pc = lines.index('loop', pc) + 1
            elif op == 'loop':
                pc = loop
            elif op in ('return', 'end'):
                return result
            elif op == 'SetFunctionValue':
                result = read(rest)
            elif op == 'let':
                var, assign, expr = rest.split(' ', 2)
                if match := re.fullmatch(r'CompileScript "FCVault/(\w+)\.txt"', expr):
                    handles[var] = match[1]
                    local[var] = int(match[1] not in self.missing)
                elif assign == '+=':
                    local[var] += read(expr)
                elif assign == ':=':
                    local[var] = read(expr)
                else:
                    raise AssertionError(line)
            elif op == 'Call':
                read(line)
            elif op == 'player.AuxVarSetFlt':
                key, expr = rest.split(' ', 1)
                key = key.strip('"')
                if m := re.fullmatch(r'(.+) (iIndex|[0-6])', expr):
                    self.saved.setdefault(key, {})[read(m[2])] = read(m[1])
                else:
                    self.saved[key] = read(expr)
            elif op == 'player.AuxVarErase':
                self.saved.pop(rest.strip('"'), None)
            elif op == 'set' and rest.startswith('GameHour to '):
                self.hour = read(rest.removeprefix('GameHour to '))
            elif op == 'MessageBoxExAlt':
                if self.pending or '*FCClinicPage' in self.saved and handles['rPick'] != 'ClinicPick':
                    raise AssertionError('Overlapping questions')
                self.pending = handles[rest.split()[0]]
            elif op in ('MessageEx', 'sv_Destruct'):
                continue
            elif op == 'SetOnQuestStageEventHandler':
                handle, bind, quest, stage, stop = rest.split()
                if handles[handle] != 'ClinicStage' or local[quest] != QUEST or stop != '1':
                    raise AssertionError(line)
                (self.watch.add if bind == '1' else self.watch.remove)(int(stage))
            elif op == 'SetVariable':
                key, value, ref = rest.split()
                if local[ref] != QUEST:
                    raise AssertionError(line)
                self.query[f'GetVariable {key} rClinic'] = read(value)
            else:
                self.events.append(line)
                if line == 'StopQuest rBegin':
                    self.query['GetQuestRunning rBegin'] = 0
                elif line == 'StartQuest rClinic':
                    self.query['GetQuestRunning rClinic'] = 1
                elif op == 'SetStage':
                    stage = int(rest.split()[1])
                    self.query['GetStage rClinic'] = stage
                    self.query[f'GetStageDone rClinic {stage}'] = 1
                elif op in ('EnablePlayerControls', 'DisablePlayerControls'):
                    for i, key in [(0, MOVE), (3, LOOK)]:
                        if rest.split()[i] == '1':
                            self.query[key] = int(op == 'DisablePlayerControls')
                elif op == 'player.MoveTo':
                    self.query['player.GetParentCell'] = {0x103E6B: HOUSE, 0x103E61: HOUSE, 0xA62: 0x800, 0x801: 0x800}[local[rest.split()[0]]]
                elif line == 'rBag.MoveTo rDoor -320 -4 1':
                    self.query['rBag.GetParentCell'] = HOUSE
                elif line == 'rDoc.SayTo player rWord':
                    if local['rWord'] != 0xC8:
                        raise AssertionError(line)
                elif op not in ('player.SetAngle', 'SetTagSkills', 'ShowTraitMenu', 'ToggleFirstPerson', 'SetObjectiveCompleted',
                                 'player.RemoveScriptPackage', 'player.AddScriptPackage'):
                    raise AssertionError(line)
        raise AssertionError(f'{script} did not return')


class Bedside(unittest.TestCase):
    def at_name(self):
        visit = Visit()
        visit.tick()
        self.assertEqual(visit.saved['_FCTripPhase'], 8)
        self.assertEqual(visit.calls.count(('ArrivalWest', 0)), 1)
        self.assertEqual(visit.query['GetQuestRunning rBegin'], 0)
        visit.tick()
        self.assertEqual(visit.query['player.GetParentCell'], HOUSE)
        self.assertEqual(visit.query[MOVE], 1)
        visit.tick(count=10)
        self.assertEqual(visit.saved['_FCClinicStep'], 2)
        self.assertEqual(visit.query['rBag.GetParentCell'], HOUSE)
        self.assertEqual(visit.hour, 11)
        visit.tick(count=4)
        self.assertEqual(visit.events.count('SetStage rClinic 0'), 1)
        self.assertEqual(visit.watch, {10, 30, 98})
        self.assertNotIn(('License', 4), visit.calls)
        visit.native(10)
        self.assertEqual(visit.query[TIMER], 0)
        self.assertEqual(visit.saved['_FCClinicMark'], 10)
        return visit

    def at_review(self):
        visit = self.at_name()
        visit.tick()
        self.assertEqual(visit.saved['*FCReader'], 1)
        self.assertEqual(visit.saved['*FCLDraft'], dict(enumerate(SCORES)))
        visit.run('LicenseShow')
        self.assertEqual(visit.pending, 'LicensePick')
        visit.saved['*FCLPaint'] = 3
        visit.pick(1)
        self.assertEqual(visit.saved['_FCReaderDone'], 1)
        self.assertEqual(visit.saved['_FCClinicAnswer'], 2)
        visit.tick(count=3)
        self.assertEqual(visit.events.count('SetStage rClinic 15'), 1)
        self.assertIsNone(visit.pending)
        visit.native(30)
        visit.tick()
        self.assertEqual(visit.pending, 'RevisePick')
        return visit

    def at_word(self):
        visit = self.at_review()
        visit.pick(0)
        self.assertEqual(visit.saved['_FCReviewedAt'], 1)
        for page, button in ((4, 0), (1, 1), (2, 0)):
            visit.tick()
            if page == 1:
                visit.tick()
            self.assertEqual(visit.pending, 'ClinicPick')
            self.assertEqual(visit.saved['*FCClinicPage'], page)
            visit.tick(menu=1001)
            self.assertEqual(visit.calls[-1], ('ClinicPaper',))
            visit.pick(button)
        visit.tick(count=2)
        self.assertEqual(visit.saved['_FCClinicStep'], 7)
        self.assertEqual(visit.saved['_FCClinicAsk'], 2)
        self.assertEqual(visit.query[GIVE], 1)
        self.assertEqual(visit.events.count('SetObjectiveCompleted rClinic 40 1'), 1)
        self.assertEqual(visit.events.count('rDoc.SayTo player rWord'), 1)
        self.assertIsNone(visit.pending)
        return visit

    def test_wrong_room_wrong_step_and_unsigned_events_cannot_pause_native_opening(self):
        for stage, step in ((10, 2), (30, 3), (98, 8)):
            cases = [('_FCClinicStep', i) for i in range(10) if i != step]
            cases += [('_FCTripPhase', 7), ('_FCTripTo', 2), ('_FCTripOrigin', 1),
                      ('_FCLIssued', 0), ('_FCLTray', 1), ('player.GetParentCell', 1),
                      ('player.GetItemCount rCard', 0), ('player.GetItemCount rCard', 2),
                      ('quest', QUEST + 1), ('stage', 105)]
            for key, value in cases:
                with self.subTest(stage=stage, key=key, value=value):
                    visit = Visit()
                    visit.saved.update(_FCTripPhase=8, _FCClinicStep=step)
                    visit.query['player.GetParentCell'] = HOUSE
                    if key.startswith('_'):
                        visit.saved[key] = value
                    elif key in visit.query:
                        visit.query[key] = value
                    before = dict(visit.saved)
                    visit.run('ClinicStage', value if key == 'quest' else QUEST,
                              value if key == 'stage' else stage)
                    self.assertEqual(visit.saved, before)
                    self.assertEqual(visit.query[TIMER], 1)

    def test_name_waits_for_speech_and_a_painted_signed_license(self):
        visit = self.at_name()
        for speaker in ('rDoc.IsTalking', 'player.IsTalking'):
            visit.query[speaker] = 1
            visit.tick()
            visit.query[speaker] = 0
        visit.tick(menu=1009)
        self.assertNotIn(('License', 4), visit.calls)
        visit.tick(count=3)
        self.assertEqual(visit.calls.count(('License', 4)), 1)
        visit.run('LicenseShow')
        visit.pick(0)
        self.assertNotIn('_FCReaderDone', visit.saved)
        visit.tick()
        self.assertEqual(visit.calls.count(('License', 4)), 2)
        self.assertNotIn('SetStage rClinic 15', visit.events)
        self.assertFalse(visit.actions)

    def test_office_correction_returns_to_the_same_question_at_the_bed(self):
        visit = self.at_review()
        visit.pick(1)
        visit.tick(count=2)
        self.assertEqual(visit.query['player.GetParentCell'], 0x800)
        self.assertEqual(visit.calls.count(('License', 3)), 1)
        self.assertEqual(visit.saved['*FCLReassign'], 1)
        self.assertNotIn('_FCReviewedAt', visit.saved)
        visit.saved['*FCLConfirm'] = 2
        visit.tick()
        visit.pick(1)
        visit.tick(count=2)
        self.assertEqual(visit.query['player.GetParentCell'], HOUSE)
        self.assertEqual(visit.saved['_FCReviewedAt'], 1)
        self.assertEqual(visit.saved['_FCClinicMark'], 30)
        self.assertNotIn('_FCRevision', visit.saved)
        self.assertEqual(visit.events.count('player.AddScriptPackage rCall'), 1)
        self.assertFalse(visit.actions)
        visit.tick()
        self.assertEqual(visit.saved['*FCClinicPage'], 4)

    def test_changed_base_stat_never_authorizes_a_correction(self):
        visit = self.at_review()
        visit.pick(1)
        visit.query['player.GetBaseAV Strength'] = 9
        visit.tick(count=2)
        self.assertEqual(visit.saved['_FCLResult'], 2)
        self.assertEqual(visit.saved['_FCRevision'], 3)
        self.assertNotIn('*FCLReassign', visit.saved)
        self.assertNotIn(('LicenseSign',), visit.calls)
        self.assertEqual(visit.query['player.AuxVarGetFlt "_FCLScores" 0'], 10)
        visit.tick(count=2)
        self.assertEqual(visit.query['player.GetParentCell'], HOUSE)
        self.assertFalse(visit.actions)

    def test_association_then_95_waits_for_the_native_98_event(self):
        for button in (0, 1):
            with self.subTest(button=button):
                visit = self.at_word()
                visit.run('ClinicPick', button)
                self.assertNotIn('_FCClinicWord', visit.saved)
                visit.query[BEGAN] = 1
                visit.tick()
                self.assertIsNone(visit.pending)
                visit.query[GIVE] = 0
                visit.query['rDoc.IsTalking'] = 1
                visit.tick()
                self.assertIsNone(visit.pending)
                visit.query['rDoc.IsTalking'] = 0
                visit.tick()
                self.assertEqual(visit.saved['*FCClinicPage'], 5)
                visit.tick(menu=1001)
                self.assertNotIn('SetStage rClinic 95', visit.events)
                visit.run('ClinicPick', -1)
                self.assertNotIn('_FCClinicWord', visit.saved)
                visit.pick(button)
                visit.run('ClinicPick', 1 - button)
                self.assertEqual(visit.saved['_FCClinicWord'], button + 1)
                visit.tick(count=4)
                self.assertEqual(visit.events.count('SetStage rClinic 95'), 1)
                self.assertEqual(visit.saved['_FCClinicStep'], 8)
                self.assertFalse(visit.actions)
                visit.query['GetStage rClinic'] = 98  # A stage read alone is not the event.
                visit.tick()
                self.assertEqual(visit.saved['_FCClinicStep'], 8)
                visit.native(98)
                self.assertEqual(visit.query[TIMER], 0)
                visit.tick()
                self.assertEqual(visit.watch, set())
                self.assertEqual(visit.saved['_FCClinicStep'], 9)
                self.assertFalse(visit.actions)
                for menu in (0, 1048, 0, 1084, 0):
                    visit.tick(menu)
                self.assertEqual(visit.actions, list(ACTIONS[:3] + RISE))
                self.assertEqual(visit.query['GetStage rClinic'], 105)
                visit.tick(count=20)
                self.assertNotIn('_FCTripOrigin', visit.saved)
                self.assertEqual(visit.saved['_FCTripPhase'], 8)
                visit.native(110)
                visit.query['GetObjectiveDisplayed rClinic 50'] = 1
                visit.query[MOVE] = 0
                visit.tick(count=3)
                self.assertEqual(visit.actions, list(ACTIONS[:3] + RISE + RELEASE + ON_HIS_FEET))
                self.assertEqual(visit.saved['_FCTripOrigin'], 1)
                self.assertEqual(visit.saved['_FCTripPhase'], 0)
                self.assertEqual(visit.saved['_FCWestArrival'], 7)
                self.assertEqual([s for s in visit.events if s.startswith('SetStage ')],
                                 ['SetStage rClinic 0', 'SetStage rClinic 15', 'SetStage rClinic 95'])

    def test_reloaded_room_reattaches_handlers_without_a_second_wake(self):
        visit = self.at_name()
        visit.watch.clear()
        visit.saved = {k: v for k, v in visit.saved.items() if k.startswith('_')}
        visit.tick(menu=1013)
        self.assertEqual(visit.watch, {10, 30, 98})
        visit.tick()
        self.assertEqual(visit.events.count('SetStage rClinic 0'), 1)
        self.assertEqual(visit.calls.count(('License', 4)), 1)
        self.assertEqual(visit.events.count('player.MoveTo rSeat'), 1)
        self.assertFalse(visit.actions)

    def test_road_preflight_failed_or_voice_busy_never_moves_player(self):
        visit = Visit()
        visit.sound_ready = 0
        visit.tick(count=2)
        self.assertEqual(visit.saved['_FCTripPhase'], 7)
        self.assertNotIn(('ArrivalWest', 0), visit.calls)
        visit.sound_ready = 1
        visit.query['GetStage rClinic'] = 115
        visit.tick(count=47)
        self.assertEqual(visit.saved['_FCTripPhase'], 7)
        visit.tick()
        self.assertEqual(visit.saved['_FCTripPhase'], -7)
        self.assertNotIn('StopQuest rBegin', visit.events)
        self.assertNotIn('player.MoveTo rSeat', visit.events)
        self.assertNotIn('_FCTripOrigin', visit.saved)
        self.assertFalse(visit.actions)

    def test_doctor_not_seated_times_out_without_taking_the_kit(self):
        visit = Visit()
        visit.query['rDoc.GetSitting'] = 0
        visit.tick(count=2)
        visit.saved['*FCClinicWait'] = 120
        visit.tick()
        self.assertEqual(visit.saved['_FCTripPhase'], -8)
        self.assertEqual(visit.query[MOVE], 0)
        self.assertNotIn('_FCTripOrigin', visit.saved)
        self.assertFalse(visit.watch)
        self.assertFalse(visit.actions)


class Rescue(unittest.TestCase):
    """No refused arrival may lock the map, the license machine or the cab for good."""

    def test_refusal_on_the_road_returns_to_the_board(self):
        visit = Visit()
        visit.query['GetStage rClinic'] = 0
        visit.saved.update({'_FCTripPhase': -7, '_FCReaderDone': 1, '*FCKitPlace': 1})
        visit.tick()
        self.assertEqual(visit.saved['_FCTripPhase'], 0)
        self.assertEqual(visit.query['player.GetParentCell'], 0x800)
        self.assertEqual(visit.hour, 11)
        self.assertEqual(visit.query[MOVE], 0)
        for gone in ('_FCTripHour', '_FCReaderDone', '*FCKitPlace', '_FCTripOrigin'):
            self.assertNotIn(gone, visit.saved)

    def test_refusal_at_the_doctor_finishes_his_beginning(self):
        for packed in (0, 1):
            with self.subTest(packed=packed):
                visit = Visit()
                visit.query.update({'player.GetParentCell': HOUSE, 'GetStage rClinic': 98,
                                    'GetStageDone rClinic 0': 1, 'GetQuestRunning rClinic': 1})
                visit.saved.update({'_FCTripPhase': -8, '_FCDPacked': packed})
                visit.tick(menu=1)
                self.assertEqual(visit.saved['_FCTripPhase'], -8)  # A menu is never closed or covered.
                visit.tick(count=3)
                self.assertEqual(visit.saved['_FCTripPhase'], 0)
                self.assertEqual(visit.saved['_FCTripOrigin'], 1)
                self.assertEqual(visit.query['GetStage rClinic'], 110)
                self.assertEqual(visit.calls.count(('Kit', 1)), 1 - packed)
                self.assertEqual([e for e in visit.events if e in ('SetTagSkills 3 1', 'ShowTraitMenu')],
                                 ['SetTagSkills 3 1', 'ShowTraitMenu'])

    def test_a_stage_already_reached_is_never_set_back(self):
        visit = Visit()
        visit.query.update({'player.GetParentCell': HOUSE, 'GetStage rClinic': 115, 'GetStageDone rClinic 0': 1})
        visit.query['GetQuestRunning rClinic'] = 1
        visit.saved.update({'_FCTripPhase': -8, '_FCDPacked': 1, '_FCWestArrival': 5})
        visit.tick()
        self.assertEqual(visit.saved['_FCTripPhase'], 0)
        self.assertFalse([e for e in visit.events if e.startswith('SetStage')])

    def test_in_the_cab_with_a_packed_bag_goes_on_to_the_doctor(self):
        visit = Visit()
        visit.saved.update({'_FCTripPhase': -8, '_FCDPacked': 1, '_FCWestArrival': 5})
        visit.tick()
        self.assertEqual(visit.query['player.GetParentCell'], HOUSE)
        visit.tick()
        self.assertEqual(visit.saved['_FCTripPhase'], 0)


class Marks(unittest.TestCase):
    """The game keeps the unsaved marks (*FC...) when a save is loaded. The script after each load drops them."""
    KEPT = set(('*FCVaultReach *FCNoRadio *FCRoadCount *FCRoadPieces *FCHazard *FCCrossing *FCPlay *FCRoadTrial *FCClinicWatch '
                '*FCDeskFX *FCRoadLoop *FCScoreCue *FCScoreVoice *FCScoreFrames *FCWrenSay *FCWrenVoice').split())

    def test_every_mark_is_dropped_or_kept_on_purpose(self):
        dropped = re.findall(r'^\s+(?:player|rPerson)\.AuxVarErase "([^"]+)"', (ROOT / 'Fresh.txt').read_text('ascii'), re.M)
        self.assertEqual(len(dropped), len(set(dropped)))
        self.assertFalse(self.KEPT & set(dropped))
        used = set()
        for file in (*ROOT.glob('*.txt'), *(f for f in ROOT.parent.glob('*.py') if not f.name.startswith('test_'))):
            used |= set(re.findall(r'"(\*FC\w+)"', file.read_text('utf-8')))
        self.assertEqual(used - self.KEPT - set(dropped), set())

    def test_load_and_new_both_drop_them(self):
        self.assertIn('FCVault/Fresh.txt', (ROOT / 'ln_FCVault.txt').read_text('ascii'))
        enter = (ROOT / 'Enter.txt').read_text('ascii')
        self.assertLess(enter.index('Fresh.txt'), enter.index('"*FCVaultEntered" 1\n\t\tplayer.AuxiliaryVariableSetFloat "*FCVaultSeen" 0'))


class Conditions(unittest.TestCase):
    def test_bits_are_only_asked_with_eval(self):
        """The game's own `if` cannot read << or a single &. It says nothing and drops the rest of the script."""
        wrong = []
        for file in ROOT.glob('*.txt'):
            for number, line in enumerate(file.read_text('utf-8').splitlines(), 1):
                code = re.sub(r'"[^"]*"', '', line.partition(';')[0]).strip()
                if re.match(r'(if|elseif|while)\b(?! eval)', code) and re.search(r'<<|>>|(?<!&)&(?!&)|(?<!\|)\|(?!\|)', code):
                    wrong.append(f'{file.name}:{number}')
        self.assertEqual(wrong, [])


if __name__ == '__main__':
    unittest.main()
