"""Writes a cast and painted animal for the game: python write.py <animal> <folder of the cast> <mod folder>"""
import shutil
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent), str(HERE / sys.argv[1])]
import move
from kit.animal import Skin, movement, skeleton, skin
from kit.painting import normals
from shape import shape

UNIT = 70.


def tied(mesh, names):
    """Shares for the parts made apart, of which each point follows one bone."""
    table = np.zeros((len(mesh['points']), len(names)))
    table[np.arange(len(table)), [names.index(b) for b in mesh['bones']]] = 1
    return table


def meshes(animal, folder, hide=''):
    """The skin, what is hard on it, and its large feathers if it has any. ``hide`` names another skin of the same body."""
    whole, made = np.load(folder / 'mesh.npz'), []
    names, shares = move.weights(shape(), whole['points'])

    def add(title, mesh, shares, ending, shine, **more):
        picture = f'textures\\highwater\\{animal}{ending}'
        light = f'{picture}_g.dds' if (folder / f'{animal}{ending}_g.dds').exists() else ''
        made.append(Skin(title, mesh['points'] * UNIT, normals(mesh['points'], mesh['faces']), mesh['uv'], mesh['faces'], names, shares, f'{picture}.dds', f'{picture}_n.dds', *shine, light=light, **more))

    add('Skin', whole, shares, hide, move.SHINE)
    for title, file, ending, shine, more in (('Hard', 'extras', '_hard', (.8, 60.), {}), ('Quills', 'quills', '_quills', (.2, 12.), dict(cut=100, two_sided=True))):
        if (folder / f'{file}.npz').exists():
            part = np.load(folder / f'{file}.npz')
            add(title, part, tied(part, names), ending, shine, **more)
    return made


def main(animal, folder, out):
    place = out / 'meshes/creatures/highwater' / animal
    shutil.rmtree(place, ignore_errors=True)
    bones = move.bones()
    files = {'skeleton.nif': skeleton(bones, *move.ROOM), f'{animal}.nif': skin(bones, meshes(animal, folder))}
    for hide in folder.glob(f'{animal}_aged.dds'): files[f'{animal}_aged.nif'] = skin(bones, meshes(animal, folder, '_aged'))
    files |= {name: movement(m, bones) for name, m in move.motions().items()}
    for name, raw in files.items():
        path = place / name.replace('\\', '/')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    pictures = out / 'textures/highwater'
    pictures.mkdir(parents=True, exist_ok=True)
    for picture in folder.glob('*.dds'): shutil.copy(picture, pictures)
    print(f"{animal}: {len(files)} files, {sum(map(len, files.values())) >> 10} KB of shapes and movements")


if __name__ == '__main__': main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
