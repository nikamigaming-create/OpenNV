cd /d/code/OpenNV; V=local/crew-models/vault; rm -f $V/built.txt
bash local/films/crew/build.sh > $V/said.txt 2>&1; grep -E "error CS|Error\(s\)" $V/said.txt | sort -u | cut -c1-240 | head -8 > $V/built.txt
grep -q "0 Error(s)" $V/said.txt || exit 1
bash $V/show.sh "$1" "$2" > $V/show.txt 2>&1; echo SHOWN >> $V/show.txt
