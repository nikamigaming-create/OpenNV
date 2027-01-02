"""Synthetic event tests for ArrivalWest. No game, native script or profile is loaded."""
from pathlib import Path
import re
import unittest


SOURCE = Path(__file__).with_name('begin') / 'ArrivalWest.txt'
LINES = [s.partition(';')[0].strip() for s in SOURCE.read_text('ascii').splitlines()]
ACTIONS = ('SetTagSkills 3 1', 'ShowTraitMenu', 'Call rKit 1', 'StartQuest rClinic',
           'SetStage rClinic 110', 'ToggleFirstPerson 1', 'player.MoveTo rDoor -452 16 4')
RISE = ('player.AddScriptPackage rRise', 'ApplyImageSpaceModifier rStrain', 'SetStage rClinic 105')
RELEASE = ('player.RemoveScriptPackage', 'AutoDisplayObjectives 1')
ON_HIS_FEET = ('rTester.Disable',)
STATS = 'Strength Perception Endurance Charisma Intelligence Agility Luck'.split()
SCORES = (10, 8, 7, 6, 4, 3, 2)


def number(expr, variables, queries, saved):
    """Substitute synthetic native reads, then whitelist the remaining integer operators."""
    expr = expr.removeprefix('eval ')
    for query in sorted(queries, key=len, reverse=True):
        expr = expr.replace(query, str(queries[query]))
    expr = re.sub(r'player\.AuxVarGetFlt "([^"]+)"', lambda m: str(saved.get(m[1], 0)), expr)
    expr = re.sub(r'\b(?:IsReference|IsFormValid) (r\w+)', lambda m: str(int(bool(variables[m[1]]))), expr)
    expr = re.sub(r'\b[firs]\w+', lambda m: str(variables[m[0]]), expr)
    if not re.fullmatch(r'[0-9. ()!=<>+*&|-]+', expr):
        raise AssertionError(expr)
    expr = re.sub(r'!(?!=)', ' not ', expr).replace('&&', ' and ').replace('||', ' or ')
    result = eval(expr, {'__builtins__': {}})
    return result if isinstance(result, float) else int(result)


class Trip:
    """Walk the actual UDF branches with synthetic return values for native queries."""
    def __init__(self):
        self.actions = []
        self.saved = {'_FCTripTo': 1, '_FCLIssued': 1, '*FCKit': 1}
        self.query = {
            'GetSecondsPassed': 1 / 60,
            'player.GetParentCell': 1, 'rDoor.GetParentCell': 2,
            'rFloor.GetParentCell': 2, 'rBag.GetParentCell': 3,
            'player.GetItemCount rCard': 1, 'player.GetRace': 20,
            'player.AuxVarGetRef "_FCLRace"': 20, 'player.AuxVarSize "_FCLScores"': 7,
            'player.AuxVarGetStr "_FCLName"': 21, 'player.GetName': 21,
            'GetStage rIntro': 0, 'GetQuestRunning rIntro': 0, 'GetStageDone rIntro 0': 0,
            'GetStage rClinic': 0, 'GetQuestRunning rClinic': 0, 'GetStageDone rClinic 0': 0,
            'GetQuestCompleted rClinic': 0, 'GetQuestRunning rBegin': 1,
            'GetObjectiveDisplayed rClinic 50': 0, 'GetPlayerControlsDisabled 1 0 0 0 0 0 0': 0,
            'GetPlayerControlsDisabled 0 0 0 1 0 0 0': 0,
            'GetVariable "bBeganTest" rClinic': 0,
        }
        for i, name in enumerate(STATS):
            self.query['player.GetBaseAV ' + name] = SCORES[i]
            self.query[f'player.AuxVarGetFlt "_FCLScores" {i}'] = SCORES[i]
        self.kit_ok = True
        self.missing = set()

    def call(self, action=1, menu=0):
        variables = {'iAction': action}
        queries = dict(self.query)
        queries.update({'MenuMode': int(bool(menu)), 'MenuMode 1048': int(menu == 1048),
                        'MenuMode 1084': int(menu == 1084)})

        def read(expr):
            return number(expr, variables, queries, self.saved)

        active, taken = [True], []
        for line in LINES:
            op, _, rest = line.partition(' ')
            if not op or op in ('int', 'float', 'ref', 'string_var', 'begin', 'sv_Destruct'):
                continue
            if op == 'if':
                active.append(active[-1] and read(rest))
                taken.append(active[-1])
            elif op in ('elseif', 'else'):
                active[-1] = active[-2] and not taken[-1] and (op == 'else' or read(rest))
                taken[-1] |= active[-1]
            elif op == 'endif':
                taken.pop()
                active.pop()
            elif not active[-1]:
                continue
            elif op in ('return', 'end'):
                return result
            elif op == 'let':
                var, expr = rest.split(' := ')
                if expr.startswith(('GetFormFromMod ', 'CompileScript ')):
                    variables[var] = 0 if var in self.missing else (1 if var == 'rRoad' else 10)
                else:
                    variables[var] = read(expr)
            elif op == 'SetFunctionValue':
                result = read(rest)
            elif op == 'player.AuxVarSetFlt':
                name, expr = rest.split(' ', 1)
                self.saved[name.strip('"')] = read(expr)
            elif op == 'player.AuxVarErase':
                self.saved.pop(rest.strip('"'), None)
            elif line in ACTIONS + RISE + RELEASE + ON_HIS_FEET:
                self.actions.append(line)
                if op == 'Call' and self.kit_ok:
                    self.saved.update({'*FCKitPlace': 1, '*FCKit': 2, '_FCDPacked': 1})
                    self.query['rBag.GetParentCell'] = 2
                if op == 'SetStage':
                    stage = int(rest.split()[1])
                    self.query['GetStage rClinic'] = stage
                    queries['GetStage rClinic'] = stage
                    self.query['GetObjectiveDisplayed rClinic 50'] = int(stage == 110)
            else:
                raise AssertionError(line)

    def choose(self):
        self.query['GetQuestRunning rBegin'] = 0
        return [self.call(menu=menu) for menu in (0, 1048, 0, 1084, 0)]

    @classmethod
    def bedside(cls):
        trip = cls()
        trip.saved.update(_FCTripPhase=8, _FCClinicStep=9, _FCClinicMark=98, _FCClinicWord=1)
        trip.query.update({'player.GetParentCell': 2, 'GetQuestRunning rBegin': 0,
                           'GetStage rClinic': 98, 'GetStageDone rClinic 0': 1,
                           'GetQuestRunning rClinic': 1, 'GetVariable "bBeganTest" rClinic': 1})
        return trip


class Arrival(unittest.TestCase):
    def test_preflight_is_read_only(self):
        trip = Trip()
        before = dict(trip.saved)
        self.assertEqual(trip.call(0, 1001), 0)
        self.assertEqual(trip.call(0), 1)
        self.assertEqual(trip.call(1), -1)  # FCBegin still owns the road.
        self.assertEqual(trip.saved, before)
        self.assertFalse(trip.actions)

    def test_wrong_trip_existing_opening_or_changed_driver(self):
        for name, value in {'_FCTripTo': 2, '_FCTripOrigin': 1, '*FCKitPlace': 2,
                            '_FCLIssued': 0, '_FCLTray': 1, '_FCDPacked': 1, '*FCKit': 2}.items():
            trip = Trip()
            trip.saved[name] = value
            self.assertEqual(trip.call(0), -1, name)
            self.assertFalse(trip.actions)
        invalid = {'player.GetParentCell': 3, 'GetStage rIntro': 20, 'GetQuestRunning rIntro': 1,
                   'GetStageDone rClinic 0': 1, 'GetStage rClinic': 10, 'GetQuestCompleted rClinic': 1,
                   'player.GetName': 23, 'player.GetRace': 24, 'player.GetItemCount rCard': 0,
                   'rFloor.GetParentCell': 4}
        invalid.update({'player.GetBaseAV ' + name: 1 for name in STATS})
        for key, value in invalid.items():
            trip = Trip()
            trip.query[key] = value
            self.assertEqual(trip.call(0), -1, key)
            self.assertFalse(trip.actions)

    def test_player_opens_and_closes_each_menu(self):
        trip = Trip()
        trip.query['GetQuestRunning rBegin'] = 0
        for menu in (0, 0, 1084, 1013, 0, 1048, 1048, 1013):
            self.assertEqual(trip.call(menu=menu), 0)
        self.assertEqual(trip.actions, ['SetTagSkills 3 1'])
        for menu in (0, 0, 1048, 0, 1084, 1084):
            self.assertEqual(trip.call(menu=menu), 0)
        self.assertEqual(trip.actions, ['SetTagSkills 3 1', 'ShowTraitMenu'])
        self.assertEqual(trip.call(), 0)
        self.assertEqual(trip.call(), 0)  # Transfer is still in flight.
        self.assertEqual(trip.saved['_FCWestArrival'], 6)
        trip.query['player.GetParentCell'] = 2
        self.assertEqual(trip.call(), 1)
        self.assertEqual(trip.call(), 1)
        self.assertEqual(trip.actions, list(ACTIONS + ON_HIS_FEET))
        self.assertEqual(trip.saved['_FCWestArrival'], 7)

    def test_doc_must_finish_before_skills_in_house(self):
        trip = Trip()
        trip.query['player.GetParentCell'] = 2
        trip.query['GetQuestRunning rBegin'] = 0
        for step in (0, 1, 3, 8):
            trip.saved['_FCClinicStep'] = step
            self.assertEqual(trip.call(), -1)
            self.assertEqual(trip.actions, [])
        trip.saved['_FCClinicStep'] = 9
        self.assertEqual(trip.call(0), -1)
        self.assertEqual(trip.choose(), [0] * 5)
        self.assertEqual(trip.call(), 1)
        self.assertEqual(trip.actions, [op for op in ACTIONS if not op.startswith('player.MoveTo')] + list(ON_HIS_FEET))

    def test_missing_menu_does_not_advance(self):
        trip = Trip()
        trip.query['GetQuestRunning rBegin'] = 0
        for _ in range(121):
            self.assertEqual(trip.call(), 0)
        self.assertEqual(trip.call(), -1)
        self.assertEqual(trip.actions, ['SetTagSkills 3 1'])

    def test_road_load_without_temporary_flags(self):
        trip = Trip()
        trip.saved.pop('*FCKit')
        self.assertEqual(trip.call(0), 1)
        self.assertEqual(trip.choose(), [0] * 5)
        trip.saved = {k: v for k, v in trip.saved.items() if not k.startswith('*')}
        trip.query['player.GetParentCell'] = 0
        self.assertEqual(trip.call(), 0)
        trip.query['player.GetParentCell'] = 2
        self.assertEqual(trip.call(), 1)
        self.assertEqual(trip.actions.count('Call rKit 1'), 1)

    def test_partial_kit_cannot_repeat(self):
        trip = Trip()
        trip.kit_ok = False
        self.assertEqual(trip.choose(), [0, 0, 0, 0, -1])
        self.assertEqual(trip.call(), -1)
        self.assertEqual(trip.actions, list(ACTIONS[:3]))

    def test_native_controls_and_player_trigger(self):
        trip = Trip()
        trip.query['GetQuestRunning rClinic'] = 1
        self.assertEqual(trip.choose(), [0] * 5)
        self.assertNotIn('StartQuest rClinic', trip.actions)
        trip.query['player.GetParentCell'] = 2
        for query in ('GetPlayerControlsDisabled 1 0 0 0 0 0 0', 'GetPlayerControlsDisabled 0 0 0 1 0 0 0'):
            trip.query[query] = 1
            self.assertEqual(trip.call(), -1)
            trip.query[query] = 0
        trip.query['GetStage rClinic'] = 115
        self.assertEqual(trip.call(), 1)
        self.assertEqual(trip.actions[-2:], ['player.MoveTo rDoor -452 16 4', *ON_HIS_FEET])
        self.assertEqual([s for s in LINES if s.startswith('SetStage ')], ['SetStage rClinic 105', 'SetStage rClinic 110'])
        self.assertFalse(any(s.startswith('player.SetAngle ') for s in LINES))

    def test_signed_98_bedside_requires_both_the_word_and_native_examination(self):
        wrong = {'GetStage rClinic': 95, 'GetQuestRunning rClinic': 0, 'GetQuestCompleted rClinic': 1,
                 'GetVariable "bBeganTest" rClinic': 0, 'player.GetParentCell': 1,
                 'player.GetItemCount rCard': 2, 'player.GetRace': 22, 'player.GetName': 23,
                 'player.AuxVarSize "_FCLScores"': 6}
        wrong.update({'player.GetBaseAV ' + name: 1 for name in STATS})
        for key, value in wrong.items():
            trip = Trip.bedside()
            trip.query[key] = value
            self.assertEqual(trip.call(), -1, key)
            self.assertFalse(trip.actions)
        for key in ('_FCLIssued', '_FCClinicWord', '_FCClinicMark', '_FCClinicStep'):
            trip = Trip.bedside()
            trip.saved.pop(key)
            self.assertEqual(trip.call(), -1, key)
            self.assertFalse(trip.actions)
        trip = Trip.bedside()
        self.assertEqual(trip.call(0), -1)
        self.assertFalse(trip.actions)

    def test_bedside_waits_for_both_real_selectors_and_voice_before_rise(self):
        trip = Trip.bedside()
        for menu in (0, 1084, 1013, 0, 1048, 1048, 1013):
            self.assertEqual(trip.call(menu=menu), 0)
        self.assertEqual(trip.actions, list(ACTIONS[:1]))
        for menu in (0, 0, 1048, 0, 1084, 1084):
            self.assertEqual(trip.call(menu=menu), 0)
        for key in ('*FCWrenSay', '*FCWrenVoice'):
            trip.saved[key] = 1
            self.assertEqual(trip.call(), 0)
            del trip.saved[key]
        self.assertEqual(trip.actions, list(ACTIONS[:2]))
        self.assertEqual(trip.call(), 0)
        self.assertEqual(trip.actions, list(ACTIONS[:3] + RISE))
        self.assertEqual(trip.saved['_FCWestArrival'], 5)
        self.assertEqual(trip.query['GetStage rClinic'], 105)
        for _ in range(24):
            self.assertEqual(trip.call(), 0)
        self.assertEqual(trip.actions, list(ACTIONS[:3] + RISE))
        trip.query['GetStage rClinic'] = 110
        self.assertEqual(trip.call(), 0)
        self.assertEqual(trip.saved['_FCWestArrival'], 6)
        self.assertEqual(trip.call(), -1)  # Missing objective, even after a successful rise.
        trip.query['GetObjectiveDisplayed rClinic 50'] = 1
        for query in ('GetPlayerControlsDisabled 1 0 0 0 0 0 0', 'GetPlayerControlsDisabled 0 0 0 1 0 0 0'):
            trip.query[query] = 1
            self.assertEqual(trip.call(), -1)
            trip.query[query] = 0
        self.assertEqual(trip.call(), 1)
        self.assertEqual(trip.call(), 1)
        self.assertEqual(trip.actions, list(ACTIONS[:3] + RISE + RELEASE + ON_HIS_FEET))

    def test_bedside_load_waits_for_standing_then_accepts_the_native_trigger(self):
        trip = Trip.bedside()
        self.assertEqual(trip.choose(), [0] * 5)
        trip.saved = {k: v for k, v in trip.saved.items() if not k.startswith('*')}
        trip.query['GetStage rClinic'] = 115
        for _ in range(18):
            self.assertEqual(trip.call(), 0)
        self.assertEqual(trip.saved['_FCWestArrival'], 5)
        self.assertEqual(trip.call(), 0)
        self.assertEqual(trip.call(), 1)
        self.assertEqual(trip.actions, list(ACTIONS[:3] + RISE + RELEASE + ON_HIS_FEET))
        self.assertEqual(trip.query['GetStage rClinic'], 115)

    def test_pending_five_is_exclusive_to_a_verified_bedside_rise(self):
        for key, value in [('_FCDPacked', 0), ('_FCDPacked', 2), ('_FCClinicMark', 30),
                           ('_FCClinicStep', 8), ('_FCLIssued', 0), ('*FCWestWait', 240)]:
            with self.subTest(key=key, value=value):
                trip = Trip.bedside()
                trip.choose()
                trip.saved[key] = value
                self.assertEqual(trip.call(), -1)
                self.assertEqual(trip.actions, list(ACTIONS[:3] + RISE))
        for key, value in [('player.GetParentCell', 1), ('player.GetItemCount rCard', 0),
                           ('GetStage rClinic', 98), ('GetStage rClinic', 200)]:
            with self.subTest(key=key, value=value):
                trip = Trip.bedside()
                trip.choose()
                trip.query[key] = value
                self.assertEqual(trip.call(), -1)
                self.assertEqual(trip.actions, list(ACTIONS[:3] + RISE))

    def test_failed_bedside_kit_or_missing_stand_package_never_retries(self):
        for missing in ('kit', 'rRise', 'rStrain'):
            trip = Trip.bedside()
            trip.kit_ok = missing != 'kit'
            trip.missing.add(missing)
            self.assertEqual(trip.choose(), [0, 0, 0, 0, -1])
            self.assertEqual(trip.call(), -1)
            self.assertEqual(trip.actions, list(ACTIONS[:3]))


if __name__ == '__main__':
    unittest.main()
