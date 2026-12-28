using System.Collections.Concurrent;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Something that stands on the open land: how, at which spot of the map, and the radius in metres nobody walks through there.</summary>
internal readonly record struct ClassicCountryPlant(Transform3D Place, Vector2 At, float Solid);

/// <summary>
/// Knows what stands where on the open land. That follows from the spot alone, so everything is there again on the way back.
/// The land is laid out in squares for each kind, and each square has one chance to hold one of it.
/// </summary>
internal sealed class ClassicCountryPlanting(ClassicCountryTerrain map, IReadOnlyList<Vector2> boards)
{
    private readonly ConcurrentDictionary<ClassicCountryPlace, ClassicCountryYard> _yards = [];

    /// <summary>The ground of a map is known now, and brush can grow where nobody built.</summary>
    /// <returns>Whether that is news.</returns>
    internal bool Learn(ClassicCountryPlace place, ClassicCountryYard yard)
    {
        if (_yards.TryGetValue(place, out var known) && known == yard) return false;
        _yards[place] = yard;
        return true;
    }

    /// <summary>What the chance of one square comes to, or nothing.</summary>
    internal ClassicCountryPlant? In(int column, int row, ClassicCountryKind kind, ClassicCountryModel model, int seed)
    {
        float Dice(int number) => ClassicCountryMap.Hash(column, row, seed * 31 + number);
        var at = new Vector2(column + Dice(0), row + Dice(1)) * kind.Every / ClassicCountryMap.Metres;
        if (!Within(at) || map.Water[Cell(at)] || !map.Dry(at)) return null;

        var turn = Dice(2) * Mathf.Tau;
        var chance = kind.Ground switch
        {
            ClassicCountryGround.Grass => Moist(at, seed),
            ClassicCountryGround.Open => Math.Max(Lone(at), kind.Solid > 0 ? Moist(at, seed) : Moist(at, seed) * Clumped(at, seed)),
            ClassicCountryGround.Slope => Rough(at, seed),
            _ => Beside(kind, ref at, ref turn, Dice)
        };
        chance *= Rooted(at);
        if (Dice(3) >= chance || !Room(at, kind, model)) return null;

        var size = Mathf.Lerp(kind.Least, kind.Most, Dice(4));
        if (kind.Solid > 0 && !map.ClearOfRoad(at, Math.Max(kind.Solid, model.Half) * size)) return null;
        return Stood(at, kind, model, size, new Basis(Vector3.Up, turn)) is { } place ? new(place, at, kind.Solid * size) : null;
    }

    private bool Within(Vector2 at) => at.X >= 2 && at.Y >= 2 && at.X < map.Width - 2 && at.Y < map.Height - 2;
    private int Cell(Vector2 at) => (int)at.Y * map.Width + (int)at.X;
    private float Road(Vector2 at) => map.Road[Cell(at)] * ClassicCountryMap.Metres;
    private static float Thick(Vector2 at, int seed) => ClassicCountryMap.Fractal(at.X * .02f, at.Y * .02f, 3, seed % 5 + 50);

    // Most of what grows stands along the washes and in the hollows, and nothing in the bed itself.
    private float Moist(Vector2 at, int seed)
    {
        if (Road(at) < 6) return 0;
        var wash = map.Washes[Cell(at)];
        if (wash > .5f) return 0;
        var damp = 1.6f * wash + Math.Clamp(map.Hollow[Cell(at)] * .1f, -.25f, .25f);
        return Mathf.SmoothStep(.38f, .66f, Thick(at, seed) - .07f + .3f * damp) * (1 - .55f * map.Rugged[Cell(at)]) * (map.Slope(at) > .5f ? .15f : 1);
    }

    // Even the driest flat has a lone bush here and there, and on others they stand as far as one can see, each with room for its roots;
    // only the bed of a wash has none.
    private float Lone(Vector2 at)
    {
        if (Road(at) < 6 || map.Washes[Cell(at)] > .5f || map.Slope(at) > .5f) return 0;
        return Mathf.Lerp(.07f, .42f, Mathf.SmoothStep(.44f, .62f, ClassicCountryMap.Fractal(at.X * .011f, at.Y * .011f, 3, 57)));
    }

    // Nothing takes root in the crust of a dry lake, and little in blown sand.
    private float Rooted(Vector2 at)
    {
        var (crust, sand) = map.Cover((int)at.X, (int)at.Y);
        return (1 - Mathf.SmoothStep(.2f, .8f, crust)) * (1 - .9f * sand);
    }

    // Bushes stand together, with bare ground between.
    private static float Clumped(Vector2 at, int seed) => Mathf.SmoothStep(.42f, .6f, ClassicCountryMap.Fractal(at.X * .13f, at.Y * .13f, 2, seed % 3 + 70));

    private float Rough(Vector2 at, int seed) => Road(at) < 9 ? 0 :
        Mathf.SmoothStep(.25f, .6f, map.Rugged[Cell(at)] * .5f + map.Slope(at) * .8f) * Mathf.SmoothStep(.22f, .5f, Thick(at, seed)) + .06f;

    // Moved over to stand beside the nearest road, or not there at all.
    private float Beside(ClassicCountryKind kind, ref Vector2 at, ref float turn, Func<int, float> dice)
    {
        var ruin = kind.Ground == ClassicCountryGround.Ruin;
        var road = Road(at);
        // Candidate position is fractional. Interpolate the setback instead of
        // using the distance at the north-west corner, up to 4.24 metres away.
        var u = at.X - (int)at.X;
        var v = at.Y - (int)at.Y;
        road = Mathf.Lerp(Mathf.Lerp(road, Road(at + Vector2.Right), u),
            Mathf.Lerp(Road(at + Vector2.Down), Road(at + Vector2.One), u), v);
        if (road > (ruin ? 60 : kind.Every * .9f) || road < .1f) return 0;
        var cell = Cell(at);
        var away = new Vector2(map.Road[cell + 1] - map.Road[cell - 1], map.Road[cell + map.Width] - map.Road[cell - map.Width]);
        if (away.LengthSquared() < .01f) return 0;
        away = away.Normalized();
        var aside = ruin ? 17 + 14 * dice(5) : kind.Board ? 11 : dice(5) < .3f ? 4.2f : 5 + 3 * dice(5);
        at += away * (aside - road) / ClassicCountryMap.Metres;
        if (!Within(at) || !map.Dry(at) || map.Slope(at) > .28f) return 0;

        var ground = ClassicCountryMap.Ground(away);
        var across = Mathf.Atan2(ground.X, ground.Y);
        turn = ruin ? across + (dice(6) < .5f ? 0 : Mathf.Pi) + (dice(7) - .5f) * .4f : across + Mathf.Pi / 2 + (dice(6) - .5f) * (kind.Board ? .5f : 1.6f);
        return .8f;
    }

    private bool Room(Vector2 at, ClassicCountryKind kind, ClassicCountryModel model)
    {
        var grass = kind.Ground == ClassicCountryGround.Grass;
        // Earth that steep does not hold a root.
        if (kind.Ground is ClassicCountryGround.Grass or ClassicCountryGround.Open && map.Slope(at) > (grass ? .62f : .8f)) return false;
        // Grass grows between the things people left; nothing bigger does.
        if (!grass && map.Sites.Any(site => site.Holds(at, kind.Solid))) return false;
        // Boards have to be read, so whatever is higher than grass keeps away from them.
        var ground = ClassicCountryMap.Ground(at);
        if (grass && map.Sites.Any(site => site.Paved(ground, Math.Clamp(model.Half * .4f, .08f, .85f)))) return false;
        var clear = kind.Solid > 0 || model.Box.End.Y > .7f ? 15 : 2.2f;
        if (boards.Any(board => board.DistanceSquaredTo(ground) < clear * clear)) return false;
        if (map.IsTaken(at, 5 + Math.Max(kind.Solid, model.Half))) return false;
        return !map.Places.Any(place => Taken(place, at, kind, model.Half)) && !(map.Clearing is { } here && Taken(here, at, kind, model.Half));
    }

    private bool Taken(ClassicCountryPlace place, Vector2 at, ClassicCountryKind kind, float half)
    {
        if (ClassicCountryMap.Outside(place, at) >= 5 + Math.Max(kind.Solid, 9)) return false;
        var off = ClassicCountryMap.Ground(at) - ClassicCountryMap.Ground(place.At);
        var known = _yards.TryGetValue(place, out var yard);
        // Nothing stands in the air over a gorge, nor half over its edge.
        if (known && yard!.Open(off, Math.Clamp(half * .7f, .5f, 9))) return true;
        if (ClassicCountryMap.Outside(place, at) >= 5 + kind.Solid) return false;
        // The bigger things would stand in the way of whoever walks there.
        return !known || kind.Solid > 1 || !yard!.Grows(off, kind.Solid > 0);
    }

    // Puts it on the ground so that no part of it hangs in the air, or not at all.
    private Transform3D? Stood(Vector2 at, ClassicCountryKind kind, ClassicCountryModel model, float size, Basis turned)
    {
        var ground = ClassicCountryMap.Ground(at);
        var height = map.HeightAt(at);
        var stands = (kind.Upright || kind.Solid >= 5 ? turned : Leaning(at) * turned).Scaled(Vector3.One * size);
        if (kind is { Rock: true, Solid: > 0 })
        {
            // Its underside is in the ground all the way across, and enough of it still looks out.
            height -= Math.Max(0, Gap(ground, height, model.Box, stands) + .15f * size);
            if (height + model.Box.End.Y * size < map.HeightAt(at) + .2f) return null;
        }
        else if (kind.Solid >= 2) height = Lowest(at, model.Half * size);
        else if (Hanging(at, height, Math.Min(model.Half * size, 1.6f), kind.Upright) is > -.5f and var hangs) height += hangs;
        else return null;
        return new(stands, new(ground.X, height - kind.Sunk * size, ground.Y));
    }

    // How far the underside of something is above the ground where it is farthest from it.
    private float Gap(Vector2 ground, float height, Aabb box, Basis stands)
    {
        var most = float.NegativeInfinity;
        var middle = box.GetCenter();
        for (var across = -2; across <= 2; across++)
            for (var along = -2; along <= 2; along++)
            {
                var foot = stands * new Vector3(middle.X + box.Size.X * across * .21f, box.Position.Y, middle.Z + box.Size.Z * along * .21f);
                most = Math.Max(most, height + foot.Y - map.HeightAt(ClassicCountryMap.Map(ground + new Vector2(foot.X, foot.Z))));
            }
        return most;
    }

    // Something wide sits as low as the lowest ground under it.
    private float Lowest(Vector2 at, float half)
    {
        var lowest = map.HeightAt(at);
        for (var side = 0; side < 16; side++)
            lowest = Math.Min(lowest, map.HeightAt(at + Vector2.FromAngle(side % 8 * Mathf.Tau / 8) * half * (side < 8 ? .45f : .85f) / ClassicCountryMap.Metres));
        return lowest;
    }

    // Over the brow of a bank one half of a tuft would stand in the air. How much lower it has to sit so that it does not.
    private float Hanging(Vector2 at, float height, float half, bool upright)
    {
        var wide = half * (upright ? .35f : .8f) / ClassicCountryMap.Metres;
        float hangs = 0;
        for (var side = 0; side < 4; side++)
        {
            var way = Vector2.FromAngle(side * Mathf.Pi / 4) * wide;
            float one = map.HeightAt(at + way) - height, other = map.HeightAt(at - way) - height;
            hangs = Math.Min(hangs, upright ? Math.Min(one, other) : (one + other) / 2);
        }
        return hangs;
    }

    private Basis Leaning(Vector2 at)
    {
        var east = (map.HeightAt(at + Vector2.Right * .5f) - map.HeightAt(at - Vector2.Right * .5f)) / ClassicCountryMap.Metres;
        var south = (map.HeightAt(at + Vector2.Down * .5f) - map.HeightAt(at - Vector2.Down * .5f)) / ClassicCountryMap.Metres;
        var level = -(ClassicCountryMap.East * east + ClassicCountryMap.South * south);
        var up = new Vector3(level.X, 1, level.Y).Normalized();
        return up.Y < .9999f ? new(Vector3.Up.Cross(up).Normalized(), Vector3.Up.AngleTo(up)) : Basis.Identity;
    }
}
