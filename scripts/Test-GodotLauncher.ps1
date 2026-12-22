[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Godot,
    [Parameter(Mandatory)][string]$DataRoot,
    [Parameter(Mandatory)][ValidateSet('newvegas','fallout3','fallout1','fallout2')][string]$Game,
    [Parameter(Mandatory)][ValidateSet('first-person','hex-tactical')][string]$Presentation,
    [string]$Mo2Profile
)
$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $repository 'runtime'
$probe = Join-Path $repository 'contract-tests/Launcher.gd'
$previous = $env:OPENNV_RUNTIME_ROOT, $env:OPENNV_PICKER_GAME, $env:OPENNV_PICKER_MODE
$scratch = [IO.Directory]::CreateDirectory((Join-Path ([IO.Path]::GetTempPath()) ('opennv-profile-' + [guid]::NewGuid().ToString('N'))))
try {
    $env:OPENNV_RUNTIME_ROOT = $runtime
    $env:OPENNV_PICKER_GAME = $Game
    $env:OPENNV_PICKER_MODE = $Presentation
    $folder = $scratch.FullName
    $profile = @{
        campaignId = $Game
        installRoot = (Resolve-Path -LiteralPath $DataRoot).Path
        savePath = Join-Path $folder 'save.json'
    }
    if ($Mo2Profile) {
        $profile.mo2Profile = (Resolve-Path -LiteralPath $Mo2Profile).Path
    }
    $directory = [IO.Directory]::CreateDirectory((Join-Path $folder 'launcher'))
    $document = @{ schema = 'opennv-godot-launcher-profiles/v1'; profiles = @{ $Game = $profile } }
    $document | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $directory.FullName 'profiles-v1.json') -Encoding utf8NoBOM
    $ErrorActionPreference = 'Continue' # Windows PowerShell turns native stderr into errors
    $output = & $Godot --headless --resolution 1280x720 --script $probe --xr-mode off --path $runtime `
        --log-file "$folder/godot.log" -- --launcher --headless-live --live-harness "$folder/harness" `
        --settings-path "$folder/settings.json" --profile-root $folder --native-plugins none 2>&1
    $status = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    $output | Select-String 'OPENNV_PICKER|OPENNV_CONTENT_SELECTION|IN_PROCESS_ROUTE|NATIVE_INSTALL_READY|ERROR|Exception'
    $expected = if ($Game -in 'fallout1','fallout2') { 'OPENNV_FO[12]_NATIVE_INSTALL_READY' } else { 'OPENNV_PICKER_TITLE_READY' }
    if ($status -ne 0 -or !($output -match $expected) -or
        !($output -match "OPENNV_GODOT_IN_PROCESS_ROUTE_READY campaign=$Game presentation=$Presentation ") -or
        ($Mo2Profile -and !($output -match 'OPENNV_CONTENT_SELECTION mode=mo2 nativePlugins=none ')) -or
        ($output -match 'SCRIPT ERROR|^ERROR:|OPENNV_UI_DIVERGENCE')) {
        throw "Launcher did not reach $Game through $Presentation (Godot $status)."
    }
} finally {
    $env:OPENNV_RUNTIME_ROOT, $env:OPENNV_PICKER_GAME, $env:OPENNV_PICKER_MODE = $previous
    if ($scratch.Parent.FullName -eq [IO.Path]::GetTempPath().TrimEnd('\', '/') -and
        $scratch.Name.StartsWith('opennv-profile-')) {
        Remove-Item -LiteralPath $scratch.FullName -Recurse -Force
    }
}
