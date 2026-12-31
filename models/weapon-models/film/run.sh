S=D:/code/OpenNV/local/weapon-models/originals
export DOTNET_ROOT=/d/code/gd/dotnet PATH=/d/code/gd/dotnet:$PATH; cd /d/code/OpenNV/runtime
if dotnet build OpenNV.csproj -c Debug -v q -nologo 2>&1 | grep -E "error" | sort -u | grep . ; then exit 1; fi
G=/d/code/gd/Godot_v4.8-dev7_mono_win64/Godot_v4.8-dev7_mono_win64_console.exe; I=D:/SteamLibrary/steamapps/common
timeout 60 "$G" --path . --resolution 1920x1080 "$@" res://tools/WeaponShow/WeaponShow.tscn -- "$I/Fallout 2" "$I/Fallout New Vegas/Data" $S $MODE 2>&1 | grep -v "^$" | tail -20
