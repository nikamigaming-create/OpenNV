"""The join of small pieces into blocks: nothing may be lost, moved or mixed."""
import math
import struct
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

import numpy as np

from worlds.classic import blocks, nif
from worlds.crosscountry.records import P, children, group, rec, ref, sub
from worlds.plugin_records import body, fields, records

BRICK, WOOD = nif.Skin('textures\\brick.dds', 'textures\\flat.dds'), nif.Skin('textures\\wood.dds', 'textures\\flat.dds')
GLASS = nif.Skin('textures\\glass.dds', blend=True)
NO_LAMPS = np.empty((0, 4))


def wall(skin, size=100., up=0.):
    """One upright square of two triangles."""
    points = np.array([(0, 0, up), (size, 0, up), (size, 0, up + size), (0, 0, up + size)], 'f4')
    return nif.Mesh(skin, points, np.tile([0, -1, 0], (4, 1)).astype('f4'), points[:, [0, 2]] / size, np.ones((4, 4), 'f4'), np.array([(0, 1, 2), (0, 2, 3)], 'i4'))


def file(*meshes, solid=True):
    """A model as the builder writes it. Its body is its first wall."""
    return nif.static('piece', list(meshes), (meshes[0].v, meshes[0].t) if solid else None)


def triangles(pieces, files):
    """Every triangle of every piece as the game draws it: how it looks, and the rounded corners with their pictures."""
    found = Counter()
    for piece in pieces:
        for mesh in nif.read(files[piece.model]).meshes:
            corners = np.c_[piece.put(mesh.v), piece.along(mesh.n), mesh.uv, mesh.c].round(1) + 0.
            found.update((mesh.skin, tuple(map(tuple, corners[row]))) for row in mesh.t)
    return found


class Joining(unittest.TestCase):
    def setUp(self):
        self.files = {'house': file(wall(BRICK), wall(WOOD, up=100.)), 'shed': file(wall(WOOD)), 'window': file(wall(GLASS), solid=False)}
        self.pieces = [blocks.Piece(number, model, (number * 150., 40. * number, 8.), (0., 0., math.radians(37 * number)), 1 + number / 4)
                       for number, model in enumerate(('house', 'house', 'shed', 'window', 'window'))]
        self.weights = {name: blocks.weigh(raw) for name, raw in self.files.items()}

    def joined(self, pieces):
        meshes, bodies = blocks.joined([(piece, nif.read(self.files[piece.model])) for piece in pieces], (100, 50, 0))
        made = [nif.body_of(*solid, layer) for layer, solid in bodies.items()]
        return nif.still('block', meshes, made[0], more=made[1:])

    def test_no_triangle_is_lost_and_no_materials_are_mixed(self):
        raw = self.joined(self.pieces)
        block = blocks.Piece(9, 'block', (100., 50., 0.), (0., 0., 0.), 1.)
        self.assertEqual(triangles([block], {'block': raw}), triangles(self.pieces, self.files))

    def test_what_looks_alike_is_drawn_once_and_glass_piece_by_piece(self):
        shapes = nif.read(self.joined(self.pieces)).meshes
        skins = {look.skin for raw in self.files.values() for look in nif.read(raw).meshes}
        self.assertEqual(Counter(mesh.skin.blend for mesh in shapes), {False: 2, True: 2})
        self.assertLessEqual({mesh.skin for mesh in shapes}, skins)

    def test_what_stops_people_stays_where_it_was(self):
        corners, faces, materials = nif.read(self.joined(self.pieces)).bodies[nif.STILL['layer']]
        before = [(piece, nif.read(self.files[piece.model]).bodies) for piece in self.pieces]
        want = Counter(tuple(map(tuple, (piece.put(points)[row] - (100, 50, 0)).round(1) + 0.))
                       for piece, held in before for points, rows, _ in held.values() for row in rows)
        self.assertEqual(Counter(tuple(map(tuple, corners[row].round(1) + 0.)) for row in faces), want)
        self.assertEqual(sum(many for many, _ in materials), len(corners))

    def test_bodies_of_two_kinds_stay_apart(self):
        points, rows = wall(BRICK).v.astype('f8'), wall(BRICK).t
        raw = nif.still('block', [wall(BRICK)], nif.body_of(points, rows, ((4, 2),)), more=[nif.body_of(points + 500, rows, ((4, 9),), 26)])
        bodies = nif.read(raw).bodies
        self.assertEqual({layer: held[2] for layer, held in bodies.items()}, {1: ((4, 2),), 26: ((4, 9),)})
        np.testing.assert_allclose(bodies[26][0], points + 500, atol=.01)

    def test_a_block_stays_small(self):
        row = [blocks.Piece(n, 'shed', (n * 400., 0., 0.), (0., 0., 0.), 1.) for n in range(20)]
        for block in blocks.together(row, self.weights, NO_LAMPS):
            places = [piece.spot[0] for piece in block]
            self.assertLessEqual(max(places) + 100 - min(places), blocks.BLOCK)

    def test_a_block_stands_in_its_own_square(self):
        corners = np.array([(3000, 100, 0), (6000, 900, 300)])
        self.assertEqual(blocks.middle(corners, (0, 0)), (4095, 500, 150))
        self.assertEqual(blocks.middle(corners - (9000, 0, 0), (-1, 0)), (-4095, 500, 150))

    def test_lamps_keep_their_number(self):
        """The game lights one shape with only so many lamps, and a street as one shape would be dark between them."""
        row = [blocks.Piece(n, 'shed', (n * 200., 0., 0.), (0., 0., 0.), 1.) for n in range(8)]
        lamps = np.array([(n * 200. + 50, side, 50., 80.) for n in range(8) for side in (-20, 0, 20)])
        most = max(sum(abs(lamp[0] - piece.spot[0] - 50) < 100 for lamp in lamps for piece in block) for block in blocks.together(row, self.weights, lamps))
        self.assertLessEqual(most, blocks.LAMPS_MOST)
        self.assertEqual(len(blocks.together(row, self.weights, NO_LAMPS)), 1)

    def test_a_heavy_model_in_many_places_is_not_copied(self):
        often = Counter(shed=9)
        block = [piece for piece in self.pieces if piece.model == 'shed'] * 3
        memory = self.weights['shed'].memory
        self.assertEqual(blocks.worth(block, self.weights, often, memory - 1), [])
        self.assertEqual(len(blocks.worth(block, self.weights, often, memory)), 3)

    def test_copies_are_made_only_as_far_as_the_goal_asks_and_memory_allows(self):
        squares = {(x, 0): blocks.Square(x, [blocks.Piece(20 * x + n, 'shed', (x * 4096 + n * 150., 0., 0.), (0., 0., 0.), 1.) for n in range(20)], 30) for x in (0, 9)}
        dear = replace(self.weights['shed'], memory=blocks.PRICES[2])
        made = lambda: sum(bool(row) for row in blocks.chosen(squares, {'shed': dear}, NO_LAMPS).values())
        self.assertEqual(made(), 0)
        with mock.patch.object(blocks, 'GOAL', 20):
            self.assertEqual(made(), 2)
            with mock.patch.object(blocks, 'MEMORY_MOST', 0):
                self.assertEqual(made(), 0)


class Plugins(unittest.TestCase):
    """A land of one square with four sheds, one of which a quest asks for."""
    WORLD, CELL, SHED, FIRST = 0x1000800, 0x1000801, 0x1000802, 0x1000900

    def setUp(self):
        things = b''.join(ref(self.FIRST + n, self.SHED, (n * 150., 0, 0)) for n in range(4)) + ref(self.FIRST + 4, self.SHED, (900, 0, 0), extra=sub('XOWN', 7))
        square = rec('CELL', self.CELL, sub('DATA', b'\0') + sub('XCLC', P('<iiI', 0, 0, 0))) + children(self.CELL, 9, things)
        land = rec('WRLD', self.WORLD, sub('EDID', 'Here')) + group(self.WORLD, 1, group(P('<hh', 0, 0), 4, group(P('<hh', 0, 0), 5, square)))
        self.raw = (rec('TES4', 0, sub('HEDR', P('<fII', 1.34, 0, 0xa00)) + sub('MAST', 'FalloutNV.esm')) + group('STAT', 0, rec('STAT', self.SHED, sub('EDID', 'Shed') + sub('MODL', 'FCWorlds\\shed.nif')))
                    + group('SCPT', 0, rec('SCPT', 0x1000950, sub('SCRO', self.FIRST + 1))) + group('WRLD', 0, land))

    def test_only_what_nobody_asks_for_may_be_joined(self):
        models = blocks.still_models(self.raw)
        self.assertEqual(models, {self.SHED: 'meshes\\fcworlds\\shed.nif'})
        with mock.patch.object(blocks.Path, 'glob', return_value=[]):
            named = blocks.asked_for(self.raw, 'nowhere')
        square = blocks.squares_of(self.raw, 'Here', models, named, {self.SHED: 1})[0, 0]
        self.assertEqual([piece.number - self.FIRST for piece in square.pieces], [0, 2, 3])
        self.assertEqual(square.draws, 5)

    def test_the_rest_of_the_plugin_stays_as_it_was(self):
        gone = {self.FIRST, self.FIRST + 2}
        made = blocks.rewritten(self.raw, gone, rec('STAT', 0x1000a00, b''), {self.CELL: ref(self.FIRST, 0x1000a00, (1, 2, 3))})
        said = lambda raw: {(tag, number): bytes(body(raw, flags, at, size)) for tag, number, flags, at, size, _ in records(raw)}
        before, after = said(self.raw), said(made)
        self.assertEqual(dict(fields(after.pop((b'REFR', self.FIRST))))[b'NAME'], struct.pack('<I', 0x1000a00))
        self.assertEqual(after.pop((b'STAT', 0x1000a00)), b'')
        self.assertEqual(after, {key: value for key, value in before.items() if key[1] not in gone})


if __name__ == '__main__':
    unittest.main()
