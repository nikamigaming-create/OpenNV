"""Valet Parking without the game: the talk has an answer at every stage, the garage is one floor, and only one script needs the car's mod."""
import re
import struct
import sys
import unittest
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE / 'things'), str(HERE / 'animals'), str(HERE.parent / 'squad')]

import check
import doors
import garage
import talk
import valet
from kit import theirs
from kit.walkable import slopes

SCRIPTS = HERE / 'data/nvse/user_defined_functions/KingTide'
SPEAKER = next(speaker for speaker in talk.SPEAKERS if speaker.form == talk.VALET)


def open_at(stage):
    """What can be said to the valet and by him at a stage."""
    holds = {talk.IS: lambda a, b: a == b, talk.BELOW: lambda a, b: a < b}
    return [line for line in SPEAKER.lines if not line.when or holds[line.when[0]](stage, line.when[1])]


class Talk(unittest.TestCase):
    def test_one_greeting_at_every_stage(self):
        for stage in (0, *(stage for stage, *_ in valet.STAGES)):
            self.assertEqual(len([line for line in open_at(stage) if not line.asked]), 1, stage)

    def test_the_ticket_has_one_answer_while_one_holds_it(self):
        for stage, leads_to in ((0, []), (10, [None]), (15, [20]), (20, []), (35, [])):
            self.assertEqual([line.goes_to for line in open_at(stage) if line.asked == 'I have a ticket.'], leads_to, stage)

    def test_a_tip_is_offered_once_and_costs_what_it_says(self):
        offers = {stage: [line for line in open_at(stage) if line.costs] for stage, *_ in valet.STAGES}
        self.assertEqual([stage for stage, lines in offers.items() if lines], [20])
        self.assertIn(f'[{offers[20][0].costs} caps]', offers[20][0].asked)
        self.assertIn(('RemoveItem', valet.CAPS, offers[20][0].costs), next(calls for stage, _, calls in valet.STAGES if stage == offers[20][0].goes_to))

    def test_no_two_lines_share_a_number(self):
        numbers = [form(number) for number, *_ in talk.spoken() for form in (talk.info, talk.heading)]
        self.assertEqual(len(numbers), len(set(numbers)))

    def test_every_stage_can_be_reached(self):
        self.assertLessEqual({stage for stage, *_ in valet.STAGES}, check.begun(talk.PARKING))


class Garage(unittest.TestCase):
    def test_everything_has_a_record(self):
        for name, *_ in garage.rows(): self.assertTrue(name in garage.WORN or name in theirs.THINGS, name)

    def test_one_floor_from_the_lift_to_the_valet_and_up_to_the_door(self):
        triangles = sum(slopes(garage.floors(), garage.holes()).values(), [])
        beside = defaultdict(list)
        for n, corners in enumerate(triangles):
            for k in range(3): beside[frozenset((corners[k], corners[(k + 1) % 3]))].append(n)
        reached, going = {0}, [0]
        while going:
            corners = triangles[going.pop()]
            for k in range(3):
                for n in beside[frozenset((corners[k], corners[(k + 1) % 3]))]:
                    if n not in reached: reached.add(n), going.append(n)
        self.assertEqual(len(reached), len(triangles))

        def floor_at(x, y):
            def side(a, b): return (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])
            return any(all(side(t[k], t[(k + 1) % 3]) >= 0 for k in range(3)) for t in triangles)
        for x, y in (garage.ARRIVAL[:2], garage.VALET[:2], (garage.BOARD[0] + 70, garage.BOARD[1]), (2700, 490)): self.assertTrue(floor_at(x, y), (x, y))

    def test_the_lane_of_the_car_is_free(self):
        half = 125                                       # of her width, with a hand on each side
        for _, west, south, east, north in garage.holes():
            ahead = east > garage.CAR[0] + 300 and west < garage.DOOR
            self.assertFalse(ahead and north > garage.CAR[1] - half and south < garage.CAR[1] + half, (west, south))

    def test_the_lift_leads_down_and_up(self):
        room, _ = valet.cell(0, 0)
        leads = {form: struct.unpack_from('<I', kept['XTEL'])[0] for _, form, kept in check.read(room) if 'XTEL' in kept}
        self.assertEqual(leads, {doors.LIFT_DOWN: doors.LIFT_UP})


class Scripts(unittest.TestCase):
    def test_only_the_way_out_needs_the_mod_of_the_car(self):
        needs = [path.stem for path in SCRIPTS.glob('*.txt') if re.search(r'(?m)^[^;]*\bDrv[A-Z]', path.read_text())]
        self.assertEqual(needs, ['WayOut'])

    def test_the_scripts_name_the_numbers_of_the_records(self):
        """They find things by number, so a record that moves must not leave them behind."""
        known = {doors.ROOM, doors.LIFT_UP, doors.TICKET, valet.GARAGE, valet.PARKING, valet.CAR_PLACE, valet.WHINE_PLACE, valet.IDLE_PLACE}
        text = (SCRIPTS / 'Parking.txt').read_text()
        self.assertEqual({int(form, 16) for form in re.findall(r'"KingTide\.esp" "(\w+)"', text)}, {form & 0xffffff for form in known})


if __name__ == '__main__': unittest.main()
