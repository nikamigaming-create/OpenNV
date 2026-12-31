using System.Runtime.CompilerServices;
using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>Retain raster state separately from the source lighting program.
/// Consumers using a different lighting model still need the exact alpha
/// comparison, wrapping, depth and culling policies of the decoded surface.</summary>
internal sealed record NativeSurfacePass(string RasterModes, bool Repeat, string AlphaTest, FalloutNifBlendMode Blend, bool Face = false)
{
    private static readonly ConditionalWeakTable<Shader, NativeSurfacePass> Programs = new();

    internal Shader Describe(Shader shader)
    {
        Programs.Add(shader, this);
        return shader;
    }

    internal static NativeSurfacePass? For(Shader shader) =>
        Programs.TryGetValue(shader, out var result) ? result : null;
}
