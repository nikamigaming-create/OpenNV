using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>
/// The colours of the open land, for whoever cannot run its surface program. The program itself draws all of the land from
/// straight above with no light on it, and each cell gets the mean of what falls on it.
/// </summary>
internal static class WorldLandColours
{
    private const uint Alone = 1 << 19;
    private const float Overhead = 2000;

    /// <summary>Red, green and blue of every cell, row by row.</summary>
    internal static byte[] FromAbove(ClassicCountry country)
    {
        var map = country.Map;
        var tiles = country.Land.GetChildren().OfType<MeshInstance3D>().Where(tile => tile.MaterialOverride == country.Land.Ground).ToArray();
        using var unlit = Unlit(country.Land.Ground);
        foreach (var tile in tiles)
        {
            tile.MaterialOverride = unlit;
            tile.Layers |= Alone;
            // No frame has gone by since the land was put up, so the engine does not yet know where its tiles lie.
            tile.ForceUpdateTransform();
        }
        // Two spots to a cell both ways.
        var view = new SubViewport { Size = new(map.Width * 2, map.Height * 2), RenderTargetUpdateMode = SubViewport.UpdateMode.Once };
        country.AddChild(view);
        try
        {
            using var plain = new Godot.Environment { BackgroundMode = Godot.Environment.BGMode.Color, TonemapMode = Godot.Environment.ToneMapper.Linear };
            var eye = Overlooking(map, plain);
            view.AddChild(eye);
            eye.MakeCurrent();
            eye.ForceUpdateTransform();
            RenderingServer.ForceDraw(swapBuffers: false);
            using var picture = view.GetTexture().GetImage();
            picture.Convert(Image.Format.Rgb8);
            picture.ShrinkX2();
            return picture.GetData();
        }
        finally
        {
            view.Free();
            foreach (var tile in tiles) (tile.MaterialOverride, tile.Layers) = (country.Land.Ground, tile.Layers & ~Alone);
        }
    }

    private static ShaderMaterial Unlit(ShaderMaterial ground)
    {
        const string lit = "render_mode cull_back;";
        if (!ground.Shader.Code.Contains(lit, StringComparison.Ordinal)) throw new InvalidDataException("The land's program can no longer be drawn without light.");
        var unlit = (ShaderMaterial)ground.Duplicate();
        unlit.Shader = new Shader { Code = ground.Shader.Code.Replace(lit, "render_mode cull_back, unshaded;", StringComparison.Ordinal) };
        return unlit;
    }

    // The first cell lies around the point 0, 0, so the middle of all is half a cell short of half the size.
    private static Camera3D Overlooking(ClassicCountryMap map, Godot.Environment air)
    {
        var middle = ClassicCountryMap.Ground((new Vector2(map.Width, map.Height) - Vector2.One) / 2);
        var (east, south) = (ClassicCountryMap.East, ClassicCountryMap.South);
        return new Camera3D
        {
            Projection = Camera3D.ProjectionType.Orthogonal,
            Size = map.Height * ClassicCountryMap.Metres,
            Far = Overhead * 2,
            CullMask = Alone,
            Environment = air,
            Transform = new(new Basis(new(east.X, 0, east.Y), new(-south.X, 0, -south.Y), Vector3.Up), new(middle.X, Overhead, middle.Y)),
        };
    }
}
