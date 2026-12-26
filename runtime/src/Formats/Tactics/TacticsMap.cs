namespace OpenNV.Runtime.Formats.Tactics;

/// <summary>A tile standing in a mission: which one, and its nearest lower and farthest upper corner.</summary>
internal readonly record struct TacticsPlacement(int Tile, TacticsTraits Traits, TacticsPoint From, TacticsPoint To, ushort Group);

/// <summary>The light over a whole mission.</summary>
/// <param name="First">Two colours of red, green and blue. Which of them is the light and which the shadow is not known yet.</param>
/// <param name="Along">The way the light goes.</param>
internal readonly record struct TacticsShine(TacticsTriple First, TacticsTriple Second, TacticsTriple Along)
{
    internal static TacticsShine Read(TacticsReader reader) => new(reader.Triple(), reader.Triple(), reader.Triple());
}

/// <summary>The scenery of a mission: every tile it knows and every place where one stands.</summary>
/// <param name="From">The nearest lower corner of the part of the space that is in use.</param>
/// <param name="To">Its farthest upper corner.</param>
internal sealed record TacticsMap(TacticsPoint From, TacticsPoint To, IReadOnlyList<string> Names, IReadOnlyList<TacticsTileShape> Shapes, TacticsPoint Size, IReadOnlyList<TacticsPlacement> Placements, TacticsShine Shine)
{
    private const int RegionSide = 256, PlacementBytes = 56;

    internal static TacticsMap Read(TacticsReader reader)
    {
        if (reader.Part("<mapManager>") != 50) throw reader.Wrong("the map has an unknown version");
        var shine = TacticsShine.Read(reader);
        var (from, to) = (reader.Point(), reader.Point());
        var names = new string[reader.Count(4)];
        for (var tile = 0; tile < names.Length; tile++) names[tile] = reader.Text();
        // The first name is empty and stands for no tile at all.
        var shapes = new TacticsTileShape[names.Length];
        for (var tile = 1; tile < shapes.Length; tile++) shapes[tile] = TacticsTileShape.Read(reader);
        // The number that the next thing put into the map would get.
        reader.Int();
        if (reader.Point() != default) throw reader.Wrong("the map does not begin at nothing");
        var size = reader.Point();
        var regions = reader.Int();
        if (regions != size.X / RegionSide * (size.Z / RegionSide)) throw reader.Wrong("the regions do not cover the map");
        var placements = new List<TacticsPlacement>();
        for (var region = 0; region < regions; region++) ReadRegion(reader, shapes, placements);
        return new(from, to, names, shapes, size, placements, shine);
    }

    private static void ReadRegion(TacticsReader reader, TacticsTileShape[] shapes, List<TacticsPlacement> placements)
    {
        if (reader.Part("<region>") != 8) throw reader.Wrong("the region has an unknown version");
        var count = reader.Count(PlacementBytes);
        for (var number = 0; number < count; number++)
        {
            var tile = reader.Int();
            var (from, to) = (reader.Point(), reader.Point());
            // The outline of its picture is also known from the shape.
            for (var side = 0; side < 4; side++) reader.Int();
            var group = (ushort)reader.Int();
            reader.Int();
            reader.Int();
            var placed = new TacticsPlacement(tile & 0xffff, (TacticsTraits)(tile >> 16), from, to, group);
            if (placed.Tile >= shapes.Length) throw reader.Wrong("an unknown tile stands in the map");
            if (to - from != shapes[placed.Tile].Size) throw reader.Wrong("a tile does not fill its place");
            placements.Add(placed);
        }
    }
}
