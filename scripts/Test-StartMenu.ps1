[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Godot,
    [Parameter(Mandatory)][string]$DataRoot,
    [Parameter(Mandatory)][ValidateSet('fallout-new-vegas','fallout-3')][string]$Campaign,
    [Parameter(Mandatory)][ValidateRange(0,14)][int]$ExpectedAddons,
    [string]$Mo2Profile
)
$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $repository 'runtime'
$probe = Join-Path $repository 'contract-tests/StartMenu.gd'
$previousRoot = $env:OPENNV_RUNTIME_ROOT
$previousCount = $env:OPENNV_EXPECT_ADDONS
$scratch = [IO.Directory]::CreateDirectory((Join-Path ([IO.Path]::GetTempPath()) ('opennv-profile-' + [guid]::NewGuid().ToString('N'))))
try {
    $env:OPENNV_RUNTIME_ROOT = $runtime
    $env:OPENNV_EXPECT_ADDONS = [string]$ExpectedAddons
    $folder = $scratch.FullName
    $selection = @('--content-selection','vanilla')
    if ($Mo2Profile) {
        $selection = @('--content-selection','installed','--mo2-profile',(Resolve-Path -LiteralPath $Mo2Profile).Path)
    }
    $ErrorActionPreference = 'Continue' # Windows PowerShell turns native stderr into errors
    $output = & $Godot --headless --resolution 1280x720 --script $probe --xr-mode off --path $runtime `
        --log-file "$folder/godot.log" -- --headless-live --live-harness "$folder/harness" `
        --data-root $DataRoot --campaign $Campaign --save-path "$folder/save.json" `
        --settings-path "$folder/settings.json" --profile-root $folder --presentation first-person `
        --native-plugins none @selection 2>&1
    $status = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    $output | Select-String 'OPENNV_|ERROR|Exception'
    if ($status -ne 0 -or !($output -match "^OPENNV_START_MENU_PASS addons=$ExpectedAddons campaign=false") -or
        ($output -match 'SCRIPT ERROR|^ERROR:|OPENNV_NATIVE_MENU_LOAD|OPENNV_UI_DIVERGENCE')) {
        throw "Headless start-menu verification failed (Godot $status)."
    }
} finally {
    $env:OPENNV_RUNTIME_ROOT = $previousRoot
    $env:OPENNV_EXPECT_ADDONS = $previousCount
    if ($scratch.Parent.FullName -eq [IO.Path]::GetTempPath().TrimEnd('\', '/') -and
        $scratch.Name.StartsWith('opennv-profile-')) {
        Remove-Item -LiteralPath $scratch.FullName -Recurse -Force
    }
}
