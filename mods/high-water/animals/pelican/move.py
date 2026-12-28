"""The bones of the mad pelican, which part of it follows which, and how it moves. Units of the game.

What has grown on it lives a life of its own on top of every movement: the bag swings, what is in it kicks, the third wing twitches and
the large eye rolls. ``living`` adds that.
"""
from functools import lru_cache

import numpy as np

from kit import gait
from kit.animal import Bone, Motion, about, times, turned
from kit.posing import Pose, Rig, chain, pulse, wave
from extras import PREY_LINE
from shape import ELBOW, EYE, FINGER, GAPE, HEEL, HINGE, HIP, KNEE, SHOULDER, SPARE, WRIST

UNIT = 70.
SHINE = .16, 12.
ROOM = (0, 5, 42), (34, 45, 42)
NECK = ((0, .275, .600), (.008, .290, .740), (.016, .215, .880), (.002, .180, 1.000), (0, .208, 1.110))      # the four parts of the neck and the head
GROUPS = {1: (1.00, .165, .640), 2: (.940, .195, .640), 3: (.880, .213, .640), 4: (.760, .180, .634), 5: (.560, .100, .630), 6: (.300, .100, .618)}
SHUT = GAPE + 7.0                         # degrees up from the model until the bill is closed
SAC = (0, .390, 1.030), (0, .430, .880)      # the bag swings from its rim, and its bottom swings once more
SEEN_THROUGH = 'Bip01 Sac', 'Bip01 Sac1'     # the skin of these bones lets light through
LOAD = 'Load'                             # what it has stolen hangs here, across the bill
FLIGHT = 15.                              # seconds; no crossing lasts longer
OUT, BACK, UP = np.array((1., 0, 0)), np.array((0, -1., 0)), np.array((0, 0, 1.))
FEATHERS = {1: 24, 2: 48, 3: 72, 4: 89, 5: 86, 6: 101}                    # which way each group points, in degrees back from outwards


def bones():
    m = lambda p: tuple(UNIT * v for v in p)
    out = [Bone('Bip01', None, (0, 0, 0)), Bone('Bip01 NonAccum', 'Bip01', (0, 0, 0)),
           Bone('Bip01 Pelvis', 'Bip01 NonAccum', m((0, -.10, .470)), m((0, .24, .550)), .125 * UNIT, .3),
           Bone('Bip01 Tail', 'Bip01 Pelvis', m((0, -.36, .430)), m((0, -.60, .400)), .03 * UNIT, .3)]
    for n, (a, b) in enumerate(zip(NECK, NECK[1:])): out.append(Bone(f'Bip01 Neck{n}' if n else 'Bip01 Neck', out[-1].name if n else 'Bip01 Pelvis', m(a), m(b), .045 * UNIT, .5))
    out += [Bone('Bip01 Head', 'Bip01 Neck3', m(NECK[-1]), m((0, .60, 1.055)), .03 * UNIT, .4), Bone('Bip01 Jaw', 'Bip01 Head', m(HINGE), None), Bone(LOAD, 'Bip01 Head', m((0, .600, 1.046)))]
    out += [Bone('Bip01 Sac', 'Bip01 Jaw', m(SAC[0])), Bone('Bip01 Sac1', 'Bip01 Sac', m(SAC[1])), Bone('Bip01 Eye', 'Bip01 Head', m(EYE))]
    for n, at in enumerate(PREY_LINE[:3]): out.append(Bone(f'Bip01 Prey{n or ""}', f'Bip01 Prey{n - 1 or ""}' if n else 'Bip01 Sac', m(at)))
    for n, at in enumerate(SPARE[1:4]): out.append(Bone(f'Bip01 Spare{n or ""}', f'Bip01 Spare{n - 1 or ""}' if n else 'Bip01 Pelvis', m(at)))
    for side, mark in ((-1, 'L'), (1, 'R')):
        p = lambda q: m(np.multiply(q, (side, 1, 1)))
        out += [Bone(f'Bip01 {mark} UpperArm', 'Bip01 Pelvis', p(SHOULDER), p(ELBOW), .03 * UNIT, 1.), Bone(f'Bip01 {mark} Forearm', f'Bip01 {mark} UpperArm', p(ELBOW), p(WRIST), .025 * UNIT, 1.),
                Bone(f'Bip01 {mark} Hand', f'Bip01 {mark} Forearm', p(WRIST), p(FINGER), .02 * UNIT, 1.)]
        out += [Bone(f'Bip01 {mark} Quill{n}', f"Bip01 {mark} {'Hand' if n < 4 else 'Forearm' if n < 6 else 'UpperArm'}", p(at)) for n, at in GROUPS.items()]
        out += [Bone(f'Bip01 {mark} Thigh', 'Bip01 Pelvis', p(HIP), p(KNEE), .035 * UNIT, .7), Bone(f'Bip01 {mark} Calf', f'Bip01 {mark} Thigh', p(KNEE), p(HEEL), .016 * UNIT, .7),
                Bone(f'Bip01 {mark} Foot', f'Bip01 {mark} Calf', p(HEEL), p((.086, .10, .015)), .014 * UNIT, .5)]
    return out


def weights(shape, points):
    """points in metres. Gives the names of the bones and a row of shares for each point."""
    _, w = shape.smooth(points)
    names = [b.name for b in bones()[2:] if b.name != LOAD]
    table, column = np.zeros((len(points), len(names))), {n: k for k, n in enumerate(names)}
    limb = {l.name: l for l in shape.limbs}
    nearest = lambda l, p: l.s[np.argmin(((l.at - np.asarray(p)) ** 2).sum(1))]

    def along(name, parts, joints, soft):
        n = shape.index[name]
        for part, share in zip(parts, chain(w.s[n], joints, soft).T): table[:, column[part]] += w.share[n] * share

    body, neck = limb['body'], limb['neck']
    along('body', ('Bip01 Tail', 'Bip01 Pelvis'), (0, nearest(body, (0, -.36, .43))), .05)
    along('neck', ('Bip01 Pelvis', 'Bip01 Neck', 'Bip01 Neck1', 'Bip01 Neck2', 'Bip01 Neck3', 'Bip01 Head'), [0, *(nearest(neck, p) for p in NECK)][:6], .045)
    for name in ('head', 'bill'): table[:, column['Bip01 Head']] += w.share[shape.index[name]]
    firm = np.clip((points[:, 1] - HINGE[1]) / .05, 0, 1)
    # The rim of the bag belongs to the bill. The deeper, the more it follows the bones that swing.
    girth = np.maximum(limb['bag'].girth(w.s[shape.index['bag']]), .01)
    deep = np.abs(w.angle[shape.index['bag']]) / np.pi * np.clip(girth / .12, 0, 1)
    loose, low = np.clip((deep - .34) / .22, 0, 1), np.clip((deep - .58) / .30, 0, 1)
    for name, share in (('Bip01 Jaw', 1 - loose), ('Bip01 Sac', loose * (1 - low)), ('Bip01 Sac1', loose * low)): table[:, column[name]] += w.share[shape.index['bag']] * firm * share
    along('spare', ('Bip01 Pelvis', 'Bip01 Spare', 'Bip01 Spare1', 'Bip01 Spare2'), [0, *(nearest(limb['spare'], p) for p in SPARE[1:4])], .030)
    along('spare web', ('Bip01 Pelvis', 'Bip01 Spare', 'Bip01 Spare1', 'Bip01 Spare2'), [0, *(nearest(limb['spare web'], p) for p in ((-.12, -.03, .69), (-.21, -.02, .75), (-.29, -.09, .75)))], .030)
    table[:, column['Bip01 Spare2']] += w.share[shape.index['spare finger']]
    table[:, column['Bip01 Head']] += w.share[shape.index['bag']] * (1 - firm)
    for side, mark in ((-1, 'L'), (1, 'R')):
        at = lambda l, *places: [nearest(limb[l], np.multiply(p, (side, 1, 1))) for p in places]
        arm = ('Bip01 Pelvis', f'Bip01 {mark} UpperArm', f'Bip01 {mark} Forearm', f'Bip01 {mark} Hand')
        along(f'wing {mark}', arm, [0, *at(f'wing {mark}', SHOULDER, ELBOW, WRIST)], .04)
        along(f'wing {mark} skin', arm[:3], [0, *at(f'wing {mark} skin', (.15, .22, .6), (.45, .17, .63))], .07)
        along(f'leg {mark}', ('Bip01 Pelvis', f'Bip01 {mark} Thigh', f'Bip01 {mark} Calf', f'Bip01 {mark} Foot'), [0, *at(f'leg {mark}', HIP, KNEE, HEEL)], .022)
        for name, n in shape.index.items():
            if name.startswith((f'leg {mark} toe', f'leg {mark} web')): table[:, column[f'Bip01 {mark} Foot']] += w.share[n]
    return names, table / table.sum(1, keepdims=True)


RIG = Rig(bones())


def facing(way, above):
    """The three directions of a thing that points along ``way`` with its face along ``above``."""
    way = np.asarray(way, float) / np.linalg.norm(way)
    above = np.asarray(above, float) - way * (way @ np.asarray(above, float))
    above /= np.linalg.norm(above)
    return np.stack([way, above, np.cross(way, above)], 1)


def quaternion(m):
    """Of a turning matrix."""
    w = np.sqrt(max(0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    x, y, z = (np.sqrt(max(0, 1 + a - b - c)) / 2 for a, b, c in ((m[0, 0], m[1, 1], m[2, 2]), (m[1, 1], m[0, 0], m[2, 2]), (m[2, 2], m[0, 0], m[1, 1])))
    return (w, np.copysign(x, m[2, 1] - m[1, 2]), np.copysign(y, m[0, 2] - m[2, 0]), np.copysign(z, m[1, 0] - m[0, 1]))


def halfway(a, b, t):
    """A turn between two turns."""
    a, b = np.asarray(a), np.asarray(b)
    if a @ b < 0: b = -b
    q = a * (1 - t) + b * t
    return tuple(q / np.linalg.norm(q))


# How the wing lies when it is folded: every part points somewhere new, and its upper face looks outwards.
FOLDED = {'UpperArm': ((.10, -.93, -.20), (.80, .10, .55)), 'Forearm': ((-.02, .97, -.10), (.86, 0, .50)), 'Hand': ((.0, -.98, -.16), (.88, 0, .46)),
          1: ((-.06, -.985, -.10), (.80, 0, .60)), 2: ((-.06, -.98, -.13), (.82, 0, .57)), 3: ((-.05, -.975, -.17), (.84, 0, .54)), 4: ((-.06, -.97, -.20), (.86, 0, .50)), 5: ((-.05, -.96, -.24), (.88, 0, .47)), 6: ((-.10, -.985, -.10), (.62, 0, .78))}
PARTS = ('UpperArm', 'Forearm', 'Hand', *(f'Quill{n}' for n in GROUPS))


def resting_way(part):
    if part.startswith('Quill'):
        a = np.radians(FEATHERS[int(part[5:])])
        return np.array((np.cos(a), -np.sin(a), 0))
    return np.subtract(*{'UpperArm': (ELBOW, SHOULDER), 'Forearm': (WRIST, ELBOW), 'Hand': (FINGER, WRIST)}[part])


def folded(part, side):
    """The turn, seen from the body, that folds a part of a wing."""
    way, above = FOLDED[int(part[5:]) if part.startswith('Quill') else part]
    flip = np.array((side, 1, 1.))
    q = quaternion(facing(np.multiply(way, flip), np.multiply(above, flip)) @ facing(resting_way(part) * flip, UP).T)
    return q


FOLD = {(part, side): folded(part, side) for part in PARTS for side in (-1, 1)}
OPEN = (1., 0., 0., 0.)


def wings(pose, closed, stroke=0., bend=0., sweep=0., twist=0.):
    """Both wings. closed: 0 spread, 1 folded. stroke: degrees up at the shoulder; bend: degrees that the outer part hangs behind it."""
    from kit.gait import opposite
    for side, mark in ((-1, 'L'), (1, 'R')):
        up = lambda degrees: about((0, 1, 0), -side * degrees)
        back = about((0, 0, 1), -side * sweep)
        pitch = about((1, 0, 0), twist)
        flying = {'UpperArm': times(up(stroke), times(back, pitch)), 'Forearm': times(up(stroke + bend * .5), times(back, pitch)), 'Hand': times(up(stroke + bend), times(back, pitch))}
        above = {'UpperArm': OPEN}
        world = {}
        for part in PARTS:
            parent = 'UpperArm' if part in ('Forearm', 'Quill6') else 'Forearm' if part in ('Hand', 'Quill4', 'Quill5') else 'Hand' if part.startswith('Quill') else None
            world[part] = halfway(flying.get(part) or flying[parent], FOLD[part, side], closed)
            pose.turns[f'Bip01 {mark} {part}'] = times(opposite(world[parent]), world[part]) if parent else world[part]


def neck(pose, low=0., ahead=0., aside=0.):
    """The bend of the neck. low: degrees that the head goes down and forward; ahead: how far the S is stretched, 0 to 1."""
    for name, much in (('Bip01 Neck', .45), ('Bip01 Neck1', .35), ('Bip01 Neck2', .1), ('Bip01 Neck3', .1)): pose.turn(name, (1, 0, 0), -low * much)
    for name, much in (('Bip01 Neck', -38), ('Bip01 Neck1', -30), ('Bip01 Neck2', 12), ('Bip01 Neck3', 10), ('Bip01 Head', 40)): pose.turn(name, (1, 0, 0), ahead * much)
    for name in ('Bip01 Neck1', 'Bip01 Neck2', 'Bip01 Neck3'): pose.turn(name, (0, 0, 1), aside / 3)


def bill(pose, open_): pose.turn('Bip01 Jaw', (1, 0, 0), SHUT - open_)


def feet(pose, moved=lambda mark: (0, 0, 0), tip=lambda mark: 0.):
    for side, mark in ((-1, 'L'), (1, 'R')):
        foot = f'Bip01 {mark} Foot'
        pose.leg(f'Bip01 {mark} Thigh', f'Bip01 {mark} Calf', foot, RIG.at[foot] + moved(mark), (side * .15, 1, 0), about((1, 0, 0), -tip(mark)))


def stand(t, seconds=6.):
    """Looks about in jerks, one eye at a time, and claps its bill."""
    pose = Pose(RIG)
    pose.shift('Bip01 Pelvis', (.3 * wave(t, seconds), 0, .15 * wave(t, 2)))
    wings(pose, 1)
    aside = pulse(t, (0, 0), (.6, 0), (.75, 34), (1.9, 34), (2.0, -28), (3.3, -28), (3.42, 10), (4.6, 10), (4.75, 0), (6, 0))
    neck(pose, 3 * wave(t, 3), 0, aside)
    pose.turn('Bip01 Head', (0, 1, 0), pulse(t, (0, 0), (2.4, 0), (2.5, 24), (3.2, 24), (3.35, 0), (6, 0)))
    bill(pose, pulse(t, (0, 0), (4.9, 0), (5.0, 13), (5.1, 0), (5.2, 14), (5.3, 0), (5.4, 10), (5.5, 0), (6, 0)))
    pose.turn('Bip01 Tail', (0, 0, 1), pulse(t, (0, 0), (5.5, 0), (5.6, 12), (5.7, -12), (5.8, 8), (5.95, 0)))
    feet(pose)
    return pose.done()


def waddle(seconds, speed, lift, roll, closed, stoop=0.):
    """A heavy bird on short legs: the whole body rolls over the foot that stands."""
    def pose_at(t):
        pose = Pose(RIG)
        side = wave(t, seconds)
        pose.shift('Bip01 Pelvis', (roll * .16 * side, 0, -1.1 + .5 * wave(t, seconds, 2, .1)))
        pose.turn('Bip01 Pelvis', (0, 1, 0), roll * side)
        pose.turn('Bip01 Pelvis', (0, 0, 1), -roll * .8 * wave(t, seconds, 1, .25))
        pose.turn('Bip01 Pelvis', (1, 0, 0), -stoop)
        for name in ('Bip01 Neck', 'Bip01 Neck2'): pose.turn(name, (0, 1, 0), -roll * .5 * side)
        wings(pose, closed, 18 + 26 * wave(t, seconds, 2), -12)
        neck(pose, 4 * wave(t, seconds, 2, .2) + stoop * .4, .35 * (closed < 1))
        bill(pose, 0 if closed == 1 else 16)
        moved, tips = {}, {}
        for mark, first in (('L', .5), ('R', 0.)):
            ahead, up, swing = gait.step(t / seconds + first, speed * seconds, lift, .56)
            moved[mark], tips[mark] = (0, ahead, up), 46 * np.sin(np.pi * swing) * (1 - swing) * 1.5
        feet(pose, moved.get, tips.get)
        return pose.done()
    return pose_at


def tucked(pose, much=1.):
    """In the air the legs trail behind."""
    for side, mark in ((-1, 'L'), (1, 'R')):
        pose.turn(f'Bip01 {mark} Thigh', (1, 0, 0), -48 * much)
        pose.turn(f'Bip01 {mark} Calf', (1, 0, 0), 14 * much)
        pose.turn(f'Bip01 {mark} Foot', (1, 0, 0), -52 * much)


def beat(t, seconds, high=30, low=-26):
    """One stroke of the wings: slow and stiff on the way down, bent and quick on the way up."""
    phase = t / seconds % 1
    down = phase < .56
    x = phase / .56 if down else (phase - .56) / .44
    stroke = high + (low - high) * (.5 - .5 * np.cos(np.pi * x)) if down else low + (high - low) * (.5 - .5 * np.cos(np.pi * x))
    return stroke, (13 if down else -34) * np.sin(np.pi * x), (10 if down else -16) * np.sin(np.pi * x), -stroke


def fly(t):
    """A whole flight without its start and its end: hard beats up from the roof, then gliding with a few lazy beats between."""
    works = max(1 - pulse(t, (0, 0), (1.9, 0), (2.5, 1)), .75 * pulse((t - 2.5) % 4.2, (0, 0), (2.2, 0), (2.6, 1), (3.7, 1), (4.2, 0)) * (t > 2.5))
    pose = Pose(RIG)
    stroke, bend, twist, against = beat(t, .50 if t < 2.5 else .55, 40, -32)
    mixed = lambda beating, gliding: gliding + (beating - gliding) * works
    pose.shift('Bip01 Pelvis', (0, 0, mixed(against * .10, 0)))
    pose.turn('Bip01 Pelvis', (1, 0, 0), 10 + 14 * (1 - pulse(t, (0, 0), (1.6, 0), (2.6, 1))))
    pose.turn('Bip01 Pelvis', (0, 1, 0), 3 * wave(t, 3) * (1 - works))
    wings(pose, 0, mixed(stroke, 5), mixed(bend, -9), 5, mixed(twist, 2))
    neck(pose, -14, .20, 6 * wave(t, 3, 1, .2))
    bill(pose, 0)
    tucked(pose)
    return pose.done()


def leave(t, seconds=.8):
    """Crouches, throws its wings open and jumps."""
    pose = Pose(RIG)
    down = pulse(t, (0, 0), (.28, 1), (.46, -.25), (.8, 0))
    air = pulse(t, (0, 0), (.42, 0), (.8, 1))
    opened = pulse(t, (0, 1), (.10, 1), (.34, 0), (.8, 0))
    pose.shift('Bip01 Pelvis', (0, 0, -6.5 * down))
    pose.turn('Bip01 Pelvis', (1, 0, 0), 12 * air - 14 * down)
    wings(pose, opened, pulse(t, (0, 10), (.34, 44), (.62, -26), (.8, 30)), pulse(t, (0, 0), (.34, -14), (.5, 14), (.8, -10)), 0)
    neck(pose, -14 * air, .20 * air + .5 * max(0., down))
    bill(pose, 0)
    if air < .02: feet(pose)
    else: tucked(pose, air)
    return pose.done()


def arrive(t, seconds=.9):
    """Stands up in the air with its feet ahead, brakes with three short beats, and folds."""
    pose = Pose(RIG)
    air = pulse(t, (0, 1), (.42, 1), (.60, 0), (.9, 0))
    pose.turn('Bip01 Pelvis', (1, 0, 0), 12 * pulse(t, (0, 1), (.2, 0), (.9, 0)) + 34 * pulse(t, (0, 0), (.22, 1), (.42, .8), (.62, 0), (.9, 0)))
    pose.shift('Bip01 Pelvis', (0, 0, -4.5 * pulse(t, (0, 0), (.45, 0), (.60, 1), (.85, 0))))
    wings(pose, pulse(t, (0, 0), (.55, 0), (.85, 1), (.9, 1)), 14 + 22 * np.cos(t / .19 * 2 * np.pi) * (t < .62), -8, -10)
    neck(pose, -14 * air, .20 * air)
    bill(pose, 0)
    if t > .55: feet(pose)
    else:
        for side, mark in ((-1, 'L'), (1, 'R')):
            t_ = pulse(t, (0, 1), (.2, 0), (.6, 0))
            pose.turn(f'Bip01 {mark} Thigh', (1, 0, 0), -48 * t_ + 30 * (1 - t_)), pose.turn(f'Bip01 {mark} Calf', (1, 0, 0), 14 * t_ - 34 * (1 - t_)), pose.turn(f'Bip01 {mark} Foot', (1, 0, 0), -52 * t_ + 12 * (1 - t_))
    return pose.done()


def snatch(t, seconds=.9):
    """Lunges with a stretched neck, scoops with the bag, and throws its head back."""
    pose = Pose(RIG)
    out = pulse(t, (0, 0), (.16, -.35), (.36, 1), (.46, 1), (.72, -.2), (.9, 0))
    pose.shift('Bip01 Pelvis', (0, 5 * out, -1.5 * abs(out)))
    pose.turn('Bip01 Pelvis', (1, 0, 0), -12 * out)
    wings(pose, 1 - .45 * max(0., out), 24, -10)
    neck(pose, 10 * out, max(0., out) * .95 + min(0., out) * .3)
    pose.turn('Bip01 Head', (1, 0, 0), pulse(t, (0, 0), (.46, 0), (.62, 34), (.8, 30), (.9, 0)))
    bill(pose, pulse(t, (0, 0), (.16, 10), (.33, 44), (.42, 40), (.48, 0), (.9, 0)))
    feet(pose)
    return pose.done()


def gulp(t, seconds=3.8):
    """What is in the bag tries to climb out. The bird is dragged about by its own bill, then throws its head up and swallows it back, twice."""
    pose = Pose(RIG)
    dragged = pulse(t, (0, 0), (.35, 1), (1.7, 1), (1.95, 0), (seconds, 0))
    tossed = pulse(t, (0, 0), (1.8, 0), (2.05, 1), (2.25, .55), (2.5, 1), (2.8, .9), (3.3, 0), (seconds, 0))
    tug = dragged * (np.sin(t * 13) + .6 * np.sin(t * 21 + 1))
    pose.shift('Bip01 Pelvis', (1.4 * tug, 3 * dragged - 2.4 * tossed, -2.2 * dragged - 1.2 * tossed))
    pose.turn('Bip01 Pelvis', (0, 1, 0), 4.5 * tug), pose.turn('Bip01 Pelvis', (1, 0, 0), -10 * dragged + 13 * tossed)
    wings(pose, 1 - .30 * dragged - .22 * tossed, 20 + 9 * tug, -10)
    neck(pose, 34 * dragged - 16 * tossed, .30 * dragged + .25 * tossed, 17 * tug)
    pose.turn('Bip01 Head', (0, 1, 0), 14 * tug), pose.turn('Bip01 Head', (1, 0, 0), 46 * tossed - 8 * dragged)
    bill(pose, 20 * dragged + 8 * abs(tug) + pulse(t, (0, 0), (1.9, 0), (2.0, 30), (2.2, 2), (2.35, 30), (2.6, 0), (seconds, 0)))
    pose.turn('Bip01 Tail', (0, 0, 1), 12 * tug + pulse(t, (0, 0), (3.3, 0), (3.4, 14), (3.5, -14), (3.62, 8), (seconds, 0)))
    feet(pose)
    return pose.done()


def turning(way):
    seconds, degrees = .8, 90

    def pose_at(t):
        pose = Pose(RIG)
        pose.shift('Bip01 Pelvis', (0, 0, -1))
        pose.turn('Bip01 Pelvis', (0, 1, 0), 5 * wave(t, seconds, 2))
        wings(pose, 1)
        neck(pose, 0, 0, way * 26)
        bill(pose, 0)
        moved = {}
        for mark, first in (('L', 0.), ('R', .5)):
            share, up, _ = gait.step(t / (seconds / 2) + first, 1., 3., .56)
            angle = way * np.radians(degrees / 2) * share
            x, y, _ = RIG.at[f'Bip01 {mark} Foot']
            moved[mark] = (x * np.cos(angle) - y * np.sin(angle) - x, x * np.sin(angle) + y * np.cos(angle) - y, up)
        feet(pose, moved.get)
        return pose.done()
    return Motion('TurnLeft' if way > 0 else 'TurnRight', seconds, pose_at, turn=way * degrees)


def threaten(t, seconds=2.):
    """Half open wings, bill wide, head weaving."""
    pose = Pose(RIG)
    pose.shift('Bip01 Pelvis', (0, 0, -1.5 + .4 * wave(t, seconds, 2)))
    pose.turn('Bip01 Pelvis', (1, 0, 0), -8)
    wings(pose, .42, 26 + 8 * wave(t, seconds, 2), -10)
    neck(pose, 5, .30 + .12 * wave(t, seconds, 2, .2), 16 * wave(t, seconds))
    bill(pose, 24 + 9 * wave(t, seconds, 4))
    feet(pose)
    return pose.done()


def twitch(t, seconds, seed, busy=.35):
    """Jerks at moments that nobody expects, over before the movement ends: -1 to 1."""
    out = 0.
    for at, long, much, quick in jerks(seconds, seed, busy):
        part = (t - at) / long
        if 0 < part < 1: out += much * np.sin(np.pi * part) * np.sin(part * quick)
    return float(np.clip(out, -1, 1))


@lru_cache(maxsize=None)
def jerks(seconds, seed, busy):
    """(when, how long, how much, how quick) of each of them, the same at every moment that asks."""
    chance, out = np.random.default_rng(seed), []
    for _ in range(max(1, round(seconds * busy * 2))):
        at, long, much = chance.uniform(.08, max(.10, seconds - .55)), chance.uniform(.16, .42), chance.uniform(.4, 1.) * chance.choice((-1, 1))
        out.append((at, min(long, seconds - at), much, chance.uniform(6, 15)))
    return out


def living(pose_at, seconds, swing=1., steps=1, panic=1., held=0.):
    """What grows on it and in it moves by itself. ``swing``: how hard the bag is thrown about, ``steps`` times in this movement;
    ``panic``: how much the prey fights; ``held``: 0 to 1, how far the third wing is stretched out in alarm."""
    slow = max(1, round(seconds / 3))                                      # breaths
    def pose(t):
        here = dict(pose_at(t))
        def add(bone, *turns, shift=(0, 0, 0)):
            q = OPEN
            for axis, degrees in turns: q = times(q, about(axis, degrees))
            here[bone] = q, tuple(float(v) for v in shift)
        kick = twitch(t, seconds, 5, .7) * panic
        side, ahead = 9 * swing * wave(t, seconds, steps, .16), 6 * swing * wave(t, seconds, 2 * steps, .10)
        add('Bip01 Sac', (BACK, side + 5 * kick), (OUT, ahead + 3 * wave(t, seconds, slow, .3)), shift=(0, 0, -.6 * wave(t, seconds, slow)))
        add('Bip01 Sac1', (BACK, 9 * swing * wave(t, seconds, steps, .04) + 13 * kick), (OUT, 7 * swing * wave(t, seconds, 2 * steps, .0) - 9 * abs(kick)), shift=(2.2 * kick, 1.6 * twitch(t, seconds, 6, .7) * panic, -.9 - .9 * wave(t, seconds, slow, .1)))
        quick = max(2, round(seconds * 1.6))
        add('Bip01 Prey', (UP, 16 * wave(t, seconds, quick) + 40 * kick), (OUT, 22 * kick), shift=(1.6 * kick, 1.2 * wave(t, seconds, slow, .4), 2.4 * abs(kick)))
        add('Bip01 Prey1', (UP, -22 * wave(t, seconds, quick, .15) - 46 * kick), (OUT, 14 * wave(t, seconds, quick, .4)))
        add('Bip01 Prey2', (UP, 30 * wave(t, seconds, quick, .3) + 50 * kick), (BACK, 18 * wave(t, seconds, quick, .6)))
        start = twitch(t, seconds, 8, .55)
        add('Bip01 Spare', (BACK, -10 - 30 * held + 16 * start + 5 * wave(t, seconds, slow)), (UP, 14 * start))
        add('Bip01 Spare1', (BACK, 24 - 30 * held - 34 * start + 7 * held * wave(t, seconds, quick * 2)), (UP, 26 * twitch(t, seconds, 9, .55)))
        add('Bip01 Spare2', (BACK, 34 - 46 * held - 52 * twitch(t, seconds, 8, .55) + 10 * held * wave(t, seconds, quick * 2, .2)), (UP, 30 * start))
        look = twitch(t, seconds, 12, .5)
        add('Bip01 Eye', (UP, 16 * look + 7 * wave(t, seconds, slow, .2)), (BACK, 13 * twitch(t, seconds, 13, .5)))
        return here
    return pose


# How the grown things take each movement: how hard the bag swings, how often, how the prey takes it, and the third wing.
TAKES = {'mtidle': (.35, 1, .8, 0.), 'h2haim': (.8, 2, 1., .7), 'mtforward': (1.1, 1, .4, .1), 'mtfastforward': (1.6, 1, .8, .5), 'mtturnleft': (1., 1, .4, .1), 'mtturnright': (1., 1, .4, .1),
         'specialidle_fly': (.5, 14, 1., .4), 'specialidle_gulp': (1.2, 5, 1.6, .9)}


def motions():
    """All of them, alive."""
    from dataclasses import replace
    return {file: replace(m, pose=living(m.pose, m.seconds, *TAKES.get(file.split('\\')[-1][:-3], (1.4, 1, 1., .8)))) for file, m in body_motions().items()}


WALK, RUN = .92, .46                       # seconds of two steps: it is as heavy as a man


def footfalls(seconds): return {.02: 'Enum: Right', seconds / 2: 'Enum: Left'}


def body_motions():
    walk, run = 30., 84.
    ease_in = lambda t: threaten(0) if t >= .4 else {n: (halfway(stand(0).get(n, (OPEN, 0))[0], q, t / .4), tuple(np.multiply(s, t / .4))) for n, (q, s) in threaten(0).items()}
    idle = lambda name, seconds, pose: Motion('SpecialIdle', seconds, pose, loops=False)
    out = {'mtidle.kf': Motion('Idle', 6., stand), 'h2haim.kf': Motion('Aim', 2., threaten),
           'locomotion\\mtforward.kf': Motion('Forward', WALK, waddle(WALK, walk, 3.6, 8, 1), (0, walk, 0), marks=footfalls(WALK)),
           'locomotion\\mtfastforward.kf': Motion('FastForward', RUN, waddle(RUN, run, 4.4, 9, .30, 12), (0, run, 0), marks=footfalls(RUN)),
           'mtturnleft.kf': turning(1), 'mtturnright.kf': turning(-1),
           'idleanims\\specialidle_leave.kf': idle('leave', .8, leave), 'idleanims\\specialidle_arrive.kf': idle('arrive', .9, arrive),
           'idleanims\\specialidle_gulp.kf': idle('gulp', 3.8, gulp),
           'idleanims\\specialidle_fly.kf': Motion('SpecialIdle', FLIGHT, fly, loops=False), 'idleanims\\specialidle_snatch.kf': Motion('SpecialIdle', .9, snatch, loops=False, marks={.42: 'Hit'}),
           'h2hequip.kf': Motion('Equip', .4, ease_in, loops=False, marks={.2: 'Attach'}), 'h2hunequip.kf': Motion('Unequip', .4, lambda t: ease_in(.4 - t), loops=False, marks={.2: 'Detach'})}
    for name, group in (('h2hattackleft', 'AttackLeft'), ('h2hattackright', 'AttackRight'), ('h2hattackpower', 'AttackPower')): out[name + '.kf'] = Motion(group, .9, snatch, loops=False, marks={.42: 'Hit'})
    return out
