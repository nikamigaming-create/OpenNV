[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Godot,
    [Parameter(Mandatory)][ValidateSet('fallout-1', 'fallout-2')][string]$Campaign,
    [Parameter(Mandatory)][string]$Install,
    [Parameter(Mandatory)][string]$NewVegasRoot,
    [Parameter(Mandatory)][string]$Fallout3Root,
    [ValidateRange(0, 10000)][int]$First = 0,
    [ValidateRange(1, 10000)][int]$Count = 10000,
    [ValidateRange(1, 32)][int]$BatchSize = 8
)

# Emit one object per stored elevation. Callers can retain a local working
# report for triage. Do not commit owned-data reports or use them at runtime.
$ErrorActionPreference = 'Stop'
$runtime = Join-Path (Split-Path -Parent $PSScriptRoot) 'runtime'
$previous = $env:OPENNV_RUNTIME_ROOT, $env:OPENNV_TEST_FO3_ROOT
$scratch = [IO.Directory]::CreateDirectory((Join-Path ([IO.Path]::GetTempPath()) ('opennv-survey-' + [guid]::NewGuid().ToString('N'))))
try {
    $env:OPENNV_RUNTIME_ROOT = $runtime
    $env:OPENNV_TEST_FO3_ROOT = (Resolve-Path -LiteralPath $Fallout3Root).Path
    $root = (Resolve-Path -LiteralPath $Install).Path
    $donor = (Resolve-Path -LiteralPath $NewVegasRoot).Path
    $log = Join-Path $scratch.FullName 'godot.log'
    $at = $First
    $end = $First + $Count
    $incomplete = 0
    while ($at -lt $end) {
        $size = [Math]::Min($BatchSize, $end - $at)
        $ErrorActionPreference = 'Continue' # Windows PowerShell turns native stderr into errors
        $output = & $Godot --headless --xr-mode off --path $runtime --log-file $log @(
            'res://tools/ClassicSceneryFitAudit/ClassicSceneryFitAudit.tscn', '--',
            '--survey', $Campaign, $root, $donor, $at, $size
        ) 2>&1
        $result = $LASTEXITCODE
        $ErrorActionPreference = 'Stop'
        $range = $output -match '^OPENNV_SURVEY_RANGE '
        $complete = $output -match '^OPENNV_SURVEY_COMPLETE '
        if ($result -notin 0, 2 -or $range.Count -ne 1 -or $complete.Count -ne 1 -or
            $range[0] -notmatch "^OPENNV_SURVEY_RANGE start=$at end=(\d+) maps=(\d+)$") {
            $output | Select-Object -Last 12 | ForEach-Object { Write-Warning "$_" }
            throw "Incomplete Godot survey for $Campaign at index $at (status $result)."
        }
        $next = [int]$Matches[1]
        $end = [Math]::Min($end, [int]$Matches[2])
        $rows = @($output | ForEach-Object {
            if ($_ -match '^OPENNV_SURVEY_FLOOR (.+)$') { $Matches[1] | ConvertFrom-Json }
        })
        $indices = @($rows.index | Sort-Object -Unique)
        if ($next -le $at -or $next -gt $end -or $indices.Count -ne $next - $at -or
            $indices[0] -ne $at -or $indices[-1] -ne $next - 1 -or
            $complete[0] -notmatch "^OPENNV_SURVEY_COMPLETE maps=$($next - $at) incomplete=(\d+)$") {
            throw "Missing results in $Campaign map range $at..$next."
        }
        $failed = [int]$Matches[1]
        if ($failed -ne @($rows | Where-Object { $_.failure -or $_.errors -or $_.missing }).Count -or
            (($failed -gt 0) -ne ($result -eq 2))) { throw "Inconsistent failure count at index $at." }
        foreach ($row in $rows) { Write-Output $row }
        if ($output -match '^ERROR:|SCRIPT ERROR:') {
            $output -match '^ERROR:|SCRIPT ERROR:' | Select-Object -First 3 | ForEach-Object { Write-Warning "$_" }
            throw "Engine errors at map index $at."
        }
        $incomplete += $failed
        $at = $next
    }
    if ($incomplete -gt 0) { throw "$Campaign has $incomplete incomplete survey rows in the requested range." }
} finally {
    $env:OPENNV_RUNTIME_ROOT, $env:OPENNV_TEST_FO3_ROOT = $previous
    if ($scratch.Parent.FullName -eq [IO.Path]::GetTempPath().TrimEnd('\', '/') -and
        $scratch.Name.StartsWith('opennv-survey-')) {
        Remove-Item -LiteralPath $scratch.FullName -Recurse -Force
    }
}
