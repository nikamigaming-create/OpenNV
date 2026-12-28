# fists.sh <part>: films batch<part> (rows of pid|name|) into part<part>.mp4
S=D:/code/OpenNV/local/weapon-models/work; k=$1; D=$S/k$k; mkdir -p $D; cp D:/code/OpenNV/local/weapon-models/originals/o*.png $D/; cp $S/batch$k $D/show.txt; I=D:/SteamLibrary/steamapps/common
cd ${W:-D:/code/OpenNV/runtime}; export DOTNET_ROOT=/d/code/gd/dotnet
timeout 1200 /d/code/gd/Godot_v4.8-dev7_mono_win64/Godot_v4.8-dev7_mono_win64_console.exe --path . --resolution 1920x1080 --fixed-fps 30 --write-movie $D/w.avi res://tools/WeaponShow/WeaponPlace.tscn -- "$I/Fallout 2" "$I/Fallout New Vegas/Data" $D denbus1:0 17873,21907,25683 > $D/log.txt 2>&1
echo part $k shown $(grep -c "^SHOW" $D/log.txt) done $(grep -c WEAPON_SHOW_DONE $D/log.txt) exceptions $(grep -c "Exception:" $D/log.txt); grep -m2 "Exception:" $D/log.txt | cut -c1-300
ffmpeg -nostdin -v error -y -i $D/w.avi -an -c:v libx264 -crf 19 -preset fast -pix_fmt yuv420p $S/part$k.mp4
