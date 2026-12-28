param([string]$Movie = '')
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..").Path
$b=Join-Path $root 'local\worlds\work\cinematic\revision'
if(!$Movie) { $Movie=Join-Path $b 'Shattered_America_The_Crossing_Revision_1080p.mp4' }
$Movie=(Resolve-Path -LiteralPath $Movie).Path
$qa=Join-Path (Split-Path -Parent $Movie) 'qa'
[IO.Directory]::CreateDirectory($qa) | Out-Null
$sheet=Join-Path $qa 'crossing_decoded_contact_sheet.jpg'
$hero=Join-Path $qa 'crossing_decoded_roadster.jpg'
$finale=Join-Path $qa 'crossing_decoded_capital.jpg'
$facts = & ffprobe -v error -count_frames -show_entries 'format=duration,size:stream=index,codec_name,width,height,r_frame_rate,nb_read_frames,channels' -of json $Movie | ConvertFrom-Json
if($LASTEXITCODE -ne 0 -or $facts.streams[0].nb_read_frames -ne '762' -or $facts.streams[0].r_frame_rate -ne '30/1') {
    throw 'Invalid decoded trailer'
}
$scenes='select=eq(n\,56)+eq(n\,150)+eq(n\,266)+eq(n\,395)+eq(n\,497)+eq(n\,601)+eq(n\,710)+eq(n\,748),scale=720:405,tile=2x4:margin=8:padding=8:color=black'
& ffmpeg -hide_banner -loglevel error -y -i $Movie -vf $scenes -frames:v 1 -q:v 2 $sheet
if($LASTEXITCODE) {throw 'Decoded review sheet failed'}
& ffmpeg -hide_banner -loglevel error -y -ss 4.993 -i $Movie -frames:v 1 -q:v 2 $hero
if($LASTEXITCODE) {throw 'Decoded Roadster frame failed'}
& ffmpeg -hide_banner -loglevel error -y -ss 23.2 -i $Movie -frames:v 1 -q:v 2 $finale
if($LASTEXITCODE) {throw 'Decoded Capital frame failed'}
$mix = & ffmpeg -hide_banner -nostats -i $Movie -vn -af "volumedetect" -f null NUL 2>&1
$mean=$mix | Select-String 'mean_volume:'
$peak=$mix | Select-String 'max_volume:'
if($LASTEXITCODE -ne 0 -or !$peak -or !$mean){throw 'Decoded sound level check failed'}
$got=@{sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath $Movie).Hash.ToLower(); format=$facts;
       mean_audio=$mean.Line.Replace('[Parsed_volumedetect_0 @ ','').Split(']')[-1].Trim();
       peak_audio=$peak.Line.Replace('[Parsed_volumedetect_0 @ ','').Split(']')[-1].Trim();
       decoded_art=@($sheet,$hero,$finale)}
$got | ConvertTo-Json -Depth 9 | Set-Content -LiteralPath (Join-Path $qa 'crossing_delivery_readback.json') -Encoding utf8
$got | ConvertTo-Json -Depth 9
