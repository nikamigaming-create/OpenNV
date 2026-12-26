using OpenNV.Runtime.Content;

internal static class ExteriorLodProbe
{
    internal static void Run()
    {
        var payloads = new RuntimeLiveContentSource.SourcePayloadCache(8);
        var reads = 0;
        byte[] Read(string key)
        {
            ++reads;
            return new byte[4];
        }
        var first = payloads.GetOrAdd("first", Read);
        _ = payloads.GetOrAdd("second", Read);
        if (!ReferenceEquals(first, payloads.GetOrAdd("FIRST", Read))) throw new InvalidOperationException("Owned byte cache lost source case folding or reuse.");
        _ = payloads.GetOrAdd("third", Read);
        _ = payloads.GetOrAdd("first", Read);
        if (reads != 3 || payloads.Bytes > 8) throw new InvalidOperationException("Owned byte cache evicted the recently used payload or exceeded its budget.");
        _ = payloads.GetOrAdd("second", Read);
        if (reads != 4 || payloads.Bytes != 8 || first.Length != 4) throw new InvalidOperationException("Owned cache eviction invalidated a live reader or did not reread an evicted source.");
        _ = payloads.GetOrAdd("large", _ => new byte[16]);
        if (payloads.Bytes > 8) throw new InvalidOperationException("Oversized source bypass did not respect the cache budget.");
        const string world = "OffsetWorld";
        static string Path(int level, int x, int y, bool objects = false) =>
            $"meshes/landscape/lod/{world}/{(objects ? "blocks/" : "")}{world}.level{level}.x{x}.y{y}.nif";
        string[] paths = [Path(8, -2, -1), Path(4, -2, -1), Path(4, 2, -1), Path(4, -2, 3), Path(4, 2, 3), Path(4, -2, -1, true)];
        var empty = new FalloutExteriorLod(world, []);
        if (empty.Blocks.Count != 0 || empty.FirstView(0, 0).Count != 0 || empty.Finest.Count != 0 || empty.Cover([], _ => true) is not { Tiles.Count: 0, Whole: false })
            throw new InvalidOperationException("A source world without distant terrain created substitute LOD coverage.");
        var lod = new FalloutExteriorLod(world, paths);
        var fine = lod.Finest;
        var coarse = lod.Blocks.Single(block => block.Level == 8);
        if (fine.Count != 4 || fine.Any(block => block.Level != 4) || fine.Single(block => block.Objects is not null).X != -2)
            throw new InvalidOperationException("LOD lost a nonzero origin or its object companion.");
        if (!lod.FirstView(0, 0).ToHashSet().SetEquals(fine) || lod.FirstView(1000000, 0) is not [{ Level: 8 }])
            throw new InvalidOperationException("The first view of a world is not fine nearby and whole far away.");
        if (MathF.Abs(lod.Span - MathF.Sqrt(2) * 8 * 4096) > 1) throw new InvalidOperationException("The land's extent does not follow its tiles.");
        // The coarse tile stands until the last of the finer ones is there, and nothing ever lies twice.
        var loaded = new HashSet<FalloutLodBlock> { coarse };
        foreach (var block in fine)
        {
            if (lod.Cover(fine, loaded.Contains) is not { Tiles: [{ Level: 8 }], Whole: true })
                throw new InvalidOperationException("An incremental LOD upload removed a still-needed quadrant.");
            loaded.Add(block);
        }
        if (lod.Cover(fine, loaded.Contains) is not { Tiles.Count: 4, Whole: true } || lod.Cover([coarse], fine.Contains) is not { Tiles.Count: 4, Whole: true })
            throw new InvalidOperationException("Finer coverage did not take over from its coarse parent.");
        if (lod.Cover(fine, block => block != coarse && block != fine[0]) is not { Tiles.Count: 3, Whole: false })
            throw new InvalidOperationException("A missing tile was not reported as a hole, or took its loaded neighbours with it.");
        // Where a tile was shipped a second time for after the bomb, that one stands there then, and only then.
        var ruin = Path(4, -2, -1, true).Replace(".nif", ".PostApocalypse.NIF", StringComparison.Ordinal);
        if (new FalloutExteriorLod(world, [.. paths, ruin]).Finest.Single(block => block.Objects is not null).Objects != Path(4, -2, -1, true) ||
            new FalloutExteriorLod(world, [.. paths, ruin], inRuins: true).Finest.Single(block => block.Objects is not null).Objects != ruin)
            throw new InvalidOperationException("The land after the bomb looks as it did before, or the other way round.");
        var partial = new FalloutExteriorLod(world, paths.Where(path => path != Path(4, 2, 3)).ToArray());
        if (partial.Finest is not [{ Level: 8 }]) throw new InvalidOperationException("Incomplete finer coverage erased the source parent.");
        // A larger world: every place is covered exactly once whatever has been loaded so far.
        var wide = new FalloutExteriorLod(world, [.. from level in new[] { 16, 8, 4 } from x in Enumerable.Range(0, 32 / level) from y in Enumerable.Range(0, 32 / level) select Path(level, x * level, y * level)]);
        var random = new Random(7);
        for (var round = 0; round < 200; round++)
        {
            var there = wide.Blocks.Where(block => block.Level == 16 || random.Next(3) != 0).ToHashSet();
            var view = wide.FirstView(random.Next(-50000, 180000), random.Next(-50000, 180000));
            foreach (var wanted in new[] { view, wide.Finest })
            {
                var (tiles, whole) = wide.Cover(wanted, there.Contains);
                if (!whole || tiles.Sum(tile => tile.Level * tile.Level) != 32 * 32 || tiles.Any(tile => !there.Contains(tile)) ||
                    tiles.Any(tile => tiles.Any(other => other.Level > tile.Level && other.Contains(tile))))
                    throw new InvalidOperationException("Distant tiles overlap or leave a hole.");
            }
        }
        Console.WriteLine("OPENNV_EXTERIOR_LOD_CONTRACT_PASS offsetOrigin=true completeCover=true finestStays=true noAncestorOverlap=true pixels=unverified");
    }
}
