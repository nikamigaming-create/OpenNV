"""The bones of the alligator, which part of its skin follows which, and how it moves. Units of the game."""
import numpy as np

from kit import gait
from kit.animal import Bone, Motion, about, times
from kit.posing import Pose, Rig, chain, pulse, wave
from shape import GAPE, HINGE

UNIT = 70.
JOINTS = {'Bip01 Head': (.80, .345), 'Bip01 Neck': (.60, .325), 'Bip01 Spine2': (.40, .315), 'Bip01 Spine1': (.14, .31), 'Bip01 Spine': (-.12, .305),
          'Bip01 Pelvis': (-.40, .295), 'Bip01 Tail1': (-.56, .285), 'Bip01 Tail2': (-.82, .255), 'Bip01 Tail3': (-1.08, .21), 'Bip01 Tail4': (-1.34, .157),
          'Bip01 Tail5': (-1.60, .105), 'Bip01 Tail6': (-1.86, .065)}
FORWARD = ('Bip01 Pelvis', 'Bip01 Spine', 'Bip01 Spine1', 'Bip01 Spine2', 'Bip01 Neck', 'Bip01 Head')
TAIL = tuple(f'Bip01 Tail{n}' for n in range(1, 7))
FRONT = ((.12, .41, .275), (.250, .345, .165), (.258, .425, .048))          # shoulder, elbow, wrist, for the right side
HIND = ((.11, -.395, .285), (.275, -.298, .175), (.266, -.415, .062))       # hip, knee, heel
LOW = -.125 * UNIT                                                           # how far the body sinks when it lies down
SHUT = GAPE + 1.2
SHINE = .55, 28.                                                            # how strongly and how sharply its wet skin shines
ROOM = (0, -28, 20), (22, 125, 22)                                            # the box in which it moves: its middle, and from there to each side


def bones():
    m = lambda p: tuple(UNIT * v for v in p)
    out = [Bone('Bip01', None, (0, 0, 0)), Bone('Bip01 NonAccum', 'Bip01', (0, 0, 0))]
    middle = lambda name: (0, *JOINTS[name])
    ends = {'Bip01 Pelvis': (0, -.16, .305), 'Bip01 Head': (0, 1.24, .345)}
    thick = {'Bip01 Pelvis': .13, 'Bip01 Spine': .15, 'Bip01 Spine1': .15, 'Bip01 Spine2': .13, 'Bip01 Neck': .10, 'Bip01 Head': .055}
    for above, name, after in zip(('Bip01 NonAccum', *FORWARD), FORWARD, (*FORWARD[1:], None)):
        out.append(Bone(name, above, m(middle(name)), m(ends.get(name) or middle(after)), thick[name] * UNIT, .35))
    for n, name in enumerate(TAIL):
        end = middle(TAIL[n + 1]) if n < 5 else (0, -2.12, .04)
        out.append(Bone(name, TAIL[n - 1] if n else 'Bip01 Pelvis', m(middle(name)), m(end), (.11 - .016 * n) * UNIT, .45))
    c, s = np.cos(np.radians(GAPE)), np.sin(np.radians(GAPE))
    out.append(Bone('Bip01 Jaw', 'Bip01 Head', m(HINGE), m(HINGE + (0, .42 * c, -.42 * s)), .035 * UNIT, .3))
    for side, mark in ((-1, 'L'), (1, 'R')):
        for (a, b, c_), names, above, toe in ((FRONT, ('UpperArm', 'Forearm', 'Hand'), 'Bip01 Spine2', .54), (HIND, ('Thigh', 'Calf', 'Foot'), 'Bip01 Pelvis', -.24)):
            a, b, c_ = (np.multiply(p, (side, 1, 1)) for p in (a, b, c_))
            first, second, third = (f'Bip01 {mark} {n}' for n in names)
            out += [Bone(first, above, m(a), m(b), .05 * UNIT, .7), Bone(second, first, m(b), m(c_), .034 * UNIT, .7), Bone(third, second, m(c_), m((side * .27, toe, .02)), .022 * UNIT, .5)]
    return out


def weights(shape, points):
    """points in metres. Gives the names of the bones and a row of shares for each point."""
    _, w = shape.smooth(points)
    names = [b.name for b in bones()][2:]
    table = np.zeros((len(points), len(names)))
    column = {n: k for k, n in enumerate(names)}
    along = (*TAIL[::-1], *FORWARD)
    spine = chain(points[:, 1], [JOINTS[n][0] for n in along], [.07] * 6 + [.09, .10, .10, .08, .06])
    skull, jaw = w.of('skull')[0], w.of('jaw')[0]
    trunk = w.of('back')[0]
    for k, name in enumerate(along): table[:, column[name]] += trunk * spine[:, k]
    table[:, column['Bip01 Head']] += skull
    # The jaw's skin stretches at the corner of the mouth.
    firm = np.clip((points[:, 1] - HINGE[1] + .01) / .07, 0, 1)
    table[:, column['Bip01 Jaw']] += jaw * firm
    table[:, column['Bip01 Head']] += jaw * (1 - firm)
    for l, limb in zip(w.shape.index, w.shape.limbs):
        if not l.startswith(('front', 'hind')): continue
        kind, mark = l.split()[:2]
        parts = [f'Bip01 {mark} {n}' for n in (('UpperArm', 'Forearm', 'Hand') if kind == 'front' else ('Thigh', 'Calf', 'Foot'))]
        n = w.shape.index[l]
        if len(l.split()) > 2: table[:, column[parts[2]]] += w.share[n]; continue
        joints = [limb.s[np.argmin(((limb.at - np.multiply(p, (1 if mark == 'R' else -1, 1, 1))) ** 2).sum(1))] for p in (FRONT if kind == 'front' else HIND)]
        for name, share in zip(parts, chain(w.s[n], joints, .035).T): table[:, column[name]] += w.share[n] * share
    return names, table / table.sum(1, keepdims=True)


RIG = Rig(bones())
LEGS = {(kind, mark): tuple(f'Bip01 {mark} {n}' for n in names) for kind, names in (('front', ('UpperArm', 'Forearm', 'Hand')), ('hind', ('Thigh', 'Calf', 'Foot'))) for mark in 'LR'}
FIRST = {('hind', 'L'): 0., ('front', 'L'): .28, ('hind', 'R'): .5, ('front', 'R'): .78}      # a walking gator puts its feet down in this order


def stand(pose, moved=lambda leg: (0., 0., 0.), feet=lambda leg: None):
    """All four feet where they belong, or moved from there."""
    for leg, (thigh, shin, foot) in LEGS.items():
        side = 1 if leg[1] == 'R' else -1
        bend = (side * .8, -.6 if leg[0] == 'front' else .75, .45)
        pose.leg(thigh, shin, foot, RIG.at[foot] + moved(leg), bend, feet(leg) or (1, 0, 0, 0))


def sway(pose, t, seconds, body, tail, times_=1, late=.11):
    """The bend that runs down the spine to the tip of the tail. ``body`` and ``tail``: degrees at each joint."""
    for n, name in enumerate(TAIL): pose.turn(name, (0, 0, 1), tail * (.55 + .16 * n) * wave(t, seconds, times_, late * (n + 1)))
    for n, name in enumerate(FORWARD[1:]): pose.turn(name, (0, 0, 1), body * wave(t, seconds, times_, .5 - .07 * n))


def breathe(pose, t, seconds, deep=1.):
    pose.turn('Bip01 Spine1', (1, 0, 0), .7 * deep * wave(t, seconds))
    pose.turn('Bip01 Neck', (1, 0, 0), -.9 * deep * wave(t, seconds, 1, .08))


def mouth(pose, open_): pose.turn('Bip01 Jaw', (1, 0, 0), SHUT - open_)


def lie(t):
    """At rest: on its belly, chin just off the ground, the tip of the tail moving."""
    pose = Pose(RIG)
    pose.shift('Bip01 Pelvis', (0, 0, LOW + .35 * wave(t, 6)))
    pose.turn('Bip01 Neck', (1, 0, 0), 3)
    pose.turn('Bip01 Tail1', (1, 0, 0), -5)
    pose.turn('Bip01 Tail3', (1, 0, 0), -4)
    for n, name in enumerate(TAIL): pose.turn(name, (0, 0, 1), 5 + (1.2 + .5 * n) * wave(t, 6, 1, .10 * n))
    breathe(pose, t, 6)
    mouth(pose, .4 + .4 * wave(t, 6, 1, .3))
    stand(pose, lambda leg: ((.035 if leg[1] == 'R' else -.035) * UNIT, (-.03 if leg[0] == 'front' else .02) * UNIT, 0))
    return pose.done()


def ready(t, seconds=3., gape=17., rise=-.035):
    """In a fight: up on its feet, mouth open, the tail lashing slowly."""
    pose = Pose(RIG)
    pose.shift('Bip01 Pelvis', (0, 0, rise * UNIT + .5 * wave(t, seconds, 2)))
    for n, name in enumerate(TAIL): pose.turn(name, (0, 0, 1), (4 + 1.8 * n) * wave(t, seconds, 1, .12 * n))
    pose.turn('Bip01 Spine2', (1, 0, 0), 4)
    pose.turn('Bip01 Neck', (1, 0, 0), 7 + 1.5 * wave(t, seconds, 2, .1))
    pose.turn('Bip01 Head', (1, 0, 0), 4)
    pose.turn('Bip01 Neck', (0, 0, 1), 5 * wave(t, seconds))
    mouth(pose, gape + 3 * wave(t, seconds, 2, .2))
    stand(pose)
    return pose.done()


def stepping(seconds, speed, planted, lift, body, tail, rise, bounce, gape=0., first=FIRST):
    """A walk or a run. The feet on the ground go back as fast as the body goes ahead."""
    def pose_at(t):
        pose = Pose(RIG)
        pose.shift('Bip01 Pelvis', (0, 0, rise * UNIT + bounce * wave(t, seconds, 2, .1)))
        pose.turn('Bip01 Pelvis', (0, 0, 1), -body * 1.4 * wave(t, seconds, 1, .5))
        pose.turn('Bip01 Pelvis', (0, 1, 0), 2.2 * wave(t, seconds, 1, .2))
        sway(pose, t, seconds, body, tail)
        pose.turn('Bip01 Neck', (1, 0, 0), 2 + bounce * .8 * wave(t, seconds, 2, .3))
        mouth(pose, gape)
        moved, feet = {}, {}
        for leg in LEGS:
            ahead, up, swing = gait.step(t / seconds + first[leg], speed * seconds, lift, planted)
            moved[leg] = (0, ahead, up)
            feet[leg] = about((1, 0, 0), -34 * np.sin(np.pi * swing) * (1 - swing) * 1.6 + 14 * np.sin(np.pi * swing) * swing)
        stand(pose, moved.get, feet.get)
        return pose.done()
    return pose_at


def turning(way):
    """On the spot: the feet step round one after the other, the body bends into the turn. ``way``: 1 left, -1 right."""
    seconds, degrees = 1.2, 90

    def pose_at(t):
        pose = Pose(RIG)
        pose.shift('Bip01 Pelvis', (0, 0, -.03 * UNIT))
        for n, name in enumerate(FORWARD[1:5]): pose.turn(name, (0, 0, 1), way * 6)
        for n, name in enumerate(TAIL): pose.turn(name, (0, 0, 1), way * (6 + 2 * wave(t, seconds, 1, .1 * n)))
        mouth(pose, 0)
        moved = {}
        for leg, names in LEGS.items():
            share, up, _ = gait.step(t / (seconds / 2) + FIRST[leg], 1., 3.2, .6)
            angle = way * np.radians(degrees / 2) * share
            x, y, _ = RIG.at[names[2]]
            moved[leg] = (x * np.cos(angle) - y * np.sin(angle) - x, x * np.sin(angle) + y * np.cos(angle) - y, up)
        stand(pose, moved.get)
        return pose.done()
    return Motion('TurnLeft' if way > 0 else 'TurnRight', seconds, pose_at, turn=way * degrees)


def bite(side, seconds, reach_, deep):
    """Draws back, throws the head round to one side with the mouth wide open, and shuts it. ``side``: 1 left, -1 right, 0 ahead."""
    hit = seconds * .46

    def pose_at(t):
        pose = Pose(RIG)
        thrown = pulse(t, (0, 0), (hit * .55, -.45), (hit, 1), (hit * 1.25, .92), (seconds, 0))
        pose.shift('Bip01 Pelvis', (0, reach_ * UNIT * thrown, -.035 * UNIT - deep * abs(thrown)))
        for name, much in (('Bip01 Spine1', 7), ('Bip01 Spine2', 10), ('Bip01 Neck', 15), ('Bip01 Head', 12)): pose.turn(name, (0, 0, 1), side * much * -thrown * (1 if t > hit * .6 else .8))
        for n, name in enumerate(TAIL): pose.turn(name, (0, 0, 1), side * (5 + 2 * n) * thrown + 3 * wave(t, seconds, 1, .1 * n))
        pose.turn('Bip01 Neck', (1, 0, 0), pulse(t, (0, 7), (hit * .55, 15), (hit, 0), (seconds, 7)))
        pose.turn('Bip01 Head', (0, 1, 0), side * 16 * max(0., thrown))
        mouth(pose, pulse(t, (0, 17), (hit * .7, 38), (hit * .97, 34), (hit * 1.06, 0), (hit * 1.5, 0), (seconds, 17)))
        stand(pose, lambda leg: (0, 0, 0))
        return pose.done()
    return pose_at, hit


def death_roll(t):
    """It has something between its teeth, and turns round its own length."""
    pose, seconds = Pose(RIG), 2.4
    pose.shift('Bip01 Pelvis', (0, 0, (-.10 + .10 * np.sin(np.pi * t / seconds)) * UNIT))
    pose.turn('Bip01 Pelvis', (0, 1, 0), pulse(t, (0, 0), (seconds, 720)))
    for n, name in enumerate(TAIL): pose.turn(name, (0, 0, 1), (8 + 3 * n) * wave(t, seconds, 2, .1 * n))
    for name in FORWARD[1:5]: pose.turn(name, (0, 0, 1), 6 * wave(t, seconds, 2, .3))
    for leg, (thigh, shin, foot) in LEGS.items():
        side = 1 if leg[1] == 'R' else -1
        pose.turn(thigh, (0, 0, 1), -side * 55), pose.turn(shin, (0, 0, 1), -side * 20)
    mouth(pose, 6)
    return pose.done()


def swimming(seconds, tail, body, tilt=0., bend=0.):
    """The tail does the work, the legs lie along the body."""
    def pose_at(t):
        pose = Pose(RIG)
        sway(pose, t, seconds, body, tail, late=.13)
        pose.turn('Bip01 Pelvis', (0, 0, 1), body * 1.5 * wave(t, seconds))
        pose.turn('Bip01 Pelvis', (0, 1, 0), 2.5 * wave(t, seconds, 1, .2))
        pose.shift('Bip01 Pelvis', (0, 0, .5 * wave(t, seconds, 2)))
        for name in FORWARD[1:5]: pose.turn(name, (0, 0, 1), bend)
        for name in TAIL[:4]: pose.turn(name, (0, 0, 1), -bend)
        pose.turn('Bip01 Neck', (1, 0, 0), 4 + tilt)
        mouth(pose, 0)
        for leg, (thigh, shin, foot) in LEGS.items():
            side, front = 1 if leg[1] == 'R' else -1, leg[0] == 'front'
            paddle = (3 if seconds < 1.5 else 9) * wave(t, seconds, 1, 0 if (side > 0) == front else .5)
            pose.turn(thigh, (0, 0, 1), -side * ((62 if front else 74) + paddle))
            pose.turn(thigh, (0, 1, 0), side * 16)
            pose.turn(shin, (0, 0, 1), -side * (58 if front else -46))
            pose.turn(foot, (1, 0, 0), -58)
        return pose.done()
    return pose_at


def floating(t):
    """Still in the water, legs hanging, only the eyes and the snout out of it."""
    pose = Pose(RIG)
    pose.turn('Bip01 Pelvis', (1, 0, 0), 5 + wave(t, 5))
    pose.shift('Bip01 Pelvis', (0, 0, 1.2 * wave(t, 5, 1, .2)))
    for n, name in enumerate(TAIL): pose.turn(name, (0, 0, 1), (2 + 1.1 * n) * wave(t, 5, 1, .12 * n))
    for n, name in enumerate(TAIL[:3]): pose.turn(name, (1, 0, 0), 4)
    mouth(pose, 0)
    for leg, (thigh, shin, foot) in LEGS.items():
        side = 1 if leg[1] == 'R' else -1
        pose.turn(thigh, (0, 1, 0), side * (30 + 5 * wave(t, 5, 1, .25 * side)))
        pose.turn(foot, (1, 0, 0), -30)
    return pose.done()


def struck(side):
    """A shot has hit it: the body jerks away from that side."""
    def pose_at(t):
        pose = Pose(RIG)
        jerk = pulse(t, (0, 0), (.09, 1), (.5, 0))
        pose.shift('Bip01 Pelvis', (side * 1.5 * jerk, -2 * jerk, -.05 * UNIT))
        for name in ('Bip01 Spine1', 'Bip01 Spine2', 'Bip01 Neck'): pose.turn(name, (0, 0, 1), side * 9 * jerk)
        pose.turn('Bip01 Head', (1, 0, 0), 14 * jerk)
        for name in TAIL: pose.turn(name, (0, 0, 1), -side * 8 * jerk)
        mouth(pose, 8 + 18 * jerk)
        stand(pose)
        return pose.done()
    return Motion('SpecialIdle', .5, pose_at, loops=False)


def motions():
    walk, run = 52., 215.
    out = {'mtidle.kf': Motion('Idle', 6., lie), 'h2haim.kf': Motion('Aim', 3., ready),
           'locomotion\\mtforward.kf': Motion('Forward', .7, stepping(.7, walk, .62, 4.2, 5, 7, -.04, .35), (0, walk, 0)),
           'locomotion\\mtfastforward.kf': Motion('FastForward', .40, stepping(.40, run, .28, 6., 5, 9, -.065, .8, 9, {('hind', 'L'): 0., ('hind', 'R'): .12, ('front', 'L'): .45, ('front', 'R'): .57}), (0, run, 0)),
           'mtturnleft.kf': turning(1), 'mtturnright.kf': turning(-1),
           'swimmtidle.kf': Motion('Idle', 5., floating), 'swimmtforward.kf': Motion('Forward', 1.8, swimming(1.8, 13, 2.2), (0, 95., 0)),
           'swimmtfastforward.kf': Motion('FastForward', .8, swimming(.8, 17, 3.), (0, 260., 0)),
           'swimmtturnleft.kf': Motion('TurnLeft', 1.8, swimming(1.8, 12, 2, bend=7), turn=90), 'swimmtturnright.kf': Motion('TurnRight', 1.8, swimming(1.8, 12, 2, bend=-7), turn=-90),
           # Old Glory passes the sign once. An animal of that size beats its tail slowly.
           'idleanims\\specialidle_glide.kf': Motion('SpecialIdle', 33.6, swimming(4.2, 8, 1.4, tilt=-2), loops=False),
           'idleanims\\specialidle_deathroll.kf': Motion('SpecialIdle', 2.4, death_roll, loops=False),
           'idleanims\\hitreaction_left.kf': struck(-1), 'idleanims\\hitreaction_right.kf': struck(1)}
    for name, group, side, seconds, far, deep in (('h2hattackleft', 'AttackLeft', 1, .85, .10, .5), ('h2hattackright', 'AttackRight', -1, .85, .10, .5), ('h2hattackpower', 'AttackPower', 0, 1.1, .30, 1.),
                                                 ('h2hattackforwardpower', 'AttackForwardPower', 0, 1.1, .34, 1.)):
        pose, hit = bite(side, seconds, far, deep)
        out[name + '.kf'] = Motion(group, seconds, pose, loops=False, marks={round(hit, 3): 'Hit'})
    calm = lambda t: ready(0, 3., 17 * min(1., t / .5), -.125 + .09 * float(pulse(t, (0, 0), (.5, 1))))
    out['h2hequip.kf'] = Motion('Equip', .5, calm, loops=False, marks={.3: 'Attach'})
    out['h2hunequip.kf'] = Motion('Unequip', .5, lambda t: calm(.5 - t), loops=False, marks={.3: 'Detach'})
    return out
