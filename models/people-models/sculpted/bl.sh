#!/bin/bash
# bl.sh <script> <arguments> [, <script> <arguments> ...]
# One Blender after another, below normal priority and on four threads, so that it may run at any time beside the others' work.
# Pictures from the game are not made here: they go as a job into local/bench/queue.
set -o pipefail; cd "$(dirname "$0")"
run() {
  /d/SteamLibrary/steamapps/common/Blender/blender.exe -b --factory-startup -t 4 --python-exit-code 3 --python "$1" -- "${@:2}" 2>&1 | grep -v "^Saved\|^Fra\|^Time\|Sample\|^$\|Blender 5\|quit\|^Info\|Remaining\|  render  \|INFO\|WARNING: More" | tail -${LINES_MAX:-14}
}
job=()
for word in "$@"; do
  if [ "$word" = , ]; then run "${job[@]}" || exit $?; job=(); else job+=("$word"); fi
done
run "${job[@]}"
