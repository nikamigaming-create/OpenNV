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
    Expect(mission.Head is { Texts: "speech.txt", MostPlayers: 6, Seats: [{ Name: "Us", Control: 2 }] }, "what a mission says of itself");
    Expect(mission.Zones is [{ Name: "Yard", From.X: 1, To.Z: 6, Sound: 3 }], "a zone");
    Expect(mission.Players is [{ Name: "Us", Control: TacticsControl.Human, Team: 1, First: { Slot: 2, Use: 1 } }] && mission.Entities[0].Use == 1, "a player and the first of its people");
    Expect(mission.Teams.Count == 9 && mission.Alliances[0, 1] == -10 && mission.Alliances[1, 0] == 0, "a dislike that is not mutual");
    Expect(mission.Speeches is [{ InWindow: true, Event: "Said", Lines: [{ Key: "K1", Event: "Greeted" }] }], "a speech with one line");
    Expect(mission.Marks is [{ X: 7, Y: 8, Text: "K2" }], "a mark on the small map");
    Expect(mission.Triggers is [{ Again: true, Conditions: [{ Name: "Quantity - Player" }], Actions: [{ Name: "Wait" } wait] }] && wait.Fields.Whole("Duration (secs)") == 4, "a trigger");
    Expect(mission.Rules is { FromHour: 9, Music: "music/a.mp3", ForgetsTriggers: true, IsBunker: false, AllowsVehicles: true, Sounds: [{ Time: TacticsTimeOfDay.Night, Except: true }] }, "the rules of a mission");
    Refused(() => TacticsMission.Read(MissionFile(far: 7), "tile larger than its box"));
    Refused(() => TacticsMission.Read(MissionFile(far: 6, afterwards: 1), "something unknown at its end"));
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

static byte[] MissionFile(int far, byte afterwards = 0)
{
    var whole = Bytes(file =>
    {
        WriteHead(file);
        WriteMap(file, far);
        file.Write(0);
        file.Write(1);
        WriteEntities(file);
        WriteSides(file);
        WriteSpeeches(file);
        WriteTriggers(file);
        WriteRules(file);
        file.Write((byte)0);
        file.Write(afterwards);
    });
    var packed = new MemoryStream();
    using (var zlib = new ZLibStream(packed, CompressionLevel.Fastest, leaveOpen: true)) zlib.Write(whole);
    return Bytes(file => { file.Write("<world>\069\0"u8); file.Write(whole.Length); file.Write(whole.Length); file.Write(packed.ToArray()); });
}

static void WriteText(BinaryWriter file, string text)
{
    file.Write(text.Length);
    file.Write(Encoding.Latin1.GetBytes(text));
}

static void WriteField(BinaryWriter file, string name, int kind, byte[] value)
{
    WriteText(file, name);
    file.Write(kind);
    file.Write(value.Length);
    file.Write(value);
}

static byte[] TextValue(string text) => Bytes(file => WriteText(file, text));

static void WriteHead(BinaryWriter file)
{
    file.Write("<mph>\08\0"u8);
    file.Write(1);
    WriteText(file, "Ours");
    foreach (var number in new[] { 1, 1, 1 }) file.Write(number);
    WriteText(file, "Us");
    foreach (var number in new[] { 1, 1, 1, 1, 1, 2, 0, 6 }) file.Write(number);
    foreach (var text in new[] { "speech.txt", "a_name", "", "" }) WriteText(file, text);
    file.Write([0, 0, 1, 1]);
}

static void WriteMap(BinaryWriter file, int far)
{
    file.Write("<mapManager>\050\0"u8);
    for (var number = 0; number < 9 + 6; number++) file.Write(0);
    file.Write(2);
    file.Write(0);
    WriteText(file, "a.til");
    file.Write("<tile>\010\0"u8);
    file.Write([6, 1, 6]);
    for (var number = 0; number < 4; number++) file.Write(0);
    file.Write([1, 2, 0, 0]);
    foreach (var number in new[] { 0, 0, 0, 0, 256, 256, 256, 1 }) file.Write(number);
    file.Write("<region>\08\0"u8);
    foreach (var number in new[] { 1, 1 | 1 << 20, 10, 127, 20, 10 + far, 128, 26, 0, 0, 0, 0, 0, 0, 0 }) file.Write(number);
}

static void WriteEntities(BinaryWriter file)
{
    file.Write("<entity_file>\03\0"u8);
    file.Write(1);
    WriteText(file, "SpawnPoint");
    foreach (var number in new ushort[] { 4, 1, 3, 3, 0, 0xffff, 0, 1, 0 }) file.Write(number);
    file.Write("<esh>\01\0"u8);
    file.Write(1);
    WriteField(file, "Player Index", 3, BitConverter.GetBytes(1));
    foreach (var number in new ushort[] { 0, 1, 0xffff }) file.Write(number);
}

// One zone, one player and nine teams, of which the first hates the second.
static void WriteSides(BinaryWriter file)
{
    file.Write(1);
    file.Write("<world_zone>\02\0"u8);
    file.Write(new byte[12]);
    WriteText(file, "Yard");
    foreach (var number in new[] { 1f, 2, 3, 4, 5, 6 }) file.Write(number);
    file.Write((byte)3);
    file.Write(1);
    file.Write("<Player>\08\0"u8);
    WriteText(file, "Us");
    file.Write(2);
    file.Write(new byte[16]);
    file.Write([2, 0, 1, 0]);
    for (var squad = 0; squad < 5; squad++) file.Write("<Group Header>\03\0\0\0\0\0"u8);
    file.Write(new byte[29]);
    file.Write("<PInfoH>\01\0"u8);
    file.Write(new byte[13]);
    file.Write(1);
    file.Write(new byte[42]);
    for (var team = 0; team < 9; team++)
    {
        file.Write("<Team>\02\0"u8);
        WriteText(file, "Team " + team);
        file.Write((byte)1);
        file.Write(0);
    }
    file.Write("timerTableHeader\02\0"u8);
    file.Write(new byte[20]);
    file.Write("varTableHeader\01\0"u8);
    file.Write(new byte[8]);
}

static void WriteAlliances(BinaryWriter file)
{
    var feelings = new byte[81];
    feelings[1] = unchecked((byte)-10);
    file.Write(feelings);
}

static void WriteSpeeches(BinaryWriter file)
{
    WriteAlliances(file);
    file.Write("<speechList>\01\0"u8);
    file.Write(1);
    file.Write("<speech_node>\03\0"u8);
    file.Write((byte)1);
    WriteText(file, "Hello");
    WriteText(file, "K1");
    WriteText(file, "Greeted");
    for (var line = 1; line < 6; line++) { WriteText(file, ""); WriteText(file, ""); }
    WriteText(file, "Said");
    WriteAlliances(file);
    file.Write(1);
    file.Write("<mnob>\02\0"u8);
    file.Write(7);
    file.Write(8);
    WriteText(file, "K2");
    foreach (var number in new[] { 1, 0, 0 }) file.Write(number);
}

static void WriteTriggers(BinaryWriter file)
{
    file.Write("<TriggerManager>\01\0"u8);
    file.Write(1);
    file.Write("<Trigger>\04\0"u8);
    WriteText(file, "Begin");
    file.Write(1f);
    file.Write([0, 0, 0, 0, 0, 1]);
    file.Write(1);
    WriteText(file, "Wait");
    file.Write("<esh>\01\0"u8);
    file.Write(1);
    WriteField(file, "Duration (secs)", 3, BitConverter.GetBytes(4));
    file.Write(1);
    WriteText(file, "Quantity - Player");
    file.Write("<esh>\01\0"u8);
    file.Write(3);
    WriteField(file, "Player", 17, [1, 1]);
    WriteField(file, "has", 18, [2, 3, 0, 3, 0]);
    WriteField(file, "type", 20, [.. TextValue("Alive"), .. TextValue("smallGuns")]);
}

static void WriteRules(BinaryWriter file)
{
    file.Write((byte)1);
    file.Write(9);
    file.Write(1);
    file.Write("<ambientSound>\03\0"u8);
    WriteText(file, "wind");
    file.Write(5000);
    file.Write((byte)1);
    file.Write(1);
    WriteText(file, "sound/wind.wav");
    file.Write((byte)0);
    foreach (var number in new[] { 0, 0, 0, 5, 25, 100 }) file.Write(number);
    file.Write(0f);
    file.Write(0f);
    file.Write((byte)1);
    foreach (var number in new[] { 20, 120, 4 }) file.Write(number);
    file.Write(new byte[17]);
    file.Write((byte)1);
    WriteText(file, "Yard");
    file.Write(0);
    file.Write(0);
    WriteText(file, "music/a.mp3");
    file.Write(0);
    file.Write([1, 0, 1]);
    file.Write(new byte[8 + 24]);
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
    OwnedContent.Check(install);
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
