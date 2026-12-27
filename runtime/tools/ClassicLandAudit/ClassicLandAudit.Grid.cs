using System.Diagnostics;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// The survey: the whole land in numbered squares, each looked at from above and from four sides and scanned with rays.
/// Leaves overview.jpg, and for every square a sheet of pictures (square-012.jpg) and its findings, one to a line
/// (square-012.jsonl). A survey of the whole land clears away the last one; one of a few squares replaces only those.
/// </summary>
public sealed partial class ClassicLandAudit
{
    // Two campaigns together stay below three hundred megabytes.
    private const long MostBytes = 145_000_000;
    private const float Quality = .8f;

    private async Task Survey(ClassicCountry country, ClassicMapCatalog catalog, ClassicOwnedWorldAssets assets, string folder, string asked)
    {
        if (DisplayServer.GetName() == "headless") throw new InvalidOperationException("A survey needs a renderer: without one there are neither pictures nor things to measure.");
        var grid = new LandGrid(country.Map);
        var squares = grid.Chosen(asked);
        var side = grid.Squares[0].Metres;
        GD.Print($"OPENNV_CLASSIC_GRID squares={grid.Squares.Length} columns={grid.Columns} rows={grid.Rows} metres={side.X:f0}x{side.Y:f0} asked={squares.Length}");
        if (squares.Length == grid.Squares.Length) foreach (var old in Directory.EnumerateFiles(folder, "square-*").ToArray()) File.Delete(old);

        var air = ClassicCountrySky.Air();
        AddChild(new WorldEnvironment { Environment = air });
        AddChild(ClassicCountrySky.Sun());
        // A town brings a camera of its own, and the window would draw everything a second time through that.
        GetViewport().Disable3D = true;
        var pictures = new LandPictures();
        AddChild(pictures);
        var towns = new LandTowns(this, country, catalog, assets);
        await Overview(country, grid, pictures, air, folder);
        foreach (var square in squares)
        {
            var clock = Stopwatch.StartNew();
            country.Anchor(square.Middle, Vector3.Zero);
            await towns.Raise(square);
            var (ground, findings, checks, report, sight) = await Scan(country, towns, square);
            var scanned = clock.ElapsedMilliseconds;
            using (var sheet = await Sheet(country, pictures, square, ground, findings)) Save(sheet, folder, Called(square) + ".jpg");
            await Details(country, pictures, square, ground, findings, checks, folder, sight);
            File.WriteAllLines(Path.Combine(folder, Called(square) + ".jsonl"), findings.Select((finding, index) => Line(square, index + 1, finding)));
            File.WriteAllText(Path.Combine(folder, Called(square) + ".survey.json"), report);
            GD.Print($"OPENNV_CLASSIC_GRID_SQUARE {square.Number} towns={string.Join('+', towns.Whole.Keys.Where(square.Meets).Select(place => place.Name))} " +
                $"{string.Join(' ', findings.GroupBy(finding => finding.Kind).Select(kind => $"{kind.Key}={kind.Count()}"))} scan={scanned}ms whole={clock.ElapsedMilliseconds}ms");
        }
        foreach (var row in country.Sites.Missing) GD.Print("  missing " + row);
        GD.Print($"OPENNV_CLASSIC_GRID_PASS squares={squares.Length} bytes={Written(folder)}");
    }

    private static string Called(LandSquare square) => $"square-{square.Number:000}";
    private static long Written(string folder) => new DirectoryInfo(folder).EnumerateFiles().Sum(file => file.Length);

    private static void Save(Image picture, string folder, string name)
    {
        if (picture.SaveJpg(Path.Combine(folder, name), Quality) != Error.Ok) throw new IOException("The picture could not be written: " + name);
        if (Written(folder) > MostBytes) throw new IOException($"The survey has grown beyond {MostBytes} bytes.");
    }

    private static async Task Overview(ClassicCountry country, LandGrid grid, LandPictures pictures, Godot.Environment air, string folder)
    {
        var middle = new Vector2(country.Map.Width, country.Map.Height) / 2;
        country.Anchor(middle, Vector3.Zero, 0);
        country.Growth.Look(middle);
        country.Finish();
        // From so high up the haze would cover everything.
        air.FogEnabled = false;
        using (var whole = await pictures.Whole(grid, country.Map, "")) Save(whole, folder, "overview.jpg");
        air.FogEnabled = true;
    }

    private async Task<(LandGround Ground, LandFinding[] Findings, LandFinding[] Checks, string Report, LandSight Sight)> Scan(ClassicCountry country, LandTowns towns, LandSquare square)
    {
        country.Growth.Look(square.Middle);
        country.Finish();
        // What was taken away is gone from the scene with the end of the frame.
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        var toSquare = square.Stands(country.Position).AffineInverse();
        var shapes = new LandShapes();
        // Keep a multipart structure together whenever any part can touch the scan.
        var built = LandThings.Built(country, towns).Where(thing =>
            thing.Pieces.Any(piece => LandGround.Reaches(square.Metres, toSquare * piece.At, piece.Mesh)));
        LandThing[] things = [.. LandThings.Grown(country, square), .. built];
        var ground = new LandGround(square.Metres, toSquare, LandThings.Terrain(country), shapes);
        var faults = new List<LandFinding>();
        var checks = new List<LandFinding>();
        var heights = ground.Check(country.Map, square, faults);
        ground.Add(toSquare, LandThings.Floors(towns), shapes);
        // Isolated jumps are a test of the walking ground. A cliff cut has
        // its own full-depth samples and deck test, including missing bed.
        faults.AddRange(ground.Faults());
        var cuts = ground.Cutaways(country, towns, toSquare, shapes, faults, checks);
        faults.AddRange(LandStance.Faults(things, ground, square.Metres, toSquare, shapes, checks));
        faults.AddRange(LandWalls.Faults(things, ground, square.Metres, toSquare, shapes));
        var roads = LandRoads.Inspect(country, towns, square, faults);
        var wanted = country.Map.Places.Where(place => !place.Under && !place.AtSea && square.Meets(place)).ToArray();
        var report = JsonSerializer.Serialize(new
        {
            square.Number,
            Cells = new[] { square.Cells.Position.X, square.Cells.Position.Y, square.Cells.End.X, square.Cells.End.Y },
            Towns = wanted.Where(towns.Whole.ContainsKey).Select(place => place.Name),
            MissingTowns = wanted.Where(place => !towns.Whole.ContainsKey(place)).Select(place => place.Name),
            MissingSites = country.Sites.Missing,
            MissingGrowth = country.Growth.Missing,
            Measured = things.Length,
            Built = things.Count(thing => thing.Built),
            Heights = heights,
            Cuts = cuts,
            Roads = roads,
            Contacts = checks.Select((row, i) => new
            {
                Number = 5001 + i,
                row.Place,
                row.Model,
                Base = MathF.Round(row.Metres, 4),
            }),
            Approaches = wanted.Where(place => place.Streets != null).Select(place => new { place.Name, place.Streets!.ExteriorLinks, place.Streets.Sealed }),
            Sealed = wanted.Where(place => place.Streets is { Sealed: true }).Select(place => place.Name),
            Findings = faults.Count,
        });
        return (ground, [.. faults], [.. checks], report, new LandSight(things, shapes));
    }

    // Above, north and east; south, west and the scan.
    private static async Task<Image> Sheet(ClassicCountry country, LandPictures pictures, LandSquare square, LandGround ground, LandFinding[] findings)
    {
        const int across = 3;
        var size = LandPictures.Shot;
        var sheet = Image.CreateEmpty(across * size.X, 2 * size.Y, false, Image.Format.Rgb8);
        var place = 0;
        void Put(Image picture)
        {
            using (picture) sheet.BlitRect(picture, new(Vector2I.Zero, size), new(place % across * size.X, place / across * size.Y));
            place++;
        }
        Grow(square.Middle);
        Put(await pictures.Above(square, ground.Highest + country.Position.Y));
        var middle = Vector3.Up * (ground.Middle + country.Position.Y);
        foreach (var (name, way) in LandPictures.Sides)
        {
            var eye = LandPictures.Eye(square, middle, way);
            Grow(country.MapPoint(eye));
            Put(await pictures.Side(square, name, eye, middle));
        }
        using var chart = ground.Chart(size.Y);
        Put(await pictures.Findings(square, chart, findings));
        return sheet;

        // The grass stands there as it does for somebody who flies where the picture is taken from.
        void Grow(Vector2 from)
        {
            country.Growth.Look(from);
            country.Growth.Finish();
        }
    }

    // Keep one pair of walk-height views per square. In a town also look through each suspicious joint
    // from both directions. Photograph a misplaced object as a whole, including the ground underneath it.
    private static async Task Details(ClassicCountry country, LandPictures pictures, LandSquare square, LandGround ground, LandFinding[] findings, LandFinding[] checks, string folder, LandSight sight)
    {
        var anchor = square.Stands(country.Position);
        var name = Called(square);
        var kept = new HashSet<string>();
        var centre = square.Metres * .5f;
        var east = new Vector3(.83f, 0, .56f).Normalized();
        await Pair(0, "field", new(centre.X, ground.HeightAt(centre.X, centre.Y), centre.Y), east, 9, false);
        for (var i = 0; i < findings.Length; i++)
        {
            var what = findings[i];
            if (what.Kind == "steep") continue;
            var across = new Vector2(what.Size.X, what.Size.Z).Length();
            if (what.Kind == "gap") await Pair(i + 1, what.Kind, what.At, what.ViewAxis, 2.35f, true);
            else if (what.Kind is "hanging" or "sunk")
            {
                var longEast = what.Size.X >= what.Size.Z;
                var side = (longEast ? new Vector3(.24f, 0, 1) : new Vector3(1, 0, -.24f)).Normalized();
                await Pair(i + 1, what.Kind, what.At, side, Math.Clamp(across * .88f + what.Size.Y * .68f, 3.5f, 55), false, what.Name);
            }
            else await Pair(i + 1, what.Kind, what.At, east, Math.Clamp(across * .76f, 4, 18), false);
        }
        for (var i = 0; i < checks.Length; i++)
        {
            var what = checks[i];
            var across = new Vector2(what.Size.X, what.Size.Z).Length();
            var side = (what.Size.X >= what.Size.Z ? new Vector3(.24f, 0, 1) : new Vector3(1, 0, -.24f)).Normalized();
            if (what.Kind == "deck") side = what.ViewAxis;
            await Pair(5001 + i, what.Kind, what.At, side, Math.Clamp(across * .88f + what.Size.Y * .68f, 3.5f, 55), false, what.Name);
        }
        foreach (var old in Directory.EnumerateFiles(folder, name + "-at-*.jpg").ToArray())
            if (!kept.Contains(Path.GetFileName(old))) File.Delete(old);

        async Task Pair(int id, string label, Vector3 target, Vector3 axis, float distance, bool level, string? subject = null)
        {
            var size = LandPictures.Shot;
            using var strip = Image.CreateEmpty(size.X * 2, size.Y, false, Image.Format.Rgb8);
            for (var i = 0; i < 2; i++)
            {
                var aim = anchor * target;
                var eye = aim + anchor.Basis * axis * (i == 0 ? distance : -distance);
                var foot = country.Foot(eye);
                var floor = Math.Max(foot.Y, country.Position.Y + ClassicCountryMap.Sea);
                if (label == "deck")
                {
                    var length = Math.Max(3.5f, distance * .66f);
                    var along = anchor.Basis * axis;
                    eye = aim + (i == 0 ? along * length + Vector3.Up * 2.1f :
                        along.Cross(Vector3.Up) * length * 1.37f + Vector3.Up * length * .88f);
                }
                else if (level) eye.Y = Math.Max(aim.Y + .22f, floor + .6f);
                else (eye, aim) = sight.View(country, aim, anchor.Basis * axis * (i == 0 ? 1 : -1), distance, id == 0, id != 0 && i == 1, subject);
                country.Growth.Look(country.MapPoint(eye));
                country.Growth.Finish();
                using var view = await pictures.Detail($"{square.Number} / {id}  {label}", eye, aim);
                strip.BlitRect(view, new(Vector2I.Zero, size), new(i * size.X, 0));
            }
            var filename = $"{name}-at-{id:000}.jpg";
            Save(strip, folder, filename);
            kept.Add(filename);
        }
    }

    // Where a thing lies is given in cells of the world map, as the spots of this audit are, and its height as the land's own.
    private static string Line(LandSquare square, int number, LandFinding finding)
    {
        static float Round(float value) => MathF.Round(value, 2);
        var at = square.Cells.Position + new Vector2(finding.At.X, finding.At.Z) / ClassicCountryMap.Metres;
        return JsonSerializer.Serialize(new
        {
            square = square.Number,
            number,
            kind = finding.Kind,
            metres = MathF.Round(finding.Metres, 4),
            place = finding.Place,
            name = finding.Name,
            model = finding.Model,
            beside = finding.Beside,
            open = finding.ClearRays,
            walls = finding.Walls,
            map = new[] { Round(at.X), Round(at.Y) },
            height = Round(finding.At.Y),
            size = new[] { Round(finding.Size.X), Round(finding.Size.Y), Round(finding.Size.Z) },
        });
    }
}
