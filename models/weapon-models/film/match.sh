# match.sh <out>: pictures from match.txt in the scratch folder, tiled
W=${W:-D:/code/OpenNV/runtime}; S=D:/code/OpenNV/local/weapon-models/work; cd $W; export DOTNET_ROOT=/d/code/gd/dotnet PATH=/d/code/gd/dotnet:$PATH; dotnet build OpenNV.csproj -c Debug -v q -nologo 2>&1 | grep -E " error " | sort -u | cut -c1-250
rm -f $S/match??.jpg; I=D:/SteamLibrary/steamapps/common; timeout 100 /d/code/gd/Godot_v4.8-dev7_mono_win64/Godot_v4.8-dev7_mono_win64_console.exe --path . --resolution 960x960 res://tools/WeaponShow/WeaponMatch.tscn -- "$I/Fallout 2" "$I/Fallout New Vegas/Data" $S 2>&1 | grep -E "MATCH_DONE|NO |ERROR: S|SHADER" | cut -c1-200 | head
ffmpeg -nostdin -v error -y -framerate 1 -i $S/match%02d.jpg -vf "scale=${3:-640}:-1,tile=${4:-3}x${2:-3}" -frames:v 1 -q:v 3 $S/$1.jpg
