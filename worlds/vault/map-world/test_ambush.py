"""Offline checks of the cable, bonnet and driver's view. No game data."""
from collections import Counter
import operator
from pathlib import Path
import re
import struct
import tempfile
import unittest

import numpy as np

import ambush as a
from test_hazards import expression, parse, turn, value


ROOT = Path(__file__).parent
SCRIPT = (ROOT / 'begin/Ambush.txt').read_text('ascii')
LINES = [s.partition(';')[0].strip() for s in SCRIPT.splitlines()]
BEGIN = LINES.index('if iVariant == 1')
LOOP = LINES.index('while iPart < 26')
IMPACT = 1.08
EYE = np.array([0., 0., 161.4])


def statements(lines):
    """Use the actual formulas rather than a second copy of the animation."""
    for line in lines:
        op, _, args = line.partition(' ')
        if not op or line.startswith('let rPiece := BuildRef'):
            continue
        if op == 'let':
            name, method, formula = args.split(' ', 2)
            args = name, method, expression(formula)
        elif op in ('if', 'elseif') and 'rPiece' not in args:
            args = expression(args)
        yield op, args


SETUP = list(statements(LINES[BEGIN:LOOP]))
PART = list(statements(LINES[LOOP + 1:LINES.index('loop')]))


def pose(beat, lane=0, variant=1, enabled=()):
    state = dict(iVariant=variant, fDistance=340., fBeat=beat, fLane=lane)
    visible = set(enabled)
    positions, angles = {}, {}

    def condition(args):
        if args == 'eval IsReference rPiece':
            return True
        if args == 'eval !(rPiece.GetDisabled)':
            return slot in visible
        if args == 'rPiece.GetDisabled':
            return slot not in visible
        return value(args, state)

    def apply(block):
        active, stack = True, []
        for op, args in block:
            if op == 'if':
                take = active and condition(args)
                stack.append((active, take))
                active = take
            elif op in ('else', 'elseif'):
                parent, done = stack.pop()
                active = parent and not done and (op == 'else' or condition(args))
                stack.append((parent, done or active))
            elif op == 'endif':
                active, _ = stack.pop()
            elif not active:
                continue
            elif op == 'let':
                name, method, formula = args
                result = value(formula, state)
                if method != ':=':
                    fn = {'+=': operator.add, '-=': operator.sub, '*=': operator.mul}[method]
                    result = fn(state[name], result)
                state[name] = result
            elif op in ('rPiece.SetAngleEx', 'rPiece.SetPosEx'):
                target = angles if op == 'rPiece.SetAngleEx' else positions
                target[slot] = np.array([state[n] for n in args.split()])
            elif op == 'rPiece.Enable':
                visible.add(slot)
            elif op == 'rPiece.Disable':
                visible.remove(slot)
            else:
                raise AssertionError((op, args))
        assert not stack

    apply(SETUP)
    for slot in range(len(a.SLOTS)):
        assert slot == state['iPart']
        apply(PART)
    assert visible == positions.keys() == angles.keys()
    assert state['iMoved'] == len(visible)
    return {n: (p, turn(angles[n])) for n, p in positions.items()}


def at(frame, n, point):
    xyz, rotation = frame[n]
    return np.asarray(point) @ rotation.T + xyz


def hood(x, y):
    """Analytic red skin from cab.nose in metres, at the FCRoad eye height."""
    t = (x - 38.5) / 43.4
    rise = -.47 - .10 * (y / 70 - 1.1) - .16 * abs(t) ** 2.6 - .05 * np.maximum(0, y / 70 - 2.1) ** 2
    return EYE[2] + 70 * rise


def clearance(points):
    x, y, z = points.T
    on_paint = (-4.9 <= x) & (x <= 81.9) & (71.4 <= y) & (y <= 171.5)
    return np.min(z[on_paint] - hood(x[on_paint], y[on_paint]), initial=np.inf)


def glass(points):
    """Project to the raked windshield. Left pane excludes its gasket and visor."""
    rel = np.asarray(points) - EYE
    x, y, z = rel.T
    depth = 57.19 / (y + .42 * z)
    return (depth * x > -28) & (depth * x < 36) & (depth * z < 13) & (z / y > -.24)


def coverage(frame, models):
    """Upper bound on occluded area, counting overlapping front faces twice."""
    tris = np.vstack([at(frame, n, models[a.SLOTS[n]]) for n in frame if n != 11]) - EYE
    x, y, z = tris.transpose(2, 0, 1)
    side = 57.19 * x / (y + .42 * z)
    keep = ((side.min(1) < 36) & (side.max(1) > -28)
            & ((z / y).min(1) < .252) & ((z / y).max(1) > -.24))
    projected = tris[keep, :, ::2] / tris[keep, :, 1:2]
    left, mid, right = projected.transpose(1, 0, 2)
    dx, dz = (mid - left).T
    ex, ez = (right - left).T
    # The clear left pane spans at least .48 square units on y=1.
    return np.maximum(dx * ez - dz * ex, 0).sum() / (.48 * 2)


class Artwork(unittest.TestCase):
    def test_fresh_output_bounds_and_refs(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            out = Path(folder)
            rows = list(parse(b''.join(a.made(out))))
            forms = dict(rows)
            self.assertEqual(len(rows), len(forms))
            self.assertEqual(Counter(tag for tag, _, _ in forms.values()),
                             {b'STAT': 5, b'LIGH': 1, b'REFR': 26})
            self.assertTrue(all(0x01001A00 <= n < 0x01001A40 for n in forms))
            textures = set()
            for n, (name, make) in enumerate(a.MODELS):
                tag, _, data = forms[a.BASE + n]
                self.assertEqual(tag, b'STAT')
                path = out / 'meshes' / data[b'MODL'].rstrip(b'\0').decode().replace('\\', '/')
                raw = path.read_bytes()
                doc, rebuilt = a.b.nif.check(raw)
                self.assertEqual(len(raw), len(rebuilt))
                self.assertNotIn(b'bhkCollisionObject', raw)
                self.assertIn(b'BSShaderPPLightingProperty', raw)
                textures.update(p.decode().replace('\\', '/') for p in re.findall(rb'textures\\[\w\\]+\.dds', raw))
                low, high = np.reshape(struct.unpack('<6h', data[b'OBND']), (2, 3))
                for shape in doc.roots[0].children:
                    v = np.asarray([(p.x, p.y, p.z) for p in shape.data.vertices])
                    self.assertTrue(np.all((low <= v) & (v <= high)), name)
                for mesh in make().meshes():
                    np.testing.assert_allclose(np.linalg.norm(mesh.n, axis=1), 1., atol=1.e-6)
                    x, y, z = mesh.v[mesh.t].transpose(1, 0, 2)
                    dot = (np.cross(y - x, z - x) * mesh.n[mesh.t].mean(1)).sum(1)
                    self.assertGreater(dot.min(), 0., name)
            self.assertEqual(textures, {p.relative_to(out).as_posix() for p in out.rglob('*.dds')})
            self.assertEqual(len(textures), 4)
            self.assertLess(sum(p.stat().st_size for p in out.rglob('*') if p.is_file()), 500 * 1024)
            for n, name in enumerate(a.SLOTS):
                tag, flags, data = forms[a.FIRST + n]
                self.assertEqual((tag, flags), (b'REFR', 0xC00))
                base, = struct.unpack('<I', data[b'NAME'])
                self.assertEqual(forms[base][2][b'EDID'], ('FCSnare' + name).encode() + b'\0')
            lamp = forms[a.BASE + len(a.MODELS)][2]
            params = struct.unpack('<iI4BIffIf', lamp[b'DATA'])
            self.assertEqual(params[1:5], (99, 255, 156, 57))
            with self.assertRaises(FileExistsError):
                a.made(out)


class Motion(unittest.TestCase):
    def test_staging_clock_replay_and_clear(self):
        self.assertIn('begin function { iVariant, fDistance, fLane, fBeat }', LINES)
        self.assertIn(f'let rPiece := BuildRef iPkg ({a.FIRST & 0xffffff} + iPart)', LINES)
        self.assertNotRegex(SCRIPT, r'\b(iMod|fSin|fCos|GetSecondsPassed|MoveTo|AddItem)\b')
        resting = pose(0)
        self.assertEqual(set(resting), set(range(11)))
        self.assertEqual(set(pose(IMPACT + .12)), set(range(26)))
        self.assertNotIn(11, pose(IMPACT - .01))
        self.assertNotIn(11, pose(IMPACT + .14))
        self.assertEqual(set(pose(4, enabled=range(26))), set(resting))
        for variant in (0, 2, 3, 4):
            self.assertEqual(pose(1.2, variant=variant, enabled=range(26)), {})

    def test_link_lengths_and_bumper_clearance(self):
        for lane in (-90, 0, 90):
            for beat in np.arange(0., 2.2, 1 / 60):
                frame = pose(beat, lane)
                anchor = at(frame, 0, (0, -4.5, 185))
                chain = [frame[n][0] for n in range(1, 11)]
                tips = np.array([at(frame, n, (42, 0, 0)) for n in range(1, 11)])
                np.testing.assert_allclose([anchor, *tips[:-1]], chain, atol=1.e-6)
                np.testing.assert_allclose(np.linalg.norm(tips - chain, axis=1), 42., atol=1.e-6)
                self.assertGreater(tips[:, 2].min(), 2.)
                self.assertLess(tips[:, 1].max(), 312.)  # Bumper starts beyond y=329.
                self.assertGreater(tips[-1, 0] / tips[-1, 1], 1.1)
                self.assertGreater(clearance(np.vstack((tips, chain))), 1.2)
                # The mechanic stands just behind the front bumper, holding
                # the lamp at x94 y316. Neither the steel nor the wire hits him.
                for person in ([76 - lane, 338], [94 - lane, 316]):
                    self.assertGreater(np.linalg.norm(tips[:, :2] - person, axis=1).min(), 34.)

    def test_sheave_contact_and_bounce(self):
        faces = np.vstack([m.v[m.t] for m in a.post().meshes()])
        # Include edges as well as corners. A flange can clip the edge of
        # the hood even when its nearest corner falls outside the bonnet.
        samples = np.vstack([((1 - t) * faces + t * np.roll(faces, 1, axis=1)).reshape(-1, 3)
                             for t in np.arange(0, 1, .125)])
        for lane in (-90, -45, 0, 45, 90):
            frame = pose(IMPACT, lane)
            contact = clearance(at(frame, 0, samples))
            self.assertGreaterEqual(contact, -.02)
            self.assertLess(contact, .12)
            for beat in (1.04, 1.13, 1.35, 1.6, 1.84, 2.15):
                self.assertGreater(clearance(at(pose(beat, lane), 0, samples)), 1.)
            self.assertGreater(at(pose(4, lane), 0, samples)[:, 2].min(), -.1)

    def test_no_windshield_blackout(self):
        models = {name: np.vstack([m.v[m.t] for m in make().meshes()]) for name, make in a.MODELS}
        for lane in (-90, 0, 90):
            occupied = [coverage(pose(t, lane), models) for t in np.arange(0., 2.3, 1 / 60)]
            self.assertLess(max(occupied), .16)
            self.assertLess(occupied[-1], .001)

    def test_drivers_view(self):
        for lane in (-90, 0, 90):
            self.assertTrue(glass(at(pose(0, lane), 0, (0, 0, 185))))
            # The slack section comes up into view, then goes down with the post.
            self.assertFalse(glass(pose(0, lane)[5][0]))
            self.assertTrue(glass(pose(.65, lane)[5][0]))
            self.assertFalse(glass(pose(2.1, lane)[5][0]))
            impacts = [pose(t, lane) for t in np.arange(1.08, 2.25, 1 / 60)]
            for n in range(12, 26):
                points = np.array([p[n][0] for p in impacts if n in p])
                self.assertGreater(np.count_nonzero(glass(points)), 3, n)
                self.assertGreater(points[:, 1].min(), 69., n)
                np.testing.assert_allclose(np.diff(points[:, 2], n=2) * 60 ** 2, -686., atol=1.e-6)


if __name__ == '__main__':
    unittest.main()
