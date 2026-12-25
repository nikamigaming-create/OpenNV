using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>What one joint does for a part, in degrees about the axes of somebody who stands upright and looks along -Z:
/// X below zero bends forward, Y turns to the left, Z leans to the left.</summary>
/// <param name="Holds">How the joint is held throughout.</param>
/// <param name="Stresses">What a loud word adds to it.</param>
/// <param name="Wanders">How far it strays by itself, slowly and never twice alike.</param>
internal readonly record struct ClassicBearing(string Joint, Vector3 Holds, Vector3 Stresses = default, Vector3 Wanders = default);

/// <summary>
/// Body language: how somebody in a film holds themselves, how their words go through their body, and that nobody alive
/// is ever quite still. It comes on top of whatever the body does anyway.
/// </summary>
internal sealed class ClassicActing(Action<Func<string, Vector3>> hold, params ClassicBearing[] part)
{
    internal ClassicActing(ClassicPlayerBody body, params ClassicBearing[] part) : this(turn => body.Bearing = turn, part) { }

    internal ClassicActing(ClassicCreatureBody body, params ClassicBearing[] part) : this(turn => body.Bearing = turn, part) { }

    /// <summary>For a model of ours that has bones and nothing that moves them. The axes are those of the model.</summary>
    internal ClassicActing(Skeleton3D bones, params ClassicBearing[] part) : this(turn => Hold(bones, turn), part) { }

    // A body needs a moment to follow a word, and longer to come back from it.
    private const float Follows = .16f, ComesBack = .55f;

    private readonly Dictionary<string, ClassicBearing> _part = part.ToDictionary(row => row.Joint);
    private float _stress, _then;

    internal void Play(float seconds, float loudness)
    {
        var passed = Math.Max(0, seconds - _then);
        _then = seconds;
        _stress = Mathf.Lerp(loudness, _stress, MathF.Exp(-passed / (loudness > _stress ? Follows : ComesBack)));
        hold(joint => _part.TryGetValue(joint, out var row) ? row.Holds + row.Stresses * _stress + row.Wanders * Stray(seconds) : Vector3.Zero);
    }

    // Three slow swings that never come together again within a film.
    private static Vector3 Stray(float seconds) => new(
        .7f * Mathf.Sin(seconds * 1.13f) + .3f * Mathf.Sin(seconds * 2.31f + 1),
        .6f * Mathf.Sin(seconds * .47f + 2) + .4f * Mathf.Sin(seconds * 1.03f),
        .6f * Mathf.Sin(seconds * .61f + 4) + .4f * Mathf.Sin(seconds * 1.37f + 3));

    private static void Hold(Skeleton3D bones, Func<string, Vector3> turn)
    {
        bones.ResetBonePoses();
        ClassicBodyPose.Hold(bones, turn, Vector3.Zero);
    }
}
