# round.sh "<seconds of game 1's intro>" "<of game 2's intro>" "<of game 2's credits>": builds, shows them, and lays them in sheets one.jpg, two.jpg, end.jpg
cd /d/code/OpenNV; H=local/crew-models/opening; S=local/films/ours/stills
bash local/films/crew/build.sh > $H/said.txt 2>&1; grep -E "error CS|Error\(s\)" $H/said.txt | sort -u | cut -c1-220 | head -8
grep -q "0 Error(s)" $H/said.txt || exit 1
if [ -n "$1" ]; then rm -rf $S/one; mkdir -p $S/one; bash local/films/crew/still.sh 1 intro ${1// /,}; mv $S/intro-* $S/one/; python $H/sheet.py $H/one.jpg one/intro $1; fi
if [ -n "$2" ]; then bash local/films/crew/still.sh 2 intro ${2// /,}; python $H/sheet.py $H/two.jpg intro $2; fi
if [ -n "$3" ]; then bash local/films/crew/still.sh 2 credits ${3// /,}; python $H/sheet.py $H/end.jpg credits $3; fi
