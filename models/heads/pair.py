"""pair.py <person>...: original and ours in the same frame; below, both in grey and blurred to 60 dots. Private: stays under local/."""
import sys
from PIL import Image
for n in sys.argv[1:]:
    a = Image.open(f'D:/code/OpenNV/local/bench/pics/cast/pairs/{n.replace("_hood", "")}.jpg').convert('RGB').crop((232, 0, 932, 600)); r = Image.open(f'D:/code/OpenNV/local/heads/out/{n}_same.png'); b = Image.new('RGB', r.size, (80, 80, 94)); b.paste(r.convert('RGB'), (0, 0), r.split()[3]); c = Image.new('RGB', (1400, 1200))
    for i, p in enumerate((a, b)): c.paste(p, (700 * i, 0)); c.paste(p.convert('L').resize((70, 60), Image.BOX).resize((700, 600), Image.BICUBIC).convert('RGB'), (700 * i, 600))
    c.save(f'D:/code/OpenNV/local/heads/out/{n}_pair.jpg', quality=90)
