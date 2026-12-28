# all.sh: builds as soon as the tree compiles, then shows my five films once
cd /d/code/OpenNV; H=local/crew-models
for i in $(seq 1 20); do bash local/films/crew/build.sh > $H/opening/said.txt 2>&1; grep -q "0 Error(s)" $H/opening/said.txt && break; sleep 30; done
grep -q "0 Error(s)" $H/opening/said.txt || { echo NOBUILD; exit 1; }
echo BUILT $(date +%T)
bash $H/vault/show.sh "3 28 56 74 80 83 86 88 97" "14 18 19 25 27 53"; echo VAULTDONE
bash $H/opening/round.sh "155 165 190" "13 19 151 154 161" "12 25 33 60 74 90 126 144"; echo ROUNDDONE
