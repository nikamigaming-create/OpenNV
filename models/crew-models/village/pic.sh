cd /d/code/OpenNV/local/crew-models/village; bash bl.sh "$1" "$2"; cd out
[ "$1" = elder_hood.py ] && ffmpeg -loglevel error -y -i hood_stand_front.png -i hood_stand_side.png -i hood_stand_back.png -i hood_sit_front.png -filter_complex hstack=4 hood.jpg
exit 0
