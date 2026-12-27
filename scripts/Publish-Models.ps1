<#
.SYNOPSIS
Packs all of the project's own models for a GitHub release and writes art/models.json.

.DESCRIPTION
Only for models made by this project. Nothing that comes out of a game may lie in runtime/assets or art.
Without -Upload the packs stay in -Destination, where Get-Models.ps1 -From can try them.

.PARAMETER Tag
The release to be, for example models-2026-12-27. A published release is never changed: new models get a new one.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^models-\d{4}-\d{2}-\d{2}(\.\d+)?$')]
    [string]$Tag,
    [Parameter(Mandatory = $true)]
    [string]$Destination,
    [string]$Project = 'nikamigaming-create/OpenNV',
    [switch]$Upload
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$largest = 2GB - 1MB
New-Item -ItemType Directory -Force $Destination | Out-Null

function Get-RelativePath($File) { $File.FullName.Substring($repository.Length).TrimStart('\', '/').Replace('\', '/') }

# The first pattern that fits decides the pack.
$rules = @(
    @{ Name = 'models-heads.zip'; Pattern = '^runtime/assets/classic/heads/'; Sources = $false }
    @{ Name = 'models-people.zip'; Pattern = '^runtime/assets/(classic/(people|creatures|fauna)|player)/'; Sources = $false }
    @{ Name = 'models-tactics.zip'; Pattern = '^runtime/assets/tactics/'; Sources = $false }
    @{ Name = 'models-places.zip'; Pattern = '^runtime/assets/'; Sources = $false }
    @{ Name = 'blender-files.zip'; Pattern = '^art/'; Sources = $true }
)
$files = @(Get-ChildItem -LiteralPath (Join-Path $repository 'runtime/assets') -Recurse -Filter '*.glb' -File) +
    @(Get-ChildItem -LiteralPath (Join-Path $repository 'art') -Recurse -Filter '*.blend' -File) | Sort-Object FullName

$packs = foreach ($rule in $rules) {
    $chosen = @($files | Where-Object { $path = Get-RelativePath $_; ($rules | Where-Object { $path -match $_.Pattern } | Select-Object -First 1).Name -eq $rule.Name })
    if ($chosen.Count -eq 0) { continue }
    $archive = Join-Path $Destination $rule.Name
    if (Test-Path -LiteralPath $archive) { Remove-Item -LiteralPath $archive }
    $zip = [IO.Compression.ZipFile]::Open($archive, 'Create')
    try {
        $models = foreach ($file in $chosen) {
            $path = Get-RelativePath $file
            [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $file.FullName, $path, 'Fastest') | Out-Null
            [ordered]@{ Path = $path; Size = $file.Length; Sha256 = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant() }
        }
    }
    finally { $zip.Dispose() }
    $size = (Get-Item -LiteralPath $archive).Length
    if ($size -gt $largest) { throw "$($rule.Name) has $size bytes. GitHub takes no more than 2 GB for one file; divide the pack." }
    Write-Host "$($rule.Name): $($chosen.Count) models, $([math]::Round($size / 1MB)) MB"
    [ordered]@{ Name = $rule.Name; Sources = $rule.Sources; Size = $size; Sha256 = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant(); Models = @($models) }
}

$list = [ordered]@{ Schema = 'opennv-models/v1'; Release = "https://github.com/$Project/releases/download/$Tag"; Packs = @($packs) }
$text = ($list | ConvertTo-Json -Depth 6).Replace("`r`n", "`n") + "`n"
[IO.File]::WriteAllText((Join-Path $repository 'art/models.json'), $text, [Text.UTF8Encoding]::new($false))

if ($Upload) {
    $notes = 'The 3D models of OpenNV, made by this project. The code fetches them with scripts/Get-Models.ps1. blender-files.zip holds the files they were made in.'
    & gh release create $Tag --repo $Project --title "Models $($Tag.Substring(7))" --notes $notes --prerelease --latest=false @($packs | ForEach-Object { Join-Path $Destination $_.Name })
    if ($LASTEXITCODE -ne 0) { throw 'The release could not be made.' }
}
