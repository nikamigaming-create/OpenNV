using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

internal static class StoppedIndependentIdleContracts
{
    internal static void Run(FalloutPluginStack records)
    {
        FalloutFormKey Key(uint id) => new("Pose.esm", id);
        string Hash(uint id) => FalloutActorFurnitureContinuation.RecordHash(records.GetEffective(Key(id)));
        (float Time, string Value)[] keys = [(0, "begin"), (.1f, "StartLoop"), (.5f, "pulse"), (1.5f, "EndLoop"), (2, "end")];
        FalloutIdleAnimationPlayback Clock() => new(0, 2, 1, 2, keys, byte.MaxValue);
        var warm = Clock();
        warm.Advance(860.375);
        var residual = new FalloutActorResidualPose("meshes/fixture/skeleton.nif", new string('b', 64),
            [new(0, "Uncovered", [1.125f, 2, 3], [0, 0, 0, 1], [1, 1, 1])]);
        var animation = new FalloutActorPackageIdleAnimation(Key(0x34), Hash(0x34),
            "meshes/fixture/independent.kf", new string('a', 64), warm.Capture(), 2, residual);
        var independent = new FalloutActorStoppedIdleAnimation("dialogue-response", animation);
        var failure = new FalloutActorPackageBindingFailure(Key(0x20), Hash(0x20),
            "Selected procedure is stopped before begin.", [2, 3, 4], [1, 0, 0, 0, 1, 0, 0, 0, 1], false,
            0x123456789abcdef0, 3.25, null, new(0, null, null, null), IndependentIdle: independent);
        using var world = new FalloutReferenceWorld(records);
        var actor = world.Get(Key(0x900));
        actor.Animation.Change("meshes/fixture/mtidle.kf", new string('c', 64));
        actor.Animation.Advance(12.125);
        actor.PackageBindingFailure = failure;
        actor.ProcedureCaptureBlocker = failure.Error;
        var captured = JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(world.Capture()))!;
        using var cold = new FalloutReferenceWorld(records);
        cold.Restore(captured);
        var saved = cold.Get(actor.Reference).PackageBindingFailure!;
        Require(JsonSerializer.Serialize(cold.Capture()) == JsonSerializer.Serialize(captured) &&
            saved.IndependentIdle!.Animation.Clock == warm.Capture() && saved.AiRandomState == failure.AiRandomState &&
            cold.Get(actor.Reference).Animation.ElapsedSeconds == 12.125 && cold.PendingProcedureCaptureCount == 0,
            "Independent stopped IDLE lost its fault, loop phase, random stream or separate base clock.");
        var resumed = Clock();
        resumed.Restore(saved.IndependentIdle!.Animation.Clock);
        var warmKeys = new List<FalloutIdleAnimationInterval>();
        var coldKeys = new List<FalloutIdleAnimationInterval>();
        warm.Advance(3.125, warmKeys.Add);
        resumed.Advance(3.125, coldKeys.Add);
        Require(warm.Capture() == resumed.Capture() && warmKeys.SequenceEqual(coldKeys) &&
            !coldKeys[0].IncludeFrom && resumed.CompletedRepeats > animation.Clock.CompletedRepeats,
            "Cold independent loop replayed its selected prefix or lost future text-key crossings.");
        var copied = saved.Copy();
        Require(!ReferenceEquals(copied.IndependentIdle!.Animation.ResidualPose!.Bones[0].Position,
            saved.IndependentIdle.Animation.ResidualPose!.Bones[0].Position), "Independent residual pose retained mutable aliases.");
        foreach (var invalid in new[]
        {
            failure with { MovingBasePose = true },
            failure with { IndependentIdle = independent with { Owner = "package-idle" } },
            failure with { IndependentIdle = independent with { Animation = animation with { IdleSha256 = new string('0', 64) } } },
            failure with { IndependentIdle = independent with { Animation = animation with { Resource = "meshes/fixture/wrong.kf" } } },
            failure with { IndependentIdle = independent with { Animation = animation with { ResidualPose = null } } },
            failure with { IndependentIdle = independent with { Animation = animation with { Clock = animation.Clock with { Complete = true } } } },
            failure with { IndependentIdle = independent with { Animation = animation with { Idle = Key(0x33), IdleSha256 = Hash(0x33), Resource = "meshes/fixture/with-object.kf" } } },
        })
        {
            using var rejected = new FalloutReferenceWorld(records);
            Reject(() => rejected.Restore(captured.Select(value => value with { PackageBindingFailure = invalid }).ToArray()));
            Require(rejected.InstanceCount == 0, "Invalid independent IDLE partially restored the cold world.");
        }
        Reject(() => animation.Validate(records, Key(0x21)));
        var objectBinding = new FalloutActorIdleObjectBinding(Key(0x50), Hash(0x50),
            "meshes/fixture/object.nif", new string('e', 64));
        var objectClock = new FalloutIdleAnimationPlayback(0, 2, 1, 2, keys, 2);
        objectClock.Advance(.875);
        var withObject = animation with
        {
            Idle = Key(0x33),
            IdleSha256 = Hash(0x33),
            Resource = "meshes/fixture/with-object.kf",
            Objects = [objectBinding],
            Clock = objectClock.Capture()
        };
        var withObjectFailure = failure with { IndependentIdle = new("script", withObject) };
        var objectSnapshots = captured.Select(value => value with { PackageBindingFailure = withObjectFailure }).ToArray();
        using (var objects = new FalloutReferenceWorld(records))
        {
            objects.Restore(JsonSerializer.Deserialize<FalloutReferenceSnapshot[]>(JsonSerializer.Serialize(objectSnapshots))!);
            var retained = objects.Get(actor.Reference).PackageBindingFailure!.IndependentIdle!.Animation;
            Require(retained.Objects!.Single() == objectBinding && retained.Clock == withObject.Clock &&
                !ReferenceEquals(retained.Copy().Objects, retained.Objects),
                "Cold idle attachment lost its source bindings, selected clock or independent snapshot ownership.");
        }
        foreach (var invalidObjects in new IReadOnlyList<FalloutActorIdleObjectBinding>?[]
        {
            null, [], [objectBinding, objectBinding], [objectBinding with { Form = Key(0x34) }],
            [objectBinding with { RecordSha256 = new string('0', 64) }],
            [objectBinding with { Resource = "meshes/fixture/other.nif" }],
        }) Reject(() => (withObject with { Objects = invalidObjects }).ValidateSource(records));
        // A finite KF can finish before its live ease-out releases the slot.
        // Cold state must preserve both clocks, including the final held update.
        {
            var settings = new FalloutIdleTransition.Settings(.4f, 1);
            var metadata = new FalloutIdleTransition.Metadata(0, 0, 0);
            var transition = FalloutIdleTransition.CreateSnapshot(new(0, false, false, false, false, false), metadata, null, settings);
            transition.Advance(0);
            transition.Advance(1);
            var scalar = new FalloutNifSnapshotScalar(new(FalloutNifScalarKind.FloatExtraData, "Head", "Control"), 50, .63f);
            var visibility = new FalloutNifSnapshotScalar(new(FalloutNifScalarKind.Visibility, "Prop", "NiVisController"), 50, 1);
            var uv = new FalloutNifSnapshotScalar(new(FalloutNifScalarKind.TextureTransform, "Panel", "0-0-TT_TRANSLATE_U"), 50, -.75f);
            var emission = new FalloutNifSnapshotScalar(new(FalloutNifScalarKind.EmissiveColor, "Panel", "SELF_ILLUM.G"), 50, 1.25f);
            var panel = new FalloutActorIdleSnapshotTarget("Panel", 50, [1, 2, 3], [0, 0, 0, 1], 1);
            var blend = new FalloutActorIdleSnapshotTransition(transition.Capture(), settings, residual.Copy(), [panel],
                [scalar, visibility, uv, emission]);
            var finite = new FalloutIdleAnimationPlayback(0, 2, 1, 2, keys, 0);
            finite.Advance(2);
            var fade = new FalloutIdleDeactivation(metadata, settings);
            fade.Advance(0);
            fade.Advance(.125);
            var returning = new FalloutActorStoppedIdleAnimation("script", animation with
            {
                Idle = Key(0x31),
                IdleSha256 = Hash(0x31),
                Resource = "meshes/fixture/chair-base.kf",
                Clock = finite.Capture()
            }, blend, new(2, 3, fade.Capture()));
            returning.Validate(records);
            var restored = JsonSerializer.Deserialize<FalloutActorStoppedIdleAnimation>(JsonSerializer.Serialize(returning))!.Copy();
            restored.Validate(records);
            Require(restored.Animation.Clock == finite.Capture() && restored.ScriptPhase == returning.ScriptPhase &&
                restored.Transition!.Phase == blend.Phase &&
                restored.Transition.Targets!.Single().Position.SequenceEqual(panel.Position) &&
                !ReferenceEquals(restored.Transition.Targets!.Single().Position, panel.Position) &&
                restored.Transition.Scalars!.SequenceEqual([scalar, visibility, uv, emission]) && !ReferenceEquals(restored.Transition.Scalars, blend.Scalars) &&
                !ReferenceEquals(restored.Transition!.Pose.Bones[0].Position, returning.Transition!.Pose.Bones[0].Position),
                "Cold finite return lost its completed KF, partial fade, held transition or immutable pose ownership.");
            foreach (var invalidScalars in new IReadOnlyList<FalloutNifSnapshotScalar>[]
            {
                [scalar, scalar], [scalar with { Value = float.NaN }],
                [scalar with { Target = scalar.Target with { Kind = (FalloutNifScalarKind)99 } }],
                [scalar with { Target = scalar.Target with { Name = "" } }],
                [visibility with { Value = .5f }],
                [uv with { Target = uv.Target with { Name = "0-1-TT_TRANSLATE_U" } }],
                [emission with { Target = emission.Target with { Name = "SELF_ILLUM.A" } }],
            }) Reject(() => (blend with { Scalars = invalidScalars }).Validate());
            // The movement replacement must retain BOTH source blend owners:
            // the incoming blend can be longer than the old automatic clip.
            var incomingMetadata = new FalloutIdleTransition.Metadata(0, 30, 0);
            var replacementFade = new FalloutIdleDeactivation(metadata, settings, incomingMetadata);
            replacementFade.Advance(0);
            replacementFade.Advance(.125);
            var incomingSource = new FalloutPackageAnimationSource("meshes/fixture/mtforward.kf", new string('d', 64));
            var replacementPhase = new FalloutCreatureScriptIdlePhase(2, 3, replacementFade.Capture(), true,
                .375f, incomingSource);
            replacementPhase.Validate(null);
            var coldReplacement = JsonSerializer.Deserialize<FalloutCreatureScriptIdlePhase>(JsonSerializer.Serialize(replacementPhase))!;
            coldReplacement.Validate(null);
            var reboundFade = new FalloutIdleDeactivation(metadata, settings, incomingMetadata);
            reboundFade.Restore(coldReplacement.Deactivation!);
            Require(coldReplacement == replacementPhase && reboundFade.Weight == replacementFade.Weight &&
                replacementFade.DurationSeconds > fade.DurationSeconds,
                "Automatic movement replacement lost its actual incoming source or independently anchored fade on cold resume.");
            Reject(() => (replacementPhase with { Interrupted = false }).Validate(null));
            Reject(() => (replacementPhase with { DeactivationIncoming = incomingSource with { Sha256 = "invalid" } }).Validate(null));
            Reject(() => (replacementPhase with { SequenceState = 1, Deactivation = null }).Validate(null));
            var coldFade = new FalloutIdleDeactivation(metadata, settings);
            coldFade.Restore(restored.ScriptPhase!.Deactivation!);
            fade.Advance(.0625);
            coldFade.Advance(.0625);
            Require(fade.Capture() == coldFade.Capture() && !coldFade.Complete,
                "Cold finite return restarted or completed its retained partial ease-out.");
            Reject(() => (returning with { ScriptPhase = null }).Validate(records));
            Reject(() => (returning with { ScriptPhase = new(2, 3) }).Validate(records));
            foreach (var invalidFade in new[]
            {
                new FalloutIdleDeactivationSnapshot(.4f, 0, false),
                new FalloutIdleDeactivationSnapshot(float.NaN, 0, true),
                new FalloutIdleDeactivationSnapshot(.4f, -.125, true),
                new FalloutIdleDeactivationSnapshot(0, 0, true),
                new FalloutIdleDeactivationSnapshot(.4f, .4f, true),
            }) Reject(() => (returning with { ScriptPhase = new(2, 3, invalidFade) }).Validate(records));
            var heldClock = new FalloutIdleAnimationPlayback(0, 2, 1, 2, keys, 0);
            heldClock.DispatchHeldBoundary(_ => { });
            var held = returning with { Animation = returning.Animation with { Clock = heldClock.Capture() }, ScriptPhase = new(2, 5) };
            JsonSerializer.Deserialize<FalloutActorStoppedIdleAnimation>(JsonSerializer.Serialize(held))!.Copy().Validate(records);
            var pending = new FalloutActorIdleRequestSnapshot(Key(0x34), Hash(0x34), "script", 1, 0);
            var queued = held with { Requests = new(pending, []) };
            var queuedCold = JsonSerializer.Deserialize<FalloutActorStoppedIdleAnimation>(JsonSerializer.Serialize(queued))!.Copy();
            queuedCold.Validate(records);
            Require(queuedCold.Requests!.Queued == pending && queuedCold.Animation.Clock == heldClock.Capture() &&
                queuedCold.ScriptPhase == held.ScriptPhase && queuedCold.Transition!.Phase == held.Transition!.Phase,
                "Queued creature request rebound a KF, selected repetitions or advanced its held current prefix.");
            var incoming = new FalloutFurnitureClipSnapshot(returning.Animation.Idle, returning.Animation.IdleSha256,
                returning.Animation.Resource, returning.Animation.Sha256);
            var previousSource = new FalloutFurnitureClipSnapshot(animation.Idle, animation.IdleSha256, animation.Resource, animation.Sha256);
            var outgoingFade = new FalloutIdleDeactivation(metadata, settings);
            var outgoing = new FalloutCreatureOutgoingIdle("ambient", animation.Copy(), outgoingFade.Capture(), incoming, .875f);
            var replacement = held with
            {
                Transition = null,
                ScriptPhase = new(2, 2),
                Requests = new(null, [outgoing], outgoingFade.Capture(), previousSource)
            };
            var replacementCold = JsonSerializer.Deserialize<FalloutActorStoppedIdleAnimation>(JsonSerializer.Serialize(replacement))!.Copy();
            replacementCold.Validate(records);
            Require(replacementCold.Transition is null && replacementCold.OwnsTransitionMetadata(replacementCold.Animation.Idle),
                "Queued replacement lost its compiled Blend metadata when it had no snapshot transition.");
            var outgoingOnly = replacementCold with
            { ScriptPhase = new(3, 0), Requests = replacementCold.Requests! with { IncomingEase = null, IncomingFrom = null } };
            outgoingOnly.Validate(records);
            Require(outgoingOnly.OwnsTransitionMetadata(outgoing.Animation.Idle) &&
                !(outgoingOnly with { Requests = null }).OwnsTransitionMetadata(outgoing.Animation.Idle) &&
                !replacementCold.OwnsTransitionMetadata(new("Pose.esm", 0xffffff)),
                "Outgoing ease lost its own Blend metadata, or a retired/foreign source gained transition ownership.");
            var blend15 = FalloutIdleGroupTextKeys.Read("SpecialIdle_Replacement", [new(0, "Blend:15")]);
            var nativeReplacement = new FalloutIdleDeactivation(blend15.Blend, new(.2f, 1));
            Require(blend15.Kind(0, 0) == FalloutIdleGroupKeyKind.TransitionMetadata && nativeReplacement.DurationSeconds == .5f,
                "Replacement Blend15 was discarded or failed to drive its actual30-Hz ease duration.");
            Require(replacementCold.Animation.Clock == held.Animation.Clock && replacementCold.Requests!.Outgoing[0].Animation.Clock == animation.Clock &&
                replacementCold.Requests.Outgoing[0].AccumulationTime == .875f && !replacementCold.Requests.IncomingEase!.Started &&
                !ReferenceEquals(replacementCold.Requests.Outgoing[0].Animation.ResidualPose!.Bones[0].Position, animation.ResidualPose!.Bones[0].Position),
                "Cold replacement lost independent source clocks, accumulation, first-update ease anchor or deep pose ownership.");
            var restoredOutgoingFade = new FalloutIdleDeactivation(metadata, settings);
            restoredOutgoingFade.Restore(replacementCold.Requests!.Outgoing[0].Ease);
            outgoingFade.Advance(.125);
            restoredOutgoingFade.Advance(.125);
            Require(outgoingFade.Capture() == restoredOutgoingFade.Capture() && outgoingFade.ElapsedSeconds == 0,
                "Cold replacement advanced its unstarted native ease anchor by a frame.");
            outgoingFade.Advance(.125);
            restoredOutgoingFade.Advance(.125);
            Require(outgoingFade.Capture() == restoredOutgoingFade.Capture() && outgoingFade.ElapsedSeconds == .125,
                "Cold replacement restarted its future outgoing ease phase.");
            Reject(() => (failure with { IndependentIdle = replacement }).Validate(records, actor));
            var retiredCurrent = returning with { Transition = null, ScriptPhase = new(3, 0), Requests = new(null, [outgoing]) };
            retiredCurrent.Validate(records);
            foreach (var invalid in new[]
            {
                queued with { Requests = queued.Requests! with { Queued = pending with { IdleSha256 = new string('0', 64) } } },
                replacement with { Requests = replacement.Requests! with { IncomingFrom = null } },
                replacement with { Requests = null },
                replacement with { Requests = replacement.Requests! with { Outgoing = [outgoing with { Ease = new(0, 0, true) }] } },
                replacement with { Requests = replacement.Requests! with { Outgoing = [outgoing with { Animation = animation with { Resource = "meshes/fixture/wrong.kf" } }] } },
                held with { Transition = null },
                retiredCurrent with { Requests = null },
            }) Reject(() => invalid.Validate(records));
            heldClock.Advance(.0625);
            Reject(() => (held with { Animation = held.Animation with { Clock = heldClock.Capture() } }).Validate(records));
        }
        var previous = JsonSerializer.Deserialize<FalloutNativeCampaignState>(JsonSerializer.Serialize(new
        { Schema = FalloutNativeCampaignSave.BeforeIdleObjectsSchema, References = captured }))!;
        var upgraded = FalloutNativeCampaignSave.AdmitPreviousOwnerSchema(previous);
        Require(upgraded.Schema == FalloutNativeCampaignSave.ExpectedSchema &&
            ReferenceEquals(upgraded.References, previous.References), "Prior-schema admission changed retained idle state.");
        Reject(() => FalloutNativeCampaignSave.AdmitPreviousOwnerSchema(previous with { References = objectSnapshots }));
        Reject(() => FalloutReferenceSnapshot.Validate(captured.Select(value => value with
        {
            Engagement = new(Key(0x902), "idle", 1, false, "meshes/fixture/combat-idle.kf", new string('d', 64),
            [2, 3, 4], [0, 0, 0, 1])
        }).ToArray()));
        Console.WriteLine("OPENNV_STOPPED_INDEPENDENT_IDLE_CONTRACT_PASS sourceIdle=true independentOfPackageCollection=true endlessPhase=true futureTextKeys=true baseClock=true rng=true faultRetained=true residualCopy=true invalidAtomic=true attachmentBindings=true missingOrChangedAttachmentsRefused=true priorSchema=true creatureQueuedRequest=true outgoingIndependentClock=true coldEaseAnchor=true nativePose=unverified");
    }

    private static void Reject(Action action)
    {
        try { action(); } catch (Exception error) when (error is InvalidDataException or NotSupportedException) { return; }
        throw new InvalidDataException("Invalid independent stopped IDLE was admitted.");
    }
    private static void Require(bool value, string error)
    {
        if (!value) throw new InvalidDataException(error);
    }
}
