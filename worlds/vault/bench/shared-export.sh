# shared-export.sh <1|2> <parts>: writes parts of the shared export, inside a turn that is already held
W=D:/code/OpenNV/.claude/worktrees/agent-abd555a218584c2cb; cd $W; g=D:/SteamLibrary/steamapps/common
export HAVE=1 PATH=/d/code/gd/dotnet:$PATH DOTNET_ROOT=D:/code/gd/dotnet
[ $1 = 1 ] && i="$g/Fallout" || i="$g/Fallout 2"
dotnet run --no-build -c Debug --project tools/OpenNV.SharedContent -- export fallout-$1 --install "$i" --stage "$g/Fallout New Vegas/Data" --to D:/code/OpenNV/local/shared-export/${TO:-new} --godot D:/code/OpenNV/local/bench/shared-godot1.cmd --only $2 > $W/.shared-log.txt 2>&1; echo exit=$?; grep -aE "OPENNV_SHARED_(EXPORT|FAIL)|Unhandled" $W/.shared-log.txt | cut -c1-900 | head -20; grep -aE "^(ERROR|WARNING|SCRIPT ERROR)" $W/.shared-log.txt | cut -c1-200 | sort | uniq -c | sort -rn | head -12; grep -ac OPENNV_SHARED_PART $W/.shared-log.txt; rm -f $W/.shared-log.txt
