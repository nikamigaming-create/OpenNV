"""Makes one of Fallout 4's people into one of New Vegas's: same face, hair and clothes, on New Vegas's skeleton.

python -m worlds.boston.character <name in the game, such as CompanionPiper> <new folder>

The game's own steps, animations, routines and voices then work on them as on anybody else. Nothing is modelled here. Fallout 4 keeps a finished face
for everybody with a name, and its parts carry the names of their records, which say what is hair, eye or mouth. The face talks: the same kind of file
moves it in both games (.tri), only the movements have other names. ``SPEAKS`` is the table between them, made by hand.
What differs is how people stand. Each bone of the one skeleton has a partner in the other, and every point goes along with the bones that hold it.
"""
import argparse
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

from worlds.cast import mod, native
from worlds.cast.expressions import LIDS, SPOKEN, rolling
from worlds.cast.piece import Piece, unit

from . import shapes, stuff
from .block import form
from .owned import Files, Master, data, text, words

SKELETON = r'meshes\actors\character\characterassets\skeleton.nif'
FACES = r'meshes\actors\character\facegendata\facegeom'
PAINTED = r'textures\actors\character\facecustomization'
HAIR_COLOURS = r'textures\actors\character\hair\haircolor_lgrad_d.dds'
FINE = 1024                                      # the widest picture that one part gets
FORWARD = .7                                     # New Vegas's people stand this much further forward over their feet
FACE, EYES, HAIR, BEARD, TEETH, REAR = 1, 2, 3, 4, 8, 9    # kinds of head parts
HUMAN = 0x13746
BODY, HANDS = 33, {34, 35}                       # slots of the body
BODY_SLOTS = 0x1C                                # the body and both hands
NECK = -8                                        # below this, seen from the head, a face is neck and has the tone of the rest of the skin
KINDS = b'NPC_', b'OTFT', b'ARMO', b'ARMA', b'HDPT', b'CLFM', b'RACE', b'LVLI'

# A bone of Fallout 4, where it begins and ends, its partner, and where that one begins and ends. {} is L or R.
PAIRS = [
    ('Pelvis', 'Pelvis', 'SPINE1', 'Bip01 Pelvis', 'Bip01 Pelvis', 'Bip01 Spine'),
    ('SPINE1', 'SPINE1', 'SPINE2', 'Bip01 Spine', 'Bip01 Spine', 'Bip01 Spine1'),
    ('SPINE2', 'SPINE2', 'Chest', 'Bip01 Spine1', 'Bip01 Spine1', 'Bip01 Spine2'),
    ('Chest', 'Chest', 'Neck', 'Bip01 Spine2', 'Bip01 Spine2', 'Bip01 Neck1'),
    ('Neck', 'Neck', 'HEAD', 'Bip01 Neck1', 'Bip01 Neck1', 'Bip01 Head'),
    ('HEAD', 'HEAD', None, 'Bip01 Head', 'Bip01 Head', None),
]
LIMBS = [
    ('{}Arm_Collarbone', '{}Arm_Collarbone', '{}Arm_UpperArm', 'Bip01 {} Clavicle', 'Bip01 {} Clavicle', 'Bip01 {} UpperArm'),
    ('{}Arm_UpperArm', '{}Arm_UpperArm', '{}Arm_ForeArm1', 'Bip01 {} UpperArm', 'Bip01 {} UpperArm', 'Bip01 {} Forearm'),
    ('{}Arm_UpperTwist2', '{}Arm_UpperArm', '{}Arm_ForeArm1', 'Bip01 {}UpArmTwistBone', 'Bip01 {} UpperArm', 'Bip01 {} Forearm'),
    ('{}Arm_ForeArm1', '{}Arm_ForeArm1', '{}Arm_Hand', 'Bip01 {} Forearm', 'Bip01 {} Forearm', 'Bip01 {} Hand'),
    ('{}Arm_ForeArm2', '{}Arm_ForeArm1', '{}Arm_Hand', 'Bip01 {} ForeTwist', 'Bip01 {} Forearm', 'Bip01 {} Hand'),
    ('{}Arm_Hand', '{}Arm_Hand', '{}Arm_Finger31', 'Bip01 {} Hand', 'Bip01 {} Hand', 'Bip01 {} Finger2'),
    *((f'{{}}Arm_Finger1{k}', f'{{}}Arm_Finger1{k}', f'{{}}Arm_Finger1{k + 1}' if k < 3 else None, f'Bip01 {{}} Thumb1{"" if k == 1 else k - 1}', f'Bip01 {{}} Thumb1{"" if k == 1 else k - 1}', f'Bip01 {{}} Thumb1{k}' if k < 3 else None) for k in (1, 2, 3)),
    *((f'{{}}Arm_Finger{n + 1}{k}', f'{{}}Arm_Finger{n + 1}{k}', f'{{}}Arm_Finger{n + 1}{k + 1}' if k < 3 else None, f'Bip01 {{}} Finger{n}{"" if k == 1 else k - 1}', f'Bip01 {{}} Finger{n}{"" if k == 1 else k - 1}', f'Bip01 {{}} Finger{n}{k}' if k < 3 else None) for n in (1, 2, 3, 4) for k in (1, 2, 3)),
    ('{}Leg_Thigh', '{}Leg_Thigh', '{}Leg_Calf', 'Bip01 {} Thigh', 'Bip01 {} Thigh', 'Bip01 {} Calf'),
    ('{}Leg_Calf', '{}Leg_Calf', '{}Leg_Foot', 'Bip01 {} Calf', 'Bip01 {} Calf', 'Bip01 {} Foot'),
    ('{}Leg_Foot', '{}Leg_Foot', '{}Leg_Toe1', 'Bip01 {} Foot', 'Bip01 {} Foot', 'Bip01 {} Toe0'),
    ('{}Leg_Toe1', '{}Leg_Foot', '{}Leg_Toe1', 'Bip01 {} Toe0', 'Bip01 {} Foot', 'Bip01 {} Toe0'),
]
UPRIGHT = 'Pelvis', 'SPINE1', 'SPINE2', 'Chest'  # the trunk only gets longer or shorter
ELSEWHERE = {'L_RibHelper': 'Chest', 'R_RibHelper': 'Chest', 'LBreast_skin': 'Chest', 'RBreast_skin': 'Chest', 'Neck_Low_skin': 'Chest', 'Belly_skin': 'SPINE1',
             'UpperBelly_skin': 'SPINE2', 'LButtFat_skin': 'Pelvis', 'RButtFat_skin': 'Pelvis', 'Face_skin': 'HEAD', 'Neck1_skin': 'Neck',
             'LArm_ForeArm3': 'LArm_ForeArm2', 'RArm_ForeArm3': 'RArm_ForeArm2', 'LArm_ShoulderFat_skin': 'LArm_Collarbone', 'RArm_ShoulderFat_skin': 'RArm_Collarbone',
             'LArm_UpperFat_skin': 'LArm_UpperArm', 'RArm_UpperFat_skin': 'RArm_UpperArm'}

both = lambda name, share: {'L' + name: share, 'R' + name: share}
ANGRY = {'BrowSqueeze': .8, **both('MidBrowDn', .8), **both('NoseUp', .3), **both('LwrLidUp', .3)}
AFRAID = {**both('MidBrowUp', .8), **both('BrowOutUp', .5), **both('UprLidUp', .6), 'JawOpen': .15}
GLAD = {**both('Smile', .7), **both('CheekUp', .5), **both('LwrLidUp', .2)}
SAD = {**both('Frown', .6), **both('MidBrowUp', .7)}
some = lambda mood, share: {name: much * share for name, much in mood.items()}
SPEAKS = {
    'Aah': {'JawOpen': .45, **both('UprLipUp', .1), **both('LwrLipDn', .2)}, 'BigAah': {'JawOpen': .8, **both('UprLipUp', .2), **both('LwrLipDn', .3)},
    'BMP': {'UprLipRollIn': .5, 'LwrLipRollIn': .5}, 'ChJSh': {'UprLipFunnel': .6, 'LwrLipFunnel': .6, 'JawOpen': .12},
    'DST': {'JawOpen': .08, **both('UprLipUp', .2), **both('LwrLipDn', .35), **both('LipCornerOut', .2)},
    'Ee': {'JawOpen': .1, **both('LipCornerOut', .5), **both('UprLipUp', .25), **both('LwrLipDn', .3)},
    'Eh': {'JawOpen': .28, **both('LipCornerOut', .3), **both('LwrLipDn', .2)}, 'FV': {'LwrLipRollIn': .7, **both('UprLipUp', .35), 'JawOpen': .05},
    'I': {'JawOpen': .2, **both('LipCornerOut', .35), **both('LwrLipDn', .2)}, 'K': {'JawOpen': .25, **both('UprLipUp', .15), **both('LwrLipDn', .2)},
    'N': {'JawOpen': .14, **both('UprLipUp', .15), **both('LwrLipDn', .2), 'Tounge': .3},
    'Oh': {'JawOpen': .4, 'UprLipFunnel': .5, 'LwrLipFunnel': .5, **both('LipCornerIn', .4)}, 'OohQ': {'JawOpen': .15, 'Pucker': .8},
    'R': {'JawOpen': .15, 'UprLipFunnel': .5, 'LwrLipFunnel': .5, **both('LipCornerIn', .2)},
    'Th': {'JawOpen': .2, **both('UprLipUp', .15), **both('LwrLipDn', .15), 'Tounge': .5}, 'W': {'JawOpen': .08, 'Pucker': 1},
    'Anger': ANGRY, 'Disgust': {**both('NoseUp', .8), **both('UprLipUp', .5), 'BrowSqueeze': .4}, 'Fear': AFRAID, 'Happy': GLAD, 'Sad': SAD,
    'Surprise': {**both('MidBrowUp', .7), **both('BrowOutUp', .8), **both('UprLidUp', .7), 'JawOpen': .25},
    'MoodAfraid': some(AFRAID, .5), 'MoodAnnoyed': some(ANGRY, .5), 'Cocky': {'LSmile': .7, 'RBrowOutUp': .6}, 'MoodDrugged': both('UprLidDn', .35),
    'MoodPleasant': some(GLAD, .5), 'MoodAngry': some(ANGRY, .8), 'MoodSad': some(SAD, .7), 'Pained': {**some(ANGRY, .8), **both('Frown', .5)},
    'CombatAnger': {**ANGRY, 'JawOpen': .2},
    **{f'{name}{side}': {f'{side[0]}{at}': much for at, much in way.items()} for side in ('Left', 'Right')
       for name, way in {'BrowDown': {'MidBrowDn': .7, 'OutBrowDn': .5}, 'BrowIn': {'MidBrowDn': .4}, 'BrowUp': {'MidBrowUp': .7, 'BrowOutUp': .7},
                         'Blink': {'UprLidDn': 1}, 'Squint': {'LwrLidUp': .7, 'UprLidDn': .25}}.items()},
    'LookDown': both('UprLidDn', .3), 'LookUp': both('UprLidUp', .3),
}


def standing(raw):
    """Where each bone is while Fallout 4's people stand, as rows: place and turn."""
    nif, found = shapes.Nif(raw), {}

    def walk(i, above):
        name, _, _, own, _, at = nif.object(i)
        found[name] = own @ above
        for child in nif.links(at)[0]:
            if child >= 0 and nif.kinds[child] == 'NiNode':
                walk(child, found[name])

    walk(0, np.eye(4))
    return found


def turned(a, b):
    """The shortest turn from one way to another, for rows."""
    a, b = unit(np.asarray(a, float)), unit(np.asarray(b, float))
    axis, c = np.cross(a, b), float(a @ b)
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return (np.eye(3) + k + k @ k / (1 + c)).T


def frame(along, across):
    along = unit(along)
    up = unit(np.cross(along, across))
    return np.array([along, np.cross(up, along), up])


class Partners:
    """For each bone of Fallout 4: its partner in New Vegas, and the way from the one stance to the other."""

    def __init__(self, old, new):
        self.old, self.names, self.ways = old, {}, {}
        place = lambda bones, name: bones[name][3, :3]
        for side, rows in (('', PAIRS), ('L', LIMBS), ('R', LIMBS)):
            hand = None
            for row in rows:
                bone, begins, ends, partner, starts, stops = (w and w.format(side) for w in row)
                a, c = place(old, begins), place(new, starts)
                turn, grow = np.eye(3), np.eye(3)
                if bone in UPRIGHT:
                    grow[2, 2] = (place(new, stops) - c)[2] / (place(old, ends) - a)[2]
                    c = np.array([0, a[1] + FORWARD, c[2]])
                    a = np.array([0, a[1], a[2]])
                elif 'Foot' in bone or 'Toe' in bone:           # soles stay level: only a turn about the upright
                    flat = np.array([1, 1, 0])
                    turn = turned((place(old, ends) - a) * flat, (place(new, stops) - c) * flat)
                    c = np.array([c[0], c[1], a[2] - self.floor(old)])
                elif bone.endswith('Hand'):
                    across = lambda bones, one, four: place(bones, four) - place(bones, one)
                    turn = frame(place(old, ends) - a, across(old, f'{side}Arm_Finger21', f'{side}Arm_Finger51')).T @ frame(
                        place(new, stops) - c, across(new, f'Bip01 {side} Finger1', f'Bip01 {side} Finger4'))
                    hand = turn
                elif ends:
                    was, now = place(old, ends) - a, place(new, stops) - c
                    way = unit(was)
                    grow = np.eye(3) + np.outer(way, way) * (np.linalg.norm(now) / np.linalg.norm(was) - 1)
                    turn = turned(was @ hand if hand is not None and 'Finger' in bone else was, now)
                    turn = hand @ turn if hand is not None and 'Finger' in bone else turn
                elif hand is not None:                          # the tip of a finger goes with the joint before it
                    turn = self.ways[bone[:-1] + '2'][1]
                self.names[bone], self.ways[bone] = partner, (grow @ turn, turn, c - a @ grow @ turn)
            if side:                                            # the lower arm turns over towards the hand
                fore = f'{side}Arm_ForeArm1'
                way = place(new, f'Bip01 {side} Hand') - place(new, f'Bip01 {side} Forearm')
                rest = self.ways[fore][1].T @ hand
                over = self.about(way, rest)
                for bone, share in ((fore, .25), (f'{side}Arm_ForeArm2', .75)):
                    much, turn, _ = self.ways[bone]
                    more = self.turn(way, over * share)
                    a, c = place(old, fore), place(new, f'Bip01 {side} Forearm')
                    self.ways[bone] = much @ more, turn @ more, c - a @ much @ more
        self.order = list(self.ways)

    @staticmethod
    def floor(old):
        return old['Root'][3, 2]

    @staticmethod
    def turn(axis, angle):
        x, y, z = unit(axis)
        k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
        return (np.eye(3) + np.sin(angle) * k + (1 - np.cos(angle)) * k @ k).T

    @staticmethod
    def about(axis, rest):
        """How far a turn of rows goes round an axis."""
        axis = unit(axis)
        side = unit(np.cross(axis, (0, 0, 1)))
        there = side @ rest
        there = unit(there - axis * (there @ axis))
        return float(np.arctan2(np.cross(side, there) @ axis, side @ there))

    def partner(self, bone):
        """The bone of the table that a smaller one belongs to."""
        if bone in self.ways:
            return bone
        if bone in ELSEWHERE:
            return ELSEWHERE[bone]
        plain = bone.removesuffix('_skin').removesuffix('_Skin')
        for end in ('', '_Low', '_Fat', '_Rear', '_Upper'):
            short = plain.removesuffix(end) if end else plain
            short = ELSEWHERE.get(short, short).replace('UpperTwist1', 'UpperArm')
            for known in self.ways:
                if known.lower() == short.lower():
                    return known
        return None

    def holds(self, shape, points):
        """How much of each point each bone of the table holds. Cloth that swings in Fallout 4 goes with the legs and the hips here."""
        out, loose = np.zeros((len(points), len(self.order))), np.zeros(len(points))
        for k, bone in enumerate(shape.bones):
            known = self.partner(bone)
            if known:
                out[:, self.order.index(known)] += shape.hold[:, k]
            elif bone.startswith('Hair') or 'hair' in shape.name.lower():
                out[:, self.order.index('HEAD')] += shape.hold[:, k]
            else:
                loose += shape.hold[:, k]
        high, right = points[:, 2], 1 / (1 + np.exp(-points[:, 0] / 2.5))
        hips = np.clip((high - 42) / 26, .15, 1)
        waist = np.clip((high - 70) / 6, 0, 1)
        for bone, share in (('SPINE1', waist), ('Pelvis', hips * (1 - waist)), ('RLeg_Thigh', (1 - hips) * right), ('LLeg_Thigh', (1 - hips) * (1 - right))):
            out[:, self.order.index(bone)] += loose * share
        return out / np.maximum(out.sum(1, keepdims=True), 1e-6)

    def stood(self, shape):
        """Points and normals where Fallout 4's people stand. Most shapes are measured from the head, and some from the floor."""
        known = [(shape.hold[:, k].sum(), k) for k, bone in enumerate(shape.bones) if bone in self.old]
        bone = max(known)[1]
        m = shape.seats[bone] @ self.old[shape.bones[bone]]
        return shapes.placed(m, shape.v, shape.n)

    def moved(self, shape):
        """Points and normals in New Vegas's stance, and who holds them there."""
        points, normals = self.stood(shape)
        hold = self.holds(shape, points)
        v, n = np.zeros_like(points, float), np.zeros_like(points, float)
        for k, bone in enumerate(self.order):
            some = hold[:, k:k + 1]
            if some.any():
                whole, turn, shift = self.ways[bone]
                v += some * (points @ whole + shift)
                n += some * (normals @ turn)
        names = sorted({self.names[b] for b in self.order})
        weights = np.zeros((len(points), len(names)))
        for k, bone in enumerate(self.order):
            weights[:, names.index(self.names[bone])] += hold[:, k]
        return v, unit(n), names, weights


def moves(raw):
    """What a .tri says: where its points are, and for each movement how far every point goes."""
    if raw[:8] != b'FRTRI003':
        raise ValueError(f'Unknown movements {raw[:8]}')
    points, faces, quads, _, _, uvs, _, listed = struct.unpack_from('<8I', raw, 8)
    still = np.frombuffer(raw, '<f4', 3 * points, 64).reshape(-1, 3)
    at = 64 + 12 * points + 12 * faces + 16 * quads + 8 * uvs + 12 * faces + 16 * quads
    out = {}
    for _ in range(listed):
        size, = struct.unpack_from('<I', raw, at)
        name = raw[at + 4:at + 4 + size].rstrip(b'\0').decode()
        step, = struct.unpack_from('<f', raw, at + 4 + size)
        at += 8 + size
        out[name] = np.frombuffer(raw, '<i2', 3 * points, at).reshape(-1, 3) * step
        at += 6 * points
    return still, out


def nearest(here, there):
    """For each row of the one list the closest row of the other."""
    return np.array([np.argmin(((there - row) ** 2).sum(1)) for row in here])


def followed(shape, plain, still, known):
    """A finished face has its points in another order than the file that moves it, and sometimes a few more.
    The plain part lies between them: it has the picture of the one and the places of the other."""
    if len(shape.v) == len(still):
        return known
    place = lambda s: np.c_[s.uv * 60, s.v]                     # the picture counts most, since a finished face has other features
    own = nearest(plain.v, still)[nearest(place(shape), place(plain))]
    return {name: way[own] for name, way in known.items()}


def spoken(known, count):
    """New Vegas's movements out of Fallout 4's, in metres."""
    still = np.zeros((count, 3))
    return {name: sum((known[k] * share for k, share in SPEAKS.get(name, {}).items() if k in known), still) / native.UNIT for name in (*SPOKEN, *LIDS)}


def ramped(grey, ramp, row):
    """A grey picture takes its colours from one row of another picture, whatever size that has."""
    last = len(ramp) - 1
    return np.dstack([ramp[min(last, int(row * len(ramp)))][(grey[..., 1] * last).astype(int)], grey[..., 3]])


class Pictures:
    """Fallout 4's pictures as rows of numbers between 0 and 1."""

    def __init__(self, files):
        self.files = files

    def read(self, name, kind='RGBA', side=FINE):
        row, raw = self.files.picture(stuff.path(name, 'textures'))
        seen = stuff.pixels(row, raw).convert(kind)
        side = min(side, max(seen.size))
        return np.asarray(seen.resize((side, side), Image.Resampling.BOX), float) / 255

    def bumps(self, name, shine='', side=FINE, much=.5):
        """New Vegas keeps the third number of a normal map, and the shine where there is room for a fourth."""
        xy = self.read(name, 'RGB', side)[..., :2] * 2 - 1 if name else np.zeros((4, 4, 2))
        z = np.sqrt(np.clip(1 - (xy ** 2).sum(2), .01, 1))
        gloss = self.read(shine, 'RGB', xy.shape[0])[..., 0] * much if shine else np.full(z.shape, .08)
        if gloss.shape != z.shape:
            gloss = np.asarray(Image.fromarray((gloss * 255).astype('u1')).resize(z.shape[::-1]), float) / 255
        return np.dstack([xy / 2 + .5, z / 2 + .5, gloss])


def taken(said):
    """The slots of the body that a garment takes."""
    bits, = struct.unpack_from('<I', said.get(b'BOD2', bytes(4)))
    return {30 + n for n in range(32) if bits >> n & 1}


def seen_at(colour, uv):
    """The usual colour at some places of a picture."""
    high, wide = colour.shape[:2]
    return np.median(colour[(uv[:, 1] % 1 * high).astype(int) % high, (uv[:, 0] % 1 * wide).astype(int) % wide, :3], 0)


class Character:
    def __init__(self, files, master, who):
        self.files, self.pictures, self.who = files, Pictures(files), who
        rows = {r.form: r for r in master.rows(KINDS, KINDS)}
        self.rows, self.kinds = {n: r.fields() for n, r in rows.items()}, {n: r.tag for n, r in rows.items()}
        named = lambda n: text(dict(self.rows[n]).get(b'EDID', b''))
        self.number = next(n for n, r in rows.items() if r.tag == b'NPC_' and named(n).lower() == who.lower())
        self.parts = {named(n).lower(): n for n, r in rows.items() if r.tag == b'HDPT'}
        said = dict(self.rows[self.number])
        self.woman = bool(struct.unpack_from('<I', said[b'ACBS'])[0] & 1)
        self.name = words(files).get(form(said[b'FULL']), who)
        self.race = form(said[b'RNAM'])
        kin = dict(self.rows[self.race])
        hair = form(said[b'HCLF']) if b'HCLF' in said else form(kin[b'HCLF'][4 * self.woman:][:4]) if b'HCLF' in kin else 0
        self.hair = struct.unpack('<f', dict(self.rows[hair])[b'CNAM'])[0] if hair in self.rows else .5
        self.bare = form(said.get(b'WNAM') or kin[b'WNAM'])     # the skin that shows where no clothes are
        self.partners = Partners(standing(files.read(SKELETON)), native.bones())
        self.covered = set()                                    # the slots of the body that the clothes take
        self.painted, self.neck = f'{PAINTED}\\fallout4.esm\\{self.number:08x}', None
        self.finished = shapes.read(files.read(f'{FACES}\\fallout4.esm\\{self.number:08x}.nif')).drawn

    def outfit(self, number):
        """The garments behind a number. Of a list that the game picks from, the first is taken."""
        kind = self.kinds[number]
        if kind == b'ARMO':
            yield number
        for key, value in self.rows[number]:
            if kind == b'OTFT' and key == b'INAM':
                for at in range(0, len(value), 4):
                    if form(value[at:at + 4]) in self.rows:
                        yield from self.outfit(form(value[at:at + 4]))
            elif kind == b'LVLI' and key == b'LVLO':
                if form(value[4:8]) in self.rows:
                    yield from self.outfit(form(value[4:8]))
                return

    def parts_of(self, garment):
        """The files of one garment that fit this person, each with the slots that it takes."""
        for key, value in self.rows[garment]:
            if key != b'MODL' or len(value) != 4:
                continue
            piece = self.rows[form(value)]
            fits = {form(v) for k, v in piece if k in (b'RNAM', b'MODL') and len(v) == 4}
            said = dict(piece)
            mesh = said.get(b'MOD3' if self.woman else b'MOD2') or said.get(b'MOD2')
            if mesh and (self.race in fits or HUMAN in fits):
                yield taken(said), stuff.path(text(mesh), 'meshes')

    def clothes(self):
        """Every shape that the person wears, and the skin that is left bare. Some coats take the hands and draw none."""
        taken_now, hands = set(), False
        clothes = dict(self.rows[self.number]).get(b'DOFT')               # who is only a voice, or a corpse, has none
        for garment in self.outfit(form(clothes)) if clothes else ():
            self.covered |= taken(dict(self.rows[garment]))
            for slots, mesh in self.parts_of(garment):
                taken_now |= slots
                for shape in shapes.read(self.files.read(mesh)).drawn:
                    hands = hands or any('Finger2' in bone for bone in shape.bones)
                    yield shape
        for slots, mesh in self.parts_of(self.bare):
            if BODY in slots and BODY not in taken_now or HANDS & slots and not hands:
                yield from shapes.read(self.files.read(mesh)).drawn

    def piece(self, shape, known=None):
        v, n, names, weights = self.partners.moved(shape)
        made = Piece(v / native.UNIT, np.c_[shape.uv[:, 0], 1 - shape.uv[:, 1]], shape.t, np.arange(len(v)), normals=n, weights=weights)
        if known is not None:
            made.moves = spoken(known, len(v))
        return names, made

    def skin(self, colour, shape):
        """Skin under the clothes takes the tone that the neck has already."""
        if self.neck is None:
            face = next(s for s in self.finished if self.head_part(s)[0] == FACE)
            self.neck = seen_at(self.pictures.read(f'{self.painted}_d.dds', 'RGB'), face.uv[face.v[:, 2] < NECK])
        much = self.neck / np.maximum(seen_at(colour, shape.uv), .02)
        return np.dstack([np.clip(colour[..., :3] * much, 0, 1), colour[..., 3:]])

    def ramped(self, grey, ramp, row):
        return ramped(grey, self.pictures.read(ramp, 'RGB', 512), row)

    def worn(self, shape):
        """One shape of the clothes with its pictures."""
        if shape.material:
            is_ = stuff.material(self.files.read(stuff.path(shape.material)))
            colour, bumps = self.pictures.read(is_.diffuse), self.pictures.bumps(is_.normal, is_.shine)
            cut = is_.cutout or is_.blend
            if is_.ramp:
                colour = self.ramped(colour, is_.ramp, is_.row)
        else:
            colour, bumps, cut = self.pictures.read(shape.textures[0]), self.pictures.bumps(shape.textures[1]), False
        if not cut:
            colour = colour[..., :3]
        if 'basehuman' in (shape.material + ''.join(shape.textures[:1])).lower():
            colour = self.skin(colour, shape)
        names, piece = self.piece(shape)
        return names, (piece, colour, bumps)

    def head_part(self, shape):
        """What a part of the finished face is, and how it moves."""
        number = self.parts.get(shape.name.lower())
        if number is None:
            return None, {}
        kind, known, is_moves, plain = None, {}, False, None
        for key, value in self.rows[number]:
            if key == b'PNAM':
                kind, = struct.unpack('<I', value)
            elif key == b'MODL':
                plain = shapes.read(self.files.read(stuff.path(text(value), 'meshes'))).drawn[0]
            elif key == b'NAM0':
                is_moves = struct.unpack('<I', value)[0] == 1
            elif key == b'NAM1' and is_moves:
                known = followed(shape, plain, *moves(self.files.read(stuff.path(text(value), 'meshes'))))
        return kind, known

    def made(self):
        """Every part: of the head {name: (piece, colour, bumps, kind)}, and what the body wears."""
        head, wears, bones = {}, {}, None
        for shape in self.clothes():
            bones, wears[f'wear{len(wears)}'] = self.worn(shape)
        for shape in self.finished:
            kind, known = self.head_part(shape)
            low = shape.name.lower()
            if kind == 0 and shape.textures and not any(word in low for word in ('eyes', 'mouth', 'hair')):
                wears[f'more{len(wears)}'] = self.worn(shape)[1]           # what else belongs to this head, such as the neck of a synth
            strands = kind == HAIR or kind == 0 and 'hair' in low
            if strands and shape.slots is not None:
                shape.t = shape.t[~np.isin(shape.slots, list(self.covered))]        # a hat hides the hair under it
                if not len(shape.t):
                    continue
                keep = np.unique(shape.t)
                shape.t = np.searchsorted(keep, shape.t)
                shape.v, shape.n, shape.uv, shape.hold = shape.v[keep], shape.n[keep], shape.uv[keep], shape.hold[keep]
                known = {name: way[keep] for name, way in known.items()}
            if kind == FACE:
                plain = r'textures\actors\character\basehuman{0}male\base{0}malehead_n.dds'.format('fe' if self.woman else '')
                bones, piece = self.piece(shape, known)
                keep = [bones.index(b) for b in mod.BONES]
                piece.weights = piece.weights[:, keep]
                piece.weights[:, 2] += 1 - piece.weights.sum(1)
                head['head'] = piece, self.pictures.read(f'{self.painted}_d.dds', 'RGB'), self.pictures.bumps(plain, f'{self.painted}_s.dds', much=.35), 'head'
            elif kind == REAR:
                wears['nape'] = self.worn(shape)[1]
            elif strands or kind == BEARD:
                shape.t = np.vstack([shape.t, shape.t[:, ::-1]])                   # Fallout 4 draws a lock from both sides
                colour = self.ramped(self.pictures.read(shape.textures[0]), HAIR_COLOURS, self.hair)
                bumps = self.pictures.bumps(shape.textures[1] if len(shape.textures) > 1 else '')
                head[{HAIR: 'hair', BEARD: 'beard'}.get(kind, 'hairline')] = self.piece(shape, known)[1], colour, bumps, 'hair' if kind == HAIR else 'beard'
            elif kind == EYES:
                _, eyes = self.piece(shape)
                colour, bumps = self.pictures.read(shape.textures[0], 'RGB'), self.pictures.bumps(shape.textures[1])
                for title, side in (('left', -1), ('right', 1)):
                    one = eyes.only(eyes.points[:, 0] * side > 0)
                    middle = (one.points.min(0) + one.points.max(0)) / 2
                    middle[1] = one.points[:, 1].max() - .0125                  # an eyeball is 25 millimetres wide
                    head[title] = rolling(one, middle), colour, bumps, 'eye'
            elif kind == TEETH:
                head['gums'] = self.piece(shape, known)[1], self.pictures.read(shape.textures[0], 'RGB'), self.pictures.bumps(shape.textures[1]), 'flesh'
            elif 'lashes' in low:
                _, piece = self.piece(shape, known)
                colour = np.zeros((8, 8, 4)) + (.05, .04, .04, 1)
                if shape.textures:
                    colour = self.pictures.read(shape.textures[0], 'RGBA', 256)
                head['lashes'] = piece, colour, self.pictures.bumps(''), 'beard'
        return head, wears, bones


def speck(like):
    """New Vegas wants a tongue, two rows of teeth and hair. Fallout 4's mouth is one piece and some are bald, so these are a single triangle deep inside the head."""
    at = like.points.mean(0) - (0, .03, 0)
    points = at + np.array([[0, 0, 0], [1e-4, 0, 0], [0, 0, 1e-4]])
    return Piece(points, np.zeros((3, 2)), np.array([[0, 1, 2]]), np.arange(3), normals=np.tile([0., 1, 0], (3, 1)), weights=np.ones((3, 1)))


class Looks(mod.Looks):
    """The files and the records of one character. What they wear belongs to them, so the hands come with it."""
    EXTRA = 'hairline', 'lashes', 'beard'

    def __init__(self, name, parts, folder, first, woman):
        super().__init__(name, parts, folder, first)
        self.SEX = b'FNAM' if woman else b'MNAM'
        self.forms = {kind: first + k for k, kind in enumerate(('race', 'hair', 'eyes', 'hairline', 'lashes', 'beard', 'suit'))}

    def extras(self):
        return [p for p in self.EXTRA if p in self.parts]

    def records(self, race):
        said = lambda what: [('EDID', f'FCCast_{self.name}_{what}'), ('FULL', self.name.title())]
        mesh = lambda part: ('MODL', self.path(part) + '.nif')
        return {'HAIR': mod.record('HAIR', self.forms['hair'], [*said('hair'), mesh('hair'), ('ICON', self.path('hair') + '.dds'), ('DATA', b'\0')]),
                'HDPT': b''.join(mod.record('HDPT', self.forms[p], [*said(p), mesh(p), ('DATA', b'\0')]) for p in self.extras()),
                'EYES': mod.record('EYES', self.forms['eyes'], [*said('eyes'), ('ICON', self.path('left') + '.dds'), ('DATA', b'\0')]),
                'RACE': self.race(race)}

    def garment(self, source, title):
        rows = []
        for tag, value in source:
            if tag in (b'MODS', b'MO2S', b'MO3S', b'MO4S', b'MODT', b'MO2T', b'MO3T', b'MO4T', b'BIPL', b'SCRI', b'EITM'):
                continue
            value = {b'EDID': f'FCCast_{self.name}_suit', b'FULL': title, b'MODL': self.path('suit') + '.nif', b'MOD3': self.path('suit') + '.nif'}.get(tag, value)
            rows.append((tag, struct.pack('<I', BODY_SLOTS) + value[4:] if tag == b'BMDT' else value))
        return mod.record('ARMO', self.forms['suit'], rows)

    def face(self):
        """What the record of a person says about the head."""
        return [*(('PNAM', self.forms[p]) for p in self.extras()), ('HNAM', self.forms['hair']), ('LNAM', struct.pack('<f', .5)), ('ENAM', self.forms['eyes']), ('HCLR', bytes((128, 128, 128, 0)))]


def convert(who, folder, first):
    """Writes the files of a character and gives back their records and what stands in the record of the person."""
    files = Files()
    person = Character(files, Master(data() / 'Fallout4.esm'), who)
    head, wears, bones = person.made()
    for part, kind in (('lower', 'flesh'), ('upper', 'flesh'), ('tongue', 'flesh'), ('hair', 'hair')):
        head.setdefault(part, (speck(head['gums'][0]), np.full((8, 8, 3), .3), None, kind))
    looks = Looks(who.lower(), head, folder, first, person.woman)
    for part in [p for p, (_, _, bumps, _) in head.items() if bumps is None]:
        head[part] = (*head[part][:2], np.zeros((8, 8, 4)) + (.5, .5, 1, .1), head[part][3])
    looks.write()
    looks.dress(bones, wears)
    told = dict(who=who, name=person.name, woman=person.woman, form=f'{person.number:08x}',
                parts={k: [len(p.points), len(p.faces), sum(1 for m in p.moves.values() if np.abs(m).max() > 1e-6)] for k, (p, *_) in {**head, **wears}.items()})
    return looks, person, told


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('who')
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    print(json.dumps(convert(args.who, args.folder, 2 << 24 | 0xf00)[2]))
