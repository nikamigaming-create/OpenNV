#!/bin/bash
# keep-vault.sh "<message>": brings the scripts that build the vault and its map into worlds/vault on the one branch, and commits only those.
cd D:/code/OpenNV || exit 1
case "$(git branch --show-current)" in codex/opennv-unified|asterisk/next) ;; *) echo "not on the one branch"; exit 1;; esac
rm -rf worlds/vault
for f in local/game-wire/*.py local/game-wire/*.sh local/game-wire/*.cpp local/game-wire/*.hpp local/bench/*.py local/bench/*.sh local/map-world/*.py local/map-world/run.sh local/map-world/begin/*.txt local/map-world/stage/*.py local/map-world/stage/*.hpp local/map-world/stage/*.cpp local/map-world/stage/*.cmd local/map-world/stage/*.def local/map-world/stage/README.md local/map-world/stage/plays/*.txt local/map-world/stage/tales/*.txt local/ring/*.hpp local/ring/*.cpp local/ring/*.py local/ring/*.cmd local/ring/*.def local/ring/README.md local/ring/game/*.py local/ring/game/*.sh local/ring/sound/*.py local/ring/sound/*.json local/ring/film/*.py local/ring/shapes/*.py local/ring/shapes/*.sh local/game-wire/*.cmd local/game-wire/*.def local/scene/*.py local/scene/*.cpp local/scene/*.hpp local/scene/*.cmd local/scene/*.def local/status/*.py local/backpack/*.hpp local/backpack/*.cpp local/backpack/*.cmd local/backpack/*.def local/backpack/README.md local/backpack/mods/FC\ Backpack/NVSE/Plugins/*.ini local/backpack/mods/FC\ Backpack/menus/prefabs/FCBackpack/*.xml local/vault-model/*.py local/vault-model/*.sh local/vault-model/contract.md local/vault-model/art/*.png local/pitch/table.py; do d=worlds/vault/${f#local/}; mkdir -p "$(dirname "$d")"; [ -f "$f" ] && cp "$f" "$d"; done
git add -A worlds/vault
git diff --cached --quiet -- worlds/vault && { echo "nothing new"; exit 0; }
private=$(whoami)"|"$(git config user.email | cut -d@ -f1)"|[@]gmail"
git grep --cached -nIiE "$private" -- worlds/vault && { echo "a private name is in there"; exit 1; }
git commit -q -m "$1" ${TRAILER:+-m "$TRAILER"} -- worlds/vault && git show --stat --format='%h %s' | tail -40
