#!/bin/bash
# keep-models.sh "<message>": puts the scripts that our own models are made with on the branch codex/models, under models/. Only scripts and notes: no model, no picture, nothing of a game.
# A script that names somebody's folder stays here and is reported.
cd D:/code/OpenNV || exit 1
export GIT_INDEX_FILE=$(mktemp -u); base=$(git rev-parse -q --verify refs/heads/codex/models)
git read-tree --empty; list=$(mktemp)
(cd local && find boss-models people-models crew-models tactics-models tactics-props item-models sea-models weapon-models film-models opening-models heads wild tactics model-gallery films town-surfaces -type f \( -name '*.py' -o -name '*.sh' -o -name '*.md' -o -name '*.cs' -o -name '*.csproj' \) -not -path '*/__pycache__/*' -not -path '*/obj/*' -not -path '*/bin/*') | sort > $list
bad=$(cd local && tr '\n' '\0' < $list | xargs -0 grep -lIE "$USERNAME|[Uu]sers[/\\\\]+[a-z]"); [ -n "$bad" ] && echo "not kept: $bad"
grep -vxF "${bad:-none}" $list > $list.good
paste <(sed 's#^#local/#' $list.good | git hash-object -w --stdin-paths) $list.good | sed -E 's#^([0-9a-f]+)\t(.*)#100644 \1\tmodels/\2#' | git update-index --add --index-info
tree=$(git write-tree); rm -f "$GIT_INDEX_FILE" $list $list.good; unset GIT_INDEX_FILE
[ -n "$base" ] && [ "$tree" = "$(git rev-parse $base^{tree})" ] && { echo "nothing new"; exit 0; }
new=$(printf '%s\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\n' "$1" | git commit-tree $tree ${base:+-p $base}) && git update-ref refs/heads/codex/models $new && git show --stat --format='%h %s' $new | tail -1
