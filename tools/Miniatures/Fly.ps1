[CmdletBinding()]
param(
    [string]$Place = 'Balmora',
    [string]$Master = 'D:\SteamLibrary\steamapps\common\Morrowind\Data Files\Morrowind.esm',
    [string]$World,
    [string]$Godot = 'D:\code\gd\Godot_v4.8-dev7_mono_win64\Godot_v4.8-dev7_mono_win64_console.exe',
    [string[]]$Stops = @(),
    [switch]$Observe,
    [switch]$Check
)
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $Master).Path
Push-Location -LiteralPath $PSScriptRoot
try {
    & {
        . "$PSScriptRoot/../../scripts/ManagedToolchain.ps1"
        if (!$env:OPENNV_DOTNET -and (Test-Path 'D:/code/gd/dotnet/dotnet.exe')) {
            $env:OPENNV_DOTNET = 'D:/code/gd/dotnet/dotnet.exe'
        }
        Initialize-OpenNVManagedToolchain
        dotnet build --disable-build-servers -v:q
        if ($LASTEXITCODE) { throw 'Miniature build failed' }
        $options = @('--path', '.')
        if ($Check -or $Place -eq '*') { $options += '--headless' }
        $options += @('--', $source, $Place)
        if ($World) { $options += $World }
        foreach ($stop in $Stops) { $options += "--stop=$stop" }
        if ($Observe) { $options += '--observe' }
        & $Godot @options
        if ($LASTEXITCODE) { throw 'Cannot load this master or destination. Use -Place "*" to list places.' }
    }
} finally {
    Pop-Location
}
