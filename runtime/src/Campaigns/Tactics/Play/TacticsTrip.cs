using System.Numerics;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>The exact course is part of the save. Resuming between two bends must not
/// pick a different path, grant a free move or uncover intervening squares twice.</summary>
internal sealed record TacticsTrip(string Destination, TacticsPlaceOnMap[] Course, int Next, double Along)
{
    /// <summary>The metres to a dot of the map when the squad set out. Saves that do not say it are from a wider land.</summary>
    public int Scale { get; init; } = 5;
}

internal sealed partial class TacticsJourney
{
    private TacticsTrip? _trip;

    internal TacticsNode? HeadingFor { get; private set; }

    internal ReadOnlySpan<TacticsPlaceOnMap> Ahead =>
        _trip is { } trip ? trip.Course.AsSpan(trip.Next) : [];

    internal void BeginTrip(TacticsRoads roads, TacticsNode destination)
    {
        if (!Open.Contains(destination)) throw new ArgumentException("The squad does not know this location.", nameof(destination));
        var course = roads.From(Place, destination);
        _trip = new(destination.File, [Place, .. course], 1, 0) { Scale = TacticsProvince.Scale };
        HeadingFor = destination;
    }

    internal void CheckTrip(TacticsRoads roads)
    {
        if (_trip is not { } trip) return;
        if (trip.Scale != TacticsProvince.Scale && HeadingFor is { } goal)
        {
            // The roads run elsewhere now. The squad is still where it was and goes on from there.
            BeginTrip(roads, goal);
            return;
        }
        if (trip.Course is not { Length: >= 2 } || trip.Next < 1 || trip.Next >= trip.Course.Length ||
            HeadingFor?.Place != trip.Course[^1] || !double.IsFinite(trip.Along) || trip.Along < 0)
            throw new InvalidDataException("Invalid squad itinerary.");
        for (int i = trip.Next; i < trip.Course.Length; i++)
        {
            var a = TacticsProvince.Project(trip.Course[i - 1]);
            var b = TacticsProvince.Project(trip.Course[i]);
            if (!roads.Clear(a, b, out _)) throw new InvalidDataException("Saved route crosses an impassable slope or water.");
            if (i == trip.Next && (trip.Along > Vector2.Distance(a, b) || Position(a, b, trip.Along) != Place))
                throw new InvalidDataException("Saved squad position is off its route.");
        }
    }

    private static TacticsPlaceOnMap Position(Vector2 a, Vector2 b, double travelled)
    {
        if (travelled <= 0) return TacticsProvince.Locate(a);
        float length = Vector2.Distance(a, b);
        if (travelled >= length) return TacticsProvince.Locate(b);
        // A road can run right along the line between two squares. Added up like this it stays on that line.
        return TacticsProvince.Locate(a + (b - a) * (float)(travelled / length));
    }

    /// <summary>Consume the whole time step, even if a frame crosses several waypoints.
    /// Return the arrival once. All travel distances are in world metres.</summary>
    internal TacticsNode? AdvanceTrip(double metres)
    {
        if (!double.IsFinite(metres) || metres < 0) throw new ArgumentOutOfRangeException(nameof(metres));
        if (_trip is not { } trip) return null;
        var course = trip.Course;
        int next = trip.Next;
        double along = trip.Along;
        while (next < course.Length)
        {
            var a = TacticsProvince.Project(course[next - 1]);
            var b = TacticsProvince.Project(course[next]);
            double left = Vector2.Distance(a, b) - along;
            if (metres < left)
            {
                along += metres;
                _trip = trip with { Next = next, Along = along };
                Visit(Position(a, b, along));
                return null;
            }
            Visit(course[next++]);
            metres -= left;
            along = 0;
        }
        var arrived = HeadingFor ?? throw new InvalidOperationException("A trip has no destination.");
        (_trip, HeadingFor) = (null, null);
        return arrived;
    }

    private void Visit(TacticsPlaceOnMap to)
    {
        // Visit each crossed grid interval, including a short corner between two
        // boundaries. Visibility cannot depend on the frame rate or the save point.
        var a = Place;
        float dx = to.X - a.X, dy = to.Y - a.Y;
        int span = Map.SquareSide;
        static double Edge(float start, float delta, int span)
        {
            if (delta == 0) return double.PositiveInfinity;
            double tile = Math.Floor(start / (double)span) + (delta > 0 ? 1 : 0);
            return (tile * span - start) / delta;
        }
        double x = Edge(a.X, dx, span), y = Edge(a.Y, dy, span);
        double low = 0;
        while (x < 1 || y < 1)
        {
            double high = Math.Min(x, y);
            if (high > low)
            {
                float mid = (float)((low + high) / 2);
                MoveTo(new(a.X + dx * mid, a.Y + dy * mid));
            }
            if (x <= high) x += span / (double)MathF.Abs(dx);
            if (y <= high) y += span / (double)MathF.Abs(dy);
            low = high;
        }
        if (low > 0)
        {
            float mid = (float)((low + 1) / 2);
            MoveTo(new(a.X + dx * mid, a.Y + dy * mid));
        }
        MoveTo(to);
    }
}
