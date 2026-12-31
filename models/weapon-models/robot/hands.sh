# hands.sh <campaign> <guns> <share> <log>
W=D:/code/OpenNV; A="D:/SteamLibrary/steamapps/common"; I="$A/Fallout 2"; [ $1 = fallout-1 ] && I="$A/Fallout"; export DOTNET_ROOT=/d/code/gd/dotnet
GODOT_LIMIT=${LIMIT:-60} bash /d/code/OpenNV/local/bench/godot1 --headless --xr-mode off --fixed-fps 60 --path $W/runtime res://tools/ClassicGunHandsAudit/ClassicGunHandsAudit.tscn -- "$I" $1 "$A/Fallout New Vegas/Data" ${PICS:--} $2 $3 2>&1 | grep -vE "p_projections|camera_set_xr|^\s*$" > $4
