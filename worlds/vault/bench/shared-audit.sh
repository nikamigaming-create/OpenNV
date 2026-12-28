# shared-audit.sh <1|2> <films...>: records films once more and compares them with what was seen, inside a turn that is already held
cd D:/code/OpenNV/.claude/worktrees/agent-abd555a218584c2cb; export HAVE=1; g=D:/SteamLibrary/steamapps/common
n=$1; shift; [ $n = 1 ] && i="$g/Fallout" || i="$g/Fallout 2"
bash D:/code/OpenNV/local/bench/godot1 --xr-mode off --audio-driver Dummy --resolution 64x64 --path runtime res://tools/SharedContent/Films/FilmPlaybackAudit.tscn -- "$i" fallout-$n "$g/Fallout New Vegas/Data" D:/code/OpenNV/local/shared-export/audit "$@" 2>&1 | grep -aE "OPENNV_SHARED" | cut -c1-1200
