namespace OpenNV.Runtime.Content;

// OpenNV scheduling policy. This predicts resource demand, never player state,
// source CELL identity or collision residency. A pending grid remains hidden
// until the player actually enters its center cell.
internal static class FalloutExteriorStreamTarget
{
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
