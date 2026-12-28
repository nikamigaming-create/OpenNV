"""The bones of the gator, which part of its skin follows which, and how it moves. Units of the game.

Its movements are laid over each other. The body walks, bites or waits; over that ``life`` runs through the parts that nobody commands:
the growths beat, the throat fills, the plates rattle, the withered arm swings after the body and twitches. The second head has a mind
of its own and is late, early or busy with something else.
"""
import numpy as np

from kit import gait
from kit.animal import Bone, Motion, about, times
from kit.posing import Pose, Rig, chain, pulse, wave
from shape import BACK, BOILS, CLUSTERS, GAPE, GAPE_2, HEAD, HEAD_2, HINGE, LEGS, NECK_2, PLATES, SPREAD, TAIL_L, TAIL_R, TIPS, TONGUE, upright

UNIT = 70.
SHINE = .60, 32.                                                            # how strongly and how sharply its wet skin shines
ROOM = (0, -30, 60), (70, 200, 75)                                          # the box in which it moves: its middle, and from there to each side

SPINE = {'Bip01 Pelvis': (0, -.90, .72), 'Bip01 Spine': (-.02, -.45, .81), 'Bip01 Spine1': (0, .02, .93), 'Bip01 Spine2': (.02, .48, 1.02),
         'Bip01 Neck': (.06, 1.08, 1.00), 'Bip01 Neck1': (.10, 1.32, .98), 'Bip01 Head': tuple(HEAD.at)}
FORWARD = tuple(SPINE)
TAIL = {'Bip01 Tail1': (0, -1.18, .64), 'Bip01 Tail2': (.01, -1.50, .54), 'Bip01 Tail3': (0, -1.82, .43)}
FORK_R = {f'Bip01 TailR{n + 1}': TAIL_R[k][:3] for n, k in enumerate((1, 2, 3, 4))}
FORK_L = {f'Bip01 TailL{n + 1}': TAIL_L[k][:3] for n, k in enumerate((1, 2, 3))}
LICK = {f'Bip01 Tongue{n + 1}': tuple(HEAD.out(TONGUE[k][:3])) for n, k in enumerate((0, 2, 4))}
OTHER = {'Bip01 Nape1': NECK_2[0][:3], 'Bip01 Nape2': NECK_2[1][:3], 'Bip01 Nape3': NECK_2[2][:3], 'Bip01 Head 2': tuple(HEAD_2.at)}
PARTS = {'front': ('UpperArm', 'Forearm', 'Hand'), 'mid': ('Mid1', 'Mid2', 'Mid3'), 'hind': ('Thigh', 'Calf', 'Foot')}
LIMBS = {name: tuple(f'Bip01 {name[-1]} {part}' for part in PARTS[name.split()[0]]) for name in LEGS}
WALKING = tuple(name for name in LEGS if name != 'mid R')
ABOVE = {'front': 'Bip01 Spine2', 'mid': 'Bip01 Spine1', 'hind': 'Bip01 Pelvis'}
CREST = {'Bip01 Crest1': (0., .90, 'Bip01 Spine2'), 'Bip01 Crest2': (.90, 1.50, 'Bip01 Spine1')}      # plates that rattle: from and to, along the back
HOLDERS = 'Bip01 Spine2', 'Bip01 Spine1', 'Bip01 Spine1', 'Bip01 Spine', 'Bip01 Pelvis'                # what the clusters of growths sit on


def metres(p): return tuple(UNIT * float(v) for v in p)


def cluster(n):
    """The middle of some growths and the way out of the body there."""
    at, out = zip(*(upright(s, r) for (s, r, *_), of in zip(BOILS, CLUSTERS) if of == n))
    out = np.sum(out, axis=0)
    return np.mean(at, axis=0), out / np.linalg.norm(out)


GROWTHS = {f'Bip01 Growth{n + 1}': cluster(n) for n in range(len(HOLDERS))}


def bones():
    out = [Bone('Bip01', None, (0, 0, 0)), Bone('Bip01 NonAccum', 'Bip01', (0, 0, 0))]

    def line(rows, above, end, thick, loose):
        """A chain of bones, each ending where the next begins."""
        names = list(rows)
        for n, name in enumerate(names):
            to = rows[names[n + 1]] if n + 1 < len(names) else end
            out.append(Bone(name, names[n - 1] if n else above, metres(rows[name]), metres(to), thick[n] * UNIT, loose))

    line(SPINE, 'Bip01 NonAccum', HEAD.out((0, 1.24, .345)), (.20, .22, .27, .30, .17, .15, .10), .30)
    line(TAIL, 'Bip01 Pelvis', BACK[-1][:3], (.16, .13, .10), .45)
    line(FORK_R, 'Bip01 Tail3', TAIL_R[-1][:3], (.075, .06, .045, .03), .5)
    line(FORK_L, 'Bip01 Tail3', TAIL_L[-1][:3], (.06, .048, .034), .5)
    line(OTHER, 'Bip01 Spine2', HEAD_2.out((0, 1.12, .34)), (.13, .11, .09, .09), .45)
    c, s = np.cos(np.radians(GAPE)), np.sin(np.radians(GAPE))
    for side, mark in ((1, 'R'), (-1, 'L')):
        hinge = HEAD.out(HINGE + (side * .082, 0, 0))
        out.append(Bone(f'Bip01 Jaw {mark}', 'Bip01 Head', metres(hinge), metres(HEAD.out(HINGE + (side * .14, .42 * c, -.42 * s))), .045 * UNIT, .3))
    line(LICK, 'Bip01 Head', HEAD.out(TIPS['tongue R'][-1][:3]), (.04, .035, .025), .5)
    out.append(Bone('Bip01 Jaw 2', 'Bip01 Head 2', metres(HEAD_2.out(HINGE))))
    out.append(Bone('Bip01 Sac', 'Bip01 Neck1', metres(HEAD.out((0, .72, .27)))))
    for (name, (at, _)), above in zip(GROWTHS.items(), HOLDERS): out.append(Bone(name, above, metres(at)))
    for name, (low, high, above) in CREST.items():
        at = np.mean([upright(p[0], p[1])[0] for p in PLATES if low <= p[0] < high], axis=0)
        out.append(Bone(name, above, metres(at - (0, 0, .05))))
    for leg, names in LIMBS.items():
        hip, knee, heel, root, (a, b, c_, d), *_ = LEGS[leg]
        tip = np.array(root) + (0, .10, 0)
        above = ABOVE[leg.split()[0]]
        for name, at, to, thick, loose in zip(names, (hip, knee, heel), (knee, heel, tip), (a * .8, b * .8, d * .8), (.6, .6, .4)):
            out.append(Bone(name, above, metres(at), metres(to), thick * UNIT, loose))
            above = name
    return out


def weights(shape, points):
    """points in metres. Gives the names of the bones and a row of shares for each point."""
    _, w = shape.smooth(points)
    names = [b.name for b in bones()][2:]
    column, table = {n: k for k, n in enumerate(names)}, np.zeros((len(points), len(names)))

    def give(rows, share):
        for name, part in rows: table[:, column[name]] += share * part

    along = (*reversed(TAIL), *FORWARD)
    level = {**SPINE, **TAIL}
    joints, soft = [level[n][1] for n in along], [.09, .09, .10, .14, .15, .16, .12, .08, .06]
    trunk = lambda y: list(zip(along, chain(y, joints, soft).T))
    y = points[:, 1]
    give(trunk(y), w.of('back')[0] + w.of('neck')[0])
    for name, rows in (('tail R', FORK_R), ('tail L', FORK_L)):
        share, s, *_ = w.of(name)
        limb = shape.limbs[shape.index[name]]
        at = [0.] + [near(limb, p) for p in rows.values()]
        give(zip(('Bip01 Tail3', *rows), chain(s, at, .06).T), share)
    share, s, *_ = w.of('neck 2')
    limb = shape.limbs[shape.index['neck 2']]
    give(zip(OTHER, chain(s, [near(limb, p) for p in OTHER.values()], .06).T), share)
    give([('Bip01 Head', 1.)], w.of('skull')[0] + w.among('horn')), give([('Bip01 Head 2', 1.)], w.of('skull 2')[0])
    # The skin of a jaw stretches at the corner of its mouth.
    for limb_, bone, head, frame in (('jaw R', 'Bip01 Jaw R', 'Bip01 Head', HEAD), ('jaw L', 'Bip01 Jaw L', 'Bip01 Head', HEAD), ('jaw 2', 'Bip01 Jaw 2', 'Bip01 Head 2', HEAD_2)):
        firm = np.clip((frame.home(points.astype('f4'))[:, 1] - HINGE[1] + .01) / .075, 0, 1)
        give([(bone, firm), (head, 1 - firm)], w.of(limb_)[0])
    give([('Bip01 Sac', .72), ('Bip01 Neck1', .28)], w.of('sac')[0])
    share, s, *_ = w.of('tongue')
    limb = shape.limbs[shape.index['tongue']]
    give(zip(LICK, chain(s, [near(limb, p) for p in LICK.values()], .07).T), share)
    for name in TIPS: give([('Bip01 Tongue3', 1.)], w.of(name)[0])
    for n, of in enumerate(CLUSTERS):
        share = w.of(f'boil {n}')[0] + w.among(f'boil {n} ')
        give([(f'Bip01 Growth{of + 1}', .85)], share), give(trunk(y), share * .15)
    for n, (s, round_, *_) in enumerate(PLATES):
        share, base = w.of(f'plate {n}')[0], upright(s, round_)[0][1]
        held = next((name for name, (low, high, _) in CREST.items() if low <= s < high), None)
        give([(held, 1.)] if held else trunk(np.full(len(y), base)), share)
    for name, k in shape.index.items():
        leg = ' '.join(name.split()[:2])
        if leg not in LIMBS: continue
        if ' toe ' in name: table[:, column[LIMBS[leg][2]]] += w.share[k]; continue
        limb = shape.limbs[k]
        give(zip(LIMBS[leg], chain(w.s[k], [near(limb, p) for p in LEGS[leg][:3]], .045 if leg.startswith('mid') else .07).T), w.share[k])
    return names, table / table.sum(1, keepdims=True)


def near(limb, p): return limb.s[np.argmin(((limb.at - np.float32(p)) ** 2).sum(1))]


RIG = Rig(bones())


# ---- what the parts can do ----

def drift(t, seconds, seed, wild=4):
    """A wandering value between about -1 and 1 that comes back to itself: nothing alive repeats a plain wave."""
    chance = np.random.default_rng(seed)
    size = chance.uniform(.5, 1., wild) / np.arange(1, wild + 1) ** .7
    return float((size * np.sin(2 * np.pi * (np.arange(1, wild + 1) * t / seconds + chance.random(wild)))).sum() / size.sum() * 1.4)


def twitch(t, at, much, quick=34., dies=7.):
    """A jerk that rings out."""
    since = t - at
    return much * np.exp(-dies * since) * np.sin(quick * since) if since > 0 else 0.


def quiet(t, seconds):
    """1, and 0 at the end: what still rings then would jump when the movement begins anew."""
    return min(1., 5 * (1 - t / seconds))


def heart(phase):
    """One beat: a strong stroke and a weaker one behind it."""
    phase %= 1.
    return np.exp(-((phase - .14) / .065) ** 2) + .55 * np.exp(-((phase - .36) / .08) ** 2)


def mouth(pose, open_, spread=0., late=0.):
    """The split jaw. ``open_``: how far down, ``spread``: how far its halves stand apart, both in degrees. ``late``: the left half is less far."""
    down = np.radians(GAPE)
    for side, mark in ((1, 'R'), (-1, 'L')):
        less = 1 - late * (side < 0)
        pose.turn(f'Bip01 Jaw {mark}', HEAD.way((0, np.sin(down), np.cos(down))), side * (SPREAD - spread * less))
        pose.turn(f'Bip01 Jaw {mark}', HEAD.way((1, 0, 0)), GAPE + 1 - open_ * less)
    # The tongue is drawn in as the jaw closes.
    for name, much in zip(LICK, (.85, .55, .55)): pose.turn(name, HEAD.way((1, 0, 0)), much * (GAPE - open_))


def second_mouth(pose, open_): pose.turn('Bip01 Jaw 2', HEAD_2.way((1, 0, 0)), GAPE_2 + 1 - open_)


def second(pose, yaw=0., pitch=0., roll=0.):
    """Where the second head looks, in degrees from its place at rest. All of its neck takes part."""
    for name, much in zip(OTHER, (.18, .24, .24, .34)):
        pose.turn(name, (1, 0, 0), pitch * much)
        pose.turn(name, (0, 0, 1), yaw * much)
    pose.turn('Bip01 Head 2', HEAD_2.way((0, 1, 0)), roll)


SNAP = .52                                                                 # seconds that a snap of the second head takes


def own_mind(pose, t, seconds, snaps=(), calm=1., seed=5):
    """The second head: it wanders about, blinks away, and at the times ``snaps`` it bites at something only it can see."""
    yaw, pitch, roll = 15 * calm * drift(t, seconds, seed), 8 * calm * drift(t, seconds, seed + 1), 13 * calm * drift(t, seconds, seed + 2, 3)
    open_ = 7 + 5 * drift(t, seconds, seed + 3)
    for n, at in enumerate(snaps):
        since = (t - at) / SNAP
        if not 0 <= since <= 1: continue
        side = 1 if n % 2 else -1
        thrown = pulse(since, (0, 0), (.28, -.55), (.46, 1), (.62, .85), (1, 0))
        yaw, pitch, roll = yaw + side * 24 * thrown, pitch + 13 * thrown, roll + side * 18 * thrown
        open_ = pulse(since, (0, open_), (.30, 34), (.42, 36), (.48, -1), (.70, -1), (1, open_))
    second(pose, yaw, pitch, roll + quiet(t, seconds) * (twitch(t, .31 * seconds, 7) + twitch(t, .74 * seconds, -5)))
    second_mouth(pose, open_)


def life(pose, t, seconds, beats, breaths, fear=0., rattle=0., seed=20):
    """The parts that nobody commands. ``beats`` and ``breaths``: how many in this movement. ``fear``: how far the throat is blown up. ``rattle``: of the plates."""
    for n, (name, (_, out)) in enumerate(GROWTHS.items()):
        swell = heart(beats * t / seconds - .055 * n) * (1.25 if n in (1, 2) else 1.)
        pose.shift(name, out * UNIT * (.020 * swell - .006))
        pose.turn(name, (1, 0, 0), 2.2 * drift(t, seconds, seed + n))
    breath = wave(t, seconds, breaths)
    pose.shift('Bip01 Sac', HEAD.way((0, .15, -1)) * UNIT * (.016 * breath + .052 * fear + .006 * heart(beats * t / seconds - .1)))
    pose.shift('Bip01 Spine1', (0, 0, .55 * breath))
    pose.turn('Bip01 Spine2', (1, 0, 0), .8 * breath)
    for n, name in enumerate(CREST):
        shake = rattle * np.sin(2 * np.pi * (round(8.5 * seconds) * t / seconds) + 1.9 * n)
        pose.turn(name, (0, 1, 0), 4.2 * shake + .9 * breath)
        pose.turn(name, (1, 0, 0), 2.6 * shake * (1 - 2 * n) - 5. * rattle)
    for n, name in enumerate(LICK):                                       # the tongue feels about
        pose.turn(name, HEAD.way((1, 0, 0)), (3 + 3 * n) * drift(t - .05 * n * seconds, seconds, seed + 9))
        pose.turn(name, HEAD.way((0, 0, 1)), (5 + 4 * n) * drift(t - .06 * n * seconds, seconds, seed + 10))
    # The withered arm hangs, follows late, and jerks.
    first, middle, hand = LIMBS['mid R']
    jerk = quiet(t, seconds) * (twitch(t, .18 * seconds, 15) + twitch(t, .22 * seconds, 9, 47) + twitch(t, .63 * seconds, 12, 41))
    pose.turn(first, (1, 0, 0), 9 * drift(t, seconds, seed + 7) + .5 * jerk)
    pose.turn(middle, (1, 0, 0), -12 * drift(t - .05 * seconds, seconds, seed + 7) + jerk)
    pose.turn(hand, (1, 0, 0), 14 * drift(t - .10 * seconds, seconds, seed + 7) - 1.4 * jerk)


def tails(pose, t, seconds, much, times_=1, late=.10, lift=0., bend=0.):
    """A wave that runs down the tail and into both of its ends, which do not agree with each other."""
    for n, name in enumerate(TAIL):
        pose.turn(name, (0, 0, 1), much * (.55 + .2 * n) * wave(t, seconds, times_, late * (n + 1)) + bend)
        pose.turn(name, (1, 0, 0), -lift)
    for n, name in enumerate(FORK_R):
        pose.turn(name, (0, 0, 1), much * (1.0 + .28 * n) * wave(t, seconds, times_, late * (n + 4)) + bend)
        pose.turn(name, (1, 0, 0), 5 * drift(t - .05 * n * seconds, seconds, 41))
    for n, name in enumerate(FORK_L):
        pose.turn(name, (0, 0, 1), much * (1.1 + .35 * n) * wave(t, seconds, times_, late * (n + 4) + .17) + bend)
        pose.turn(name, (1, 0, 0), 9 * drift(t - .06 * n * seconds, seconds, 43))


def bend_of(leg):
    """The direction in which its knee gives way."""
    hip, knee, heel = (np.array(p) for p in LEGS[leg][:3])
    way = heel - hip
    aside = knee - hip - way * ((knee - hip) @ way) / (way @ way)
    return aside / np.linalg.norm(aside)


BENDS = {leg: bend_of(leg) for leg in LEGS}


def stand(pose, moved=lambda leg: (0., 0., 0.), feet=lambda leg: None, legs=WALKING):
    """The feet where they belong, or moved from there."""
    for leg in legs:
        thigh, shin, foot = LIMBS[leg]
        pose.leg(thigh, shin, foot, RIG.at[foot] + moved(leg), BENDS[leg], feet(leg) or (1, 0, 0, 0))


def body(pose, aside=0., ahead=0., up=0., pitch=0., yaw=0., roll=0.):
    """The whole trunk, in metres and degrees."""
    pose.shift('Bip01 Pelvis', (aside * UNIT, ahead * UNIT, up * UNIT))
    for axis, much in (((0, 1, 0), roll), ((1, 0, 0), pitch), ((0, 0, 1), yaw)): pose.turn('Bip01 Pelvis', axis, much)


def spine(pose, yaw=0., pitch=0., roll=0.):
    """A bend shared by the joints between hip and shoulder."""
    for name in FORWARD[1:4]:
        for axis, much in (((0, 1, 0), roll), ((1, 0, 0), pitch), ((0, 0, 1), yaw)): pose.turn(name, axis, much / 3)


def neck(pose, yaw=0., pitch=0., roll=0.):
    for name, much in zip(FORWARD[4:], (.38, .32, .30)):
        pose.turn(name, (1, 0, 0), pitch * much)
        pose.turn(name, (0, 0, 1), yaw * much)
    pose.turn('Bip01 Head', HEAD.way((0, 1, 0)), roll)


# ---- what it does ----

def waits(t, seconds=8.):
    """Nobody is near. It leans from one side to the other, smells the ground, and the small head snaps at flies."""
    pose, lean = Pose(RIG), drift(t, seconds, 1, 2)
    body(pose, .035 * lean, 0, -.030 + .008 * wave(t, seconds, 2), .8 * drift(t, seconds, 2, 2), 0, 1.6 * lean)
    spine(pose, 2.5 * lean, 0, -1.2 * lean)
    smells = pulse(t, (0, 0), (1.2, 0), (2.3, 1), (4.1, 1), (5.2, 0), (8, 0))
    sniff = smells * np.sin(2 * np.pi * 3 * t)
    neck(pose, 9 * drift(t, seconds, 3, 3), -3 - 15 * smells + 1.6 * sniff, 4 * drift(t, seconds, 4))
    mouth(pose, 5 + 3 * wave(t, seconds, 2, .2) - 3 * smells, 3 + 2 * wave(t, seconds, 2, .3))
    own_mind(pose, t, seconds, (1.6, 2.25, 6.3))
    tails(pose, t, seconds, 5, lift=-1)
    life(pose, t, seconds, 8, 2)
    stand(pose)
    return pose.done()


def threatens(t, seconds=3.2, share=1.):
    """In a fight: low over its arms, both halves of the jaw flared, the throat full of light, the plates rattling."""
    pose, lean = Pose(RIG), wave(t, seconds)
    body(pose, .040 * lean * share, -.05 * share, (-.055 + .012 * wave(t, seconds, 2)) * share, -3.5 * share, 0, 2.4 * lean * share)
    spine(pose, 5 * lean * share, -2 * share)
    neck(pose, -6 * wave(t, seconds, 1, .08) * share, (9 + 2 * wave(t, seconds, 2, .1)) * share, 5 * wave(t, seconds, 1, .15) * share)
    mouth(pose, 5 + (22 + 5 * wave(t, seconds, 2, .2)) * share, 3 + (19 + 6 * wave(t, seconds, 2, .28)) * share)
    own_mind(pose, t, seconds, (.55, 2.05), .8 * share + .2, 11)
    tails(pose, t, seconds, 4 + 6 * share, lift=2.5 * share)
    life(pose, t, seconds, 5, 2, .55 * share + .25 * share * wave(t, seconds, 2, .1), .55 * share * (1 + .5 * wave(t, seconds, 1, .4)))
    stand(pose)
    return pose.done()


def rolls(swing, heel=30, toe=16):
    """How a foot turns on its way through the air: the heel comes up first, the toes before it lands."""
    return about((1, 0, 0), -heel * np.sin(np.pi * swing) * (1 - swing) * 1.6 + toe * np.sin(np.pi * swing) * swing)


# When each foot lands, as a share of the stride. The thin middle leg hurries after its neighbour behind it.
WALK = {'hind L': 0., 'mid L': .17, 'front L': .30, 'hind R': .50, 'front R': .79}
CHASE = {'hind L': .02, 'hind R': .14, 'mid L': .33, 'front L': .52, 'front R': .62}


def carried(phases, planted, phase):
    """How much of the weight is on the right (1) or the left (-1) at a moment."""
    down = {leg: ((phase + phases[leg]) % 1) < planted for leg in phases}
    return sum((1 if leg[-1] == 'R' else -1) * down[leg] for leg in phases)


def smooth_weight(phases, planted, phase):
    """The same, as a body feels it that cannot jump from side to side."""
    return float(np.mean([carried(phases, planted, phase + d) for d in np.linspace(-.13, .13, 9)])) / 2


def walks(seconds, speed, planted=.66):
    """Heavy. The hump rolls from side to side, the great arm lands hard and the whole front sinks into it."""
    def pose_at(t):
        pose, phase = Pose(RIG), t / seconds
        weight = smooth_weight(WALK, planted, phase)
        lands = np.exp(-(((phase + WALK['front R'] + .5) % 1 - .5 - .05) / .085) ** 2)       # just after the great arm has come down
        body(pose, .045 * weight, 0, -.050 + .014 * wave(t, seconds, 2, .12), -1.2 * lands, 4.5 * wave(t, seconds, 1, .06), 3.4 * weight)
        spine(pose, -8 * wave(t, seconds, 1, .10), -2.6 * lands, -2.2 * weight)
        neck(pose, 4.5 * wave(t, seconds, 1, .16), 1.5 - 5.5 * lands + 1.8 * wave(t, seconds, 2, .3), -2.5 * weight)
        mouth(pose, 7 + 5 * lands, 4 + 5 * lands, .15)
        own_mind(pose, t, seconds, (), .55, 15)
        second(pose, -3 * wave(t, seconds, 1, .22), 5 * lands)
        tails(pose, t, seconds, 8.5, late=.085)
        life(pose, t, seconds, 2, 1, .10 * lands)
        pose.turn(LIMBS['mid R'][0], (1, 0, 0), 13 * wave(t, seconds, 1, .30))
        pose.turn(LIMBS['mid R'][1], (1, 0, 0), 17 * wave(t, seconds, 1, .40))
        moved, feet = {}, {}
        for leg, begins in WALK.items():
            ahead, up, swing = gait.step(phase + begins, speed * seconds, 7.5 if leg == 'mid L' else 10.5 if leg == 'front R' else 8.5, planted)
            aside = (1 if leg[-1] == 'R' else -1) * 2.2 * np.sin(np.pi * swing)
            moved[leg], feet[leg] = (aside, ahead, up), rolls(swing)
        stand(pose, moved.get, feet.get)
        return pose.done()
    return pose_at


def charges(seconds, speed, planted=.34):
    """A gallop: the hind legs throw it forward, the back bends and stretches, it comes down on both arms with the jaws open."""
    def pose_at(t):
        pose, phase = Pose(RIG), t / seconds
        bend = wave(t, seconds, 1, .02)
        body(pose, 0, .05 * wave(t, seconds, 1, .2), -.085 + .050 * wave(t, seconds, 1, .33), -6.5 * wave(t, seconds, 1, .12), 0, 2.5 * wave(t, seconds, 1, .4))
        spine(pose, 3 * wave(t, seconds, 1, .1), 15 * bend)
        neck(pose, 0, 5 - 11 * wave(t, seconds, 1, .10), 3 * wave(t, seconds, 1, .3))
        mouth(pose, 17 + 8 * wave(t, seconds, 1, .3), 13 + 7 * wave(t, seconds, 1, .36), .1)
        second(pose, 6 * wave(t, seconds, 1, .5), -9 - 13 * wave(t, seconds, 1, .27), 9 * wave(t, seconds, 1, .6))
        second_mouth(pose, 15 + 10 * wave(t, seconds, 1, .45))
        tails(pose, t, seconds, 5, late=.07, lift=2 + 4 * wave(t, seconds, 1, .3))
        life(pose, t, seconds, 1, 1, .4, .25)
        for n, name in enumerate(LIMBS['mid R']): pose.turn(name, (1, 0, 0), (-18, 24, 20)[n] * wave(t, seconds, 1, .3 + .1 * n) + (-20, -14, 0)[n])
        moved, feet = {}, {}
        for leg, begins in CHASE.items():
            ahead, up, swing = gait.step(phase + begins, speed * seconds, 15 if 'hind' in leg else 13, planted)
            moved[leg], feet[leg] = (0, ahead + (5 if 'hind' in leg else 2), up), rolls(swing, 44, 22)
        stand(pose, moved.get, feet.get)
        return pose.done()
    return pose_at


def turning(way):
    """On the spot: the feet step round one after the other, the heads look where it goes. ``way``: 1 left, -1 right."""
    seconds, degrees = 1.4, 90

    def pose_at(t):
        pose = Pose(RIG)
        weight = smooth_weight(WALK, .6, 2 * t / seconds)
        body(pose, .03 * weight, 0, -.045 + .01 * wave(t, seconds, 4), 0, 0, 2.5 * weight)
        spine(pose, way * 13), neck(pose, way * 17, 2)
        second(pose, way * 10 + 4 * wave(t, seconds, 1, .2), 3 * wave(t, seconds, 2))
        second_mouth(pose, 8), mouth(pose, 7, 4)
        tails(pose, t, seconds, 4, 2, bend=way * 5)
        life(pose, t, seconds, 2, 1)
        moved, feet = {}, {}
        for leg, begins in WALK.items():
            share, up, swing = gait.step(2 * t / seconds + begins, 1., 7.5, .6)
            angle = way * np.radians(degrees / 2) * share
            x, y, _ = RIG.at[LIMBS[leg][2]]
            moved[leg] = (x * np.cos(angle) - y * np.sin(angle) - x, x * np.sin(angle) + y * np.cos(angle) - y, up)
            feet[leg] = times(about((0, 0, 1), np.degrees(angle)), rolls(swing, 20, 10))
        stand(pose, moved.get, feet.get)
        return pose.done()
    return Motion('TurnLeft' if way > 0 else 'TurnRight', seconds, pose_at, turn=way * degrees)


def lunges(t, seconds=1.25, hit=.54, far=.42):
    """The bite of the split jaw: it sinks back, throws itself forward with both halves flung wide, and they close from the sides."""
    pose = Pose(RIG)
    thrown = pulse(t, (0, 0), (hit * .62, -.62), (hit, 1), (hit * 1.22, .95), (seconds, 0))
    body(pose, 0, far * thrown, -.055 - .055 * max(0, -thrown) - .03 * max(0, thrown), 5 * thrown - 3.5)
    spine(pose, 0, 7 * thrown)
    neck(pose, twitch(t, hit, 14, 21, 5), pulse(t, (0, 9), (hit * .62, 22), (hit, -5), (seconds, 9)), twitch(t, hit, 17, 21, 5))
    mouth(pose, pulse(t, (0, 27), (hit * .62, 36), (hit * .92, 40), (hit * 1.02, -1), (hit * 1.7, -1), (seconds, 27)), pulse(t, (0, 22), (hit * .55, 34), (hit * .92, 40), (hit * 1.02, 0), (hit * 1.7, 0), (seconds, 22)))
    # The second head comes a moment later, for what the first one left.
    late = pulse(t, (0, 0), (hit * .8, -.6), (hit * 1.32, 1), (hit * 1.6, .7), (seconds, 0))
    second(pose, -26 * late, -4 - 10 * late, -14 * late)
    second_mouth(pose, pulse(t, (0, 8), (hit * .9, 36), (hit * 1.26, 36), (hit * 1.36, -1), (hit * 1.7, -1), (seconds, 8)))
    tails(pose, t, seconds, 6, lift=6 * thrown)
    life(pose, t, seconds, 2, 1, max(0., .6 - .8 * thrown), max(0., -thrown))
    stand(pose)
    return pose.done()


def slams(t, seconds=1.35, hit=.62):
    """The great right arm goes up beside its head and comes down."""
    pose, arm = Pose(RIG), 'front R'
    up = pulse(t, (0, 0), (hit * .70, 1), (hit * .82, .95), (hit, 0), (seconds, 0))
    after = pulse(t, (hit * .82, 0), (hit * 1.04, 1), (hit * 1.35, .55), (seconds, 0)) if t > hit * .82 else 0.
    body(pose, -.07 * up + .04 * after, -.05 * up + .12 * after, -.050 + .035 * up - .050 * after, 5 * up - 5 * after, -7 * up + 9 * after, -9 * up + 7 * after)
    spine(pose, -9 * up + 11 * after, 6 * up - 6 * after, -5 * up)
    neck(pose, 13 * up - 8 * after, 9 + 5 * up - 13 * after, -8 * up)
    mouth(pose, 26 + 8 * up - 12 * after, 20 + 9 * up - 10 * after)
    second(pose, 13 * up - 10 * after, -10 * after + 7 * up, -12 * up), second_mouth(pose, 9 + 18 * up)
    tails(pose, t, seconds, 5, lift=5 * up, bend=3 * up)
    life(pose, t, seconds, 2, 1, .5, .9 * after)
    ahead = pulse(t, (0, 0), (hit * .70, .06), (hit, .40), (hit * 1.5, .40), (seconds, 0))
    lifted = up * .80 + (.10 * np.sin(np.pi * (t - hit * 1.5) / (seconds - hit * 1.5)) if t > hit * 1.5 else 0.)
    moved = {arm: (.12 * UNIT * up - .12 * UNIT * after, ahead * UNIT, lifted * UNIT)}
    feet = {arm: about((1, 0, 0), 42 * up - 6 * after)}
    stand(pose, lambda leg: moved.get(leg, (0., 0., 0.)), feet.get)
    return pose.done()


def small_bite(t, seconds=1.05, hit=.44):
    """Only the second head: its neck shoots out to the left, further than one would think, bites and shakes."""
    pose = Pose(RIG)
    thrown = pulse(t, (0, 0), (hit * .60, -.7), (hit, 1), (hit * 1.45, .9), (seconds, 0))
    body(pose, -.05 * thrown, .10 * max(0, thrown), -.055, 0, 7 * thrown, -5 * thrown)
    spine(pose, 9 * thrown, 0, -4 * thrown)
    for name, much in (('Bip01 Nape2', .05), ('Bip01 Nape3', .07), ('Bip01 Head 2', .06)): pose.shift(name, HEAD_2.way((0, 1, 0)) * UNIT * much * max(0, thrown))
    second(pose, -34 * thrown + twitch(t, hit, 22, 30, 5), -22 * thrown, twitch(t, hit, 26, 30, 5))
    second_mouth(pose, pulse(t, (0, 8), (hit * .6, 34), (hit * .92, 38), (hit * 1.03, -1), (hit * 1.7, -1), (seconds, 8)))
    neck(pose, -12 * max(0, thrown), 9 + 4 * thrown), mouth(pose, 22, 17 + 6 * thrown)
    tails(pose, t, seconds, 5, bend=-3 * thrown), life(pose, t, seconds, 2, 1, .4, .3)
    stand(pose)
    return pose.done()


def crashes(t, seconds=1.7, hit=.86):
    """It rears up on its hind legs with everything open, hangs there for a moment, and falls on its prey with both arms."""
    pose = Pose(RIG)
    up = pulse(t, (0, 0), (hit * .22, -.16), (hit * .66, 1), (hit * .80, .97), (hit, 0), (seconds, 0))
    after = pulse(t, (hit * .85, 0), (hit * 1.05, 1), (hit * 1.4, .4), (seconds, 0)) if t > hit * .85 else 0.
    body(pose, 0, -.10 * up + .20 * after, -.050 + .05 * up - .075 * after, 25 * up - 3 * after)
    spine(pose, 0, 17 * up - 8 * after)
    neck(pose, 0, 9 - 16 * up - 9 * after, 4 * drift(t, seconds, 71))
    mouth(pose, 26 + 14 * up - 18 * after, 20 + 19 * up - 14 * after)
    second(pose, -8 * up, -14 * up - 8 * after, 10 * up), second_mouth(pose, 10 + 24 * up)
    tails(pose, t, seconds, 4, lift=-7 * up), life(pose, t, seconds, 3, 1, .5 + .5 * up, up)
    arms = {'front R': (.10, .16, .62), 'front L': (-.08, .10, .56), 'mid L': (-.02, .04, .34)}
    ahead = pulse(t, (hit * .3, 0), (hit * .66, .4), (hit, 1), (hit * 1.35, 1), (seconds, 0)) if t > hit * .3 else 0.

    def moved(leg):
        if leg not in arms: return 0., 0., 0.
        x, y, z = arms[leg]
        back = .07 * np.sin(np.pi * (t - hit * 1.35) / (seconds - hit * 1.35)) if t > hit * 1.35 else 0.
        return x * UNIT * up, (y * up + .24 * ahead * ('front' in leg)) * UNIT, (z * max(0., up) + back) * UNIT
    stand(pose, moved, lambda leg: about((1, 0, 0), 30 * max(0., up)) if leg in arms else None)
    return pose.done()


def quarrels(t, seconds=3.6):
    """The heads fight each other: the small one bites at the large one, which shoves it away and roars at it."""
    pose = Pose(RIG)
    dare = pulse(t, (0, 0), (.5, .4), (.95, 1), (1.10, .8), (1.5, .3), (3.6, 0))
    shove = pulse(t, (1.05, 0), (1.35, -.3), (1.62, 1), (2.6, .8), (3.6, 0)) if t > 1.05 else 0.
    body(pose, .03 * shove, 0, -.035, 0, 0, 3 * shove), spine(pose, 3 * dare - 5 * shove)
    second(pose, -44 * dare + 24 * shove + twitch(t, 1.62, 14, 24, 4), -11 * dare + 17 * shove, -24 * dare + 16 * shove)
    second_mouth(pose, pulse(t, (0, 8), (.7, 36), (.90, 37), (.97, -1), (1.3, -1), (1.7, 24), (2.4, 10), (3.6, 8)))
    neck(pose, 4 * dare + 27 * shove - 20 * pulse(t, (.9, 0), (1.08, 1), (1.4, 0), (3.6, 0)), -2 + 9 * shove, 15 * shove)
    mouth(pose, 6 + 30 * max(0, shove) + 3 * max(0, shove) * np.sin(2 * np.pi * 9 * t), 4 + 28 * max(0, shove))
    tails(pose, t, seconds, 7, 2), life(pose, t, seconds, 5, 2, .9 * max(0, shove), .8 * max(0, shove))
    stand(pose)
    return pose.done()


SUNK = -.34                                                                # metres: how deep it lies in the water


def folded(pose, t, seconds, paddle, quick=1):
    """The legs along the body, the arms pulling a little."""
    for leg, (first, middle, last) in LIMBS.items():
        side, kind = 1 if leg[-1] == 'R' else -1, leg.split()[0]
        if leg == 'mid R': continue
        stroke = paddle * wave(t, seconds, quick, {'front': 0., 'mid': .2, 'hind': .4}[kind] + (.5 if side > 0 else 0))
        pose.turn(first, (1, 0, 0), {'front': -46, 'mid': -40, 'hind': -38}[kind] + stroke)
        pose.turn(first, (0, 1, 0), side * -8)
        pose.turn(middle, (1, 0, 0), {'front': -30, 'mid': -22, 'hind': -26}[kind] - .6 * stroke)
        pose.turn(last, (1, 0, 0), {'front': -52, 'mid': -50, 'hind': -64}[kind] + .7 * stroke)


def swims(seconds, tail, sway, paddle=7., bend=0., gape=6., mind=.7, beats=2):
    """The forked tail does the work. The hump, the plates and both heads stand out of the water."""
    def pose_at(t):
        pose = Pose(RIG)
        body(pose, 0, 0, SUNK + .010 * wave(t, seconds, 2), 1.5, sway * wave(t, seconds), 3 * wave(t, seconds, 1, .2))
        spine(pose, -1.6 * sway * wave(t, seconds, 1, .10) + bend * 2)
        neck(pose, 1.3 * sway * wave(t, seconds, 1, .2) + bend, 9 + 2 * wave(t, seconds, 2, .1))
        mouth(pose, gape, gape * .6)
        own_mind(pose, t, seconds, (), mind, 31)
        tails(pose, t, seconds, tail, late=.10, lift=1, bend=-bend)
        life(pose, t, seconds, beats, 1)
        folded(pose, t, seconds, paddle)
        return pose.done()
    return pose_at


def floats(t, seconds=6.):
    """Still in the water. Only the small head keeps watch."""
    pose = Pose(RIG)
    body(pose, 0, 0, SUNK + .020 * wave(t, seconds, 1, .2), 1.2 * wave(t, seconds), 0, 1.6 * drift(t, seconds, 51, 2))
    neck(pose, 5 * drift(t, seconds, 52, 3), 7 + 1.5 * wave(t, seconds, 1, .1)), mouth(pose, 3, 2)
    own_mind(pose, t, seconds, (1.4, 4.3), 1.2, 53)
    tails(pose, t, seconds, 5), life(pose, t, seconds, 6, 2), folded(pose, t, seconds, 9)
    return pose.done()


def death_roll(t, seconds=2.4):
    """It has something between its teeth, and turns round its own length."""
    pose = Pose(RIG)
    body(pose, 0, 0, -.12 + .10 * np.sin(np.pi * t / seconds), 0, 0, pulse(t, (0, 0), (seconds, 720)))
    spine(pose, 14 * wave(t, seconds, 2, .3)), neck(pose, 9 * wave(t, seconds, 2, .4), 4), mouth(pose, 3, 1)
    second(pose, 20 * wave(t, seconds, 2, .1), 12 * wave(t, seconds, 2, .35), 14), second_mouth(pose, 22 + 12 * wave(t, seconds, 4))
    tails(pose, t, seconds, 11, 2), life(pose, t, seconds, 4, 1, .5, .6), folded(pose, t, seconds, 14, 3)
    return pose.done()


def struck(side):
    """A shot has hit it: the body jerks away from that side, the small head screams."""
    def pose_at(t):
        pose, jerk = Pose(RIG), pulse(t, (0, 0), (.08, 1), (.22, .55), (.6, 0))
        body(pose, side * .045 * jerk, -.05 * jerk, -.055 - .03 * jerk, 2 * jerk, 0, side * 6 * jerk)
        spine(pose, side * 13 * jerk), neck(pose, side * 12 * jerk, 9 + 9 * jerk, side * 12 * jerk)
        mouth(pose, 25 + 8 * jerk, 20 + 12 * jerk)
        second(pose, -side * 20 * jerk + twitch(t, .06, 12, 30, 5), 16 * jerk, 12 * jerk), second_mouth(pose, 9 + 28 * jerk)
        tails(pose, t, .6, 5, bend=-side * 6 * jerk), life(pose, t, .6, 1, 1, .4, jerk)
        stand(pose)
        return pose.done()
    return Motion('SpecialIdle', .6, pose_at, loops=False)


def falls(phases, seconds):
    """The words that tell the game when a foot lands: the arms are the loud ones."""
    return {round((1 - phases[leg]) % 1 * seconds, 3): word for leg, word in (('front L', 'Enum: Left'), ('front R', 'Enum: Right'))}


def motions():
    walk, run = 74., 262.
    once = lambda group, seconds, pose, hit=None, word='Hit': Motion(group, seconds, pose, loops=False, marks={hit: word} if hit else {})
    return {
        'mtidle.kf': Motion('Idle', 8., waits), 'h2haim.kf': Motion('Aim', 3.2, threatens),
        'locomotion\\mtforward.kf': Motion('Forward', 1.2, walks(1.2, walk), (0, walk, 0), marks=falls(WALK, 1.2)),
        'locomotion\\mtfastforward.kf': Motion('FastForward', .56, charges(.56, run), (0, run, 0), marks=falls(CHASE, .56)),
        'mtturnleft.kf': turning(1), 'mtturnright.kf': turning(-1),
        'swimmtidle.kf': Motion('Idle', 6., floats), 'swimmtforward.kf': Motion('Forward', 2., swims(2., 13, 3), (0, 100., 0)),
        'swimmtfastforward.kf': Motion('FastForward', .9, swims(.9, 17, 4, 4., gape=20., beats=1), (0, 280., 0)),
        'swimmtturnleft.kf': Motion('TurnLeft', 1.8, swims(1.8, 11, 2, 12., bend=7), turn=90), 'swimmtturnright.kf': Motion('TurnRight', 1.8, swims(1.8, 11, 2, 12., bend=-7), turn=-90),
        'h2hattackleft.kf': once('AttackLeft', 1.05, small_bite, .44), 'h2hattackright.kf': once('AttackRight', 1.35, slams, .62),
        'h2hattackpower.kf': once('AttackPower', 1.7, crashes, .86), 'h2hattackforwardpower.kf': once('AttackForwardPower', 1.25, lunges, .54),
        'h2hequip.kf': once('Equip', .6, lambda t: threatens(t, 3.2, float(pulse(t, (0, 0), (.6, 1)))), .3, 'Attach'),
        'h2hunequip.kf': once('Unequip', .6, lambda t: threatens(.6 - t, 3.2, float(pulse(t, (0, 1), (.6, 0)))), .3, 'Detach'),
        # Old Glory passes the sign once. An animal of that size beats its tail slowly.
        'idleanims\\specialidle_glide.kf': Motion('SpecialIdle', 33.6, swims(4.2, 8, 1.6, 6., gape=4., mind=.5, beats=3), loops=False),
        'idleanims\\specialidle_deathroll.kf': Motion('SpecialIdle', 2.4, death_roll, loops=False),
        'idleanims\\specialidle_quarrel.kf': Motion('SpecialIdle', 3.6, quarrels, loops=False),
        'idleanims\\hitreaction_left.kf': struck(-1), 'idleanims\\hitreaction_right.kf': struck(1)}
