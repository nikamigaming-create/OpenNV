# bash make.sh <guns file> [name,name]: builds the file's models (or only those named) into out/<file>/ and draws a review sheet of each into sheets/<name>.jpg
W=D:/code/OpenNV/local/weapon-models; S=D:/code/OpenNV/local/weapon-models/originals; F=$(basename "$1" .py); O=$W/out/$F; mkdir -p "$O" $W/sheets $W/slots
# no more than three of these at a time
while :; do for i in 1 2 3; do mkdir $W/slots/$i 2>/dev/null && { L=$W/slots/$i; break 2; }; done; find $W/slots -mindepth 1 -maxdepth 1 -mmin +6 -exec rmdir {} \; 2>/dev/null; sleep 2; done; trap 'rmdir $L' EXIT
[ -n "$DRAW" ] || ONLY=$2 timeout 110 /d/SteamLibrary/steamapps/common/Blender/blender.exe -b --factory-startup -noaudio -P $W/kit.py -- "$O" $S - $W/guns/$F.py 2>&1 | grep -E "MATCH|Error|line [0-9]"
python $W/names.py "$O"/*.glb   # moving pieces keep their plain names
