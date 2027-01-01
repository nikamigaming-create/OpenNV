"""The eight lands come in another order on other trips, and whoever turns back still finds the way they came."""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worlds.crosscountry import gates, runtime
from worlds.crosscountry.gates import GATES, ORDERS, beyond, order


def drive(trip, start):
    """The lands that somebody meets who goes in at one gate and always straight on."""
    met, gate = [], beyond(GATES[start], trip)
    while gate.area not in (0, 9):
        met.append(gate.area)
        ahead = GATES[gate.area * 4 + (gate.idx + 2) % 4]
        gate = beyond(ahead, trip)
    return met, gate.area


class Orders(unittest.TestCase):
    def test_every_trip_meets_every_land_once(self):
        for trip in ORDERS:
            for start, met, end in ((0, order(trip), 9), (1, order(trip), 9), (2, order(trip)[::-1], 0), (3, order(trip)[::-1], 0)):
                self.assertEqual(drive(trip, start), (met, end), (trip, start))
            self.assertEqual((order(trip)[0], order(trip)[-1]), (1, 8))
            self.assertEqual(sorted(order(trip)), list(range(1, 9)))

    def test_no_two_orders_are_the_same(self):
        self.assertEqual(len({tuple(order(trip)) for trip in ORDERS}), len(ORDERS))

    def test_the_scripts_lead_where_the_plan_says(self):
        written = {}
        with mock.patch.object(runtime, 'save', written.__setitem__):
            runtime.generate_gates({'mojave': 'WastelandNV', 'capital': 'Wasteland'})
        for name in ('Cross', 'Wheel'):
            script = written[name]
            self.assertLess(len(script) + script.count('\n'), 24500, name)
            self.assertLess(max(map(len, script.splitlines())), 450, name)
            for gate in GATES:
                part = re.search(rf'let fcSensor := {gate.key}Sensor\n(.*?)(?=let fcSensor|$(?![\s\S]))', script, re.S)[1]
                for trip in ORDERS:
                    there = beyond(gate, trip)
                    leads = self.led(part, trip)
                    self.assertEqual(leads, (there.key, there.area or -1), (name, gate.key, trip))

    def led(self, part, trip):
        ways = re.findall(r'(?:if eval ([^\n]*)\n\s*)?let fcTarget := (\w+)Arrival\n\s*let fcNext := (-?\d+)', part)
        for asks, key, area in ways:
            if 'fcOrder' not in asks or f'fcOrder == {trip}' in asks.split(' || '):
                return key, int(area)


if __name__ == '__main__':
    unittest.main()
