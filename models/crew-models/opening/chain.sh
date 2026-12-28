cd /d/code/OpenNV; V=local/crew-models/vault; until [ -e $V/box.jpg ]; do sleep 3; done
bash local/films/crew/build.sh > $V/said.txt 2>&1; grep -E "error CS|Error\(s\)" $V/said.txt | sort -u | cut -c1-240 | head -8 > $V/built.txt
grep -q "0 Error(s)" $V/said.txt || exit 1
bash $V/show.sh "3 12 24 42 50 56 65 74 80 83 88 91 100 107" > $V/show.txt 2>&1; echo SHOWN >> $V/show.txt
