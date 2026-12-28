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
            foreach (var lot in stretch.Lots) CheckLot(land.Ground, lot);
            Walk(content, land, roads);
            foreach (var town in land.Towns) CheckReturn(land, town);
            foreach (var town in land.Towns) CheckPace(content, town);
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

    /// <summary>A town whose doors were changed by the squad is still found in its land.</summary>
    private static void CheckReturn(TacticsCountryside land, TacticsTown town)
    {
        town.Leave([]);
        if (!land.Seams.ContainsKey(town)) throw new InvalidDataException($"The land does not know {town.District.Node.File} again after the squad was there.");
    }

    /// <summary>Whatever the people of a town are up to, no picture has to wait long for them.</summary>
    private static void CheckPace(TacticsContent content, TacticsTown town)
    {
        const double Each = .1, Seconds = 30, Longest = 200;
        var play = (town.Setup with { Squad = [new TacticsOutfitter(content).Recruit("entities/characters/demo/bos_03_smg.ent")] }).Begin(7, _ => { });
        var slowest = 0d;
        for (var gone = 0d; gone < Seconds; gone += Each)
        {
            while (play.Story.Windows.Count > 0) play.CloseWindow();
            var begun = Stopwatch.GetTimestamp();
            play.Advance(Each);
            slowest = Math.Max(slowest, Stopwatch.GetElapsedTime(begun).TotalMilliseconds);
        }
        Console.WriteLine($"TACTICS_COUNTRY_PACE {town.District.Node.File} people={play.Soldiers.Count} played={play.Seconds:0}s slowest={slowest:0}ms");
        if (slowest > Longest) throw new InvalidDataException($"{town.District.Node.File} holds everything up for {slowest:0} ms.");
    }

    /// <summary>What is kept free is level, dry and beside a road, but no part of one.</summary>
    private static void CheckLot(TacticsCountryGround ground, TacticsLot lot)
    {
        const float Each = 1.5f, Uneven = .01f, Beside = 30;
        var middle = ClassicCountryTerrain.Ground(lot.Dot - ground.Corner);
        var level = ground.HeightOn(middle);
        var road = float.PositiveInfinity;
        for (var x = -lot.Side / 2; x <= lot.Side / 2; x += Each)
            for (var z = -lot.Side / 2; z <= lot.Side / 2; z += Each)
            {
                var spot = middle + new Vector2(x, z);
                var at = ClassicCountryTerrain.Map(spot);
                if (Math.Abs(ground.HeightOn(spot) - level) > Uneven || !ground.Dry(at)) throw new InvalidDataException($"{lot.Name} is not level at {spot}.");
                road = Math.Min(road, ground.Road[(int)at.Y * ground.Width + (int)at.X] * ClassicCountryTerrain.Metres);
            }
        Console.WriteLine($"TACTICS_COUNTRY_LOT {lot.Name} dot={lot.Dot} middle={middle} level={level:0.00} side={lot.Side:0.0} road={road:0.0}");
        if (road is < 5 or > Beside) throw new InvalidDataException($"{lot.Name} does not lie beside a road.");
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
        foreach (var lot in land.Stretch.Lots) Visit(lot);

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

        // From the nearest spot of a road.
        void Visit(TacticsLot lot)
        {
            var middle = new Vector2(lot.Dot.X, lot.Dot.Y) - land.Ground.Corner;
            var road = roads.Links.Select(link => link.Course).Concat(roads.WaysOut.Select(way => way.Course)).SelectMany(Along).Select(land.Ground.Dot).MinBy(spot => spot.DistanceTo(middle));
            var play = TacticsAfield.Begin(land.Board(), squad, [At(OnLand(road))], 7);
            if (!play.Legs.Send(play.Command.Members[0], OnLand(middle), 2, runs: true)) throw new InvalidDataException($"Nobody gets from the road to {lot.Name}.");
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
