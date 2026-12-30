[CmdletBinding()]
param(
    [string]$Steam = 'D:\SteamLibrary\steamapps\common',
    [ValidateRange(0,6)][int]$Game = 0,
    [string]$Place,
    [string[]]$Stops = @(),
    [switch]$Observe,
    [switch]$Check
)
$ErrorActionPreference = 'Stop'
$games = @(
    @{Name='Morrowind'; Path='Morrowind\Data Files\Morrowind.esm'; Start='Balmora'}
    @{Name='Oblivion'; Path='Oblivion\Data\Oblivion.esm'; Start='Imperial City Waterfront'}
    @{Name='Skyrim SE'; Path='Skyrim Special Edition\Data\Skyrim.esm'; Start='WhiterunWorld'}
    @{Name='Fallout 3'; Path='Fallout 3 goty\Data\Fallout3.esm'; Start='MegatonWorld'}
    @{Name='New Vegas'; Path='Fallout New Vegas\Data\FalloutNV.esm'; Start='Goodsprings'}
    @{Name='Fallout 4 VR'; Path='Fallout 4 VR\Data\Fallout4.esm'; Start='BostonCommon'}
)
if (!$Game) {
    Write-Host 'OpenNV    /    Miniature flights'
    for ($i=0; $i -lt $games.Count; $i++) {
        Write-Host ('  {0}    {1}    /    {2}' -f ($i+1),$games[$i].Name,$games[$i].Start)
    }
    $Game = [int](Read-Host 'Choose a game (1-6)')
    if ($Game -lt 1 -or $Game -gt $games.Count) { throw 'Choose a number from 1 to 6.' }
}
$pick = $games[$Game-1]
if (!$Place) { $Place = $pick.Start }
Write-Host 'O  Observe    N  Resident    T  Hour    M  Destinations    F  Free flight    WASD  Move    Q/E  Height    End  Town    R  Replay'
& "$PSScriptRoot\Fly.ps1" -Master (Join-Path $Steam $pick.Path) -Place $Place -Stops $Stops -Observe:$Observe -Check:$Check
