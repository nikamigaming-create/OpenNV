using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>One floor an elevator serves, as the maps themselves declare it.</summary>
internal sealed record ClassicElevatorStop(int Type, int Floor, string Map, int Elevation, int Tile)
{
    /// <summary>The hex in front of the doors where a passenger steps out.</summary>
    internal int Arrival { get; init; } = Tile;
}

/// <summary>
/// Every elevator of an installation. The second campaign marks each floor with an elevator object that names
/// its line and floor. The first marks each floor with a trigger whose program names the line; its floors follow
/// the campaign's own map order and then depth.
/// </summary>
internal sealed class ClassicElevators(ClassicMapCatalog catalog)
{
    internal const int Marker = 0x0200050d, Reach = 5;
    private const ushort Metarule = 0x810b;
    private const int Request = 15;
    private ClassicElevatorStop[]? _stops;

    internal IReadOnlyList<ClassicElevatorStop> Stops => _stops ??= Arrivals((catalog.Campaign == "fallout-1" ? Triggers() : Markers()).ToArray());

    /// <summary>
    /// Where passengers step out is kept in the installed game's own program: for each line up to four floors of
    /// map, elevation and hex. The table is the one place that names the floors of every line the maps declare.
    /// </summary>
    private ClassicElevatorStop[] Arrivals(ClassicElevatorStop[] stops)
    {
        const int floors = 4, line = floors * 3 * sizeof(int);
        if (stops.Length == 0) return stops;
        var program = catalog.Program();
        var wanted = stops.Select(stop => (stop.Type, Map: catalog.MapIndex(stop.Map), stop.Elevation)).ToArray();
        var size = (stops.Max(stop => stop.Type) + 1) * line;
        int? Named(int table, int type, int map, int elevation)
        {
            for (var floor = 0; floor < floors; floor++)
            {
                var row = program.AsSpan(table + type * line + floor * 3 * sizeof(int));
                if (BinaryPrimitives.ReadInt32LittleEndian(row) == map && BinaryPrimitives.ReadInt32LittleEndian(row[4..]) == elevation &&
                    BinaryPrimitives.ReadInt32LittleEndian(row[8..]) is >= 0 and < ClassicHexGrid.Count and var tile) return tile;
            }
            return null;
        }
        for (var table = 0; table + size <= program.Length; table += sizeof(int))
            if (wanted.All(row => Named(table, row.Type, row.Map, row.Elevation) is not null))
                return [.. stops.Select((stop, index) => stop with { Arrival = Named(table, stop.Type, wanted[index].Map, stop.Elevation)!.Value })];
        throw new InvalidDataException("The installed game's program names no floors for its elevators.");
    }

    internal ClassicElevatorStop[] Line(int type) => [.. Stops.Where(row => row.Type == type).OrderBy(row => row.Floor)];

    /// <summary>The line a trigger asks for; an unnamed one is the marker standing beside it.</summary>
    internal ClassicElevatorStop Find(ClassicSpatialSite site, string map, int type) =>
        Stops.Where(row => row.Map == map && row.Elevation == site.Elevation && (type < 0 || row.Type == type) &&
            ClassicHexGrid.Distance(row.Tile, site.Tile) <= Reach).MinBy(row => ClassicHexGrid.Distance(row.Tile, site.Tile))
        ?? throw new NotSupportedException($"No elevator {type} stands beside {map}:{site.Tile}.");

    internal string Panel(int type) => "art/intrface/" + (catalog.Campaign == "fallout-1"
        ? type switch { 0 or 1 => "el_bos", 2 or 3 => "el_mast1", 8 or 9 => "el_vault", _ => "el_mil1" }
        : type switch { 8 or >= 15 and <= 17 => "el_vault", >= 10 and <= 12 => "el_base1", _ => "el_mil1" }) + ".frm";

    private IEnumerable<ClassicElevatorStop> Markers()
    {
        var name = new byte[4];
        BinaryPrimitives.WriteInt32BigEndian(name, Marker);
        var found = new HashSet<(int Type, int Floor)>();
        // Only a map whose bytes mention the marker is worth decoding.
        foreach (var path in catalog.Maps.Where(path => catalog.Read(path, out _).AsSpan().IndexOf(name) >= 0))
            foreach (var row in catalog.Load(path).Objects.TopLevelObjects.Where(row => row.Pid == Marker).OrderBy(row => row.Elevation))
            {
                if (row.InstanceValues.Count < 2 || row.InstanceValues[0] < 0 || row.InstanceValues[1] < 0)
                    throw new InvalidDataException($"Elevator marker {path}:{row.Serial} names no line.");
                // A floor marked twice belongs to its first marker.
                if (found.Add((row.InstanceValues[0], row.InstanceValues[1])))
                    yield return new(row.InstanceValues[0], row.InstanceValues[1], path, row.Elevation, row.Tile);
            }
    }

    private IEnumerable<ClassicElevatorStop> Triggers()
    {
        var sites = new List<(int Type, string Map, ClassicSpatialSite Site)>();
        foreach (var path in catalog.Maps)
        {
            var source = catalog.Read(path, out _);
            foreach (var slot in Fallout1NativeMapReader.Read(source).LiveScripts.Where(slot => slot.ListType == 1))
                if (Asked(slot.ScriptProgramIndex) is { } type) sites.Add((type, path, ClassicSpatialTriggers.Decode(slot, source)));
        }
        return sites.GroupBy(row => row.Type).SelectMany(line => line.OrderBy(row => catalog.MapIndex(row.Map)).ThenBy(row => row.Site.Elevation)
            .Select((row, floor) => new ClassicElevatorStop(line.Key, floor, row.Map, row.Site.Elevation, row.Site.Tile)));
    }

    private readonly Dictionary<int, int?> _asked = [];
    private int? Asked(int script)
    {
        if (_asked.TryGetValue(script, out var known)) return known;
        int? type = null;
        try
        {
            foreach (var procedure in catalog.Script(catalog.ScriptPath(script)).Program.ProcedureOrder)
                for (var index = 2; index < procedure.Instructions.Count; index++)
                    if (procedure.Instructions[index].Opcode == Metarule && procedure.Instructions[index - 2].Operand == Request)
                        type ??= procedure.Instructions[index - 1].Operand;
        }
        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException) { }
        return _asked[script] = type;
    }
}
