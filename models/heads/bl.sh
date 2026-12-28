#!/bin/bash
# bl.sh <script> <arguments>: one Blender of ours at a time, four threads
cd "$(dirname "$0")"
until mkdir lock 2>/dev/null; do sleep 2; done; trap 'rmdir lock' EXIT
/d/SteamLibrary/steamapps/common/Blender/blender.exe -b --factory-startup -t 4 --python-exit-code 3 --python "$1" -- "${@:2}" 2>&1 | grep -v "^Saved\|^Fra\|^Time\|Sample\|^$\|Blender 5\|quit\|^Info\|Remaining\|  render  \|INFO\|WARNING: More" | tail -${LINES_MAX:-16}
