"""A body of the game as a puppet: where its bones are in a pose, and how arms and legs bend so that a hand or a foot is where the scene wants it.

A pose is {bone: (turn, place)} against the parent, as movements.pose reads it from the player's own game; a turn is a quaternion (w, x, y, z).
Whoever stands at the origin faces +y, has x to the right and z up, in the game's units (70 to a metre).
"""
import sys
sys.path[:0] = ['D:/code/OpenNV/local/ring', 'D:/code/OpenNV/local/map-world']
import numpy as np
import build                                                            # opens the way to the vault's modules
from movements import GAME, from_the_game, halfway, opened, pose

SKELETON = GAME + 'skeleton.nif'
ROOT, BODY = b'Bip01', b'Bip01 NonAccum'
LIMBS = {'L arm': (b'Bip01 L UpperArm', b'Bip01 L Forearm', b'Bip01 L Hand'), 'R arm': (b'Bip01 R UpperArm', b'Bip01 R Forearm', b'Bip01 R Hand'),
         'L leg': (b'Bip01 L Thigh', b'Bip01 L Calf', b'Bip01 L Foot'), 'R leg': (b'Bip01 R Thigh', b'Bip01 R Calf', b'Bip01 R Foot')}

def matrix(turn):
    w, x, y, z = turn
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])

def quaternion(m):
    """The turn of a matrix, from whichever of the four parts is largest."""
    parts = np.array([1 + m[0, 0] + m[1, 1] + m[2, 2], 1 + m[0, 0] - m[1, 1] - m[2, 2], 1 - m[0, 0] + m[1, 1] - m[2, 2], 1 - m[0, 0] - m[1, 1] + m[2, 2]])
    k = int(parts.argmax())
    big = np.sqrt(parts[k]) / 2
    wx, wy, wz = m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]
    xy, xz, yz = m[0, 1] + m[1, 0], m[0, 2] + m[2, 0], m[1, 2] + m[2, 1]
    rest = ((None, wx, wy, wz), (wx, None, xy, xz), (wy, xy, None, yz), (wz, xz, yz, None))[k]
    return np.array([big if part is None else part / (4 * big) for part in rest])

def about(axis, degrees):
    half, axis = np.radians(degrees) / 2, np.asarray(axis, float)
    return np.r_[np.cos(half), np.sin(half) * axis / np.linalg.norm(axis)]

def unit(v): return v / np.linalg.norm(v)

def frame(ahead, beside):
    """The turn whose x goes ahead and whose y goes beside, as far as the first allows."""
    x = unit(ahead)
    y = unit(beside - x * (beside @ x))
    return np.stack([x, y, np.cross(x, y)], axis=1)

class Skeleton:
    def __init__(self):
        self.above, self.rest, self.order = {}, {}, []
        self._read(opened(from_the_game({SKELETON})[SKELETON]).roots[0], None)

    def _read(self, node, above):
        name = node.name
        q, t = node.rotation, node.translation
        turn = np.array([[q.m_11, q.m_12, q.m_13], [q.m_21, q.m_22, q.m_23], [q.m_31, q.m_32, q.m_33]]).T
        self.above[name], self.rest[name] = above, (quaternion(turn), np.array([t.x, t.y, t.z]))
        self.order.append(name)
        for child in getattr(node, 'children', []):
            if child: self._read(child, name)

    def held(self, whole, bone):
        turn, place = whole.get(bone, (None, None))
        rest = self.rest[bone]
        return rest[0] if turn is None else turn, rest[1] if place is None else place

    def world(self, whole):
        """{bone: (turn as a matrix, place)} of the whole body."""
        got = {None: (np.eye(3), np.zeros(3))}
        for bone in self.order:
            turn, place = self.held(whole, bone)
            m, at = got[self.above[bone]]
            got[bone] = m @ matrix(turn), at + m @ place
        return got

    def reach(self, whole, limb, target, bends_to, hand=None):
        """Bends a limb so that its end is at ``target``; elbow or knee point towards ``bends_to``. ``hand`` is how the end is turned in the body's
        space, else it keeps its turn. Out of reach, the limb is stretched towards it."""
        upper, lower, end = LIMBS[limb]
        world = self.world(whole)
        above, start = world[self.above[upper]][0], world[upper][1]
        long, short = np.linalg.norm(self.held(whole, lower)[1]), np.linalg.norm(self.held(whole, end)[1])
        way = np.asarray(target, float) - start
        far = np.clip(np.linalg.norm(way), abs(long - short) + .1, long + short - .05)
        bend = -np.arccos(np.clip((far * far - long * long - short * short) / (2 * long * short), -1, 1))
        tip = np.array([long + short * np.cos(bend), short * np.sin(bend), 0])
        joint = np.array([1., 0, 0])                                     # the elbow lies on the bone's own x
        ours, wanted = frame(tip, joint), frame(way, np.asarray(bends_to, float))
        turned = wanted @ ours.T
        hinge = np.array([np.cos(bend / 2), 0, 0, np.sin(bend / 2)])
        last = world[end][0] if hand is None else hand
        whole = dict(whole)
        for bone, turn in ((upper, quaternion(above.T @ turned)), (lower, hinge), (end, quaternion((turned @ matrix(hinge)).T @ last))): whole[bone] = turn, self.held(whole, bone)[1]
        return whole

    def turned(self, whole, bone, axis, degrees):
        """The bone, and all that hangs on it, turned about an axis of the body's space."""
        world = self.world(whole)
        above, now = world[self.above[bone]][0], world[bone][0]
        whole = dict(whole)
        whole[bone] = quaternion(above.T @ matrix(about(axis, degrees)) @ now), self.held(whole, bone)[1]
        return whole

    def moved(self, whole, by):
        """The trunk moved while both feet stay where they are."""
        feet = {limb: self.world(whole)[LIMBS[limb][2]] for limb in ('L leg', 'R leg')}
        turn, place = self.held(whole, BODY)
        whole = {**whole, BODY: (turn, place + np.asarray(by, float))}
        return self.planted(whole, feet)

    def planted(self, whole, feet):
        for limb, (turn, at) in feet.items(): whole = self.reach(whole, limb, at, (0, 1, .15), turn)
        return whole

if __name__ == '__main__':                                              # does a hand arrive where it is sent, and do the feet stay?
    body = Skeleton()
    whole = pose(opened(from_the_game({GAME + 'locomotion\\mtidle.kf'})[GAME + 'locomotion\\mtidle.kf']).roots[0], 0)
    whole[ROOT] = np.array([1., 0, 0, 0]), np.zeros(3)
    stands = body.world(whole)
    for bone in (b'Bip01 Head', b'Bip01 L Hand', b'Bip01 R Hand', b'Bip01 L Foot', b'Bip01 R Foot'): print(bone.decode(), stands[bone][1].round(1))
    chance = np.random.default_rng(1)
    worst = 0
    for _ in range(300):
        side = chance.choice(('L arm', 'R arm'))
        shoulder = stands[LIMBS[side][0]][1]
        target = shoulder + unit(chance.normal(size=3)) * chance.uniform(8, 34)
        bent = body.world(body.reach(whole, side, target, chance.normal(size=3)))
        worst = max(worst, np.linalg.norm(bent[LIMBS[side][2]][1] - target), abs(bent[LIMBS[side][2]][0] - stands[LIMBS[side][2]][0]).max())
    lower = body.world(body.turned(body.moved(whole, (4, 6, -14)), b'Bip01 Spine', (1, 0, 0), -35))
    print('worst miss of a hand', round(worst, 4), 'feet moved', max(np.linalg.norm(lower[f][1] - stands[f][1]) for f in (b'Bip01 L Foot', b'Bip01 R Foot')).round(4), 'head now', lower[b'Bip01 Head'][1].round(1))
