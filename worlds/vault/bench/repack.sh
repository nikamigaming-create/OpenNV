cd D:/code/OpenNV
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/Publish-Models.ps1 -Tag models-2026-12-27 -Destination local/models-release || exit 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/Get-Models.ps1 -Sources -From local/models-release || exit 1
git status --short | head; git diff --stat | tail -2; git diff --check && echo "no stray spaces"
