using System.Globalization;
using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// One still of a whole country from one place, drawn by nothing but the distant world, and what that picture costs. It takes seconds where a
/// flight through the game takes minutes.
/// </summary>
public partial class NativeLandscapeTransportAudit
{
    private const int PicturesMeasured = 120, HeaviestShown = 25;

    private async Task RunFarViewAsync(string[] args)
    {
        if (args is not [_, var ownedRoot, var worldId, var picture, .. var place] || place.Length < 5)
            throw new ArgumentException("Expected owned Data root, WRLD editor ID, picture path, x, y, z in metres, turn and tilt in degrees, and the hour if it is not noon.");
        RuntimeLiveContentSource.Configure(ownedRoot, File.Exists(Path.Combine(ownedRoot, "FalloutNV.esm")) ? RuntimeLiveContentSource.FalloutNewVegasGame : RuntimeLiveContentSource.Fallout3Game);
        using var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
        var numbers = Array.ConvertAll(place, number => float.Parse(number, CultureInfo.InvariantCulture));
        var eye = new Vector3(numbers[0], numbers[1], numbers[2]);
        var world = FalloutDialogueTopic.Find(records, "WRLD", worldId).FormKey;
        float x = eye.X / units, y = -eye.Z / units;
        var finder = new FalloutExteriorGrid(records);
        var grid = finder.Resolve(world, finder.SpatialCell(world, x, y), x, y, 5);

        var sky = new FalloutSkyLightingState(records, FalloutGameSettingFloats.Read(records, "fDaytimeColorExtension"));
        sky.EnterCell(grid.Scene.Cell, FalloutGlobalState.Read(records), [x, y, eye.Y / units]);
        var environment = new RuntimeNativeExteriorEnvironment();
        var hour = numbers.Length > 5 ? numbers[5] : 12;
        environment.Configure(records, sky, () => hour, units, shadowDistance: 300);
        AddChild(environment);
        AddChild(new Camera3D { Position = eye, RotationDegrees = new(numbers[4], numbers[3], 0), Fov = 75, Near = .1f, Far = 20000, Current = true });
        var land = new RuntimeNativeExteriorLod { ProcessMode = ProcessModeEnum.Pausable };
        land.Configure(records, content, grid, units, (_, ordinary) => ordinary, _ => () => [1, 1, 1], FarLight(records), () => false);
        land.Grass.Environment = environment;
        AddChild(land);
        var asked = System.Diagnostics.Stopwatch.GetTimestamp();
        GetTree().Paused = true;
        await land.PrepareInitialSelection(eye);
        GetTree().Paused = false;
        while (!land.Whole) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GD.Print($"OPENNV_FAR_VIEW_LOADED seconds={System.Diagnostics.Stopwatch.GetElapsedTime(asked).TotalSeconds:f1}");
        for (var frame = 0; frame < 30; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);

        var view = GetViewport().GetViewportRid();
        RenderingServer.ViewportSetMeasureRenderTime(view, true);
        var card = new List<double>();
        var whole = new List<double>();
        var began = System.Diagnostics.Stopwatch.GetTimestamp();
        for (var frame = 0; frame < PicturesMeasured; frame++)
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            card.Add(RenderingServer.ViewportGetMeasuredRenderTimeGpu(view));
            whole.Add(System.Diagnostics.Stopwatch.GetElapsedTime(began).TotalMilliseconds);
            began = System.Diagnostics.Stopwatch.GetTimestamp();
        }
        card.Sort();
        whole.Sort();
        long Count(RenderingServer.RenderingInfo what) => (long)RenderingServer.GetRenderingInfo(what);
        GD.Print($"OPENNV_FAR_VIEW frame={whole[^1]:f1} worst, {whole[whole.Count / 2]:f1} median; card={card[card.Count / 2]:f1} ms; draws={Count(RenderingServer.RenderingInfo.TotalDrawCallsInFrame)} " +
            $"corners={Count(RenderingServer.RenderingInfo.TotalPrimitivesInFrame) / 1e6:f1}M memory={Count(RenderingServer.RenderingInfo.VideoMemUsed) >> 20}MB buffers={Count(RenderingServer.RenderingInfo.BufferMemUsed) >> 20}MB pictures={Count(RenderingServer.RenderingInfo.TextureMemUsed) >> 20}MB");
        GD.Print($"OPENNV_FAR_VIEW_STATE {System.Text.Json.JsonSerializer.Serialize(land.State)}");
        // What the whole country is made of, by how much there is of it to draw.
        foreach (var (path, shape, things, corners) in land.StandIns.Everything.Where(thing => thing.Stands && thing.Model.Shape is not null).GroupBy(thing => thing.Model)
            .Select(kind => (kind.Key.Path, Shape: kind.Key.Shape!, Things: kind.Count(), Corners: Enumerable.Range(0, kind.Key.Shape!.GetSurfaceCount()).Sum(kind.Key.Shape.SurfaceGetArrayIndexLen))).OrderByDescending(kind => (long)kind.Things * kind.Corners).Take(HeaviestShown))
            GD.Print($"OPENNV_FAR_VIEW_HEAVY total={(long)things * corners / 3e6:f2}M triangles={corners / 3} things={things} {path} shorter={string.Join(' ', Shorter(shape))}");
        using (var seen = GetViewport().GetTexture().GetImage()) seen.SaveJpg(picture, .95f);
        await Flicker(eye, picture);
    }

    private static Func<FalloutPlacedReference, FalloutBaseObjectDefinition, Transform3D, RuntimeNativePlacedLight> FarLight(FalloutPluginStack records)
    {
        var configuration = RuntimeConfiguration.Load();
        return (reference, known, place) => RuntimeNativePlacedLightBuilder.Far(reference, known, place, configuration.World.GameUnitsToMeters, configuration.Renderer.PointLightEnergyScale,
            configuration.Renderer.MinimumPointLightEnergy, records, _ => [1, 1, 1]);
    }

    // How few triangles are left of the first surface, and from how far away on.
    private static IEnumerable<string> Shorter(ArrayMesh shape)
    {
        using var surface = RenderingServer.MeshGetSurface(shape.GetRid(), 0);
        foreach (var list in surface.TryGetValue("lods", out var lods) ? lods.AsGodotArray().Select(list => list.AsGodotDictionary()) : [])
            yield return $"{list["index_data"].AsByteArray().Length / (surface["vertex_count"].AsInt32() < 65536 ? 6 : 12)}@{list["edge_length"].AsSingle() * DotsPerRadian:f0}m";
    }

    // Moves the eye by a hair and back. Nothing in the picture should change by that; whatever does flickers for somebody who moves.
    private async Task Flicker(Vector3 eye, string picture)
    {
        const float hair = .004f;
        const int visible = 90, steps = 6;
        var camera = GetViewport().GetCamera3D();
        byte[]? before = null;
        int[] changes = [];
        var size = Vector2I.Zero;
        for (var step = 0; step < steps; step++)
        {
            camera.Position = eye + camera.Basis.X * (hair * (step % 3)) + camera.Basis.Y * (hair * (step % 2));
            for (var frame = 0; frame < 3; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            using var now = GetViewport().GetTexture().GetImage();
            now.Convert(Image.Format.Rgb8);
            var dots = now.GetData();
            size = now.GetSize();
            if (changes.Length == 0) changes = new int[dots.Length / 3];
            for (var dot = 0; before is not null && dot < changes.Length; dot++)
                if (Math.Abs(dots[dot * 3] - before[dot * 3]) + Math.Abs(dots[dot * 3 + 1] - before[dot * 3 + 1]) + Math.Abs(dots[dot * 3 + 2] - before[dot * 3 + 2]) > visible) changes[dot]++;
            before = dots;
        }
        camera.Position = eye;
        using var marks = Image.CreateFromData(size.X, size.Y, false, Image.Format.L8, [.. changes.Select(count => (byte)(count * 255 / (steps - 1)))]);
        marks.SaveJpg(Path.ChangeExtension(picture, ".flicker.jpg"), .9f);
        GD.Print($"OPENNV_FAR_VIEW_FLICKER dots={changes.Count(count => count > 0)} often={changes.Count(count => count > 1)} of={changes.Length}");
    }
}
