cd /d/code/OpenNV/local/crew-models/opening; B="bash /d/code/OpenNV/local/bench/blender.sh"; H=D:/code/OpenNV/local/crew-models/opening
for k in ${1:-canyon cliff}; do $B -b --factory-startup -t 6 --python film_rock.py -- $k $H/film_$k.glb $H/$k.jpg 2>&1 | grep -E "ROCK|Error|error|line" | head -5; done
python -c "
from PIL import Image
o=Image.new('RGB',(1000,1124)); o.paste(Image.open('canyon.jpg'),(0,0)); o.paste(Image.open('cliff.jpg'),(0,562)); o.save('try.png')"; ls -la film_c*.glb; echo ROCKDONE
