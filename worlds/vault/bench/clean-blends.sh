cd D:/code/OpenNV; PY=/d/SteamLibrary/steamapps/common/Blender/5.3/python/bin/python.exe; BL=D:/SteamLibrary/steamapps/common/Blender/blender.exe; L=local/bench
if [ -z "$OPEN_ONLY" ]; then
  for k in 0 1 2 3; do "$PY" -u $L/unname.py $L/blends.txt $k 4 > $L/un-$k.txt 2>&1 & done; wait; cat $L/un-?.txt
  for k in 0 1 2 3; do "$PY" -u $L/scan.py $L/blends.txt $k 4 > $L/scan-$k.txt 2>&1 & done; wait; tail -qn 1 $L/scan-?.txt; echo "still named: $(grep -hi "$USERNAME" $L/scan-?.txt | wc -l)"
fi
split -n l/3 -d $L/blends.txt $L/open-part-
for k in 00 01 02; do "$BL" -b --factory-startup -t 2 -P $L/opens.py -- $L/open-part-$k > $L/open-$k.txt 2>&1 & done; wait
echo "opened $(grep -h '^OPENS' $L/open-0?.txt | wc -l) of 354"; grep -hiE "error|Traceback|corrupt" $L/open-0?.txt | sort | uniq -c | head
