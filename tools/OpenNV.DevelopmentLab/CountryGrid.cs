using System.Collections.Concurrent;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Formats.SpeedTree;

/// <summary>
/// Goes over every square of every land and every room of a game: is there ground, and can everything that stands there be shown, with each of
/// its pictures? Draws one map for each land and one for all rooms, a block for each square, and names what is wrong and where.
/// </summary>
internal sealed class CountryGrid(FalloutPluginStack records, Func<string, byte[]?> read, Func<string, bool> exists)
{
    // What a square is, from best to worst. The numbers are the colours of the map.
    private enum State : byte { Outside, Bare, Whole, Doubled, Unpainted, Missing }
    private static readonly byte[] Colours = Palette([0, 0, 0], [40, 44, 52], [58, 150, 84], [70, 120, 200], [230, 190, 60], [215, 55, 50]);

    private sealed record Square(State State, int Things, IReadOnlyList<string> Faults);

    private readonly ConcurrentDictionary<string, Lazy<(State State, string? Fault)>> _models = new(StringComparer.OrdinalIgnoreCase);

    internal static int Run(FalloutPluginStack records, Func<string, byte[]?> read, Func<string, bool> exists, string folder)
    {
        Directory.CreateDirectory(folder);
        return new CountryGrid(records, read, exists).Draw(folder);
    }

    private int Draw(string folder)
    {
        var failures = 0;
        foreach (var world in records.EffectiveRecords("WRLD").ToArray())
        {
            var cells = FalloutExteriorGrid.Extent(records, world.FormKey);
            if (cells.Count == 0) continue;
            var roaming = Roaming(world.FormKey);
            var squares = new ConcurrentDictionary<(int X, int Y), Square>();
            Parallel.ForEach(cells, at => squares[at] = Look(FalloutExteriorGrid.CellAt(records, world.FormKey, at)!.Value, roaming[at], land: true));
            var (left, top) = (cells.Min(at => at.X), cells.Max(at => at.Y));
            failures += Report(folder, Name(world), squares.Select(pair => ((pair.Key.X - left, top - pair.Key.Y), $"{pair.Key.X},{pair.Key.Y}", pair.Value)).ToArray());
        }
        var rooms = records.EffectiveRecords("CELL").Where(cell => FalloutCellSceneReader.ParentWorldspace(cell) is null).OrderBy(Name, StringComparer.OrdinalIgnoreCase).ToArray();
        var looked = new Square[rooms.Length];
        var wide = (int)Math.Ceiling(Math.Sqrt(rooms.Length));
        Parallel.For(0, rooms.Length, index => looked[index] = Look(rooms[index].FormKey, [], land: false));
        failures += Report(folder, "rooms", [.. looked.Select((square, index) => ((index % wide, index / wide), Name(rooms[index]), square))]);
        return failures == 0 ? 0 : 1;
    }

    /// <summary>What belongs to a land as a whole, by the square it stands in.</summary>
    private ILookup<(int X, int Y), (FalloutPlacedReference, FalloutBaseObjectDefinition)> Roaming(FalloutFormKey world)
    {
        var scenes = records.EffectiveRecords("CELL").Where(cell => (cell.Flags & 0x400) != 0 && FalloutCellSceneReader.ParentWorldspace(cell) == world)
            .Select(cell => FalloutCellSceneReader.Read(records, cell.FormKey));
        return scenes.SelectMany(scene => scene.References.Select(reference => (reference, scene.BaseObjects[reference.Base])))
            .ToLookup(row => ((int)MathF.Floor(row.reference.Position[0] / 4096), (int)MathF.Floor(row.reference.Position[1] / 4096)));
    }

    private Square Look(FalloutFormKey cell, IEnumerable<(FalloutPlacedReference Reference, FalloutBaseObjectDefinition Base)> roaming, bool land)
    {
        var faults = new List<string>();
        var state = State.Bare;
        var things = 0;
        void Note(State found, string? fault)
        {
            if (found > state) state = found;
            if (fault is not null) faults.Add(fault);
        }
        try
        {
            var scene = FalloutCellSceneReader.Read(records, cell);
            if (land && FalloutLandscapeTransportResolver.ResolveCell(records, scene.Cell, cell) is { } ground)
            {
                Note(State.Whole, null);
                foreach (var texture in ground.Textures.Values) if (!exists(texture.DiffusePath)) Note(State.Unpainted, "ground without its picture " + texture.DiffusePath);
            }
            var standing = new HashSet<(FalloutFormKey, float, float, float, float, float, float)>();
            foreach (var (reference, known) in scene.References.Select(reference => (reference, scene.BaseObjects[reference.Base])).Concat(roaming))
            {
                if (known.ModelPath is not { } model) continue;
                things++;
                var (found, fault) = _models.GetOrAdd(model, path => new(() => Model(path))).Value;
                Note(found, fault);
                float[] at = [.. reference.Position, .. reference.RotationRadians];
                // Two of the same thing in exactly the same place flicker through each other.
                if (known.Signature is "STAT" or "SCOL" && reference.EnableParent is null && (reference.Flags & 0x800) == 0 &&
                    !standing.Add((reference.Base, at[0], at[1], at[2], at[3], at[4], at[5]))) Note(State.Doubled, $"twice in one place: {model} {reference.FormKey}");
            }
        }
        catch (Exception error) { Note(State.Missing, error.GetType().Name + " " + error.Message); }
        return new(state, things, faults);
    }

    private (State, string?) Model(string path)
    {
        try
        {
            if (read(path) is not { } bytes) return (State.Missing, "no model " + path);
            if (path.EndsWith(".spt", StringComparison.OrdinalIgnoreCase))
            {
                _ = FalloutSpeedTreeFile.Read(bytes);
                return (State.Whole, null);
            }
            var file = FalloutNifFile.Read(bytes);
            var absent = Enumerable.Range(0, file.Blocks.Count).Where(index => file.Blocks[index].TypeName is "BSShaderTextureSet" or "BSShaderNoLightingProperty")
                .SelectMany(index => file.ReadObject(index) switch
                {
                    FalloutNifShaderTextureSet set => set.Textures.Take(2),
                    FalloutNifNoLightingProperty plain => [plain.FileName],
                    _ => [],
                })
                .Where(picture => picture.Length != 0).Select(FalloutNifSurfaceInputs.TexturePath).Where(picture => !exists(picture)).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
            return absent.Length == 0 ? (State.Whole, null) : (State.Unpainted, $"{path} without {string.Join(", ", absent)}");
        }
        catch (Exception error) { return (State.Missing, $"{path}: {error.Message}"); }
    }

    private static int Report(string folder, string name, ((int X, int Y) At, string Name, Square Square)[] squares)
    {
        const int block = 6;
        int width = (squares.Max(row => row.At.X) + 1) * block, height = (squares.Max(row => row.At.Y) + 1) * block;
        var picture = new byte[width * height];
        foreach (var (at, _, square) in squares)
            for (var y = 0; y < block - 1; y++) Array.Fill(picture, (byte)square.State, (at.Y * block + y) * width + at.X * block, block - 1);
        ClassicInventoryPng.Write(Path.Combine(folder, name + ".png"), new(0, 0, 0, 0, 0, 0, (ushort)width, (ushort)height, 0, 0, picture), Colours);
        var states = squares.GroupBy(row => row.Square.State).OrderBy(group => group.Key).Select(group => $"{group.Key}={group.Count()}");
        Console.WriteLine($"{name}: squares={squares.Length} things={squares.Sum(row => row.Square.Things)} {string.Join(' ', states)}");
        foreach (var fault in squares.SelectMany(row => row.Square.Faults.Distinct().Select(fault => (fault, row.Name))).GroupBy(row => row.fault).OrderByDescending(group => group.Count()))
            Console.WriteLine($"  {fault.Count()}x {fault.Key} @ {string.Join(' ', fault.Take(4).Select(row => row.Name))}");
        return squares.Count(row => row.Square.State > State.Doubled);
    }

    private static string Name(FalloutPluginRecord record) =>
        record.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID").Data is { IsEmpty: false } name ? FalloutDialogueTopic.Text(name.Span) : record.FormKey.ToString().Replace(':', '-');

    // The writer takes colours of six bits.
    private static byte[] Palette(params byte[][] colours)
    {
        var palette = new byte[768];
        for (var at = 0; at < colours.Length * 3; at++) palette[at] = (byte)(colours[at / 3][at % 3] / 4);
        return palette;
    }
}
