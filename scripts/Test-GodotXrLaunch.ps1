[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Godot,
    [Parameter(Mandatory)][string]$SimulatorRuntimeManifest,
    [Parameter(Mandatory)][string]$DataRoot,
    [Parameter(Mandatory)][ValidateSet('fallout-1','fallout-2','fallout-3','fallout-new-vegas')][string]$Campaign,
    [ValidateSet('openxr','openxr-hex')][string]$Presentation = 'openxr',
    [string]$Mo2Profile,
    [string]$NewVegasRoot,
    [string]$Fallout3Root,
    [switch]$Gameplay,
    [string]$Checkpoint,
    [switch]$RoundTrip,
    [ValidatePattern('^[a-z][a-z0-9_-]{0,55}$')][string]$StereoMovie,
    [ValidateSet('vulkan','d3d12')][string]$Driver = 'd3d12'
)

$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $repository 'runtime'
$probe = Join-Path $repository 'contract-tests/XrLaunch.gd'
if ($RoundTrip -or $Checkpoint) { $Gameplay = $true }
if ($StereoMovie -and !$RoundTrip) { throw 'A stereo movie requires a bounded simulator round trip.' }
if ($Gameplay) {
    $probe = Join-Path $repository 'contract-tests/XrPlay.gd'
    if ($Campaign -in 'fallout-1','fallout-2') {
        if ($Checkpoint) { throw 'The classic gameplay check goes through character selection.' }
    } elseif (!$Checkpoint) { throw 'Choose a saved game to resume through Continue.' }
}
$executable = (Resolve-Path -LiteralPath $Godot).Path -replace '_console\.exe$', '.exe'
$manifest = (Resolve-Path -LiteralPath $SimulatorRuntimeManifest).Path
if ((Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json).runtime.name -notmatch 'simulator') {
    throw 'Provide an OpenXR simulator manifest. Physical headset acceptance is separate.'
}
$selection = @('--content-selection', 'vanilla')
if ($Mo2Profile) {
    if ($Campaign -notin 'fallout-new-vegas','fallout-3') { throw 'Portable profiles need a supported base game.' }
    $selection = @('--content-selection', 'installed', '--mo2-profile', (Resolve-Path -LiteralPath $Mo2Profile).Path)
}
if ($Campaign -in 'fallout-1','fallout-2') {
    if ($NewVegasRoot) { $selection += @('--appearance-data-root', (Resolve-Path -LiteralPath $NewVegasRoot).Path) }
    if ($Fallout3Root) { $selection += @('--world-fallout3-data-root', (Resolve-Path -LiteralPath $Fallout3Root).Path) }
}
$previous = $env:OPENNV_RUNTIME_ROOT, $env:XR_RUNTIME_JSON, $env:OPENXR_SIMULATOR_DATA_DIR,
    $env:OPENXR_SIMULATOR_HEADLESS, $env:OPENXR_SIMULATOR_LOG_PATH, $env:OPENNV_XR_TEST_TOUR, $env:OPENNV_XR_TEST_EXPORT
$scratch = [IO.Directory]::CreateDirectory((Join-Path ([IO.Path]::GetTempPath()) ('opennv-profile-' + [guid]::NewGuid().ToString('N'))))
try {
    $folder = $scratch.FullName
    $env:OPENNV_RUNTIME_ROOT = $runtime
    $env:XR_RUNTIME_JSON = $manifest
    $env:OPENXR_SIMULATOR_DATA_DIR = $folder
    $env:OPENXR_SIMULATOR_HEADLESS = '1'
    $env:OPENXR_SIMULATOR_LOG_PATH = "$folder/simulator.log"
    $env:OPENNV_XR_TEST_TOUR = if ($RoundTrip) { '1' } else { '0' }
    $env:OPENNV_XR_TEST_EXPORT = if ($StereoMovie) { '1' } else { '0' }
    if ($Checkpoint) {
        # Continue only sees a disposable copy of the requested slot.
        $inputFile = Get-Item -LiteralPath $Checkpoint -ErrorAction Stop
        if ($inputFile.PSIsContainer -or $inputFile.Name -notmatch '^[0-9a-f]{32}\.json$') {
            throw 'Expected a named OpenNV slot file under save.json.slots-v1.'
        }
        $slots = [IO.Directory]::CreateDirectory((Join-Path $folder 'save.json.slots-v1'))
        Copy-Item -LiteralPath $inputFile.FullName -Destination "$folder/save.json"
        Copy-Item -LiteralPath $inputFile.FullName -Destination $slots.FullName
        [IO.File]::WriteAllText("$($slots.FullName)/quicksave.slot", $inputFile.BaseName)
    }
    $log = "$folder/godot.log"
    $arguments = @('--windowed','--resolution','1280x720','--max-fps','60','--quit-after','16000',
        '--xr-mode','on','--rendering-method','forward_plus','--rendering-driver',$Driver,
        '--path',$runtime,'--script',$probe,'--log-file',$log,'--','--presentation',$Presentation,
        '--native-plugins','none','--profile-root',$folder,'--settings-path',"$folder/settings.json",
        '--save-path',"$folder/save.json",'--data-root',(Resolve-Path -LiteralPath $DataRoot).Path,
        '--campaign',$Campaign) + $selection
    $quoted = $arguments | ForEach-Object { '"' + $_ + '"' }
    $process = Start-Process -FilePath $executable -WindowStyle Hidden -PassThru -ArgumentList $quoted
    $timeout = if ($Gameplay) { 259000 } else { 135000 }
    if (!$process.WaitForExit($timeout)) {
        if (!$process.HasExited) { $process.Kill(); $process.WaitForExit() }
        throw "Timed out during OpenXR simulator launch of $Campaign."
    }
    $lines = Get-Content -LiteralPath $log
    if ($Gameplay) {
        $lines | Select-String 'Running on OpenXR|^OPENNV_XR_|^OPENNV_(CONTENT_SELECTION|HEX_ARRIVED)|SCRIPT ERROR|SHADER ERROR'
        $faults = @($lines | Where-Object { $_ -match '^ERROR:' })
        if ($faults.Count) {
            $faults | Group-Object { ($_.Split(' ', 3))[1] } | ForEach-Object {
                Write-Warning "Separate runtime diagnostics ($($_.Count)) $($_.Group[0])"
            }
        }
        if ($process.ExitCode -ne 0 -or !($lines -match 'Running on OpenXR runtime:.*simulator') -or
            !($lines -match '^OPENNV_XR_PLAY_VIEWS .* distinct=true .* physical=false') -or
            ($lines -match 'SCRIPT ERROR|SHADER ERROR|OPENNV_XR_PLAY_FAIL|OPENNV_UI_DIVERGENCE|^ERROR: (OpenXR|OPENNV_XR_)') -or
            ($Mo2Profile -and !($lines -match 'OPENNV_CONTENT_SELECTION mode=mo2 nativePlugins=none ')) -or
            ($RoundTrip -and !($lines -match 'OPENNV_XR_ACTIONS simulator=true switches=2 '))) {
            throw "OpenXR gameplay view check failed for $Campaign (exit $($process.ExitCode))."
        }
        if ($StereoMovie) {
            $frames = @(Import-Csv -LiteralPath "$folder/pairs.csv" -Header Stamp,Frame)
            if ($frames.Count -lt 15 -or $frames.Count -gt 180) { throw 'Invalid stereo recording length.' }
            $edit = [Collections.Generic.List[string]]::new()
            $edit.Add('ffconcat version 1.0')
            for ($i = 0; $i -lt $frames.Count; ++$i) {
                $file = $frames[$i].Frame
                if ($file -cne ('pair{0:d3}.jpg' -f $i)) { throw 'Missing or unexpected stereo frame.' }
                $edit.Add("file '$file'")
                $edit.Add('option framerate 1000')
                if ($i + 1 -lt $frames.Count) {
                    $us = [long]$frames[$i + 1].Stamp - [long]$frames[$i].Stamp
                    if ($us -le 0) { throw 'Nonmonotonic stereo timestamps.' }
                    $edit.Add("duration ${us}us")
                }
            }
            [IO.File]::WriteAllLines("$folder/frames.txt", $edit)
            $movie = "$folder/roundtrip.mp4"
            & ffmpeg.exe -hide_banner -v error -y -f concat -safe 0 -i "$folder/frames.txt" -an -vf 'fps=30,format=yuv420p' `
                -threads 4 -c:v libx264 -crf 16 -preset fast -movflags +faststart $movie
            if ($LASTEXITCODE) { throw 'Encoding the stereo sequence failed.' }
            $outDir = [IO.Directory]::CreateDirectory((Join-Path $repository 'tmp/film-work'))
            Copy-Item -LiteralPath $movie -Destination "$($outDir.FullName)/$StereoMovie.mp4" -Force
        }
        return
    }
    $lines | Select-String 'Running on OpenXR|_OPENXR_READY|_XR_LAUNCH|_CONTENT_SELECTION|ERROR:|Exception'
    if ($process.ExitCode -ne 0 -or !($lines -match 'Running on OpenXR runtime:.*simulator') -or
        !($lines -match 'OPENNV_XR_LAUNCH_PASS simulator=true physical=false') -or
        ($lines -match 'SCRIPT ERROR|^ERROR:|OPENNV_UI_DIVERGENCE') -or
        ($Mo2Profile -and !($lines -match 'OPENNV_CONTENT_SELECTION mode=mo2 nativePlugins=none '))) {
        throw "OpenXR simulator launch failed for $Campaign (exit $($process.ExitCode))."
    }
} finally {
    $env:OPENNV_RUNTIME_ROOT, $env:XR_RUNTIME_JSON, $env:OPENXR_SIMULATOR_DATA_DIR,
        $env:OPENXR_SIMULATOR_HEADLESS, $env:OPENXR_SIMULATOR_LOG_PATH, $env:OPENNV_XR_TEST_TOUR, $env:OPENNV_XR_TEST_EXPORT = $previous
    if ($scratch.Parent.FullName -eq [IO.Path]::GetTempPath().TrimEnd('\', '/') -and
        $scratch.Name.StartsWith('opennv-profile-')) {
        Remove-Item -LiteralPath $scratch.FullName -Recurse -Force
    }
}
