# city.sh <front,above|...> <name…>: makes pieces of the city one after another through the shared Blender places
cd /d/code/OpenNV; v=$1; shift
for n in "$@"; do bash local/bench/blender.sh -b -t 3 --python-exit-code 3 --python local/people-models/city.py -- $n $FINAL renders $v 2>&1 | grep -E "PLANNED|Error|error|File \"|DROP|MESH|tris|Traceback" | grep -v "^Info" | tail -8; done
