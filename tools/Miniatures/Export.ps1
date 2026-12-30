# Recording is opt-in. The game owns the flight and the performance clock.
# This wrapper checks the final stream before installing a new local movie.
function Export-OpenNVFlight {
    param([string]$Executable, [object[]]$Options, [string]$Destination,
          [int]$Rate, [int]$Seconds, $ReadingCard, [string]$VoiceFolder, $Route, [ValidateRange(1,4)][int]$Samples = 1)
    if ($Rate * $Samples -gt 120) { throw 'Film sample rate exceeds 120 Hz.' }
    $cache = Join-Path $PSScriptRoot '.godot'
    $id = [guid]::NewGuid().ToString('N')
    $picture = Join-Path $cache "flight-$id.mp4"
    $subtitle = Join-Path $cache "flight-$id.srt"
    $part = Join-Path (Split-Path -Parent $Destination) "export-$id.partial.mp4"
    if ([IO.Path]::GetExtension($Destination) -ne '.mp4' -or (Test-Path -LiteralPath $Destination)) {
        throw 'Select a new local MP4 filename.'
    }
    $sound = $null
    if ($ReadingCard) {
        if ($ReadingCard.Sound -ne [IO.Path]::GetFileName($ReadingCard.Sound) -or !$ReadingCard.Sound) {
            throw 'Missing recording for this interview.'
        }
        $sound = Join-Path $VoiceFolder $ReadingCard.Sound
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $sound).Hash -ne $ReadingCard.SoundDigest) {
            throw 'The interview recording has changed.'
        }
        if ($Seconds -and $Seconds -ne $ReadingCard.Duration) { throw 'Record the full interview to keep its timing.' }
        $Seconds = [int]$ReadingCard.Duration
    }
    $flags = @('--position','4000,4000','--resolution','1920x1080','--fixed-fps',"$($Rate * $Samples)")
    if ($Seconds) {
        $flags += @('--quit-after',"$($Seconds * $Rate * $Samples + 30)")
        $Options += "--seconds=$Seconds"
    }
    $Options += @('--film','--observe',"--$($Rate)fps","--export=$id","--samples=$Samples")
    try {
        $accepted = $false
        $invalid = $false
        & $Executable @flags @Options 2>&1 | ForEach-Object {
            $line = "$_"
            if ($line -match '^Film valid=True ') { $accepted = $true }
            if ($line -match '^(SHADER ERROR:|ERROR: System\.|ERROR: Unsupported image format)') { $invalid = $true }
            Write-Host $line
        }
        if ($LASTEXITCODE -or !$accepted -or $invalid) { throw 'Flight or interview recording was incomplete.' }
        $mux = @('-v','error','-n','-i',$picture)
        $streams = @('-map','0:v:0','-c:v','copy')
        if ($sound) {
            $mux += @('-i',$sound)
            $streams += @('-map','1:a:0','-c:a','aac','-b:a','224k','-ar','48000')
        } elseif ($Route) {
            $captions = @()
            $start = if ($Route.tabletop) { 4 } else { 0 }
            foreach ($stop in $Route.stops) {
                $from = [TimeSpan]::FromSeconds($start + 6)
                $to = [TimeSpan]::FromSeconds($start + 12)
                $captions += @("$($captions.Count / 5 + 1)",
                    "$($from.ToString('hh\:mm\:ss\,fff')) --> $($to.ToString('hh\:mm\:ss\,fff'))",
                    $stop.place, $stop.note, '')
                $start += 13
            }
            [IO.File]::WriteAllLines($subtitle, [string[]]$captions, [Text.UTF8Encoding]::new($false))
            $mux += @('-i',$subtitle)
            $streams += @('-map','1:s:0','-c:s','mov_text','-metadata:s:s:0','language=eng')
        }
        if ($Seconds) { $streams += @('-t',"$Seconds") }
        & ffmpeg @mux @streams -movflags +faststart $part
        if ($LASTEXITCODE) { throw 'Flight export failed.' }
        $info = & ffprobe -v error -show_streams -of json $part | ConvertFrom-Json
        $video = @($info.streams | Where-Object { $_.codec_type -eq 'video' })
        if ($LASTEXITCODE -or $video.Count -ne 1 -or $video[0].r_frame_rate -ne "$Rate/1" -or
            $video[0].width -ne 1920 -or $video[0].height -ne 1080 -or
            ($Seconds -and [long]$video[0].nb_frames -ne $Rate * $Seconds) -or
            ($sound -and 'audio' -notin $info.streams.codec_type)) { throw 'Rendered stream validation failed.' }
        & ffmpeg -v error -xerror -i $part -map 0:v -map '0:a?' -f null -
        if ($LASTEXITCODE) { throw 'The new flight did not decode cleanly.' }
        [IO.File]::Move($part, $Destination)
        Write-Host "Exported $Destination"
    } finally {
        foreach ($file in $picture, $subtitle, $part) {
            if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file -Force }
        }
    }
}
