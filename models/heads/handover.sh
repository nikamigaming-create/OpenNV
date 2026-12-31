#!/bin/bash
# handover.sh <person>...: finished files to the game's folders
cd "$(dirname "$0")"; R=/d/code/OpenNV
for p in "$@"; do cp out/$p.glb $R/runtime/assets/classic/heads/ && cp out/$p.blend $R/art/classic/heads/ && ls -la $R/runtime/assets/classic/heads/$p.glb $R/art/classic/heads/$p.blend; done
