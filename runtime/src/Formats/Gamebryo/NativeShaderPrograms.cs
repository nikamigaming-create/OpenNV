using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>One compiled program for each different source text. Materials share it and differ only in their parameters.</summary>
internal static class NativeShaderPrograms
{
    private static readonly Dictionary<string, Shader> Programs = new(StringComparer.Ordinal);

    internal static Shader For(string code)
    {
        // Models are made on more than one thread.
        lock (Programs)
        {
            if (!Programs.TryGetValue(code, out var program)) Programs.Add(code, program = NativeShare.Share(new Shader { Code = code }));
            return program;
        }
    }
}
