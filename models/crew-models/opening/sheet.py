"""Lays stills of a film in one picture.   python sheet.py <out.jpg> <film> <second> ..."""
import sys
from PIL import Image
tiles = []
for second in sys.argv[3:]:
    p = Image.open('D:/code/OpenNV/local/films/ours/stills/%s-%05.1f.jpg' % (sys.argv[2], float(second))).convert('RGB')
    tiles.append(p.resize((round(p.width * 270 / p.height), 270)))
wide = max(t.width for t in tiles) + 6
sheet = Image.new('RGB', (wide * 2, 276 * ((len(tiles) + 1) // 2)), (90, 20, 20))
if len(tiles) == 1: tiles.append(tiles[0])
for i, t in enumerate(tiles):
    sheet.paste(t, (i % 2 * wide, i // 2 * 276))
sheet.save(sys.argv[1], quality=88)
