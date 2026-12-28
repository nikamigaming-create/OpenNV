# build.sh: the build my checks use; fails when it does
cd /d/code/OpenNV; export PATH=/d/code/gd/dotnet:$PATH DOTNET_ROOT=D:/code/gd/dotnet
powershell -NoProfile -ExecutionPolicy Bypass -File local/bench/quietray.ps1 > local/bench/out/qr.txt 2>&1; grep -E " error |Error" local/bench/out/qr.txt | sort -u | cut -c1-260 | head
grep -q " 0 Error(s)" local/bench/out/qr.txt
