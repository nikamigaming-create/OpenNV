"""Looks into models for private names and for paths of a game's own files. python -u scan.py <list> <part> <parts>"""
import os, re, sys
from pathlib import Path
try: import zstandard
except ImportError: zstandard = None
WORDS = [os.environ['USERNAME'].lower().encode(), b'\\users\\', b'/users/', b'steamlibrary', b'steamapps', b'new vegas\\data', b'new vegas/data', b'.dds', b'.nif', b'.frm', b'textures\\']
names, part, parts = Path(sys.argv[1]).read_text().split('\n'), int(sys.argv[2]), int(sys.argv[3])
names.sort(key=lambda n: -Path(n).stat().st_size if Path(n).is_file() else 0)
read = unread = missing = 0
for name in names[part::parts]:
    p = Path(name)
    if not p.is_file(): missing += 1; print('MISSING', name); continue
    b = p.read_bytes()
    if b[:4] == b'\x28\xb5\x2f\xfd':
        if zstandard is None: unread += 1; continue
        b = zstandard.ZstdDecompressor().stream_reader(b, read_across_frames=True).read()
    low, found = b.lower(), {}
    for w in WORDS:
        at = low.find(w)
        if at >= 0: found[w.decode()] = re.sub(r'[^\x20-\x7e]', '.', b[max(0, at - 30):at + 60].decode('latin1'))
    read += 1
    if found: print(name, found)
print('part', part, 'read', read, 'packed and not read', unread, 'missing', missing)
