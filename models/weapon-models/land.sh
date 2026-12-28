# land.sh <guns file>...: puts the finished models of these files into the game (names, copies, table). Import and tests: land-turn.sh.
W=D:/code/OpenNV/local/weapon-models; P=D:/code/OpenNV/runtime/assets/classic/props; L=""
for f in "$@"; do python $W/names.py $W/out/$f/*.glb; for g in $W/out/$f/*.glb; do cmp -s $g $P/$(basename $g) || { cp -f $g $P/; }; done; done
python $W/handling.py D:/code/OpenNV/runtime/; for f in "$@"; do for j in $W/out/$f/*.json; do n=$(basename $j .json); grep -q "\"$n\"" D:/code/OpenNV/runtime/config/classic-gun-handling-v1.json && L="$L,$n"; done; done; echo ${L#,} | tee $W/landed.txt
