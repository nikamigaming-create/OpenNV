using System.Diagnostics;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Country;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

/// <summary>Walks through every built stretch of the land of an owned Fallout Tactics, by the same rules as in the game and without a picture.</summary>
internal static class TacticsCountryProbe
{
    private const float Unit = TacticsPoint.Metres;

    internal static void Owned(string root, string plan)
    {
        using var install = new TacticsInstall(root);
        var content = new TacticsContent(install);
        var roads = new TacticsRoads(TacticsProvince.Read(install, content.Campaign));
        var table = OpenNV.Runtime.Campaigns.Tactics.Scenery.TacticsSceneryTable.Read(File.ReadAllBytes(plan));
        foreach (var stretch in TacticsStretch.Built)
        {
            var clock = Stopwatch.StartNew();
            // What the land is painted in changes nothing about where one can go.
            var land = TacticsCountryside.Read(content, roads, stretch, table, (_, side) => new byte[side * side * 4]);
            Console.WriteLine($"TACTICS_COUNTRY {stretch.Name} read={clock.ElapsedMilliseconds}ms");
            foreach (var town in land.Towns) CheckSeam(land, town);
            Walk(content, land, roads);
        }
        Console.WriteLine("OPENNV_TACTICS_COUNTRY_PASS");
    }

    /// <summary>At the rim of a town the land has the height of its ground, and farther out it goes over into the hills without a step.</summary>
    private static void CheckSeam(TacticsCountryside land, TacticsTown town)
    {
        const float Each = .75f;
        var field = town.Field;
        float worst = 0, steepest = 0;
        for (var x = field.Position.X; x <= field.End.X; x += Each) Out(new(x, field.Position.Y), Vector2.Up, new(x, field.End.Y), Vector2.Down);
        for (var y = field.Position.Y; y <= field.End.Y; y += Each) Out(new(field.Position.X, y), Vector2.Left, new(field.End.X, y), Vector2.Right);
        if (worst > .01f) throw new InvalidDataException($"The land lies {worst:0.00} m off the rim of {town.District.Node.File}.");
        CheckStrip(land, town);
        Console.WriteLine($"TACTICS_COUNTRY_SEAM {town.District.Node.File} field={field} steepest={steepest:0.00} madeUp={town.Rim.MadeUp.Count} triangles={land.Seams[town].Triangles}");

        void Out(Vector2 one, Vector2 way, Vector2 other, Vector2 back)
        {
            foreach (var (from, to) in new[] { (one, way), (other, back) })
            {
                var last = town.Rim.HeightAt(town.OnRim(from)) + town.Metres.Y;
                worst = Math.Max(worst, Math.Abs(land.Ground.HeightOn(from) - last));
                for (var far = Each; far <= TacticsCountryGround.Seam + 6; far += Each)
                {
                    var next = land.Ground.HeightOn(from + to * far);
                    steepest = Math.Max(steepest, Math.Abs(next - last) / Each);
                    last = next;
                }
            }
        }
    }

    /// <summary>What is drawn round a town looks up everywhere and lies where people walk, so that nobody sinks into it or falls through.</summary>
    private static void CheckStrip(TacticsCountryside land, TacticsTown town)
    {
        const float Dip = .05f;
        var strip = land.Seams[town];
        if (strip.Triangles == 0 || strip.Normals().Any(normal => !normal.IsFinite() || normal.Y <= 0)) throw new InvalidDataException($"The strip round {town.District.Node.File} is not whole.");
        for (var point = 0; point < strip.Count; point++)
        {
            var place = strip[point] + town.Metres;
            var ground = new Vector2(place.X, place.Z);
            if (town.Distance(ground) > 0 && Math.Abs(land.Ground.HeightOn(ground) - place.Y) > Dip) throw new InvalidDataException($"The strip round {town.District.Node.File} lies off the ground at {place}.");
        }
    }

    private static void Walk(TacticsContent content, TacticsCountryside land, TacticsRoads roads)
    {
        var outfitter = new TacticsOutfitter(content);
        TacticsTraveller[] squad = [outfitter.Recruit("entities/characters/demo/bos_03_smg.ent"), outfitter.Recruit("entities/recruits/hf03.ent")];
        var links = roads.Links.Where(link => IsHere(link.A) && IsHere(link.B)).ToArray();
        if (links.Length == 0) throw new InvalidDataException("No road joins the places of this stretch.");
        foreach (var link in links) Follow(link.Course, $"{Name(link.A)}-{Name(link.B)}");
        foreach (var way in roads.WaysOut.Where(way => IsHere(way.From))) Follow(way.Course, $"{Name(way.From)}-{way.Name}");
        foreach (var town in land.Towns) Enter(town);

        bool IsHere(int place) => land.Stretch.HasTown(roads.Country.Places[place].Node.File) || land.Stretch.HasDoor(roads.Country.Places[place].Node.File);
        string Name(int place) => roads.Country.Places[place].Survey.Mission;

        // From each bend of the road to the next, up to where the land of this stretch ends.
        void Follow(System.Numerics.Vector2[] course, string name)
        {
            var spots = Along(course).Select(land.Ground.Dot).Where(IsInside).Select(OnLand).ToArray();
            var play = TacticsAfield.Begin(land.Board(), squad, [At(spots[0])], 7);
            var clock = Stopwatch.StartNew();
            var slowest = 0L;
            var first = play.Command.Members[0];
            foreach (var spot in spots.Skip(1))
            {
                var asked = Stopwatch.StartNew();
                foreach (var soldier in play.Command.Members)
                    if (!play.Legs.Send(soldier, spot, 12, runs: true)) throw new InvalidDataException($"Nobody gets from {soldier.Spot} to {spot} on the way {name}.");
                slowest = Math.Max(slowest, asked.ElapsedMilliseconds);
                var begun = play.Seconds;
                while (play.Command.Members.Any(soldier => soldier.Task is not null))
                {
                    play.Advance(.2);
                    if (play.Seconds - begun > 60) throw new InvalidDataException($"Somebody stands still at {first.Spot} on the way {name}.");
                }
            }
            CheckSave(land, squad, play, name);
            Console.WriteLine($"TACTICS_COUNTRY_WALK {name} from={spots[0].Metres()} to={first.Spot.Metres()} seconds={play.Seconds:0} way={slowest}ms all={clock.ElapsedMilliseconds}ms");
        }

        TacticsSpot OnLand(Vector2 at)
        {
            var ground = ClassicCountryTerrain.Ground(at);
            return new Vector3(ground.X, land.Ground.HeightAt(at), ground.Y).Units();
        }

        // Through one of its ways into the middle of the town, as far as its own map lets one go.
        void Enter(TacticsTown town)
        {
            var entered = 0;
            foreach (var door in town.District.Doors)
            {
                var at = land.Ground.Dot(door);
                var play = TacticsAfield.Begin(land.Board(), squad, [At(OnLand(at))], 7);
                var first = play.Command.Members[0];
                var centre = town.Field.GetCenter();
                var inwards = (new Vector2(first.Spot.Metres().X, first.Spot.Metres().Z)).DirectionTo(centre) * 24;
                var goal = first.Spot.Metres() + new Vector3(inwards.X, 0, inwards.Y);
                if (play.Legs.Send(first, goal.Units(), 24, runs: true)) entered++;
            }
            Console.WriteLine($"TACTICS_COUNTRY_TOWN {town.District.Node.File} doors={town.District.Doors.Count()} entered={entered}");
            if (entered == 0) throw new InvalidDataException($"Nobody can go into {town.District.Node.File} from the land.");
        }
    }

    private static TacticsArrival At(TacticsSpot spot) => new(spot, new(0, 0, 1), TacticsStance.Stand);

    private static bool IsInside(Vector2 at) => at.X > 10 && at.Y > 10 && at.X < TacticsCountryside.Side - 10 && at.Y < TacticsCountryside.Side - 10;

    private static IEnumerable<System.Numerics.Vector2> Along(System.Numerics.Vector2[] course)
    {
        const float Each = 30;
        foreach (var (from, to) in course.Zip(course.Skip(1)))
        {
            var steps = Math.Max(1, (int)MathF.Ceiling(System.Numerics.Vector2.Distance(from, to) / Each));
            for (var step = 0; step < steps; step++) yield return System.Numerics.Vector2.Lerp(from, to, (float)step / steps);
        }
        yield return course[^1];
    }

    /// <summary>A walk that is saved and loaded goes on from the same spot with the same people.</summary>
    private static void CheckSave(TacticsCountryside land, TacticsTraveller[] squad, TacticsPlay play, string name)
    {
        var written = JsonSerializer.SerializeToUtf8Bytes(play.Save(land.Stretch.Name, squad), TacticsSave.Options);
        var read = JsonSerializer.Deserialize<TacticsSave>(written, TacticsSave.Options) ?? throw new InvalidDataException("The save is empty.");
        var again = TacticsAfield.Begin(land.Board(), read.Squad, [At(play.Command.Members[0].Spot)], 11);
        again.Restore(read);
        if (TacticsStretch.Named(read.Mission) != land.Stretch || !again.Command.Members.Select(member => (member.Spot, member.HitPoints, member.Sheet.Name))
            .SequenceEqual(play.Command.Members.Select(member => (member.Spot, member.HitPoints, member.Sheet.Name))))
            throw new InvalidDataException($"The walk {name} is another one once it is loaded.");
    }
}
