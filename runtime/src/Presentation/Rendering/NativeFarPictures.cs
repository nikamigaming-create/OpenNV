using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// The pictures of far things, all in one stack on the card, small and compressed. Everything that stands far away is drawn
/// with this one stack, so a whole block of country costs one draw however many different models stand in it.
/// </summary>
internal sealed class NativeFarPictures : IDisposable
{
    internal const int Side = 256; private const int Most = 2048;
    private readonly object _gate = new();
    private readonly Dictionary<string, int> _layers = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<int, int> _uses = [];
    private readonly Stack<int> _free = [];
    private readonly List<Image?> _images = [null];
    private readonly Queue<int> _changed = [];
    private readonly Func<string, byte[]?> _read;
    private readonly int _first;
    private Texture2DArray? _stack;
    private int _room;
    private bool _retired;
    internal Texture2DArray? Stack => _stack;
    internal int Count { get { lock (_gate) return _layers.Count; } }
    internal bool Waiting { get { lock (_gate) return _changed.Count != 0; } }
    /// <param name="first">How many pictures there is room for before the stack has to be made anew.</param>
    internal NativeFarPictures(Func<string, byte[]?> read, int first = 512) => (_read, _first) = (read, first);

    /// <summary>The place of a picture in the stack, counted as used once more. Any thread may ask.</summary>
    internal int Take(string path)
    {
        lock (_gate) if (_retired) return -1; else if (_layers.TryGetValue(path, out var known)) { _uses[known]++; return known; }
        var image = Small(path);
        lock (_gate)
        {
            if (_layers.TryGetValue(path, out var raced)) { image?.Dispose(); _uses[raced]++; return raced; }
            if (image is null) return -1; if (_retired) { image.Dispose(); return -1; }
            if (!_free.TryPop(out var layer)) { if (_images.Count >= Most) { image.Dispose(); return -1; } layer = _images.Count; _images.Add(null); }
            _images[layer] = image; _layers.Add(path, layer); _uses[layer] = 1; _changed.Enqueue(layer); return layer;
        }
    }

    internal void Release(IEnumerable<int> layers)
    {
        lock (_gate)
            foreach (var layer in layers)
                if (_uses.TryGetValue(layer, out var uses) && uses > 1) _uses[layer] = uses - 1;
                else if (_uses.Remove(layer))
                {
                    _layers.Remove(_layers.First(pair => pair.Value == layer).Key); _images[layer]?.Dispose(); _images[layer] = null; _free.Push(layer);
                }
    }

    private Image? Small(string path)
    {
        if (_read(path) is not { } payload) return null;
        var image = NativeHold.Keep(new Image());
        if (image.LoadDdsFromBuffer(payload) != Error.Ok || image.IsEmpty() || image.IsCompressed() && image.Decompress() != Error.Ok) { image.Dispose(); return null; }
        if (image.GetFormat() != Image.Format.Rgba8) image.Convert(Image.Format.Rgba8);
        if (OwnSmaller(image) is { } own) { image.Dispose(); image = own; }
        else
        {
            image.ClearMipmaps(); if (image.GetWidth() != Side || image.GetHeight() != Side) image.Resize(Side, Side, Image.Interpolation.Trilinear);
            image.GenerateMipmaps();
        }
        // One stack holds one kind of picture, so those without holes carry an alpha channel as well.
        if (image.CompressFromChannels(Image.CompressMode.S3Tc, Image.UsedChannels.Rgba) == Error.Ok && image.GetFormat() == Image.Format.Dxt5) return image;
        image.Dispose(); return null;
    }

    // Most pictures bring smaller versions of themselves along. The full world shows just those from afar, so they are the right ones here too.
    private static Image? OwnSmaller(Image whole)
    {
        if (!whole.HasMipmaps() || whole.GetWidth() != whole.GetHeight() || whole.GetWidth() < Side || !System.Numerics.BitOperations.IsPow2(whole.GetWidth())) return null;
        var begins = (int)whole.GetMipmapOffset(System.Numerics.BitOperations.Log2((uint)(whole.GetWidth() / Side)));
        return Image.CreateFromData(Side, Side, true, Image.Format.Rgba8, whole.GetData().AsSpan(begins));
    }

    /// <summary>Puts new pictures on the card, one at a time. Returns whether the stack itself was replaced.</summary>
    internal bool Advance(out bool more)
    {
        lock (_gate)
        {
            more = false; if (_changed.Count == 0 && _stack is not null) return false;
            if (_stack is null || _images.Count > _room)
            {
                _room = Math.Max(_first, _room); while (_room < _images.Count) _room = Math.Min(Most, _room * 2);
                using var plain = Image.CreateEmpty(Side, Side, false, Image.Format.Rgba8); plain.Fill(new Color(.5f, .5f, .5f));
                plain.GenerateMipmaps(); plain.CompressFromChannels(Image.CompressMode.S3Tc, Image.UsedChannels.Rgba);
                var all = new Godot.Collections.Array<Image>(); for (var layer = 0; layer < _room; layer++) all.Add(layer < _images.Count && _images[layer] is { } image ? image : plain);
                var stack = NativeHold.Keep(new Texture2DArray()); var error = stack.CreateFromImages(all); if (error != Error.Ok) throw new InvalidOperationException($"The far picture stack could not be made: {error}.");
                _stack = stack; _changed.Clear(); return true;
            }
            var next = _changed.Dequeue(); if (_images[next] is { } changed) _stack.UpdateLayer(changed, next); more = _changed.Count != 0; return false;
        }
    }

    public void Dispose() { lock (_gate) { _retired = true; foreach (var image in _images) image?.Dispose(); _images.Clear(); _layers.Clear(); _changed.Clear(); _stack = null; } }
}
