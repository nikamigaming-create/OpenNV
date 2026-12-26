using System.Diagnostics;

namespace OpenNV.Runtime.Diagnostics;

// Main-thread inclusive owner timings. Nested owners are not additive.
internal static class RuntimeFrameWork
{
    internal enum Owner { Opening, QuestScripts, ReferenceEvents, ReferencePresentation, ObjectAnimation, Particle, AnimationAudio, NpcAnimation, NpcPackages, CreatureAnimation, CreaturePackages, Combat, PlayerPhysics, PlayerPresentation, NativeCapsuleSweep, NativeSupportRay, ActorMove, EmbeddedSkin, AlphaSort, Billboard, CreaturePackageSelection, CreatureSandbox, CreatureTravel, CreaturePatrol, SandboxActivitySelection, SandboxDestination, SandboxMovement, SandboxEat, SandboxDialogue, SandboxDialogueHold, SandboxDialogueAttempt, SandboxNavigationSource, SandboxNavigationSearch, AmbientAdmission, AmbientRelationship, AmbientVoice, AmbientTopicSelection, AmbientStart, SandboxValidation, PackagePursuit, PackagePose, PackageSnapshot, FarThings, RayShapes, RayWorld, LandUploads, LandCommit, LandArrivals, Grass, Compass }
    private static readonly long[] Calls = new long[Enum.GetValues<Owner>().Length];
    private static readonly long[] Ticks = new long[Calls.Length];
    private static readonly long[] Maximum = new long[Calls.Length];
    internal static Scope Measure(Owner owner) => new(owner);
    internal static object Capture() => Enum.GetValues<Owner>().Select(owner => new
    {
        owner = owner.ToString(),
        calls = Calls[(int)owner],
        totalMilliseconds = Ticks[(int)owner] * (1000.0 / Stopwatch.Frequency),
        maximumMilliseconds = Maximum[(int)owner] * (1000.0 / Stopwatch.Frequency)
    }).ToArray();

    /// <summary>What each owner has taken in all so far, in milliseconds.</summary>
    internal static double[] Spent() => Array.ConvertAll(Ticks, ticks => ticks * 1000.0 / Stopwatch.Frequency);

    /// <summary>The owners that took longest, in milliseconds of every one of so many frames.</summary>
    internal static string Busiest(ulong frames, int count = 12) => string.Join(' ', Enum.GetValues<Owner>().OrderByDescending(owner => Ticks[(int)owner]).Take(count)
        .Select(owner => FormattableString.Invariant($"{owner}={Ticks[(int)owner] * 1000.0 / Stopwatch.Frequency / Math.Max(1.0, frames):f2}")));

    internal readonly struct Scope(Owner owner) : IDisposable
    {
        private readonly long _started = Stopwatch.GetTimestamp();
        public void Dispose()
        {
            var elapsed = Stopwatch.GetTimestamp() - _started;
            var index = (int)owner;
            ++Calls[index];
            Ticks[index] += elapsed;
            Maximum[index] = Math.Max(Maximum[index], elapsed);
        }
    }
}
