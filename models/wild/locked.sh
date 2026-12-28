#!/bin/bash
# locked.sh <script.py>: makes my edits while nobody builds, then builds.
cd /d/code/OpenNV/local/films/crew
until mkdir building 2>/dev/null; do holder=$(cat building/holder 2>/dev/null); [ -n "$holder" ] && [ ! -d /proc/$holder ] && rm -f building/holder && rmdir building 2>/dev/null; sleep .3; done
echo $$ > building/holder
cd /d/code/OpenNV; for s in "$@"; do python3 $s || { rm -f local/films/crew/building/holder; rmdir local/films/crew/building; echo EDIT FAILED $s; exit 1; }; done
rm -f local/films/crew/building/holder; rmdir local/films/crew/building
bash local/films/crew/build.sh
