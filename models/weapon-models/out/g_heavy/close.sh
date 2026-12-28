# close.sh <gun> <views json> -> sheets/close-<gun>.png
W=D:/code/OpenNV/local/weapon-models; T=$W/out/g_heavy/tmp; mkdir -p $T; rm -f $T/*.png
while :; do for i in 1 2 3; do mkdir $W/slots/$i 2>/dev/null && { L=$W/slots/$i; break 2; }; done; sleep 2; done; trap 'rmdir $L; rm -rf $T' EXIT
timeout 110 /d/SteamLibrary/steamapps/common/Blender/blender.exe -b --factory-startup -noaudio -P $W/out/g_heavy/close.py -- $T $W/out/g_heavy/$1.glb "$2" 2>&1 | grep -E "PIECES|Error|line [0-9]"
python - $T $W/sheets/close-$1.png <<'PY'
import sys,glob
from PIL import Image
f=sorted(glob.glob(sys.argv[1]+'/v*.png')); c=2; im=Image.new('RGB',(900*c,600*((len(f)+1)//c)))
for i,p in enumerate(f): im.paste(Image.open(p).convert('RGB'),(900*(i%c),600*(i//c)))
im.save(sys.argv[2])
PY
