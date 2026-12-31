# pistols.sh <campaign>: the full robot test on all nine, three at a time
S=D:/code/OpenNV/local/weapon-models/work; unset PICS; export LIMIT=400 DOTNET_ROOT=/d/code/gd/dotnet; G=pistol_10mm,desert_eagle,desert_eagle_ext,magnum_44,magnum_44_speed,mauser,pistol_14mm,pistol_223,zip_gun
for i in 0 1 2; do bash D:/code/OpenNV/local/weapon-models/robot/hands.sh $1 $G $i/3 $S/g/a$i.log & done; wait; grep -haE "capacity|from empty|never|GUN_HANDS_|FAILED|^  own" $S/g/a?.log | cut -c1-240
