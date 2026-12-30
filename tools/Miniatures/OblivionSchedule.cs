using System.Numerics;
using static System.Buffers.Binary.BinaryPrimitives;

internal sealed class OblivionSchedule
{
    internal readonly OblivionRecords Source;
    private readonly Landscape world;
    private readonly Dictionary<uint, Landscape.Placement> targets;
    private readonly float scale;
    internal readonly OblivionPaths Paths;
    internal double Hour { get; private set; }

    internal OblivionSchedule(Landscape world)
    {
        Source = world.Cyrodiil!;
        Paths = new(world);
        this.world = world;
        Hour = Source.Global("GameHour");
        scale = Source.Global("TimeScale");
        var wanted = new HashSet<uint>();
        foreach (var package in Source.Data.Values.Where(r => r.Type == "PACK"))
        {
            var loc = package.Data("PLDT");
            if (loc.Length == 12 && ReadUInt32LittleEndian(loc) == 0) wanted.Add(ReadUInt32LittleEndian(loc[4..]));
            foreach (var field in package.Where(f => f.Signature == "CTDA" && f.Data.Length == 24))
                if (ReadUInt32LittleEndian(field.Data.Span[8..]) == 1)
                    wanted.Add(ReadUInt32LittleEndian(field.Data.Span[12..]));
        }
        targets = world.References.Where(r => wanted.Contains(r.Reference)).ToDictionary(r => r.Reference);
    }
    internal void Advance(double hours) => Hour = (Hour + hours) % 24;
    internal void Tick(double delta) => Advance(delta * scale / 3600);
    internal sealed record Choice(uint Id, byte Procedure, uint Flags, Vector3 Center, int Radius);

    internal static bool InWindow(ReadOnlySpan<byte> time, double hour)
    {
        if (time.Length != 8 || !double.IsFinite(hour) || hour < 0 || hour >= 24)
            throw new InvalidDataException("Invalid package clock");
        int start = (sbyte)time[3], duration = ReadInt32LittleEndian(time[4..]);
        if (start is < -1 or >= 24 || duration < 0)
            throw new InvalidDataException("Invalid package start or duration");
        if (start != -1 && duration > 0 && (hour + 24 - start) % 24 >= duration) return false;
        if (time[0] != 255 || time[1] != 255 || time[2] != 0)
            throw new NotSupportedException("Package requires a calendar date");
        return true;
    }

    private Vector3 Marker(uint reference)
    {
        if (!targets.TryGetValue(reference, out var placement) || world.Enabled(reference) != true)
            throw new NotSupportedException($"Unresolved target {reference:x8}");
        if (world.Actors.Contains(reference))
            throw new NotSupportedException($"Mobile target {reference:x8}");
        return placement.Position;
    }

    private bool Match(ReadOnlySpan<byte> bytes, Vector3 now)
    {
        if (bytes.Length != 24 || (bytes[0] & 0x1e) != 0)
            throw new NotSupportedException("Unsupported condition layout or subject");
        float test = ReadSingleLittleEndian(bytes[4..]);
        if (!float.IsFinite(test)) throw new InvalidDataException("Invalid condition value");
        uint function = ReadUInt32LittleEndian(bytes[8..]);
        uint form = ReadUInt32LittleEndian(bytes[12..]);
        float value = function switch
        {
            1 => Vector3.Distance(now, Marker(form)),
            18 => (float)Hour,
            58 when Source.Stages.TryGetValue(form, out short stage) => stage,
            _ => throw new NotSupportedException($"CTDA function {function} operand {form:x8}")
        };
        return (bytes[0] >> 5) switch
        {
            0 => value == test,
            1 => value != test,
            2 => value > test,
            3 => value >= test,
            4 => value < test,
            5 => value <= test,
            _ => throw new InvalidDataException("Package comparison")
        };
    }

    private bool Qualifies(OblivionRecords.Row package, Vector3 now)
    {
        if (!InWindow(package.Data("PSDT", 8), Hour)) return false;
        bool satisfied = false, open = false;
        NotSupportedException? pending = null;
        foreach (var row in package.Where(f => f.Signature == "CTDA"))
        {
            var bytes = row.Data.Span;
            if (bytes.Length != 24) throw new NotSupportedException($"CTDA extent {bytes.Length}");
            try { satisfied |= Match(bytes, now); } catch (NotSupportedException e) { pending = e; }
            open = (bytes[0] & 1) != 0;
            if (open) continue;
            if (!satisfied)
            {
                if (pending != null) throw pending;
                return false;
            }
            satisfied = false;
            pending = null;
        }
        if (open) throw new InvalidDataException("Unterminated condition disjunction");
        return true;
    }

    internal Choice Select(OblivionRecords.Row actor, Vector3 origin, Vector3 now)
    {
        foreach (uint id in actor.List("PKID"))
        {
            var row = Source.Require(id, "PACK");
            try
            {
                if (!Qualifies(row, now)) continue;
                var bytes = row.Data("PKDT");
                if (bytes.Length is not (4 or 8)) throw new InvalidDataException("Unsupported PKDT width");
                uint flags = bytes.Length == 8 ? ReadUInt32LittleEndian(bytes) : ReadUInt16LittleEndian(bytes);
                byte procedure = bytes[bytes.Length / 2];
                if (procedure is not (5 or 6))
                    throw new NotSupportedException($"procedure {procedure}");
                var location = row.Data("PLDT", 12);
                int radius = ReadInt32LittleEndian(location[8..]);
                if (radius < 0) throw new NotSupportedException($"radius {radius}");
                uint kind = ReadUInt32LittleEndian(location);
                Vector3 center = kind switch
                {
                    0 => Marker(ReadUInt32LittleEndian(location[4..])),
                    3 => origin,
                    _ => throw new NotSupportedException($"location {kind}")
                };
                return new(id, procedure, flags, center, radius);
            }
            catch (NotSupportedException e) { throw new NotSupportedException($"{row.Name} {e.Message}", e); }
        }
        throw new NotSupportedException("No active explicit package");
    }
}
