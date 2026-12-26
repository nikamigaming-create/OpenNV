using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Builds the connected land of a campaign and looks at it from given spots of its world map ("x:y:up:yaw:pitch;...").
/// Arguments: install, campaign, New Vegas data, output folder, spots.
/// "grid" instead of spots surveys the whole land square by square, "grid:12-30,45" only those squares.
/// "wildlife:minutes:wishes:x,y;x,y" films the animals, "beasts" photographs what each of them can do.
/// </summary>
public sealed partial class ClassicLandAudit : Node3D
{
    public override async void _Ready()
    {
        var status = 0;
        var startOrphans = Node.GetOrphanNodeIds().Count;
        try
        {
            await Run();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            status = 1;
        }
        try
        {
            // Stop streaming while the renderer can still service the material and body workers.
            // A synchronous survey may finish during _Ready, while the tree is still attaching children.
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            foreach (var child in GetChildren()) child.QueueFree();
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            RenderingServer.ForceSync();
            var remaining = Node.GetOrphanNodeIds().Count - startOrphans;
            GD.Print($"OPENNV_CLASSIC_LAND_UNLOADED orphanChange={remaining}");
            if (remaining > 0) throw new InvalidOperationException($"The country left {remaining} orphan nodes.");
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            status = 1;
        }
        GetTree().Quit(status);
    }

    private async Task Run()
    {
        var args = OS.GetCmdlineUserArgs();
        if (args.Length != 5) throw new ArgumentException("Provide install, campaign, New Vegas Data, output folder and spots.");
        Directory.CreateDirectory(args[3]);
        using IFalloutClassicOwnedSource source = args[1] == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(args[0]) : Fo2NativeOwnedSource.LoadInstall(args[0]);
        using var catalog = new ClassicMapCatalog(source, args[1]);
        using var assets = new ClassicOwnedWorldAssets(args[2]);
        var art = new ClassicArtCache(path => catalog.Read(path, out _));
        var clock = System.Diagnostics.Stopwatch.StartNew();
        AddChild(new RuntimeNifApplicationClock());
        // A pose sheet uses its own floor. Streaming the entire country through the same origin
        // puts scenery between the lens and the animal, and obscures the foot contact being checked.
        if (args[4].StartsWith("beasts", StringComparison.Ordinal))
        {
            AddChild(new WorldEnvironment { Environment = ClassicCountrySky.Air() });
            AddChild(ClassicCountrySky.Sun());
            await Beasts(assets, art, args[3], args[4]);
            return;
        }
        var country = new ClassicCountry();
        AddChild(country);
        country.Configure(catalog, art, assets);
        var map = country.Map;
        GD.Print($"OPENNV_CLASSIC_LAND campaign={args[1]} size={map.Width}x{map.Height} metres={map.Width * ClassicCountryMap.Metres}x{map.Height * ClassicCountryMap.Metres} places={map.Places.Length} roads={map.Roads.Count} built={clock.ElapsedMilliseconds}ms missing={country.Growth.Missing.Count}");
        foreach (var row in country.Growth.Missing.Concat(country.Sites.Missing)) GD.Print("  missing " + row);
        if (args[4].StartsWith("prospect:", StringComparison.Ordinal))
        {
            Prospect(country, args[4]);
            return;
        }
        if (LandGrid.Asked(args[4]))
        {
            await Survey(country, catalog, assets, args[3], args[4]);
            return;
        }
        foreach (var road in map.Roads) GD.Print($"  road {map.Places.MinBy(place => place.At.DistanceTo(road[0]))!.Name} - {map.Places.MinBy(place => place.At.DistanceTo(road[^1]))!.Name}: {road.Zip(road.Skip(1)).Sum(pair => pair.First.DistanceTo(pair.Second)) * ClassicCountryMap.Metres:f0} m");
        foreach (var site in map.Sites) GD.Print($"  site {site.Recipe.Name} at={site.At} level={site.Level:f1} things={site.Recipe.Things.Length}");
        foreach (var place in map.Places) GD.Print($"  place {place.Name} at={place.At} level={place.Level:f1} near={map.Places.Where(other => other != place).Min(other => other.At.DistanceTo(place.At)):f0} ways={string.Join(',', place.Ways.Select(way => Path.GetFileNameWithoutExtension(way.MapPath)))}");
        Plan(map, args[3]);
        using (var chart = Image.CreateEmpty(map.Width, map.Height, false, Image.Format.Rgb8))
        {
            for (var y = 0; y < map.Height; y++) for (var x = 0; x < map.Width; x++)
            {
                var index = y * map.Width + x;
                var high = Math.Clamp(map.Heights[index] / 90 + .15f, 0, 1);
                chart.SetPixel(x, y, map.Road[index] < 1.5f ? Colors.Yellow : map.Water[index] ? new(.1f, .2f, .5f) : new(high, high * .85f, high * .6f));
            }
            chart.SavePng(Path.Combine(args[3], "chart.png"));
        }
        // Every open town from above, with the roads as they come in.
        var towns = map.Places.Where(place => place.Streets is not null).ToArray();
        using (var plan = Image.CreateEmpty(6 * 260, (towns.Length + 5) / 6 * 260, false, Image.Format.Rgb8))
        {
            for (var town = 0; town < towns.Length; town++)
            {
                var corner = new Vector2I(town % 6 * 260, town / 6 * 260);
                var place = towns[town];
                var middle = ClassicCountryMap.Ground(place.At);
                void Dot(Vector2 ground, Color colour, int wide)
                {
                    var at = corner + new Vector2I(130, 130) + (Vector2I)((ground - middle) * 1.15f);
                    plan.FillRect(new Rect2I(at, wide, wide).Intersection(new(corner, new(258, 258))), colour);
                }
                for (var tile = 0; tile < OpenNV.Runtime.Campaigns.Classic.ClassicHexGrid.Count; tile++)
                {
                    var off = OpenNV.Runtime.Campaigns.Fallout1.Fo1HexMath.Center(tile) - ClassicCountry.Middle;
                    Dot(middle + new Vector2(off.X, off.Z), place.Streets!.Kind(tile) switch { 'x' => Colors.Black, 's' => new("8a8a90"), '.' => new("b59a6a"), ',' => new("6d5a3c"), _ => new("3a3428") }, 2);
                }
                foreach (var road in map.Roads)
                    for (var at = 0; at + 1 < road.Length; at++)
                        for (var step = 0; step < 12; step++) Dot(ClassicCountryMap.Ground(road[at].Lerp(road[at + 1], step / 12f)), at == 0 || at == road.Length - 2 ? new("803020") : Colors.Yellow, 2);
                GD.Print($"OPENNV_CLASSIC_LAND_TOWN {town} {place.Name}");
            }
            plan.SavePng(Path.Combine(args[3], "towns.png"));
        }
        AddChild(new WorldEnvironment { Environment = ClassicCountrySky.Air() });
        var sun = ClassicCountrySky.Sun();
        AddChild(sun);
        if (args[4].StartsWith("flight:", StringComparison.Ordinal))
        {
            await Flight(country, catalog, assets, args[3], args[4]);
            return;
        }
        if (args[4].StartsWith("wildlife:", StringComparison.Ordinal))
        {
            await Wildlife(country, args[4], sun);
            return;
        }
        var camera = new Camera3D { Fov = 60, Far = 9000 };
        AddChild(camera);
        camera.MakeCurrent();
        var number = 0;
        RenderingServer.ViewportSetMeasureRenderTime(GetViewport().GetViewportRid(), true);
        GD.Print("  kinds " + country.Growth.Counts);
        foreach (var spot in args[4].Split(';', StringSplitOptions.RemoveEmptyEntries))
        {
            // "Name~angle~distance~height" looks at a site made by hand, from the road when the angle is nought.
            if (spot.Contains('~'))
            {
                var asked = spot.Split('~');
                float Number(int index, float other) => index < asked.Length ? float.Parse(asked[index], System.Globalization.CultureInfo.InvariantCulture) : other;
                foreach (var site in map.Sites.Where(site => System.Text.RegularExpressions.Regex.IsMatch(site.Recipe.Name, asked[0], System.Text.RegularExpressions.RegexOptions.IgnoreCase)))
                {
                    var from = new Vector2(0, Number(2, site.Recipe.Clear * 1.7f)).Rotated(-site.Yaw - Mathf.DegToRad(Number(1, 0)));
                    var stands = ClassicCountryMap.Ground(site.At) + from;
                    var on = ClassicCountryMap.Map(stands);
                    country.Anchor(site.At, Vector3.Zero, site.Level);
                    country.Look(Vector3.Zero);
                    clock.Restart();
                    country.Finish();
                    var made = clock.ElapsedMilliseconds;
                    camera.Position = new(from.X, Math.Max(map.HeightAt(on) - site.Level, -1) + Number(3, 1.7f), from.Y);
                    country.Look(camera.Position);
                    country.Finish();
                    camera.LookAt(Vector3.Up * Number(4, 1.6f));
                    if (DisplayServer.GetName() == "headless") continue;
                    for (var frame = 0; frame < 8; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                    using var shot = GetViewport().GetTexture().GetImage();
                    shot.SaveJpg(Path.Combine(args[3], $"{++number:00}.jpg"), .88f);
                    GD.Print($"OPENNV_CLASSIC_LAND_SITE {number} {site.Recipe.Name} ready={made}ms");
                }
                foreach (var row in country.Sites.Missing) GD.Print("  missing " + row);
                country.Sites.Missing.Clear();
                continue;
            }
            var part = spot.Split(':').Select(text => float.Parse(text, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
            var at = new Vector2(part[0], part[1]);
            country.Anchor(at, Vector3.Zero);
            camera.Position = Vector3.Up * part[2];
            country.Look(camera.Position);
            clock.Restart();
            country.Finish();
            var ready = clock.ElapsedMilliseconds;
            camera.Rotation = new(Mathf.DegToRad(part[4]), Mathf.DegToRad(part[3]), 0);
            if (DisplayServer.GetName() == "headless") continue;
            for (var frame = 0; frame < 12; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            if (OS.GetEnvironment("OPENNV_LAND_COST") == "1") await Costs(country, sun);
            using var picture = GetViewport().GetTexture().GetImage();
            picture.SaveJpg(Path.Combine(args[3], $"{++number:00}.jpg"), .88f);
            GD.Print($"OPENNV_CLASSIC_LAND_VIEW {number} at={at} high={map.HeightAt(at):f1} ready={ready}ms card={RenderingServer.ViewportGetMeasuredRenderTimeGpu(GetViewport().GetViewportRid()):f1}ms draws={Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame):f0} triangles={Performance.GetMonitor(Performance.Monitor.RenderTotalPrimitivesInFrame) / 1e6:f1}M");
        }
    }

    // What somebody needs who plans a site at a desk: the height, wetness and nearness to a road of every cell, and the roads and sites themselves.
    private static void Plan(ClassicCountryMap map, string folder)
    {
        using (var file = new BinaryWriter(File.Create(Path.Combine(folder, "land.bin"))))
        {
            foreach (var height in map.Heights) file.Write(height);
            foreach (var wash in map.Washes) file.Write(wash);
            foreach (var road in map.Road) file.Write(road);
        }
        static string Row(Vector2 at) => FormattableString.Invariant($"{at.X:f2},{at.Y:f2}");
        string Nearest(Vector2 at) => map.Places.MinBy(place => place.At.DistanceTo(at))!.Name;
        var roads = map.Roads.Select(road => $"road|{Nearest(road[0])}|{Nearest(road[^1])}|{string.Join(' ', road.Select(Row))}");
        var sites = map.Sites.Select(site => FormattableString.Invariant($"site|{site.Recipe.Name}|{Row(site.At)}|{site.Yaw:f4}|{site.Level:f2}|{site.Recipe.Clear}"));
        var places = map.Places.Select(place => FormattableString.Invariant($"place|{place.Name}|{Row(place.At)}|{place.Level:f2}|{place.Half.X},{place.Half.Y}"));
        File.WriteAllLines(Path.Combine(folder, "land.txt"), [$"size|{map.Width}|{map.Height}", .. roads, .. sites, .. places, .. map.Lost.Select(lost => "lost|" + lost)]);
    }

    // How long the card takes for the picture, and how long without each part of the land.
    private async Task Costs(ClassicCountry country, DirectionalLight3D sun)
    {
        await Take("everything");
        foreach (var part in new Node3D[] { country.Land, country.Growth, country.Sites, country.FarTowns })
        {
            part.Visible = false;
            await Take("without " + part.Name);
            part.Visible = true;
        }
        sun.ShadowEnabled = false;
        await Take("without shadows");
        sun.ShadowEnabled = true;
        GetViewport().Scaling3DScale = .5f;
        await Take("a quarter of the dots");
        GetViewport().Scaling3DScale = 1;
        using var plain = new StandardMaterial3D();
        foreach (var bed in country.Growth.GetChildren().OfType<MultiMeshInstance3D>()) bed.MaterialOverride = plain;
        await Take("everything grown in plain grey");
        foreach (var bed in country.Growth.GetChildren().OfType<MultiMeshInstance3D>()) bed.MaterialOverride = null;
        foreach (var bed in country.Growth.GetChildren().OfType<MultiMeshInstance3D>()) bed.LodBias /= 1000;
        await Take("everything grown with the fewest corners");
        foreach (var bed in country.Growth.GetChildren().OfType<MultiMeshInstance3D>()) bed.LodBias *= 1000;
        var models = country.Growth.Standing().GroupBy(thing => thing.Shape).ToDictionary(things => things.Key, things => things.First().Model);
        foreach (var kind in country.Growth.GetChildren().OfType<MultiMeshInstance3D>().GroupBy(bed => models.TryGetValue(bed.Multimesh.Mesh, out var model) ? model.Split('#')[0] : "grass"))
        {
            foreach (var bed in kind) bed.Visible = false;
            await Take($"without {kind.Count()} beds of {kind.Key}");
            foreach (var bed in kind) bed.Visible = true;
        }

        async Task Take(string name)
        {
            const int settle = 4, frames = 12;
            double card = 0, render = 0;
            var view = GetViewport().GetViewportRid();
            for (var frame = 0; frame < settle + frames; frame++)
            {
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                if (frame < settle) continue;
                card += RenderingServer.ViewportGetMeasuredRenderTimeGpu(view) / frames;
                render += (RenderingServer.ViewportGetMeasuredRenderTimeCpu(view) + RenderingServer.GetFrameSetupTimeCpu()) / frames;
            }
            GD.Print($"OPENNV_CLASSIC_LAND_VIEW_COST {name} card={card:f1}ms processor={render:f1}ms draws={Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame):f0} triangles={Performance.GetMonitor(Performance.Monitor.RenderTotalPrimitivesInFrame) / 1e6:f1}M");
        }
    }
}
