cd /d/code/OpenNV/local/crew-models/vault; B="bash /d/code/OpenNV/local/bench/blender.sh"
for k in ${1:-passage room}; do $B -b --factory-startup --python film_watched_vault.py -- $k $2 renders $3 > out/$k.txt 2>&1 & done; wait
for k in ${1:-passage room}; do grep -E "Error|line [0-9]+, in" out/$k.txt | tail -5; done; echo MODELS
