using Godot;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>Where the picture of a tile lies: on which sheet, and which of the sheet's dots is the nearest lower corner of the tile's box.</summary>
internal readonly record struct TacticsSheetPlace(int Sheet, Vector2 Corner, Rect2 Picture)
{
    /// <summary>Where on its sheet a place in the box of the tile was painted, as shares. The place is counted in units.</summary>
    internal Vector2 Dot(Vector3 place)
    {
        var (right, down) = TacticsCamera.Dot(place.X, place.Y, place.Z);
        return (Corner + new Vector2(right, down)) / TacticsSheets.Side;
    }
}

/// <summary>Lays the pictures of many tiles on a few large sheets, so that a piece of the world is drawn in one go.</summary>
internal sealed class TacticsSheets
{
    internal const int Side = 4096;
    // Seen from afar, neighbouring dots run together. The colours of a picture go on past its edge that far.
    private const int Margin = 8;

    private readonly List<byte[]> _sheets = [];
    private int _x, _y, _rowHeight;

    internal IReadOnlyList<byte[]> Sheets => _sheets;

    /// <summary>Lays the pictures out by height, row after row.</summary>
    internal Dictionary<int, TacticsSheetPlace> Lay(IReadOnlyDictionary<int, TacticsTile> tiles)
    {
        var places = new Dictionary<int, TacticsSheetPlace>(tiles.Count);
        foreach (var (number, tile) in tiles.OrderByDescending(row => row.Value.Picture.Height)) places[number] = Lay(tile);
        Parallel.ForEach(places, row => Paint(tiles[row.Key].Picture, row.Value));
        return places;
    }

    private TacticsSheetPlace Lay(TacticsTile tile)
    {
        var (width, height) = (tile.Picture.Width + 2 * Margin, tile.Picture.Height + 2 * Margin);
        if (_sheets.Count > 0 && _x + width > Side) (_x, _y, _rowHeight) = (0, _y + _rowHeight, 0);
        if (_sheets.Count == 0 || _y + height > Side)
        {
            _sheets.Add(new byte[Side * Side * 4]);
            (_x, _y, _rowHeight) = (0, 0, 0);
        }
        var origin = new Vector2(_x + Margin, _y + Margin);
        _x += width;
        _rowHeight = Math.Max(_rowHeight, height);
        return new(_sheets.Count - 1, origin + new Vector2(tile.Shape.Left, tile.Shape.Top), new(origin, tile.Picture.Width, tile.Picture.Height));
    }

    private void Paint(TacticsPicture picture, TacticsSheetPlace place)
    {
        var sheet = _sheets[place.Sheet];
        var (width, height) = (picture.Width + 2 * Margin, picture.Height + 2 * Margin);
        var (left, top) = ((int)place.Picture.Position.X - Margin, (int)place.Picture.Position.Y - Margin);
        for (var row = 0; row < picture.Height; row++)
            picture.Rgba.AsSpan(row * picture.Width * 4, picture.Width * 4).CopyTo(sheet.AsSpan(((top + Margin + row) * Side + left + Margin) * 4));
        SpreadColours(sheet, left, top, width, height);
    }

    /// <summary>
    /// Clear dots take the colour of the painted ones beside them, step by step. The first step makes them solid too: the outline
    /// of a tile runs through the middle of dots, and without them light would shine through between two floors.
    /// </summary>
    private static void SpreadColours(byte[] sheet, int left, int top, int width, int height)
    {
        var painted = new bool[width * height];
        for (var dot = 0; dot < painted.Length; dot++) painted[dot] = sheet[At(dot) + 3] >= 128;
        var fresh = new List<int>();
        for (var step = 0; step < Margin; step++)
        {
            for (var dot = 0; dot < painted.Length; dot++)
            {
                if (painted[dot]) continue;
                var (x, y) = (dot % width, dot / width);
                var beside = x > 0 && painted[dot - 1] ? dot - 1 : x < width - 1 && painted[dot + 1] ? dot + 1
                    : y > 0 && painted[dot - width] ? dot - width : y < height - 1 && painted[dot + width] ? dot + width : -1;
                if (beside < 0) continue;
                sheet.AsSpan(At(beside), 3).CopyTo(sheet.AsSpan(At(dot)));
                sheet[At(dot) + 3] = step == 0 ? (byte)255 : (byte)0;
                fresh.Add(dot);
            }
            foreach (var dot in fresh) painted[dot] = true;
            fresh.Clear();
        }

        int At(int dot) => ((top + dot / width) * Side + left + dot % width) * 4;
    }

    internal static ImageTexture Texture(byte[] sheet)
    {
        using var image = Image.CreateFromData(Side, Side, false, Image.Format.Rgba8, sheet);
        image.GenerateMipmaps();
        return NativeHold.Keep(ImageTexture.CreateFromImage(image));
    }
}
