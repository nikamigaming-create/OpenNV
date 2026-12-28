"""The bones of the flamingo, which part of it follows which, and how it moves. Units of the game."""
import numpy as np

from kit import gait
from kit.animal import Bone, Motion, about
from kit.posing import Pose, Rig, chain, pulse, wave
from shape import GAPE, HEEL, HINGE, HIP, KNEE

UNIT = 70.
SHINE = .15, 12.
ROOM = (0, 8, 62), (18, 38, 66)
NECK = ((0, .225, 1.095), (0, .355, 1.240), (0, .285, 1.405), (0, .195, 1.565), (0, .265, 1.715))      # the four parts of the neck and the head
NECKS = ('Bip01 Neck', 'Bip01 Neck1', 'Bip01 Neck2', 'Bip01 Neck3')
SHUT = GAPE - 1.


def bones():
    m = lambda p: tuple(UNIT * v for v in p)
    out = [Bone('Bip01', None, (0, 0, 0)), Bone('Bip01 NonAccum', 'Bip01', (0, 0, 0)), Bone('Bip01 Pelvis', 'Bip01 NonAccum', m((0, -.16, 1.05)), m((0, .16, 1.07)), .105 * UNIT, .3),
           Bone('Bip01 Tail', 'Bip01 Pelvis', m((0, -.32, 1.025)), None)]
    for name, above, a, b in zip(NECKS, ('Bip01 Pelvis', *NECKS), NECK, NECK[1:]): out.append(Bone(name, above, m(a), m(b), .026 * UNIT, .6))
    out += [Bone('Bip01 Head', 'Bip01 Neck3', m(NECK[-1]), m((0, .49, 1.70)), .028 * UNIT, .4), Bone('Bip01 Jaw', 'Bip01 Head', m(HINGE), None)]
    for side, mark in ((-1, 'L'), (1, 'R')):
        p = lambda q: m(np.multiply(q, (side, 1, 1)))
        out += [Bone(f'Bip01 {mark} UpperArm', 'Bip01 Pelvis', p((.085, .150, 1.120)), None), Bone(f'Bip01 {mark} Thigh', 'Bip01 Pelvis', p(HIP), p(KNEE), .022 * UNIT, .7),
                Bone(f'Bip01 {mark} Calf', f'Bip01 {mark} Thigh', p(KNEE), p(HEEL), .016 * UNIT, .7), Bone(f'Bip01 {mark} Foot', f'Bip01 {mark} Calf', p(HEEL), p((.066, .11, .012)), .012 * UNIT, .5)]
    return out


def weights(shape, points):
    """points in metres. Gives the names of the bones and a row of shares for each point."""
    _, w = shape.smooth(points)
    names = [b.name for b in bones()][2:]
    table, column = np.zeros((len(points), len(names))), {n: k for k, n in enumerate(names)}
    limb = {l.name: l for l in shape.limbs}
    nearest = lambda l, p: l.s[np.argmin(((l.at - np.asarray(p)) ** 2).sum(1))]

    def along(name, parts, joints, soft):
        n = shape.index[name]
        for part, share in zip(parts, chain(w.s[n], joints, soft).T): table[:, column[part]] += w.share[n] * share

    along('body', ('Bip01 Tail', 'Bip01 Pelvis'), (0, nearest(limb['body'], (0, -.32, 1.025))), .04)
    along('neck', ('Bip01 Pelvis', *NECKS, 'Bip01 Head'), [0, *(nearest(limb['neck'], p) for p in NECK)], .05)
    for name in ('head', 'bill'): table[:, column['Bip01 Head']] += w.share[shape.index[name]]
    firm = np.clip((points[:, 1] - HINGE[1] + .01) / .03, 0, 1)
    table[:, column['Bip01 Jaw']] += w.share[shape.index['lower']] * firm
    table[:, column['Bip01 Head']] += w.share[shape.index['lower']] * (1 - firm)
    for side, mark in ((-1, 'L'), (1, 'R')):
        table[:, column[f'Bip01 {mark} UpperArm']] += w.share[shape.index[f'wing {mark}']]
        leg = limb[f'leg {mark}']
        along(leg.name, ('Bip01 Pelvis', f'Bip01 {mark} Thigh', f'Bip01 {mark} Calf', f'Bip01 {mark} Foot'), [0, *(nearest(leg, np.multiply(p, (side, 1, 1))) for p in (HIP, KNEE, HEEL))], (.03, .014, .014))
        for name, n in shape.index.items():
            if name.startswith((f'leg {mark} toe', f'leg {mark} web')): table[:, column[f'Bip01 {mark} Foot']] += w.share[n]
    return names, table / table.sum(1, keepdims=True)


RIG = Rig(bones())
SIDES = ((-1, 'L'), (1, 'R'))


def neck(pose, low=0., aside=0., ahead=0.):
    """low: degrees the head sinks forward; ahead: how far the S is pulled straight, 0 to 1."""
    for name, much in zip(NECKS, (.45, .35, .15, .05)): pose.turn(name, (1, 0, 0), -low * much)
    for name, much in zip((*NECKS, 'Bip01 Head'), (-22, -34, 6, 34, 16)): pose.turn(name, (1, 0, 0), ahead * much)
    for name in NECKS[1:]: pose.turn(name, (0, 0, 1), aside / 3)


def bill(pose, open_): pose.turn('Bip01 Jaw', (1, 0, 0), SHUT - open_)


def wings(pose, open_):
    """Lifts the folded wings off the body, in degrees."""
    for side, mark in SIDES:
        pose.turn(f'Bip01 {mark} UpperArm', (0, 1, 0), -side * open_ * .55)
        pose.turn(f'Bip01 {mark} UpperArm', (0, 0, 1), -side * open_)


def feet(pose, moved=lambda mark: (0, 0, 0), tip=lambda mark: 0.):
    for side, mark in SIDES:
        foot = f'Bip01 {mark} Foot'
        pose.leg(f'Bip01 {mark} Thigh', f'Bip01 {mark} Calf', foot, RIG.at[foot] + moved(mark), (0, -1, 0), about((1, 0, 0), -tip(mark)))


def stand(t, seconds=8.):
    """On one leg, the other drawn up under the belly. The neck sways; now and then the head turns all the way round to look."""
    pose = Pose(RIG)
    pose.shift('Bip01 Pelvis', (3.4 + .25 * wave(t, 4), 0, -.5 + .2 * wave(t, 4, 1, .2)))
    pose.turn('Bip01 Pelvis', (0, 1, 0), 1.5 + .6 * wave(t, 8))
    neck(pose, 4 * wave(t, 8), pulse(t, (0, 0), (2, 0), (2.5, 38), (4.2, 38), (4.7, -30), (6, -30), (6.6, 0), (8, 0)), .10 * wave(t, 8, 1, .3))
    pose.turn('Bip01 Head', (0, 1, 0), pulse(t, (0, 0), (2.9, 0), (3.1, 22), (4, 22), (4.2, 0), (8, 0)))
    wings(pose, .8 + .8 * wave(t, 4))
    bill(pose, 0)
    feet(pose, lambda mark: (0, 0, 0) if mark == 'R' else (4.2, 3 + .4 * wave(t, 4), 31 + .4 * wave(t, 4)), lambda mark: 0 if mark == 'R' else 62)
    return pose.done()


def stepping(seconds, speed, planted, lift, sink, stoop=0., open_=0.):
    """The feet are lifted high and set down with care; the neck draws back with every step."""
    def pose_at(t):
        pose = Pose(RIG)
        side = wave(t, seconds)
        pose.shift('Bip01 Pelvis', (1.5 * side, 0, sink + .8 * wave(t, seconds, 2, .1)))
        pose.turn('Bip01 Pelvis', (0, 1, 0), 2.4 * side)
        pose.turn('Bip01 Pelvis', (1, 0, 0), -stoop)
        neck(pose, 5 * wave(t, seconds, 2, .15) + stoop * .5, 2 * side, .10 + .10 * wave(t, seconds, 2, .35) + stoop * .02)
        wings(pose, open_ + 1.5 * wave(t, seconds, 2))
        bill(pose, 0)
        moved, tips = {}, {}
        for mark, first in (('L', .5), ('R', 0.)):
            ahead, up, swing = gait.step(t / seconds + first, speed * seconds, lift, planted)
            moved[mark], tips[mark] = (0, ahead, up), 74 * np.sin(np.pi * swing) * (1 - .5 * swing)
        feet(pose, moved.get, tips.get)
        return pose.done()
    return pose_at


def turning(way):
    seconds, degrees = 1., 90

    def pose_at(t):
        pose = Pose(RIG)
        pose.shift('Bip01 Pelvis', (0, 0, -1.4))
        neck(pose, 0, way * 30)
        wings(pose, 1)
        bill(pose, 0)
        moved, tips = {}, {}
        for mark, first in (('L', 0.), ('R', .5)):
            share, up, swing = gait.step(t / (seconds / 2) + first, 1., 9., .56)
            angle = way * np.radians(degrees / 2) * share
            x, y, _ = RIG.at[f'Bip01 {mark} Foot']
            moved[mark], tips[mark] = (x * np.cos(angle) - y * np.sin(angle) - x, x * np.sin(angle) + y * np.cos(angle) - y, up), 50 * np.sin(np.pi * swing)
        feet(pose, moved.get, tips.get)
        return pose.done()
    return Motion('TurnLeft' if way > 0 else 'TurnRight', seconds, pose_at, turn=way * degrees)


def threaten(t, seconds=2.4):
    """Neck stretched to its full height, wings half open, the head flicking from side to side as they do when they dance."""
    pose = Pose(RIG)
    pose.shift('Bip01 Pelvis', (0, 0, -1.5 + .5 * wave(t, seconds, 4)))
    flick = np.tanh(3 * wave(t, seconds, 2)) * 34
    neck(pose, -8, flick, .55)
    pose.turn('Bip01 Head', (0, 0, 1), flick * .5)
    wings(pose, 24 + 5 * wave(t, seconds, 4))
    bill(pose, 9 + 7 * wave(t, seconds, 8))
    feet(pose)
    return pose.done()


def stab(side, seconds=.95):
    """The neck coils back and strikes down from above."""
    def pose_at(t):
        pose = Pose(RIG)
        thrown = pulse(t, (0, 0), (.30, -1), (.44, 1), (.54, .9), (seconds, 0))
        ahead, back = max(0., thrown), max(0., -thrown)
        pose.shift('Bip01 Pelvis', (0, 7 * thrown, -2 - 3 * ahead))
        pose.turn('Bip01 Pelvis', (1, 0, 0), -16 * ahead + 9 * back)
        for name, much in zip((*NECKS, 'Bip01 Head'), (-52, -44, -6, 40, 32)): pose.turn(name, (1, 0, 0), much * ahead)
        for name, much in zip((*NECKS, 'Bip01 Head'), (26, 12, -22, -18, -6)): pose.turn(name, (1, 0, 0), much * back)
        pose.turn('Bip01 Neck1', (0, 0, 1), side * 14 * thrown)
        wings(pose, 24 + 14 * back)
        bill(pose, pulse(t, (0, 9), (.30, 30), (.42, 30), (.46, 0), (seconds, 9)))
        feet(pose)
        return pose.done()
    return pose_at


def raise_head(t, seconds=3.):
    """All at once they look up: from feeding with the bill in the water to a tall neck."""
    pose = Pose(RIG)
    up = pulse(t, (0, 0), (.9, 0), (1.5, 1), (3, 1))
    for name, much in zip((*NECKS, 'Bip01 Head'), (-72, -62, -22, 24, 6)): pose.turn(name, (1, 0, 0), much * (1 - up))
    neck(pose, 0, 0, .42 * up)
    pose.turn('Bip01 Pelvis', (1, 0, 0), -14 * (1 - up))
    pose.shift('Bip01 Pelvis', (0, 0, -1.5))
    wings(pose, 1 + 9 * pulse(t, (0, 0), (1.1, 0), (1.4, 1), (2.2, 0)))
    bill(pose, 5 * (1 - up) * (.5 + .5 * wave(t, .3)))
    feet(pose)
    return pose.done()


def struck(side):
    def pose_at(t):
        pose = Pose(RIG)
        jerk = pulse(t, (0, 0), (.08, 1), (.5, 0))
        pose.shift('Bip01 Pelvis', (side * 3 * jerk, -3 * jerk, -1 - 4 * jerk))
        pose.turn('Bip01 Pelvis', (0, 1, 0), side * 12 * jerk)
        neck(pose, -26 * jerk, side * 40 * jerk)
        wings(pose, 30 * jerk)
        bill(pose, 26 * jerk)
        feet(pose)
        return pose.done()
    return Motion('SpecialIdle', .5, pose_at, loops=False)


def motions():
    walk, run = 48., 190.
    out = {'mtidle.kf': Motion('Idle', 8., stand), 'h2haim.kf': Motion('Aim', 2.4, threaten),
           'locomotion\\mtforward.kf': Motion('Forward', 1.2, stepping(1.2, walk, .62, 9.5, -1.6), (0, walk, 0)),
           'locomotion\\mtfastforward.kf': Motion('FastForward', .52, stepping(.52, run, .34, 15., -4., 13, 15), (0, run, 0)),
           'mtturnleft.kf': turning(1), 'mtturnright.kf': turning(-1), 'idleanims\\specialidle_lookup.kf': Motion('SpecialIdle', 3., raise_head, loops=False),
           'idleanims\\hitreaction_left.kf': struck(-1), 'idleanims\\hitreaction_right.kf': struck(1)}
    for name, group, side in (('h2hattackleft', 'AttackLeft', 1), ('h2hattackright', 'AttackRight', -1), ('h2hattackpower', 'AttackPower', 0)): out[name + '.kf'] = Motion(group, .95, stab(side), loops=False, marks={.45: 'Hit'})
    still = lambda t: threaten(0) if t >= .4 else stepping(1.2, 0, .62, 0, -1.6, 0, 24 * t / .4)(0)
    out['h2hequip.kf'] = Motion('Equip', .4, still, loops=False, marks={.2: 'Attach'})
    out['h2hunequip.kf'] = Motion('Unequip', .4, lambda t: still(.4 - t), loops=False, marks={.2: 'Detach'})
    return out
