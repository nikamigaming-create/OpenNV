"""Synthetic observations only. No native quest, headset or desktop input."""
from dataclasses import replace
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import follow_actor
import nursery_walk as nw


STATE = '10|1|0|0|0|0.6|1|0|8|2|3|1'
GOAL = '03123456,1,1,0,270,0,2,1'
POLL = STATE + '|-,72:1|' + GOAL
ACTOR = '10|1|0|0|1|0|0|42|9|270|0|1'
JOURNAL = '10|1|4|0|1'
CELL = 'form 03765432 kind 57'


class Inspection(unittest.TestCase):
    def test_exact_displayed_index_with_private_instruction_and_separate_notice(self):
        query = Mock(side_effect=[POLL, 'Synthetic objective', 'Unrelated notice', ACTOR, JOURNAL])
        with patch.object(nw, '_reader', return_value=(CELL, query)):
            report = nw.probe()
        self.assertEqual(report.native.stage, 10)
        self.assertEqual(report.native.objectives, ((72, 1),))
        self.assertEqual(report.native.target.reference, '03123456')
        self.assertEqual(report.actor.talking, 1)
        self.assertEqual(report.journal.total_objectives, 4)
        self.assertTrue(report.journal.tracked)
        self.assertEqual(report.instructions, {72: 'Synthetic objective'})
        self.assertEqual(report.hud, 'Unrelated notice')
        self.assertNotIn('Synthetic objective', repr(report))
        self.assertNotIn('Unrelated notice', repr(report))
        self.assertFalse(report.issues)
        lines = [call.args[0] for call in query.call_args_list]
        self.assertIn('GetQuestObjectives CG01 0', lines[0])
        self.assertIn('GetObjectiveTargets CG01 iIndex', lines[0])
        for check in ('GetStage CG01 == 10', 'GetObjectiveDisplayed CG01 72',
                      'GetObjectiveCompleted CG01 72 == 0', 'GetObjectiveText CG01 72'):
            self.assertIn(check, lines[1])
        for line in lines:
            self.assertNotRegex(line.lower(), r'\b(setstage|activate|moveto|setpos|setangle|sayto|startquest|auxvarsetflt)\b')

    def test_partial_observations_are_labelled_and_never_guess_a_goal(self):
        query = Mock(side_effect=['does not compile', STATE + '|-|-', 'did not run',
                                  'nothing', JOURNAL.replace('10|', '12|')])
        with patch.object(nw, '_reader', return_value=(CELL, query)):
            report = nw.probe()
        self.assertFalse(report.native.objectives)
        self.assertFalse(report.instructions)
        self.assertEqual(report.hud, '')
        self.assertIsNone(report.actor)
        self.assertEqual(len(report.issues), 3)
        self.assertEqual(report.journal.stage, 12)

    def test_multiple_active_objectives_are_all_visible_but_no_single_target(self):
        query = Mock(side_effect=[STATE + '|-,61:0,62:2|-', 'Synthetic A', 'Synthetic B',
                                  'nothing', ACTOR, JOURNAL])
        with patch.object(nw, '_reader', return_value=(CELL, query)):
            report = nw.probe()
        self.assertEqual(report.instructions, {61: 'Synthetic A', 62: 'Synthetic B'})
        self.assertEqual(report.native.objectives, ((61, 0), (62, 2)))
        self.assertIsNone(report.native.target)

    def test_malformed_or_conflicting_telemetry_is_not_a_target(self):
        for bad in ('no answer', POLL.replace('270', 'nan'), POLL.replace('270', '-9'),
                    POLL.replace('72:1', '72:2'), POLL.replace('72:1', '72:1,72:1'),
                    POLL.replace('0.6', 'inf'), POLL.replace('03123456', '00000000')):
            with self.assertRaises(ValueError):
                nw._native(bad)


class Trial:
    def __init__(self, view=None):
        self.view = view or nw._native(POLL)
        self.time = 0
        self.moves = []

    def observe(self):
        self.time += .25
        return self.view

    def pulse(self, left, right, duration):
        self.moves.append((left, right, duration))
        self.time += duration

    def follow(self, seconds=15):
        return nw._follow(self, seconds, clock=lambda: self.time)


class Approach(unittest.TestCase):
    def test_lock_menu_stage_admission_and_missing_target_prevent_all_input(self):
        base = nw._native(POLL)
        for change in (dict(stage=5), dict(stage=12), dict(menu=1060), dict(move_locked=1),
                       dict(look_locked=1), dict(phase=-8), dict(destination=1), dict(step=4),
                       dict(admission=2), dict(running=0), dict(target=None)):
            trial = Trial(replace(base, **change))
            self.assertEqual(trial.follow().pulses, 0)
            self.assertFalse(trial.moves)
        for change in (dict(same_cell=0), dict(disabled=1), dict(visible=0), dict(distance=950),
                       dict(dz=90), dict(distance=82)):
            trial = Trial(replace(base, target=replace(base.target, **change)))
            self.assertEqual(trial.follow().pulses, 0)
            self.assertFalse(trial.moves)

    def test_actually_turns_then_approaches_and_measures_without_claiming_a_stage(self):
        class Advancing(Trial):
            def pulse(self, left, right, duration):
                super().pulse(left, right, duration)
                t = self.view.target
                heading = t.heading - 120 * right * duration
                target = replace(t, heading=heading, visible=int(abs(heading) < 35),
                                 distance=t.distance - math.hypot(*left) * duration * 225)
                self.view = replace(self.view, target=target)

        base = nw._native(POLL)
        for angle in (-85, 75):
            trial = Advancing(replace(base, target=replace(base.target, heading=angle, visible=0)))
            result = trial.follow()
            self.assertEqual(result.reason, 'near objective')
            self.assertEqual(result.native.stage, 10)
            self.assertLessEqual(result.native.target.distance, 86)
            self.assertGreater(trial.moves[0][1] * angle, 0)
            self.assertEqual(trial.moves[0][0], (0., 0.))
            self.assertTrue(any(left[1] > 0 for left, _, _ in trial.moves))
            self.assertTrue(all(0 < duration <= .26 for _, _, duration in trial.moves))

    def test_stop_before_a_second_pulse_on_changed_authority_or_obstacle(self):
        base = nw._native(POLL)
        for change in (dict(stage=12), dict(move_locked=1), dict(objectives=((89, 1),)),
                       dict(target=replace(base.target, reference='03000013')),
                       dict(target=replace(base.target, visible=0))):
            trial = Trial()
            trial.observe = Mock(side_effect=(base, replace(base, **change)))
            self.assertEqual(trial.follow().pulses, 1)
            self.assertEqual(len(trial.moves), 1)
        self.assertEqual(Trial().follow().pulses, 4)
        self.assertEqual(Trial().follow(.1).pulses, 0)


class Worker(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix='private-wire-', dir=Path(__file__).parent)
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.folder = root / 'wire'
        self.profile = root / 'organizer/profiles/ttw'
        for path in (self.profile, self.folder / 'in', self.folder / 'out'):
            path.mkdir(parents=True)
        self.state = dict(process='77', cell=CELL, loading='0', main_menu='0', any_menu='0', frame='5')
        self.wire = SimpleNamespace(WIRE=self.folder, state=lambda: self.state,
                                    alive=lambda: True, script=Mock())
        self.sim = Mock()
        modules = dict(wire=self.wire, eye_check=SimpleNamespace(sim=self.sim),
                       flat_game=SimpleNamespace(HOME=root / 'organizer', games=lambda: {77}),
                       flat_desktop=SimpleNamespace(guard=Mock()))
        self.enterContext(patch.dict(sys.modules, modules))

    def test_flat_probe_does_not_require_or_drive_a_headset(self):
        self.wire.script.side_effect = [POLL, 'Synthetic', 'nothing', ACTOR, JOURNAL]
        self.assertEqual(nw.probe().journal.entered, 1)
        with self.assertRaises(RuntimeError):
            nw.follow()
        self.sim.assert_not_called()

    def test_wrong_profile_pid_or_stale_loading_refused_before_reading_quest(self):
        with self.assertRaises(RuntimeError):
            nw.probe(self.folder)
        for field, bad in [('process', '42'), ('loading', '1')]:
            with patch.dict(self.state, {field: bad}), self.assertRaises(RuntimeError):
                nw.probe()
        self.wire.script.assert_not_called()
        self.sim.assert_not_called()

    def test_ack_errors_and_native_stage_changes_leave_both_sticks_neutral(self):
        xr = self.folder / 'xr'
        xr.mkdir()
        (xr / 'state.json').write_text(json.dumps(dict(pid=77, sessionRunning=True, actionsAttached=True,
                                                       controls=dict(a=False, stickL=[0, 0], stickR=[0, 0]))))

        def sample(text, timeout):
            self.assertEqual(text, nw.POLL)
            self.state['frame'] = str(int(self.state['frame']) + 1)
            return POLL if self.state['frame'] == '6' else POLL.replace('10|', '12|')

        self.wire.script.side_effect = sample
        with patch.object(nw.time, 'sleep'):
            result = nw.follow(self.profile)
        self.assertEqual(result.reason, 'native stage changed')
        self.assertEqual(result.pulses, 1)
        self.assertEqual(self.sim.call_args.args, follow_actor.NEUTRAL)
        self.state['frame'] = '5'
        self.sim.side_effect = [RuntimeError('late acknowledgement'), None]
        with self.assertRaisesRegex(RuntimeError, 'late acknowledgement'):
            nw.follow()
        self.assertEqual(self.sim.call_args.args, follow_actor.NEUTRAL)


if __name__ == '__main__':
    unittest.main()
