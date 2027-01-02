"""What the walls of the houses are made of, town by town. All of it is New Vegas' own."""
from .nif import Skin


def _wall(folder, name, end=''):
    """``end``: what some pictures have after their name where the bumps have only their _n."""
    return Skin(rf'textures\{folder}\{name}{end}.dds', rf'textures\{folder}\{name}_n.dds')


SALOON = _wall(r'dungeons\nv_goodsprings', 'nvsaloonint')                             # green boards over dark panels
STORE = _wall(r'dungeons\nv_goodsprings', 'nvstoreint')                               # bare boards with the last of their paint
CRAFTSMAN = _wall(r'dungeons\nv_craftsmanhomesinterior', 'nvcraftsmanhomes_interiorwall01')    # old plaster over panels
ADOBE = _wall(r'architecture\suburban', 'crackedplaster01')
CLEAN = _wall(r'architecture\strip', 'nv_thetops-plaster')
CONCRETE = _wall(r'dungeons\office', 'offrmwall01')
STRIPED = _wall(r'dungeons\nv_ss', 'sswall01', '_d')                                  # plaster over bands of ochre and red
BARRACKS = _wall(r'architecture\barracks', 'barracksint01')

TOWNS = {
    'Junktown': SALOON, 'New Reno': SALOON, 'Reno Stables': STORE, 'Redding': SALOON,
    'Klamath': STORE, 'Gecko': STORE, 'Broken Hills': STORE,
    'Shady Sands': ADOBE, 'NCR': ADOBE, 'Arroyo': ADOBE, 'Raiders': ADOBE,
    'Vault City': CLEAN, 'San Francisco': STRIPED,
    'Necropolis': CONCRETE, 'Boneyard': CONCRETE, 'Cathedral': CONCRETE, 'Den': CONCRETE, 'Vault 15': CONCRETE,
    'Brotherhood': BARRACKS, 'Military Base': BARRACKS, 'Sierra Army Base': BARRACKS, 'Navarro': BARRACKS, 'Enclave': BARRACKS,
}


def wall(town):
    """The Hub, Modoc and everywhere else have ordinary old homes."""
    return TOWNS.get(town, CRAFTSMAN)
