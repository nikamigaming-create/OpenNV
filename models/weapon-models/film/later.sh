S=D:/code/OpenNV/local/weapon-models/originals; W=D:/code/OpenNV
seq 0 3 | xargs -P 2 -I{} bash $S/one.sh {}
echo FILMED; mkdir -p $S/ws; mv $W/runtime/tools/WeaponShow $S/ws/; cd $W; export OPENNV_DOTNET='D:\code\gd\dotnet\dotnet.exe'
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/Test-GodotRuntime.ps1 -Godot 'D:\code\gd\Godot_v4.8-dev7_mono_win64\Godot_v4.8-dev7_mono_win64_console.exe' > $S/gate.txt 2>&1; echo GATE rc $?
mv $S/ws/WeaponShow $W/runtime/tools/; tail -8 $S/gate.txt | cut -c1-400
