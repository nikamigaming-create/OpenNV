"""Exercise both arrivals, callbacks and the real license scripts with synthetic state.

No game files or input devices. Cell transitions complete immediately here.
The engine still needs to verify control locks, the camera and package resumption.
"""
import ast
from copy import deepcopy
from pathlib import Path
import re
import unittest

from test_truck_inspection import number


BEGIN = Path(__file__).with_name('begin')
SCRIPTS = {}
ROAD, CLINIC, VAULT = 0xA00, 0x333, 0x800
CAB, BED, STAND, DOC = 0xA01, 0x103E6B, 0xA62, 0x104C0F
CELLS = {CAB: ROAD, BED: CLINIC, STAND: VAULT, DOC: CLINIC, 0x103E61: CLINIC, 0xB19: CLINIC}
BODY, LEVER, RESET = 0xA61, 0xA6C, 0xA77
EXITS = {0x1001, 0x1404, 0xD03}
RING = 0x07000800
STATS = 'Strength Perception Endurance Charisma Intelligence Agility Luck'.split()
SCORES = [6, 6, 6, 6, 6, 5, 5]


def load(path):
    return [s for line in path.read_text(encoding='ascii').splitlines()
            if (s := line.partition(';')[0].strip())]


class Arrival:
    def __init__(self, dest):
        self.cell = CLINIC if dest == 1 else ROAD
        self.data = {'_FCTripTo': dest, '_FCTripPhase': 8 if dest == 1 else 7,
                     '_FCReaderDone': 1, '_FCLIssued': 1, '_FCLName': 'sample',
                     '_FCLRace': 9, '_FCLPhotoData': ['one', 'two'], '_FCLScores': SCORES.copy()}
        if dest == 1:
            self.data.update(_FCClinicStep=3, _FCClinicMark=30)
        self.actor = dict(zip(STATS, SCORES))
        self.hand, self.bag = 1, 0
        self.begin, self.ring = 0, False
        self.blocked, self.held = set(), set()
        self.menu, self.talking = False, False
        self.calls, self.moves, self.packages, self.locks = [], [], [], []
        self.dialog, self.warnings, self.writes = [], [], []

    def tick(self):
        self.run('TripTick')
        if self.cell == VAULT:
            self.run('LicenseDesk')

    def choose(self, index):
        self.menu = False
        self.run('RevisePick', index)

    def use(self, part):
        self.run('LicenseMachine', part, 20)

    def reload(self):
        self.data = {k: v for k, v in self.data.items() if k.startswith('_')}
        self.menu = False

    def run(self, name, *args):
        self.calls.append((name, args))
        if name in ('TripSound', 'TripPages'):
            return 1
        if name not in SCRIPTS:
            SCRIPTS[name] = load(BEGIN / (name + '.txt'))
        lines = SCRIPTS[name]
        local = {'player': 20, 'MenuMode': int(self.menu)}
        result = 0

        def aux(match):
            field, index = match.groups()
            value = self.data.get(field, 0)
            if index is not None:
                i = int(index) if index.isdigit() else local[index]
                value = value[i] if isinstance(value, list) and i < len(value) else 0
            return str(value)

        def invoke(match):
            return str(self.run(local[match[1]], *(value(a) for a in match[2].split())))

        def value(expr):
            expr = expr.removeprefix('eval ')
            if expr.startswith('CompileScript '):
                return re.fullmatch(r'CompileScript "FCVault/(\w+)\.txt"', expr)[1]
            if expr.startswith('player.AuxVarGetStr '):
                return self.data[expr.split('"')[1]]
            if expr == 'player.GetName':
                return 'sample'
            expr = expr.replace('BuildRef (GetModIndex "OpenNV.esp") ', '')
            expr = expr.replace('GetModIndex "TaleOfTwoWastelands.esm"', '2')
            if name == 'LicenseGate':
                expr = expr.replace('GetQuestRunning rBegin', str(self.begin))
                expr = expr.replace('GetModIndex "FCVaultRing.esp"', '7' if self.ring else '255')
                if self.ring:
                    expr = expr.replace('GetFormFromMod "FCVaultRing.esp" "000800"', str(RING))
            if name == 'Choose' and local.get('rKit') == 0xA50:
                expr = expr.replace('player.GetItemCount rKit', str(self.hand))
            if name == 'LicenseHold':
                door = local['rDoor']
                expr = expr.replace('rDoor.GetInteractionDisabled', str(int(door in self.blocked)))
                expr = expr.replace('rDoor.AuxVarGetFlt "*FCLHeld"', str(int(door in self.held)))
            expr = re.sub(r'GetFormFromMod "(?:OpenNV\.esp|FalloutNV\.esm)" "(\w+)"',
                          lambda m: str(int(m[1], 16)), expr)
            expr = re.sub(r'player\.AuxVarGet(?:Ref|Flt) "([^"]+)"(?: (iIndex|\d+))?', aux, expr)
            expr = re.sub(r'player\.AuxVarSize "([^"]+)"',
                          lambda m: str(len(self.data[m[1]]) if isinstance(self.data.get(m[1]), list)
                                        else int(m[1] in self.data)), expr)
            expr = re.sub(r'player\.GetBaseAV (\w+)', lambda m: str(self.actor[m[1]]), expr)
            expr = re.sub(r'IsReference (\w+)', lambda m: str(int(local[m[1]] in CELLS)), expr)
            expr = re.sub(r'IsFormValid (\w+)', lambda m: str(int(bool(local[m[1]]))), expr)
            expr = re.sub(r'(r\w+)\.GetParentCell', lambda m: str(CELLS[local[m[1]]]), expr)
            part = local.get('rMachine', 0)
            base = 0xA63 if 0xA64 <= part <= 0xA6A else part - 1
            for cmd, n in {'player.GetParentCell': self.cell, 'player.GetRace': 9,
                           'player.GetItemCount rCard': self.hand, 'rBag.GetItemCount rCard': self.bag,
                           'GetStageDone rClinic 0': 1, 'GetStage rClinic': 10,
                           'player.IsTalking': 0, 'rDoc.IsTalking': int(self.talking),
                           'rMachine.GetBaseForm': base, 'MenuMode 1001': int(self.menu)}.items():
                expr = expr.replace(cmd, str(n))
            expr = re.sub(r'Call (\w+)((?: \w+)*)', invoke, expr)
            expr = re.sub(r'!(?!=)', ' not ', expr).replace('&&', ' and ').replace('||', ' or ')
            return number(ast.parse(expr.strip(), mode='eval').body, local)

        active, stack, pc = True, [], 0
        for _ in range(1500):
            op, _, arg = lines[pc].partition(' ')
            pc += 1
            if op in ('int', 'float', 'ref', 'string_var'):
                local[arg] = 0
            elif op == 'begin':
                keys = re.findall(r'\w+', arg.partition('{')[2])
                local.update(zip(keys, args, strict=True))
            elif op in ('if', 'while'):
                parent = active
                active = parent and bool(value(arg))
                stack.append((parent, active, pc - 1))
            elif op in ('elseif', 'else'):
                parent, taken, start = stack.pop()
                active = parent and not taken and (op == 'else' or bool(value(arg)))
                stack.append((parent, taken or active, start))
            elif op in ('endif', 'loop'):
                parent, _, start = stack.pop()
                if op == 'loop' and active:
                    pc = start
                active = parent
            elif not active:
                continue
            elif op == 'break':
                while not lines[stack[-1][2]].startswith('while '):
                    stack.pop()
                active = stack.pop()[0]
                pc = lines.index('loop', pc) + 1
            elif op in ('return', 'end'):
                return result
            elif op == 'let':
                var, assign, rhs = arg.split(' ', 2)
                n = value(rhs)
                if assign == '+=':
                    n += local[var]
                elif assign != ':=':
                    raise AssertionError(lines[pc-1])
                local[var] = int(n) if var.startswith('i') else n
            elif op == 'SetFunctionValue':
                result = value(arg)
            elif op == 'Call':
                value(lines[pc-1])
            elif op == 'rDoor.SetInteractionDisabled':
                (self.blocked.add if value(arg) else self.blocked.discard)(local['rDoor'])
            elif lines[pc-1] == 'rDoor.AuxVarSetFlt "*FCLHeld" 1':
                self.held.add(local['rDoor'])
            elif lines[pc-1] == 'rDoor.AuxVarErase "*FCLHeld"':
                self.held.discard(local['rDoor'])
            elif op == 'player.AuxVarErase':
                self.data.pop(arg.strip('"'), None)
            elif op == 'player.AuxVarSetFlt':
                key, rhs, index = re.fullmatch(r'"([^"]+)" (.+?)(?: (iIndex|iSlot|\d+))?', arg).groups()
                if index is None:
                    self.data[key] = value(rhs)
                else:
                    self.data.setdefault(key, [0]*7)[value(index)] = value(rhs)
            elif op == 'player.SetAV':
                stat, rhs = arg.split()
                self.actor[stat] = value(rhs)
                self.writes.append(stat)
            elif op == 'player.MoveTo':
                self.moves.append(local[arg])
                self.cell = CELLS[local[arg]]
            elif op in ('player.AddScriptPackage', 'player.RemoveScriptPackage'):
                self.packages.append(local.get(arg, 0))
            elif op in ('EnablePlayerControls', 'DisablePlayerControls'):
                self.locks.append(lines[pc-1])
            elif op == 'MessageBoxExAlt':
                self.dialog.append((local['rPick'], arg.count('|')))
                self.menu = True
            elif op == 'MessageEx':
                self.warnings.append(arg)
            elif op == 'MessageBoxEx':
                self.warnings.append(arg)
                self.menu = True
            elif op not in ('SetOnQuestStageEventHandler', 'player.SetAngle', 'rPiece.SetAngle', 'sv_Destruct'):
                raise AssertionError((name, lines[pc-1]))
        raise AssertionError('Unbounded loop or missing end in ' + name)


class Revision(unittest.TestCase):
    def test_dismissing_a_painted_reader_is_not_an_answer(self):
        for dest in (1, 2):
            for button in (-1, 255, 2, *([1] if dest == 2 else [])):
                with self.subTest(dest=dest, button=button):
                    a = Arrival(dest)
                    a.data.pop('_FCReaderDone')
                    if dest == 1:
                        a.data.update(_FCClinicStep=2, _FCClinicMark=10)
                    for pick in (button, 0):
                        a.tick()
                        self.assertEqual(a.data['*FCReader'], dest)
                        a.run('LicenseShow')
                        a.menu = False
                        a.data['*FCLPaint'] = 3
                        a.run('LicensePick', pick)
                        self.assertFalse(a.data.get('*FCLMode') or a.data.get('*FCReader'))
                        self.assertEqual(a.data.get('_FCReaderDone', 0), int(pick == 0))
                        self.assertEqual(a.data.get('_FCClinicAnswer', 0), int(pick == 0 and dest == 1))
                    self.unedited(a)

    def test_all_installed_exits_wait_for_one_collected_card(self):
        for ring in (False, True):
            doors = EXITS | ({RING} if ring else set())
            a = Arrival(1)
            a.cell, a.ring, a.begin = VAULT, ring, 1
            a.data = {'_FCLApplication': 1}
            a.blocked.add(0xD03)  # Another owner already controls this exit.
            for issued, tray, held in ((0, 0, 0), (1, 1, 0), (1, 2, 0), (1, 2, 1), (1, 0, 2), (1, 0, 0)):
                with self.subTest(ring=ring, issued=issued, tray=tray, held=held):
                    a.data.update(_FCLIssued=issued, _FCLTray=tray)
                    a.hand = held
                    self.assertEqual(a.run('LicenseGate'), 1)
                    self.assertEqual(a.blocked, doors)
            a.hand = 1
            self.assertEqual(a.run('LicenseGate'), 0)
            self.assertEqual(a.blocked, {0xD03})
            self.assertFalse(a.held)

    def test_signed_correction_keeps_the_exits_closed_until_return(self):
        for dest in (1, 2):
            a = self.station(dest)
            a.ring = True
            a.reload()
            self.assertEqual(a.run('LicenseGate'), 1)
            self.assertEqual(a.blocked, EXITS | {RING})
            a.tick()
            a.use(BODY)
            a.tick()
            a.choose(1)
            self.assertEqual(a.run('LicenseGate'), 1)
            self.returned(a, 2)
            a.cell = VAULT
            self.assertEqual(a.run('LicenseGate'), 0)
            self.assertFalse(a.blocked)

    def test_legacy_character_with_no_application_leaves_doors_alone(self):
        a = Arrival(1)
        a.cell, a.ring, a.hand = VAULT, True, 0
        a.data.clear()
        self.assertEqual(a.run('LicenseGate'), 0)
        self.assertFalse(a.blocked)

    def test_duffel_recall_never_authorizes_a_trip_before_pickup(self):
        for held, bag, tray in ((0, 1, 0), (0, 1, 1), (0, 1, 2), (1, 0, 2)):
            a = Arrival(1)
            a.cell, a.ring, a.hand, a.bag = VAULT, True, held, bag
            a.data.update(_FCTripOrigin=1, _FCTripPhase=0, _FCDPacked=1, _FCStopFound=1, _FCPlaces=1,
                          _FCLTray=tray, _FCLRecall=int(tray > 0))
            self.assertEqual(a.run('LicenseGate'), 1)
            self.assertEqual(a.blocked, EXITS | {RING})
            a.run('Choose', 0x9A0, 20)
            self.assertIn('No license', a.warnings[-1])
            self.assertFalse(a.moves or a.data.get('*FCRide') or a.data.get('_FCTripPhase'))
            self.assertNotIn('TripMap', [name for name, _ in a.calls])

    def test_callback_accepts_the_integer_supplied_by_message_box(self):
        lines = load(BEGIN / 'RevisePick.txt')
        self.assertEqual(lines[0], 'int iButton')
        self.assertIn('begin function {iButton}', lines)

    def unedited(self, a):
        self.assertEqual(list(a.actor.values()), SCORES)
        self.assertEqual(a.data['_FCLScores'], SCORES)
        self.assertEqual(a.writes, [])
        self.identity(a)

    def identity(self, a):
        self.assertEqual((a.data['_FCLName'], a.data['_FCLRace'], a.data['_FCLPhotoData']),
                         ('sample', 9, ['one', 'two']))
        self.assertEqual(a.data['_FCLIssued'], 1)
        for key in ('*FCLPhoto', '*FCLInspect', '*FCLNative', '*FCLSigning', '_FCLTray'):
            self.assertFalse(a.data.get(key), key)

    def station(self, dest):
        a = Arrival(dest)
        a.tick()
        self.assertEqual(a.dialog, [('RevisePick', 2)])
        a.choose(1)
        a.choose(0)  # A duplicate callback may not switch the decision to keep.
        a.tick()
        a.tick()
        self.assertEqual((a.cell, a.moves), (VAULT, [STAND]))
        self.assertEqual(a.data.get('*FCLReassign'), 1)
        self.assertEqual(a.data.get('*FCLMode'), 3)
        self.assertFalse(a.data.get('*FCLNext'))
        self.assertEqual(a.data['*FCLDraft'], SCORES)
        self.unedited(a)
        return a

    def proposal(self, dest):
        a = self.station(dest)
        for part in (RESET, *([0xA66] * 5), LEVER):
            a.use(part)
            a.tick()
            a.tick()
        self.assertEqual(a.data['*FCLDraft'], [5, 5, 10, 5, 5, 5, 5])
        self.assertNotIn('*FCRevisePage', a.data)
        a.tick()
        self.assertEqual(a.dialog[-1], ('RevisePick', 3))
        self.assertEqual(a.data['*FCRevisePage'], 2)
        self.unedited(a)
        return a

    def returned(self, a, result):
        dest = a.data['_FCTripTo']
        for _ in range(4):
            if a.data.get('_FCReviewedAt'):
                break
            a.tick()
        self.assertEqual((a.data.get('_FCReviewedAt'), a.data.get('_FCLResult')), (dest, result))
        self.assertEqual(a.cell, CLINIC if dest == 1 else ROAD)
        self.assertEqual(a.moves, [STAND, BED if dest == 1 else CAB])
        self.assertEqual(a.packages, [0, 0x1055C3] if dest == 1 else [])
        self.assertIn('EnablePlayerControls 0 0 0 1 1 1 0', a.locks)
        self.assertEqual(a.locks[-1], 'DisablePlayerControls 1 1 1 ' + ('1 0 0 1' if dest == 1 else '0 0 1 1'))
        for key in ('_FCRevision', '*FCRevisePage', '*FCLReassign', '*FCLConfirm', '*FCLMode',
                    '*FCLBefore', '*FCLDraft', '*FCLLive', '*FCLPoints', '*FCLTested',
                    '*FCLNext', '*FCLBusy', '*FCLKey', '*FCLHeld', '*FCLError'):
            self.assertFalse(a.data.get(key), key)

    def test_offer_only_at_the_two_signed_arrivals_after_reading(self):
        for dest in (1, 2):
            outside = [('_FCClinicStep', 2), ('_FCClinicMark', 10)] if dest == 1 else [('_FCEastRecord', 1)]
            for key, wrong in [('_FCTripPhase', 7 if dest == 1 else 8), ('_FCTripOrigin', dest),
                               ('_FCReviewedAt', dest), ('_FCReaderDone', 0), ('*FCLMode', 4),
                               ('*FCLNative', 2), ('*FCLInspect', 1), *outside]:
                with self.subTest(dest=dest, key=key):
                    a = Arrival(dest)
                    a.data[key] = wrong
                    a.run('Revise')
                    self.assertFalse(a.dialog or a.moves or a.writes)
            a = Arrival(dest)
            a.cell = VAULT
            a.run('Revise')
            self.assertFalse(a.dialog)
        a = Arrival(1)
        a.talking = True
        a.tick()
        self.assertFalse(a.dialog)
        a = Arrival(2)
        a.data['_FCReaderDone'] = 0
        a.tick()
        self.assertIn(('License', (4,)), a.calls)
        self.assertFalse(a.dialog)

    def test_stale_offer_cannot_grant_a_return_trip(self):
        for dest in (1, 2):
            for key, wrong in [('_FCReaderDone', 0), ('*FCLNative', 2), ('*FCLInspect', 1),
                               ('_FCLIssued', 0), ('_FCLTray', 1), ('*FCLMode', 4), ('cell', VAULT)]:
                with self.subTest(dest=dest, key=key):
                    a = Arrival(dest)
                    a.tick()
                    if key == 'cell':
                        a.cell = wrong
                    else:
                        a.data[key] = wrong
                    a.choose(1)
                    a.choose(0)
                    self.assertFalse(a.data.get('_FCRevision') or a.data.get('_FCReviewedAt'))
                    self.assertFalse(a.moves or a.writes)

    def test_keep_resumes_the_correct_arrival_without_a_move_or_actor_write(self):
        for dest in (1, 2):
            a = Arrival(dest)
            a.tick()
            a.tick()
            self.assertEqual(len(a.dialog), 1)
            a.choose(0)
            a.choose(1)
            a.tick()
            self.assertEqual(a.data['_FCReviewedAt'], dest)
            self.assertFalse(a.moves or a.locks or a.packages)
            if dest == 1:
                self.assertEqual(a.data['_FCClinicStep'], 4)
            else:
                self.assertIn(('TripPages', (7,)), a.calls)
            self.unedited(a)

    def test_reset_in_flight_cannot_open_cancel_or_identity_controls(self):
        a = self.station(1)
        for ref in (0xA75, 0xA73, 0xA52):
            a.use(ref)
            self.assertFalse(a.data.get('*FCLBusy'))
        a.use(RESET)
        for _ in range(2):
            a.use(BODY)
            self.assertFalse(a.data.get('*FCLConfirm'))
            a.tick()
        self.assertEqual(a.data['*FCLPoints'], 5)
        a.use(LEVER)
        a.tick()
        self.assertEqual(a.data['*FCLError'], 3)
        self.assertFalse(a.data.get('*FCLConfirm'))
        self.unedited(a)

    def test_reload_reopens_only_the_signed_build_and_cabinet_can_discard(self):
        for dest in (1, 2):
            a = self.proposal(dest)
            a.reload()
            a.choose(0)
            a.tick()
            self.assertEqual(a.data['*FCLDraft'], SCORES)
            self.assertEqual(a.data['*FCLReassign'], 1)
            self.assertNotIn('*FCLConfirm', a.data)
            for answer in (0, 1):
                a.use(BODY)
                a.tick()
                self.assertEqual(a.data['*FCRevisePage'], 3)
                a.choose(answer)
            self.returned(a, 2)
            self.unedited(a)

    def test_sign_or_discard_after_keeping_the_draft_open(self):
        for dest in (1, 2):
            for answer in (0, 2):
                a = self.proposal(dest)
                expected = deepcopy(a.data['*FCLDraft'])
                a.choose(1)
                a.choose(0)
                self.unedited(a)
                self.assertEqual(a.data['*FCLDraft'], expected)
                a.use(LEVER)
                for _ in range(3):
                    a.tick()
                a.choose(answer)
                a.choose(0)
                self.returned(a, 2 if answer else 3)
                self.identity(a)
                self.assertEqual((a.hand, a.bag), (1, 0))
                self.assertEqual(a.calls.count(('LicenseSign', ())), int(answer == 0))
                if answer:
                    self.unedited(a)
                else:
                    self.assertEqual(list(a.actor.values()), expected)
                    self.assertEqual(a.data['_FCLScores'], expected)

    def test_lost_or_duplicate_license_at_prompt_declines_without_a_loop(self):
        for dest in (1, 2):
            for hand, bag in ((0, 0), (1, 1), (2, 0)):
                for signing in (False, True):
                    with self.subTest(dest=dest, hand=hand, bag=bag, signing=signing):
                        a = self.proposal(dest) if signing else Arrival(dest)
                        if not signing:
                            a.tick()
                        a.hand, a.bag = hand, bag
                        count = len(a.dialog)
                        a.choose(0 if signing else 1)
                        if signing:
                            self.returned(a, 2)
                        else:
                            a.tick()
                            self.assertEqual(a.data.get('_FCReviewedAt'), dest)
                            self.assertFalse(a.moves)
                        self.assertEqual(len(a.dialog), count)
                        self.assertIn('license', a.warnings[-1].lower())
                        self.assertEqual((a.hand, a.bag), (hand, bag))
                        self.unedited(a)

    def test_stale_or_mistaken_click_has_no_authority(self):
        for key, wrong in [('_FCClinicMark', 0), ('_FCTripPhase', 7), ('_FCReaderDone', 0),
                           ('*FCLConfirm', 2), ('*FCLHeld', 9), ('*FCLReassign', 0),
                           ('*FCLMode', 4), ('_FCReviewedAt', 1), ('_FCTripOrigin', 1),
                           ('_FCLIssued', 0), ('_FCLTray', 2), ('_FCLPhotoData', [])]:
            with self.subTest(key=key):
                a = self.proposal(1)
                a.data[key] = wrong
                before = deepcopy(a.data)
                a.choose(0)
                self.assertNotIn(('LicenseSign', ()), a.calls)
                self.assertFalse(a.writes)
                for field in ('_FCLName', '_FCLRace', '_FCLPhotoData', '_FCLScores', '_FCLIssued'):
                    self.assertEqual(a.data[field], before[field])
        for button in (-1, .5, 3, 255):
            a = self.proposal(2)
            a.choose(button)
            a.choose(0)
            self.unedited(a)
        a = self.proposal(2)
        a.cell = ROAD
        a.choose(0)
        self.unedited(a)

    def test_changed_signed_record_or_actor_cannot_be_overwritten(self):
        for changed in ('name', 'scores', 'actor'):
            a = self.proposal(2)
            if changed == 'name':
                a.data['_FCLName'] = 'changed'
            elif changed == 'scores':
                a.data['_FCLScores'][0] = 4
            else:
                a.actor['Luck'] = 7
            before = deepcopy((a.actor, a.data['_FCLName'], a.data['_FCLScores']))
            a.choose(0)
            self.assertFalse(a.writes)
            self.assertEqual((a.actor, a.data['_FCLName'], a.data['_FCLScores']), before)
            self.assertIn('record', a.warnings[-1].lower())
            if changed == 'actor':
                a.use(BODY)
                a.tick()
                a.choose(1)
            self.returned(a, 2)

    def test_ledger_rechecked_after_lever_and_before_signing(self):
        for key in ('*FCLDraft', '*FCLPoints'):
            a = self.proposal(1)
            if key == '*FCLDraft':
                a.data[key][0] -= 1
            else:
                a.data[key] = 1
            a.choose(0)
            self.unedited(a)
            self.assertEqual(a.data['_FCRevision'], 2)
            self.assertNotIn('*FCLConfirm', a.data)
            a.use(BODY)
            a.tick()
            a.choose(1)
            self.returned(a, 2)


if __name__ == '__main__':
    unittest.main()
