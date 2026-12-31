# hear.ps1 <folder with recordings>: writes down what Windows' own speech recognition hears in every recording, one line each: name, tab, words.
# It works offline. hear.py compares the result with what should be said.
param([Parameter(Mandatory)][string]$Folder)
Add-Type -AssemblyName System.Speech
$ears = New-Object System.Speech.Recognition.SpeechRecognitionEngine ([Globalization.CultureInfo]'en-US')
$ears.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
$ears.EndSilenceTimeout = [TimeSpan]::FromSeconds(1)
foreach ($file in Get-ChildItem $Folder -Recurse -Filter *.wav) {
    $ears.SetInputToWaveFile($file.FullName)
    $words = @()
    while ($true) {
        $heard = $null
        try { $heard = $ears.Recognize() } catch { break }
        if ($null -eq $heard) { break }
        $words += $heard.Text
    }
    "$($file.Name)`t$($words -join ' ')"
}
$ears.Dispose()
