namespace OpenNV.Runtime.Content;

// OpenNV scheduling policy. This predicts resource demand, never player state,
// source CELL identity or collision residency. A pending grid remains hidden
// until the player actually enters its center cell.
internal static class FalloutExteriorStreamTarget
{
    // A long look along the tangent sends a circling camera to a place it
    // never reaches. Project only while recent heading and momentum agree.
    internal static bool Steady(float vx, float vy, float latestX, float latestY)
    {
        var speed2 = vx * vx + vy * vy;
        var latest2 = latestX * latestX + latestY * latestY;
        var dot = vx * latestX + vy * latestY;
        return dot > 0 && dot * dot >= .9f * speed2 * latest2;
    }

    // In a full grid there can be a second ring of real terrain. Cover the
    // time spent reading and publishing a strip while still covering the eye.
    internal static (int X, int Y) FlightLead(float x, float y, float vx, float vy, float units, bool secondRing)
    {
        var near = Predict(x, y, vx, vy, units);
        if (!secondRing) return near;
        var width = 4096 * units;
        int Project(float position, float velocity, int adjacent)
        {
            if (Math.Abs(velocity) < width * 2) return adjacent;
            var here = (int)MathF.Floor(position / width);
            return here + Math.Sign(velocity) * 2;
        }
        return (Project(x, vx, near.X), Project(y, vy, near.Y));
    }

    // A flying eye can turn over the same patch many times. Keep the current
    // grid while its inner ring covers both the eye and a short projection of
    // its motion. The outer ring remains available while a replacement loads.
    internal static bool CoveredInFlight((int X, int Y) center, float x, float y, float vx, float vy, float units)
    {
        if (!float.IsFinite(x) || !float.IsFinite(y) || !float.IsFinite(vx) || !float.IsFinite(vy) ||
            !float.IsFinite(units) || units <= 0) throw new ArgumentOutOfRangeException(nameof(units));
        var width = units * 4096;
        const float seconds = .35f;
        bool Inside(float position, float velocity, int cell)
        {
            var offset = position - (cell + .5f) * width;
            var limit = 1.5f * width;
            return Math.Abs(offset) < limit && Math.Abs(offset + velocity * seconds) < limit;
        }
        return Inside(x, vx, center.X) && Inside(y, vy, center.Y);
    }

    // Never more than one cell ahead: farther, the loaded land would end right behind the eye.
    internal static (int X, int Y) Predict(float xMeters, float yMeters, float vx, float vy, float units)
    {
        if (!float.IsFinite(xMeters) || !float.IsFinite(yMeters) || !float.IsFinite(vx) || !float.IsFinite(vy) ||
            !float.IsFinite(units) || units <= 0) throw new ArgumentOutOfRangeException(nameof(units));
        var width = 4096 * units;
        var x = (int)MathF.Floor(xMeters / width);
        var y = (int)MathF.Floor(yMeters / width);
        const float leadSeconds = 6;
        return (Math.Clamp((int)MathF.Floor((xMeters + vx * leadSeconds) / width), x - 1, x + 1),
            Math.Clamp((int)MathF.Floor((yMeters + vy * leadSeconds) / width), y - 1, y + 1));
    }

    // Land being made ready that was passed by, instead of entered, is still worth finishing when little of it is
    // left: starting over at every border would never finish. A camera in flight takes it in from anywhere. Somebody
    // on foot takes it in only from its middle, so once it is ready it must make way for the land they went to.
    internal static bool WorthFinishing((int X, int Y) requested, (int X, int Y) at, int? uploadsLeft, bool flying)
    {
        const int nearlyDone = 400;
        var near = Math.Abs(requested.X - at.X) <= 2 && Math.Abs(requested.Y - at.Y) <= 2;
        return near && (flying || uploadsLeft is > 0 and < nearlyDone);
    }
}
