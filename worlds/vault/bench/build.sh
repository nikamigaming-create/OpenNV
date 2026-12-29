#!/bin/bash
# build.sh [project...]: builds OpenNV and its exporter, or only the projects named, and fails when one does. Run it through alone.sh.
cd /d/code/OpenNV || exit 1; export PATH=/d/code/gd/dotnet:$PATH DOTNET_ROOT=D:/code/gd/dotnet
[ $# -gt 0 ] || set -- runtime/OpenNV.csproj tools/OpenNV.SharedContent/OpenNV.SharedContent.csproj
for project in "$@"; do
  configuration=Release; [[ $project == runtime/* ]] && configuration=Debug
  dotnet build "$project" -c $configuration --nologo -v q || exit 1
done
