from pathlib import Path
import struct, zlib, mmap

def records(blob, start=0, end=None, parents=(), tops=()):
    end = len(blob) if end is None else end
    while start < end:
        if end > len(blob) or start < 0 or end - start < 24:
            raise ValueError(f'Truncated plugin record at {start}')
        tag, size, flags, fid = struct.unpack_from("<4sIII", blob, start)
        if tag == b"GRUP":
            if size < 24 or start + size > end:
                raise ValueError(f'Invalid plugin group size {size} at {start}')
            label = blob[start+8:start+12]
            if fid or not tops or label in tops:
                yield from records(blob, start+24, start+size, parents+((fid, label),), tops)
            start += size
        else:
            if start + size + 24 > end:
                raise ValueError(f'Truncated {tag!r} at {start}')
            yield tag, fid, flags, start+24, size, parents
            start += 24+size

def fields(data):
    pos = 0
    extended = None
    while pos < len(data):
        tag, size = struct.unpack_from("<4sH", data, pos)
        pos += 6
        if tag == b"XXXX":
            extended = struct.unpack_from("<I", data, pos)[0]
            pos += size
            continue
        size = size if extended is None else extended
        extended = None
        yield tag, data[pos:pos+size]
        pos += size

def body(blob, flags, pos, size):
    raw = blob[pos:pos+size]
    return zlib.decompress(raw[4:]) if flags & 0x40000 else raw
