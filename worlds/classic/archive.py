"""Write BSA 104 archives without retaining the source files in memory."""
import hashlib
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile


def mark(name, ext=''):
    """The number the game looks a name up by."""
    b = name.lower().encode('cp1252')
    low = b[-1] | (b[-2] << 8 if len(b) > 2 else 0) | len(b) << 16 | b[0] << 24
    low |= {'.kf': 0x80, '.nif': 0x8000, '.dds': 0x8080, '.wav': 0x80000000}.get(ext, 0)
    mid = end = 0
    for c in b[1:-2]:
        mid = (mid * 0x1003f + c) & 0xffffffff
    for c in ext.encode():
        end = (end * 0x1003f + c) & 0xffffffff
    return ((mid + end) & 0xffffffff) << 32 | low


MOST = (1 << 31) - 1                 # New Vegas counts the bytes of an archive with a sign: what lies further in is lost or mixed up


def directory(files):
    """Return lowercase, ordered names before opening the output."""
    folders = {}
    for name, data in files.items():
        folder, leaf = name.lower().replace('/', '\\').rsplit('\\', 1)
        stem, dot, ext = leaf.rpartition('.')
        if not stem or not ext or not folder or len(folder) > 254 or len(stem) > 255:
            raise ValueError(f'Invalid archive name {name}')
        folders.setdefault(folder, []).append((mark(stem, dot + ext), leaf, data))
    if len({mark(f) for f in folders}) != len(folders):
        raise ValueError('Two folders look alike to the game')
    for folder, entries in folders.items():
        entries.sort(key=lambda row: row[0])
        if len({row[0] for row in entries}) != len(entries):
            raise ValueError(f'Two names look alike to the game in {folder}')
    return sorted(folders.items(), key=lambda item: mark(item[0]))


def emit(stream, folders, kinds):
    """Reserve the directory, write each distinct item once, then fill offsets."""
    leaves = b''.join(leaf.encode('cp1252') + b'\0' for _, entries in folders for _, leaf, _ in entries)
    count = sum(len(entries) for _, entries in folders)
    names = sum(len(folder) + 1 for folder, _ in folders)
    blocks = 36 + 16 * len(folders)
    body = blocks + names + len(folders) + 16 * count + len(leaves)
    stream.seek(body)
    header = bytearray(struct.pack('<4s8I', b'BSA\0', 104, 36, 3, len(folders), count, names, len(leaves), kinds))
    index = bytearray()
    stored = {}
    for folder, entries in folders:
        header += struct.pack('<QII', mark(folder), len(entries), blocks + len(index) + len(leaves))
        index += bytes([len(folder) + 1]) + folder.encode('cp1252') + b'\0'
        for number, _, source in entries:
            data = source if isinstance(source, bytes) else source.read_bytes()
            size = len(data)
            key = size, hashlib.sha256(data).digest()
            if key not in stored:
                offset = stream.tell()
                if size >= 1 << 30 or offset + size > MOST:
                    raise ValueError(f'File or offset outside what the game can read in {folder}')
                stored[key] = offset
                stream.write(data)
            index += struct.pack('<QII', number, size, stored[key])
            del data
    stream.seek(0)
    stream.write(header)
    stream.write(index)
    stream.write(leaves)
    if stream.tell() != body:
        raise ValueError('Archive directory does not meet the payload')
    return count, len(stored)


def volumes(files, most=MOST):
    """The same files in as few archives as the game can read, in the order of their names."""
    directory(files)                 # two names that look alike are a fault, in two archives as well
    used, part = 36, {}
    for name, source in sorted(files.items(), key=lambda row: row[0].lower()):
        # A record for the folder and one for the file, both names with their ends, and what is in it. Files that are the same
        # or share a folder only make an archive smaller than this.
        cost = 36 + len(name.encode('cp1252')) + (len(source) if isinstance(source, bytes) else source.stat().st_size)
        if 36 + cost > most:
            raise ValueError(f'File outside what the game can read: {name}')
        if used + cost > most:
            yield part
            used, part = 36, {}
        part[name] = source
        used += cost
    if part:
        yield part


def write(path, files, kinds=0x18):
    """Pack archive names mapped to source paths or bytes, keeping a good previous build on error."""
    path = Path(path)
    folders = directory(files)
    scratch = NamedTemporaryFile(dir=path.parent, prefix=path.name + '.', suffix='.part', delete=False)
    temp = Path(scratch.name)
    try:
        with scratch:
            counts = emit(scratch, folders, kinds)
        temp.replace(path)
        return counts
    finally:
        temp.unlink(missing_ok=True)
