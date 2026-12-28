using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>The pictures and bumps of a few stuffs, one behind the other, so that whatever is made of them is drawn in one go.</summary>
internal sealed class TacticsStuffs
{
    private const int Side = 512;

    private readonly Texture2DArray _pictures, _bumps;
    private readonly Vector4[] _ways;
    private readonly Vector4[] _habits;

    internal TacticsStuffs(IReadOnlyList<TacticsStuff> stuffs, ClassicOwnedWorldAssets assets)
    {
        _pictures = Layers(stuffs, stuff => assets.Dots(stuff.Picture), stuff => stuff.Part);
        _bumps = Layers(stuffs, stuff => assets.Dots(stuff.Bumps ?? stuff.Picture.Replace(".dds", "_n.dds")), stuff => stuff.Part);
        // A part of a larger picture ends hard, so it is folded back. That is told by a width below nothing.
        _ways = stuffs.Select(stuff => new Vector4(stuff.Part is null ? stuff.Metres[0] : -stuff.Metres[0], stuff.Metres[1], stuff.Rough, stuff.Metal)).ToArray();
        _habits = stuffs.Select(stuff => new Vector4(stuff.Relief, stuff.Laid ? 1 : 0, stuff.Guided, stuff.Contrast)).ToArray();
    }

    internal void Lend(ShaderMaterial material)
    {
        material.SetShaderParameter("stuffs", _pictures);
        material.SetShaderParameter("reliefs", _bumps);
        material.SetShaderParameter("ways", _ways);
        material.SetShaderParameter("habits", _habits);
    }

    private static Texture2DArray Layers(IReadOnlyList<TacticsStuff> stuffs, Func<TacticsStuff, Image> picture, Func<TacticsStuff, float[]?> part)
    {
        var layers = new Godot.Collections.Array<Image>();
        foreach (var stuff in stuffs) layers.Add(Layer(picture(stuff), part(stuff)));
        var all = NativeHold.Keep(new Texture2DArray());
        if (all.CreateFromImages(layers) is var error and not Error.Ok) throw new InvalidDataException($"The pictures of what things are made of do not fit together: {error}.");
        foreach (var layer in layers) layer.Dispose();
        return all;
    }

    private static Image Layer(Image whole, float[]? part)
    {
        if (whole.IsCompressed()) whole.Decompress();
        var layer = whole;
        if (part is [var left, var top, var right, var bottom])
        {
            layer = whole.GetRegion(new((int)(left * whole.GetWidth()), (int)(top * whole.GetHeight()), (int)((right - left) * whole.GetWidth()), (int)((bottom - top) * whole.GetHeight())));
            whole.Dispose();
        }
        layer.ClearMipmaps();
        layer.Convert(Image.Format.Rgba8);
        layer.Resize(Side, Side, Image.Interpolation.Cubic);
        layer.GenerateMipmaps();
        return layer;
    }
}
