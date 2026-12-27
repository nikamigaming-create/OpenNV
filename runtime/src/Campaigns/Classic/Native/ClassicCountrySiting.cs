using System.Globalization;
using System.Text.Json;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A spot in the open land made by hand. It lies at a point of the map (<c>At</c>), or beside the road from one place to another
/// (<c>Between</c>), so many metres to the right of it (<c>Aside</c>): a share of the way along it, or <c>Out</c> metres outside the
/// first of the two. Things stand around its middle: "model x,z,turn,lift,scale,pitch,roll,shade", in metres and degrees, with +Z
/// toward the road. Where it follows the road, x is counted along the road instead, away from the first place, and z to the right of it.
/// </summary>
internal sealed record ClassicSiteRecipe(string Name, string Story, string[] Things, float[]? At = null, string[]? Between = null, float Share = .5f, float Aside = 0,
    float Turn = 0, float Clear = 12, float? Out = null, bool Follow = false);

/// <summary>Where a bomb came down: the spot of the map, how far away in metres its rim stands, and how high.</summary>
internal sealed record ClassicCrater(float[] At, float Rim, float High);

internal sealed record ClassicSiteRecipes(string Schema, Dictionary<string, ClassicSiteRecipe[]> Campaigns, Dictionary<string, ClassicCrater[]> Craters)
{
    internal static (ClassicSiteRecipe[] Sites, ClassicCrater[] Craters) Of(string campaign)
    {
        var all = JsonSerializer.Deserialize<ClassicSiteRecipes>(Godot.FileAccess.GetFileAsString("res://config/classic-country-sites-v1.json")) ?? throw new InvalidDataException("The hand-made sites are absent.");
        if (all.Schema != "opennv-classic-country-sites/v1") throw new InvalidDataException("The hand-made sites are unsupported.");
        return (all.Campaigns.GetValueOrDefault(campaign) ?? [], all.Craters.GetValueOrDefault(campaign) ?? []);
    }
}

/// <summary>One thing of a site: its model and the numbers behind it.</summary>
internal sealed record ClassicSiteThing(string Model, float[] Set)
{
    internal float X => Value(0);
    internal float Z => Value(1);
    internal float Value(int at, float other = 0) => at < Set.Length ? Set[at] : other;

    internal static ClassicSiteThing Read(string thing)
    {
        var cut = thing.LastIndexOf(' ');
        if (cut < 0) return new(Whole(thing), []);
        return new(Whole(thing[..cut]), [.. thing[(cut + 1)..].Split(',').Select(value => float.Parse(value, CultureInfo.InvariantCulture))]);
    }

    private static string Whole(string model)
    {
        // A leading '=' keeps the native pivot of the entire assembly, including a single NIF.
        var pivot = ClassicPropPiece.IsLaidOut(model);
        var parts = (pivot ? model[1..] : model).Split('+', StringSplitOptions.TrimEntries);
        return (pivot ? "=" : "") + string.Join('+', parts.Select(Part));
    }
    private static string Part(string part)
    {
        if (part.Contains(':')) return part;
        var at = part.IndexOf('@');
        var path = at < 0 ? part : part[..at];
        return $"meshes/{path}.nif{(at < 0 ? "" : part[at..])}";
    }
}

/// <summary>A road as somebody walks it from one end to the other, measured in metres on the ground.</summary>
internal sealed class ClassicCountryWalk
{
    // A bend is looked at over so many metres, so that things beside it do not turn from one stretch to the next with a jerk.
    private const float Bend = 7;
    private readonly Vector2[] _points;
    private readonly float[] _far;
    internal float Length => _far[^1];

    internal ClassicCountryWalk(IEnumerable<Vector2> road)
    {
        _points = [.. road.Select(ClassicCountryMap.Ground)];
        _far = new float[_points.Length];
        for (var at = 1; at < _points.Length; at++) _far[at] = _far[at - 1] + _points[at - 1].DistanceTo(_points[at]);
    }

    /// <summary>Where the walk first leaves the level ground of a place by so many metres.</summary>
    internal float? Leaves(ClassicCountryPlace place, float metres)
    {
        for (float far = 0; far < Length; far++) if (ClassicCountryMap.Outside(place, ClassicCountryMap.Map(At(far))) >= metres) return far;
        return null;
    }

    internal Vector2 At(float far)
    {
        var next = Array.FindIndex(_far, metres => metres >= far);
        if (next < 0) return _points[^1];
        return next == 0 ? _points[0] : _points[next - 1].Lerp(_points[next], (far - _far[next - 1]) / Math.Max(.01f, _far[next] - _far[next - 1]));
    }

    internal Vector2 Way(float far) => (At(far + Bend) - At(far - Bend)).Normalized();

    /// <summary>To the right of whoever walks there.</summary>
    internal Vector2 Right(float far) => new(-Way(far).Y, Way(far).X);
}

/// <summary>A site with its place in the land. <c>Yaw</c> turns its own +Z toward the road.</summary>
internal sealed class ClassicCountrySite
{
    // Nothing bigger than grass grows so near to a thing, in metres.
    private const float Room = 1.8f;
    private readonly ClassicCountryWalk? _walk;
    private readonly float _start;
    private readonly Vector2[] _spots;
    internal ClassicSiteRecipe Recipe { get; }
    internal Vector2 At { get; }
    internal float Yaw { get; }
    internal float Level { get; }
    internal ClassicSiteThing[] Things { get; }
    private ClassicFootprint[] _floors = [];
    private readonly Dictionary<ClassicSiteThing, ClassicFootprint> _paving = [];

    internal IEnumerable<ClassicFootprint> Paving => _paving.Values;
    internal bool Paved(Vector2 ground, float margin, ClassicSiteThing? except = null)
    {
        if (_paving.Count == 0 || ground.DistanceSquaredTo(ClassicCountryMap.Ground(At)) > (Reach + margin) * (Reach + margin)) return false;
        foreach (var (piece, floor) in _paving)
            if (piece != except && floor.Outside(ground) <= margin) return true;
        return false;
    }
    /// <summary>How far from its middle the last thing or its foundation reaches, in metres.</summary>
    internal float Reach { get; private set; }

    internal ClassicFootprint[] Measure(IReadOnlyDictionary<string, ClassicFoundation> plans)
    {
        var floors = new List<ClassicFootprint>();
        _paving.Clear();
        Aabb Plan(ClassicSiteThing thing)
        {
            if (!plans.TryGetValue(thing.Model, out var entry)) return default;
            return new(new(entry.X - entry.Width / 2, 0, entry.Z - entry.Depth / 2), new(entry.Width, 0, entry.Depth));
        }
        foreach (var thing in Things)
        {
            if (!plans.TryGetValue(thing.Model, out var plan)) continue;
            var (spot, yaw) = ClassicSitePaving.Align(this, thing, Plan(thing), Plan);
            var floor = plan.Put(spot, yaw, thing.Value(4, 1));
            Reach = Math.Max(Reach, floor.Centre.DistanceTo(ClassicCountryMap.Ground(At)) + floor.Half.Length());
            // The road adapts to the earth instead of levelling its whole footprint.
            if (ClassicSitePaving.IsCourse(thing)) _paving.Add(thing, floor);
            else floors.Add(floor);
        }
        return _floors = [.. floors];
    }

    /// <param name="walk">The road its things follow, from the metre where its middle is, or none.</param>
    internal ClassicCountrySite(ClassicSiteRecipe recipe, Vector2 at, float yaw, float level, ClassicCountryWalk? walk = null, float start = 0)
    {
        (Recipe, At, Yaw, Level, _walk, _start) = (recipe, at, yaw, level, walk, start);
        Things = [.. recipe.Things.Select(ClassicSiteThing.Read)];
        _spots = [.. Things.Select(thing => Spot(thing).Ground)];
        Reach = _spots.Select(spot => spot.DistanceTo(ClassicCountryMap.Ground(at))).Append(recipe.Clear).Max();
    }

    internal float Far(Vector2 at) => At.DistanceTo(at) * ClassicCountryMap.Metres;

    /// <summary>Where on the ground one of its things stands, and which way that is turned.</summary>
    internal (Vector2 Ground, float Yaw) Spot(ClassicSiteThing thing)
    {
        var turn = Mathf.DegToRad(thing.Value(2));
        if (_walk is null) return (ClassicCountryMap.Ground(At) + new Vector2(thing.X, thing.Z).Rotated(-Yaw), Yaw + turn);
        var far = _start + thing.X;
        var right = _walk.Right(far);
        return (_walk.At(far) + right * thing.Z, Mathf.Atan2(right.X, right.Y) + turn);
    }

    /// <summary>Whether something that needs so much room would grow into it.</summary>
    internal bool Holds(Vector2 at, float room)
    {
        var far = Far(at);
        if (far < Recipe.Clear + 1 + room) return true;
        if (far > Reach + Room + room) return false;
        var ground = ClassicCountryMap.Ground(at);
        if (Paved(ground, room)) return true;
        foreach (var floor in _floors) if (floor.Outside(ground) < room + Room) return true;
        return _spots.Any(spot => spot.DistanceTo(ground) < Room + room);
    }
}

/// <summary>Finds the hand-made sites their place in the land and levels the ground for them.</summary>
internal sealed class ClassicCountrySiting(ClassicCountryMap map)
{
    // Nearer to the road than this a site lies as high as the road does.
    private const float Roadside = 50;
    // No site lies nearer to the edge of the map, in cells.
    private const int Margin = 8;

    /// <summary>The site a recipe describes, or the reason why there is none.</summary>
    internal (ClassicCountrySite? Site, string? Lost) Settle(ClassicSiteRecipe recipe)
    {
        var (site, lost) = recipe.Between is { Length: 2 } ends ? OnRoad(recipe, ends[0], ends[1]) : Alone(recipe);
        if (site is null) return (null, $"{recipe.Name}: {lost}");
        // What follows a road stands on the ground as it is.
        if (recipe.Follow) return (site, null);
        if (Taken(recipe, site.At)) return (null, $"{recipe.Name}: {site.At} lies in a town or over the edge");
        Flatten(site);
        return (site, null);
    }

    private (ClassicCountrySite?, string?) Alone(ClassicSiteRecipe recipe)
    {
        if (recipe.At is not { Length: 2 } spot) return (null, "no spot is given");
        var at = new Vector2(spot[0], spot[1]);
        return (new(recipe, at, Mathf.DegToRad(recipe.Turn), Dry(map.HeightAt(at))), null);
    }

    private (ClassicCountrySite?, string?) OnRoad(ClassicSiteRecipe recipe, string first, string last)
    {
        if (Named(first) is not { } from || Named(last) is not { } to) return (null, $"no place {first} or {last}");
        if (Road(from, to) is not { } walk) return (null, $"no road from {first} to {last}");
        var start = recipe.Out is { } metres ? walk.Leaves(from, metres) : recipe.Share * walk.Length;
        if (start is not { } far) return (null, $"the road never goes so far from {first}");
        if (recipe.Follow) return (new(recipe, ClassicCountryMap.Map(walk.At(far)), 0, map.HeightAt(ClassicCountryMap.Map(walk.At(far))), walk, far), null);
        var site = Beside(recipe, walk, far, 0);
        // The signed offset is perpendicular to one tangent only. On the inside of
        // a bend a different part of the same road may pass right through the pad.
        // Keep an off-road layout intact, finding the nearest clear placement on
        // its own side. Sites extending across the road intentionally are unchanged.
        var setback = Math.Abs(recipe.Aside) - recipe.Clear;
        if (setback >= 3 && recipe.Clear < 40 && !map.ClearOfRoad(site.At, recipe.Clear + 1))
        {
            var around = from along in Enumerable.Range(-12, 25)
                         where recipe.Out is null || along == 0
                         from extra in Enumerable.Range(0, 13)
                         where far + along * 2 > 0 && far + along * 2 < walk.Length
                         orderby along * along + extra * extra, extra
                         select Beside(recipe, walk, far + along * 2, extra * 2);
            var fit = around.FirstOrDefault(candidate => !Taken(recipe, candidate.At) && !Crowded(recipe, candidate.At) &&
                map.ClearOfRoad(candidate.At, recipe.Clear + 1));
            if (fit is not null) return (fit, null);
        }
        if (recipe.Out is not null || !Taken(recipe, site.At)) return (site, null);
        // Where a town has taken the spot, the nearest free one along the same road does, or one farther from its edge.
        var others = from farther in new[] { 0f, 30, 60, 90 }
                     from share in Enumerable.Range(1, 49).Select(step => step / 50f).OrderBy(share => Math.Abs(share - recipe.Share))
                     select Beside(recipe, walk, share * walk.Length, farther);
        return (others.FirstOrDefault(other => !Taken(recipe, other.At) && !Crowded(recipe, other.At)) ?? site, null);
    }

    private ClassicCountryPlace? Named(string name) => map.Places.FirstOrDefault(place => place.Name.StartsWith(name, StringComparison.OrdinalIgnoreCase));

    private ClassicCountryWalk? Road(ClassicCountryPlace from, ClassicCountryPlace to)
    {
        bool Joins(Vector2 start, Vector2 end) => start.DistanceTo(from.At) < 6 && end.DistanceTo(to.At) < 6;
        if (map.Roads.FirstOrDefault(road => Joins(road[0], road[^1])) is { } there) return new(there);
        return map.Roads.FirstOrDefault(road => Joins(road[^1], road[0])) is { } back ? new(back.Reverse()) : null;
    }

    private ClassicCountrySite Beside(ClassicSiteRecipe recipe, ClassicCountryWalk walk, float far, float farther)
    {
        var aside = recipe.Aside + (recipe.Aside < 0 ? -farther : farther);
        var right = walk.Right(far);
        var at = ClassicCountryMap.Map(walk.At(far) + right * aside);
        var facing = aside > 0 ? -right : right;
        var near = Math.Abs(aside) < Roadside || !Within(at) ? ClassicCountryMap.Map(walk.At(far)) : at;
        return new(recipe, at, Mathf.DegToRad(recipe.Turn) + Mathf.Atan2(facing.X, facing.Y), Dry(map.HeightAt(near)));
    }

    private static float Dry(float level) => Math.Max(level, ClassicCountryMap.Sea + 1);
    private bool Within(Vector2 spot) => spot.X >= Margin && spot.Y >= Margin && spot.X < map.Width - Margin && spot.Y < map.Height - Margin;
    private bool Taken(ClassicSiteRecipe recipe, Vector2 spot) => !Within(spot) || map.Places.Any(place => ClassicCountryMap.Outside(place, spot) < recipe.Clear + 2);
    private bool Crowded(ClassicSiteRecipe recipe, Vector2 spot) => map.Sites.Any(site => site.Far(spot) < site.Recipe.Clear + recipe.Clear);

    private void Flatten(ClassicCountrySite site)
    {
        var clear = site.Recipe.Clear;
        var reach = (int)MathF.Ceiling(clear * 2.4f / ClassicCountryMap.Metres);
        for (var y = Math.Max(0, (int)site.At.Y - reach); y <= Math.Min(map.Height - 1, site.At.Y + reach); y++)
            for (var x = Math.Max(0, (int)site.At.X - reach); x <= Math.Min(map.Width - 1, site.At.X + reach); x++)
            {
                var share = 1 - Mathf.SmoothStep(clear, clear * 2.3f, site.Far(new(x, y)));
                if (share <= 0) continue;
                var index = y * map.Width + x;
                // The shoulder of a pad must not undo the road section underneath it.
                // Keep the pad itself fixed and fade only the overlap between the two shoulders.
                var off = site.Far(new(x, y)) - clear;
                if (off > 0) share *= 1 - Mathf.SmoothStep(0, 2 * ClassicCountryMap.Metres, off) *
                    (1 - Mathf.SmoothStep(1.6f, 4.5f, map.Road[index]));
                map.Heights[index] = Mathf.Lerp(map.Heights[index], site.Level, share);
                if (share > .5f) map.Water[index] = false;
            }
    }
}
