# claw_sheet.sh <name> <out>: views and moments on two sheets
cd /d/code/OpenNV/local/boss-models/out; N=$1; python ../row.py $2_views.jpg 560 $N-left.jpg $N-three.jpg $N-face.jpg $N-back.jpg; M=$N-m; python ../row.py a.jpg 330 $M-idle25.jpg $M-walk0.jpg $M-walk30.jpg $M-run5.jpg $M-run30.jpg; python ../row.py b.jpg 330 $M-attack26.jpg $M-attack43.jpg $M-attack62.jpg $M-death42.jpg $M-death100.jpg
python -c "
from PIL import Image
S=[Image.open(x) for x in ('a.jpg','b.jpg')]; W=Image.new('RGB',(max(i.width for i in S),660)); [W.paste(i,(0,330*k)) for k,i in enumerate(S)]; W.save('$2_moves.jpg',quality=88)"; rm a.jpg b.jpg
