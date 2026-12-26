using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>What the polished parts of far things mirror: every picture of surroundings a country uses, each once, all in one stack on the card.</summary>
internal sealed class NativeFarMirrors(Func<string, byte[]?> read) : IDisposable
{
    private const int Side = 128, Faces = 6;
    private readonly object _gate = new();
    private readonly Dictionary<string, int> _places = new(StringComparer.OrdinalIgnoreCase);
    private readonly List<Image> _faces = [];

    internal CubemapArray? Stack { get; private set; }

    /// <summary>The place of these surroundings in the stack, or nought if there are none. Any thread may ask, until the stack is made.</summary>
    internal int Take(string path)
    {
        lock (_gate)
        {
            if (_places.TryGetValue(path, out var known)) return known;
            var place = 0;
            if (read(path) is { } payload && NativeNifEnvironmentTexture.IsCube(payload))
            {
                foreach (var face in NativeNifEnvironmentTexture.Faces(payload, path)) _faces.Add(Even(face));
                place = _faces.Count / Faces;
            }
            _places.Add(path, place);
            return place;
        }
    }

    // One stack holds pictures of one size and kind.
    private static Image Even(Image face)
    {
        if (face.IsCompressed()) face.Decompress();
        face.ClearMipmaps();
        face.Convert(Image.Format.Rgba8);
        face.Resize(Side, Side, Image.Interpolation.Trilinear);
        face.GenerateMipmaps();
        return face;
    }

    /// <summary>Puts all of them on the card, once everything in the country has asked for its own.</summary>
    internal void Finish()
    {
        if (_faces.Count == 0) return;
        var all = new Godot.Collections.Array<Image>(_faces);
        using var held = (Godot.Collections.Array)all;
        var stack = NativeHold.Keep(new CubemapArray());
        var error = stack.CreateFromImages(NativeHold.Keep(all));
        if (error != Error.Ok) throw new InvalidOperationException($"The surroundings of far things could not be made: {error}.");
        Stack = stack;
        Clear();
    }

    private void Clear()
    {
        foreach (var face in _faces) face.Dispose();
        _faces.Clear();
    }
    public void Dispose()
    {
        lock (_gate) Clear();
        Stack = null;
    }
}
