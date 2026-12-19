[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Godot,
    [Parameter(Mandatory)][string]$FalloutRoot,
    [Parameter(Mandatory)][string]$Fallout2Root,
    [Parameter(Mandatory)][string]$NewVegasRoot,
    [Parameter(Mandatory)][string]$Fallout3Root
)

# This tests the real presentation from the installed files. It does not
# establish visual likeness, navigation or script parity.
$ErrorActionPreference = 'Stop'
$runtime = Join-Path (Split-Path -Parent $PSScriptRoot) 'runtime'
$previous = $env:OPENNV_RUNTIME_ROOT, $env:OPENNV_TEST_FO3_ROOT
$scratch = [IO.Directory]::CreateTempSubdirectory('opennv-interior-')
try {
    $env:OPENNV_RUNTIME_ROOT = $runtime
    $env:OPENNV_TEST_FO3_ROOT = (Resolve-Path -LiteralPath $Fallout3Root).Path
    $donor = (Resolve-Path -LiteralPath $NewVegasRoot).Path
    $maps = @(
        @{ Id = 'fallout-1'; Root = $FalloutRoot; Path = 'maps/vault13.map' }
        @{ Id = 'fallout-2'; Root = $Fallout2Root; Path = 'maps/arcaves.map' }
    )
    foreach ($map in $maps) {
        $install = (Resolve-Path -LiteralPath $map.Root).Path
        $log = Join-Path $scratch.FullName 'godot.log'
        $output = & $Godot --headless --xr-mode off --path $runtime --log-file $log `
            res://tools/ClassicSceneryFitAudit/ClassicSceneryFitAudit.tscn -- `
            --rooms $map.Id $install $donor $map.Path 2>&1
        $status = $LASTEXITCODE
        $output | Select-String 'OPENNV_ROOM_|ERROR|Exception|UNRESOLVED|DIVERGENCE'
        $path = [regex]::Escape($map.Path)
        $records = $output -match "^OPENNV_ROOM_CHECK map=$path "
        if ($status -ne 0 -or $records.Count -ne 3 -or
            !($output -match "^OPENNV_ROOM_AUDIT_PASS map=$path levels=3$") -or
            ($output -match 'SCRIPT ERROR|^ERROR:|UNRESOLVED|DIVERGENCE')) {
            throw "The full interior check for $($map.Id) failed (Godot $status)."
        }
        foreach ($level in 0,1,2) {
            if (!($records -match " level=$level visibleWalls=[1-9]\d* walls=[1-9]\d* seams=[1-9]\d* .*missing=0 errors=0 sprites=\{\}$")) {
                throw "Incomplete structural coverage for $($map.Id) on elevation $level."
            }
        }
        if (!($records -match ' articulations=[1-9]\d* frames=[1-9]\d* ') -or
            ($map.Id -eq 'fallout-1' -and !($records -match ' mounted=[1-9]\d* ')) -or
            ($map.Id -eq 'fallout-2' -and !($records -match ' lowered=[1-9]\d* '))) {
            throw "The required moving assemblies, mounts or recessed floors were absent for $($map.Id)."
        }
    }
} finally {
    $env:OPENNV_RUNTIME_ROOT, $env:OPENNV_TEST_FO3_ROOT = $previous
    if ($scratch.Parent.FullName -eq [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath()) -and
        $scratch.Name.StartsWith('opennv-interior-')) {
        Remove-Item -LiteralPath $scratch.FullName -Recurse -Force
    }
}
