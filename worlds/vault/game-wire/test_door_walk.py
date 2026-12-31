import copy
import unittest

import door_walk as door


def entrance(a, b, inside=40):
    def marker(i, p, target):
        return dict(id=i, target=target, parent=p, base=8, arrival=[100., 200., 300., 0., 0., 0.],
                    pose=[1000., 0., 900., 0., 0., 0.])

    return dict(source=marker(a, 30, b), other=marker(b, inside, a) if b else None)


def graph():
    return {'pairs': [entrance(1, 2), entrance(3, 4), entrance(5, 6, 50), entrance(7, 0)],
            'cells': {'30': dict(world=60), '40': dict(world=0), '50': dict(world=0)},
            'doors': {'8': dict(name='Portal', scripted=False)}, 'worlds': {'60': 'Exterior'}}


def passage():
    rows = [[.02, 0, 140, 200, 300, 0, 1, 0, 0, 0, 0, 1, 0, 30, 60, 0],
            [.42, 0, 140, 200, 300, 0, 1, 0, 0, 1, 0, 1, 0, 30, 60, 0],
            [.44, 0, 140, 200, 300, 0, 1, 0, 0, 2, 1, 0, 1, 30, 60, 0],
            [.96, 0, 100, 200, 300, 0, 1, 0, 0, 3, 1, 0, 0, 40, 0, 0],
            [1.0, 0, 112, 200, 300, 1, 1, 0, 0, 4, 2, 0, 0, 40, 0, 0],
            [1.75, 0, 130, 200, 300, 0, 1, 0, 0, 5, 2, 0, 0, 40, 0, 0]]
    intervals = [20., 400., 20., 520., 40., 750., 16.]
    return rows, intervals


class TestDoor(unittest.TestCase):
    def test_all_physical_leaves_count_and_destinations_first(self):
        links, excluded = door.plan(graph(), 'exterior')
        self.assertEqual([s['id'] for s, _ in links], [1, 5, 3])
        self.assertEqual([s['id'] for s in excluded], [7])
        for damage in ('unknown', 'duplicate', 'oneway'):
            current = graph()
            if damage == 'unknown':
                current['worlds'] = {}
            elif damage == 'duplicate':
                current['pairs'].append(entrance(3, 4))
            else:
                current['pairs'][1]['other']['target'] = 8
            with self.assertRaises(ValueError):
                door.plan(current, 'Exterior')

    def test_time_to_verified_control_includes_loading(self):
        pairs, _ = door.plan(graph(), 'Exterior')
        src, dst = pairs[0]
        rows, values = passage()
        result = door.validate(src, dst, rows, values)
        self.assertEqual((result['arrival_ms'], result['control_ms'], result['worst']), (540., 580., 520.))
        for index, column, value in [(0, 11, 3), (1, 9, 0), (2, 0, .5), (3, 13, 1), (3, 12, 1), (4, 2, 101),
                                      (4, 10, 1), (4, 7, 1), (4, 5, 0), (5, 9, 4), (5, 13, 17)]:
            changed = copy.deepcopy(rows)
            changed[index][column] = value
            with self.subTest(index=index, column=column), self.assertRaises(ValueError):
                door.validate(src, dst, changed, values)
