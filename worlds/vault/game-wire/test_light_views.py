import json
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock, call, patch

import light_views

PLAN = Path(__file__).parents[1] / 'flat-dxvk/light_views.json'
ROW = dict(name='street', go='coc Street', yaw=0, film=dict(seconds=3, swing=5, nod=0), cast=[
    {'who': '00ab', 'from': [-20, 10], 'to': [80, 10]},
    {'who': 'cd', 'from': [30, 40], 'to': [-70, 40]},
])


def markers(i, x, y, end):
    return call.checked('let rBase := GetFormFromMod "FalloutNV.esm" "34"',
                        'let rOne := player.PlaceAtMe rBase 1 0 0', f'rOne.SetPos X {x}.0', f'rOne.SetPos Y {y}.0',
                        'rOne.SetPos Z 60.0', f'player.AuxVarSetRef "*FCCast" rOne {i}',
                        'let rOne := player.PlaceAtMe rBase 1 0 0', f'rOne.SetPos X {end}.0', f'rOne.SetPos Y {y}.0',
                        'rOne.SetPos Z 60.0', f'player.AuxVarSetRef "*FCCast" rOne {i + 1}', refs='ref rBase\nref rOne\n')


def person(i, who, angle):
    return call.checked(f'let rGoal := player.AuxVarGetRef "*FCCast" {i + 1}', f'let rFrom := player.AuxVarGetRef "*FCCast" {i}',
                        f'let rBase := GetFormFromMod "FalloutNV.esm" "{who}"', 'let rWho := rFrom.PlaceAtMe rBase 1 0 0',
                        f'rWho.SetAngle Z {angle}.0', 'rWho.SetGhost 1', 'rWho.SetRestrained 1', 'rWho.SetLinkedReference rGoal',
                        f'player.AuxVarSetRef "*FCCast" rWho {i}', refs='ref rBase\nref rGoal\nref rFrom\nref rWho\n')


CAMERA = [call.script(f'player.GetPos {axis}') for axis in 'XYZ']
LEAVE = [call.checked(f'let rOne := player.AuxVarGetRef "*FCCast" {i}', 'if rOne', 'rOne.Disable', 'endif',
                      refs='ref rOne\n') for i in (0, 2)]


class LightViews(unittest.TestCase):
    def record(self, trial):
        log = Mock()
        log.script.return_value = '0'
        self.enterContext(patch.object(light_views, 'CAST_TRIAL', trial))
        self.enterContext(patch.object(light_views.stream_wire, 'checked', log.checked))
        self.enterContext(patch.object(light_views.wire, 'script', log.script))
        self.enterContext(patch.object(light_views.time, 'sleep', log.sleep))
        self.enterContext(patch.object(light_views, 'filmed', side_effect=self.film))
        return log

    def film(self, row, *args):
        light_views.action(row)
        return dict(worst=1)

    def test_cast_scripts(self):
        log = self.record('')
        light_views.taken(ROW, light_views.OFF, None, 1, 0)
        self.assertEqual(log.mock_calls, [
            *CAMERA, markers(0, -20, 10, 80), call.sleep(.1), person(0, 'AB', 90),
            *(call.script(f'(player.AuxVarGetRef "*FCCast" 0).GetPos {axis}') for axis in 'XYZ'),
            markers(2, 30, 40, -70), call.sleep(.1), person(2, 'CD', 270),
            *(call.script(f'(player.AuxVarGetRef "*FCCast" 2).GetPos {axis}') for axis in 'XYZ'),
            call.sleep(1), call.checked('set TimeScale to 30.0'),
            call.checked('let rPack := GetFormFromMod "FalloutNV.esm" "17BA1E"',
                         'let rWho := player.AuxVarGetRef "*FCCast" 0', 'rWho.SetRestrained 0', 'rWho.AddScriptPackage rPack', 'rWho.EvaluatePackage',
                         'let rWho := player.AuxVarGetRef "*FCCast" 2', 'rWho.SetRestrained 0', 'rWho.AddScriptPackage rPack', 'rWho.EvaluatePackage',
                         refs='ref rWho\nref rPack\n'),
            call.checked('set TimeScale to 30'),
            call.script('(player.AuxVarGetRef "*FCCast" 0).GetDistance (player.AuxVarGetRef "*FCCast" 1)'),
            call.script('(player.AuxVarGetRef "*FCCast" 2).GetDistance (player.AuxVarGetRef "*FCCast" 3)'),
            *LEAVE])

    def test_markers_only(self):
        log = self.record('markers')
        light_views.taken(ROW, light_views.OFF, None, 1, 0)
        self.assertEqual(log.mock_calls, [
            *CAMERA, markers(0, -20, 10, 80), call.sleep(.1), markers(2, 30, 40, -70), call.sleep(.1),
            call.sleep(1), call.checked('set TimeScale to 30.0'), call.checked('set TimeScale to 30')])

    def test_still_sets_people_free_without_a_package(self):
        log = self.record('still')
        light_views.enter(ROW)
        light_views.walk(ROW)
        self.assertEqual(log.checked.mock_calls, [
            markers(0, -20, 10, 80), person(0, 'AB', 90), markers(2, 30, 40, -70), person(2, 'CD', 270),
            call('let rWho := player.AuxVarGetRef "*FCCast" 0', 'rWho.SetRestrained 0',
                 'let rWho := player.AuxVarGetRef "*FCCast" 2', 'rWho.SetRestrained 0', refs='ref rWho\n')])

    def test_away_waits_before_the_next_place(self):
        log = self.record('away')
        trial = Mock(RENDERER=False)
        rows = [ROW, dict(ROW, name='room', go='coc Room')]
        with (
            patch.dict(os.environ, FC_LIGHT_PLAN=str(PLAN), FC_LIGHT_VIEWS=str(PLAN.parent), FC_LIGHT_MODES='-1'),
            patch.object(light_views, 'views', return_value=rows),
            patch.object(light_views.room, 'quiet'),
            patch.object(light_views.stream_wire, 'position'),
            patch.object(light_views.wire, 'order', log.order),
            patch.object(light_views.wire, 'wait', return_value=True),
            patch.object(light_views.wire, 'state', side_effect=[dict(cell=i) for i in range(7)]),
        ):
            light_views.run(1, trial)
        log.assert_has_calls([*LEAVE, call.sleep(1.5), call.order('console', 'coc Room', 60)])
        self.assertEqual(log.mock_calls.count(LEAVE[0]), 1)
        self.assertEqual(trial.say.call_args_list.count(call('FC_CAST_TRIAL', "'away'")), 1)

    def test_unknown_cast_trial(self):
        with patch.dict(os.environ, FC_CAST_TRIAL='other'), self.assertRaisesRegex(ValueError, 'FC_CAST_TRIAL'):
            runpy.run_path(light_views.__file__)

    def test_our_plan_covers_the_day_and_the_rooms(self):
        rows = light_views.views(PLAN.read_text(encoding='utf-8'))
        self.assertEqual(sorted(row['hour'] for row in rows if 'hour' in row), [9, 13, 18.5, 23])
        self.assertGreaterEqual(len({row['go'] for row in rows if 'hour' not in row}), 5)

    def test_the_cost_comes_from_the_lines_of_this_view(self):
        line = 'info:  d3d9.rays gpu_ms {} 0.1 {} 0.2 {} mesh 0.4 queries 0.9 agreed 90/100 meshes 5 triangles 9 crooked 0'
        text = '\n'.join([line.format(30, 1, 1.3), 'info:  something else', line.format(60, 2, 2.3), line.format(90, 3, 3.3)])
        self.assertEqual(light_views.card(text), dict(samples=3, card_ms=2.3, card_worst_ms=3.3, mesh_ms=.4, queries_ms=.9, found='90/100'))
        self.assertEqual(light_views.card('nothing'), {})

    def test_a_bad_plan_is_refused(self):
        good = {'name': 'saloon', 'go': 'coc GSProspectorSaloonInterior', 'yaw': 0}
        self.assertEqual(light_views.views(json.dumps([good])), [good])
        film = dict(seconds=10, swing=0, nod=0)
        ride = {**good, 'film': {**film, 'ride': 1100}}
        self.assertEqual(light_views.views(json.dumps([ride])), [ride])
        for bad in ([], [good, good], [{**good, 'film': {**film, 'ride': -1}}], [{**good, 'film': {**film, 'ride': 9000}}], [{**good, 'name': '../saloon'}], [{**good, 'go': 'quit'}],
                    [{**good, 'colour': 3}], [{**good, 'cast': [dict(who='103DFD', **{'from': [0, 1], 'to': [1, 1]})]}], [{**good, 'door': ['FalloutNV.esm', '146BB8']}], [{'name': 'a', 'go': 'coc A'}], [good] * 25):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                light_views.views(json.dumps(bad))


if __name__ == '__main__':
    unittest.main()
