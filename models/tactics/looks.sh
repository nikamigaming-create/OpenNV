# looks.sh <name> <group>...: photographs looks of Tactics in the main checkout; pictures land in local/tactics/looks
cd /d/code/OpenNV; S=D:/SteamLibrary/steamapps/common; O=D:/code/OpenNV/local/tactics/looks; mkdir -p $O; n=$1; shift
GODOT_LIMIT=${LIMIT:-200} bash local/bench/godot1 --xr-mode off --audio-driver Dummy --path runtime --resolution 1600x900 res://tools/TacticsLooksAudit/TacticsLooksAudit.tscn -- "$S/Fallout Tactics" "$S/Fallout New Vegas/Data" $O "$@" > $O/$n.txt 2>&1
grep -aE "TACTICS|ERROR|Exception|   at |crash" $O/$n.txt | cut -c1-300 | head -60
