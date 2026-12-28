param(
    [switch] $ReuseCompleteFrames,
    [string] $BuildDirectory
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..").Path
$b=if($BuildDirectory) { $BuildDirectory } else { Join-Path $root 'build\wastes-cinematic\revision' }
$qa=Join-Path $b 'qa'
$frames=Join-Path $b 'crossing_frames'
$partial=Join-Path $b 'Shattered_America_Crossing_Revision.partial.mp4'
$out=Join-Path $b 'Shattered_America_The_Crossing_Revision_1080p.mp4'
$tone=Join-Path $b 'crossing_score.wav'
$blend=Join-Path $b 'Shattered_America_Crossing_Revision.blend'
$exe='D:\SteamLibrary\steamapps\common\Blender\blender.exe'
$len=762
New-Item -ItemType Directory -Path $frames,$qa -Force | Out-Null
$ownsFrames=$false
try {
    if (!$ReuseCompleteFrames) {
        if((Get-ChildItem -LiteralPath $frames -Filter 'f_*.jpg' -File | Measure-Object).Count -ne 0) {
            throw 'A prior Crossing render has frames. Inspect it before reuse or cleanup.'
        }
        $ownsFrames=$true
        & $exe -b "$blend" -t 8 --python-expr "import bpy; bpy.context.scene.eevee.taa_render_samples=22" -o "$frames\f_" -s 1 -e $len -a *> "$qa\crossing_render.log"
        if($LASTEXITCODE) { throw "Native Blender render failed: $LASTEXITCODE" }
    }
    for($i=1; $i -le $len; $i++) {
        if(!(Test-Path -LiteralPath (Join-Path $frames ('f_{0:0000}.jpg' -f $i)))) {
            throw "Frame $i missing; refusing to interpolate or deliver a partial film."
        }
    }
    $ownsFrames=$true
    & python -B (Join-Path (Split-Path -Parent $PSScriptRoot) 'score_crossing.py') $tone
    if($LASTEXITCODE) { throw "Score render failed: $LASTEXITCODE" }
    $title="C\:/Windows/Fonts/bahnschrift.ttf"
    $reg="C\:/Windows/Fonts/arial.ttf"
    $vf=(@(
        'eq=contrast=1.016:saturation=1.046',
        'drawbox=x=0:y=0:w=iw:h=43:color=black:t=fill',
        'drawbox=x=0:y=ih-43:w=iw:h=43:color=black:t=fill',
        "drawtext=fontfile='$title':text='01  /  THE MOJAVE':fontsize=39:fontcolor=0xF0E6D0:x=86:y=h-162:shadowcolor=0x27190B:shadowx=2:shadowy=2:alpha='if(lt(t,0.23),0,if(lt(t,0.65),(t-0.23)/0.42,if(lt(t,2.58),1,max(0,(3.0-t)/0.42))))'",
        "drawtext=fontfile='$title':text='02  /  THE HIGH COUNTRY':fontsize=34:fontcolor=0xF0E6D0:x=86:y=h-162:shadowcolor=0x261F15:shadowx=2:shadowy=2:alpha='if(lt(t,6.72),0,if(lt(t,7.06),(t-6.72)/0.34,if(lt(t,8.74),1,max(0,(9.14-t)/0.40))))'",
        "drawtext=fontfile='$title':text='03  /  CAPITAL WASTELAND':fontsize=37:fontcolor=0xF0E6D0:x=86:y=h-162:shadowcolor=0x261F15:shadowx=2:shadowy=2:alpha='if(lt(t,18.03),0,if(lt(t,18.42),(t-18.03)/0.39,if(lt(t,20.57),1,max(0,(21-t)/0.43))))'",
        'fade=t=in:st=0:d=0.38',
        'fade=t=out:st=23.18:d=1.39',
        "drawtext=fontfile='$title':text='SHATTERED AMERICA':fontsize=108:fontcolor=0xFAE8C7:x=(w-tw)/2:y=(h-th)/2-48:alpha='max(0,min(1,(t-23.63)/0.57))'",
        "drawtext=fontfile='$reg':text='THE LONG HAULS     /     ANIMATED CONCEPT TRAILER':fontsize=28:fontcolor=0xD7C9B2:x=(w-tw)/2:y=(h-th)/2+72:alpha='max(0,min(1,(t-24.06)/0.43))'"
    ) -join ',')
    & ffmpeg -hide_banner -loglevel error -y -framerate 30 -i "$frames\f_%04d.jpg" -i "$tone" -vf $vf -frames:v $len -map 0:v:0 -map 1:a:0 -c:v libx264 -preset fast -crf 17 -pix_fmt yuv420p -c:a aac -b:a 224k -movflags +faststart "$partial"
    if($LASTEXITCODE -ne 0) { throw 'Encoding failed' }
    $facts= & ffprobe -v error -show_entries 'format=duration,size:stream=codec_name,width,height,r_frame_rate,nb_frames,channels' -of json "$partial" | ConvertFrom-Json
    if($facts.streams[0].width -ne 1920 -or $facts.streams[0].height -ne 1080 -or $facts.streams[0].nb_frames -ne $len -or $facts.streams[0].r_frame_rate -ne '30/1' -or $facts.streams[1].channels -ne 2) {
        throw 'Refusing to promote a failed format conformance'
    }
    & ffmpeg -v error -i "$partial" -f null -
    if($LASTEXITCODE) { throw 'Decoded stream verification failed' }
    [IO.File]::Move($partial,$out,$true)
    $facts | ConvertTo-Json -Depth 9 | Set-Content -Encoding utf8 -LiteralPath "$qa\crossing_format.json"
    Get-FileHash -Algorithm SHA256 -LiteralPath $out | Format-List
} finally {
    if(Test-Path -LiteralPath $tone) { Remove-Item -LiteralPath $tone }
    if(Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial }
    if($ownsFrames) {
        Get-ChildItem -LiteralPath $frames -File -Filter 'f_*.jpg' | ForEach-Object { Remove-Item -LiteralPath $_.FullName }
        if(!(Get-ChildItem -LiteralPath $frames -Force | Select-Object -First 1)) {
            Remove-Item -LiteralPath $frames
        }
    }
}
