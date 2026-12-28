import sys
from PIL import Image
out, c, w, *f = sys.argv[1:]; c, w = int(c), int(w)
t = [Image.open(q).convert('RGB') for q in f]; t = [q.resize((w, q.height * w // q.width)) for q in t]; h = max(q.height for q in t)
s = Image.new('RGB', (w * c, h * -(-len(t) // c)))
for i, q in enumerate(t): s.paste(q, (i % c * w, i // c * h))
s.save(out, quality=88)
