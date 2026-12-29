"""Synthetic wire replies only. No disk, game, desktop, or controller calls."""
import unittest
from unittest.mock import Mock, patch

import adult_probe as adult


CELL = 'form 0F012345 kind 57'


def answer(layout, rows):
    return '|'.join(','.join(str(rows[row][key]) for key in keys)
                    for row, keys in layout.items())


class Adult(unittest.TestCase):
    def setUp(self):
        self.rows = {row: dict.fromkeys(keys, 0) for part in (adult.CORE, adult.ACTOR, adult.BAG)
                     for row, keys in part.items()}
        self.rows['trip'].update(phase=7, to=2, draw=2, scene=4, choice=1, read=1, review=2, record=2)
        self.rows['driver'].update(cell='0F012345', race='0A011234', signedRace='0A011234',
                                   sameName=1, scale=1, inside=1, card=1, photo=100, scores=7, issued=1,
                                   raceSlot=255)
        for key in ('signed', 'actual'):
            self.rows[key].update(zip(adult.STATS, (6, 6, 6, 6, 6, 5, 5)))
        self.rows['controls'].update(move=1, pip=1, fight=1)
        self.rows['actor'].update(distance=-1, package=-1, procedure=-1)
        self.rows['bag'].update(bagCell='0F001234', distance=-1, reach=170)

    def sample(self, at='live', **changes):
        replies = [changes.get(k, answer(layout, self.rows)) for k, layout in
                   [('core', adult.CORE), ('actor', adult.ACTOR), ('bag', adult.BAG)]]
        self.query = Mock(side_effect=replies)
        with patch.object(adult.nursery_walk, '_reader', return_value=(CELL, self.query)) as reader:
            result = adult.probe(at=at)
            reader.assert_called_once_with(None)
        return result

    def waking(self):
        self.rows['trip'].update(phase=8, step=2)
        self.rows['quests'].update(cg04=2, cg04Run=1, wake2=1)
        self.rows['controls'].update(dc=1)
        self.rows['actor'].update(same=1, loaded=1, stage=2, distance=102.25,
                                  heading=-23, package=12, procedure=3, talking=1)
        self.rows['bag'].update(stage=2)
        self.rows['kit'].update(place=2, packed=1, storedKey=1, state=2)

    def test_preflight_allows_locked_input_but_never_a_surrogate_or_previous_start(self):
        self.assertEqual(self.sample('preflight').issues, ())
        self.rows['trip'].update(scene=3, draw=1)
        self.assertIn('expected an adult Capital admission', self.sample('preflight').issues)
        for family, race in ((1, '0A000800'), (2, '0A000801'), (3, '0A000802')):
            self.rows['trip']['family'] = family
            self.rows['driver'].update(race=race, signedRace=race, raceSlot=10, chosen=1)
            self.assertEqual(self.sample('preflight').issues, ())
        self.rows['quests']['mainRun'] = 1
        self.rows['kit']['packed'] = 1
        self.assertEqual(len(self.sample('preflight').issues), 2)

    def test_wake_observes_package_and_distinguishes_loading_from_inactive(self):
        self.waking()
        report = self.sample('wake')
        self.assertEqual(report.issues, ())
        self.assertEqual(report.rows['actor']['package'], 12)
        self.assertEqual(report.rows['actor']['distance'], 102.25)
        self.rows['actor']['loaded'] = 0
        self.assertIn('wake actor not present', self.sample('wake').issues)
        self.rows['quests']['cg04Run'] = 0
        self.assertIn('adult escape sequence not running', self.sample('wake').issues)

    def test_no_quest_or_character_write_and_no_name_or_image_in_results(self):
        self.sample()
        scripts = [call.args[0] for call in self.query.call_args_list]
        self.assertEqual(len(scripts), 3)
        for script in scripts:
            self.assertLess(max(map(len, script.splitlines())), 512)
            self.assertNotRegex(script.lower(), r'\b(setstage|startquest|stopquest|completequest|activate|moveto|setpos|setangle|tapkey|setrace|setnameex|additem|removeitem|equipitem|disableplayercontrols|enableplayercontrols|auxvarset\w+|auxvarer[a-z]+|call|sayto)\b')
        self.assertIn('sName == sLive', scripts[0])
        self.assertNotIn('%z" sName', scripts[0])
        self.assertIn('player.AuxVarSize "_FCLPhotoData"', scripts[0])
        self.assertNotIn('AuxVarGetStr "_FCLPhotoData"', scripts[0])
        self.assertIn('GetStageDone CG04 2', scripts[0])
        self.assertIn('GetStageDone CG04 200', scripts[0])
        self.assertIn('GetCurrentAIProcedure', scripts[1])
        self.assertIn('GetCrosshairRef', scripts[2])
        self.assertIn('iActivatePickLength', scripts[2])

    def test_inconsistent_identity_child_and_native_stages_are_all_visible(self):
        self.rows['driver'].update(child=1, sameName=0, race='0A011230', photo=0)
        self.rows['quests'].update(cg01=10)
        self.rows['actual']['Luck'] = 4
        report = self.sample()
        self.assertEqual(len(report.issues), 5)
        self.assertNotEqual(report.rows['driver']['race'], report.rows['driver']['signedRace'])
        self.assertNotEqual(report.rows['signed'], report.rows['actual'])
        self.rows['driver'].update(child=0, scale=.65)
        self.assertIn('adult body not established', self.sample().issues)

    def test_race_lock_and_young_forms_are_visible_even_if_the_signed_race_matches(self):
        self.rows['trip'].update(family=2)
        for race in ('0A000811', '0A000930', '0A000931'):
            self.rows['driver'].update(race=race, signedRace=race, raceSlot=10, chosen=0)
            issues = self.sample().issues
            self.assertIn('adult body not established', issues)
            self.assertIn('playable race or saved selection missing', issues)
        self.rows['driver'].update(race='0A000920', signedRace='0A000920', chosen=1)
        self.assertEqual(self.sample().issues, ())
        self.rows['quests'].update(cg03Run=1)
        self.assertIn('adult body not established', self.sample().issues)

    def test_bag_requires_single_key_and_loaded_aimed_reachable_container(self):
        self.waking()
        bag = self.rows['bag']
        bag.update(bagCell='0F012345', same=1, loaded=1, distance=74, aim=1)
        self.assertEqual(self.sample('bag').issues, ())
        for key, value in (('disabled', 1), ('blocked', 1), ('loaded', 0), ('distance', 180), ('aim', 0)):
            with self.subTest(key=key), patch.dict(bag, {key: value}):
                self.assertTrue(self.sample('bag').issues)
        with patch.dict(self.rows['controls'], useOff=1):
            self.assertTrue(self.sample('bag').issues)
        self.rows['kit'].update(carriedKey=1, storedCard=1, birthNote=1)
        self.assertEqual(len(self.sample('bag').issues), 3)

    def test_stage_number_alone_cannot_establish_a_usable_exit(self):
        self.waking()
        self.rows['quests'].update(cg04=200, cg04Run=0)
        self.rows['actor']['stage'] = self.rows['bag']['stage'] = 200
        self.assertEqual(len(self.sample('exit').issues), 4)
        self.rows['trip'].update(phase=0, origin=2)
        self.rows['driver'].update(inside=0)
        self.rows['quests'].update(exit200=1, escaped=1, mainRun=1)
        self.rows['controls'].update(move=0, pip=0, fight=0)
        self.rows['device'].update(pip=1, pipOn=1, glove=1, gloveOn=1)
        self.assertEqual(self.sample('exit').issues, ())

    def test_ambiguous_transitions_and_missing_secondary_fields_are_flagged(self):
        self.waking()
        self.rows['actor']['stage'] = 3
        report = self.sample(bag='does not compile')
        self.assertIn('stage changed at actor reading', report.issues)
        self.assertIn('bag unavailable', report.issues)
        self.assertNotIn('device', report.rows)
        self.assertIn('actor unavailable', self.sample(actor='private text').issues)
        self.assertNotIn('private text', repr(self.sample(actor='private text')))

    def test_bad_identity_or_changed_cell_rejects_the_observation(self):
        for answer_text in ('invalid', 'nothing', 'does not compile'):
            with self.assertRaises(ValueError):
                self.sample(core=answer_text)
        for key, invalid in (('race', 'abc'), ('scale', 'nan'), ('card', 1.5)):
            with self.subTest(key=key), patch.dict(self.rows['driver'], {key: invalid}):
                with self.assertRaises(ValueError):
                    self.sample()
        self.rows['driver']['cell'] = '0F012346'
        with self.assertRaisesRegex(RuntimeError, 'Cell changed'):
            self.sample()
        with patch.object(adult.nursery_walk, '_reader', side_effect=RuntimeError('No owned private game')):
            with self.assertRaisesRegex(RuntimeError, 'owned private game'):
                adult.probe()
        with self.assertRaises(ValueError):
            adult.probe(at='wrong')


if __name__ == '__main__':
    unittest.main()
