"""models.py <word…>: the game's own model files whose path has every word, from its BSA lists. Reads names only."""
import struct, sys
from pathlib import Path
DATA = Path('D:/SteamLibrary/steamapps/common/Fallout New Vegas/Data')
def names(path):
    with open(path, 'rb') as f:
        head = struct.unpack('<4s8I', f.read(36)); folders, flags = head[4], head[3]
        counts = [struct.unpack('<QII', f.read(16))[1] for _ in range(folders)]; owners = []
        for count in counts:
            n = f.read(1)[0]; folder = f.read(n)[:-1].decode('latin1'); f.read(16 * count); owners += [folder] * count
        files = f.read(head[7]).split(b'\0')
    return [f'{o}\\{n.decode("latin1")}' for o, n in zip(owners, files)]
KINDS = '--all' in sys.argv; words = [w.lower() for w in sys.argv[1:] if w != '--all']
found = sorted({n for bsa in DATA.glob('*.bsa') for n in names(bsa) if (n.endswith('.nif') or KINDS) and all(any(p in n for p in w.split('|')) for w in words)})
print(len(found), *found, sep='\n')
