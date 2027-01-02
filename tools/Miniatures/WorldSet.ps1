# A local flight can select a specific build by content, independently of the age of its folder.
function Get-OpenNVFlightBuild {
    param(
        [Parameter(Mandatory)][string]$File,
        [Parameter(Mandatory)][string]$Game
    )
    $manifest = Get-Item -LiteralPath $File -ErrorAction Stop
    $document = Get-Content -LiteralPath $manifest.FullName -Encoding UTF8 -Raw | ConvertFrom-Json
    if ($document.schema -ne 'opennv-flight-set/v1') { throw "Unknown flight set in $File" }
    $rows = @($document.builds | Where-Object { $_.game -eq $Game })
    if ($rows.Count -ne 1) { throw "Expected one local build for $Game in $File" }
    $choice = $rows[0]
    $resolve = {
        param([string]$Name)
        if ([string]::IsNullOrWhiteSpace($Name)) { throw "Empty file name in $File" }
        if (![IO.Path]::IsPathRooted($Name)) { $Name = Join-Path $manifest.DirectoryName $Name }
        return (Get-Item -LiteralPath $Name -ErrorAction Stop)
    }
    $known = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($stamp in @($choice.plugin) + @($choice.inputs)) {
        if (!$stamp -or $stamp.sha256 -notmatch '^[0-9a-f]{64}$') { throw "Missing SHA-256 for $Game in $File" }
        $item = & $resolve $stamp.file
        if (!$known.Add($item.FullName)) { throw "Duplicate file $($item.FullName) in $File" }
        if ($item.PSIsContainer -or (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash -ne $stamp.sha256) {
            throw "The selected $Game build changed at $($item.FullName). Verify and refresh the flight set."
        }
    }
    $selected = & $resolve $choice.plugin.file
    if ($selected.Extension -notin '.esp', '.esm') { throw "Expected a plugin for $Game" }
    if ($choice.PSObject.Properties['completeFolder'] -and $choice.completeFolder -eq $true) {
        # A loose override added after stamping can change a flight even if
        # every recorded input, including the BSA, is byte-identical.
        foreach ($fileInPackage in Get-ChildItem -LiteralPath $selected.DirectoryName -Recurse -File -Force -ErrorAction Stop) {
            if (!$known.Contains($fileInPackage.FullName)) {
                throw "Unrecorded input $($fileInPackage.FullName) for $Game"
            }
        }
    }
    $layers = @(foreach ($name in $choice.content) {
        $layer = & $resolve $name
        if (!$layer.PSIsContainer) { throw "Expected a content directory at $name" }
        $layer.FullName
    })
    $startingPlace = if ($choice.PSObject.Properties['start']) { $choice.start }
    $worldspace = if ($choice.PSObject.Properties['world']) { $choice.world }
    [pscustomobject]@{ Plugin = $selected.FullName; Content = $layers; Start = $startingPlace; World = $worldspace }
}
