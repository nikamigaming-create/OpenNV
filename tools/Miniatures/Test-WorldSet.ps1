$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
. "$PSScriptRoot/WorldSet.ps1"
$room = Join-Path ([IO.Path]::GetTempPath()) ('OpenNV-flight-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $room | Out-Null
$plugin = Join-Path $room 'example.esp'
$source = Join-Path $room 'sample.txt'
$file = Join-Path $room 'flight.json'
try {
    [IO.File]::WriteAllText($plugin, 'part1')
    [IO.File]::WriteAllText($source, 'file1')
    $row = @{
        game = 'Example'
        plugin = @{ file = 'example.esp'; sha256 = (Get-FileHash -LiteralPath $plugin).Hash }
        inputs = @(@{ file = 'sample.txt'; sha256 = (Get-FileHash -LiteralPath $source).Hash })
        start = 'Pier'
        content = @('.')
    }
    $set = @{ schema = 'opennv-flight-set/v1'; builds = @($row) }
    $set | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $file -Encoding UTF8
    $selected = Get-OpenNVFlightBuild -File $file -Game 'Example'
    if ($selected.Plugin -ne $plugin -or $selected.Start -ne 'Pier' -or $selected.World -or $selected.Content.Count -ne 1) {
        throw 'Did not resolve a verified relative-path selection'
    }
    foreach ($test in @('Source','Plugin','Duplicate','Absent','UnexpectedLooseFile')) {
        $set.builds = @($row)
        [IO.File]::WriteAllText($source, 'file1')
        [IO.File]::WriteAllText($plugin, 'part1')
        switch ($test) {
            'Source' { [IO.File]::WriteAllText($source, 'file2') }
            'Plugin' { [IO.File]::WriteAllText($plugin, 'part2') }
            'Duplicate' { $set.builds = @($row, $row) }
            'Absent' { $set.builds = @() }
            # The manifest itself is an unlisted extra file here.
            'UnexpectedLooseFile' { $row.completeFolder = $true }
        }
        $set | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $file -Encoding UTF8
        $rejected = $false
        try { $null = Get-OpenNVFlightBuild -File $file -Game 'Example' }
        catch { $rejected = $true }
        if (!$rejected) { throw "Flight set validation accepted $test" }
    }
    Write-Host 'Flight selection verified'
} finally {
    foreach ($path in @($source, $plugin, $file)) {
        if (Test-Path -LiteralPath $path -PathType Leaf) { Remove-Item -LiteralPath $path -Force }
    }
    [IO.Directory]::Delete($room)
}
