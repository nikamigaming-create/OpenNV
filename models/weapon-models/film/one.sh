S=D:/code/OpenNV/local/weapon-models/originals; k=$1; D=$S/k$k; mkdir -p $D; cp $S/o*.png $D/; cp $S/batch_0$k $D/show.txt; I=D:/SteamLibrary/steamapps/common
cd /d/code/OpenNV/runtime; export DOTNET_ROOT=/d/code/gd/dotnet
timeout 1500 /d/code/gd/Godot_v4.8-dev7_mono_win64/Godot_v4.8-dev7_mono_win64_console.exe --path . --resolution 1920x1080 --fixed-fps 30 --write-movie $D/w.avi res://tools/WeaponShow/WeaponPlace.tscn -- "$I/Fallout 2" "$I/Fallout New Vegas/Data" $D denbus1:0 17873,21907,25683 > $D/log.txt 2>&1
echo part $k shown $(grep -c "^SHOW" $D/log.txt) done $(grep -c WEAPON_SHOW_DONE $D/log.txt) exceptions $(grep -c "Exception:" $D/log.txt)
ffmpeg -nostdin -v error -y -i $D/w.avi -an -c:v libx264 -crf 19 -preset fast -pix_fmt yuv420p $S/part$k.mp4; rm -f $D/w.avi; ffprobe -v error -show_entries format=duration -of csv=p=0 $S/part$k.mp4
