using System.Runtime.InteropServices;
using Godot;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Record the indexed surface data before it goes into a GPU mesh.</summary>
internal sealed class DistrictGeometry(SceneBook book, IReadOnlyList<byte[]> sheets)
{
    private const int Side = TacticsSheets.Side, GuideSide = Side / 8;
    private readonly Dictionary<int, byte[]> _guides = [];
    internal List<DistrictMesh> Meshes { get; } = [];
    internal List<DistrictMark> Marks { get; } = [];

    private SharedArray Triples(ReadOnlySpan<Vector3> points) => book.Numbers.Add(MemoryMarshal.Cast<Vector3, float>(points), 3);
    private SharedArray Pairs(ReadOnlySpan<Vector2> dots) => book.Numbers.Add(MemoryMarshal.Cast<Vector2, float>(dots), 2);

    internal void Land(TacticsLandFabric ground)
    {
        var weights = new float[ground.Count * TacticsSoil.Most];
        var guide = new Vector3[ground.Count];
        for (int index = 0; index < ground.Count; ++index)
        {
            var soil = ground.Soil(index);
            guide[index] = soil.Colour;
            for (int k = 0; k < TacticsSoil.Most; ++k) weights[index * TacticsSoil.Most + k] = soil.Share(k);
        }
        // The vertical walls which close holes are not support surfaces.
        // A cliff can run all the way down to map.From below the walkable
        // terrain. Excavating to the bottom of it exposes spurious chasms.
        var cliffs = new byte[ground.Triangles];
        for (var i = 0; i < cliffs.Length; i++) if (ground.IsCliff(i)) cliffs[i] = 1;
        Meshes.Add(new("ground", true, Triples(ground.Vertices), Triples(ground.Normals()), book.Numbers.Add(ground.Indices),
            Triples(guide), book.Numbers.Add<float>(weights, TacticsSoil.Most), book.Numbers.Add<byte>(cliffs, 1)));
    }

    internal void Building(TacticsFabric walls, int? sheet, bool solid)
    {
        var colours = new byte[walls.Vertices.Length * 4];
        if (sheet is { } page)
        {
            var guide = Guide(page);
            for (int i = 0; i < walls.Dots.Length; i++) Sample(guide, walls.Dots[i], colours.AsSpan(4 * i, 4));
        }
        Meshes.Add(new(sheet is null ? "ceiling" : "masonry", solid, Triples(walls.Vertices), Triples(walls.Normals),
            book.Numbers.Add(walls.Indices), book.Numbers.Add<byte>(colours, 4), Pairs(walls.Materials)));
    }

    // The building shader reads the painted guide at mip level three.
    private byte[] Guide(int page)
    {
        if (_guides.TryGetValue(page, out var known)) return known;
        using var image = Image.CreateFromData(Side, Side, false, Image.Format.Rgba8, sheets[page]);
        image.GenerateMipmaps();
        return _guides[page] = image.GetData().AsSpan(checked((int)image.GetMipmapOffset(3)), GuideSide * GuideSide * 4).ToArray();
    }

    private static void Sample(byte[] data, Vector2 uv, Span<byte> result)
    {
        var at = (uv * GuideSide - new Vector2(.5f, .5f)).Clamp(Vector2.Zero, Vector2.One * (GuideSide - 1));
        var (x, y) = ((int)at.X, (int)at.Y);
        var row = y * GuideSide;
        var next = Math.Min(y + 1, GuideSide - 1) * GuideSide;
        var right = Math.Min(x + 1, GuideSide - 1);
        for (int k = 0; k < 4; ++k)
        {
            var a = Mathf.Lerp(data[(row + x) * 4 + k], data[(row + right) * 4 + k], at.X - x);
            var b = Mathf.Lerp(data[(next + x) * 4 + k], data[(next + right) * 4 + k], at.X - x);
            result[k] = (byte)MathF.Round(Mathf.Lerp(a, b, at.Y - y));
        }
    }

    internal void Power(TacticsFabric light)
    {
        var colours = new float[light.Vertices.Length * 4];
        for (int i = 0; i < light.Vertices.Length; i++)
        {
            var (red, green) = light.Dots[i];
            var (blue, intensity) = light.Materials[i];
            (colours[i * 4], colours[i * 4 + 1], colours[i * 4 + 2], colours[i * 4 + 3]) = (red, green, blue, intensity);
        }
        Meshes.Add(new("power", false, Triples(light.Vertices), Triples(light.Normals),
            book.Numbers.Add(light.Indices), book.Numbers.Add<float>(colours, 4)));
    }

    internal DistrictCarving Carving(TacticsCarvedObject item)
    {
        var page = item.Page;
        using var image = Image.CreateFromData(page.Width, page.Height, false, Image.Format.Rgba8, page.Rgba);
        var picture = book.Pictures.Number(image);
        var fabric = item.Fabric;
        var places = item.Places.SelectMany(p => p.Pose.Row()).ToArray();
        var solid = item.Places.Select(p => p.Origin.Traits.HasFlag(TacticsTraits.Ethereal) ? (byte)0 : (byte)1).ToArray();
        return new(item.Source, item.Turns, item.Coverage, picture, Triples(fabric.Vertices), Triples(fabric.Normals),
            Pairs(fabric.Dots), book.Numbers.Add(fabric.Indices), book.Numbers.Add<float>(places, SharedNumbers.PlaceLength),
            book.Numbers.Add<byte>(solid, 1));
    }

    internal void Mark(TacticsWallPaint.Mark mark)
    {
        var source = mark.Picture.Picture;
        var (width, height) = ((int)source.Size.X, (int)source.Size.Y);
        var pixels = new byte[width * height * 4];
        for (int row = 0; row < height; ++row)
        {
            var offset = ((row + (int)source.Position.Y) * Side + (int)source.Position.X) * 4;
            sheets[mark.Sheet].AsSpan(offset, 4 * width).CopyTo(pixels.AsSpan(row * width * 4));
        }
        using var image = Image.CreateFromData(width, height, false, Image.Format.Rgba8, pixels);
        var picture = book.Pictures.Number(image);
        var face = mark.Surface;
        var dots = face.Dots.ConvertAll(dot => (dot * Side - source.Position) / source.Size);
        Marks.Add(new(picture, Triples(CollectionsMarshal.AsSpan(face.Corners)), Triples(CollectionsMarshal.AsSpan(face.Normals)),
            Pairs(CollectionsMarshal.AsSpan(dots))));
    }
}
