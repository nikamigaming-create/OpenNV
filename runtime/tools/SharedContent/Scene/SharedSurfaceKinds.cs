using System.ComponentModel;
using System.Text.Json;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("How to tell one of our surface programs by the values it takes, which of those say what everybody understands, and the rest in words.")]
internal sealed record SharedSurfaceKind(
    string Kind,
    [property: Description("Names of values it takes. A mark of several words is sought in its text instead.")] string[] Marks,
    string Words,
    string? Colour = null,
    string? Bumps = null,
    string? Glow = null,
    string? Tint = null,
    string? Roughness = null,
    string? Metallic = null);

[Description("All kinds of surface in words. Every program of ours is of the first kind whose marks it has.")]
[SharedDocument("world.surfaces")]
internal sealed record SharedSurfaceKinds(SharedSurfaceKind[] Kinds)
{
    /// <summary>A surface without a program of ours.</summary>
    internal const string Plain = "plain";

    internal static SharedSurfaceKinds Read() => JsonSerializer.Deserialize<SharedSurfaceKinds>(Godot.FileAccess.GetFileAsString("res://config/shared-surfaces-v1.json"))
        ?? throw new InvalidDataException("The words for our surfaces are absent.");
}
