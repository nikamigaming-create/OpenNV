[CmdletBinding(DefaultParameterSetName='Enable')]
param(
    [Parameter(Mandatory, ParameterSetName='Enable')][string]$Studio,
    [Parameter(Mandatory, ParameterSetName='Disable')][switch]$Disable
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$folder = Join-Path $repo 'tmp/development-runtime/windows'
$profile = Join-Path $folder 'voice-studio.json'
if (!(Test-Path -LiteralPath (Join-Path $folder 'OpenNV.exe') -PathType Leaf)) {
    throw 'Build the Windows export first with Start-OpenNV.ps1 -Configuration Release -ValidateOnly.'
}
foreach ($path in @($folder,$profile)) {
    if ((Test-Path -LiteralPath $path) -and
        ((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Refusing to change a linked voice profile or export at $path"
    }
}
if ($Disable) {
    if (Test-Path -LiteralPath $profile -PathType Leaf) { Remove-Item -LiteralPath $profile }
    Write-Output 'Local synthesis disabled. Installed recordings stay enabled.'
    return
}
# This is an explicitly trusted local Python installation. Keep the choice
# private to this export and independent of game roots, saves and plugins.
$studioRoot = (Get-Item -LiteralPath $Studio).FullName
$cast = Join-Path $repo 'art/voices'
foreach ($part in @('python/Scripts/python.exe','Vox/verified.json')) {
    if (!(Test-Path -LiteralPath (Join-Path $studioRoot $part) -PathType Leaf)) {
        throw "Incomplete local studio, missing $part"
    }
}
$registry = Get-Content -LiteralPath (Join-Path $cast 'cast.json') -Raw | ConvertFrom-Json
if (!$registry.references -or $registry.schema -ne 1) { throw 'Invalid cast registry.' }
foreach ($voice in $registry.references) {
    if ($voice.id -cnotmatch '^[a-z]+$' -or
        !(Test-Path -LiteralPath (Join-Path $cast ($voice.id + '.wav')) -PathType Leaf)) {
        throw "Missing authored reference for $($voice.id)"
    }
}
$data = [ordered]@{ Studio=$studioRoot; Cast=$cast } | ConvertTo-Json
[IO.File]::WriteAllText($profile, $data, [Text.UTF8Encoding]::new($false))
Write-Output "Local synthesis enabled for $($registry.references.Count) original voices. Installed recordings take priority."
