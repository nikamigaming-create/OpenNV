"""How long the game's own fist moves last, and when they land. Prints one line for each."""
import struct, sys
sys.path.insert(0, 'D:/code/OpenNV/local/map-world')
import shapes
WANTED = ['h2h' + n for n in 'attackleft_a attackleft_b attackright_a attackright_b attack3_a attack3_b attack4_a attack4_b attack5_a attack6 attack7 attack8_a attack9_a attackspin attackpower attackforwardpower attackbackpower attackleftpower attackrightpower attackcustom1power attackcustom2power attackcustom4power attackcustom5power stomp counter recoil equip'.split()]

def keys(raw):
    """The words in the file's track, each with its second."""
    k = raw.index(b'\n') + 1
    version, end, user, blocks, stream = struct.unpack_from('<IBIII', raw, k)
    k += 17
    for _ in range(3): k += 1 + raw[k]
    kinds, = struct.unpack_from('<H', raw, k)
    k += 2
    names = []
    for _ in range(kinds):
        n, = struct.unpack_from('<I', raw, k)
        names.append(raw[k + 4:k + 4 + n].decode())
        k += 4 + n
    which = struct.unpack_from(f'<{blocks}H', raw, k)
    k += 2 * blocks
    sizes = struct.unpack_from(f'<{blocks}I', raw, k)
    k += 4 * blocks
    count, _ = struct.unpack_from('<II', raw, k)
    k += 8
    words = []
    for _ in range(count):
        n, = struct.unpack_from('<I', raw, k)
        words.append(raw[k + 4:k + 4 + n].decode('latin1'))
        k += 4 + n
    groups, = struct.unpack_from('<I', raw, k)
    k += 4 + 4 * groups
    for kind, size in zip(which, sizes):
        if names[kind & 0x7FFF] == 'NiTextKeyExtraData':
            n, = struct.unpack_from('<I', raw, k + 4)
            rows = [struct.unpack_from('<fI', raw, k + 8 + 8 * j) for j in range(n)]
            return [(round(t, 2), words[w]) for t, w in rows]
        k += size

got = shapes.taken({f'meshes\\characters\\_male\\{n}.kf' for n in WANTED})
for path in sorted(got): print(path.split('\\')[-1][3:-3].ljust(20), ' '.join(f'{t}:{w.strip()}' for t, w in keys(got[path])))
