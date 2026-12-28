#!/bin/bash
# alone.sh <command…>: runs a build when no other build of ours runs, in whichever worktree. The PC has memory for one compiler.
# The build of the main tree goes before all others: everybody's pictures wait for it.
L=/d/code/OpenNV/local/bench/compiling; F=/d/code/OpenNV/local/bench/compiling-first
[[ "$*" == *local/bench/build.sh* ]] && first=1 && echo $$ > $F
until { [ -n "$first" ] || [ ! -e $F ]; } && mkdir $L 2>/dev/null; do
  h=$(cat $L/holder 2>/dev/null); [ -n "$h" ] && [ ! -d /proc/$h ] && rm -f $L/holder && rmdir $L 2>/dev/null
  h=$(cat $F 2>/dev/null); [ -n "$h" ] && [ ! -d /proc/$h ] && rm -f $F
  sleep 3
done
echo $$ > $L/holder; [ -n "$first" ] && rm -f $F
trap "rm -f $L/holder; rmdir $L" EXIT
"$@"
