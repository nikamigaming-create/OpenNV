"""The bones of the flamingo, which part of it follows which, and how it moves. Units of the game.

Each leg has three long parts: a knee that bends ahead and one that bends back, so it folds like a carpenter's rule. Two heads on one
trunk of a neck do not agree: they look at different things, and only strike together.
"""
import numpy as np

from kit import gait
from kit.animal import Bone, Motion, about, times, turned
from kit.posing import Pose, Rig, chain, pulse, wave
from shape import GAPE, GOITRE, HEEL, HINGE_A, HINGE_B, HIP, HOCK, KNEE, NECK_A, NECK_B, OFF_A, OFF_B, up

UNIT = 70.
SHINE = .35, 26.
ROOM = (0, 8, 135), (28, 46, 140)
TRUNK = (up((0, .225, 1.095)), up((0, .352, 1.220)), up((0, .338, 1.360)))                   # both parts of the shared neck, and where it parts
ROW_A = (up(NECK_A[0]), up(NECK_A[2]), up(np.add((0, .265, 1.715), OFF_A)))                   # both parts of each single neck, and the head
ROW_B = (up(NECK_B[0]), up(NECK_B[2]), up(np.add((0, .265, 1.715), OFF_B)))
TRUNKS = 'Bip01 Neck', 'Bip01 Neck1'
HEADS = {'A': ('Bip01 Neck A', 'Bip01 Neck A1', 'Bip01 Head', 'Bip01 Jaw'), 'B': ('Bip01 Neck B', 'Bip01 Neck B1', 'Bip01 Head 2', 'Bip01 Jaw 2')}
SHUT = GAPE - 1.
SIDES = ((-1, 'L'), (1, 'R'))
SIZE = 1.5                                 # shifts of the body were measured on the old, smaller bird


def bones():
    m = lambda p: tuple(UNIT * v for v in p)
    out = [Bone('Bip01', None, (0, 0, 0)), Bone('Bip01 NonAccum', 'Bip01', (0, 0, 0)), Bone('Bip01 Pelvis', 'Bip01 NonAccum', m(up((0, -.16, 1.05))[:3]), m(up((0, .16, 1.07))[:3]), .16 * UNIT, .3),
           Bone('Bip01 Tail', 'Bip01 Pelvis', m(up((0, -.32, 1.025))[:3]), None)]
    for name, above, a, b in zip(TRUNKS, ('Bip01 Pelvis', TRUNKS[0]), TRUNK, TRUNK[1:]): out.append(Bone(name, above, m(a[:3]), m(b[:3]), .055 * UNIT, .6))
    out.append(Bone('Bip01 Goitre', TRUNKS[0], m(GOITRE + (0, -.05, .06)), None))
    for (first, second, head, jaw), row, off, hinge in zip(HEADS.values(), (ROW_A, ROW_B), (OFF_A, OFF_B), (HINGE_A, HINGE_B)):
        out += [Bone(first, TRUNKS[1], m(row[0][:3]), m(row[1][:3]), .034 * UNIT, .6), Bone(second, first, m(row[1][:3]), m(row[2][:3]), .034 * UNIT, .6),
                Bone(head, second, m(row[2][:3]), m(up(np.add((0, .49, 1.70), off))), .042 * UNIT, .4), Bone(jaw, head, m(hinge), None)]
    for side, mark in SIDES:
        p = lambda q: m(np.multiply(q, (side, 1, 1)))
        out += [Bone(f'Bip01 {mark} UpperArm', 'Bip01 Pelvis', p(up((.085, .150, 1.120))[:3]), None), Bone(f'Bip01 {mark} Thigh', 'Bip01 Pelvis', p(HIP), p(KNEE), .036 * UNIT, .7),
                Bone(f'Bip01 {mark} Calf', f'Bip01 {mark} Thigh', p(KNEE), p(HOCK), .026 * UNIT, .7), Bone(f'Bip01 {mark} Shank', f'Bip01 {mark} Calf', p(HOCK), p(HEEL), .024 * UNIT, .7),
                Bone(f'Bip01 {mark} Foot', f'Bip01 {mark} Shank', p(HEEL), p((HEEL[0], .24, .02)), .020 * UNIT, .5)]
    return out


def weights(shape, points):
    """points in metres. Gives the names of the bones and a row of shares for each point."""
    _, w = shape.smooth(points)
    names = [b.name for b in bones()][2:]
    table, column = np.zeros((len(points), len(names))), {n: k for k, n in enumerate(names)}
    limb = {l.name: l for l in shape.limbs}
    nearest = lambda l, p: l.s[np.argmin(((l.at - np.asarray(p[:3])) ** 2).sum(1))]

    def along(name, parts, joints, soft):
        n = shape.index[name]
        for part, share in zip(parts, chain(w.s[n], joints, soft).T): table[:, column[part]] += w.share[n] * share

    along('body', ('Bip01 Tail', 'Bip01 Pelvis'), (0, nearest(limb['body'], up((0, -.32, 1.025)))), .06)
    along('neck', ('Bip01 Pelvis', *TRUNKS), [0, *(nearest(limb['neck'], p) for p in TRUNK[:2])], .08)
    for mark, row in (('A', ROW_A), ('B', ROW_B)):
        first, second, head, jaw = HEADS[mark]
        along(f'neck {mark}', (TRUNKS[1], first, second, head), [0, .012, *(nearest(limb[f'neck {mark}'], p) for p in row[1:])], (.03, .07, .05))
        for name in (f'head {mark}', f'bill {mark}'): table[:, column[head]] += w.share[shape.index[name]]
        hinge = HINGE_A if mark == 'A' else HINGE_B
        firm = np.clip((points[:, 1] - hinge[1] + .015) / .045, 0, 1)
        table[:, column[jaw]] += w.share[shape.index[f'lower {mark}']] * firm
        table[:, column[head]] += w.share[shape.index[f'lower {mark}']] * (1 - firm)
    for side, mark in SIDES:
        table[:, column[f'Bip01 {mark} UpperArm']] += w.share[shape.index[f'wing {mark}']]
        leg = limb[f'leg {mark}']
        parts = tuple(f'Bip01 {mark} {part}' for part in ('Thigh', 'Calf', 'Shank', 'Foot'))
        along(leg.name, ('Bip01 Pelvis', *parts), [0, *(nearest(leg, np.multiply(p, (side, 1, 1))) for p in (HIP, KNEE, HOCK, HEEL))], (.05, .030, .028, .024))
        for name, n in shape.index.items():
            if name.startswith((f'leg {mark} toe', f'leg {mark} web')): table[:, column[f'Bip01 {mark} Foot']] += w.share[n]
    # What hangs in the goitre swings with it.
    sac = np.clip(1.25 - np.linalg.norm(points - np.float32(GOITRE), axis=1) / .115, 0, .8) * np.clip((points[:, 1] - GOITRE[1] + .04) / .06, 0, 1)
    table = table / table.sum(1, keepdims=True) * (1 - sac[:, None])
    table[:, column['Bip01 Goitre']] += sac
    return names, table / table.sum(1, keepdims=True)


RIG = Rig(bones())


def neck(pose, low=0., aside=0., ahead=0., apart=0.):
    """low: degrees the heads sink forward; ahead: how far the S is pulled straight, 0 to 1; apart: degrees the heads lean away from each other."""
    for name, much in zip(TRUNKS, (.50, .30)): pose.turn(name, (1, 0, 0), -low * much)
    for name, much in zip(TRUNKS, (-24, -26)): pose.turn(name, (1, 0, 0), ahead * much)
    pose.turn(TRUNKS[1], (0, 0, 1), aside * .3)
    for way, (first, second, head, _) in zip((-1, 1), HEADS.values()):
        pose.turn(first, (1, 0, 0), 4 * ahead - .20 * low), pose.turn(second, (1, 0, 0), 32 * ahead), pose.turn(head, (1, 0, 0), 16 * ahead)
        pose.turn(first, (0, 1, 0), way * apart), pose.turn(second, (0, 1, 0), -way * apart * .5)
        pose.turn(first, (0, 0, 1), aside * .3), pose.turn(second, (0, 0, 1), aside * .4)


def look(pose, mark, aside=0., down=0., tilt=0.):
    """One head by itself."""
    _, second, head, _ = HEADS[mark]
    pose.turn(second, (0, 0, 1), aside * .45), pose.turn(head, (0, 0, 1), aside * .55)
    pose.turn(second, (1, 0, 0), -down * .4), pose.turn(head, (1, 0, 0), -down * .6), pose.turn(head, (0, 1, 0), tilt)


def bills(pose, one, other=None):
    for (_, _, _, jaw), open_ in zip(HEADS.values(), (one, one if other is None else other)): pose.turn(jaw, (1, 0, 0), SHUT - open_)


def wings(pose, open_):
    """Lifts the folded wings off the body, in degrees."""
    for side, mark in SIDES:
        pose.turn(f'Bip01 {mark} UpperArm', (0, 1, 0), -side * open_ * .55)
        pose.turn(f'Bip01 {mark} UpperArm', (0, 0, 1), -side * open_)


def swing(pose, aside, ahead=0.): pose.turn('Bip01 Goitre', (0, 1, 0), aside), pose.turn('Bip01 Goitre', (1, 0, 0), ahead)


def feet(pose, moved=lambda mark: (0, 0, 0), tip=lambda mark: 0., tuck=lambda mark: 0.):
    """Sets both feet down where they have to be. ``tip``: degrees the toes hang; ``tuck``: degrees the lowest part of the leg is drawn
    back under the body while the foot is in the air.

    The lowest part leans as the foot moves, and the two parts above it find the way to its upper end.
    """
    for side, mark in SIDES:
        thigh, calf, shank, foot = (f'Bip01 {mark} {part}' for part in ('Thigh', 'Calf', 'Shank', 'Foot'))
        at, hip = RIG.at[foot] + moved(mark), pose.world(thigh)[1]
        rest = RIG.at[shank] - RIG.at[foot]
        # Half of the way that a foot is ahead of its hip goes into the lean of the lowest part, so all three joints work.
        lean = np.degrees(np.arctan2(moved(mark)[1] - (hip - RIG.at[thigh])[1], 4.2 * rest[2])) * .9 - tuck(mark)
        upright = about((1, 0, 0), lean)
        joint = at + turned(upright, rest)
        pose.leg(thigh, calf, shank, joint, (0, 1, 0), upright)
        pose.turns[foot] = times(gait.opposite(upright), about((1, 0, 0), -tip(mark)))


def stand(t, seconds=8.):
    """On one leg, the other folded up twice under the belly. One head sleeps and starts up; the other never stops looking."""
    pose = Pose(RIG)
    breath = wave(t, 4)
    pose.shift('Bip01 Pelvis', (8.2 + .5 * breath, 0, -1.6 + .5 * wave(t, 4, 1, .2)))
    pose.turn('Bip01 Pelvis', (0, 1, 0), 1.6 + .8 * wave(t, 8))
    neck(pose, 4 * wave(t, 8), 6 * wave(t, 8, 1, .2), .08 + .06 * wave(t, 8, 1, .3), 3 + 3 * breath)
    look(pose, 'A', pulse(t, (0, 0), (.8, 0), (1.05, 44), (2.6, 44), (2.8, -34), (4.4, -34), (4.6, 12), (6.4, 12), (7, 0), (8, 0)), 6 * breath, pulse(t, (0, 0), (1.2, 0), (1.4, 24), (2.3, 24), (2.5, 0), (8, 0)))
    asleep = pulse(t, (0, 1), (4.5, 1), (4.62, 0), (6.6, 0), (8, 1))
    look(pose, 'B', -30 * asleep + pulse(t, (0, 0), (4.6, 0), (4.8, 40), (5.5, 40), (5.7, -10), (8, 0)), 38 * asleep + 3 * breath, 18 * asleep)
    wings(pose, .8 + .8 * breath)
    swing(pose, 3 * wave(t, 4, 1, .3), 4 * wave(t, 4, 1, .1))
    bills(pose, 0, 5 * (1 - asleep) * (.5 + .5 * wave(t, .5)))
    feet(pose, lambda mark: (0, 0, 0) if mark == 'R' else (6, 6 + .8 * breath, 92 + .8 * breath), lambda mark: 0 if mark == 'R' else 40, lambda mark: 0 if mark == 'R' else 52)
    return pose.done()


def stepping(seconds, speed, planted, lift, sink, stoop=0., open_=0., tucked=34.):
    """The legs unfold one joint after the other and are set down with care. The body hangs almost still between them; the necks draw back with every step."""
    def pose_at(t):
        pose = Pose(RIG)
        side = wave(t, seconds)
        pose.shift('Bip01 Pelvis', (4.2 * side, 0, sink + 1.8 * wave(t, seconds, 2, .1)))
        pose.turn('Bip01 Pelvis', (0, 1, 0), 2.6 * side)
        pose.turn('Bip01 Pelvis', (0, 0, 1), 3 * wave(t, seconds, 1, .25))
        pose.turn('Bip01 Pelvis', (1, 0, 0), -stoop)
        neck(pose, 7 * wave(t, seconds, 2, .15) + stoop * .5, 3 * side, .12 + .12 * wave(t, seconds, 2, .35) + stoop * .02, 2 + 3 * wave(t, seconds, 2, .5))
        look(pose, 'A', 14 * wave(t, seconds, 1, .3) - 8, 5 * wave(t, seconds, 2, .2)), look(pose, 'B', 16 * wave(t, seconds, 1, .75) + 10, 6 * wave(t, seconds, 2, .4))
        swing(pose, 12 * wave(t, seconds, 1, .12), 10 * wave(t, seconds, 2, .3))
        wings(pose, open_ + 2 * wave(t, seconds, 2))
        bills(pose, 2, 5 + 4 * wave(t, seconds, 2))
        moved, tips, tucks = {}, {}, {}
        for mark, first in (('L', .5), ('R', 0.)):
            ahead, high, part = gait.step(t / seconds + first, speed * seconds, lift, planted)
            moved[mark], tips[mark], tucks[mark] = (0, ahead, high), 58 * np.sin(np.pi * part) * (1 - .5 * part), tucked * np.sin(np.pi * part) * (1.3 - .9 * part)
        feet(pose, moved.get, tips.get, tucks.get)
        return pose.done()
    return pose_at


def footfalls(seconds):
    """Where each foot comes down: the game reads its steps from these marks."""
    return {.02: 'Enum: Right', seconds / 2: 'Enum: Left'}


def turning(way):
    seconds, degrees = 1.4, 90

    def pose_at(t):
        pose = Pose(RIG)
        pose.shift('Bip01 Pelvis', (0, 0, -7.))
        neck(pose, 0, way * 34, .05, 4), look(pose, 'B', way * 14 * wave(t, seconds, 2)), swing(pose, -way * 14)
        wings(pose, 3)
        bills(pose, 2)
        moved, tips, tucks = {}, {}, {}
        for mark, first in (('L', 0.), ('R', .5)):
            share, high, part = gait.step(t / (seconds / 2) + first, 1., 26., .56)
            angle = way * np.radians(degrees / 2) * share
            x, y, _ = RIG.at[f'Bip01 {mark} Foot']
            moved[mark] = (x * np.cos(angle) - y * np.sin(angle) - x, x * np.sin(angle) + y * np.cos(angle) - y, high)
            tips[mark], tucks[mark] = 46 * np.sin(np.pi * part), 26 * np.sin(np.pi * part)
        feet(pose, moved.get, tips.get, tucks.get)
        return pose.done()
    return Motion('TurnLeft' if way > 0 else 'TurnRight', seconds, pose_at, turn=way * degrees)


LOW = -46.                                 # so far it sinks on its legs before it strikes: people are far below it


def threaten(t, seconds=2.4):
    """It lowers itself between its knees like a spider, wings half open. The heads weave past each other and clap their bills."""
    pose = Pose(RIG)
    pose.shift('Bip01 Pelvis', (3 * wave(t, seconds), 0, LOW + 2.4 * wave(t, seconds, 2)))
    pose.turn('Bip01 Pelvis', (1, 0, 0), -12)
    weave = np.tanh(2 * wave(t, seconds, 2)) * 26
    neck(pose, 16, 0, .40, 12 + 5 * wave(t, seconds, 2, .3))
    look(pose, 'A', weave, 10 + 8 * wave(t, seconds, 4), 14 * wave(t, seconds, 2, .2)), look(pose, 'B', -weave, 10 + 8 * wave(t, seconds, 4, .5), -16 * wave(t, seconds, 2, .2))
    swing(pose, 9 * wave(t, seconds, 2, .15), 9 * wave(t, seconds, 4, .1))
    wings(pose, 34 + 7 * wave(t, seconds, 4))
    bills(pose, 12 + 10 * wave(t, seconds, 6), 12 + 10 * wave(t, seconds, 6, .5))
    feet(pose)
    return pose.done()


def stab(first, seconds=1.0):
    """The necks coil back and strike down from above. ``first``: the head that leads; with None both come at once, and deeper."""
    def pose_at(t):
        pose = Pose(RIG)
        thrown = pulse(t, (0, 0), (.32, -1), (.46, 1), (.58, .9), (seconds, 0))
        ahead, back = max(0., thrown), max(0., -thrown)
        deep = 1.15 if first is None else 1.
        pose.shift('Bip01 Pelvis', (0, 16 * thrown, LOW - 30 * ahead * deep + 9 * back))
        pose.turn('Bip01 Pelvis', (1, 0, 0), -12 - 26 * ahead * deep + 12 * back)
        neck(pose, 16, 0, .40, 12 * (1 - ahead))
        for name, much in zip(TRUNKS, (-34, -30)): pose.turn(name, (1, 0, 0), much * ahead * deep)
        for name, much in zip(TRUNKS, (24, 14)): pose.turn(name, (1, 0, 0), much * back)
        for mark, (one, two, head, _) in HEADS.items():
            full = 1. if first in (None, mark) else .35
            for name, much in zip((one, two, head), (-26, 26, 30)): pose.turn(name, (1, 0, 0), much * ahead * full)
            for name, much in zip((one, two, head), (-16, -20, -8)): pose.turn(name, (1, 0, 0), much * back * full)
            if full < 1: look(pose, mark, (30 if mark == 'B' else -30) * ahead, -20 * ahead)
        swing(pose, 0, 34 * thrown)
        wings(pose, 34 + 26 * back + 10 * ahead)
        snap = pulse(t, (0, 12), (.32, 34), (.44, 34), (.49, 0), (seconds, 12))
        bills(pose, snap if first != 'B' else 12, snap if first != 'A' else 12)
        feet(pose)
        return pose.done()
    return pose_at


def raise_head(t, seconds=3.):
    """All at once they look up: from feeding with both bills in the water to tall necks, one after the other."""
    pose = Pose(RIG)
    risen = pulse(t, (0, 0), (.9, 0), (1.6, 1), (3, 1))
    late = pulse(t, (0, 0), (1.2, 0), (1.8, 1), (3, 1))
    low = 1 - risen
    pose.shift('Bip01 Pelvis', (0, -10 * low, -4 - 96 * low))
    pose.turn('Bip01 Pelvis', (1, 0, 0), -34 * low)
    for name, much in zip(TRUNKS, (-62, -46)): pose.turn(name, (1, 0, 0), much * low)
    neck(pose, 0, 0, .40 * risen, 6 * risen)
    for mark, share in (('A', risen), ('B', late)):
        one, two, head, _ = HEADS[mark]
        for name, much in zip((one, two, head), (-20, 6, 16)): pose.turn(name, (1, 0, 0), much * (1 - share) + 4 * (1 - share) * wave(t, .6, 1, .5 * (mark == 'B')))
    look(pose, 'B', 24 * late * pulse(t, (0, 0), (2, 0), (2.2, 1), (2.7, 1), (3, 0)))
    swing(pose, 0, 24 * low + 14 * wave(t, 1.) * pulse(t, (0, 0), (1.4, 0), (1.7, 1), (3, 0)))
    wings(pose, 1 + 16 * pulse(t, (0, 0), (1.1, 0), (1.5, 1), (2.3, 0)))
    bills(pose, 8 * low * (.5 + .5 * wave(t, .3)), 8 * (1 - late) * (.5 + .5 * wave(t, .3, 1, .5)))
    feet(pose)
    return pose.done()


def quarrel(t, seconds=3.6):
    """The heads cannot stand each other: one bites the neck of the other, and both shake."""
    pose = Pose(RIG)
    bite = pulse(t, (0, 0), (.7, 0), (.95, 1), (2.3, 1), (2.6, 0), (3.6, 0))
    back = pulse(t, (0, 0), (2.4, 0), (2.65, 1), (3.1, .3), (3.6, 0))
    shake = np.sin(t * 34) * bite * (1 - back)
    pose.shift('Bip01 Pelvis', (5 * shake, 0, -10 * bite - 4 * back))
    pose.turn('Bip01 Pelvis', (0, 1, 0), 3 * shake)
    neck(pose, 0, 6 * shake, .12, 10 * pulse(t, (0, 0), (.5, 1), (.8, 1), (.95, 0), (2.4, 0), (2.7, 1.6), (3.6, 0)))
    look(pose, 'A', -74 * bite + 9 * shake, 26 * bite, 22 * bite), look(pose, 'B', 22 * bite - 60 * back, -22 * bite + 30 * back, -20 * bite + 9 * shake)
    swing(pose, 26 * shake, 10 * bite)
    wings(pose, 26 * bite + 8 * abs(shake) + 16 * back)
    bills(pose, pulse(t, (0, 0), (.6, 26), (.92, 30), (1., 6), (2.2, 6), (2.4, 24), (3.6, 0)), pulse(t, (0, 0), (.9, 0), (1.1, 30), (2.3, 30), (2.62, 34), (2.75, 0), (3.6, 0)))
    feet(pose)
    return pose.done()


def struck(side):
    def pose_at(t):
        pose = Pose(RIG)
        jerk = pulse(t, (0, 0), (.09, 1), (.6, 0))
        pose.shift('Bip01 Pelvis', (side * 9 * jerk, -8 * jerk, -2 - 20 * jerk))
        pose.turn('Bip01 Pelvis', (0, 1, 0), side * 13 * jerk)
        neck(pose, -26 * jerk, side * 36 * jerk, 0, 14 * jerk)
        look(pose, 'B', -side * 30 * jerk, 20 * jerk)
        swing(pose, side * 30 * jerk)
        wings(pose, 40 * jerk)
        bills(pose, 28 * jerk)
        feet(pose)
        return pose.done()
    return Motion('SpecialIdle', .6, pose_at, loops=False)


WALK, RUN = (2.0, 62.), (.92, 250.)        # seconds of a whole stride and units a second


def motions():
    out = {'mtidle.kf': Motion('Idle', 8., stand), 'h2haim.kf': Motion('Aim', 2.4, threaten),
           'locomotion\\mtforward.kf': Motion('Forward', WALK[0], stepping(*WALK, .64, 34., -8.), (0, WALK[1], 0), marks=footfalls(WALK[0])),
           'locomotion\\mtfastforward.kf': Motion('FastForward', RUN[0], stepping(*RUN, .38, 44., -20., 14, 18, 44.), (0, RUN[1], 0), marks=footfalls(RUN[0])),
           'mtturnleft.kf': turning(1), 'mtturnright.kf': turning(-1), 'idleanims\\specialidle_lookup.kf': Motion('SpecialIdle', 3., raise_head, loops=False),
           'idleanims\\specialidle_quarrel.kf': Motion('SpecialIdle', 3.6, quarrel, loops=False),
           'idleanims\\hitreaction_left.kf': struck(-1), 'idleanims\\hitreaction_right.kf': struck(1)}
    for name, group, first in (('h2hattackleft', 'AttackLeft', 'A'), ('h2hattackright', 'AttackRight', 'B'), ('h2hattackpower', 'AttackPower', None)): out[name + '.kf'] = Motion(group, 1., stab(first), loops=False, marks={.47: 'Hit'})

    def rising(t):
        """From standing to the low, wide pose of a fight."""
        share, pose = pulse(t, (0, 0), (.6, 1)), Pose(RIG)
        pose.shift('Bip01 Pelvis', (0, 0, -6 + (LOW + 6) * share)), pose.turn('Bip01 Pelvis', (1, 0, 0), -12 * share)
        neck(pose, 16 * share, 0, .12 + .28 * share, 2 + 10 * share), wings(pose, 34 * share), bills(pose, 12 * share), swing(pose, 0, 12 * share * (1 - share) * 4), feet(pose)
        return pose.done()
    out['h2hequip.kf'] = Motion('Equip', .6, rising, loops=False, marks={.3: 'Attach'})
    out['h2hunequip.kf'] = Motion('Unequip', .6, lambda t: rising(.6 - t), loops=False, marks={.3: 'Detach'})
    return out
