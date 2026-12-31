"""Bakes the scene for the game into mod/: python bake.py

The people's movements become files the game plays, everything else becomes tracks in House.scene, sixty pictures a second, which plugin.cpp runs.
What somebody holds is written as seen from their hand, so that it stays in the hand however the game moves it.
"""
import pickle, struct
from pathlib import Path
import numpy as np
import house as h
import crowd
import movements
import build as b
import props, twice
from keys import matrix, quaternion
from rig import ROOT
from wastes.crosscountry.records import group, rec, sub

P, OWN, OUT = struct.pack, crowd.OWN, Path(__file__).with_name('mod')
CELL, STAND, LAMP, LAMP_HERE, IDLE, SET, SET_HERE = OWN | 0x800, OWN | 0x801, OWN | 0x820, OWN | 0x830, OWN | 0x880, OWN | 0x900, OWN | 0xA00
RATE, LEAD = 60, 1.2                                                     # everybody holds their first pose so long, until the game has blended into it

# What hangs in the room without a body of its own: name in house.things, the game's model.
BALLS = 'Clutter\\Billiards\\'
MODELS = {'Cue': r'Weapons\2HandMelee\PoolCue.nif', 'Lamp': r'FCHouse\Lamp.nif', 'Gun': r'Weapons\1HandPistol\357Revolver.nif', 'Hat': r'Armor\Headgear\CowboyHat\CowboyHat2Go.nif',
          'Tooth': r'Clutter\RaiderDressing\Tooth.nif', 'White': BALLS + 'PoolCueBall.nif', '4': BALLS + 'Pool2Ball.nif', '5': BALLS + 'Pool5Ball.nif', '6': BALLS + 'Pool10Ball.nif',
          'Cup': r'Clutter\Cafeteria\CoffeeMug01.nif', 'Bullet': r'FCHouse\Bullet.nif'}
LIFTS = {'Cup': (0, 0, 8.2)}                                             # the mug's own middle is its rim
HANDS = (('Odile', b'Bip01 R Hand'), ('Odile', b'Bip01 L Hand'), ('Third', b'Bip01 R Hand'))
def held(name, t):
    """In which of HANDS a thing is, or -1."""
    if name == 'Cup': return 0 if h.Takes <= t <= h.Lowered else -1
    if name == 'Cue': return 1 if h.Caught <= t < h.Aims - .45 else 0 if h.Aims - .1 <= t < h.Strikes + .45 else -1
    if name == 'Gun': return 2 if t < h.Disarmed else -1
    return -1

def tracks():
    moments = np.arange(0, h.SECONDS + .5 / RATE, 1 / RATE)
    names = list(h.PEOPLE)
    said = [b'FCS1', P('<3fi', h.SECONDS, RATE, LEAD, len(moments)), P('<i', len(h.CUTS)) + P(f'<{len(h.CUTS)}f', *h.CUTS)]
    said += [P('<7f', *eyes, *seen, wide) for eyes, seen, wide in map(h.camera, moments)]
    said.append(P('<i', len(names)))
    stood, hand = {}, {}
    for t in moments:
        for name in names:
            where, whole = h.PEOPLE[name](t)
            stood[name, t] = P('<4f', *where.at, where.turn % 360)
            world = h.body.world(whole)
            for who, bone in HANDS:
                if who == name: hand[who, bone, t] = where.m @ world[bone][0], where.room(world[bone][1])
    for k, name in enumerate(names): said += [P('<2i', (crowd.HERE + k) & 0xffffff, (IDLE + k) & 0xffffff)] + [stood[name, t] for t in moments]
    said.append(P('<i', len(HANDS)) + b''.join(P('<i32s', names.index(who), bone) for who, bone in HANDS))
    said.append(P('<i', len(MODELS)))
    got = [h.things(t) for t in moments]
    for name, path in MODELS.items():
        said.append(P('<96s', path.encode()))
        for t, now in zip(moments, got):
            place, turn = now.get(name, (np.zeros(3), np.array([1., 0, 0, 0])))
            place = np.asarray(place, float) + matrix(turn) @ np.asarray(LIFTS.get(name, (0, 0, 0)), float)
            which = held(name, t)
            if which >= 0:
                m, at = hand[(*HANDS[which], t)]
                place, turn = m.T @ (place - at), quaternion(m.T @ matrix(turn))
            said.append(P('<9f', *place, *turn, float(name in now), which))
    said.append(P('<2i', LAMP_HERE & 0xffffff, list(MODELS).index('Lamp')))
    return b''.join(said)

def acted(k, name):
    """One person's ten seconds as a movement of the game."""
    like = h.raw[f'{h.GAME}{h.FILES["idle"]}.kf']
    bones = {*h.act('idle', 0), *h.FIST}
    known = h.act('idle', 0)
    def pose_at(t):
        whole = h.PEOPLE[name](float(np.clip(t - LEAD, 0, h.SECONDS)))[1]
        return {bone: (h.body.held(whole, bone)[0], h.body.held(whole, bone)[1] if known.get(bone, (None, None))[1] is not None else None) for bone in bones}
    long = LEAD + h.SECONDS
    return movements.drawn(like, f'House{name}', long + .6, pose_at, long + .05)

def shade():
    """A green tin shade with a bulb in it, hanging from its own top."""
    around = np.linspace(0, 2 * np.pi, 25)
    ring = lambda r, z: np.stack([r * np.cos(around), r * np.sin(around), np.full(25, z)], 1)
    def skin(rows, colour, inside=False):
        places = np.vstack(rows); faces = []
        for i in range(len(rows) - 1):
            for k in range(24):
                a, c = i * 25 + k, (i + 1) * 25 + k
                faces += [(a, c, a + 1), (a + 1, c, c + 1)] if not inside else [(a, a + 1, c), (a + 1, c + 1, c)]
        return places, np.array(faces), colour
    return [skin([ring(2, 6), ring(3, 3), ring(7, 1), ring(17, -9), ring(17.4, -10)], (.10, .24, .17)), skin([ring(17, -10), ring(16.4, -9), ring(6.5, 0), ring(1, 1)], (.95, .9, .75), True)], skin([ring(.5, 0), ring(2.6, -3), ring(3.2, -6), ring(2, -8.5), ring(.1, -9.4)], (1, .93, .7))

def written():
    (OUT / 'meshes/FCHouse').mkdir(parents=True, exist_ok=True)
    acts = OUT / 'meshes/characters/_male/idleanims/FCHouse'
    acts.mkdir(parents=True, exist_ok=True)
    for k, name in enumerate(h.PEOPLE): (acts / f'{name}.kf').write_bytes(acted(k, name))
    (OUT / 'NVSE/Plugins').mkdir(parents=True, exist_ok=True)
    (OUT / 'NVSE/Plugins/House.scene').write_bytes(tracks())
    print('tracks', (OUT / 'NVSE/Plugins/House.scene').stat().st_size, 'bytes')

if __name__ == '__main__': written()
