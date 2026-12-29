"""Exercise the private worker contract using the synthetic license interpreter."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import recall_wire as r

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'map-world'), *sys.path]):
    from test_card_custody import Desk, LEVER, HANDLE, TRAY, SLOT


class Recall(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve() / 'private-wire-test'
        self.WIRE = root / 'wire'
        self.profile = root / 'organizer/profiles/ttw'
        for folder in (self.WIRE / 'in', self.WIRE / 'out', self.profile / 'saves'):
            folder.mkdir(parents=True)
        (self.profile / 'Fallout.ini').write_text('[General]\nSLocalSavePath=__MO_Saves\\\\\n')
        (self.profile / 'settings.ini').write_text('[General]\nLocalSaves=true\n')
        self.game = SimpleNamespace(HOME=root / 'organizer', games=lambda: {92})
        self.enterContext(patch.dict(sys.modules, wire=self, flat_game=self.game,
                                     flat_desktop=SimpleNamespace(guard=lambda: None)))
        self.enterContext(patch.object(r.time, 'sleep'))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.desk = Desk(held=1)
        self.identity, self.pid = 20, '92'
        self.ring, self.menu = True, False
        self.events = []
        self.fault = None
        self.photo = 'J1:QQ=='

    def state(self):
        return dict(process=self.pid, main_menu='0', loading='0', any_menu=str(int(self.menu)),
                    message=str(int(self.menu)), cell='form 1A000800 kind 57')

    def alive(self):
        return True

    def wait(self, key, value, seconds):
        return self.state()[key] == value

    def order(self, kind, command, timeout):
        self.assertEqual(kind, 'console')
        action, name = command.split()
        self.assertRegex(name, r'^FCRecall[0-9a-f]{12}$')
        self.events.append(action)
        if action == 'save':
            self.name = name
            self.saved = deepcopy(self.desk)
            for ext in ('.fos', '.nvse'):
                if ext == '.nvse' and self.fault == 'pair':
                    continue
                with (self.profile / 'saves' / (name + ext)).open('xb') as f:
                    f.write(bytes(128))
        else:
            self.assertEqual((action, name), ('load', self.name))
            if self.fault != 'stale':
                self.desk = self.saved
                self.desk.state = {k: v for k, v in self.desk.state.items() if k.startswith('_')}
                self.desk.tick()
            if self.fault == 'portrait':
                self.photo = 'J1:Qg=='
        return 'done: ' + command

    def script(self, code, timeout):
        self.assertNotRegex(code, r'\b(AddItem|AuxVarSet\w*|SetStage|MoveTo|SetPosEx|CompileScript)\b')
        if code == 'GetModIndex "FCVaultRing.esp" < 255':
            return str(int(self.ring))
        if code.startswith('GetStage'):
            return str(self.identity if '001900' in code else 20)
        if code == 'player.AuxVarGetStr "_FCLName"':
            return 'PrivateSynthetic'
        if code == 'player.AuxVarSize "_FCLPhotoData"':
            return '1'
        if code == 'player.AuxVarGetStr "_FCLPhotoData" 0':
            if self.fault == 'pid':
                self.pid = '93'
            return self.photo
        if code == 'player.AuxVarGetFlt "*FCLPaint"':
            return '3'
        if code.startswith('GetUIString'):
            return 'Put away' if '*:1' in code and self.fault != 'menu' else 'Other'
        if 'ClickMenuButton' in code:
            self.assertIn('Portrait/alpha', code)
            self.assertIn('if player.GetItemCount rCard != 1 || rBag.GetItemCount rCard', code)
            self.assertIn('if eval sButton == "Put away"', code)
            self.assertIn('ClickMenuButton "' + r.LIST + '/*:1"', code)
            self.assertTrue(self.menu)
            self.menu = False
            self.desk.state['*FCLMode'] = 0
            self.events.append('close')
            return '1'
        self.assertIn('player.GetItemCount rCard) + (rBag.GetItemCount rCard) != 1', code)
        self.assertIn('"_FCTripPhase"', code)
        self.assertIn('"_FCTripOrigin"', code)
        self.assertEqual(code.count('rDoor.GetInteractionDisabled != iLocked'), 3 + self.ring)
        self.assertEqual('FCVaultRing.esp' in code, self.ring)
        if self.fault == 'exit':
            return '0'
        if sum(self.desk.inventory.values()) != 1:
            return '-2'
        if self.desk.state['_FCLTray']:
            if not self.desk.state.get('_FCLRecall'):
                return '-2'
            self.desk.state.update(_FCLTray=2, **{'*FCLFeed': 11})
            phase = r.READY
        else:
            phase = r.HELD if self.desk.inventory['player'] else r.STORED
        if 'player.RemoveItemTarget' in code:
            self.assertEqual(phase, r.HELD)
            self.assertIn('player.RemoveItemTarget rCard rBag 1 1', code)
            self.events.append('deposit')
            self.desk.inventory = {'player': 0, 'rBag': 1}
        if 'rPart.Activate' in code:
            self.assertEqual(code.count('rPart.Activate player 1'), 2)
            self.assertIn(f'iState != {phase}', code)
            self.assertIn('rPart.HasLoaded3D', code)
            lever = '"000A6C"' in code
            self.assertIn('"000A6B"' if lever else '"000A51"', code)
            self.events.append('lever' if lever else 'tray')
            for _ in range(2):
                self.desk.run(control=LEVER if lever else TRAY, placed=HANDLE if lever else SLOT)
            self.desk.tick()
            self.menu = self.desk.state.get('*FCLMode') == 4
        return str(phase)

    def test_held_is_observation_only_by_default(self):
        self.assertIn('not proven', r.check(self.profile))
        self.assertFalse(self.events)
        self.assertFalse(list((self.profile / 'saves').iterdir()))

    def test_bag_and_previously_open_slot_do_not_need_setup(self):
        self.ring = False
        for tray in (0, 1, 2):
            self.events.clear()
            self.desk = Desk(stored=1, tray=tray)
            self.desk.state['_FCLRecall'] = int(bool(tray))
            result = r.check(self.profile)
            self.assertEqual((result['exits'], result['reloaded']), (3, False))
            self.assertEqual(self.events, ['lever', 'tray', 'close'])
            self.assertEqual((self.desk.added, self.desk.transfers), (0, 1))

    def test_double_activation_crosses_a_fresh_save_in_one_game(self):
        result = r.check(self.profile, deposit=True, persist=True)
        self.assertEqual(result, dict(held=1, stored=0, exits=4, same_photo=True, reloaded=True))
        self.assertEqual(self.events, ['deposit', 'lever', 'save', 'tray', 'close', 'load', 'tray', 'close'])
        self.assertEqual(self.desk.inventory, {'player': 1, 'rBag': 0})
        self.assertEqual((self.desk.added, self.desk.transfers), (0, 1))
        self.assertNotIn('PrivateSynthetic', self.log.getvalue())
        self.assertNotIn(self.photo, self.log.getvalue())

    def test_no_input_under_wrong_profile_bad_flags_or_quest(self):
        with self.assertRaises(RuntimeError):
            r.check(self.profile.parent, deposit=True)
        with self.assertRaises(ValueError):
            r.check(self.profile, deposit='yes')
        self.identity = 10
        with self.assertRaises(RuntimeError):
            r.check(self.profile, deposit=True)
        self.assertFalse(self.events)

    def test_no_overwrite_or_redirected_save_even_before_deposit(self):
        old = self.profile / 'saves' / 'FCRecall123456789abc.nvse'
        old.write_bytes(b'existing')
        with patch.object(r.secrets, 'token_hex', return_value='123456789abc'), self.assertRaises(RuntimeError):
            r.check(self.profile, deposit=True, persist=True)
        self.assertEqual(old.read_bytes(), b'existing')
        (self.profile / 'settings.ini').write_text('LocalSaves=false')
        with self.assertRaises(RuntimeError):
            r.check(self.profile, deposit=True, persist=True)
        self.assertFalse(self.events)

    def test_reject_duplicate_lost_or_unrelated_tray(self):
        for held, stored, tray in ((1, 1, 0), (0, 0, 0), (0, 1, 2)):
            self.desk = Desk(held, stored, tray)
            with self.assertRaises(RuntimeError):
                r.check(self.profile, deposit=True)
            self.assertFalse(self.events)

    def test_refuse_changed_ownership_bad_exit_or_unverified_reload(self):
        for fault in ('pid', 'exit', 'portrait', 'pair', 'stale', 'menu'):
            with self.subTest(fault=fault):
                self.pid, self.menu, self.photo = '92', False, 'J1:QQ=='
                self.fault, self.desk, self.events = fault, Desk(held=1), []
                with self.assertRaises(RuntimeError):
                    r.check(self.profile, deposit=True, persist=True)
                if fault in ('pid', 'exit'):
                    self.assertFalse(self.events)
                if fault in ('pair', 'menu'):
                    self.assertNotIn('load', self.events)
                self.assertLessEqual(self.events.count('tray'), 1)


if __name__ == '__main__':
    unittest.main()
