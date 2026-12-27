using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Tools;

/// <summary>One stretch of a flight: from where the camera is to a new place and a new thing to look at.</summary>
internal readonly record struct FlightLeg(Vector3 Eye, Vector3 Aim, float Seconds);

public sealed partial class ClassicLandAudit
{
    private const float EyeHeight = 1.9f;

    /// <summary>
    /// "flight:Town;Town" shows the whole land from high above, comes down into the streets of each town, and goes up again. The towns are
    /// the maps one walks through. Godot's own movie writer makes the film.
    /// </summary>
    private async Task Flight(ClassicCountry country, ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets, string folder, string asked)
    {
        ClassicCountryPlace[] places = [.. asked.Split(':')[1].Split(';').Select(name => country.Map.Places.First(place => place.Name.StartsWith(name, StringComparison.OrdinalIgnoreCase)))];
        var middle = new Vector2(country.Map.Width, country.Map.Height) / 2;
        country.Anchor(middle, Vector3.Zero);
        var towns = places.ToDictionary(place => place, place => Raised(country, catalog, assets, place));
        country.Finish();
        // Until every far copy has given way to its town.
        for (var step = 0; step < 90; step++) country.FarTowns.Advance(1 / 30f, towns.ContainsKey);

        var view = new Camera3D { Fov = 55, Far = 12000, CullMask = towns.Values.First().EyeMask };
        AddChild(view);
        view.MakeCurrent();
        if (asked == $"flight:{places[0].Name}:track")
        {
            var town = towns[places.Single()];
            await RegionalCamera.Run(folder, view, town.Position, eye =>
            {
                country.Look(eye);
                country.FarTowns.Advance((float)GetProcessDeltaTime(), towns.ContainsKey);
            });
            return;
        }
        var over = country.Scene(middle);
        var (eye, aim) = (over + new Vector3(0, 3300, 2700), over + new Vector3(0, 0, 150));
        var kept = 0;
        foreach (var leg in Legs(country, places, towns, eye, aim))
        {
            var (fromEye, fromAim) = (eye, aim);
            for (var seconds = 0f; seconds < leg.Seconds;)
            {
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                seconds += (float)Math.Min(.1, GetProcessDeltaTime());
                (eye, aim) = Between(country, (fromEye, fromAim), leg, Math.Clamp(seconds / leg.Seconds, 0, 1));
                view.LookAtFromPosition(eye, aim);
                country.Look(eye);
                country.FarTowns.Advance((float)GetProcessDeltaTime(), towns.ContainsKey);
            }
            using var shot = GetViewport().GetTexture().GetImage();
            shot.SaveJpg(Path.Combine(folder, $"flight-{kept++:000}.jpg"), .85f);
        }
        GD.Print($"OPENNV_CLASSIC_FLIGHT_PASS towns={places.Length} legs={kept}");
    }

    private ClassicWorldPreview Raised(ClassicCountry country, ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets, ClassicCountryPlace place)
    {
        static ulong Used(RenderingServer.RenderingInfo what) => RenderingServer.GetRenderingInfo(what) >> 20;
        var (clock, before) = (System.Diagnostics.Stopwatch.StartNew(), Used(RenderingServer.RenderingInfo.VideoMemUsed));
        var exit = place.Ways[0].Resolve(catalog);
        var world = ClassicWorldPreview.Build(this, catalog, exit.MapPath, exit.Elevation, sharedAssets: assets);
        if (!world.ShowModels) world.ToggleRepresentation();
        world.ShowPresentationChrome(false);
        world.Distant();
        if (world.Yard is { } yard) country.Growth.Yard(place, yard);
        var ground = ClassicCountryMap.Ground(place.At);
        world.Position = country.Position + new Vector3(ground.X, place.Level + .03f, ground.Y) - ClassicCountry.Middle;
        world.Wear(country, country.Position);
        GD.Print($"OPENNV_CLASSIC_FLIGHT_TOWN {place.Name} map={exit.MapPath} ms={clock.ElapsedMilliseconds} video={Used(RenderingServer.RenderingInfo.VideoMemUsed) - before}MB nodes={world.FindChildren("*", "", true, false).Count}");
        return world;
    }

    private static IEnumerable<FlightLeg> Legs(ClassicCountry country, ClassicCountryPlace[] places, Dictionary<ClassicCountryPlace, ClassicWorldPreview> towns, Vector3 eye, Vector3 aim)
    {
        yield return new(eye, aim, 2.5f);
        foreach (var place in places)
        {
            var middle = country.Scene(place.At);
            var street = Street(towns[place]);
            var along = (street[^1] - street[0]) with { Y = 0 };
            along = along.Normalized();
            yield return new(middle - along * 210 + Vector3.Up * 95, middle, 6.5f);
            yield return new(street[0], street[Math.Min(street.Count - 1, 14)], 5);
            // As fast as somebody runs.
            for (var step = 5; step < street.Count; step += 5)
                yield return new(street[step], street[Math.Min(street.Count - 1, step + 14)] + along * 4, street[step].DistanceTo(street[step - 5]) / 4.5f);
            yield return new(middle + along * 170 + Vector3.Up * 120, middle, 4);
        }
        yield return new(eye, aim, 7);
    }

    // The longest way through a town that keeps clear of its walls.
    private static List<Vector3> Street(ClassicWorldPreview world)
    {
        var walkable = world.Navigation.Walkable;
        var open = Enumerable.Range(0, ClassicHexGrid.Count).Where(tile => walkable.Contains(tile) && !world.Covered(tile) && Fo1HexMath.Neighbors(tile).All(next => walkable.Contains(next) && Fo1HexMath.Neighbors(next).All(walkable.Contains))).ToHashSet();
        if (open.Count == 0) throw new InvalidDataException("The town has no open street.");
        var centre = open.MinBy(tile => Fo1HexMath.Center(tile).DistanceTo(ClassicCountry.Middle));
        var from = Ways(centre, open).MaxBy(row => row.Value.Steps).Key;
        var ways = Ways(from, open);
        var at = ways.MaxBy(row => row.Value.Steps).Key;
        var line = new List<Vector3>();
        for (; at != from; at = ways[at].Before) line.Add(world.Position + Fo1HexMath.Center(at) + Vector3.Up * EyeHeight);
        // Nobody walks in the corners of hexes.
        return [.. Enumerable.Range(0, Math.Min(line.Count, 70)).Select(spot => line.GetRange(Math.Max(0, spot - 4), Math.Min(line.Count, spot + 5) - Math.Max(0, spot - 4))).Select(near => near.Aggregate((one, other) => one + other) / near.Count)];
    }

    private static Dictionary<int, (int Before, int Steps)> Ways(int from, HashSet<int> open)
    {
        var known = new Dictionary<int, (int Before, int Steps)> { [from] = (from, 0) };
        var pending = new Queue<int>([from]);
        while (pending.TryDequeue(out var tile))
            foreach (var next in Fo1HexMath.Neighbors(tile))
                if (open.Contains(next) && known.TryAdd(next, (tile, known[tile].Steps + 1))) pending.Enqueue(next);
        return known;
    }

    // Heights are crossed evenly by how often they halve, so that the ground comes up steadily; what lies below is reached before the fall ends.
    private static (Vector3 Eye, Vector3 Aim) Between(ClassicCountry country, (Vector3 Eye, Vector3 Aim) from, FlightLeg to, float part)
    {
        var isWalk = from.Eye.DistanceTo(to.Eye) < 12;
        var eased = isWalk ? part : part * part * (3 - 2 * part);
        var isFall = to.Eye.Y < from.Eye.Y - 20;
        var across = isWalk ? part : Mathf.SmoothStep(0, 1, Math.Min(1, part * (isFall ? 1.35f : 1)));
        var level = from.Eye.Lerp(to.Eye, across);
        float Above(Vector3 at) => Math.Max(EyeHeight, at.Y - country.Foot(at).Y);
        var height = Above(from.Eye) * MathF.Pow(Above(to.Eye) / Above(from.Eye), eased);
        var eye = isWalk ? level : level with { Y = country.Foot(level).Y + height };
        return (eye, from.Aim.Lerp(to.Aim, eased));
    }
}
