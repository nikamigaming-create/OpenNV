# blender.sh <blender arguments>: Blender in one of three places, so that the computer never runs out of memory. Waits for a free one.
S=/d/code/OpenNV/local/bench/blenders; mkdir -p $S
while :; do
  for n in 1 2 3; do
    if mkdir $S/$n 2>/dev/null; then
      echo $$ > $S/$n/holder; trap 'rm -rf '"$S/$n" EXIT INT TERM
      "/d/SteamLibrary/steamapps/common/Blender/blender.exe" "$@"; exit $?
    fi
    h=$(cat $S/$n/holder 2>/dev/null); [ -n "$h" ] && ! kill -0 "$h" 2>/dev/null && rm -rf "$S/$n"
  done
  sleep 2
done
