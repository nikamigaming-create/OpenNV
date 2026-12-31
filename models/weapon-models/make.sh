# bash make.sh <guns file> [name,name]: builds the file's models (or only those named) into out/<file>/ and draws a review sheet of each into sheets/<name>.jpg
W=D:/code/OpenNV/local/weapon-models; S=D:/code/OpenNV/local/weapon-models/originals; F=$(basename "$1" .py); O=$W/out/$F; mkdir -p "$O" $W/sheets $W/slots
# no more than three of these at a time
while :; do for i in 1 2 3; do mkdir $W/slots/$i 2>/dev/null && { L=$W/slots/$i; break 2; }; done; find $W/slots -mindepth 1 -maxdepth 1 -mmin +6 -exec rmdir {} \; 2>/dev/null; sleep 2; done; trap 'rmdir $L' EXIT
[ -n "$DRAW" ] || ONLY=$2 timeout 150 /d/SteamLibrary/steamapps/common/Blender/blender.exe -b --factory-startup -noaudio -P $W/kit.py -- "$O" $S - $W/guns/$F.py 2>&1 | grep -E "MATCH|Error|line [0-9]"
N=${2:-$(ls $O/*.json | xargs -n1 basename | sed 's/.json//' | paste -sd,)}
export DOTNET_ROOT=/d/code/gd/dotnet; cd /d/code/OpenNV/runtime; I=D:/SteamLibrary/steamapps/common
timeout 100 /d/code/gd/Godot_v4.8-dev7_mono_win64/Godot_v4.8-dev7_mono_win64_console.exe --path . --resolution 960x540 --position 40,40 res://tools/WeaponShow/WeaponSheet.tscn -- "$I/Fallout 2" "$I/Fallout New Vegas/Data" $S "$O" $W/sheets "$N" 2>&1 | grep -E "SHEET|Exception|SHADER" | sort | uniq -c | head -20
