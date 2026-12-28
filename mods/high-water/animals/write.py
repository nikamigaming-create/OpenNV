"""Writes a cast and painted animal for the game: python write.py <animal> <folder of the cast> <mod folder>"""
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent), str(HERE / sys.argv[1])]
import move
from kit.animal import Skin, movement, skeleton, skin
from kit.painting import normals, save
from shape import shape

UNIT, HANDS = 70., 4                      # units in a metre; movements written at the same time


def tied(mesh, names):
    """Shares for the parts made apart, of which each point follows one bone."""
    table = np.zeros((len(mesh['points']), len(names)))
    table[np.arange(len(table)), [names.index(b) for b in mesh['bones']]] = 1
    return table


def used(mesh, faces): return np.unique(mesh['faces'][faces])


def part_of(mesh, faces):
    """Some of the triangles as a mesh of their own. It keeps the slopes of the whole, so that its edge does not show."""
    kept, back = np.unique(mesh['faces'][faces], return_inverse=True)
    return {'points': mesh['points'][kept], 'uv': mesh['uv'][kept], 'faces': back.reshape(-1, 3), 'normals': normals(mesh['points'], mesh['faces'])[kept]}


def veil(animal, folder):
    """The skin of a bag as a picture that lets light through: least where veins and folds are."""
    from PIL import Image
    colour, light = (np.asarray(Image.open(folder / f'{name}.png').convert('RGB'), 'f4') for name in ('colour', 'glow'))
    thin = np.clip(light.max(2) / 110, 0, 1)
    save(folder / f'{animal}_veil.dds', np.uint8(np.dstack([colour, 235 - 125 * thin])))
    for ending in ('_n', '_g'): shutil.copy(folder / f'{animal}{ending}.dds', folder / f'{animal}_veil{ending}.dds')


def meshes(animal, folder, hide=''):
    """The skin, what is hard on it, and its large feathers if it has any. ``hide`` names another skin of the same body."""
    whole, made = np.load(folder / 'mesh.npz'), []
    names, shares = move.weights(shape(), whole['points'])

    def add(title, mesh, shares, ending, shine, **more):
        picture = f'textures\\highwater\\{animal}{ending}'
        light = f'{picture}_g.dds' if (folder / f'{animal}{ending}_g.dds').exists() else ''
        slopes = mesh['normals'] if 'normals' in mesh else normals(mesh['points'], mesh['faces'])
        made.append(Skin(title, mesh['points'] * UNIT, slopes, mesh['uv'], mesh['faces'], names, shares, f'{picture}.dds', f'{picture}_n.dds', *shine, light=light, **more))

    thin = np.isin(np.argmax(shares, 1), [names.index(b) for b in getattr(move, 'SEEN_THROUGH', ())])[whole['faces']].all(1)
    add('Skin', part_of(whole, ~thin), shares[used(whole, ~thin)], hide, move.SHINE)
    if thin.any(): add('Veil', part_of(whole, thin), shares[used(whole, thin)], '_veil', (.9, 60.), veil=True, two_sided=True)
    for title, file, ending, shine, more in (('Hard', 'extras', '_hard', (.8, 60.), {}), ('Quills', 'quills', '_quills', (.2, 12.), dict(cut=100, two_sided=True))):
        if (folder / f'{file}.npz').exists():
            part = np.load(folder / f'{file}.npz')
            add(title, part, tied(part, names), ending, shine, **more)
    return made


def act(file, motion):
    """'idleanims\\specialidle_deathroll.kf' is the act Deathroll."""
    return ''.join(word.capitalize() for word in Path(file.replace('\\', '/')).stem.removeprefix('specialidle_').split('_')) if motion.group == 'SpecialIdle' else ''


def moved(name): return movement(move.motions()[name], move.bones(), act(name, move.motions()[name]))


def main(animal, folder, out):
    bones = move.bones()
    if hasattr(move, 'SEEN_THROUGH'): veil(animal, folder)
    files = {'skeleton.nif': skeleton(bones, *move.ROOM), f'{animal}.nif': skin(bones, meshes(animal, folder))}
    for hide in folder.glob(f'{animal}_aged.dds'): files[f'{animal}_aged.nif'] = skin(bones, meshes(animal, folder, '_aged'))
    names = list(move.motions())
    with ProcessPoolExecutor(HANDS) as hands: files |= dict(zip(names, hands.map(moved, names)))
    # Only now is anything replaced: a game that is open must never find an animal without its files.
    if b'FalloutNV.exe' in subprocess.run(['tasklist', '/fi', 'imagename eq FalloutNV.exe'], capture_output=True).stdout: sys.exit(f'The game is open: {animal} is not written')
    place = out / 'meshes/creatures/highwater' / animal
    shutil.rmtree(place, ignore_errors=True)
    for name, raw in files.items():
        path = place / name.replace('\\', '/')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    pictures = out / 'textures/highwater'
    pictures.mkdir(parents=True, exist_ok=True)
    for picture in folder.glob('*.dds'): shutil.copy(picture, pictures)
    print(f"{animal}: {len(files)} files, {sum(map(len, files.values())) >> 10} KB of shapes and movements")


if __name__ == '__main__': main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
