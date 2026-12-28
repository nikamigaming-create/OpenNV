"""Bends a cast animal the way the game will: python pose.py <animal> <folder> <movement>@<seconds>...

look.py takes the poses by these names. Movements without their folder and ending: mtforward@0.3
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent), str(HERE / sys.argv[1])]
import move
from kit.animal import turned
from kit.posing import Pose, Rig
from shape import shape

UNIT = 70.


def bent(points, shares, names, rig, pose):
    """Every point follows its bones, each as much as its share says."""
    out = np.zeros_like(points)
    for column, name in enumerate(names):
        held = shares[:, column] > .001
        if not held.any(): continue
        turn, at = pose.world(name)
        w, u = turn[0], np.asarray(turn[1:])
        v = points[held] * UNIT - rig.at[name]
        v = v + 2 * np.cross(u, np.cross(u, v) + w * v) + at
        out[held] += v / UNIT * shares[held, column, None]
    return out


def main(folder, wanted):
    rig = Rig(move.bones())
    moves = {Path(name.replace('\\', '/')).stem: m for name, m in move.motions().items()}
    meshes = {name: np.load(folder / f'{name}.npz') for name in ('mesh', 'extras', 'quills') if (folder / f'{name}.npz').exists()}
    names, skin = move.weights(shape(), meshes['mesh']['points'])
    shares = {'mesh': skin / skin.sum(1, keepdims=True)}
    for name in set(meshes) - {'mesh'}:
        shares[name] = np.zeros((len(meshes[name]['points']), len(names)))
        shares[name][np.arange(len(shares[name])), [names.index(b) for b in meshes[name]['bones']]] = 1
    for want in wanted:
        name, at = want.split('@')
        pose = Pose(rig)
        for bone, (turn, shift) in moves[name].pose(float(at)).items(): pose.turns[bone], pose.shifts[bone] = turn, shift
        np.savez(folder / f'pose-{want}.npz', **{n: bent(m['points'], shares[n], names, rig, pose) for n, m in meshes.items()})


if __name__ == '__main__': main(Path(sys.argv[2]), sys.argv[3:])
