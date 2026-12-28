#!/bin/bash
# show.sh model "a,b,c,d" [final] : builds, renders and lays the views on renders/<model>.jpg
cd "$(dirname "$0")"; m=$1; v=$2; rm -f renders/${m}_*.jpg
./run.sh $m $3 renders $v | grep -v "PICTURE \|render  "
python - "$m" "$v" <<'P'
import sys
from PIL import Image
m, v = sys.argv[1], sys.argv[2].split(',')
t = [Image.open(f'renders/{m}_{k}.jpg') for k in v]; w, h = t[0].size; c = 2 if len(t) > 1 else 1
s = Image.new('RGB', (w * c, h * -(-len(t) // c)))
for i, p in enumerate(t): s.paste(p, (i % c * w, i // c * h))
s.save(f'renders/{m}.jpg', quality=88)
P
rm -f renders/${m}_*.jpg
