using System.Text.Json;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal enum ClassicLandformKind
{
    /// <summary>A table of hard rock: cliffs all round, rubble at their foot, a level top.</summary>
    Mesa,
    /// <summary>A long ridge of tilted beds, steep on one side and a ramp on the other.</summary>
    Hogback,
    /// <summary>A hill of cinders with a hole in its top.</summary>
    Cone,
    /// <summary>The floor of a lake that has dried up.</summary>
    Pan,
    /// <summary>Open ground somebody could build a city on.</summary>
    Plain,
    /// <summary>A hole whose roof fell in.</summary>
    Sink,
    /// <summary>Sand the wind has piled up in rows.</summary>
    Dunes,
    /// <summary>A group of stone needles.</summary>
    Needles,
    /// <summary>A gorge cut along a way.</summary>
    Canyon
}

/// <summary>One landform placed by hand, so that every stretch of land has something of its own that is known from afar.</summary>
/// <param name="At">Its middle, a spot of the map.</param>
/// <param name="Wide">Half its width in metres.</param>
/// <param name="High">How high it stands in metres, or how deep it is.</param>
/// <param name="Long">How many times as long as wide it is.</param>
/// <param name="Turn">Which way its length runs, in degrees from the east of the map to its south.</param>
/// <param name="Steps">How many cliffs stand above each other.</param>
/// <param name="Bite">What share of its width a bay takes out of its side.</param>
/// <param name="Way">The bends of a gorge, spots of the map.</param>
internal sealed record ClassicLandform(string Name, ClassicLandformKind Kind, float[] At, float Wide, float High, float Long = 1, float Turn = 0, int Steps = 1, float Bite = 0, float[][]? Way = null);

/// <summary>A street of a city that is gone, from spot to spot of the map.</summary>
internal sealed record ClassicCountryStreet(string Name, float[][] Way);

/// <summary>A power line across the country, from spot to spot of the map.</summary>
internal sealed record ClassicPowerLine(string Name, float[][] Way);

/// <summary>All that was drawn into the land of a campaign by hand.</summary>
internal sealed record ClassicCountryPlan(ClassicLandform[] Forms, ClassicCountryStreet[] Streets, ClassicPowerLine[] Lines,
    Dictionary<string, ClassicFoundation>? Foundations = null);

/// <summary>The hand-drawn plans of all campaigns, read from the project's own configuration.</summary>
internal sealed record ClassicLandformRecipes(string Schema, Dictionary<string, ClassicCountryPlan> Campaigns)
{
    internal const string Path = "res://config/classic-country-plan-v1.json";
    internal static readonly JsonSerializerOptions Options = new() { Converters = { new System.Text.Json.Serialization.JsonStringEnumConverter() } };

    internal static ClassicCountryPlan Of(string campaign)
    {
        var all = Read(Godot.FileAccess.GetFileAsString(Path));
        return all.Campaigns.GetValueOrDefault(campaign) ?? new([], [], []);
    }

    internal static ClassicLandformRecipes Read(string text)
    {
        var all = JsonSerializer.Deserialize<ClassicLandformRecipes>(text, Options) ?? throw new InvalidDataException("The hand-made landforms are absent.");
        if (all.Schema != "opennv-classic-country-plan/v1") throw new InvalidDataException("The hand-made landforms are unsupported.");
        return all;
    }
}

/// <summary>Raises and sinks the land where a landform was placed. It works from the spot alone, on the map and beyond it.</summary>
internal sealed class ClassicCountryLandforms
{
    // No floor is dug deeper than this above the sea, which would stand in it.
    private const float Lowest = ClassicCountryMap.Sea + 1.4f;
    private readonly Form[] _forms;

    /// <param name="land">The height of the land before anything was placed on it.</param>
    internal ClassicCountryLandforms(IEnumerable<ClassicLandform> recipes, Func<float, float, float> land) =>
        _forms = [.. recipes.Select((recipe, index) => new Form(recipe, 1000 + index * 20, land))];

    internal float Shape(float height, float x, float y)
    {
        foreach (var form in _forms)
            if (form.Near(x, y)) height = form.Shape(height, x, y);
        return height;
    }

    /// <summary>How much of the ground at a spot is the crust of a dry lake, and how much blown sand.</summary>
    internal (float Crust, float Sand) Cover(float x, float y)
    {
        float crust = 0, sand = 0;
        foreach (var form in _forms)
        {
            if (!form.Near(x, y)) continue;
            if (form.Recipe.Kind == ClassicLandformKind.Pan) crust = Math.Max(crust, form.Crust(x, y));
            if (form.Recipe.Kind == ClassicLandformKind.Dunes) sand = Math.Max(sand, form.Within(x, y));
        }
        return (crust, sand);
    }

    private sealed class Form
    {
        private const float Metres = ClassicCountryMap.Metres;
        internal readonly ClassicLandform Recipe;
        private readonly int _seed;
        private readonly Vector2 _at, _along;
        private readonly float _reach, _level;
        private readonly Vector2[] _way;
        private readonly (Vector2 At, float Wide, float High)[] _needles;

        internal Form(ClassicLandform recipe, int seed, Func<float, float, float> land)
        {
            Recipe = recipe;
            _seed = seed;
            _at = new(recipe.At[0], recipe.At[1]);
            _along = Vector2.FromAngle(Mathf.DegToRad(recipe.Turn));
            _way = [.. (recipe.Way ?? []).Select(spot => new Vector2(spot[0], spot[1]) * Metres)];
            var half = _way.Length == 0 ? recipe.Wide * Math.Max(1, recipe.Long) : _way.Max(spot => spot.DistanceTo(_at * Metres)) + recipe.Wide;
            _reach = half * 1.35f + Math.Abs(recipe.High) * 2.4f + 60;
            _level = Math.Max(Lowest, Enumerable.Range(0, 16).Select(turn => _at + Vector2.FromAngle(turn * Mathf.Tau / 16) * recipe.Wide * .8f / Metres).Append(_at).Average(spot => land(spot.X, spot.Y)));
            _needles = recipe.Kind == ClassicLandformKind.Needles ? [.. Needles()] : [];
        }

        internal bool Near(float x, float y) => Math.Abs(x - _at.X) * Metres < _reach && Math.Abs(y - _at.Y) * Metres < _reach;

        internal float Shape(float height, float x, float y) => Recipe.Kind switch
        {
            ClassicLandformKind.Mesa => height + Mesa(x, y),
            ClassicLandformKind.Hogback => height + Hogback(x, y),
            ClassicLandformKind.Cone => height + Cone(x, y),
            ClassicLandformKind.Pan => Pan(height, x, y),
            ClassicLandformKind.Plain => Plain(height, x, y),
            ClassicLandformKind.Sink => Math.Max(Math.Min(height, Lowest), height - Sink(x, y)),
            ClassicLandformKind.Dunes => height + Dunes(x, y),
            ClassicLandformKind.Needles => height + Needle(x, y),
            _ => Math.Max(Math.Min(height, Lowest), height - Canyon(x, y))
        };

        private float Noise(float x, float y, float scale, int octaves, int seed) => ClassicCountryMap.Fractal(x * scale, y * scale, octaves, _seed + seed);

        // A spot as the landform sees it, in metres: along its length and across it.
        private Vector2 Own(float x, float y)
        {
            var off = new Vector2(x - _at.X, y - _at.Y) * Metres;
            return new(off.Dot(_along), off.Dot(_along.Orthogonal()));
        }

        // By how many metres a spot lies outside its edge, which is ragged and cut by gullies.
        private float Outside(float x, float y, float width, int seed)
        {
            var own = Own(x, y);
            var far = new Vector2(own.X / Recipe.Long, own.Y).Length();
            var ragged = (Noise(x, y, .028f, 4, seed) - .5f) * width * 1.7f;
            // Rain has cut into the edge from the top, narrow and deep, and left buttresses between.
            var gully = 1 - Math.Abs(2 * Noise(x, y, .06f, 3, seed + 5) - 1);
            var outside = far - width + ragged + gully * gully * gully * Math.Min(26, width * .42f);
            if (Recipe.Bite <= 0) return outside;
            var bay = width * Recipe.Bite;
            return Math.Max(outside, bay - own.DistanceTo(new(0, -width)) + ragged * .4f);
        }

        /// <summary>One in the middle, nought outside, with a soft edge.</summary>
        internal float Within(float x, float y) => 1 - Mathf.SmoothStep(-.35f * Recipe.Wide, 0, Outside(x, y, Recipe.Wide, 0));
        internal float Crust(float x, float y) => 1 - Mathf.SmoothStep(-14, 6, Outside(x, y, Recipe.Wide, 0));

        // Each bed ends in a cliff with a slope of rubble below it, and the one above stands back from it.
        private float Mesa(float x, float y)
        {
            float rise = 0;
            var high = Recipe.High / Recipe.Steps;
            for (var step = 0; step < Recipe.Steps; step++)
            {
                var width = Recipe.Wide * (1 - .3f * step);
                var outside = Outside(x, y, width, step);
                // The hardest bed stands back a little from the one below it, more in one place than in another.
                var ledge = 3 + 13 * Noise(x, y, .05f, 2, step + 11);
                var upper = 1 - Mathf.SmoothStep(-2.5f - ledge, 2 - ledge, outside);
                var lower = 1 - Mathf.SmoothStep(-1, 4, outside);
                var rubble = 1 - Mathf.SmoothStep(-6, high * 1.8f + 8, outside);
                rise += high * (.33f * upper + .27f * lower + .4f * rubble * rubble);
            }
            return rise * (.93f + .14f * Noise(x, y, .02f, 2, 15));
        }

        private float Hogback(float x, float y)
        {
            var own = Own(x, y);
            var half = Recipe.Wide * Recipe.Long;
            var width = Recipe.Wide;
            if (Math.Abs(own.X) >= half || Math.Abs(own.Y) > 2.5f * width) return 0;
            var ends = 1 - Mathf.SmoothStep(.52f, 1, Math.Abs(own.X) / half);
            var bend = (Noise(own.X, 0, .008f, 2, 1) - .5f) * width * 1.1f;
            var joints = Noise(x, y, .048f, 3, 3) - .5f;
            var across = own.Y + bend + joints * Math.Min(13, .27f * width);

            // Tributaries turn on their way down either flank. Applying a
            // single notch at every distance from the crest cuts a straight
            // vertical face through both slopes and through the debris below.
            var fan = Math.Min(1, Math.Abs(across) / width);
            var channel = own.X + across * (.16f + .52f * (Noise(x, y, .031f, 2, 8) - .5f))
                + (Noise(x, y, .018f, 3, 9) - .5f) * width * .34f;
            var wear = Noise(channel, 7 + across * .46f, .011f, 2, 5);
            var pass = Mathf.SmoothStep(.225f, .515f, wear);
            var teeth = .65f + .71f * Noise(own.X, 3 + across * .32f, .022f, 3, 7);
            var dip = across < 0 ? Math.Max(Recipe.High * .90f, width * .48f) : width;
            var distance = Math.Abs(across) / dip;
            var rock = across < 0 ? 1 - Mathf.SmoothStep(0, 1, distance)
                : MathF.Pow(Math.Max(0, 1 - distance), 1.32f);
            var apron = 1 - Mathf.SmoothStep(0, 1.49f, distance);
            var debris = apron * (.11f + .05f * joints) * Mathf.SmoothStep(.12f, .49f, wear + fan * .11f);
            return Recipe.High * ends * teeth * (.88f * rock * pass + debris);
        }

        private float Cone(float x, float y)
        {
            var own = Own(x, y);
            var gully = Math.Abs(2 * Noise(x, y, .07f, 3, 1) - 1);
            var rim = Recipe.Wide * .3f;
            var far = own.Length() + (Noise(x, y, .02f, 3, 2) - .5f) * Recipe.Wide * .3f;
            var flank = Mathf.Clamp(1 - (far - rim) / (Recipe.Wide - rim), 0, 1);
            // It broke open on one side, where the lava ran out.
            var broken = Mathf.SmoothStep(.55f, .95f, own.Normalized().X) * .55f;
            var bowl = Mathf.SmoothStep(rim, rim * .25f, far) * .5f;
            return Recipe.High * (flank * flank * (1.6f - .6f * flank) * (1 - .16f * (1 - gully) * (1 - flank)) - bowl) * (1 - broken * Mathf.SmoothStep(Recipe.Wide, rim, far));
        }

        private float Pan(float height, float x, float y)
        {
            var outside = Outside(x, y, Recipe.Wide, 0);
            // The lake shrank by stages and left a little step at each.
            var shore = Mathf.SmoothStep(-4, 10, outside) * .4f + Mathf.SmoothStep(16, 26, outside) * .2f + Mathf.SmoothStep(20, 75, outside) * .4f;
            return Mathf.Lerp(_level - Recipe.High + .12f * Noise(x, y, .1f, 2, 9), height, shore);
        }

        private float Plain(float height, float x, float y)
        {
            var rolling = (Noise(x, y, .014f, 3, 9) - .5f) * Recipe.High;
            return Mathf.Lerp(_level + rolling, height, Mathf.SmoothStep(-60, 90, Outside(x, y, Recipe.Wide, 0)));
        }

        private float Sink(float x, float y)
        {
            var outside = Outside(x, y, Recipe.Wide, 0);
            var wall = 1 - Mathf.SmoothStep(-5, 2, outside);
            var fallen = Mathf.SmoothStep(-Recipe.Wide * .75f, -4, outside) * .3f;
            return Recipe.High * wall * (1 - fallen * Noise(x, y, .06f, 3, 3) * 1.6f);
        }

        // The wind comes along its length: each row climbs gently and falls steeply behind its crest.
        private float Dunes(float x, float y)
        {
            const float apart = 46;
            var own = Own(x, y);
            var row = (own.X + (Noise(x, y, .018f, 3, 1) - .5f) * 75) / apart;
            var share = row - MathF.Floor(row);
            var crest = share < .72f ? Mathf.SmoothStep(0, .72f, share) : 1 - Mathf.SmoothStep(.72f, 1, share);
            var size = Mathf.SmoothStep(.25f, .7f, Noise(x, y, .022f, 2, 4));
            return Within(x, y) * (Recipe.High * size * crest + Recipe.High * .35f * size);
        }

        private IEnumerable<(Vector2, float, float)> Needles()
        {
            var count = (int)(Recipe.Wide * Recipe.Long / 5);
            for (var one = 0; one < count; one++)
            {
                float Dice(int number) => ClassicCountryMap.Hash(one, number, _seed);
                var far = MathF.Sqrt(Dice(0));
                var way = Vector2.FromAngle(Dice(1) * Mathf.Tau) * far * Recipe.Wide;
                yield return (new(way.X * Recipe.Long, way.Y), 5 + 7 * Dice(2), Recipe.High * (1.1f - .75f * far) * (.55f + .5f * Dice(3)));
            }
        }

        private float Needle(float x, float y)
        {
            var own = Own(x, y);
            own += new Vector2(Noise(x, y, .16f, 2, 1) - .5f, Noise(x, y, .16f, 2, 2) - .5f) * 9;
            float most = 0;
            foreach (var (at, wide, high) in _needles)
            {
                var outside = own.DistanceTo(at) - wide;
                var stone = 1 - Mathf.SmoothStep(-3, 3, outside);
                var foot = 1 - Mathf.SmoothStep(-2, high * .9f, outside);
                most = Math.Max(most, high * (.7f * stone + .3f * foot * foot));
            }
            return most;
        }

        private float Canyon(float x, float y)
        {
            var spot = new Vector2(x, y) * Metres;
            spot += new Vector2(Noise(x, y, .025f, 3, 1) - .5f, Noise(x, y, .025f, 3, 2) - .5f) * 60;
            var (off, ends) = Beside(spot);
            var ledge = Noise(x, y, .05f, 3, 3) * Recipe.Wide * .5f;
            var floor = 1 - Mathf.SmoothStep(Recipe.Wide * .4f, Recipe.Wide * .4f + 7, off);
            var brim = 1 - Mathf.SmoothStep(Recipe.Wide * .7f + ledge, Recipe.Wide * .7f + ledge + 9, off);
            return Recipe.High * ends * (.5f * floor + .5f * brim);
        }

        // How far a spot is from the way of a gorge, and how deep that is there: it begins and ends at the level of the land.
        private (float Off, float Ends) Beside(Vector2 spot)
        {
            var near = float.PositiveInfinity;
            float gone = 0, at = 0;
            for (var step = 0; step + 1 < _way.Length; step++)
            {
                var along = _way[step + 1] - _way[step];
                var share = Math.Clamp((spot - _way[step]).Dot(along) / along.LengthSquared(), 0, 1);
                var off = spot.DistanceTo(_way[step] + along * share);
                if (off < near) (near, at) = (off, gone + share * along.Length());
                gone += along.Length();
            }
            return (near, Mathf.SmoothStep(0, 110, at) * Mathf.SmoothStep(0, 110, gone - at));
        }
    }
}
