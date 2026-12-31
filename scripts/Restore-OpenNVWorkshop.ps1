[CmdletBinding()]
param([switch]$VoiceOnly)

# Standalone authoring tools live in the private workspace. The product,
# exports, game installations and user profiles are never write targets.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$revision = '1c323c72db75c81c6d303f8ed5fd50c46c7bf8ac'
$work = Join-Path $root 'local/OpenNV-workshop'

function Confirm-WorkshopDirectory([string]$Relative) {
    $dir = $root
    foreach ($part in ('local/OpenNV-workshop/' + $Relative).Split('/')) {
        if (!$part) { continue }
        if ($part -notmatch '^[a-zA-Z0-9][a-zA-Z0-9_.-]*$') { throw 'Invalid workshop subfolder.' }
        $dir = Join-Path $dir $part
        $item = [IO.Directory]::CreateDirectory($dir)
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing a linked workshop directory at $dir." }
    }
    return $dir
}

function Read-WorkshopBlob([string]$Object) {
    if ($Object -notmatch '^[0-9a-f]{40}$') { throw 'Invalid source object.' }
    $start = [Diagnostics.ProcessStartInfo]::new('git', "cat-file blob $Object")
    $start.WorkingDirectory = $root
    $start.UseShellExecute = $false
    $start.RedirectStandardOutput = $true
    $start.CreateNoWindow = $true
    $proc = [Diagnostics.Process]::Start($start)
    $buffer = [IO.MemoryStream]::new()
    try {
        $proc.StandardOutput.BaseStream.CopyTo($buffer)
        $proc.WaitForExit()
        if ($proc.ExitCode -ne 0 -or !$buffer.Length) { throw "Missing workshop source $Object." }
        return ,$buffer.ToArray()
    } finally {
        $buffer.Dispose()
        $proc.Dispose()
    }
}

$tree = @(& git -C $root ls-tree -r $revision -- art tools/OpenNV.VoiceStudio)
if ($LASTEXITCODE) { throw 'The workshop requires a checkout with the original authoring history.' }
$count = 0
foreach ($entry in $tree) {
    if ($entry -cnotmatch '^100644 blob ([0-9a-f]{40})\t((?:art/(?:classic/[a-z]+|interface|player)/[a-z_]+|tools/OpenNV\.VoiceStudio/(?:design|live))\.py)$') { continue }
    $object = $Matches[1]
    $relative = $Matches[2]
    if ($VoiceOnly -and $relative -ne 'tools/OpenNV.VoiceStudio/live.py') { continue }
    $parent = Confirm-WorkshopDirectory $relative.Substring(0, $relative.LastIndexOf('/'))
    $dest = Join-Path $parent ([IO.Path]::GetFileName($relative))
    if (Test-Path -LiteralPath $dest) {
        if ((Get-Item -Force -LiteralPath $dest).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked workshop file.' }
        if ((& git -C $root hash-object --no-filters -- $dest) -ne $object) { throw "Keeping edited workshop source at $dest. Resolve the difference before restoring." }
    } else {
        $bytes = Read-WorkshopBlob $object
        $file = [IO.File]::Open($dest, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
        try { $file.Write($bytes, 0, $bytes.Length) } finally { $file.Dispose() }
        if ((& git -C $root hash-object --no-filters -- $dest) -ne $object) { throw "Workshop source verification failed for $dest." }
    }
    $count++
}
$expected = if ($VoiceOnly) { 1 } else { 19 }
if ($count -ne $expected) { throw "Expected $expected authoring sources. Found $count." }
if (!$VoiceOnly) {
    foreach ($folder in @('runtime/assets/interface','runtime/assets/classic/architecture',
        'runtime/assets/player','runtime/assets/classic/geology','runtime/assets/classic/arroyo','art/voices')) {
        $null = Confirm-WorkshopDirectory $folder
    }
    $cast = Join-Path $work 'art/voices/cast.json'
    if (!(Test-Path -LiteralPath $cast)) { [IO.File]::Copy((Join-Path $root 'art/voices/cast.json'), $cast, $false) }
}
Write-Output "Verified $count workshop sources at $work"
