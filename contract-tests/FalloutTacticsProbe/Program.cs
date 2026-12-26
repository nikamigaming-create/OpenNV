using System.IO.Compression;
using System.Text;
using OpenNV.Runtime.Formats.Tactics;

// Without arguments: reads small files made here. With the folder of an installed game: reads every tile, picture and mission in it.
Written();
if (args.Length > 0) Owned(args[0]);
Console.WriteLine("ok FalloutTacticsProbe");

static void Written()
{
    var tile = TacticsTile.Read(TileFile(run: 2), "written tile");
    Expect(tile.Shape.Size == new TacticsPoint(6, 1, 6), "the box of a tile");
    Expect(tile.Picture.Rgba.AsSpan().SequenceEqual((ReadOnlySpan<byte>)[0, 0, 0, 0, 30, 20, 10, 255, 60, 50, 40, 128, 30, 20, 10, 7]), "all four kinds of dots");
    Refused(() => TacticsTile.Read(TileFile(run: 3), "long run"));
    var spriteFile = new TacticsReader(SpriteFile(frames: 2), "written sprite");
    var sprite = TacticsSprite.Read(spriteFile);
    Expect(sprite is { Size: { X: 3, Y: 9, Z: 3 }, FootX: 20, FootY: 30, Sequences: [{ Name: "Go", Animation: 0, Frames: [1, 0] }] }, "what a sprite does");
    var pictures = TacticsSprite.ReadPictures(spriteFile, sprite.Animations[0]);
    Expect(pictures is [[null, { Left: 12, Top: 23 } layer, null, null], [null, null, null, null]] && layer.Picture.Rgba.AsSpan().SequenceEqual((ReadOnlySpan<byte>)[30, 20, 10, 255, 0, 0, 0, 0]), "a layer without its shadow");
    Refused(() => TacticsSprite.Read(new(SpriteFile(frames: 1000), "too many frames")));
    var mission = TacticsMission.Read(MissionFile(far: 6), "written mission");
    Expect(mission.Map.Placements is [{ Tile: 1, Traits: TacticsTraits.Climbable, From: { X: 10, Y: 127, Z: 20 } }], "the one tile of a mission");
    Expect(mission.Entities is [{ Slot: 2, Kind: "SpawnPoint" } start] && start.Int("Player Index") == 1, "the one entity of a mission, in the second slot");
    Refused(() => TacticsMission.Read(MissionFile(far: 7), "tile larger than its box"));
}

static byte[] TileFile(int run) => Bytes(file =>
{
    file.Write("<tile>\09\0"u8);
    file.Write([6, 1, 6]);
    foreach (var number in new[] { 0, 0, 2, 2 }) file.Write(number);
    file.Write([1, 2, 0]);
    file.Write("<tiledata>\01\0"u8);
    file.Write(1);
    file.Write("<zar>\04\0"u8);
    file.Write(2);
    file.Write(2);
    file.Write((byte)1);
    file.Write(2);
    file.Write([10, 20, 30, 0, 40, 50, 60, 0]);
    file.Write((byte)0);
    byte[] dots = [1 << 2, 1 << 2 | 1, 0, 1 << 2 | 2, 1, 128, (byte)((run - 1) << 2 | 3), 7];
    file.Write(dots.Length);
    file.Write(dots);
});

// One person who goes one way in two frames, of which only the first has a layer: a dot of skin and a dot of shadow.
static byte[] SpriteFile(int frames)
{
    var pictures = Bytes(file =>
    {
        for (var layer = 0; layer < 4; layer++) { file.Write(1); file.Write([10, 20, 30, 0]); }
        file.Write([0, 0, 1]);
        file.Write(2);
        file.Write(3);
        file.Write("<zar>\04\0"u8);
        file.Write(2);
        file.Write(1);
        file.Write((byte)0);
        file.Write(4);
        file.Write([1 << 2 | 1, 0, 1 << 2 | 3, 90]);
        file.Write(new byte[5]);
    });
    var packed = new MemoryStream();
    using (var zlib = new ZLibStream(packed, CompressionLevel.Fastest, leaveOpen: true)) zlib.Write(pictures);
    byte[] Head(int at) => Bytes(file =>
    {
        file.Write("<sprite>\04\0"u8);
        file.Write([3, 9, 3]);
        file.Write(20);
        file.Write(30);
        file.Write([3, 0, 100]);
        file.Write(1);
        file.Write(3);
        foreach (var step in new short[] { -44, 1, 0 }) file.Write(step);
        for (var step = 0; step < 3; step++) file.Write(0f);
        file.Write(2);
        file.Write("Go"u8);
        file.Write((short)0);
        file.Write(1);
        file.Write("<spranim>\01\0"u8);
        file.Write(at);
        file.Write(4);
        file.Write("Walk"u8);
        file.Write(frames);
        file.Write(1);
        for (var frame = 0; frame < 2; frame++) foreach (var side in new[] { 10, 20, 14, 24 }) file.Write(side);
    });
    return Bytes(file => { file.Write(Head(Head(0).Length)); file.Write("<spranim_img>\02\0"u8); file.Write(pictures.Length); file.Write(packed.ToArray()); });
}

static byte[] MissionFile(int far)
{
    var whole = Bytes(file =>
    {
        file.Write("<mapManager>\050\0"u8);
        for (var number = 0; number < 9 + 6; number++) file.Write(0);
        file.Write(2);
        file.Write(0);
        file.Write(5);
        file.Write("a.til"u8);
        file.Write("<tile>\010\0"u8);
        file.Write([6, 1, 6]);
        for (var number = 0; number < 4; number++) file.Write(0);
        file.Write([1, 2, 0, 0]);
        foreach (var number in new[] { 0, 0, 0, 0, 256, 256, 256, 1 }) file.Write(number);
        file.Write("<region>\08\0"u8);
        foreach (var number in new[] { 1, 1 | 1 << 20, 10, 127, 20, 10 + far, 128, 26, 0, 0, 0, 0, 0, 0, 0 }) file.Write(number);
        file.Write("<entity_file>\03\0"u8);
        file.Write(1);
        file.Write(10);
        file.Write("SpawnPoint"u8);
        foreach (var number in new ushort[] { 4, 1, 3, 3, 0, 0xffff, 0, 1, 0 }) file.Write(number);
        file.Write("<esh>\01\0"u8);
        file.Write(1);
        file.Write(12);
        file.Write("Player Index"u8);
        foreach (var number in new[] { 3, 4, 1 }) file.Write(number);
        foreach (var number in new ushort[] { 0, 1, 0xffff }) file.Write(number);
    });
    var packed = new MemoryStream();
    using (var zlib = new ZLibStream(packed, CompressionLevel.Fastest, leaveOpen: true)) zlib.Write(whole);
    return Bytes(file => { file.Write("<world>\069\0"u8); file.Write(whole.Length); file.Write(whole.Length); file.Write(packed.ToArray()); });
}

static byte[] Bytes(Action<BinaryWriter> write)
{
    var stream = new MemoryStream();
    using (var writer = new BinaryWriter(stream, Encoding.Latin1)) write(writer);
    return stream.ToArray();
}

static void Owned(string folder)
{
    using var install = new TacticsInstall(folder);
    var tiles = install.Files(".til").ToArray();
    Parallel.ForEach(tiles, name => TacticsTile.Read(install.Read(name), name));
    var pictures = install.Files(".zar").ToArray();
    foreach (var name in pictures) TacticsPicture.Read(new(install.Read(name), name));
    var sprites = install.Files(".spr").ToArray();
    var painted = 0L;
    // Together the pictures of all sprites are some gigabytes, so only a few sprites are unpacked at a time.
    Parallel.ForEach(sprites, new() { MaxDegreeOfParallelism = 6 }, name =>
    {
        var file = new TacticsReader(install.Read(name), name);
        foreach (var animation in TacticsSprite.Read(file).Animations) Interlocked.Add(ref painted, TacticsSprite.ReadPictures(file, animation).Length);
    });
    var known = tiles.ToHashSet(StringComparer.OrdinalIgnoreCase);
    var (missions, placed, entities) = (0, 0L, 0L);
    Parallel.ForEach(install.Files(".mis").ToArray(), name =>
    {
        var mission = TacticsMission.Read(install.Read(name), name);
        // The game itself names a few tiles that it does not have, but none of them stands anywhere.
        foreach (var number in mission.Map.Placements.Select(standing => standing.Tile).Distinct())
            Expect(known.Contains(mission.Map.Names[number]), $"{mission.Map.Names[number]} stands in {name} and is missing");
        Interlocked.Increment(ref missions);
        Interlocked.Add(ref placed, mission.Map.Placements.Count);
        Interlocked.Add(ref entities, mission.Entities.Count);
    });
    Console.WriteLine($"tiles={tiles.Length} pictures={pictures.Length} sprites={sprites.Length} painted={painted} missions={missions} placed={placed} entities={entities}");
}

static void Refused(Action read)
{
    try { read(); } catch (InvalidDataException) { return; }
    throw new InvalidOperationException("A broken file was read.");
}

static void Expect(bool holds, string what)
{
    if (!holds) throw new InvalidOperationException("Wrong: " + what);
}
