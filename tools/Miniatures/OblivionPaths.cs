using System.Numerics;
using static System.Buffers.Binary.BinaryPrimitives;

// Directed Oblivion paths. The -1 slots in PGRR have no local endpoint.
// PGRI is a separate set of exact foreign positions, not a positional
// replacement list for those slots.
internal sealed class OblivionPaths(Landscape world)
{
    internal sealed class Point(Vector3 position, uint cell)
    {
        internal readonly uint Cell = cell;
        internal readonly Vector3 Position = position;
        internal readonly List<Point> Edges = [];
        internal List<Vector3>? Foreign;
        internal bool Linked;
    }

    private readonly Dictionary<uint, Point[]> loaded = [];
    private readonly HashSet<uint> broken = [];
    internal int Unresolved { get; private set; }
    internal int Linked { get; private set; }
    internal int Grids => loaded.Count;
    internal int Crossings { get; private set; }

    private static Vector3 ReadPoint(ReadOnlySpan<byte> bytes)
    {
        var point = new Vector3(ReadSingleLittleEndian(bytes), ReadSingleLittleEndian(bytes[4..]), ReadSingleLittleEndian(bytes[8..]));
        return float.IsFinite(point.LengthSquared()) ? point : throw new InvalidDataException("Non-finite path point");
    }

    private static (int X, int Y) Cell(Vector3 position) =>
        ((int)MathF.Floor(position.X / 4096), (int)MathF.Floor(position.Y / 4096));

    private Point[] Load(int x, int y)
    {
        if (!world.CellForms.TryGetValue((x, y), out uint cell) || !world.PathGrids.TryGetValue(cell, out var record)) return [];
        if (loaded.TryGetValue(cell, out var existing)) return existing;
        if (broken.Contains(cell)) return [];
        try
        {
            int count = ReadUInt16LittleEndian(record.Data("DATA", 2));
            var raw = record.Data("PGRP", 16 * count);
            var local = record.Data("PGRR");
            var nodes = new Point[count];
            for (int i = 0; i < count; i++) nodes[i] = new(ReadPoint(raw[(16 * i)..]), cell);
            for (int i = 0; i < count; i++)
                for (int k = 0; k < raw[16 * i + 12]; k++)
                {
                    if (local.Length < 2) throw new InvalidDataException("Short PGRR");
                    ushort index = ReadUInt16LittleEndian(local);
                    local = local[2..];
                    if (index == ushort.MaxValue) continue;
                    if (index >= count) throw new InvalidDataException("PGRR outside cell");
                    nodes[i].Edges.Add(nodes[index]);
                }
            if (local.Length != 0) throw new InvalidDataException("PGRR tail");
            var foreign = record.Data("PGRI");
            if (foreign.Length % 16 != 0) throw new InvalidDataException("Partial PGRI");
            for (int i = 0; i < foreign.Length; i += 16)
            {
                int from = ReadUInt16LittleEndian(foreign[i..]);
                if (from >= count) throw new InvalidDataException("Invalid local point in PGRI");
                (nodes[from].Foreign ??= []).Add(ReadPoint(foreign[(i + 4)..]));
            }
            foreach (var field in record.Where(f => f.Signature == "PGRL"))
            {
                var data = field.Data.Span;
                if (data.Length < 4 || data.Length % 4 != 0) throw new InvalidDataException("Invalid PGRL extent");
                for (int i = 4; i < data.Length; i += 4)
                {
                    uint index = ReadUInt32LittleEndian(data[i..]);
                    if (index >= count) throw new InvalidDataException("Invalid object-linked path point");
                    nodes[index].Linked = true;
                }
            }
            Linked += nodes.Count(n => n.Linked);
            return loaded[cell] = nodes;
        }
        catch (InvalidDataException e)
        {
            broken.Add(cell);
            Godot.GD.Print($"Path grid {record.Id:x8} unavailable {e.Message}");
            return [];
        }
    }

    private IEnumerable<Point> Nearby(Vector3 at)
    {
        var (x, y) = Cell(at);
        for (int a = x - 1; a <= x + 1; a++)
            for (int b = y - 1; b <= y + 1; b++)
                foreach (var p in Load(a, b)) yield return p;
    }

    internal List<Point> Steps(Point point)
    {
        if (point.Foreign != null)
        {
            foreach (var at in point.Foreign)
            {
                Point? exact = null;
                var (x, y) = Cell(at);
                foreach (var other in Load(x, y))
                    if (other.Cell != point.Cell && other.Position == at)
                    {
                        if (exact != null) { exact = null; break; }
                        exact = other;
                    }
                if (exact == null) { Unresolved++; continue; }
                if (!point.Edges.Contains(exact)) { point.Edges.Add(exact); Crossings++; }
            }
            point.Foreign = null;
        }
        return point.Edges;
    }

    internal Point Closest(Vector3 at) => Nearby(at)
        .Where(p => !p.Linked && (p.Edges.Count > 0 || p.Foreign != null))
        .MinBy(p => Vector3.DistanceSquared(p.Position, at)) ?? throw new InvalidDataException("No connected PGRD at placement");

    internal Queue<Point> Route(Point start, Point target)
    {
        var frontier = new PriorityQueue<Point, float>();
        var distance = new Dictionary<Point, float> { { start, 0 } };
        var previous = new Dictionary<Point, Point>();
        var visited = new HashSet<Point>();
        frontier.Enqueue(start, 0);
        while (frontier.TryDequeue(out var current, out _))
        {
            if (!visited.Add(current)) continue;
            if (current == target)
            {
                var path = new Stack<Point>();
                while (current != start)
                {
                    path.Push(current);
                    current = previous[current];
                }
                return new(path);
            }
            foreach (var neighbor in Steps(current))
            {
                // PGRL turning a point on or off requires the dynamic object's state.
                if (neighbor.Linked || visited.Contains(neighbor)) continue;
                float next = distance[current] + Vector3.Distance(current.Position, neighbor.Position);
                if (distance.TryGetValue(neighbor, out var best) && best <= next) continue;
                previous[neighbor] = current;
                distance[neighbor] = next;
                frontier.Enqueue(neighbor, next + Vector3.Distance(target.Position, neighbor.Position));
            }
        }
        throw new InvalidDataException("Disconnected PGRD target");
    }
}
