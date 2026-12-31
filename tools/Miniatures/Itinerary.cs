extern alias Native;
using Native::OpenNV.Runtime.Tools;
using Godot;

public partial class Atlas
{
    // Measure the settlement in world units before turning it into a camera move.
    // A CELL marker is often a gate, or even a point on the other bank of a river.
    private readonly record struct Vista(Vector3 Aim, float Height, float Heading);
    private const float Turn = .052f;
    private int SurveyLength => tabletop ? 4 + 13 * stops.Count + 10 : Math.Max(22, stops.Count * 13);

    // A long, narrow strip of water beneath the middle of a settlement is
    // a better axis for the camera than the pattern of houses on either bank.
    private float? Channel(Vector2 mid)
    {
        if (country.Side != 65) return null;
        var wet = new List<Vector2>();
        for (int u = -47; u <= 47; u++)
            for (int v = -47; v <= 47; v++)
            {
                var offset = new Vector2(u, v) / 64;
                if (offset.LengthSquared() > .54f) continue;
                var p = mid + offset;
                if (Floor(new Vector3(p.X, 0, -p.Y) * Metres, 100 * Metres) < (country.Water ?? 0) * Metres) wet.Add(offset);
            }
        if (wet.Count < 160 || wet.Count > 2290) return null;
        var middle = wet.Aggregate(Vector2.Zero, (a, b) => a + b) / wet.Count;
        if (middle.Length() > .29f) return null;
        var points = wet.Select(p => p - middle).ToList();
        float xx = points.Sum(p => p.X * p.X), yy = points.Sum(p => p.Y * p.Y), xy = points.Sum(p => p.X * p.Y);
        if (new Vector2(xx - yy, 2 * xy).Length() < .78f * (xx + yy)) return null;
        return .5f * Mathf.Atan2(2 * xy, xx - yy);
    }

    private readonly List<Aabb> landmarks = [];
    private void NoteExtent(Aabb box, string model)
    {
        // Keep large structures for the elevation pass. Only those associated
        // with one of the town's entrances are used to extend the framing.
        if (Path.GetFileName(model).StartsWith("ex_", StringComparison.OrdinalIgnoreCase) &&
            Math.Min(box.Size.X, box.Size.Z) > .18f && box.Size.Y > .057f) landmarks.Add(box);
    }
    private Vista FitTown(string name, (float X, float Y) place)
    {
        var centerPoint = new Vector2(place.X, place.Y);
        var points = new List<Vector2>();
        var entrances = new List<Vector3>();
        if (country.Side == 65)
        {
            foreach (var o in country.Objects)
            {
                if (country.Kinds.GetValueOrDefault(o.Id) is not ("DOOR" or "NPC_")) continue;
                var v = new Vector2(o.Pose[0], o.Pose[1]) / 8192;
                var cell = country.CellNames.GetValueOrDefault((Mathf.FloorToInt(v.X), Mathf.FloorToInt(v.Y)));
                if (cell == null || !(cell.Equals(name, StringComparison.OrdinalIgnoreCase) || cell.StartsWith(name + ", ", StringComparison.OrdinalIgnoreCase))) continue;
                points.Add(v);
                if (country.Kinds[o.Id] == "DOOR") entrances.Add(new(v.X, o.Pose[2] / 8192, -v.Y));
            }
        }
        else
        {
            foreach (var o in country.References)
            {
                bool door = country.Paints.Door(o.Base);
                if ((!door && !country.Actors.Contains(o.Reference)) || country.Enabled(o.Reference) != true) continue;
                var v = new Vector2(o.Position.X, o.Position.Y) / 4096;
                if (v.DistanceSquaredTo(centerPoint) > 4) continue;
                if (door) entrances.Add(new(v.X, o.Position.Z / 4096, -v.Y));
                else points.Add(v);
            }
        }
        float heading = -.4f, high = country.Side == 65 ? 1.28f : 1.86f;
        // In a separate settlement world the actor set is often sparse or
        // concentrated by a gate. The placed doors locate the occupied streets.
        if (country.Side != 65 && (points.Count >= 10 || entrances.Count < 3)) entrances.Clear();
        if (points.Count < 10 && entrances.Count > 0)
        {
            points.Clear();
            points.AddRange(entrances.Select(p => new Vector2(p.X, -p.Z)));
        }
        if (points.Count >= 3)
        {
            centerPoint = points.Aggregate(Vector2.Zero, (sum, p) => sum + p) / points.Count;
            var offsets = points.Select(p => p - centerPoint).ToArray();
            float diag = offsets.Sum(v => v.X * v.X - v.Y * v.Y);
            float mixed = offsets.Sum(v => 2 * v.X * v.Y);
            heading = Channel(centerPoint) ?? .5f * Mathf.Atan2(mixed, diag);
            var right = Vector2.FromAngle(heading);
            var up = right.Orthogonal();
            // The dummy renderer reports a square viewport. Survey rays
            // reproduce the recorded 16:9 lens including the original fit.
            var aspect = submitted != null ? 16f / 9f : GetViewport().GetVisibleRect().Size.Aspect();
            (float Mid, float Size) Limits(Vector2 axis)
            {
                float[] samples = offsets.Select(v => v.Dot(axis)).Order().ToArray();
                int skip = samples.Length / 25;
                float a = samples[skip], b = samples[^(skip + 1)];
                return ((a + b) / 2, b - a);
            }
            var x = Limits(right); var y = Limits(up);
            centerPoint += right * x.Mid + up * y.Mid;
            high = Math.Max(country.Side == 65 ? .77f : 1.25f, Math.Max(x.Size / aspect, y.Size * .73f) + (country.Side == 65 ? .46f : .75f));
            float low = -high * .5f, top = -low;
            foreach (var box in landmarks)
            {
                if (!entrances.Any(p => box.Grow(.02f).HasPoint(p))) continue;
                Vector2 mid = new(box.GetCenter().X, -box.GetCenter().Z);
                float projected = (mid - centerPoint).Dot(up) * .73f;
                float depth = (Math.Abs(up.X) * box.Size.X + Math.Abs(up.Y) * box.Size.Z) * .365f;
                // up is the horizontal projection toward the camera.
                low = Math.Min(low, projected - depth - .69f * box.Size.Y - .04f);
                top = Math.Max(top, projected + depth + .07f);
            }
            centerPoint += up * ((top + low) / 1.46f);
            high = top - low;
            if (country.CellNames.Values.Any(value => value.StartsWith(name + ", ", StringComparison.OrdinalIgnoreCase))) high *= 1.19f;
        }
        else if (points.Count > 0) centerPoint = points.Aggregate(Vector2.Zero, (a, b) => a + b) / points.Count;
        var aim = new Vector3(centerPoint.X, 0, -centerPoint.Y) * Metres;
        aim.Y = Math.Max((country.Water ?? (country.Side == 65 ? 0 : -100)) * Metres, Floor(aim, 0)) + .029f * Metres;
        if (entrances.Count > 0) aim.Y = (entrances.Select(p => p.Y).Order().ElementAt(entrances.Count / 2) + .037f) * Metres;
        GD.Print($"Vista {name} {country.Regions.GetValueOrDefault(name)} anchors={points.Count} aim={aim / Metres} high={high:F2} turn={Mathf.RadToDeg(heading):F1}");
        return new(aim, high * Metres * frameScale, heading);
    }

    // In a crater, a ridge may rise between the lens and the entrance. Keep
    // the real skyline and elevate the full orbit until the centre stays clear.
    private float ClearPitch(Vista target, float middle)
    {
        float pitch = .81f;
        for (int turn = -2; turn <= 2; turn++)
        {
            float bearing = target.Heading + Turn * (middle + 2 * turn) + surveyHeading;
            var direction = new Vector3(Mathf.Sin(bearing), 0, Mathf.Cos(bearing));
            for (float d = .0625f; d < Math.Min(target.Height / Metres * 3.5f, 6); d += .03125f)
            {
                var sample = target.Aim + direction * (d * Metres);
                float above = Floor(sample, target.Aim.Y) - target.Aim.Y;
                if (above > 0) pitch = Math.Max(pitch, Mathf.Atan2(above, d * Metres) + .13f);
            }
        }
        return Math.Min(1.3f, pitch);
    }

    // The wildlife lens samples a continuous flight with a slow orbit in each
    // town. Reorient high in the air. The bearing is equivalent modulo half a turn.
    private void PrepareRoute(bool glide)
    {
        int count = SurveyLength * 24 + 1;
        positions = new Vector3[count]; aims = new Vector3[count]; heights = new float[count];
        var towns = stops.Select(stop => FitTown(stop.Key, stop.Value)).ToArray();
        float first = tabletop ? 4 : 0;
        var span = coast?.MapSpan ?? new Vector2(extent, extent);
        float boardHeight = Math.Max(span.Y * .944f, span.X / (submitted != null ? 16f / 9f : GetViewport().GetVisibleRect().Size.Aspect()) * 1.06f);
        var start = country.Side == 65 ? new Vista(center * Metres, boardHeight * Metres, -.44f) : new Vista(towns[0].Aim, Math.Max(towns[0].Height * 2.25f, 5 * Metres), -.8f);
        if (openingSize > 0) start = new Vista(towns[0].Aim, openingSize * Metres, -.8f);
        float prior = start.Heading;
        for (int n = 0; n < towns.Length; n++)
        {
            float wanted = towns[n].Heading - Turn * (first + 13 * n + 10);
            float heading = prior + MathF.IEEERemainder(wanted - prior, Mathf.Pi);
            towns[n] = towns[n] with { Heading = heading };
            prior = heading;
        }
        // A single uninterrupted descent keeps the destination bearing throughout.
        // The orbit still advances at its normal rate, including across touchdown.
        if (glide) start = start with { Heading = towns[0].Heading };
        var pitches = towns.Select((town, n) => ClearPitch(town, first + 13 * n + 10)).ToArray();
        var end = start with { Heading = prior + MathF.IEEERemainder(-Turn * SurveyLength - prior, Mathf.Tau) };
        for (int i = 0; i < count; i++)
        {
            float time = i / 24f;
            int n = Math.Clamp((int)((time - first) / 13), 0, towns.Length - (tabletop ? 0 : 1));
            bool leaving = n == towns.Length;
            var from = n == 0 ? start : towns[n - 1];
            var to = leaving ? end : towns[n];
            float t = Mathf.SmoothStep(0, 7, time - first - 13 * n);
            float drift = n == 0 ? 1 - Mathf.Pow(1 - t, 2.25f) : leaving ? Mathf.Pow(t, 2.25f) : t;
            float turn = Mathf.Lerp(from.Heading, to.Heading, t) + time * Turn + surveyHeading;
            float arc = Mathf.Sin(Mathf.Pi * t);
            var aim = from.Aim.Lerp(to.Aim, drift);
            float high = Mathf.Exp(Mathf.Lerp(Mathf.Log(from.Height), Mathf.Log(to.Height), t));
            if (n > 0 && !leaving)
            {
                var across = to.Aim - from.Aim;
                aim += across.Cross(Vector3.Up) * (.105f * arc * arc);
                high += across.Length() * .61f * arc * arc;
            }
            float pitch = Mathf.Lerp(n == 0 ? 1.045f : pitches[n - 1], leaving ? 1.045f : pitches[n], t);
            if (n > 0 && !leaving) pitch = Mathf.Lerp(pitch, 1.045f, arc * arc);
            var arm = new Vector3(Mathf.Sin(turn) * Mathf.Cos(pitch), Mathf.Sin(pitch), Mathf.Cos(turn) * Mathf.Cos(pitch));
            positions[i] = aim + arm * (high * 4.5f);
            aims[i] = aim;
            heights[i] = high;
        }
        positions = WildlifeLens.Calm(positions, 5);
        aims = WildlifeLens.Calm(aims, 5);
        heights = WildlifeLens.Calm(heights, 5);
    }
}
