param([ValidateSet('base','project','test','restore')][string]$Mode='test')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$tools=$PSScriptRoot
$state=[IO.Path]::GetFullPath("$tools\..\..\local\flat-capture")
$profile=$env:FC_FLAT_STUDIO
$mo=Join-Path $profile 'player'
$organizer=(Resolve-Path -LiteralPath "$mo\ModOrganizer.exe").Path
$coordinator=(Resolve-Path -LiteralPath "$profile\..\head-studio\turn.ps1").Path
$workerPython=(Get-Command -Name python -CommandType Application|Select-Object -First 1).Source

function Assert-PrivateDesktop {
    & $workerPython -B -c 'import flat_desktop as h;h.guard()'
    if($LASTEXITCODE){throw 'Launch declined. The private desktop must be separate from the input desktop.'}
}
function Assert-GameFree {
    if(Get-Process -Name FalloutNV,ModOrganizer,nvse_loader -ErrorAction SilentlyContinue){
        throw 'A separate game, loader or organizer is running. It has been left alone.'
    }
}

Assert-PrivateDesktop
. $coordinator
$minutes=if($Mode -in 'test','restore'){3}else{20}
Run-InGraphicsTurn -PrivateFlat -Minutes $minutes -Action {
    Set-Location -LiteralPath $tools
    Assert-GameFree
    if($Mode -eq 'restore'){
        & $workerPython -B fixture.py restore
        if($LASTEXITCODE){throw 'Profile requires manual review.'}
        return
    }
    & $workerPython -B -u camera.py
    if($LASTEXITCODE){throw 'Display or sound calibration failed. The game has not been started.'}
    if($Mode -eq 'test'){return}
    if(!(Get-Process -Name steam -ErrorAction SilentlyContinue)){throw 'A signed-in Steam session is needed'}
    $process=$null
    $app=$null
    $mounted=$false
    $exe=Join-Path $state 'game\FalloutNV.exe'
    $env:FC_PRIVATE_SESSION=Join-Path $state $env:FC_RECORDING_DESKTOP
    if($env:FC_PRIVATE_SESSION -notmatch '\\OpenNVPrivate_[a-f0-9]{24}$'){throw 'Wrong private session'}
    try{
        Assert-GameFree
        & $workerPython -B fixture.py stage $Mode
        if($LASTEXITCODE){throw 'Portable launch preflight failed'}
        $mounted=$true
        Assert-GameFree
        Assert-PrivateDesktop
        $started=[DateTime]::UtcNow
        $app=Start-Process -FilePath $organizer -WorkingDirectory $mo -ArgumentList '-p "Flat TTW" "Tale of Two Wastelands"' -WindowStyle Hidden -PassThru
        $timer=[Diagnostics.Stopwatch]::StartNew()
        while($timer.Elapsed.TotalSeconds -lt 75){
            if(!$process){
                $match=@(Get-Process -Name FalloutNV -ErrorAction SilentlyContinue|Where-Object {
                    $_.Path -eq $exe -and $_.StartTime.ToUniversalTime() -ge $started
                })
                if($match.Count -gt 1){throw 'Multiple game instances. Refusing to choose one.'}
                if($match.Count -eq 1){$process=$match[0]}
            }
            if($process){
                $process.Refresh()
                if($process.HasExited){throw 'The private game exited during startup.'}
                if($process.MainWindowHandle -ne 0 -and $timer.Elapsed.TotalSeconds -ge 9){break}
            }elseif($app.HasExited -and $app.ExitCode){throw 'Organizer did not start the private game.'}
            Start-Sleep -Milliseconds 300
        }
        if(!$process -or !$process.MainWindowHandle){throw 'No game window from the dedicated directory'}
        $view='hwnd='+[string][long]$process.MainWindowHandle
        & $workerPython -B -u observe_modules.py $process.Id $view
        if($LASTEXITCODE){throw 'Private xNVSE startup could not be verified'}
        $remaining=[math]::Floor(1100-$OpenNvRecordingTurn.Clock.Elapsed.TotalSeconds)
        if($remaining -lt 45){throw 'Too little time left on this graphics turn.'}
        & $workerPython -B -u director.py $process.Id $view $remaining
        if($LASTEXITCODE){throw 'Session command failed. See the private log.'}
    }finally{
        $env:FC_PRIVATE_SESSION=$null
        if($process -and !$process.HasExited -and $process.Path -eq $exe -and $process.StartTime.ToUniversalTime() -ge $started){
            $null=$process.CloseMainWindow()
            if(!$process.WaitForExit(7000) -and $process.Path -eq $exe -and $process.StartTime.ToUniversalTime() -ge $started){
                # Only our new private unsaved test child. No enumeration by name at teardown.
                $process.Kill()
                $null=$process.WaitForExit(5000)
            }
        }
        if($app -and !$app.WaitForExit(6000) -and $app.Path -eq $organizer -and $app.StartTime.ToUniversalTime() -ge $started){
            $null=$app.CloseMainWindow()
            $null=$app.WaitForExit(6000)
        }
        if($mounted){
            Assert-GameFree
            & $workerPython -B fixture.py restore
            if($LASTEXITCODE){throw 'Preserved the portable backup. Resolve profile changes before the next launch.'}
        }
    }
}
