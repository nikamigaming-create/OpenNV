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
            var (ground, findings) = await Scan(country, towns, square);
            var scanned = clock.ElapsedMilliseconds;
            using (var sheet = await Sheet(country, pictures, square, ground, findings)) Save(sheet, folder, Called(square) + ".jpg");
            File.WriteAllLines(Path.Combine(folder, Called(square) + ".jsonl"), findings.Select((finding, index) => Line(square, index + 1, finding)));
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

    private async Task<(LandGround Ground, LandFinding[] Findings)> Scan(ClassicCountry country, LandTowns towns, LandSquare square)
    {
        country.Finish();
        // What was taken away is gone from the scene with the end of the frame.
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        var toSquare = square.Stands(country.Position).AffineInverse();
        var shapes = new LandShapes();
        // Keep a multipart structure together whenever any part can touch the scan.
        var built = LandThings.Built(country, towns).Where(thing =>
            thing.Pieces.Any(piece => LandGround.Reaches(square.Metres, toSquare * piece.At, piece.Mesh)));
        LandThing[] things = [.. LandThings.Grown(country, square), .. built];
        var ground = new LandGround(square.Metres, toSquare, LandThings.Ground(country, towns), shapes);
        return (ground, [.. ground.Faults(), .. LandStance.Faults(things, ground, square.Metres, toSquare, shapes), .. LandWalls.Faults(things, ground, square.Metres, toSquare, shapes)]);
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
            metres = Round(finding.Metres),
            place = finding.Place,
            name = finding.Name,
            model = finding.Model,
            beside = finding.Beside,
            map = new[] { Round(at.X), Round(at.Y) },
            height = Round(finding.At.Y),
            size = new[] { Round(finding.Size.X), Round(finding.Size.Y), Round(finding.Size.Z) },
        });
    }
}
