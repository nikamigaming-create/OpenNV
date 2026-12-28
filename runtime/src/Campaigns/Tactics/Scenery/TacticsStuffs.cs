using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>The pictures and bumps of a few stuffs, one behind the other, so that whatever is made of them is drawn in one go.</summary>
internal sealed class TacticsStuffs
{
    /// <summary>For how many the shaders have room.</summary>
    internal const int Most = 32;
    private const int Side = 512;

    private readonly Texture2DArray _pictures, _bumps;
    private readonly Vector4[] _ways;
    private readonly Vector4[] _habits;
    private readonly float[] _blurs;

    internal TacticsStuffs(IReadOnlyList<TacticsStuff> stuffs, ClassicOwnedWorldAssets assets)
    {
        if (stuffs.Count > Most) throw new InvalidDataException($"A mission is made of {stuffs.Count} stuffs, and there is room for {Most}.");
        _pictures = Layers(stuffs, stuff => Picture(stuff, assets));
        _bumps = Layers(stuffs, stuff => stuff.Laying is not TacticsLaying.AsPictured ? TacticsPaving.Bumps(stuff.Laying) : Whole(assets.Dots(stuff.Bumps ?? stuff.Picture.Replace(".dds", "_n.dds")), stuff.Part));
        // A part of a larger picture ends hard, so it is folded back. That is told by a width below nothing.
        _ways = stuffs.Select(stuff => new Vector4(stuff.Part is null ? stuff.Metres[0] : -stuff.Metres[0], stuff.Metres[1], stuff.Rough, stuff.Metal)).ToArray();
        _habits = stuffs.Select(stuff => new Vector4(stuff.Relief, stuff.Laid ? 1 : 0, stuff.Guided, stuff.Contrast)).ToArray();
        _blurs = stuffs.Select(stuff => stuff.Blur).ToArray();
    }

    internal void Lend(ShaderMaterial material)
    {
        material.SetShaderParameter("stuffs", _pictures);
        material.SetShaderParameter("reliefs", _bumps);
        material.SetShaderParameter("ways", _ways);
        material.SetShaderParameter("habits", _habits);
        material.SetShaderParameter("blurs", _blurs);
    }

    private static Image Picture(TacticsStuff stuff, ClassicOwnedWorldAssets assets)
    {
        var picture = Whole(assets.Dots(stuff.Picture), stuff.Part);
        if (stuff.Laying is TacticsLaying.AsPictured) return picture;
        using (picture) return TacticsPaving.Colours(picture, stuff.Laying);
    }

    private static Texture2DArray Layers(IReadOnlyList<TacticsStuff> stuffs, Func<TacticsStuff, Image> picture)
    {
        var layers = new Godot.Collections.Array<Image>();
        foreach (var stuff in stuffs)
        {
            var layer = picture(stuff);
            layer.GenerateMipmaps();
            layers.Add(layer);
        }
        var all = NativeHold.Keep(new Texture2DArray());
        if (all.CreateFromImages(layers) is var error and not Error.Ok) throw new InvalidDataException($"The pictures of what things are made of do not fit together: {error}.");
        foreach (var layer in layers) layer.Dispose();
        return all;
    }

    /// <summary>The part of a picture that shows the stuff, in the size all of them have.</summary>
    private static Image Whole(Image whole, float[]? part)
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
        return layer;
    }
}
