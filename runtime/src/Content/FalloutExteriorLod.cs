using System.Buffers.Binary;
using System.Globalization;
using System.Text.RegularExpressions;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutLodBlock(int Level, int X, int Y, string Terrain, string? Objects)
{
    // Where it lies tells it apart; the names of its files need not be gone through for that.
    public override int GetHashCode() => HashCode.Combine(Level, X, Y);
    internal float Distance(float x, float y) => Math.Max(
        Math.Max(X * 4096f - x, x - (X + Level) * 4096f),
        Math.Max(Y * 4096f - y, y - (Y + Level) * 4096f));
    internal bool Contains(FalloutLodBlock other) => other.X >= X && other.Y >= Y &&
        other.X + other.Level <= X + Level && other.Y + other.Level <= Y + Level;
}

/// <summary>
/// The tiles that a world's distant land was shipped in. Four tiles together show what one tile of twice their width shows.
/// Only the files say where the tiles begin and which there are; a world need not begin at a corner of the map.
/// </summary>
internal sealed class FalloutExteriorLod
{
    // A first look has the finest tiles as far as their own width goes this many times.
    private const float FineWidths = 4;
    private readonly FalloutLodBlock[] _roots;
    private readonly Dictionary<FalloutLodBlock, FalloutLodBlock[]> _children = [];
    internal IReadOnlyList<FalloutLodBlock> Blocks { get; }
    /// <summary>The whole world in the best tiles there are of it.</summary>
    internal IReadOnlyList<FalloutLodBlock> Finest { get; }
    /// <summary>From one corner of the land to the opposite one.</summary>
    internal float Span { get; }

    /// <summary>Whether this is the land after its bomb went off. A few tiles were shipped twice for that.</summary>
    internal bool InRuins { get; }

    internal FalloutExteriorLod(string worldName, IReadOnlyList<string> resources, bool inRuins = false)
    {
        var pattern = new Regex("^" + Regex.Escape(worldName) + @"\.level(\d+)\.x(-?\d+)\.y(-?\d+)(\.postapocalypse)?\.nif$", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
        InRuins = inRuins;
        var terrain = new Dictionary<(int Level, int X, int Y), string>();
        var objects = new Dictionary<(int Level, int X, int Y), string>();
        var ruins = new Dictionary<(int Level, int X, int Y), string>();
        foreach (var source in resources)
        {
            var path = source.Replace('/', '\\');
            var match = pattern.Match(path[(path.LastIndexOf('\\') + 1)..]);
            if (!match.Success) continue;
            var level = int.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture);
            var x = int.Parse(match.Groups[2].Value, CultureInfo.InvariantCulture);
            var y = int.Parse(match.Groups[3].Value, CultureInfo.InvariantCulture);
            if (level < 1 || (level & (level - 1)) != 0) throw new InvalidDataException("LOD level must be a power-of-two cell span.");
            var target = match.Groups[4].Success ? ruins : path.Contains("\\blocks\\", StringComparison.OrdinalIgnoreCase) ? objects : terrain;
            if (!target.TryAdd((level, x, y), source)) throw new InvalidDataException("Duplicate winning LOD block.");
        }
        if (inRuins) foreach (var (place, ruin) in ruins) objects[place] = ruin;
        Blocks = terrain.Select(pair => new FalloutLodBlock(pair.Key.Level, pair.Key.X, pair.Key.Y, pair.Value,
            objects.GetValueOrDefault(pair.Key))).OrderByDescending(block => block.Level).ThenBy(block => block.X).ThenBy(block => block.Y).ToArray();
        _roots = Blocks.Where(block => !Blocks.Any(parent => parent.Level > block.Level && parent.Contains(block))).ToArray();
        var byPlace = Blocks.ToDictionary(block => (block.Level, block.X, block.Y));
        foreach (var parent in Blocks)
        {
            // Where the finer tiles leave a quarter out, the coarser one stays. Nothing is made up for the hole.
            var half = parent.Level / 2;
            var children = new List<FalloutLodBlock>();
            foreach (var (x, y) in new[] { (0, 0), (half, 0), (0, half), (half, half) })
                if (byPlace.TryGetValue((half, parent.X + x, parent.Y + y), out var child)) children.Add(child);
            if (children.Count == 4) _children.Add(parent, [.. children]);
        }
        Finest = Split(_ => true);
        if (Blocks.Count == 0) return;
        float wide = Blocks.Max(block => block.X + block.Level) - Blocks.Min(block => block.X), deep = Blocks.Max(block => block.Y + block.Level) - Blocks.Min(block => block.Y);
        Span = MathF.Sqrt(wide * wide + deep * deep) * 4096;
    }

    /// <summary>The whole world as somebody arriving here should see it first: fine nearby and coarse towards the horizon.</summary>
    internal IReadOnlyList<FalloutLodBlock> FirstView(float x, float y)
    {
        if (!float.IsFinite(x) || !float.IsFinite(y)) throw new ArgumentOutOfRangeException(nameof(x));
        return Split(block => block.Distance(x, y) < block.Level * .5f * FineWidths * 4096);
    }

    private List<FalloutLodBlock> Split(Func<FalloutLodBlock, bool> closer)
    {
        var tiles = new List<FalloutLodBlock>();
        foreach (var root in _roots) Visit(root);
        return tiles;
        void Visit(FalloutLodBlock block)
        {
            if (_children.TryGetValue(block, out var children) && closer(block)) foreach (var child in children) Visit(child);
            else tiles.Add(block);
        }
    }

    /// <summary>
    /// The loaded tiles that show the wanted ones best, and whether they leave no hole. A coarse tile stands until every finer one
    /// under it is there: two tiles never lie over each other, and what is seen never gets less.
    /// </summary>
    internal (IReadOnlyList<FalloutLodBlock> Tiles, bool Whole) Cover(IReadOnlyList<FalloutLodBlock> wanted, Func<FalloutLodBlock, bool> loaded)
    {
        var asked = wanted.ToHashSet();
        var tiles = new List<FalloutLodBlock>();
        var whole = wanted.Count != 0;
        foreach (var root in _roots) whole &= Visit(root, false);
        return (tiles, whole);
        bool Visit(FalloutLodBlock block, bool inside)
        {
            inside |= asked.Contains(block);
            if (inside && loaded(block))
            {
                tiles.Add(block);
                return true;
            }
            var finer = tiles.Count;
            var held = !inside;
            if (_children.TryGetValue(block, out var children))
            {
                held = true;
                foreach (var child in children) held &= Visit(child, inside);
            }
            if (held || !loaded(block)) return held;
            tiles.RemoveRange(finer, tiles.Count - finer);
            tiles.Add(block);
            return true;
        }
    }

    /// <summary>The world whose distant land is seen from this one, which may be this one itself, and what its files are called.</summary>
    internal static (FalloutFormKey World, string Name) Shown(FalloutPluginStack records, FalloutFormKey world)
    {
        var seen = new HashSet<FalloutFormKey>();
        while (seen.Add(world))
        {
            var record = records.GetEffective(world);
            if (record.Signature != "WRLD") throw new InvalidDataException("LOD owner must be WRLD.");
            var fields = record.ReadSubrecords().ToArray();
            var flags = fields.SingleOrDefault(field => field.Signature == "PNAM").Data;
            if (!flags.IsEmpty && flags.Length != 2) throw new InvalidDataException("WRLD parent flags require two bytes.");
            var parent = fields.SingleOrDefault(field => field.Signature == "WNAM").Data;
            if (!parent.IsEmpty && flags.Length == 2 && (BinaryPrimitives.ReadUInt16LittleEndian(flags.Span) & 2) != 0)
            {
                if (parent.Length != 4) throw new InvalidDataException("WRLD LOD parent requires a FormID.");
                world = record.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(parent.Span));
                continue;
            }
            return (world, FalloutDialogueTopic.Text(fields.Single(field => field.Signature == "EDID").Data.Span));
        }
        throw new InvalidDataException("WRLD LOD inheritance cycle.");
    }
}
