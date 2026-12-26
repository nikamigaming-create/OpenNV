using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>Somebody or something the camera may follow, whose whole way is known.</summary>
/// <param name="Key">What it is in the land itself.</param>
/// <param name="Way">The middle of its body on the ground plan of the land at a time, and how high over the ground.</param>
internal sealed record LandActor(object Key, string Kind, float Tall, float Long, Func<float, (Vector2 At, float Over)> Way,
    Func<float, Vector2>? Facing = null);
