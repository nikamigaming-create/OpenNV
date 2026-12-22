using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Builds the connected land of a campaign and looks at it from given spots of its world map ("x:y:up:yaw:pitch;...").
/// Arguments: install, campaign, New Vegas data, output folder, spots.
/// </summary>
public sealed partial class ClassicLandAudit : Node3D
{
    public override async void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs(); if (args.Length != 5) throw new ArgumentException("Provide install, campaign, New Vegas Data, output folder and spots.");
            Directory.CreateDirectory(args[3]);
            using IFalloutClassicOwnedSource source = args[1] == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(args[0]) : Fo2NativeOwnedSource.LoadInstall(args[0]);
            using var catalog = new ClassicMapCatalog(source, args[1]); using var assets = new ClassicOwnedWorldAssets(args[2]);
            var art = new ClassicArtCache(path => catalog.Read(path, out _)); var clock = System.Diagnostics.Stopwatch.StartNew();
            var country = new ClassicCountry(); AddChild(country); country.Configure(catalog, art, assets); var map = country.Map;
            GD.Print($"OPENNV_CLASSIC_LAND campaign={args[1]} size={map.Width}x{map.Height} metres={map.Width * ClassicCountryMap.Metres}x{map.Height * ClassicCountryMap.Metres} places={map.Places.Length} roads={map.Roads.Count} built={clock.ElapsedMilliseconds}ms missing={country.Growth.Missing.Count}");
            foreach (var row in country.Growth.Missing) GD.Print("  missing " + row);
            foreach (var place in map.Places) GD.Print($"  place {place.Name} at={place.At} level={place.Level:f1} near={map.Places.Where(other => other != place).Min(other => other.At.DistanceTo(place.At)):f0} ways={string.Join(',', place.Ways.Select(way => Path.GetFileNameWithoutExtension(way.MapPath)))}");
            using (var chart = Image.CreateEmpty(map.Width, map.Height, false, Image.Format.Rgb8))
            {
                for (var y = 0; y < map.Height; y++) for (var x = 0; x < map.Width; x++)
                { var index = y * map.Width + x; var high = Math.Clamp(map.Heights[index] / 90 + .15f, 0, 1); chart.SetPixel(x, y, map.Road[index] < 1.5f ? Colors.Yellow : map.Water[index] ? new(.1f, .2f, .5f) : new(high, high * .85f, high * .6f)); }
                chart.SavePng(Path.Combine(args[3], "chart.png"));
            }
            AddChild(new WorldEnvironment { Environment = ClassicCountrySky.Air() }); var sun = ClassicCountrySky.Sun(); AddChild(sun);
            var camera = new Camera3D { Fov = 60, Far = 9000 }; AddChild(camera); camera.MakeCurrent(); var number = 0;
            foreach (var spot in args[4].Split(';', StringSplitOptions.RemoveEmptyEntries))
            {
                var part = spot.Split(':').Select(text => float.Parse(text, System.Globalization.CultureInfo.InvariantCulture)).ToArray(); var at = new Vector2(part[0], part[1]);
                country.Anchor(at, Vector3.Zero); country.Look(Vector3.Zero); clock.Restart(); country.Finish(); var ready = clock.ElapsedMilliseconds;
                camera.Position = Vector3.Up * part[2]; camera.Rotation = new(Mathf.DegToRad(part[4]), Mathf.DegToRad(part[3]), 0);
                if (DisplayServer.GetName() == "headless") continue;
                for (var frame = 0; frame < 12; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                using var picture = GetViewport().GetTexture().GetImage(); picture.SaveJpg(Path.Combine(args[3], $"{++number:00}.jpg"), .88f);
                GD.Print("  kinds " + country.Growth.Counts); GD.Print($"OPENNV_CLASSIC_LAND_VIEW {number} at={at} high={map.HeightAt(at):f1} patches={country.Land.Patches} things={country.Growth.Drawn} ready={ready}ms fps={Engine.GetFramesPerSecond()}");
            }
            GetTree().Quit();
        }
        catch (Exception error) { GD.PushError(error.ToString()); GetTree().Quit(1); }
    }
}
