"""House Rules, the ten seconds in which everything hangs in the air: who stands where, what flies, and where one looks from.

x runs along the table, y across it away from the camera, z up; the table's middle is at 0, 0. ``Resumes`` is the moment when the cup is back on the
rail and time goes on. Before that everybody but Miss Marsh is almost still.
"""
from types import SimpleNamespace as Shot
import numpy as np
from keys import about, along, between, facing, matrix, pointing, product, quaternion, soft, straight, unit
from movements import GAME, from_the_game, halfway, opened, pose
from rig import BODY, ROOT, Skeleton

SECONDS, Resumes, Caught, Aims, Strikes, Disarmed = 10., 6.0, 6.45, 7.15, 7.6, 8.75
FELT, BALL, RAIL = 55., 3.5, 60.
CUP_AT, CUP_TALL = np.array([71., 71., RAIL]), 8.2
HOOK, CORD = np.array([0., 0, 240]), 96.
FILES = {'idle': r'locomotion\mtidle', 'walk': r'locomotion\female\mtforward', 'struck': r'idleanims\mt_hittorso', 'belly': r'idleanims\mt_hittorsoc', 'floor': r'idleanims\mt_knockdownfaceup',
         'pistol': '1hpaimis', 'fires': '1hpattackrightis', 'swing': 'h2hattackrightpower', 'fist': 'h2haim'}

body = Skeleton()
raw = from_the_game({f'{GAME}{file}.kf' for file in FILES.values()})
file = {name: opened(raw[f'{GAME}{path}.kf']).roots[0] for name, path in FILES.items()}

def at_home(whole):
    return {**whole, ROOT: (np.array([1., 0, 0, 0]), np.zeros(3))}

def act(name, t): return at_home(pose(file[name], float(np.clip(t, 0, file[name].stop_time - 1e-3))))

FIST = {bone: held for bone, held in act('fist', 0).items() if b'Finger' in bone or b'Thumb' in bone}
OPEN = {bone: held for bone, held in act('idle', 0).items() if bone in FIST}

def grip(whole, side, closed):
    """Closes the fingers of one hand by a share."""
    side = f'Bip01 {side} '.encode()
    whole = dict(whole)
    for bone in FIST:
        if bone.startswith(side): whole[bone] = between(OPEN[bone][0], FIST[bone][0], closed), whole.get(bone, OPEN[bone])[1]
    return whole

class Place:
    """Where somebody stands and how they are turned; from the room to their own space and back."""
    def __init__(self, x, y, turn): self.at, self.turn, self.m = np.array([x, y, 0.]), turn, facing(turn)
    def mine(self, place): return self.m.T @ (np.asarray(place, float) - self.at)
    def way(self, direction): return self.m.T @ np.asarray(direction, float)
    def room(self, place): return self.m @ place + self.at

# ---- what flies --------------------------------------------------------------------------------------------------------------------------------

def slowly(t):
    """How far the seconds have got for everything but her: 6 of hers are half a one of theirs, then both go alike."""
    return .5 * min(t, Resumes) / Resumes if t < Resumes else .5 + (t - Resumes)

def thrown(t, there, at_rest, lands, height):
    """Up from ``there`` in the slow time, down on ``at_rest`` at the moment ``lands``."""
    begin, end, now = 0., slowly(lands), slowly(min(t, lands))
    share = now / end
    return np.asarray(there, float) * (1 - share) + np.asarray(at_rest, float) * share + np.array([0, 0, 4 * height * share * (1 - share)])

# The way of the cue ball after her stroke: cushion, cushion, gun.
START, FIRST, SECOND = np.array([39.2, 12, FELT + BALL]), np.array([62., -54.5, FELT + BALL]), np.array([99., 54.5, FELT + BALL])
GUN_HAND = np.array([146., -66., 97.])
LEGS = [(Strikes, START), (7.80, FIRST), (8.22, SECOND), (Disarmed, GUN_HAND)]
SHOT = unit(FIRST - START)

def ball_white(t):
    if t < Strikes: return thrown(t, (10, -20, 86), START, 6.5, 26)
    if t > Disarmed:
        fell = t - Disarmed
        return np.array([146 - 60 * fell, -66 - 25 * fell, max(BALL, 97 + 60 * fell - 343 * fell * fell)])
    place = straight(t, LEGS)
    if t > LEGS[2][0]:                                                   # the last cushion throws it off the table
        share = (t - LEGS[2][0]) / (Disarmed - LEGS[2][0])
        place[2] = (FELT + BALL) * (1 - share) + GUN_HAND[2] * share + 16 * share * (1 - share)
    return place

POCKETS = {'left': np.array([-3., -64, FELT - 14]), 'far': np.array([116., 61, FELT - 14]), 'near': np.array([-116., 61, FELT - 14])}
def ball_other(there, height, lies, lands, struck, pocket, seconds):
    """Falls on the felt, waits, is touched by the white one, and rolls into its pocket."""
    lies = np.array([*lies, FELT + BALL])
    def where(t):
        if t < struck: return thrown(t, there, lies, lands, height)
        share = min((t - struck) / seconds, 1)
        rolled = lies + (np.array([*POCKETS[pocket][:2], FELT + BALL]) - lies) * (1 - (1 - share) ** 1.6)
        return rolled if share < 1 else rolled + np.array([0, 0, -min((t - struck - seconds) * 90, 14)])
    return where
BALLS = {'4': ball_other((-30, 6, 84), 24, (54, -46), 6.55, 7.78, 'left', .62), '5': ball_other((112, 10, 80), 26, (92, 46), 6.6, 8.2, 'far', .28), '6': ball_other((-62, -14, 78), 34, (112 - 12, 28), 6.7, 8.33, 'near', .95)}

def lamp(t):
    """The lamp hangs at its highest point, over the cup, and swings on afterwards: (place, turn)."""
    angle = 40 * np.cos(2.35 * max(0, slowly(t) - .42)) * (1 if t < Resumes else np.exp(-.12 * (t - Resumes)))
    tilt = matrix(about((0, 1, 0), -angle))
    return HOOK + tilt @ np.array([0, 0, -CORD]), quaternion(tilt)

MUZZLE, PASSES = np.array([137., -52, 101]), np.array([72., 82, 117.])
Fired, Over = 3.0, 4.75
def bullet(t):
    share = (t - Fired) / (Over - Fired)
    return MUZZLE + (PASSES - MUZZLE) * share

# ---- Miss Odile Marsh --------------------------------------------------------------------------------------------------------------------------

TEA = Place(76, 98, 180)                                                # where she drinks, the cup a little to her right
TABLE = Place(34, 95, 180 - np.degrees(np.arctan2(SHOT[0], -SHOT[1])) * 1.)      # where she shoots
Stops, Takes, Lifted, Sips, Lowered = 3.0, 3.75, 4.35, 5.35, 5.85
STRIDE = 102 / 1.2                                                       # what the game's walk covers in a second
RIGHT_HOLDS = np.array([[0., 1, 0], [-1, 0, 0], [0, 0, 1]])              # fingers ahead (-y in the room), palm to the cup, index finger above
IN_HAND = np.array([7., 4.4, -.5])                                       # the cup's middle, seen from the hand

def cup(t):
    """The cup's place (its foot) and turn while she has it; before and after it stands on the rail."""
    lips = np.array([75., 76., 97.5])
    place = along(t, [(Takes, CUP_AT), (Lifted, lips + (0, -7, -9)), (Lifted + .35, lips + (0, -3.6, -6.6)), (Sips, lips + (0, -3.6, -6.6)), (Sips + .2, lips + (0, -9, -11)), (Lowered, CUP_AT)])
    tips = 24 * (soft(t, Lifted + .1, Lifted + .4) - soft(t, Sips - .1, Sips + .12))
    return place, about((1, 0, 0), -tips)

def cue(t):
    """The cue's middle and the way its tip points. The game's cue has its tip at its own +y."""
    if t < Caught:
        spun = slowly(t) / slowly(Caught)
        place = thrown(t, (-46, 40, 122), HAND_CATCHES, Caught, 40)
        return place, matrix(about((.35, 0, 1), 0)) @ np.array([np.cos(2.2 + spun * 7.4), .25, np.sin(2.2 + spun * 7.4)])
    back = 14 + 14 * soft(t, Aims + .02, Aims + .28) - 30 * soft(t, Strikes - .10, Strikes + .03)
    down = unit(np.array([SHOT[0], SHOT[1], -.19]))
    aimed = START - down * (52 + BALL + back)
    if t > Strikes + .5: back = 0
    share = soft(t, Caught, Aims - .05)
    rises = soft(t, Strikes + .45, Strikes + 1.1)
    held = HAND_CATCHES + np.array([-2 * share, 0, 0])
    upright = np.array([.12, -.2, 1.])
    place = held * (1 - share) + aimed * share
    way = unit(upright * (1 - share) + down * share)
    stands = np.array([30., 92, 62])
    return place * (1 - rises) + stands * rises, unit(way * (1 - rises) + np.array([.08, -.12, 1]) * rises)
GRIP = 20.                                                               # how far behind the cue's middle her right hand holds it
HAND_CATCHES = np.array([99., 80., 116.])

def odile(t):
    walks = min(t, Stops)
    x = 76 - (Stops - walks) * 74 if t < Stops else 76
    # she walks along the table, then turns to it
    turn = 90 + 90 * soft(t, Stops - .35, Stops + .45)
    where = Place(x, 118 - 20 * soft(t, Stops - .6, Stops + .3), turn)
    step = soft(t, Caught, Aims - .1)
    if t > Caught: where = Place(TEA.at[0] + (TABLE.at[0] - TEA.at[0]) * step, TEA.at[1] + (TABLE.at[1] - TEA.at[1]) * step, TEA.turn + (TABLE.turn - TEA.turn) * step)
    stops = soft(t, Stops - .3, Stops + .25)
    stands = act('idle', 0)
    whole = halfway(act('walk', (walks * 74 / STRIDE) % 1.2), stands, stops)
    strides = np.sin(np.pi * np.clip((t - Caught) / (Aims - .1 - Caught), 0, 1))
    if 0 < strides: whole = halfway(stands, act('walk', .3 + (t - Caught) * .75), strides * .7)
    # seventy-one years: a little bent, a little lower
    whole = body.moved(whole, (0, 0, -3))
    bows = soft(t, 3.55, 4.4) - soft(t, 5.45, 5.9)
    leans = soft(t, Caught + .1, Aims) - soft(t, Strikes + .4, Strikes + 1.1)
    if leans > 0: whole = body.moved(whole, (0, -4 * leans, -14 * leans))
    for bone, share in ((b'Bip01 Spine', .5), (b'Bip01 Spine1', .3), (b'Bip01 Spine2', .2)): whole = body.turned(whole, bone, (1, 0, 0), -(7 + 21 * bows + 74 * leans) * share)
    if leans > 0: whole = body.turned(body.turned(whole, b'Bip01 Spine1', (0, 0, 1), -30 * leans), b'Bip01 Head', (0, 0, 1), 26 * leans)     # the left shoulder ahead
    whole = body.turned(whole, b'Bip01 Head', (1, 0, 0), 4 - 16 * bows + 58 * leans)
    # the right hand: the cup, then the cue's butt
    takes = soft(t, 3.15, Takes) * (1 - soft(t, Lowered + .04, Lowered + .45))
    holds = Takes <= t <= Lowered
    if takes > 0:
        place, turned = cup(np.clip(t, Takes, Lowered))
        hand = matrix(turned) @ RIGHT_HOLDS
        middle = place + matrix(turned) @ np.array([0, 0, CUP_TALL / 2])
        away = np.array([-9., 0, 2]) * (1 - soft(t, Takes - .18, Takes) if t < Takes else soft(t, Lowered, Lowered + .15))
        whole = blend_reach(whole, 'R arm', where, middle - hand @ IN_HAND + away, (-.7, .4, -1), hand, takes)
        whole = grip(whole, 'R', .25 + .3 * soft(t, Takes - .12, Takes) if holds or t < Takes else .3)
    # the left hand: up for the cue without looking, then the bridge on the felt
    lifts, middle_way = soft(t, Resumes + .02, Caught - .02), cue(t)
    if lifts > 0:
        place, way = middle_way
        bridge = soft(t, Aims - .45, Aims - .05) * (1 - soft(t, Strikes + .45, Strikes + 1.))
        catches = place if t >= Caught else HAND_CATCHES
        fingers = unit(np.array([.35, -.9, .3]))
        across = way if t >= Caught else np.array([.12, -.2, 1.])
        around = turned_to(fingers, across, 'L')
        tip = place + way * 52
        on_felt = START - unit(np.array([SHOT[0], SHOT[1], 0])) * 24 + np.array([4.5, 6.5, 3.6 - BALL + 1.5])
        flat = turned_to(np.array([SHOT[0], SHOT[1], -.12]), np.array([0, 0, 1.]), 'L', palm_down=True)
        whole = blend_reach(whole, 'L arm', where, catches - around @ np.array([7., 2.4, 0]), (.7, .3, -.8), around, lifts * (1 - bridge)) if bridge < 1 else whole
        if bridge > 0: whole = blend_reach(whole, 'L arm', where, on_felt, (.8, .4, .2), flat, bridge)
        whole = grip(whole, 'L', (.9 if t >= Caught - .03 else .15) * (1 - bridge) + .28 * bridge)
        butt = soft(t, Caught + .1, Aims - .1)
        if butt > 0:
            hold = turned_to(np.array([.25, -.5, -.8]), way, 'R')
            whole = blend_reach(whole, 'R arm', where, place - way * (GRIP - 6 * (soft(t, Aims + .02, Aims + .28) - soft(t, Strikes - .1, Strikes))) - hold @ np.array([7., 2.4, 0]), (-.35, .9, .7), hold, butt)
            whole = grip(whole, 'R', .85 * butt)
    # somebody behind her, or the shot: she never looks at the man, only at the ball
    return where, whole

def turned_to(fingers, along_thumb, side, palm_down=False):
    """How a hand is turned in the room: where its fingers go, and which way a stick through its fist points."""
    x = unit(np.asarray(fingers, float))
    if palm_down:
        y = -unit(along_thumb - x * (along_thumb @ x))
        return np.stack([x, y, np.cross(x, y)], axis=1)
    z = unit(along_thumb - x * (along_thumb @ x)) * (1 if side == 'R' else -1)
    return np.stack([x, np.cross(z, x), z], axis=1)

BARREL = matrix(body.rest[b'Weapon'][0])                                  # how the game holds a weapon in the right hand: the barrel along its y
def aimed(way, up=(0, 0, 1)):
    """How the right hand is turned so that what it holds points along ``way``."""
    return matrix(pointing(way, up)) @ BARREL.T

def blend_reach(whole, limb, where, target, elbow, hand, share):
    """The arm on its way from what it does to a place in the room."""
    end = {'L arm': b'Bip01 L Hand', 'R arm': b'Bip01 R Hand'}[limb]
    turn, now = body.world(whole)[end]
    goal, turned = where.mine(target), between(quaternion(turn), quaternion(where.m.T @ hand), share)
    return body.reach(whole, limb, now * (1 - share) + goal * share, where.way(elbow), matrix(turned))

# ---- the three men -----------------------------------------------------------------------------------------------------------------------------

def lefty(t):
    """The first one, hit on the knee and on the chin: on his way down since before we came."""
    share = .16 + .30 * min(t, Resumes) / Resumes + .54 * soft(t, Resumes, Resumes + .42) ** 1.4
    whole = halfway(act('struck', .16), act('floor', 0), share)
    turn, place = whole[BODY]
    bounce = max(0., np.sin((t - Resumes - .42) / .22 * np.pi)) * 4 if Resumes + .42 < t < Resumes + .64 else 0
    whole[BODY] = turn, place + np.array([0, 0, bounce])
    whole = body.turned(whole, b'Bip01 Head', (1, 0, 0), 26 * (1 - share))
    return Place(-112, -112, 18), whole

BELLY = 7.38                                                             # the butt of her cue
def swinger(t):
    """The second one still looks after his cue. Then he gets it back."""
    whole = halfway(act('swing', .62 + .10 * min(t, Resumes) / Resumes), act('idle', 0), soft(t, Resumes, Resumes + .5))
    looks = 34 * (1 - soft(t, Resumes + .1, Resumes + .6))
    whole = body.turned(whole, b'Bip01 Head', (1, 0, 0), looks)
    if t > BELLY:
        whole = halfway(whole, act('belly', (t - BELLY) * .9 + .06), soft(t, BELLY, BELLY + .07))
        sinks = soft(t, BELLY + .25, BELLY + 1.1)
        whole = body.moved(whole, (0, -4 * sinks, -17 * sinks))
        whole = body.turned(whole, b'Bip01 Spine', (1, 0, 0), -38 * sinks)
    return Place(6, 141 + 7 * soft(t, BELLY, BELLY + .3), 172), whole

def gunman(t):
    """The third one fires in the slow time, sees that it did not help, aims again, and loses the gun."""
    kick = soft(t, Fired, Fired + .5) - soft(t, Fired + .6, 5.6)
    whole = act('pistol', 0)
    where = Place(163, -96, -32)
    hand = GUN_HAND + np.array([0, 0, 5 * kick])
    way = unit(PASSES - MUZZLE)
    lost = soft(t, Disarmed, Disarmed + .12)
    hand = hand + np.array([16, -14, 22]) * lost
    held = aimed(way + np.array([0, 0, .22 * kick + 1.1 * lost]))
    whole = blend_reach(whole, 'R arm', where, hand, (.6, -.3, -1), held, 1)
    whole = body.turned(whole, b'Bip01 Spine1', (1, 0, 0), 3 * kick + 13 * lost)
    if lost > 0: whole = body.turned(whole, b'Bip01 Head', (0, 0, 1), -35 * lost)
    return where, whole

PEOPLE = {'Odile': odile, 'First': lefty, 'Second': swinger, 'Third': gunman}

def gun(t):
    """In his hand until the ball comes: then up, over and away."""
    if t < Disarmed:
        where, whole = gunman(t)
        turn, at = body.world(whole)[b'Weapon']
        return where.room(at), quaternion(where.m @ turn)
    since = t - Disarmed
    place, turned = gun(Disarmed - 1e-4)
    return np.array([*(place[:2] + np.array([70., -36]) * since), max(3., place[2] + 190 * since - 343 * since * since)]), product(about((.3, 1, .2), 900 * since), turned)

def hat(t):
    down = 6.9
    place = thrown(t, (-70, -46, 116), (-96, -100, 24), down, 40)
    return place, product(about((0, 0, 1), 260 * slowly(min(t, down))), about((1, .3, 0), 28 * (1 - soft(t, 6.4, down))))

def tooth(t):
    return thrown(t, (-60, -66, 104), (20, -20, FELT + .5), 6.62, 30), about((1, 1, .3), 700 * slowly(min(t, 6.62)))

def things(t):
    """Everything that is not a person: {name: (place, turn)}."""
    middle, way = cue(t)
    got = {'Cue': (middle, pointing(way)), 'Lamp': lamp(t), 'Gun': gun(t), 'Hat': hat(t), 'Tooth': tooth(t), 'White': (ball_white(t), rolled(ball_white, t)),
           'Cup': cup(t) if Takes <= t <= Lowered else (CUP_AT, about((1, 0, 0), 0))}
    if Fired <= t < Resumes + .1: got['Bullet'] = bullet(t) if t < Resumes else bullet(Resumes) + (bullet(Resumes) - bullet(Resumes - .1)) * (t - Resumes) * 200, pointing(PASSES - MUZZLE)
    return got | {name: (where(t), rolled(where, t)) for name, where in BALLS.items()}

def rolled(where, t):
    """A ball turns as it travels; good enough for the eye, since nobody can follow one spot of it."""
    way = where(t) - where(0)
    return about((-way[1], way[0], .01) if abs(way[:2]).sum() > .1 else (1, 0, 0), np.degrees(np.linalg.norm(way[:2]) / BALL))

# ---- where one looks from ----------------------------------------------------------------------------------------------------------------------

def camera(t):
    """(eyes, what they look at, how many degrees they see across)"""
    if t < Resumes + .1:
        return along(t, [(0, (-150, -205, 92)), (2.9, (28, -188, 94)), (4.3, (52, -92, 92)), (6.1, (58, -74, 88))]), along(t, [(0, (-70, 60, 96)), (2.9, (56, 80, 98)), (4.3, (72, 92, 100)), (6.1, (72, 92, 90))]), float(along(t, [(0, (62,)), (2.9, (56,)), (4.3, (46,)), (6.1, (42,))])[0])
    if t < Strikes: return along(t, [(6.1, (70, -112, 68)), (Strikes, (64, -82, 63))]), along(t, [(6.1, (48, 90, 104)), (6.7, (40, 80, 92)), (Strikes, (38, 60, 76))]), 58.
    if t < 8.4:
        seen = ball_white(t - .03)
        return along(t, [(Strikes, (30, 34, 70)), (7.8, (38, -6, 67)), (8.05, (30, -30, 67)), (8.4, (52, -34, 70))]), seen, 66.
    return along(t, [(8.4, (118, -206, 112)), (SECONDS, (84, -214, 104))]), along(t, [(8.4, (112, -20, 92)), (9.15, (100, 0, 90)), (SECONDS, (46, 50, 82))]), 58.
CUTS = (Resumes + .1, Strikes, 8.4)
