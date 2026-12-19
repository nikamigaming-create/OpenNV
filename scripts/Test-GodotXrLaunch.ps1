[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Godot,
    [Parameter(Mandatory)][string]$SimulatorRuntimeManifest,
    [Parameter(Mandatory)][string]$DataRoot,
    [Parameter(Mandatory)][ValidateSet('fallout-1','fallout-2','fallout-3','fallout-new-vegas')][string]$Campaign,
    [string]$Mo2Profile,
    [string]$NewVegasRoot,
    [string]$Fallout3Root,
    [ValidateSet('vulkan','d3d12')][string]$Driver = 'd3d12'
)

$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $repository 'runtime'
$probe = Join-Path $repository 'contract-tests/XrLaunch.gd'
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
    $env:OPENXR_SIMULATOR_HEADLESS, $env:OPENXR_SIMULATOR_LOG_PATH
$scratch = [IO.Directory]::CreateTempSubdirectory('opennv-profile-')
try {
    $folder = $scratch.FullName
    $env:OPENNV_RUNTIME_ROOT = $runtime
    $env:XR_RUNTIME_JSON = $manifest
    $env:OPENXR_SIMULATOR_DATA_DIR = $folder
    $env:OPENXR_SIMULATOR_HEADLESS = '1'
    $env:OPENXR_SIMULATOR_LOG_PATH = "$folder/simulator.log"
    $log = "$folder/godot.log"
    $arguments = @('--windowed','--resolution','1280x720','--max-fps','60','--quit-after','7200',
        '--xr-mode','on','--rendering-method','forward_plus','--rendering-driver',$Driver,
        '--path',$runtime,'--script',$probe,'--log-file',$log,'--','--presentation','openxr',
        '--native-plugins','none','--profile-root',$folder,'--settings-path',"$folder/settings.json",
        '--save-path',"$folder/save.json",'--data-root',(Resolve-Path -LiteralPath $DataRoot).Path,
        '--campaign',$Campaign) + $selection
    $quoted = $arguments | ForEach-Object { '"' + $_ + '"' }
    $process = Start-Process -FilePath $executable -WindowStyle Hidden -PassThru -ArgumentList $quoted
    if (!$process.WaitForExit(135000)) {
        if (!$process.HasExited) { $process.Kill(); $process.WaitForExit() }
        throw "Timed out during OpenXR simulator launch of $Campaign."
    }
    $lines = Get-Content -LiteralPath $log
    $lines | Select-String 'Running on OpenXR|_OPENXR_READY|_XR_LAUNCH|_CONTENT_SELECTION|ERROR:|Exception'
    if ($process.ExitCode -ne 0 -or !($lines -match 'Running on OpenXR runtime:.*simulator') -or
        !($lines -match 'OPENNV_XR_LAUNCH_PASS simulator=true physical=false') -or
        ($lines -match 'SCRIPT ERROR|^ERROR:|OPENNV_UI_DIVERGENCE') -or
        ($Mo2Profile -and !($lines -match 'OPENNV_CONTENT_SELECTION mode=mo2 nativePlugins=none '))) {
        throw "OpenXR simulator launch failed for $Campaign (exit $($process.ExitCode))."
    }
} finally {
    $env:OPENNV_RUNTIME_ROOT, $env:XR_RUNTIME_JSON, $env:OPENXR_SIMULATOR_DATA_DIR,
        $env:OPENXR_SIMULATOR_HEADLESS, $env:OPENXR_SIMULATOR_LOG_PATH = $previous
    if ($scratch.Parent.FullName -eq [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath()) -and
        $scratch.Name.StartsWith('opennv-profile-')) {
        Remove-Item -LiteralPath $scratch.FullName -Recurse -Force
    }
}
