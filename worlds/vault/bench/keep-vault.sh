#!/bin/bash
# keep-vault.sh "<message>": puts the scripts that build the vault and its map on the branch codex/vault, under worlds/vault. The working folder is not touched.
cd D:/code/OpenNV || exit 1
export GIT_INDEX_FILE=$(mktemp -u); base=$(git rev-parse -q --verify refs/heads/codex/vault || git rev-parse HEAD)
git read-tree $base; git rm -r -q --cached --ignore-unmatch worlds/vault
keep() { git update-index --add --cacheinfo "100644,$(git hash-object -w "local/$1"),worlds/vault/$1"; }
for f in local/game-wire/*.py local/game-wire/*.sh local/game-wire/*.cpp local/game-wire/*.hpp local/bench/*.py local/bench/*.sh local/map-world/*.py local/map-world/run.sh local/map-world/begin/*.txt local/map-world/stage/*.py local/map-world/stage/*.hpp local/map-world/stage/*.cpp local/map-world/stage/*.cmd local/map-world/stage/*.def local/map-world/stage/README.md local/map-world/stage/plays/*.txt local/map-world/stage/tales/*.txt local/ring/*.hpp local/ring/*.cpp local/ring/*.py local/ring/*.cmd local/ring/*.def local/ring/README.md local/backpack/*.hpp local/backpack/*.cpp local/backpack/*.cmd local/backpack/*.def local/backpack/README.md local/backpack/mods/FC\ Backpack/NVSE/Plugins/*.ini local/backpack/mods/FC\ Backpack/menus/prefabs/FCBackpack/*.xml local/vault-model/*.py local/vault-model/*.sh local/vault-model/contract.md local/vault-model/art/*.png local/pitch/table.py; do keep "${f#local/}"; done
tree=$(git write-tree); rm -f "$GIT_INDEX_FILE"; unset GIT_INDEX_FILE
[ "$tree" = "$(git rev-parse $base^{tree})" ] && { echo "nothing new"; exit 0; }
new=$(printf '%s\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\n' "$1" | git commit-tree $tree -p $base) && git update-ref refs/heads/codex/vault $new && git show --stat --format='%h %s' $new | tail -60
