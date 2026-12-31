[CmdletBinding()]
param(
    [string]$Steam = 'D:\SteamLibrary\steamapps\common',
    [ValidateRange(0,11)][int]$Game = 0,
    [string]$Place,
    [string[]]$Stops = @(),
    [string]$World,
    [string]$Local = $env:OPENNV_LOCAL,
    [string]$Interview,
    [string]$Plugin,
    [string]$WorldSet = $env:OPENNV_FLIGHT_SET,
    [string[]]$Content = @(),
    [string]$Itinerary,
    [string]$Film,
    [ValidateRange(0,86400)][int]$Seconds = 0,
    [ValidateSet(24,30,60)][int]$Rate = 60,
    [ValidateRange(1,4)][int]$Samples = 1,
    [ValidateRange(1,12)][int]$Detail,
    [ValidateRange(1,2)][double]$Supersample = 1,
    [ValidateRange(0.1,5)][double]$Span = 1,
    [ValidateRange(0,300)][double]$Establish = 0,
    [ValidateRange(-360,360)][double]$Heading = 0,
    [ValidateRange(-55,55)][double]$Angle,
    [string[]]$Overlay = @(),
    [switch]$Close,
    [switch]$Clothing,
    [ValidateRange(-40,40)][double]$Rise = 0,
    [switch]$Cast,
    [switch]$Schedule,
    [ValidateRange(0,23)][int]$Hour,
    [string]$Speaker,
    [string]$Reading,
    [ValidateRange(0,86400)][double]$Offset,
    [switch]$OnlyPlugin,
    [switch]$Hardcore,
    [switch]$Interior,
    [switch]$Tabletop,
    [switch]$Expansions,
    [switch]$Survey,
    [switch]$Glide,
    [switch]$Track,
    [switch]$Tour,
    [switch]$List,
    [switch]$Grid,
    [switch]$Scripts,
    [switch]$MotionAudit,
    [ValidateRange(0,36000)][int]$ProfileFrames = 0,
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
    @{Name='Fallout 1'; Path='Fallout New Vegas\Data\FalloutNV.esm'; Start='Shady Sands'; Plugin='worlds/ready/fallout-1/Data/FCFallout1.esp'; Package='worlds/built/OpenNV by Filthy Casuals - Southern California/FCFallout1.esp'}
    @{Name='Fallout 2'; Path='Fallout New Vegas\Data\FalloutNV.esm'; Start='Arroyo Village'; Plugin='worlds/built/fallout-2/Data/FCFallout2.esp'; Package='worlds/built/OpenNV by Filthy Casuals - New California/FCFallout2.esp'}
    @{Name='Tactics'; Path='Fallout New Vegas\Data\FalloutNV.esm'; Start='Brahmin Wood'; Plugin='worlds/built-tactics/Data/FCTactics.esp'}
    @{Name='High Water'; Path='Fallout New Vegas\Data\FalloutNV.esm'; Start='HWMiami'; Plugin='high-water/mod/HighWater.esp'}
    @{Name='The Long Haul'; Path='Fallout New Vegas\Data\FalloutNV.esm'; Start='Freight Yard'; Plugin='worlds/built/the-long-haul/Data/FCTheLongHaul.esp'}
)
if ($Interview -and !$Game) { $Game = 11 }
if (!$Game) {
    Write-Host 'OpenNV    /    Miniature flights'
    for ($i=0; $i -lt $games.Count; $i++) {
        Write-Host ('  {0}    {1}    /    {2}' -f ($i+1),$games[$i].Name,$games[$i].Start)
    }
    $Game = [int](Read-Host 'Choose a game (1-11)')
    if ($Game -lt 1 -or $Game -gt $games.Count) { throw 'Choose a number from 1 to 11.' }
}
$pick = $games[$Game-1]
if (!$Local) {
    $Local = Join-Path $PSScriptRoot '../../local'
    if (!(Test-Path -LiteralPath (Join-Path $Local 'worlds')) -and (Test-Path -LiteralPath "$PSScriptRoot/../../../worlds")) {
        $Local = Join-Path $PSScriptRoot '../../..'
    }
}
if ($pick.Plugin) {
    if (!$WorldSet -and !$Plugin -and !$Overlay -and !$Content -and $Game -in 7,8) {
        $bank = Join-Path $Local 'worlds/bank/flight.json'
        if (Test-Path -LiteralPath $bank -PathType Leaf) { $WorldSet = $bank }
    }
    if ($WorldSet -and $Game -in 7,8,9,10) {
        if ($Plugin -or $Content -or $Overlay) { throw 'Use a flight set or an explicit plugin and content stack.' }
        . "$PSScriptRoot/WorldSet.ps1"
        $build = Get-OpenNVFlightBuild -File $WorldSet -Game $pick.Name
        $Plugin = $build.Plugin
        $Content = $build.Content
        if (!$Place -and $build.Start) { $Place = $build.Start }
        if (!$World -and $build.World) { $World = $build.World }
    }
    if (!$Plugin) {
        $Plugin = Join-Path $Local $pick.Plugin
        if ($pick.Package -and !(Test-Path -LiteralPath $Plugin -PathType Leaf)) {
            Write-Warning "Local campaign build unavailable at $Plugin. Trying the installed package."
            $Plugin = Join-Path $Local $pick.Package
        }
    }
    $selected = Get-Item -LiteralPath $Plugin -ErrorAction Stop
    Write-Host ("Campaign {0} ({1:N0} bytes, written {2:u})" -f $selected.FullName, $selected.Length, $selected.LastWriteTimeUtc)
    $OnlyPlugin = $true
    if ($Game -eq 11 -and !$Content) {
        $Content = if ($env:OPENNV_TTW_DATA) { $env:OPENNV_TTW_DATA } else { 'D:/TTW/Installed' }
    }
}
if ($Interview) {
    $folder = Join-Path $Local 'out/Field-Journal/Interviews'
    if ($Game -eq 11) {
        $scenes = Get-Content -LiteralPath (Join-Path $folder 'interviews.json') -Raw | ConvertFrom-Json
        $roles = @(
            foreach ($scene in $scenes) {
                foreach ($part in 0,1) {
                    $id = "$($scene.world)-$part"
                    $file = Join-Path $folder "$id.json"
                    $role = Get-Content -LiteralPath $file -Raw | ConvertFrom-Json
                    [PSCustomObject]@{ Id=$id; Name=$role.Lines[0].Speaker; Scene=$scene.town; Town=$scene.town; World=$scene.world; Inside=[bool]$part; Reading=$file; Rise=0 }
                }
            }
        )
    } elseif ($Plugin) {
        $folder = Join-Path $folder ([IO.Path]::GetFileNameWithoutExtension($Plugin))
        $sequence = Get-Content -LiteralPath (Join-Path $folder 'sequence.json') -Raw | ConvertFrom-Json
        $roles = @(
            foreach ($take in $sequence) {
                if (!$take.reference) { continue }
                if ($take.id -notmatch '^[0-9]+$') { throw 'Invalid interview number' }
                $file = Join-Path $folder "$($take.id).json"
                $location = if ($take.place) { $take.place } else { $take.world }
                [PSCustomObject]@{ Id=$take.id; Name=$take.speaker; Scene=$take.town; Town=$location; World=$take.world; Inside=[bool]$take.inside; Reading=$file; Rise=$take.rise }
            }
        )
    } else { throw 'Choose a campaign with recordings or use -Reading.' }
    if ($Interview -eq '*') { $roles | Format-Table Id,Name,Scene,World,Inside; return }
    $found = @($roles | Where-Object { $_.Id -eq $Interview -or $_.Name -eq $Interview -or $_.Scene -eq $Interview })
    if ($found.Count -ne 1) { throw 'Choose one take by ID. Use -Interview "*" to list the cast.' }
    $Place = $found[0].Town
    $World = $found[0].World
    $Reading = $found[0].Reading
    $Interior = $found[0].Inside
    $Rise = $found[0].Rise
}
if (!$Place) { $Place = $pick.Start }
Write-Host 'O  Observe    N  Resident    T  Hour    M  Destinations    F  Free flight    WASD  Move    Q/E  Height    End  Town    R  Replay'
$options = @{
    Samples=$Samples; Supersample=$Supersample; Span=$Span; Establish=$Establish; Heading=$Heading
    Overlay=$Overlay; Close=$Close; Clothing=$Clothing
    Film=$Film; Rate=$Rate; Seconds=$Seconds; Itinerary=$Itinerary; Rise=$Rise; Cast=$Cast; Schedule=$Schedule
    Master=(Join-Path $Steam $pick.Path); Place=$Place; World=$World; Stops=$Stops; Observe=$Observe; Check=$Check
    Plugin=$Plugin; OnlyPlugin=$OnlyPlugin; Content=$Content; Speaker=$Speaker; Reading=$Reading; Offset=$Offset
    Grid=$Grid; Scripts=$Scripts; MotionAudit=$MotionAudit; ProfileFrames=$ProfileFrames
    Interior=$Interior; Hardcore=$Hardcore; Expansions=$Expansions; Tabletop=$Tabletop; Survey=$Survey; Glide=$Glide; Track=$Track; Tour=$Tour; List=$List
}
if ($PSBoundParameters.ContainsKey('Hour')) { $options.Hour = $Hour }
if ($Detail) { $options.Detail = $Detail }
if ($PSBoundParameters.ContainsKey('Angle')) { $options.Angle = $Angle }
& "$PSScriptRoot\Fly.ps1" @options
