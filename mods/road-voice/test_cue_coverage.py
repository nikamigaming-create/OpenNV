"""Exercise the staged radio contract with synthetic clocks and inventory.

No recordings, archive reads, game or renderer. All 32 directed takes must be
addressable. Twenty-eight are used on the current desk, roads, last hill and river. The
older pocket, recognition, lamp and return reads are optional. Bedside speech belongs to the actor.
"""
import ast
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
from pathlib import Path
import re
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
BEGIN = HERE.parents[1] / 'worlds/vault/map-world/begin'
OPTIONAL = {2: 'WrenPocket', 3: 'WrenLate', 11: 'WrenLamp', 18: 'WrenReturn'}
HILL = dict(HillKid=2.513, HillAlone=1.423, HillNo=.733, HillStay=1.573, HillLamp=1.543, HillWhat=1.333,
            HillPie=2.843, HillHeard=1.818, HillSulk=1.103, HillTruck=1.513, HillTalk=1.691,
            HillBed=21.7, HillDoor=1.2, RoadImpact=2.4)
RIVER = dict(WrenCapital=3.52, WrenBridge=2.47, WrenGone=3.71, WrenMercy=3.24)


def length(path, stereo=False):
    return {**HILL, **RIVER}.get(path.stem, .5)


def load(name):
    spec = spec_from_file_location(name, BEGIN.parent / (name + '.py'))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


timing = load('check_western_timing')
opening = load('test_first_light_udf')


def commands(path):
    return [s for raw in path.read_text('ascii').splitlines() if (s := raw.partition(';')[0].strip())]


def table(source, key):
    """Inspect a literal without loading audio libraries or starting the studio."""
    tree = ast.parse((HERE / source).read_text('utf-8'))
    node, = (s.value for s in tree.body if isinstance(s, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == key for t in s.targets))
    rows = ast.literal_eval(node)
    if len(rows) != len(node.keys):
        raise ValueError(f'Duplicate key in {source} {key}')
    return rows


class Radio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scripts = {name: list(timing.script(BEGIN / (name + '.txt')))
                       for name in ('TripSound', 'TripPick', 'TripDrive', 'Road', 'Dispatch', 'DeskVoice', 'LastHill', 'HillCross', 'HillSay', 'BirthRoad')}

    def test_every_directed_read_has_one_selection_and_its_own_native_slot(self):
        beats = table('direction.py', 'BEATS')
        selected = table('selects.py', 'CHOSEN')
        # Older recording groups define the slot order only. Dialog and acting
        # notes both come from today's direction sheet.
        order = list(table('voice.py', 'LINES'))
        for group in ('COUNTER', 'NIGHT', 'WITNESS', 'UNUSUAL'):
            order.extend(table('opening.py', group))
        order.extend(name for name in beats if name.startswith('Hill'))
        header = (HERE / 'radio/cues.hpp').read_text('utf-8')
        native = re.search(r'speech\[\]\s*=\s*\{([^}]+)\}', header)[1]
        self.assertEqual(re.findall(r'"(\w*)"', native), ['', *order])
        self.assertEqual(len(beats), 32)
        self.assertEqual(len(order), 32)
        self.assertEqual({i: order[i - 1] for i in OPTIONAL}, OPTIONAL)
        self.assertEqual(set(order), set(beats))
        self.assertEqual(set(selected), set(beats))
        for stem, (words, direction) in beats.items():
            self.assertTrue(words.strip() and direction.strip(), stem)
            take, signature, speed, cuts = selected[stem]
            self.assertIn(take, range(2, 10))
            self.assertRegex(signature, r'^[a-f0-9]{16}$')
            self.assertGreater(speed, 0)
            self.assertTrue(all(0 <= start < end for start, end in cuts))

    def test_radio_accepts_directed_and_diagnostic_slots_only(self):
        # The archive path remains available to diagnostics independent of the clinic.
        source = (HERE / 'radio/lines.hpp').read_text('utf-8')
        bank = re.search(r'clinic\[\]\s*=\s*\{(.*?)\};', source, re.S)[1]
        entries = re.findall(r'\{"(\w+)",\s*"(_[\da-f]{8}_\d+\.ogg)"\}', bank)
        self.assertEqual((bank.count('{'), len(entries)), (19, 19))
        self.assertEqual(len({key for key, _ in entries}), 19)
        self.assertEqual(len({suffix for _, suffix in entries}), 19)
        mixer = (HERE / 'radio/radio.cpp').read_text('utf-8')
        self.assertIn('line >= 101 && line < 101 + std::size(lines::clinic)', mixer)
        self.assertIn('radio.begin(speech[int(line)],', mixer)
        for cue in range(-1, 121):
            state = Counter()
            accepted = timing.execute(self.scripts, 'Dispatch', state, iCue=cue)
            valid = 0 <= cue <= 32 or 101 <= cue < 101 + len(entries)
            self.assertEqual(accepted, valid, cue)
            self.assertEqual(state['temp_FCWrenSay'], cue if valid else 0)

    def test_bedside_uses_native_speech_and_stage_events_only(self):
        clinic = commands(BEGIN / 'Clinic.txt')
        listener = commands(BEGIN / 'ClinicStage.txt')
        self.assertIn('let rDoc := GetFormFromMod "FalloutNV.esm" "104C0F"', clinic)
        self.assertIn('let rClinic := GetFormFromMod "FalloutNV.esm" "104C1C"', clinic)
        self.assertIn('let rListen := CompileScript "FCVault/ClinicStage.txt"', clinic)
        self.assertIn('let rWord := GetFormFromMod "FalloutNV.esm" "0000C8"', clinic)
        events = [line for line in clinic if line.startswith(('SetStage ', 'SetVariable ',
                                                               'SetOnQuestStageEventHandler ',
                                                               'if rDoc.IsTalking ', 'rDoc.Say'))]
        self.assertEqual(events, [
            *(f'SetOnQuestStageEventHandler rListen 1 rClinic {stage} 1' for stage in (10, 30, 98)),
            'if rDoc.IsTalking || player.IsTalking', 'SetStage rClinic 0', 'SetStage rClinic 15',
            'SetVariable "bGiveTest" 1 rClinic', 'rDoc.SayTo player rWord', 'SetStage rClinic 95',
            *(f'SetOnQuestStageEventHandler rListen 0 rClinic {stage} 1' for stage in (10, 30, 98)),
        ])
        self.assertIn('player.AuxVarSetFlt "_FCClinicMark" iStage', listener)
        self.assertIn('if GetVariable "bBeganTest" rClinic == 0 || GetVariable "bGiveTest" rClinic',
                      clinic)
        # ArrivalWest may wait for silence before transfer. No bedside branch
        # may post a request, invoke Dispatch or forward to the old bank.
        scripts = {p.stem: '\n'.join(commands(p)) for p in BEGIN.glob('*.txt')}
        for name, text in scripts.items():
            if name.startswith('Clinic'):
                self.assertNotRegex(text, r'(?i)\*FCWren|Call\s+rSay\b', name)
        self.assertIn('if player.AuxVarGetFlt "*FCWrenVoice" > 0 || player.AuxVarGetFlt "*FCWrenSay"',
                      scripts['ArrivalWest'])
        self.assertEqual({n for n, t in scripts.items() if 'dispatch.txt' in t.lower()},
                         {'TripSound', 'DeskVoice', 'HillSay'})
        write = re.compile(r'(?i)(?:AuxVarSetFlt|AuxiliaryVariableSetFloat)\s+"\*FCWrenSay"')
        self.assertEqual({n for n, t in scripts.items() if write.search(t)}, {'Dispatch', 'HillSay'})
        # The hill may only give up on a radio that does not answer, never ask past Dispatch.
        self.assertEqual([line for line in commands(BEGIN / 'HillSay.txt') if write.search(line)],
                         ['player.AuxVarSetFlt "*FCWrenSay" 0'])

    def test_missing_radio_cannot_block_the_trip_forever(self):
        state = Counter(temp_FCWrenSay=9)
        for _ in range(9):
            self.assertFalse(timing.execute(self.scripts, 'Dispatch', state, iCue=0))
        self.assertTrue(timing.execute(self.scripts, 'Dispatch', state, iCue=0))
        self.assertFalse(state['temp_FCWrenSay'])
        self.assertTrue(state['temp_FCNoRadio'])
        self.assertTrue(timing.execute(self.scripts, 'Dispatch', state, iCue=10))
        self.assertFalse(state['temp_FCWrenSay'])

    def test_the_hill_speaks_in_turn_and_goes_on_without_a_radio(self):
        def say(state, line, cue):
            return timing.execute(self.scripts, 'HillSay', state, iLine=line, iCue=cue, GetSecondsPassed=.1)

        self.assertEqual(timing.spoken(BEGIN / 'LastHill.txt') + timing.spoken(BEGIN / 'HillCross.txt'),
                         [(1, 9), (2, 10), (3, 22), (4, 23), (5, 24), (6, 25), (7, 26), (8, 27),
                          (11, 28), (12, 29), (12, 30), (13, 31), (14, 32)])
        state = Counter(temp_FCWrenVoice=22, _FCTripRadio=3)
        self.assertFalse(say(state, 4, 23))
        self.assertFalse(state['temp_FCWrenSay'])
        state['temp_FCWrenVoice'] = 0
        self.assertTrue(say(state, 4, 23))
        self.assertEqual((state['temp_FCWrenSay'], state['_FCTripRadio']), (23, 4))
        self.assertTrue(say(state, 4, 23))  # Said once. Asking again is no second request.
        for _ in range(19):
            self.assertFalse(say(state, 5, 24))
            self.assertEqual(state['temp_FCWrenSay'], 23)
        for _ in range(2):
            say(state, 5, 24)
        self.assertEqual((state['temp_FCWrenSay'], state['temp_FCNoRadio'], state['_FCTripRadio']), (0, 1, 5))

    def test_every_line_among_the_crosses_fits_and_the_shot_cuts_the_talk(self):
        beats = table('direction.py', 'BEATS')
        speech = [''] * 22 + [name for name in beats if name.startswith('Hill')]
        rows = timing.windows(BEGIN / 'HillCross.txt')
        self.assertEqual([cue for cue, _, _ in rows], [28, 29, 30, 31, 32])
        timing.fit(rows, speech, HILL, 12)
        for change in ({'HillPie': 4.3}, {'HillHeard': 2.5}, {'HillTruck': 1.7}, {'HillTalk': 1.9}, {'HillTalk': 1.5}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                timing.fit(rows, speech, {**HILL, **change}, 12)

    def test_every_kind_of_driver_reaches_the_end_of_the_hill(self):
        with patch.object(timing, 'seconds', side_effect=length), patch.object(timing, 'simulate'), \
                patch.object(timing, 'river'):
            with patch('builtins.print') as output:
                timing.check(BEGIN, HERE, Path('synthetic'))
        self.assertEqual(len(output.call_args_list), 2 * len(timing.DRIVERS))

    def test_every_kind_of_driver_goes_through_the_river_in_turn(self):
        self.assertEqual(timing.spoken(BEGIN / 'BirthRoad.txt'), [(1, 14), (2, 15), (3, 13)])
        with patch.object(timing, 'seconds', side_effect=length), patch.object(timing, 'simulate'), \
                patch.object(timing, 'last_hill'), patch.object(timing, 'river') as run:
            timing.check(BEGIN, HERE, Path('synthetic'))
        self.assertEqual({c.args[-1] for c in run.call_args_list}, set(timing.RIDERS))
        with patch('builtins.print') as output:
            for call in run.call_args_list:
                with self.subTest(fps=call.args[-2], who=call.args[-1]):
                    timing.river(*call.args)
        self.assertEqual(len(output.call_args_list), 2 * len(timing.RIDERS))
        # A shout that lasts until the river, or a call that reaches the machine, is too long.
        args = next(c.args for c in run.call_args_list if c.args[-1] == 'talks')
        for change in ({'WrenBridge': 14.}, {'WrenGone': 8.}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                timing.river(*args[:3], {**args[3], **change}, *args[4:])

    def desk(self, state, menu=0):
        return timing.execute(self.scripts, 'DeskVoice', state, MenuMode=menu)

    def test_first_light_hands_the_real_beat_to_the_desk(self):
        enter = commands(BEGIN / 'Enter.txt')
        stand = enter.index('if rHere == rVault && player.AuxVarGetFlt "*FCFirstStand" && MenuMode == 0')
        end = enter.index('endif', stand)
        self.assertEqual(enter[end-2:end], ['player.AuxVarErase "*FCFirstStand"',
                                           'player.AuxVarSetFlt "*FCScoreCue" 2'])
        self.assertLess(end, enter.index('let rThing := CompileScript "FCVault/DeskVoice.txt"'))
        for skip, wait in ((False, 14), (True, 2)):
            with self.subTest(skip=skip):
                road = opening.Highway()
                road.tick(action=1)
                road.tick()
                for _ in range(19):
                    road.tick(.1)
                self.assertFalse(road.cues)
                road.tick(.1, use='key' if skip else '')
                if not skip:
                    self.assertEqual(road.cues, [1])
                    road.aux.update({'*FCScoreCue': 0, '*FCScoreVoice': 1})
                    for frame in range(1, 241):
                        road.aux['*FCScoreFrames'] = frame * 4800
                        road.tick(.1)
                    road.aux.update({'*FCScoreVoice': 0, '*FCScoreFrames': 0})
                    road.tick(.1)
                self.assertTrue(road.aux['*FCFirstStand'])
                state = Counter({timing.key(k): v for k, v in road.aux.items()})
                state['temp_FCLSlide'] = 1
                self.desk(state, menu=1)
                for _ in range(wait):
                    self.desk(state)
                    self.assertFalse(state['temp_FCWrenSay'])
                self.desk(state)
                self.assertEqual(state['temp_FCWrenSay'], 1)

    def test_desk_slides_queue_once_and_fall_silent_on_departure(self):
        state = Counter()
        queued = set()
        for slide, cue in ((1, 1), (1, 4), (2, 5), (3, 6), (4, 7), (7, 8)):
            state['temp_FCLSlide'] = slide
            for _ in range(3):
                self.desk(state)
            self.assertEqual(state['temp_FCWrenSay'], cue)
            queued.add(state.pop('temp_FCWrenSay'))
        self.assertEqual(queued, set(range(1, 9)) - OPTIONAL.keys())
        for state in (state, Counter(temp_FCLSlide=1, _FCTripPhase=2),
                      Counter(temp_FCLSlide=1, _FCTripOrigin=1),
                      Counter(temp_FCLSlide=7, temp_FCLMode=1),
                      Counter(temp_FCLSlide=7, temp_FCLInspect=1),
                      Counter(temp_FCLSlide=1, temp_FCWrenVoice=1)):
            for _ in range(4):
                self.desk(state)
            self.assertFalse(state['temp_FCWrenSay'])

    def test_synthetic_effects_need_only_the_directed_voice_headers(self):
        root = Path('synthetic')
        with patch.object(timing, 'seconds', side_effect=length) as duration:
            with patch.object(timing, 'simulate') as run, patch.object(timing, 'last_hill') as hill, \
                    patch.object(timing, 'river') as river:
                timing.check(BEGIN, HERE, root, synthetic_effects=True)
        self.assertCountEqual([call.args[0] for call in duration.call_args_list],
                              [root / 'dispatch' / (stem + '.wav') for stem in table('direction.py', 'BEATS')])
        self.assertEqual((run.call_count, hill.call_count, river.call_count), (4, 12, 14))
        with self.assertRaisesRegex(ValueError, 'Select either'):
            timing.check(BEGIN, HERE, root, effects_dir=root, synthetic_effects=True)

    def test_timing_uses_every_current_take_and_reports_channel_conflicts(self):
        # No fixture files. Exercise both ends of the road using invented
        # durations, including a horn just longer than the impact delay.
        root = Path('synthetic')
        with patch.object(timing, 'seconds', side_effect=length) as duration:
            with patch.object(timing, 'simulate') as run, patch.object(timing, 'last_hill') as hill, \
                    patch.object(timing, 'river') as river:
                timing.check(BEGIN, HERE, root, all_routes=True)
        requests = [call.args[0] for call in duration.call_args_list]
        self.assertEqual(len(requests), 42)
        self.assertEqual({p.stem for p in requests if p.parent == root / 'dispatch'},
                         set(table('direction.py', 'BEATS')))
        self.assertEqual((run.call_count, hill.call_count, river.call_count), (32, 12, 14))
        self.assertEqual({c.args[-4] for c in run.call_args_list}, {2, 4})
        horn, = (c.args for c in run.call_args_list if c.args[-4:] == (2, 2, 60, 0))
        cold, = (c.args for c in run.call_args_list if c.args[-4:] == (4, 1, 24, 3))
        sounds = horn[2]
        lengths = horn[3]
        lengths[sounds[5]] = 1.32
        lengths[sounds[6]] = 2.4
        with patch('builtins.print') as output:
            timing.simulate(*horn)
            timing.simulate(*cold)
        first, second = [call.args[0] for call in output.call_args_list]
        self.assertIn('horn cut 0.24', first)
        self.assertIn('/voice 1.98', first)
        self.assertIn('handoff', second)

    def sound(self, state):
        return timing.execute(self.scripts, 'TripSound', state, iPhase=state['_FCTripPhase'])

    def transmit(self, state, cue):
        self.assertFalse(self.sound(state))
        self.assertEqual(state['temp_FCWrenSay'], cue)
        self.road_cues.add(state['temp_FCWrenSay'])
        step = state['_FCTripRadio']
        self.assertFalse(self.sound(state))  # Written, still waiting for the mixer.
        self.assertEqual(state['temp_FCWrenSay'], cue)
        state['temp_FCWrenSay'] = 0
        state['temp_FCWrenVoice'] = cue
        self.assertFalse(self.sound(state))  # Consumed and still speaking.
        self.assertFalse(state['temp_FCWrenSay'])
        self.assertEqual(state['_FCTripRadio'], step)
        state['temp_FCWrenVoice'] = 0

    def test_the_white_car_and_the_cold_road_each_warning_and_both_answers(self):
        self.road_cues = set()
        for scene, family, button in product((2, 4), range(4), range(2)):
            with self.subTest(scene=scene, family=family, button=button):
                state = Counter(_FCTripScene=scene, _FCTripFamily=family, _FCTripPhase=3,
                                _FCTripLeft=3101, temp_FCRoadLoop=1)
                for cue in ((9, 10) if scene <= 2 else (14,)):
                    self.transmit(state, cue)
                self.assertFalse(self.sound(state))
                self.assertFalse(state['temp_FCWrenSay'])
                state['_FCTripLeft'] = 3100
                warning = (11, 12, 15, 16)[scene - 1] if not family else 18 + family
                self.transmit(state, warning)
                state['_FCTripPhase'] = 4
                self.assertTrue(self.sound(state))
                state['_FCTripLeft'] = (340, 420, 640, 500)[scene - 1]
                timing.execute(self.scripts, 'TripPick', state, iButton=button)
                self.assertEqual(state['_FCTripPhase'], 5)
                effects = []
                for frame in range(82):
                    if state['temp_FCDeskFX']:
                        effects.append(state.pop('temp_FCDeskFX'))
                    if state['_FCTripPhase'] == 6:
                        break
                    if state['_FCTripTime'] < 1.4:
                        self.assertFalse(self.sound(state))
                        self.assertFalse(state['temp_FCWrenSay'])
                    elif state['_FCTripRadio'] == 3:
                        self.transmit(state, 13)
                    timing.execute(self.scripts, 'TripDrive', state, GetSecondsPassed=.05)
                self.assertEqual(state['_FCTripPhase'], 6)
                self.assertFalse(state['temp_FCRoadLoop'])
                expected = [5] if scene == 2 and button else []
                expected.append(2 if scene == 4 else 6)
                self.assertEqual(effects, expected)
                self.assertTrue(self.sound(state))
                timing.execute(self.scripts, 'TripPick', state, iButton=0)
                self.assertEqual(state['_FCTripPhase'], 7)
                if scene > 2:
                    self.transmit(state, 17)
                self.assertTrue(self.sound(state))
                self.assertFalse(state['temp_FCWrenSay'])
        # The bridge is shouted on the river road alone.
        self.assertEqual(self.road_cues, set(range(9, 22)) - OPTIONAL.keys() - {15})


if __name__ == '__main__':
    unittest.main()
