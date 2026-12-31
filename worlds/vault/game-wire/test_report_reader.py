"""Synthetic private wire and menu. No game, user profile or captured files."""
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import report_reader as rr


LINES = 3                                   # a list also has children that are not rows


class Reader(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve() / 'private-wire-test'
        self.WIRE = root / 'wire'
        self.profile = root / 'organizer/profiles/ttw'
        for folder in (self.WIRE / 'in', self.WIRE / 'out', self.profile):
            folder.mkdir(parents=True)
        self.status = dict(process='29', main_menu='0', loading='0', cell=rr.CLINIC)
        self.game = SimpleNamespace(HOME=root / 'organizer', games=lambda: {29})
        self.desktop = SimpleNamespace(guard=lambda: None)
        self.enterContext(patch.dict(sys.modules, wire=self, flat_game=self.game, flat_desktop=self.desktop))
        self.enterContext(patch.object(rr.time, 'sleep'))
        self.form = 'form 3A00190D kind 49'
        self.expected = self.form
        self.current = '0'
        self.tab = '0'
        self.tabs = ['4', '3', '2', '1', '0']
        self.rows = ['Other', rr.TITLE]
        self.selected = 'no form'
        self.body = 'ACROSS AMERICA DISPATCH\nPLATE 77\nSynthetic test dispatch'
        self.was_read = False
        self.read_on = 'click'
        self.hover = self.form
        self.commands = []
        self.inputs = []
        self.eligible = True
        self.race = False
        self.stuck = False

    def state(self):
        return self.status

    def alive(self):
        return True

    def script(self, code, seconds):
        self.assertEqual(seconds, 5)
        self.commands.append(code)
        if code == rr.TRIP:
            return self.form
        if code.startswith('GetFormFromMod "OpenNV.esp"'):
            return self.expected
        if code == 'GetActiveMenuMode':
            return self.current
        if code == 'GetSelectedItemRef':
            return self.selected
        if code.startswith('string_var sRow'):
            self.assertIn('sRow == "' + rr.TITLE + '"', code)
            index = int(re.search(r'\*:(\d+)', code)[1])
            return str(int(index < len(self.rows) and self.rows[index] == rr.TITLE))
        if code.startswith(('IsComponentLoaded ', 'GetUIFloat ')):
            path = code.split('"')[1]
            if path == rr.TABS + '/_CurrentTab':
                return self.tab
            if path in (rr.MAIN + '/visible', rr.MAIN + '/MM_DataRect/visible'):
                return '1'
            if path == rr.NOTES + '/visible':
                return str(int(self.tab == '3'))
            index = int(re.search(r':(\d+)', path)[1])
            values = self.tabs if path.startswith(rr.TABS + '/*:') else self.rows
            if code.startswith('IsComponentLoaded'):
                return str(int(index < len(values) + (LINES if values is self.rows else 0)))
            return values[index]

        for guard in ('"103DF9"', '"104C1C"', 'GetStage rQuest != 200', 'rTrip != rReport',
                      'player.GetHasNote rReport', 'player.GetItemCount rPip', '"_FCTripOrigin"'):
            self.assertIn(guard, code)
        if not self.eligible:
            return '-1'
        if 'SetFunctionValue (GetNoteRead rReport)' in code:
            return str(int(self.was_read))
        if 'sv_Find' in code:
            self.assertIn('rSelected != rReport || !(GetNoteRead rReport)', code)
            self.assertIn('sv_Find "PLATE 77"', code)
            self.assertIn(f'GetUIString "{rr.TEXT}/string"', code)
            return str(int(self.selected == self.form and self.was_read and
                           self.body.startswith('ACROSS AMERICA DISPATCH') and 'PLATE 77' in self.body))
        tab = re.search(r'ClickMenuButton "' + re.escape(rr.TABS) + r'/\*:(\d+)"', code)
        if tab:
            self.turn(self.tabs[int(tab[1])])
            return '1'
        if 'TogglePipBoy 1023' in code:
            self.assertIn('if MenuMode || GetPlayerControlsDisabled', code)
            self.current = '1023'
            self.inputs.append('data')
        else:
            self.assertIn('if GetActiveMenuMode != 1023', code)
            self.assertIn(f'sTitle != "{rr.TITLE}"', code)
            self.assertIn('GetNoteRead rReport', code)
            self.assertIn(rr.NOTES + f'/*:{len(self.rows) + LINES - 1}/visible', code)      # its traits, counted the other way round
            self.assertIn(rr.NOTES + '/*:1/ListItemText/string', code)
            if 'SetCursorPos fX fY' in code:
                self.inputs.append('point')
                self.selected = self.hover
            else:
                self.assertIn(f'ClickMenuButton "{rr.NOTES}/*:1"', code)
                self.assertLess(code.index('let rSelected := GetSelectedItemRef'), code.index('ClickMenuButton'))
                self.assertLess(code.index('rSelected != rReport'), code.index('ClickMenuButton'))
                if self.race or self.selected != self.form:
                    return '-1'
                self.inputs.append('click')
        if self.inputs[-1] == self.read_on:
            self.was_read = True
        return '1'

    def turn(self, tab):
        self.assertEqual(self.current, '1023')
        if self.stuck:
            return
        self.tab = tab
        if self.tab == rr.NOTES_TAB:
            self.inputs.append('notes')
            if self.read_on == 'notes':
                self.selected = self.hover
                self.was_read = True

    def test_exact_trip_uses_visible_menu_and_read_flag(self):
        self.assertEqual(rr.read_report(self.profile), self.form)
        self.assertEqual(self.inputs, ['data', 'notes', 'point', 'click'])
        self.assertEqual(self.current, '1023')
        for command in self.commands:
            self.assertNotRegex(command, r'(?i)\b(AddItem|EquipItem|RemoveItem|SetNoteRead|SetStage|'
                                         r'AddNote|Activate|SetUI\w+|AuxVarSet\w+|CloseActiveMenu)\b')

    def test_the_page_turns_from_either_side_and_a_dead_click_is_no_success(self):
        self.tab = '4'
        self.assertEqual(rr.read_report(self.profile), self.form)
        self.was_read, self.current, self.tab, self.stuck = False, '0', '4', True
        with self.assertRaisesRegex(RuntimeError, 'no Notes page'):
            rr.read_report(self.profile)

    def test_probe_is_observational_and_does_not_dump_titles(self):
        self.current = '1023'
        self.tab = '3'
        info = rr.probe(self.profile)
        self.assertEqual(info['matches'], ['1'])
        self.assertFalse(info['read'])
        self.assertNotIn('Other', str(info))
        self.assertNotIn(self.body, str(info))
        self.assertFalse(self.inputs)

    def test_auto_read_never_clicks_twice(self):
        for action in ('notes', 'point'):
            with self.subTest(action):
                self.current = '1023'
                self.tab = '0'
                self.selected = 'no form'
                self.was_read = False
                self.inputs.clear()
                self.read_on = action
                self.assertEqual(rr.read_report(self.profile), self.form)
                self.assertEqual(self.inputs[-1], action)
                self.assertNotIn('click', self.inputs)

    def test_wrong_or_ambiguous_form(self):
        for form in ('no form', 'form 3A00190E kind 49', 'form 3A001903 kind 49',
                     'form 3A001904 kind 58', 'form 7700190D kind 49'):
            self.form = form
            with self.subTest(form), self.assertRaises(RuntimeError):
                rr.read_report(self.profile)
        self.assertFalse(self.inputs)

    def test_no_effect_until_handoff_and_membership_are_verified(self):
        self.eligible = False
        with self.assertRaises(RuntimeError):
            rr.read_report(self.profile)
        self.assertFalse(self.inputs)

    def test_unowned_process_loading_and_wrong_cell(self):
        for key, wrong in [('cell', 'form 00000000 kind 57'), ('process', '30'), ('loading', '1')]:
            with self.subTest(key), patch.dict(self.status, {key: wrong}), self.assertRaises(RuntimeError):
                rr.read_report(self.profile)
        with self.assertRaises(RuntimeError):
            rr.read_report(self.profile.parent / 'other')
        self.assertFalse(self.commands)

    def test_interruption_or_already_read(self):
        self.current = '1009'
        with self.assertRaises(RuntimeError):
            rr.read_report(self.profile)
        self.was_read = True
        self.current = '0'
        with self.assertRaisesRegex(RuntimeError, 'already read'):
            rr.read_report(self.profile)
        self.assertFalse(self.inputs)

    def test_no_guessing_when_tab_or_report_missing(self):
        self.current = '1023'
        self.tabs = ['4', '2', '1', '0']
        with self.assertRaisesRegex(RuntimeError, 'no Notes page'):
            rr.read_report(self.profile)
        self.tab = '3'
        for titles in ([], ['Other'], [rr.TITLE, rr.TITLE], [rr.TITLE] + ['Other'] * 48):
            self.rows = titles
            with self.subTest(count=len(titles)), self.assertRaises(RuntimeError):
                rr.read_report(self.profile)
        self.assertFalse(self.inputs)

    def test_wrong_highlight_never_clicks(self):
        self.hover = 'form 3A001904 kind 49'
        with self.assertRaisesRegex(RuntimeError, 'highlight'):
            rr.read_report(self.profile)
        self.assertNotIn('click', self.inputs)

    def test_recheck_highlight_in_click_frame(self):
        self.race = True
        with self.assertRaises(RuntimeError):
            rr.read_report(self.profile)
        self.assertNotIn('click', self.inputs)

    def test_no_claim_from_click_alone(self):
        self.read_on = None
        with self.assertRaisesRegex(RuntimeError, 'read flag'):
            rr.read_report(self.profile)
        self.assertEqual(self.inputs.count('click'), 1)

    def test_no_claim_from_auto_read_with_wrong_selection(self):
        self.read_on = 'notes'
        self.hover = 'form 3A001904 kind 49'
        with self.assertRaisesRegex(RuntimeError, 'dispatch text'):
            rr.read_report(self.profile)
        self.assertEqual(self.inputs, ['data', 'notes'])

    def test_no_claim_from_wrong_body(self):
        self.body = 'Unrelated text'
        with self.assertRaisesRegex(RuntimeError, 'dispatch text'):
            rr.read_report(self.profile)
        self.assertEqual(self.inputs.count('click'), 1)


if __name__ == '__main__':
    unittest.main()
