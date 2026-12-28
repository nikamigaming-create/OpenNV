# show.sh "<seconds of ovrintro>" "<of ovrrun>": shows them beside the originals and lays them in the sheets room.jpg and box.jpg
cd /d/code/OpenNV; H=local/crew-models/vault; SHEET=local/crew-models/opening/sheet.py
if [ -n "$1" ]; then bash local/films/crew/still.sh 1 ovrintro ${1// /,}; python $SHEET $H/room.jpg ovrintro $1; fi
if [ -n "$2" ]; then bash local/films/crew/still.sh 1 ovrrun ${2// /,}; python $SHEET $H/box.jpg ovrrun $2; fi
