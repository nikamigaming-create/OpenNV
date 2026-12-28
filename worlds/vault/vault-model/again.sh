#!/bin/bash
# The names, the table and the sign anew, then the hall. The hall is only written while no game of ours is open.
cd D:/code/OpenNV/local/vault-model || exit 1
python run.py relabel.py && python game.py map | tail -n 8 && python game.py sign pictures | tail -n 6 && VIEWS="${VIEWS:-stand mojave}" bash look.sh | tail -n 3; echo "models $?"
