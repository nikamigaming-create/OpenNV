#!/bin/bash
# build.sh [part]...: makes High Water out of its source, into the git-ignored folder local/high-water.
# Parts, in this order when none is named: gator flamingo pelican surfaces sounds land trials squad
# written-gator and the like only write its model and movements again, moves-gator only its movements, bones-gator only its bones.
# BLENDER names Blender if it is not at its usual place. Nothing in the results is taken from a game.
set -eo pipefail
cd "$(dirname "$0")/../.."
export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
source=mods/high-water work=local/high-water/make mod=local/high-water/mod world=local/high-water/world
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
surfaces() { (cd $source && python -m kit.surfaces ../../$work/surfaces && python -m kit.leaves ../../$work/surfaces); mkdir -p $mod/textures/highwater; cp $work/surfaces/*.dds $mod/textures/highwater/; }
sounds() { (cd $source && python -m kit.sounds ../../$mod/sound/fx/highwater); }
land() { python $source/land.py $mod; }
squad() { python mods/squad/squad.py local/high-water/squad; }
trials() {
    python $source/trials/water_world.py $world
    mkdir -p $world/nvse/user_defined_functions/HighWaterTrial
    cp $source/trials/scripts/*.txt $world/nvse/user_defined_functions/HighWaterTrial/
}

for part in ${@:-gator flamingo pelican surfaces sounds land trials squad}; do echo "== $part"; ${part/-/ }; done
