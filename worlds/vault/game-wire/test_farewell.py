"""Read the controller's decisions against synthetic UI and inventory states."""
import unittest
from unittest.mock import patch

import boxes
import discharge_wire as flow


class ExitCheck(unittest.TestCase):
    def test_only_one_grateful_response(self):
        self.assertEqual(flow.thank_row({'a': 'Question', 'b': 'Thanks, friend.'}), 'b')
        for menu in ({}, {'a': 'Thanksgiving'}, {'a': 'Thanks', 'b': 'Thanks!'}):
            with self.assertRaises(RuntimeError):
                flow.thank_row(menu)

    def test_never_accept_unrelated_or_reordered_prompt(self):
        recommended = ['Yes', 'No (Recommended)']
        for shown, later in ((['Yes', 'No'], ['Yes', 'No']),
                             (['Other', 'No (Recommended)'], ['Other', 'No (Recommended)']),
                             (recommended, recommended[::-1]),
                             (recommended + ['later'], recommended)):
            with patch.object(boxes, 'buttons', side_effect=[shown, later]), \
                    patch.object(flow.wire, 'script', return_value='1') as query:
                with self.assertRaises(RuntimeError):
                    flow.close_prompt()
                self.assertFalse(any('ClickMenuButton' in call.args[0] for call in query.call_args_list))

    def test_selects_recommended_in_either_order(self):
        for options in (['No (Recommended)', 'Yes'], ['Yes', 'No (Recommended)']):
            with patch.object(boxes, 'buttons', return_value=options), \
                    patch.object(flow.wire, 'script', return_value='1') as query:
                flow.close_prompt()
                query.assert_called_with(f'ClickMenuButton "{boxes.LIST}/*:{options.index("No (Recommended)")}"')

    def test_optional_addons_unchanged(self):
        packs = [f'Enable {key} Pack (disabled)' for key in 'ABCD']
        for options in (['Done'] + packs, packs + ['Done']):
            with patch.object(boxes, 'buttons', return_value=options), \
                    patch.object(flow.wire, 'script', return_value='1') as query:
                flow.leave_pack_options()
                query.assert_called_with(f'ClickMenuButton "{boxes.LIST}/*:{options.index("Done")}"')
        for unexpected in (packs, packs[1:] + ['Done'], [packs[0]] * 4 + ['Done'],
                           packs[1:] + ['Done', 'Disable A Pack (enabled)']):
            with patch.object(boxes, 'buttons', return_value=unexpected), \
                    patch.object(flow.wire, 'script') as query:
                with self.assertRaises(RuntimeError):
                    flow.leave_pack_options()
                query.assert_not_called()

    def test_waits_for_dialogue_to_close_and_native_grant(self):
        frames = [('115', '1009', '1', '1'), ('115', '1001', '1', '0'),
                  ('200', '1001', '1', '0'), ('200', '0', '1', '0')]
        with patch.object(flow, 'status', side_effect=frames), \
                patch.object(flow, 'close_prompt') as click, \
                patch.object(flow, 'leave_pack_options') as packs, \
                patch.object(flow.time, 'sleep'), \
                patch.object(flow.wire, 'script', return_value='1') as check:
            flow.completed()
            click.assert_called_once_with()
            packs.assert_called_once_with()
            self.assertEqual(check.call_count, 2)
            self.assertTrue(all('GetEquipped' in call.args[0] for call in check.call_args_list))

    def test_completion_alone_does_not_prove_equipment(self):
        for count, pair in [('0', ['1', '1']), ('2', ['1', '1']),
                            ('1', ['0', '1']), ('1', ['1', '0'])]:
            with patch.object(flow, 'status', return_value=('200', '0', count, '0')), \
                    patch.object(flow.wire, 'script', side_effect=pair):
                with self.assertRaises(RuntimeError):
                    flow.completed()


if __name__ == '__main__':
    unittest.main()
