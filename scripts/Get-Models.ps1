<#
.SYNOPSIS
Fetches the project's own 3D models from their GitHub release and checks every file.

.DESCRIPTION
Git holds the code and art/models.json, the list of all models with size and SHA-256. The models themselves lie in the
release named there. A model that is already here and right is not fetched again.

.PARAMETER Sources
Fetches the Blender files as well. Only somebody who changes a model needs them.

.PARAMETER From
Takes the packs from this folder instead of the release.
#>
[CmdletBinding()]
param(
    [switch]$Sources,
    [string]$From
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.IO.Compression.FileSystem

$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$list = Get-Content -LiteralPath (Join-Path $repository 'art/models.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$scratch = Join-Path $repository 'tmp/models'

function Test-Model($Model) {
    $file = [IO.FileInfo](Join-Path $repository $Model.Path)
    return $file.Exists -and $file.Length -eq $Model.Size -and
        (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -eq $Model.Sha256
}

function Get-Pack($Pack) {
    if ($From) { return Join-Path $From $Pack.Name }
    $target = Join-Path $scratch $Pack.Name
    New-Item -ItemType Directory -Force $scratch | Out-Null
    & curl.exe --fail --location --retry 5 --retry-all-errors --silent --show-error --output $target "$($list.Release)/$($Pack.Name)"
    if ($LASTEXITCODE -ne 0) { throw "Cannot fetch $($Pack.Name) from $($list.Release)." }
    return $target
}

try {
    foreach ($pack in $list.Packs) {
        if ($pack.Sources -and -not $Sources) { continue }
        $wanted = @{}
        foreach ($model in $pack.Models) { if (-not (Test-Model $model)) { $wanted[$model.Path] = $model } }
        if ($wanted.Count -eq 0) { continue }

        $archive = Get-Pack $pack
        if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $pack.Sha256) { throw "$($pack.Name) is not the pack that art/models.json names." }
        $zip = [IO.Compression.ZipFile]::OpenRead($archive)
        try {
            foreach ($path in $wanted.Keys) {
                $target = Join-Path $repository $path
                New-Item -ItemType Directory -Force (Split-Path $target) | Out-Null
                [IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry($path), $target, $true)
                if (-not (Test-Model $wanted[$path])) { throw "$path came out of $($pack.Name) damaged." }
            }
        }
        finally { $zip.Dispose() }
        Write-Host "$($pack.Name): $($wanted.Count) models"
    }
}
finally {
    if (Test-Path -LiteralPath $scratch) { Remove-Item -LiteralPath $scratch -Recurse -Force }
}

$known = @{}
foreach ($pack in $list.Packs) { foreach ($model in $pack.Models) { $known[$model.Path] = $true } }
$stray = @(Get-ChildItem -LiteralPath (Join-Path $repository 'runtime/assets') -Recurse -Filter '*.glb' -File |
    ForEach-Object { $_.FullName.Substring($repository.Length).TrimStart('\', '/').Replace('\', '/') } | Where-Object { -not $known.ContainsKey($_) })
if ($stray.Count -ne 0) { throw "These models are in no pack; run scripts/Publish-Models.ps1: $($stray -join ', ')" }
Write-Host 'OPENNV_MODELS_READY'
