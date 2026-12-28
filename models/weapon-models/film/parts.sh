# bash parts.sh <guns file> name[,name]: how each looks at rest, worked, with its feed half out, and empty seen from below -> sheets/parts-<first name>.png
W=D:/code/OpenNV/local/weapon-models; F=$(basename "$1" .py); G=""; for n in ${2//,/ }; do G="$G $W/out/$F/$n.glb"; done
while :; do for i in 1 2 3; do mkdir $W/slots/$i 2>/dev/null && { L=$W/slots/$i; break 2; }; done; sleep 2; done; trap 'rmdir $L' EXIT
timeout 110 /d/SteamLibrary/steamapps/common/Blender/blender.exe -b --factory-startup -noaudio -P $W/film/parts.py -- $W/sheets/parts-${2%%,*}.png $G 2>&1 | grep -E "PIECES|Error|line [0-9]"
