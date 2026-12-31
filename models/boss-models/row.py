"""row.py out height pictures...: pictures side by side, without Blender."""
import sys; from PIL import Image
H = int(sys.argv[2]); S = [(lambda i: i.resize((i.width * H // i.height, H)))(Image.open(p).convert('RGB')) for p in sys.argv[3:]]; W = Image.new('RGB', (sum(i.width for i in S), H)); x = 0
for i in S: W.paste(i, (x, 0)); x += i.width
W.save(sys.argv[1], quality=88)
