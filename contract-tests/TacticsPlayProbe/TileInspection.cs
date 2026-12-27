using System.Text.Json;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Inspect selected tiles from an owned installation. Only the geometry probe needs
/// the silhouette, while the default summary contains dimensions and counts alone.</summary>
internal static class TileInspection
{
    internal static void Inspect(string root, bool picture)
    {
        using var install = new TacticsInstall(root);
        while (Console.ReadLine() is { } name)
        {
            if (string.IsNullOrWhiteSpace(name)) continue;
            if (!name.EndsWith(".til", StringComparison.OrdinalIgnoreCase)) throw new ArgumentException("Expected a tile.");
            var tile = TacticsTile.Read(install.Read(name), name);
            var s = tile.Shape;
            var p = tile.Picture;
            var count = 0;
            for (var i = 3; i < p.Rgba.Length; i += 4) if (p.Rgba[i] >= 128) count++;
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                name,
                p.Width,
                p.Height,
                s.Left,
                s.Top,
                s.Size,
                s.Kind,
                s.Matter,
                s.Traits,
                count,
                pixels = picture ? p.Rgba : null,
            }));
        }
    }
}
