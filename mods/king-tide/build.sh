#!/bin/bash
# build.sh [part]...: makes King Tide out of its source, into the git-ignored folder local/king-tide.
# Parts, in this order when none is named: gator flamingo pelican surfaces sounds land trials
# written-gator and the like only write its model and movements again, moves-gator only its movements, bones-gator only its bones.
# BLENDER names Blender if it is not at its usual place. Nothing in the results is taken from a game, except the far
# tiles of Miami: land.py makes them out of the games in TTW_FILES, so they are made on the player's PC and never given away.
set -eo pipefail
cd "$(dirname "$0")/../.."
export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
source=mods/king-tide work=local/king-tide/make mod=local/king-tide/mod world=local/king-tide/world
blender=${BLENDER:-D:/SteamLibrary/steamapps/common/Blender/blender.exe}

animal() {                                 # <name> [another skin of the same body]
    local place=$work/$1; mkdir -p $place
    python $source/animals/$1/extras.py $place
    "$blender" -b --factory-startup --python-exit-code 1 -P $source/animals/cast.py -- $1 $place
    python $source/animals/paint.py $1 $place 2048 & local first=$!
    if [ -n "$2" ]; then python $source/animals/paint.py $1 $place 2048 $2; fi
    wait $first
    written $1
}
written() { python $source/animals/write.py $1 $work/$1 $mod; }          # its bones and movements alone, with the skin as it is
bones() { python $source/animals/write.py $1 $work/$1 $mod bones; }    # what holds it together, in seconds
moves() { python $source/animals/write.py $1 $work/$1 $mod moves; }    # its movements alone, in seconds
gator() { animal gator aged; }
flamingo() { animal flamingo; }
pelican() { animal pelican; }
surfaces() { (cd $source && python -m kit.surfaces ../../$work/surfaces && python -m kit.leaves ../../$work/surfaces); mkdir -p $mod/textures/king_tide; cp $work/surfaces/*.dds $mod/textures/king_tide/; }
sounds() { (cd $source && python -m kit.sounds ../../$mod/sound/fx/king_tide); }
land() { python $source/land.py $mod; }
trials() {
    python $source/trials/water_world.py $world
    mkdir -p $world/nvse/user_defined_functions/KingTideTrial
    cp $source/trials/scripts/*.txt $world/nvse/user_defined_functions/KingTideTrial/
}

for part in ${@:-gator flamingo pelican surfaces sounds land trials}; do echo "== $part"; ${part/-/ }; done
