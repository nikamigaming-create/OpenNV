cd /d/code/OpenNV/local/boss-models/out; python ../mate.py 325 765 530 1022 white_deathclaw-c0.jpg white_deathclaw-c1.jpg pair_claw.jpg; python ../mate.py 660 890 805 1022 white_deathclaw_young-c0.jpg white_deathclaw_young-c1.jpg pair_claw_young.jpg; python -c "
from PIL import Image
a,b=Image.open('pair_claw.jpg'),Image.open('pair_claw_young.jpg'); W=Image.new('RGB',(max(a.width,b.width),1400),(120,120,130)); W.paste(a,(0,0)); W.paste(b,(0,700)); W.save('pair_both.jpg',quality=90)"; rm pair_claw.jpg pair_claw_young.jpg
