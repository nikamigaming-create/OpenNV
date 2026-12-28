#!/bin/bash
# build.sh: builds the main tree for a look at a film. One build at a time; waits while the tree is frozen for the full checks.
# Whoever waited while another build took in the same sources gets its result without building again.
cd /d/code/OpenNV/local/films/crew
while [ -e FROZEN ] || ! mkdir building 2>/dev/null; do
  # Whoever holds the lock wrote down who they are. If they are gone, so is their claim.
  holder=$(cat building/holder 2>/dev/null); [ -n "$holder" ] && [ ! -d /proc/$holder ] && rm -f building/holder && rmdir building 2>/dev/null
  sleep 2
done
echo $$ > building/holder
trap 'rm -f /d/code/OpenNV/local/films/crew/building/holder; rmdir /d/code/OpenNV/local/films/crew/building' EXIT
cd /d/code/OpenNV
if [ -e local/films/crew/built ] && [ -z "$(find runtime/src runtime/tools runtime/config runtime/OpenNV.csproj \( -name "*.cs" -o -name "*.csproj" -o -name "*.json" \) -newer local/films/crew/built -print -quit)" ]; then
  cat local/films/crew/built; exit 0
fi
touch local/films/crew/begun
timeout -k 5 900 bash local/bench/alone.sh bash local/bench/build.sh > local/films/crew/said 2>&1; code=$?
cat local/films/crew/said
if grep -q "0 Error(s)" local/films/crew/said; then touch -r local/films/crew/begun local/films/crew/said; mv local/films/crew/said local/films/crew/built; fi
exit $code
