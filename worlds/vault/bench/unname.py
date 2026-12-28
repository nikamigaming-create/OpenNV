"""Blanks the user's own Windows folder in Blender files, and nothing else. blender-python -u unname.py <list> <part> <parts>"""
import io, os, re, sys
from pathlib import Path
import zstandard
FOLDER = re.compile(rb'(?i)[a-z]:[\\/]+users[\\/][^\x00]*')      # a stored path runs to its closing zero
NAME = re.compile(b'(?i)' + re.escape(os.environ['USERNAME'].encode()) + b'(?:on)?')
names, part, parts = Path(sys.argv[1]).read_text().split('\n'), int(sys.argv[2]), int(sys.argv[3])
names = sorted((n for n in names if n and Path(n).is_file()), key=lambda n: -Path(n).stat().st_size)
done = clean = odd = 0
for name in names[part::parts]:
    p = Path(name); raw = p.read_bytes(); packed = raw[:4] == b'\x28\xb5\x2f\xfd'
    b = zstandard.ZstdDecompressor().stream_reader(raw, read_across_frames=True).read() if packed else raw
    if not NAME.search(b): clean += 1; continue
    long = [m.group() for m in FOLDER.finditer(b) if len(m.group()) > 1024]
    if long: odd += 1; print('ODD', name, len(long)); continue
    new = FOLDER.sub(lambda m: bytes(len(m.group())), b)
    left = NAME.search(new)
    if left or len(new) != len(b): odd += 1; print('ODD', name, new[max(0, left.start() - 40):left.end() + 40] if left else 'length'); continue
    out = zstandard.ZstdCompressor(level=3).compress(new) if packed else new
    again = zstandard.ZstdDecompressor().stream_reader(out, read_across_frames=True).read() if packed else out
    assert again == new
    fresh = p.with_suffix('.blend.new'); fresh.write_bytes(out); os.replace(fresh, p); done += 1
print('part', part, 'cleaned', done, 'was clean', clean, 'odd', odd)
