import json
from pathlib import Path
import unittest

import light_views

PLAN = Path(__file__).parents[1] / 'flat-dxvk/light_views.json'


class LightViews(unittest.TestCase):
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
        for bad in ([], [good, good], [{**good, 'name': '../saloon'}], [{**good, 'go': 'quit'}],
                    [{**good, 'colour': 3}], [{**good, 'cast': [dict(who='103DFD', **{'from': [0, 1], 'to': [1, 1]})]}], [{**good, 'door': ['FalloutNV.esm', '146BB8']}], [{'name': 'a', 'go': 'coc A'}], [good] * 25):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                light_views.views(json.dumps(bad))


if __name__ == '__main__':
    unittest.main()
