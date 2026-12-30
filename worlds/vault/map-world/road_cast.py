"""The four road encounters use new actors in the truck's cell.

The caller sets shapes.DATA to the private project's Data folder before
importing folk. Build this with the stop so its clothes are available.
Add the groups to hall.ordered and the actors to FCRoad's persistent group.
Only the generator lives in Git. No game resources are cached alongside it.
"""
from math import cos, pi, radians, sin
from pathlib import Path
import struct
import sys

import numpy as np

import build
import shapes
from wastes.crosscountry.records import group, rec, sub


PERSON = build.OWN | 0x18A0
PACKAGE = build.OWN | 0x18A4
VOICE = build.OWN | 0x18A8
HERE = build.OWN | 0x18B0
IDLE = build.OWN | 0x18C0
CHILD = .8
NAMES = ('Boy', 'Bride', 'Flagger', 'Survivor')
ACTIONS = ('Signal', 'Apology', 'Steer', 'Brace', 'Hail', 'Shelter', 'Shiver', 'Shield')
HAND = np.array([5.6, 1.7, 0.])
P = struct.pack


def tools():
    """Use the ring's key writer and the pool scene's two-joint solver."""
    vault = Path(__file__).resolve().parents[1]
    previous = sys.path[:]
    try:
        sys.path[:0] = [str(vault / 'ring'), str(vault / 'scene')]
        import movements
        import rig
        return movements, rig
    finally:
        sys.path[:] = previous


def sources(data):
    """Never fall back to the installed game or mix two input directories."""
    folder = Path(data if data is not None else shapes.DATA)
    if 'local' not in folder.parts:
        raise ValueError('Set shapes.DATA to the project-local test input before importing folk')
    if not (folder / 'FalloutNV.esm').is_file():
        raise FileNotFoundError('Project-local FalloutNV.esm is required')
    if Path(shapes.DATA) != folder:
        raise ValueError('Pass the same project-local Data path used by shapes')
    import faces
    import folk
    if Path(faces.DATA) != folder or Path(folk.DATA) != folder:
        raise ValueError('The face and actor builders were initialized with a different Data folder')
    return faces, folk


def actors(faces, folk):
    """A boy in the game's own clothes for children, and three grown people with unused faces. Human scale keeps the props in reach."""
    looks = (
        faces.Face(0x42C4, 0, 0, 4, 1., 0x60232, (34, 24, 18), 0, 0x4252),
        faces.Face(faces.ASIAN, 0, 1, 2, 1.22, 0x5DC6B, (33, 22, 16), 0, 0x4256),
        faces.Face(faces.AFRICAN, 0, 1, 7, 1.18, 0x5DC78, (26, 19, 20), 0, 0x4256),
        faces.Face(faces.CAUCASIAN, 0, 1, 10, 1.24, 0x32D37, (119, 81, 54), 0, 0x4256),
    )
    clothes = (0x340F8, 'dress', 'driver', 'plaid')
    for index, (name, face, outfit) in enumerate(zip(NAMES, looks, clothes)):
        at = (80 * index, 3600, -220, 180)
        yield folk.Person(name, face.woman, face, at, 0, (outfit,), 0, None, True)


class Poses:
    """Coordinates in the actor's frame. X right, Y forward, Z up."""

    def __init__(self):
        self.motion, self.rig = tools()
        idle = self.motion.GAME + r'locomotion\mtidle.kf'
        fist = self.motion.GAME + r'h2haim.kf'
        skeleton = self.rig.SKELETON
        files = shapes.taken({idle, fist, skeleton})
        self.like = files[idle]

        # Skeleton's normal constructor uses a shared intermediate file.
        # This build keeps its one skeleton and two source poses in memory.
        class Body(self.rig.Skeleton):
            def __init__(self, root):
                self.above = {}
                self.rest = {}
                self.order = []
                self._read(root, None)

        self.body = Body(self.motion.opened(files[skeleton]).roots[0])
        pose = self.motion.pose
        self.rest = self.motion.on_the_spot(pose(self.motion.opened(self.like).roots[0], 0))
        closed = pose(self.motion.opened(files[fist]).roots[0], 0)
        self.fingers = {bone: value for bone, value in closed.items() if b'Finger' in bone}

    def grasp(self, whole, side, point, elbow, forward, palm):
        """Place the inside of the curled fingers on a handle, not the wrist."""
        frame = self.rig.frame(np.array(forward, float), np.array(palm, float))
        wrist = np.asarray(point) - frame @ HAND
        pose = self.body.reach(whole, side + ' arm', wrist, elbow, frame)
        prefix = f'Bip01 {side} '.encode()
        for bone, (turn, _) in self.fingers.items():
            if bone.startswith(prefix):
                pose[bone] = turn, self.body.held(whole, bone)[1]
        return pose

    def look(self, whole, turn, nod):
        head = b'Bip01 Head'
        whole = self.body.turned(whole, head, (0, 0, 1), turn)
        return self.body.turned(whole, head, (1, 0, 0), nod)

    def lamp(self, close, wave):
        # The boy faces the cab at (76, -2) and is four fifths of this body, so
        # the fixed world handle is (90, -20, 88). The lantern swings underneath.
        pose = self.grasp(self.rest, 'L', (-18, 22, 110), (-1, 0, -1),
                          (0, .86, .5), (0, .5, -.86))
        if close:
            pose = self.look(pose, 19 + 3 * wave, -22 + 3 * wave)
            return self.body.reach(pose, 'R arm', (8, 12, 92), (1, 0, -1))
        pose = self.look(pose, -9, 4 + 2 * wave)
        stop = self.rig.frame(np.array((0., 0., 1.)), np.array((0., 1., 0.)))
        return self.body.reach(pose, 'R arm', (23 + 9 * wave, 14, 122),
                               (1, 0, -1), stop)

    def wheel(self, close, wave):
        # The standing pelvis is at 66.3. Sit down to 42.3, with both feet
        # forward in the footwell and the head below the roof at about 105.
        pose = dict(self.rest)
        turn, place = self.rest[self.rig.BODY]
        pose[self.rig.BODY] = turn, place + (0, 0, -24)
        for side, direction in (('L', -1), ('R', 1)):
            pose = self.body.reach(pose, side + ' leg', (direction * 9, 45, 30),
                                   (direction * .18, 1, 1))
            # Car origin (27,185), wheel centre (27,169,81). Grip both
            # sides of its tilted rim at ten and two, then lock the elbows.
            up = (.54 if close else .31) + direction * .12 * wave
            across = np.sqrt(1 - up * up)
            handle = (direction * 11 * across, 16 - 2 * up, 81 + 10 * up)
            pose = self.grasp(pose, side, handle, (direction, 0, -1),
                              (0, 1, .28), (-direction, 0, 0))
        return self.look(pose, (14 if close else 3) * wave, -6 if close else 1)

    def bridge(self, close, wave):
        pose = self.body.reach(self.rest, 'L arm', (3, 14, 76), (-1, 0, -1))
        if close:
            # The near span drops. Cover the head with the signalling arm.
            pose = self.look(pose, 24, -28 + 2 * wave)
            return self.body.reach(pose, 'R arm', (-4, 15, 119 + wave), (1, 0, .6))
        pose = self.look(pose, -8 * wave, 5)
        return self.body.reach(pose, 'R arm', (20, 23, 104 + 13 * wave), (1, 0, -1))

    def cold(self, close, wave):
        pose = self.look(self.rest, 9 if close else -13, -14 + 3 * wave)
        pose = self.body.reach(pose, 'L arm', (9, 13, 88 + wave), (-1, 0, -1))
        if close:
            return self.body.reach(pose, 'R arm', (0, 16, 112 + wave), (1, 0, 0))
        return self.body.reach(pose, 'R arm', (-11, 12, 95 + wave), (1, 0, -1))

    def movement(self, index):
        scene = (self.lamp, self.wheel, self.bridge, self.cold)[index // 2]
        close = index % 2
        period = (1.6, 2.2, 2.4, 1.4, 1.2, 1.8, .6, .8)[index]
        seam = self.motion.SEAM

        def at(t):
            phase = np.clip((t - seam) / period, 0., 1.)
            pose = scene(close, sin(2 * pi * phase))
            # Track rotations in the full rig, but leave the length of each
            # bone alone. Only the actor's body needs an offset to sit down.
            return {bone: (self.body.held(pose, bone)[0], offset)
                    for bone, (_, offset) in pose.items()}

        name = 'Road' + ACTIONS[index]
        return self.motion.drawn(self.like, name, period + 2 * seam, at, seam)

LACE = build.OWN | 0x18D0
LACE_HERE = build.OWN | 0x18D1


def veil():
    """The torn strip from the driver's crown to the moving window knot."""
    import hazards
    lace = hazards.Coachwork()
    centre = hazards.curve(((27, 182, 102), (36, 191, 99), (48, 192, 89),
                            (60, 185, 82), hazards.KNOT), 33)
    band = np.linspace(-1., 1., 17)
    rows = []
    uv = []
    for along, (x, y, z) in enumerate(centre):
        part = along / (len(centre) - 1)
        width = (6.7 - 4.3 * part) * band
        # A pleat leaves the comb, slips over the seat and gathers at the rose.
        folds = .75 * np.sin(3 * pi * band + part * pi) * sin(pi * part)
        tear = 1.8 * np.maximum(band, 0) ** 4 * sin(17 * pi * part) * sin(pi * part)
        angle = part * pi / 2
        rows.append(np.c_[x + width * sin(angle), y + width * cos(angle) + tear, z + folds])
        uv.append(np.c_[(band + 1) / 2, np.full_like(band, part - 1)])
    lace.surface(rows, hazards.IVORY, 'tulle', both=True, uv=uv)
    for edge in (0, -1):
        lace.rod(np.asarray(rows)[:, edge], .4, hazards.IVORY, 'pearl', 6, caps=False)
    return lace.meshes()


def placement(kind, number, title, base, position, scale=1):
    x, y, z, angle = position
    fields = sub('EDID', 'FCRoad' + title + 'Ref') + sub('NAME', base)
    # A child is four fifths of a grown body. The game's own children leave that to the place they stand in.
    if scale != 1:
        fields += sub('XSCL', P('<f', scale))
    fields += sub('DATA', P('<6f', x, y, z, 0, 0, radians(angle)))
    return rec(kind, number, fields, 0xC00)


def material(data=None):
    """Build the records, new artwork and keyframes together in memory."""
    faces, folk = sources(data)
    poses = Poses()
    people = []
    packages = []
    voices = []
    idles = []
    references = []
    files = {}
    for index, person in enumerate(actors(faces, folk)):
        plain = faces.book()['NPC_', folk.PLAIN[person.woman]]
        numbers = PERSON + index, PACKAGE + index, VOICE + index
        people.append(folk._person(index, person, plain, ids=numbers))
        label = 'FCRoad' + person.name
        packages.append(folk._routine(PACKAGE + index, label + 'Wait', 0, True, 0))
        voice = sub('EDID', label + 'Voice') + sub('DNAM', bytes([1 + 2 * person.woman]))
        voices.append(rec('VTYP', VOICE + index, voice))
        references.append(placement('ACHR', HERE + index, person.name, PERSON + index, person.at, CHILD if person.face.race in faces.CHILDREN else 1))
        if person.face.race in faces.CHILDREN:
            continue
        for path, pixels in faces.skins(person.face, build.PLUGIN, PERSON + index):
            files[Path(path.replace('\\', '/'))] = pixels

    for index, name in enumerate(ACTIONS):
        path = Path('Characters/_Male/IdleAnims/FCRoad') / (name + '.kf')
        files[Path('meshes') / path] = poses.movement(index)
        entry = sub('EDID', 'FCRoad' + name) + sub('MODL', str(path).replace('/', '\\'))
        entry += sub('ANAM', bytes(8)) + sub('DATA', bytes((0x47, 255, 255, 0, 0, 0, 0, 0)))
        idles.append(rec('IDLE', IDLE + index, entry))

    mesh = veil()
    points = np.vstack([piece.v for piece in mesh])
    low = np.floor(points.min(0)).astype(int)
    high = np.ceil(points.max(0)).astype(int)
    model = Path(build.FOLDER) / 'NightRoad' / 'BridalLace.nif'
    fields = sub('EDID', 'FCRoadBridalLace') + sub('OBND', P('<6h', *low, *high))
    fields += sub('MODL', str(model).replace('/', '\\'))
    files[Path('meshes') / model] = build.nif.static('FCRoadBridalLace', mesh)
    references.append(placement('REFR', LACE_HERE, 'BridalLace', LACE, (0, 3600, -220, 0)))

    groups = group('STAT', 0, rec('STAT', LACE, fields))
    groups += group('NPC_', 0, b''.join(people))
    groups += group('IDLE', 0, b''.join(idles))
    groups += group('PACK', 0, b''.join(packages))
    groups += group('VTYP', 0, b''.join(voices))
    return groups, b''.join(references), files


def made(out, data=None):
    """Return groups and initially disabled persistent rows. Only write new files."""
    groups, references, files = material(data)
    out = Path(out)
    for path in files:
        if (out / path).exists():
            raise FileExistsError(f'Road cast output already exists at {path}')
    for path, raw in files.items():
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
    return groups, references
