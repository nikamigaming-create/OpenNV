"""marks.py <folder>...: a portrait enlarged with a fine net over it, to read places from. Private: stays under local/."""
import sys
from PIL import Image, ImageDraw, ImageFont
f = ImageFont.load_default(15); W = []
for n in sys.argv[2:]:
    a = Image.open(f'D:/code/OpenNV/local/out/head-turnarounds/{n}/1-neutral.jpg').convert('RGB'); a = a.crop((476, 0, 1076, 800)).resize((1080, 1440), Image.LANCZOS); a = Image.eval(a, lambda v: min(255, int((v / 255) ** .75 * 255))); d = ImageDraw.Draw(a, 'RGBA')
    for x in range(500, 1076, 20): u = (x - 476) * 1.8; d.line((u, 0, u, 1440), fill=(255, 230, 0, 120 if x % 100 == 0 else 38)); (x % 100 == 0 or x % 20 == 0 and x % 40 == 0) and d.text((u + 2, 2), str(x), fill=(255, 255, 255, 255), font=f)
    for y in range(0, 800, 20): v = y * 1.8; d.line((0, v, 1080, v), fill=(255, 230, 0, 120 if y % 100 == 0 else 38)); d.text((2, v + 1), str(y), fill=(255, 255, 255, 255), font=f)
    W.append(a)
c = Image.new('RGB', (1080 * len(W), 1440))
for i, a in enumerate(W): c.paste(a, (1080 * i, 0))
c.save(sys.argv[1], quality=85)
