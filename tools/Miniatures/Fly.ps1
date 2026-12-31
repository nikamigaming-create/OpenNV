[CmdletBinding()]
param(
    [string]$Place = 'Balmora',
    [string]$Master = 'D:\SteamLibrary\steamapps\common\Morrowind\Data Files\Morrowind.esm',
    [string]$World,
    [string]$Godot = 'D:\code\gd\Godot_v4.8-dev7_mono_win64\Godot_v4.8-dev7_mono_win64_console.exe',
    [string[]]$Stops = @(),
    [string]$Plugin,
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
$source = (Resolve-Path -LiteralPath $Master).Path
$setHour = $PSBoundParameters.ContainsKey('Hour')
if ($setHour -and [IO.Path]::GetFileName($source) -notin 'Oblivion.esm','Fallout3.esm','FalloutNV.esm') {
    throw 'The start hour applies to Oblivion, Fallout 3 and New Vegas worlds.'
}
if ($Plugin) { $Plugin = (Resolve-Path -LiteralPath $Plugin).Path }
if ($OnlyPlugin -and !$Plugin) { throw '-OnlyPlugin requires -Plugin' }
$Content = @($Content | ForEach-Object { (Resolve-Path -LiteralPath $_).Path })
$Overlay = @($Overlay | ForEach-Object { (Resolve-Path -LiteralPath $_).Path })
$setAngle = $PSBoundParameters.ContainsKey('Angle')
$culture = [Globalization.CultureInfo]::InvariantCulture
if ($Establish -gt 0 -and $Establish -lt 0.25) { throw 'An opening span must be at least one quarter of a cell.' }
if (!$Film -and ($Supersample -ne 1 -or $Samples -ne 1)) { throw 'Sampling options require -Film.' }
if ($Rate * $Samples -gt 120) { throw 'Select at most 120 samples per second. For 60 fps use -Samples 1 or 2.' }
$route = $null
$card = $null
$voiceFolder = ''
if ($Cast -and !$Plugin) { throw '-Cast requires a selected plugin.' }
if ($Scripts -or $Grid -or $ProfileFrames -or $MotionAudit) {
    $modes = @($Scripts, $Grid, $ProfileFrames, $MotionAudit) | Where-Object { $_ }
    if (@($modes).Count -ne 1 -or ($ProfileFrames -and $Place -eq '*') -or $Film -or $List -or $Schedule -or $Check -or $Cast -or $Reading -or $Interior) {
        throw 'Choose one of -Scripts, -Grid, -MotionAudit or -ProfileFrames, separately from another audit or film.'
    }
    if ($MotionAudit -and ((Split-Path -Leaf $Master) -notin 'Skyrim.esm','Fallout4.esm' -or $Plugin)) {
        throw 'The motion audit requires the Skyrim SE or Fallout 4 base master.'
    }
    if ($ProfileFrames -eq 1) { throw 'Measure at least two frames.' }
    if ($ProfileFrames) { $Observe = $true }
}
if ($Film -and ($List -or $Check -or $Cast -or $Schedule -or $Place -eq '*')) { throw 'A film requires a viewing destination.' }
if ($Film) {
    $Film = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Film)
    Get-Command ffmpeg, ffprobe -ErrorAction Stop | Out-Null
}
if ($Itinerary) {
    if ($Stops -or $Tour -or $Reading) { throw 'A route already specifies its stops.' }
    $route = Get-Content -LiteralPath $Itinerary -Raw -Encoding UTF8 | ConvertFrom-Json
    if (!$route.stops -or !$route.stops[0].place) { throw 'A route must have at least one place.' }
    $Place = $route.stops[0].place
    $Stops = @($route.stops | Select-Object -Skip 1 | ForEach-Object { $_.place })
    if ($route.world) { $World = $route.world }
    if ($route.tabletop) { $Tabletop = $true }
    if ($route.expansions) { $Expansions = $true }
    $Survey = $true
}
if ($Reading) {
    $Reading = (Resolve-Path -LiteralPath $Reading).Path
    $voiceFolder = Split-Path -Parent $Reading
    $card = Get-Content -Raw -LiteralPath $Reading -Encoding UTF8 | ConvertFrom-Json
    if (!$Speaker) { $Speaker = $card.Reference }
    if ($Film -and $Offset -and $Offset -ne $card.Offset) { throw 'Interview offset differs from the soundtrack.' }
}
if (($Interior -or $Close) -and !$Speaker) { throw 'A close or interior interview requires a placed speaker' }
if ($setAngle -and !($Close -or $Interior -or ($card -and $card.PSObject.Properties['Close'] -and $card.Close))) { throw 'Use -Angle with a close or interior interview.' }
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
        if ($Check -or $List -or $Cast -or $Schedule -or $Grid -or $Scripts -or $MotionAudit -or $Place -eq '*') { $options += '--headless' }
        if ($ProfileFrames) { $options += @('--fixed-fps', '24', '--disable-vsync', '--audio-driver', 'Dummy', '--position', '4000,4000') }
        if ($Schedule -or ($Check -and $Reading)) { $options += @('--fixed-fps','60') }
        $options += @('--', $source, $Place)
        if ($World) { $options += $World }
        foreach ($stop in $Stops) { $options += "--stop=$stop" }
        if ($Plugin) { $options += "--plugin=$Plugin" }
        foreach ($layer in $Content) { $options += "--content=$layer" }
        if ($Speaker) { $options += "--speaker=$Speaker" }
        if ($Reading) { $options += "--reading=$Reading" }
        if ($Offset) { $options += "--offset=$($Offset.ToString($culture))" }
        foreach ($layer in $Overlay) { $options += "--overlay=$layer" }
        if ($Close) { $options += '--close' }
        if ($Clothing) { $options += '--clothing' }
        if ($setAngle) { $options += "--angle=$($Angle.ToString($culture))" }
        if ($Heading) { $options += "--heading=$($Heading.ToString($culture))" }
        if ($Establish) { $options += "--establish=$($Establish.ToString($culture))" }
        if ($Detail) { $options += "--detail=$Detail" }
        if ($Span -ne 1) { $options += "--span=$($Span.ToString($culture))" }
        if ($Supersample -ne 1) { $options += "--supersample=$($Supersample.ToString($culture))" }
        if ($OnlyPlugin) { $options += '--only-plugin' }
        if ($Hardcore) { $options += '--hardcore' }
        if ($Interior) { $options += '--interior' }
        if ($Expansions) { $options += '--expansions' }
        if ($Tabletop) { $options += '--tabletop' }
        if ($Survey -or $Glide) { $options += '--survey' }
        if ($Track) {
            if (!$Speaker -or $Reading -or $Survey -or $Close -or $Glide -or $Interior -or $Tabletop -or $Stops -or $Rise) {
                throw 'Tracking needs one exterior speaker without a reading or other camera mode.'
            }
            $options += '--track'
        }
        if ($Glide) { $options += '--glide' }
        if ($Tour) { $options += '--tour' }
        if ($List) { $options += '--list' }
        if ($Scripts) { $options += '--scripts' }
        if ($MotionAudit) { $options += '--motion-audit' }
        if ($Grid) { $options += '--grid' }
        if ($ProfileFrames) { $options += @("--profile=$ProfileFrames", '--24fps') }
        if ($Observe -or $Speaker) { $options += '--observe' }
        if ($Check -and $Reading) { $options += '--check-sight' }
        if ($Cast) { $options += '--cast' }
        if ($Schedule) { $options += '--schedule' }
        if ($setHour) { $options += "--hour=$Hour" }
        if ($Rise) { $options += "--rise=$($Rise.ToString([Globalization.CultureInfo]::InvariantCulture))" }
        if ($Film) {
            . "$PSScriptRoot/Export.ps1"
            Export-OpenNVFlight $Godot $options $Film $Rate $Seconds $card $voiceFolder $route $Samples
            return
        }
        & $Godot @options
        if ($LASTEXITCODE) { throw 'Cannot load this master or destination. Use -Place "*" to list places.' }
    }
} finally {
    Pop-Location
}
