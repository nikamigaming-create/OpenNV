using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicWorldAudit
{
    private ClassicCountry? _country;
    private ClassicMapCatalog? _catalog;

    /// <summary>Lays a map onto the land it stands on, as it is while somebody plays.</summary>
    private void Lay(ClassicWorldPreview world, string path, IFalloutClassicOwnedSource source, string campaign, ClassicOwnedWorldAssets assets)
    {
        if (!world.Outdoors)
        {
            if (_country is not null) _country.Visible = false;
            return;
        }
        if (_country is null)
        {
            _catalog = new(source, campaign);
            _country = new();
            AddChild(_country);
            _country.Configure(_catalog, new(name => source.Read(name, out _)), assets);
        }
        var place = _country.Map.Places.FirstOrDefault(place => place.Ways.Any(way => way.Resolve(_catalog!).MapPath.Equals(path, StringComparison.OrdinalIgnoreCase)));
        if (place is null)
        {
            GD.Print($"LOOK {path} has no place of its own on the land");
            return;
        }
        world.JoinCountry(_country, place, place.At);
        // The far copy of the town goes, as it does when somebody walks in.
        for (var step = 0; step < 90; step++) _country.FarTowns.Advance(1 / 30f, other => other == place);
    }

    /// <summary>
    /// Close-ups of chosen hexes ("floor:tile,floor:tile"): the original picture, the same view of the models, and the
    /// models from standing height. What is nearer to the camera than the hex's surroundings is cut away.
    /// </summary>
    private async Task Look(ClassicWorldPreview world, string map, int elevation, string spots, string output)
    {
        // "floor:tile" looks at a place, "art~name~distance" at the first thing with that picture.
        var reach = new Dictionary<int, float>();
        int? Find(string spot)
        {
            if (!spot.StartsWith("art~", StringComparison.Ordinal))
            {
                var parts = spot.Split(':');
                return int.Parse(parts[0]) == elevation ? int.Parse(parts[1]) : null;
            }
            var wanted = spot.Split('~');
            foreach (var node in world.FindChildren("*", "Node3D", true, false))
                if (node.HasMeta("source_tile") && node.HasMeta("source_art") && Path.GetFileNameWithoutExtension(node.GetMeta("source_art").AsString().Replace('\\', '/')).Equals(wanted[1], StringComparison.OrdinalIgnoreCase))
                {
                    var tile = node.GetMeta("source_tile").AsInt32();
                    if (wanted.Length > 2) reach[tile] = float.Parse(wanted[2], System.Globalization.CultureInfo.InvariantCulture);
                    return tile;
                }
            return null;
        }
        // "busy~3" looks at the three fullest places of the floor.
        IEnumerable<int> Busy(int wanted)
        {
            var there = world.FindChildren("*", "Node3D", true, false).OfType<Node3D>().Where(node => node.HasMeta("source_tile") && node.HasMeta("source_art") && node.GetMeta("source_art").AsString() is var art && (art.Contains("critters", StringComparison.OrdinalIgnoreCase) || art.Contains("scenery", StringComparison.OrdinalIgnoreCase)))
                .GroupBy(node => node.GetMeta("source_tile").AsInt32()).Select(group => (Tile: group.Key, At: Fo1HexMath.Center(group.Key), Weight: group.Any(node => node.GetMeta("source_art").AsString().Contains("critters", StringComparison.OrdinalIgnoreCase)) ? 3 : 1)).ToArray();
            var chosen = new List<Vector3>();
            foreach (var place in there.OrderByDescending(place => there.Where(other => other.At.DistanceTo(place.At) < 6).Sum(other => other.Weight)).ThenBy(place => place.Tile))
                if (chosen.Count < wanted && chosen.All(at => at.DistanceTo(place.At) > 14))
                {
                    chosen.Add(place.At);
                    yield return place.Tile;
                }
        }
        // "ways" stands inside at eye height and looks out through every way out.
        if (spots == "ways")
        {
            world.ShowPresentationChrome(false);
            foreach (var layer in world.FindChildren("*", "CanvasLayer", true, false).OfType<CanvasLayer>()) layer.Visible = false;
            Directory.CreateDirectory(output);
            if (!world.ShowModels) world.ToggleRepresentation();
            var eye = new Camera3D { Fov = 65, Near = .05f };
            world.AddChild(eye);
            eye.MakeCurrent();
            eye.CullMask = world.EyeMask | ClassicWorldPreview.CaveCeilingLayer;
            var count = 0;
            foreach (var pane in world.FindChildren("WayOutLight*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
            {
                var end = pane.GlobalPosition with { Y = 1.6f };
                var inward = pane.GlobalBasis.Z with { Y = 0 };
                inward = inward.Normalized();
                eye.Position = end + inward * 17;
                eye.LookAt(end);
                for (var frame = 0; frame < 4; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                using var picture = GetViewport().GetTexture().GetImage();
                if (picture.SavePng(Path.Combine(output, $"{Path.GetFileNameWithoutExtension(map.Replace('\\', '/'))}-{elevation}-way{count++}.png")) != Error.Ok) throw new IOException("Could not save a way out.");
            }
            GD.Print($"WAYS {map} {elevation} {count}");
            eye.Free();
            world.ShowPresentationChrome(true);
            return;
        }
        var tiles = spots.StartsWith("busy~", StringComparison.Ordinal) ? Busy(int.Parse(spots[5..])).ToArray() : spots.Split(',').Select(Find).OfType<int>().Distinct().ToArray();
        if (tiles.Length == 0) return;
        world.ShowPresentationChrome(false);
        foreach (var layer in world.FindChildren("*", "CanvasLayer", true, false).OfType<CanvasLayer>()) layer.Visible = false;
        Directory.CreateDirectory(output);
        var camera = new Camera3D { Fov = 40 };
        world.AddChild(camera);
        camera.MakeCurrent();
        foreach (var tile in tiles)
        {
            GD.Print($"NEAR {map} {tile}: " + string.Join(' ', world.FindChildren("*", "Node3D", true, false).OfType<Node3D>().Where(node => node.HasMeta("source_tile") && node.HasMeta("source_art") && Fo1HexMath.Center(node.GetMeta("source_tile").AsInt32()).DistanceTo(Fo1HexMath.Center(tile)) < 7)
                .Select(node => Path.GetFileNameWithoutExtension(node.GetMeta("source_art").AsString().Replace('\\', '/')).ToLowerInvariant() + "@" + node.GetMeta("source_tile").AsInt32()).Distinct().Order()));
            var spot = Fo1HexMath.Center(tile) + Vector3.Up * .7f;
            var pictures = new List<Image>();
            foreach (var (models, low) in new[] { (false, false), (true, false), (true, true) })
            {
                if (world.ShowModels != models) world.ToggleRepresentation();
                var from = new Vector3(-.5f, low ? .25f : .62f, .866f).Normalized();
                var away = reach.GetValueOrDefault(tile, 9);
                camera.Position = spot + from * away;
                camera.LookAt(spot);
                camera.Near = away > 9 ? .3f : low ? Math.Max(.15f, away - 3.5f) : Math.Max(.3f, away - 4.5f);
                camera.CullMask = world.EyeMask;
                for (var frame = 0; frame < 4; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                if (low && System.Environment.GetEnvironmentVariable("LOOK_AT")?.Split(',') is [var px, var py])
                    foreach (var node in world.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>().Where(node => node.IsVisibleInTree() && (node.Layers & camera.CullMask) != 0 && !camera.IsPositionBehind(node.GlobalPosition)))
                    {
                        var box = node.GlobalTransform * node.GetAabb();
                        var seen = camera.UnprojectPosition(box.GetCenter());
                        if (seen.DistanceTo(new(float.Parse(px), float.Parse(py))) < 160) GD.Print($"LOOK {node.GetPath()} {node.GetMeta("source_tile", 0)} {node.GetMeta("source_art", "")} rotation={node.GetMeta("source_rotation", -1)} fid={node.GetMeta("source_fid", "")} {box} {seen} {(node as MeshInstance3D)?.GetActiveMaterial(0)?.GetType().Name}");
                    }
                pictures.Add(GetViewport().GetTexture().GetImage());
            }
            using var row = Image.CreateEmpty(pictures.Sum(picture => picture.GetWidth()), pictures[0].GetHeight(), false, pictures[0].GetFormat());
            var x = 0;
            foreach (var picture in pictures)
            {
                row.BlitRect(picture, new(0, 0, picture.GetWidth(), picture.GetHeight()), new(x, 0));
                x += picture.GetWidth();
                picture.Dispose();
            }
            if (row.SavePng(Path.Combine(output, $"{Path.GetFileNameWithoutExtension(map.Replace('\\', '/'))}-{elevation}-{tile}.png")) != Error.Ok) throw new IOException("Could not save a close-up.");
        }
        camera.Free();
        world.ShowPresentationChrome(true);
    }
}
