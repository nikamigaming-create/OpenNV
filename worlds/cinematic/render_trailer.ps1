param([switch]$SkipFrames)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot\..\..").Path
$b=Join-Path $root 'build\wastes-cinematic'
$exe='D:\SteamLibrary\steamapps\common\Blender\blender.exe'
$ff=(Get-Command ffmpeg -ErrorAction Stop).Source
New-Item -ItemType Directory -Path "$b\frames" -Force | Out-Null
if (!$SkipFrames) {
  & $exe -b "$b\Shattered_America_Trailer.blend" -t 8 --python-expr "import bpy; bpy.context.scene.eevee.taa_render_samples=32" -o "$b\frames\f_" -s 1 -e 384 -a *> "$b\qa\render.log"
  if ($LASTEXITCODE -ne 0) {throw "Blender failed: $LASTEXITCODE"}
}
for($i=1;$i -le 384;$i++) {if(!(Test-Path -LiteralPath (Join-Path "$b\frames" ('f_{0:0000}.jpg' -f $i)))){throw "Missing full rate frame $i"}}
& python -B "$PSScriptRoot\score_trailer.py"
if($LASTEXITCODE -ne 0){throw 'Score generation failed'}
Push-Location $b
try {
  $vf="eq=contrast=1.08:saturation=0.88,drawbox=x=0:y=0:w=iw:h=31:color=black:t=fill,drawbox=x=0:y=ih-31:w=iw:h=31:color=black:t=fill,drawtext=fontfile='C\:/Windows/Fonts/arialbd.ttf':text='SANDY VALLEY':fontsize=46:fontcolor=0xEDDEC2:x=82:y=98:box=0:shadowcolor=black:shadowx=2:shadowy=3:enable='between(t,0.36,3.3)',drawtext=fontfile='C\:/Windows/Fonts/arialbd.ttf':text='TULSA EXCHANGE':fontsize=46:fontcolor=0xEDDEC2:x=82:y=98:shadowcolor=black:shadowx=2:shadowy=3:enable='between(t,5.05,8.7)',drawtext=fontfile='C\:/Windows/Fonts/arialbd.ttf':text='CAPITAL APPROACH':fontsize=46:fontcolor=0xEDDEC2:x=82:y=98:shadowcolor=black:shadowx=2:shadowy=3:enable='between(t,10.45,13.2)',fade=t=out:st=13.8:d=0.65,drawtext=fontfile='C\:/Windows/Fonts/arialbd.ttf':text='SHATTERED AMERICA':fontcolor=0xF1E0C6:fontsize=103:x=(w-tw)/2:y=(h-th)/2-55:enable='between(t,14.25,16)',drawtext=fontfile='C\:/Windows/Fonts/arial.ttf':text='THE LONG HAULS  /  ANIMATED CONCEPT WORKPRINT':fontcolor=0xC5B8A1:fontsize=32:x=(w-tw)/2:y=(h-th)/2+76:enable='between(t,14.45,16)'"
  & $ff -hide_banner -loglevel error -y -framerate 24 -i 'frames/f_%04d.jpg' -i 'score.wav' -vf $vf -frames:v 384 -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart 'Shattered_America_Concept_1080p.mp4'
  if($LASTEXITCODE -ne 0){throw 'FFmpeg encode failed'}
  & ffprobe -v error -show_entries 'format=duration,size:stream=codec_name,width,height,r_frame_rate,nb_frames,channels' -of json 'Shattered_America_Concept_1080p.mp4'
} finally {Pop-Location}
