"""beside.py <kind> <person>...: the original beside ours. Private: stays under local/."""
import sys
from PIL import Image
kind = sys.argv[1]
for n in sys.argv[2:]:
    a = Image.open(f'D:/code/OpenNV/local/bench/pics/cast/pairs/{n}.jpg').crop((0, 0, 1164, 600)); b = Image.open(f'D:/code/OpenNV/local/heads/out/{n}_{kind}.png').convert('RGB')
    a = a.crop((250, 0, 950, 600)); h = 560; a = a.resize((int(a.width * h / a.height), h), Image.LANCZOS); b = b.resize((int(b.width * h / b.height), h), Image.LANCZOS)
    c = Image.new('RGB', (a.width + b.width, h)); c.paste(a, (0, 0)); c.paste(b, (a.width, 0)); c.save(f'D:/code/OpenNV/local/heads/out/{n}_beside.jpg', quality=88)
