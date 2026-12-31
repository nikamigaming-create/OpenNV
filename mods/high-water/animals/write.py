"""Writes a cast and painted animal for the game: python write.py <animal> <folder of the cast> <mod folder> [moves|bones]

With ``moves`` only its bones and movements are written again, with ``bones`` only its bones, which takes seconds. The model takes a minute.
"""
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent), str(HERE / sys.argv[1])]
import move
from kit.animal import Skin, limber, movement, skeleton, skin
from kit.painting import normals, save
from shape import shape

UNIT, HANDS = 70., 4                      # units in a metre; files written at the same time
STARTING = 90                             # seconds the game needs until it says something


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


def dressed(animal, folder, hide=''): return skin(move.bones(), meshes(animal, folder, hide))


def reading(wire):
    """Whether our own game is open, or about to be: it must never find an animal without its files."""
    try: number = next(line.split()[1] for line in (wire / 'state.txt').read_text().splitlines() if line.startswith('process '))
    except (OSError, StopIteration): return wire.exists() and time.time() - wire.stat().st_mtime < STARTING
    return number in subprocess.run(['tasklist', '/fi', f'pid eq {number}', '/nh'], capture_output=True, text=True).stdout


def main(animal, folder, out, only=''):
    names, files = [] if only == 'bones' else list(move.motions()), {'skeleton.nif': skeleton(limber(move.bones(), move.motions().values()), *move.ROOM)}
    with ProcessPoolExecutor(HANDS) as hands:
        if not only:
            if hasattr(move, 'SEEN_THROUGH'): veil(animal, folder)
            hides = ['', *('_aged' for _ in folder.glob(f'{animal}_aged.dds'))]
            files |= {f'{animal}{hide}.nif': made for hide, made in [(hide, hands.submit(dressed, animal, folder, hide)) for hide in hides]}
        files |= dict(zip(names, hands.map(moved, names)))
        files = {name: made if isinstance(made, bytes) else made.result() for name, made in files.items()}
    # Only now is anything replaced.
    if reading(out.parent / 'wire'): sys.exit(f'The game is open: {animal} is not written')
    place = out / 'meshes/creatures/highwater' / animal
    if only == 'moves':
        for old in place.rglob('*.kf'): old.unlink()
    elif not only: shutil.rmtree(place, ignore_errors=True)
    for name, raw in files.items():
        path = place / name.replace('\\', '/')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    pictures = out / 'textures/highwater'
    pictures.mkdir(parents=True, exist_ok=True)
    for picture in folder.glob('*.dds'): shutil.copy(picture, pictures)
    print(f"{animal}: {len(files)} files, {sum(map(len, files.values())) >> 10} KB of shapes and movements")


if __name__ == '__main__': main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), *sys.argv[4:])
