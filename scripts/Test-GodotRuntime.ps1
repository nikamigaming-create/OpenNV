[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Godot
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'GodotToolchain.ps1')
. (Join-Path $PSScriptRoot 'ManagedToolchain.ps1')
Initialize-OpenNVManagedToolchain

$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$runtime = Join-Path $repository "runtime"
$solution = Join-Path $runtime "OpenNV.sln"

# Only what is never part of OpenNV's own program may hold such files: the mods for New Vegas and the workshop our own models come from.
$pythonFiles = @(& git -C $repository ls-files --cached --others --exclude-standard -- "*.py" "*.pyw" "*.spec" ":(exclude)worlds/**" ":(exclude)mods/**" ":(exclude)models/**" ":(exclude)art/**" |
    Where-Object { Test-Path -LiteralPath (Join-Path $repository $_) -PathType Leaf })
if ($pythonFiles.Count -ne 0) {
    throw "Python files are not allowed in the OpenNV product tree: $($pythonFiles -join ', ')"
}
$conversionFiles = @(& git -C $repository ls-files --cached --others --exclude-standard -- "content/**" |
    Where-Object { Test-Path -LiteralPath (Join-Path $repository $_) -PathType Leaf })
if ($conversionFiles.Count -ne 0) {
    throw "The removed content-conversion tree was restored: $($conversionFiles -join ', ')"
}
$policyTargets = @(
    "README.md",
    "AGENTS.md",
    "docs",
    ".github/workflows",
    "runtime/README.md",
    "runtime/runtime-manifest.json"
)
$policyViolations = @(& git -C $repository grep -ni -E "python|prepared content|content tool|asset conversion" -- $policyTargets)
if ($policyViolations.Count -ne 0) {
    throw "Removed conversion workflow terminology is present:`n$($policyViolations -join "`n")"
}
if (-not (Test-Path -LiteralPath $Godot -PathType Leaf)) {
    throw "Godot executable is missing: $Godot"
}

# The viewer uses the same native scene materials as the game. Godot logs
# missing global uniforms on every draw, including for sampler defaults.
function Get-ShaderDefaults([string]$Project) {
    $settings = Get-Content -LiteralPath $Project -Raw
    $globals = @{}
    $capacity = [regex]::Match($settings, '(?m)^limits/global_shader_variables/buffer_size=(\d+)\r?$')
    if (!$capacity.Success) { throw "No shader instance capacity in $Project" }
    foreach ($entry in [regex]::Matches($settings, '(?m)^(opennv_\w+)=\{([^}]+)\}')) {
        $globals.Add($entry.Groups[1].Value, $entry.Groups[2].Value.Replace("`r", ''))
    }
    if (!$globals.Count) { throw "No shader globals found in $Project" }
    $globals.Add('instance_capacity', $capacity.Groups[1].Value)
    return $globals
}
$nativeGlobals = Get-ShaderDefaults (Join-Path $repository 'runtime/project.godot')
$viewerGlobals = Get-ShaderDefaults (Join-Path $repository 'tools/Miniatures/project.godot')
foreach ($key in $nativeGlobals.Keys) {
    if ($viewerGlobals[$key] -cne $nativeGlobals[$key]) { throw "Miniatures shader default missing or different for $key" }
}
& (Join-Path $repository 'tools/Miniatures/Test-WorldSet.ps1')

$validatedGodotVersion = Assert-OpenNVGodotVersion -Executable $Godot
Write-Host "OPENNV_GODOT_TOOLCHAIN version=$validatedGodotVersion"

$missingSceneScripts = @(
    foreach ($sceneRelative in @(& git -C $repository ls-files --cached --others --exclude-standard -- 'runtime/*.tscn')) {
        $scene = Join-Path $repository $sceneRelative
        if (-not (Test-Path -LiteralPath $scene -PathType Leaf)) { continue }
        $source = [IO.File]::ReadAllText($scene)
        foreach ($reference in [regex]::Matches($source, 'path="res://([^"\r\n]+\.cs)"')) {
            $script = Join-Path $runtime $reference.Groups[1].Value
            if (-not (Test-Path -LiteralPath $script -PathType Leaf)) {
                "$scene -> $script"
            }
        }
    }
)
if ($missingSceneScripts.Count -ne 0) {
    throw "Godot scenes reference missing C# owners:`n$($missingSceneScripts -join "`n")"
}

$env:DOTNET_CLI_TELEMETRY_OPTOUT = "1"
$env:DOTNET_NOLOGO = "1"

& (Join-Path $PSScriptRoot 'Get-Models.ps1')
& (Join-Path $PSScriptRoot 'Build-NativeAudio.ps1') -Godot $Godot

& dotnet build $solution --configuration Release --nologo
if ($LASTEXITCODE -ne 0) { throw "OpenNV Release build failed." }
& dotnet format $solution --verify-no-changes --no-restore --verbosity minimal
if ($LASTEXITCODE -ne 0) { throw "OpenNV formatting or analyzer checks failed." }
& dotnet build $solution --configuration Debug --nologo
if ($LASTEXITCODE -ne 0) { throw "OpenNV Debug build failed." }

$harnessOutput = Join-Path $repository "tmp\runtime-gate\live-harness"
& dotnet build (Join-Path $repository "tools\OpenNV.LiveHarness\OpenNV.LiveHarness.csproj") --configuration Release --nologo --output $harnessOutput
if ($LASTEXITCODE -ne 0) { throw "OpenNV live harness build failed." }

$animationCompare = Join-Path $repository "tools\OpenNV.AnimationCompare\OpenNV.AnimationCompare.csproj"
& dotnet build $animationCompare --configuration Release --nologo
if ($LASTEXITCODE -ne 0) { throw "OpenNV animation comparison tool build failed." }
& dotnet format $animationCompare --verify-no-changes --no-restore --verbosity minimal
if ($LASTEXITCODE -ne 0) { throw "OpenNV animation comparison tool formatting failed." }

$sharedContent = Join-Path $repository "tools\OpenNV.SharedContent\OpenNV.SharedContent.csproj"
& dotnet build $sharedContent --configuration Release --nologo
if ($LASTEXITCODE -ne 0) { throw "OpenNV shared content exporter build failed." }
& dotnet format $sharedContent --verify-no-changes --no-restore --verbosity minimal
if ($LASTEXITCODE -ne 0) { throw "OpenNV shared content exporter formatting failed." }

$probes = @(
    "ReactiveSteeringContractProbe",
    "NativePublicationTimingContractProbe",
    "RuntimeLaunchContractProbe",
    "ClassicFrameContractProbe",
    "ClassicCharacterContractProbe",
    "ClassicCastProbe",
    "SharedContentProbe",
    "FalloutTacticsProbe",
    "TacticsPlayProbe",
    "ReferenceScriptContractProbe",
    "ActorAnimationPlaybackProbe",
    "ClassicMapInitializationProbe",
    "FalloutPluginRuntimeProbe",
    "FalloutNifPhysicsContractProbe",
    "FalloutNifRenderingContractProbe",
    "FalloutShaderProbe",
    "FalloutImageSpaceProbe",
    "FalloutNifSkinningContractProbe",
    "FalloutNifAnimationContractProbe",
    "FalloutNpcAppearanceProbe",
    "FalloutFaceGenGeometryProbe",
    "FalloutFaceGenControlProbe",
    "FalloutDialogueProbe",
    "FalloutMovieProbe",
    "FalloutLoveTesterProbe",
    "FalloutBuiltinFormProbe",
    "FalloutSoundRuntimeProbe",
    "FalloutAnimationSoundProbe",
    "GamebryoPackagePlacementProbe",
    "GamebryoPackageTravelProbe",
    "GamebryoUiTileContractProbe",
    "OwnedAuxResourceProbe",
    "ParityTelemetryContractProbe",
    "NativePluginGuestMemoryProbe",
    "RuntimeSaveSlotContractProbe",
    "RuntimeSettingsContractProbe"
)
foreach ($probe in $probes) {
    $project = Join-Path $repository "contract-tests\$probe\$probe.csproj"
    & dotnet run --project $project --configuration Release
    if ($LASTEXITCODE -ne 0) { throw "$probe failed." }
}

foreach ($configuration in @('Debug', 'Release')) {
    & (Join-Path $PSScriptRoot 'Build-NativePluginDomain.ps1') -Configuration $configuration
    $domainProject = Join-Path $repository 'contract-tests/NativePluginGuestMemoryProbe/NativePluginGuestMemoryProbe.csproj'
    $domainOutput = Join-Path $runtime "generated/native-plugins/$configuration"
    & dotnet run --project $domainProject --configuration $configuration -- --test-native-domain `
        (Join-Path $domainOutput 'opennv_plugin_domain.exe') (Join-Path $domainOutput 'fixtures')
    if ($LASTEXITCODE -ne 0) { throw "Native plugin execution-domain $configuration contracts failed." }
}

& npm run check --prefix (Join-Path $repository "desktop")
if ($LASTEXITCODE -ne 0) { throw "Desktop launcher syntax checks failed." }
& npm test --prefix (Join-Path $repository "desktop")
if ($LASTEXITCODE -ne 0) { throw "Desktop launcher tests failed." }

$godotFailurePattern = '(?im)^(?:ERROR:|SCRIPT ERROR:|WARNING:.*(?:leaked at exit|ObjectDB.*leak|RIDs? .*not freed|resources still in use))'
# The engine writes its notices to the error stream. The pattern above and the exit code say which of them are failures.
$ErrorActionPreference = 'Continue'
# The editor start below leaves before it has read models that are new. This reads them all first and waits for them.
$importOutput = & $Godot --headless --import --path $runtime 2>&1
$importText = $importOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $importText -match $godotFailurePattern) {
    throw "OpenNV models could not be read into Godot:`n$importText"
}
$output = & $Godot --headless --verbose --editor --quit --path $runtime 2>&1
$text = $output | Out-String
if ($LASTEXITCODE -ne 0 -or $text -match $godotFailurePattern) {
    throw "OpenNV Godot startup failed:`n$text"
}

$pcmOutput = & $Godot --headless --verbose --path $runtime res://tools/NativePcmPlaybackAudit/NativePcmPlaybackAudit.tscn 2>&1
$pcmText = $pcmOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $pcmText -match $godotFailurePattern -or $pcmText -notmatch "OPENNV_NATIVE_PCM_PLAYBACK_PASS") {
    throw "OpenNV native PCM continuation failed:`n$pcmText"
}
Write-Output "OPENNV_NATIVE_PCM_PLAYBACK_PASS fractionalCold=true envelope=true mixer=true pause=true"

$classicSoundOutput = & $Godot --headless --path $runtime res://tools/ClassicScriptSoundAudit/ClassicScriptSoundAudit.tscn 2>&1
$classicSoundText = $classicSoundOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $classicSoundText -match $godotFailurePattern -or $classicSoundText -notmatch "OPENNV_CLASSIC_SCRIPT_SOUND_MIXER_PASS") {
    throw "Classic script sound playback failed:`n$classicSoundText"
}
Write-Output "OPENNV_CLASSIC_SCRIPT_SOUND_MIXER_PASS capacity=true finite=true mapLifetime=true shutdown=true fixture=true gameplay=false"

$menuProjectionOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeMenuGeometryProjectionAudit/NativeMenuGeometryProjectionAudit.tscn 2>&1
$menuProjectionText = $menuProjectionOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $menuProjectionText -match $godotFailurePattern -or
    $menuProjectionText -notmatch "OPENNV_NATIVE_MENU_PROJECTION_ASSEMBLY mvid=[0-9a-f-]{36}" -or
    $menuProjectionText -notmatch "OPENNV_NATIVE_MENU_GEOMETRY_PROJECTION_PASS") {
    throw "OpenNV native menu geometry/input ownership failed:`n$menuProjectionText"
}
Write-Output "OPENNV_NATIVE_MENU_GEOMETRY_PROJECTION_PASS actualCamera=true displayedTransform=true clipping=true sourceUnchanged=true"

$instanceOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeNifInstanceAudit/NativeNifInstanceAudit.tscn 2>&1
$instanceText = $instanceOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $instanceText -match $godotFailurePattern -or
    $instanceText -notmatch "OPENNV_NIF_INSTANCE_AUDIT_PASS" -or $instanceText -notmatch "OPENNV_SHADER_NO_FADE_PASS") {
    throw "OpenNV native instance binding failed:`n$instanceText"
}
Write-Output "OPENNV_NIF_INSTANCE_AUDIT_PASS controllers=independent targets=instance-owned prototype=unchanged"

$workerClassOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeNifInstanceAudit/NativeNifInstanceAudit.tscn -- --worker-classes 2>&1
$workerClassText = $workerClassOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $workerClassText -match $godotFailurePattern -or
    $workerClassText -notmatch "OPENNV_WORKER_CLASSES_PASS") {
    throw "OpenNV workers would bring a Godot class first:`n$workerClassText"
}
Write-Output "OPENNV_WORKER_CLASSES_PASS readBeforeWorkers=true"

$convexOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeNifInstanceAudit/NativeNifInstanceAudit.tscn -- --convex-lists 2>&1
$convexText = $convexOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $convexText -match $godotFailurePattern -or
    $convexText -notmatch "OPENNV_NATIVE_CONVEX_LIST_CONTRACT_PASS") {
    throw "OpenNV source compound convex collision failed:`n$convexText"
}
Write-Output "OPENNV_NATIVE_CONVEX_LIST_CONTRACT_PASS source=authored actualContacts=true independentOwners=true"

$referenceOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeReferenceEventsAudit/NativeReferenceEventsAudit.tscn 2>&1
$referenceText = $referenceOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $referenceText -match $godotFailurePattern -or
    $referenceText -notmatch "OPENNV_NATIVE_REFERENCE_EVENTS_AUDIT_PASS") {
    throw "OpenNV native reference events failed:`n$referenceText"
}
Write-Output "OPENNV_NATIVE_REFERENCE_EVENTS_AUDIT_PASS physicalContacts=true activation=true localState=true"

$doorOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeReferenceEventsAudit/NativeReferenceEventsAudit.tscn -- --animated-activators 2>&1
$doorText = $doorOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $doorText -match $godotFailurePattern -or
    $doorText -notmatch "OPENNV_NATIVE_DOOR_CONSTRUCTION_LIFETIME_PASS" -or
    $doorText -notmatch "OPENNV_NATIVE_ANIMATED_ACTIVATORS_PASS") {
    throw "OpenNV native door construction and activation failed:`n$doorText"
}
Write-Output "OPENNV_NATIVE_DOOR_CONSTRUCTION_LIFETIME_PASS sourceRefusals=true nativeColdClock=true orphanNodes=unchanged"

$activationOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeDefaultActivationAudit/NativeDefaultActivationAudit.tscn 2>&1
$activationText = $activationOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $activationText -match $godotFailurePattern -or
    $activationText -notmatch "OPENNV_NATIVE_DEFAULT_ACTIVATION_PASS") {
    throw "OpenNV independent default activation failed:`n$activationText"
}
Write-Output "OPENNV_NATIVE_DEFAULT_ACTIVATION_PASS retainedFault=true queuedOnce=true availabilityGuarded=true"

$targetOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeReferenceTargetAudit/NativeReferenceTargetAudit.tscn 2>&1
$targetText = $targetOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $targetText -match $godotFailurePattern -or
    $targetText -notmatch "OPENNV_NATIVE_REFERENCE_GEOMETRY_PASS" -or $targetText -notmatch "wristOrigin=true") {
    throw "OpenNV shared flat/XR activation targeting failed:`n$targetText"
}
Write-Output "OPENNV_NATIVE_REFERENCE_GEOMETRY_PASS wristOrigin=true ordinaryRayAndRange=true xrOcclusionRefused=true"

$ragdollOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeAuthoredRagdollAudit/NativeAuthoredRagdollAudit.tscn 2>&1
$ragdollText = $ragdollOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $ragdollText -match $godotFailurePattern -or
    $ragdollText -notmatch "OPENNV_NATIVE_AUTHORED_RAGDOLL_PASS") {
    throw "OpenNV native authored ragdoll binding failed:`n$ragdollText"
}
Write-Output "OPENNV_NATIVE_AUTHORED_RAGDOLL_PASS sourceFirstChild=true componentState=true"

$locomotionOutput = & $Godot --headless --verbose --fixed-fps 60 --path $runtime res://tools/NativeLocomotionAudit/NativeLocomotionAudit.tscn 2>&1
$locomotionText = $locomotionOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $locomotionText -match $godotFailurePattern -or
    $locomotionText -notmatch "OPENNV_NATIVE_LOCOMOTION_PASS" -or $locomotionText -notmatch "steepSlopeRefused=true") {
    throw "OpenNV native locomotion failed:`n$locomotionText"
}
Write-Output "OPENNV_NATIVE_LOCOMOTION_PASS slopes=true steps=true walls=true ceilings=true unsupportedFloorRefused=true"

$traceOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeRenderTraceAudit/NativeRenderTraceAudit.tscn 2>&1
$traceText = $traceOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $traceText -match $godotFailurePattern -or
    $traceText -notmatch "OPENNV_NATIVE_RENDER_TRACE_AUDIT_PASS") {
    throw "OpenNV render-trace projection failed:`n$traceText"
}
Write-Output "OPENNV_NATIVE_RENDER_TRACE_AUDIT_PASS nearPlane=clipped coverage=bounding-box-candidates exactPixels=unverified"

$inputOutput = & $Godot --headless --verbose --path $runtime res://tools/NativeRecordedInputAudit/NativeRecordedInputAudit.tscn 2>&1
$inputText = $inputOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $inputText -match $godotFailurePattern -or
    $inputText -notmatch "OPENNV_NATIVE_RECORDED_INPUT_PASS") {
    throw "OpenNV native recorded input failed:`n$inputText"
}
Write-Output "OPENNV_NATIVE_RECORDED_INPUT_PASS saveGuard=true sourceBound=true playback=true framesRecorded=false fixture=true campaign=false"

$classicFitOutput = & $Godot --headless --path $runtime res://tools/ClassicSceneryFitAudit/ClassicSceneryFitAudit.tscn 2>&1
$classicFitText = $classicFitOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $classicFitText -match $godotFailurePattern -or
    $classicFitText -notmatch "OPENNV_CLASSIC_SCENERY_FIT_CONTRACT_PASS") {
    throw "OpenNV classic scenery projection failed:`n$classicFitText"
}
Write-Output "OPENNV_CLASSIC_SCENERY_FIT_CONTRACT_PASS indexed=true transformed=true hiddenExcluded=true"

$rigOutput = & $Godot --headless --xr-mode off --path $runtime -- --xr-rig-proof 2>&1
$rigText = $rigOutput | Out-String
if ($LASTEXITCODE -ne 0 -or $rigText -match $godotFailurePattern -or
    $rigText -notmatch 'OPENNV_OPENXR_RIG_PASS menuTracking=acquire,hold,recover') {
    throw "OpenNV XR menu tracking or controller layout failed:`n$rigText"
}
Write-Output "OPENNV_OPENXR_RIG_PASS menuTracking=acquire,hold,recover hardware=false"

Write-Output "OPENNV_CSHARP_GODOT_GATE_PASS"
