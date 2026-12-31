"""Whole-body movements for the ring, made on the player's own PC from the movements of their game.

New Vegas sorts a movement by the name written inside its file. Only "SpecialIdle_..." may be played whenever one likes; a fist named "AttackLeft_B"
belongs to the fight of the game itself, and its marks ("Hit", "Decal") call for a weapon that nobody holds here. So each fist is copied under a free
name, without these marks and without the switches that show or hide a weapon. A fall and a getting up are put together from poses of the game.
"""
import io, pickle, time
from pathlib import Path
import numpy as np
import build                                                              # opens the way to map-world's own modules
from shapes import taken
time.clock = time.perf_counter                                           # pyffi still asks for it
from pyffi.formats.nif import NifFormat as nif

GAME, OURS = 'meshes\\characters\\_male\\', 'IdleAnims\\FCRing\\'
FALL, RISE, BEHIND, STEAM, COLD, SHOT, ICE = (f'made: {what}' for what in 'fall rise behind steam cold shot ice'.split())       # in place of a file of the game
STRUCK, FLOOR = 'idleanims\\mt_hittorso', 'idleanims\\mt_knockdownfaceup'
READY, LOW, CROSS, HOOK, HOSE, PISTOL, FIRES = 'h2haim', 'sneakh2haim', 'h2hattackright_b', 'h2hattackrightpower', '2hhaim', '1hpaimis', '1hpattackrightis'
SEAM, PICTURES = 1 / 30, 30                                              # a loop begins and ends one picture inside the movement; pictures a second
HEARD = (b'Sound:', b'Enum: Left', b'Enum: Right')                       # what may still be heard: the swing of an arm, and steps
TURNS = b'NiTransformController'

def opened(raw):
    data = nif.Data()
    data.read(io.BytesIO(raw))
    return data
def closed(data):
    out = io.BytesIO()
    data.write(out)
    return out.getvalue()

def named(movement, name, marks, goes_on):
    """A free name, and what happens when. One that goes on is told where its loop begins and ends."""
    movement.name = f'SpecialIdle_FCRing{name}'.encode()
    movement.cycle_type = 2
    end = movement.stop_time
    marks = [(0., b'start'), *marks, (end, b'end')]
    if goes_on: marks += [(goes_on, b'Startloop'), (end - SEAM, b'Endloop')]
    marks.sort(key=lambda mark: mark[0])
    keys = movement.text_keys
    keys.num_text_keys = len(marks)
    keys.text_keys.update_size()
    for key, (at, words) in zip(keys.text_keys, marks): key.time, key.value = at, words

def limbs(movement, bones):
    """Keeps only the bones of the body: (interpolator, controller, priority, bone) of each."""
    movement.num_controlled_blocks = len(bones)
    movement.controlled_blocks.update_size()
    for block, (between, controller, priority, bone) in zip(movement.controlled_blocks, bones):
        block.interpolator, block.controller, block.priority, block.node_name, block.controller_type = between, controller, priority, bone, TURNS
        block.property_type = block.variable_1 = block.variable_2 = b''

def bones_of(movement):
    return [(k.interpolator, k.controller, k.priority, k.get_node_name()) for k in movement.controlled_blocks if k.get_controller_type() == TURNS]

def copied(raw, name, goes_on):
    """A movement of the game under a free name."""
    data = opened(raw)
    movement = data.roots[0]
    limbs(movement, bones_of(movement))
    named(movement, name, [(key.time, bytes(key.value)) for key in movement.text_keys.text_keys if bytes(key.value).startswith(HEARD)], SEAM if goes_on else 0)
    return closed(data)

def on_the_curve(points, share):
    """A place on the smooth curve through whose points the game packs a movement: a cubic B-spline that begins and ends in its outer points."""
    last = len(points) - 1
    spans = last - 2
    at = min(share * spans, spans - 1e-6)
    first = int(at)
    knot = lambda k: float(np.clip(k - 3, 0, spans))
    near = [points[first + k] for k in range(4)]
    for level in range(1, 4):
        for k in range(3, level - 1, -1):
            low, high = knot(k + first), knot(k + first + 4 - level)
            part = (at - low) / (high - low)
            near[k] = (1 - part) * near[k - 1] + part * near[k]
    return near[3]

def between_keys(times, values, at):
    k = int(np.clip(np.searchsorted(times, at), 1, max(1, len(times) - 1)))
    if len(times) == 1: return values[0]
    part = np.clip((at - times[k - 1]) / (times[k] - times[k - 1]), 0, 1)
    after = values[k]
    if len(after) == 4 and after @ values[k - 1] < 0: after = -after
    return values[k - 1] * (1 - part) + after * part

def pose(movement, at):
    """How every bone is turned and where it is, against its parent: {bone: (turn, place)}. What a movement leaves alone is None."""
    known = lambda *numbers: np.array(numbers) if abs(numbers[0]) < 1e10 else None
    got = {}
    for between, _, _, bone in bones_of(movement):
        turn, place = known(*(getattr(between.rotation, k) for k in 'wxyz')), known(*(getattr(between.translation, k) for k in 'xyz'))
        if isinstance(between, nif.NiBSplineCompTransformInterpolator):
            share = float(np.clip((at - between.start_time) / (between.stop_time - between.start_time), 0, 1))
            turns, places = np.array(list(between.get_rotations())), np.array(list(between.get_translations()))
            if len(turns): turn = on_the_curve(turns, share)
            if len(places): place = on_the_curve(places, share)
        elif between.data:
            turns, places = between.data.quaternion_keys, between.data.translations.keys
            if between.data.num_rotation_keys and len(turns):
                turn = between_keys([k.time for k in turns], [np.array([k.value.w, k.value.x, k.value.y, k.value.z]) for k in turns], at)
            if len(places): place = between_keys([k.time for k in places], [np.array([k.value.x, k.value.y, k.value.z]) for k in places], at)
        got[bone] = (None if turn is None else turn / np.linalg.norm(turn), place)
    return got

def halfway(one, other, share):
    """A pose between two others."""
    got = {}
    for bone in one.keys() | other.keys():
        (turn, place), (turn2, place2) = one.get(bone, (None, None)), other.get(bone, (None, None))
        if turn is not None and turn2 is not None:
            turn = turn * (1 - share) + turn2 * share * (1 if turn @ turn2 >= 0 else -1)
            turn /= np.linalg.norm(turn)
        if place is not None and place2 is not None: place = place * (1 - share) + place2 * share
        got[bone] = (turn if turn is not None else turn2, place if place is not None else place2)
    return got

def drawn(like, name, seconds, pose_at, goes_on=0.):
    """A movement of our own, picture by picture. ``like`` is a file of the game that has the same bones."""
    data = opened(like)
    movement = data.roots[0]
    times = np.linspace(0, seconds, round(seconds * PICTURES) + 1)
    poses = [pose_at(t) for t in times]
    made = []
    for bone, (turn, place) in sorted(poses[0].items()):
        between = nif.NiTransformInterpolator()
        keys = between.data = nif.NiTransformData()
        between.scale = 1.
        if turn is not None:
            keys.num_rotation_keys = len(times)
            keys.rotation_type = 1
            keys.quaternion_keys.update_size()
            before = turn
            (between.rotation.w, between.rotation.x, between.rotation.y, between.rotation.z) = map(float, turn)
            for key, at, whole in zip(keys.quaternion_keys, times, poses):
                now = whole[bone][0]
                now = now if now @ before >= 0 else -now
                before = now
                key.time = float(at)
                key.value.w, key.value.x, key.value.y, key.value.z = map(float, now)
        if place is not None:
            keys.translations.num_keys = len(times)
            keys.translations.interpolation = 1
            keys.translations.keys.update_size()
            (between.translation.x, between.translation.y, between.translation.z) = map(float, place)
            for key, at, whole in zip(keys.translations.keys, times, poses):
                key.time = float(at)
                key.value.x, key.value.y, key.value.z = map(float, whole[bone][1])
        made.append((between, None, 50, bone))
    limbs(movement, made)
    movement.start_time, movement.stop_time = 0., float(seconds)
    named(movement, name, [], goes_on)
    return closed(data)

ROOT, BODY = b'Bip01', b'Bip01 NonAccum'                                  # the body's place in the world, which the rules of the ring decide, and the body itself

def on_the_spot(whole):
    whole = dict(whole)
    whole[ROOT] = (np.array([1., 0, 0, 0]), np.zeros(3))
    return whole

def fall(struck, floor, name):
    """Hit, tipped over backwards, down on the back, and there one stays."""
    begins, down, stays = .10, .58, .95
    upright, flat = opened(struck).roots[0], pose(opened(floor).roots[0], 0)
    def pose_at(t):
        if t < begins: return on_the_spot(pose(upright, t * 1.6))
        falls = min((t - begins) / (down - begins), 1)
        whole = on_the_spot(halfway(pose(upright, .16), flat, falls ** 1.7))
        turn, place = whole[BODY]
        bounce = max(0., np.sin((t - down) / .22 * np.pi)) * 5 if down < t < down + .22 else 0
        whole[BODY] = (turn, place + np.array([0, 0, bounce]))
        return whole
    return drawn(floor, name, stays + .5, pose_at, stays)

def rise(floor, name):
    """Up again: the game's own way, begun where it begins to move, and a little quicker."""
    begins, seconds = .30, 1.36
    movement = opened(floor).roots[0]
    pace = (movement.stop_time - begins) / seconds
    return drawn(floor, name, seconds, lambda t: on_the_spot(pose(movement, begins + t * pace)))

def from_the_game(files):
    """The game's own files. Looking through its archives takes a while, so what was found once is kept beside the other half-made things."""
    kept = Path(__file__).with_name('obj') / 'movements.pickle'
    have = pickle.loads(kept.read_bytes()) if kept.exists() else {}
    if missing := files - have.keys():
        have |= taken(missing)
        kept.write_bytes(pickle.dumps(have))
    return have

def leant(whole, angle, lift=0.):
    """The whole body leant forward by an angle, and lifted."""
    # about the line from left to right
    turn, place = whole[BODY]
    w, x, y, z = turn
    c, s = np.cos(angle / 2), -np.sin(angle / 2)
    whole = dict(whole)
    whole[BODY] = (np.array([c * w - s * x, c * x + s * w, c * y - s * z, c * z + s * y]), place + np.array([0, 0, lift]))
    return whole

def soft(t, begins, ends):
    share = float(np.clip((t - begins) / (ends - begins), 0, 1))
    return share * share * (3 - 2 * share)

def through(scenes, t):
    """One pose after the other: scenes are (from when on it is reached, how long the way there takes, what the body does by then)."""
    whole = {bone: held for _, _, act in reversed(scenes) for bone, held in act(0).items()} | scenes[0][2](t)            # a hand that holds something later has to know from the start
    for at, way, act in scenes[1:]:
        if t > at - way: whole = halfway(whole, act(t), soft(t, at - way, at))
    return whole

def specials(raw):
    """What only one of the four can do. The moments are those of the moves in fighters.hpp."""
    file = lambda name: raw[f'{GAME}{name}.kf']
    move = {name: opened(file(name)).roots[0] for name in (READY, LOW, CROSS, HOOK, HOSE, PISTOL, FIRES, STRUCK)}
    held = lambda name, at=0.: (lambda t, whole=pose(move[name], at): whole)
    runs = lambda name, begins: (lambda t: pose(move[name], float(np.clip(t - begins, 0, move[name].stop_time))))
    lean = lambda act, angle, lift=0.: (lambda t: leant(act(t), angle, lift))
    make = lambda seconds, scenes, goes_on=0.: (lambda name: drawn(file(READY), name, seconds, lambda t: on_the_spot(through(scenes, t)), goes_on))
    ready, low = held(READY), held(LOW)
    shiver = lambda t, whole=pose(move[STRUCK], .3): whole
    return {BEHIND: make(1.68, ((0, 0, ready), (.26, .24, low), (.58, .10, runs(CROSS, .57)))),                                        # down behind the table, and up with a fist
            STEAM: make(1.65, ((0, 0, ready), (.26, .22, low), (.40, .12, lean(held(HOOK, .30), .55, 6)), (.78, .10, lean(held(HOOK, .47), .35, 4)), (1.10, .26, held(HOOK, .75)), (1.60, .40, ready))),
            COLD: make(1.40, ((0, 0, ready), (.40, .30, held(HOSE)), (.62, .08, lean(held(HOSE), -.10)), (.95, .25, held(HOSE)), (1.36, .30, ready))),
            SHOT: make(1.35, ((0, 0, ready), (.36, .26, held(PISTOL)), (.56, .01, runs(FIRES, .55)), (.95, .15, held(PISTOL)), (1.32, .30, ready))),
            ICE: make(.60, ((0, 0, shiver),), .30)}

def written(folder, acts):
    """Everything of ours into the mod; each one is (name, the game's file or what is made, how often it goes on)."""
    sources = {STRUCK, FLOOR, READY, LOW, CROSS, HOOK, HOSE, PISTOL, FIRES}
    made = {FALL: lambda name: fall(raw[f'{GAME}{STRUCK}.kf'], raw[f'{GAME}{FLOOR}.kf'], name), RISE: lambda name: rise(raw[f'{GAME}{FLOOR}.kf'], name)}
    raw = from_the_game({f'{GAME}{file}.kf' for file in sources | {file for _, file, _ in acts if not file.startswith('made: ')}})
    made |= specials(raw)
    folder.mkdir(parents=True, exist_ok=True)
    for name, file, times in acts:
        (folder / f'{name}.kf').write_bytes(made[file](name) if file in made else copied(raw[f'{GAME}{file}.kf'], name, times > 0))
