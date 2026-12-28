# play.sh <name> <dir/mission> <steps>: plays one Tactics mission in the main checkout by a list of steps; pictures land in local/tactics/<name>
cd /d/code/OpenNV; G="D:/SteamLibrary/steamapps/common"; O=D:/code/OpenNV/local/tactics/$1; mkdir -p $O; rm -f $O/*.jpg
GODOT_LIMIT=${LIMIT:-170} bash local/bench/godot1 --xr-mode off --audio-driver Dummy --path runtime --resolution 1280x720 res://tools/TacticsPlayAudit/TacticsPlayAudit.tscn -- "$G/Fallout Tactics" campaigns/missions/$2.mis $O "$G/Fallout New Vegas/Data" "$3" > $O.txt 2>&1
grep -aE "TACTICS|ERROR|Exception|   at |crash" $O.txt | cut -c1-260 | head -40
