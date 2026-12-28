#!/bin/bash
# pack.sh: the backpack with Kupo's pack beside our mod, then without it.
cd D:/code/OpenNV/local/game-wire || exit 1
export ALSO="D:/code/OpenNV/local/backpack/mods/FC Backpack"
rm -f pack-with.log pack-without.log
bash try.sh 5 pack; mv pack.log pack-with.log
mv ../backpack/mods/Stand-in ../backpack/stand-in
bash try.sh 4 pack none; mv pack.log pack-without.log
mv ../backpack/stand-in ../backpack/mods/Stand-in
