[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Godot,
    [Parameter(Mandatory)][string]$FalloutRoot,
    [Parameter(Mandatory)][string]$Fallout2Root,
    [Parameter(Mandatory)][string]$NewVegasRoot,
    [Parameter(Mandatory)][string]$Fallout3Root,
    [switch]$Graphics
)

# This tests the real presentation from the installed files. It does not
# establish visual likeness, navigation or script parity.
$ErrorActionPreference = 'Stop'
$runtime = Join-Path (Split-Path -Parent $PSScriptRoot) 'runtime'
$previous = $env:OPENNV_RUNTIME_ROOT, $env:OPENNV_TEST_FO3_ROOT
$scratch = [IO.Directory]::CreateDirectory((Join-Path ([IO.Path]::GetTempPath()) ('opennv-interior-' + [guid]::NewGuid().ToString('N'))))
try {
    $env:OPENNV_RUNTIME_ROOT = $runtime
    $env:OPENNV_TEST_FO3_ROOT = (Resolve-Path -LiteralPath $Fallout3Root).Path
    $donor = (Resolve-Path -LiteralPath $NewVegasRoot).Path
    $maps = @(
        @{ Id = 'fallout-1'; Root = $FalloutRoot; Path = 'maps/v13ent.map'; Levels = 1; Family = 'Cave' }
        @{ Id = 'fallout-1'; Root = $FalloutRoot; Path = 'maps/vault13.map'; Levels = 3; Family = 'Vault' }
        @{ Id = 'fallout-2'; Root = $Fallout2Root; Path = 'maps/arcaves.map'; Levels = 3; Family = 'Temple' }
    )
    $display = @(if ($Graphics) { '--windowed', '--resolution', '960x540' } else { '--headless' })
    foreach ($map in $maps) {
        $install = (Resolve-Path -LiteralPath $map.Root).Path
        $log = Join-Path $scratch.FullName 'godot.log'
        $ErrorActionPreference = 'Continue' # Windows PowerShell turns native stderr into errors
        $output = & $Godot @display --xr-mode off --path $runtime --log-file $log @(
            'res://tools/ClassicSceneryFitAudit/ClassicSceneryFitAudit.tscn', '--', # a bare -- is dropped by Windows PowerShell
            '--rooms', $map.Id, $install, $donor, $map.Path
        ) 2>&1
        $status = $LASTEXITCODE
        $ErrorActionPreference = 'Stop'
        $output | Select-String 'OPENNV_ROCK_CONTACT|OPENNV_ROOM_|ERROR|Exception|OPENNV_\w*UNRESOLVED|unresolved=[1-9]|DIVERGENCE'
        $path = [regex]::Escape($map.Path)
        $levels = $map.Levels
        if (Select-String -LiteralPath $log -Quiet -Pattern '^(?:SCRIPT |SHADER )?ERROR:|Shader compilation failed') {
            throw "Godot reported an engine or shader error on $($map.Path)."
        }
        if ($Graphics -and @($output -match '^OPENNV_ROOM_DRAWS level=[012] frames=2$').Count -ne $levels) {
            throw "The graphics run did not draw both views for all elevations of $($map.Path)."
        }
        $sections = $output -match '^OPENNV_ROOM_SECTIONS level=[012] samples=[1-9]\d* openSpans=0\s*$'
        $contacts = $output -match '^OPENNV_ROCK_CONTACT floor=[012] checks=[1-9]\d* .* open=0\s*$'
        $records = $output -match "^OPENNV_ROOM_CHECK map=$path "
        if ($status -ne 0 -or $records.Count -ne $levels -or $sections.Count -ne $levels -or $contacts.Count -ne $levels -or
            !($output -match "^OPENNV_ROOM_AUDIT_PASS map=$path levels=$($levels)$") -or
            ($output -match 'SCRIPT ERROR|^ERROR:|OPENNV_\w*UNRESOLVED|unresolved=[1-9]|DIVERGENCE')) {
            throw "The full interior check for $($map.Id) failed (Godot $status)."
        }
        foreach ($level in 0..($levels - 1)) {
            if (!($contacts -match " floor=$level ") -or !($sections -match " level=$level ") -or
                !($records -match " level=$level visibleWalls=[1-9]\d* walls=[1-9]\d* seams=[1-9]\d* .*missing=0 errors=0 sprites=\{\}$")) {
                throw "Incomplete structural coverage for $($map.Id) on elevation $level."
            }
        }
        if (!($records -match ' articulations=[1-9]\d* frames=[1-9]\d* ') -or
            ($map.Family -eq 'Vault' -and !($records -match ' mounted=[1-9]\d* ')) -or
            ($map.Family -eq 'Temple' -and (!($records -match ' lowered=[1-9]\d* ') -or
                ($records -notmatch ' stoneRoof=[1-9]\d* rise=(?:0[.,]0*[1-9]\d*|[1-9]\d*(?:[.,]\d+)?) ')))) {
            throw "The required moving assemblies, cave joints, mounts or recessed floors were absent for $($map.Path)."
        }
    }
} finally {
    $env:OPENNV_RUNTIME_ROOT, $env:OPENNV_TEST_FO3_ROOT = $previous
    if ($scratch.Parent.FullName -eq [IO.Path]::GetTempPath().TrimEnd('\', '/') -and
        $scratch.Name.StartsWith('opennv-interior-')) {
        Remove-Item -LiteralPath $scratch.FullName -Recurse -Force
    }
}
