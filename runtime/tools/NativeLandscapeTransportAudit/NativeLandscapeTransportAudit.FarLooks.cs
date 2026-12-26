using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.SceneGraph;

/// <summary>
/// Looks at every kind of thing in a country beside its own far copy, from where the one gives way to the other, under the same sun. Nothing may
/// change there: neither how bright it is, nor its colour, nor how much of the picture it fills. It needs a graphics card.
/// </summary>
public partial class NativeLandscapeTransportAudit
{
    private const int LookSide = 256, WorstShown = 24;
    private const float LookFrom = 82, DotsPerRadian = 935, ShrunkTo = 300, FewestDots = 8;
    private static readonly Color Behind = new(.5f, .5f, .5f, 0);

    private sealed record Look(string Path, Color Near, Color Far, float NearFills, float FarFills, Image Pair)
    {
        /// <summary>How different they are, for as much of the picture as that concerns.</summary>
        internal float Off => MathF.Sqrt(Math.Max(NearFills, FarFills)) * (Colors + Math.Abs(NearFills - FarFills) / Math.Max(NearFills, FarFills));
        internal float Colors => Math.Abs(Near.R - Far.R) + Math.Abs(Near.G - Far.G) + Math.Abs(Near.B - Far.B);
    }

    /// <summary>A thing that fills the picture, and the same thing small. Its colour is that of an average part of it, and how much of it there is does not count the distance.</summary>
    private sealed record Shrunk(string Path, Color Large, Color Small, float Fullness)
    {
        internal float Brightness => (Small.R + Small.G + Small.B) / Math.Max(.01f, Large.R + Large.G + Large.B);
        internal float Off => Math.Max(Math.Abs(MathF.Log(Brightness)), Math.Abs(MathF.Log(Fullness)));
    }

    private async Task RunFarLooksAsync(string[] args)
    {
        if (args is not [_, var ownedRoot, var worldId, var folder, .. var only]) throw new ArgumentException("Expected owned Data root, WRLD editor ID, output folder and perhaps a part of a model path.");
        RuntimeLiveContentSource.Configure(ownedRoot, File.Exists(Path.Combine(ownedRoot, "FalloutNV.esm")) ? RuntimeLiveContentSource.FalloutNewVegasGame : RuntimeLiveContentSource.Fallout3Game);
        using var content = RuntimeLiveContentSource.Current!;
        using var records = FalloutPluginStack.Load(content.PluginSources);
        var units = RuntimeConfiguration.Load().World.GameUnitsToMeters;
        var world = FalloutDialogueTopic.Find(records, "WRLD", worldId).FormKey;
        AddChild(new RuntimeNifApplicationClock());
        var country = new RuntimeNativeExteriorStandIns();
        country.Configure(records, content, world, ownHorizon: true, new FalloutExteriorGrid(records).PersistentCell(world), units, (_, stands) => stands, _ => () => [1, 1, 1], FarLight(records), new());
        AddChild(country);
        country.Visible = false;
        while (country.Busy)
        {
            country.Load();
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }

        NativeNifMaterialEnvironment.PublishExterior(new(.35f, .35f, .4f), new(.5f, .5f, .5f), new(1e7f, 2e7f, 1), units);
        RenderingServer.GlobalShaderParameterSet("opennv_shipped_region", new Vector4(0, 0, 1e6f, 1e6f + 1));
        var (near, far) = (Stage(), Stage());
        var looks = new List<Look>();
        var shrunk = new List<Shrunk>();
        var failed = 0;
        foreach (var kind in country.EveryKind.Where(kind => only is not [var part] || kind.Path.Contains(part, StringComparison.OrdinalIgnoreCase)))
        {
            Node3D full;
            try
            {
                full = kind.Tree ? RuntimeNativeSpeedTree.Place(records, content, kind.Form, kind.First, kind.Path, units, 0)
                    : new RuntimeNativeNifPrototype(FalloutNifFile.Read(content.TryRead(kind.Path, null, out var bytes, out _) ? bytes : throw new FileNotFoundException("The model is missing.")), units, contentSource: content).InstantiatePlaced(Transform3D.Identity);
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
            {
                failed++;
                GD.Print($"OPENNV_FAR_LOOK_SKIPPED {kind.Path}: {error.Message}");
                continue;
            }
            // A far copy lies among many others of its kind, each with a few numbers of its own.
            using var crowd = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, Mesh = kind.Shape, InstanceCount = 1 };
            crowd.SetInstanceTransform(0, Transform3D.Identity);
            crowd.SetInstanceCustomData(0, new(NativeExteriorDetailBlend.Beside((0, -1), Vector3.Zero, 1), -1, -1, -1));
            var copy = new MultiMeshInstance3D { Multimesh = crowd };
            NativeExteriorDetailBlend.Mark(copy, NativeExteriorDetailBlend.StandIn);
            near.AddChild(full);
            far.AddChild(copy);
            foreach (var stage in new[] { near, far }) Aim(stage, kind.Extent);
            for (var frame = 0; frame < 2; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            using var one = near.GetTexture().GetImage();
            using var other = far.GetTexture().GetImage();
            var (nearColor, nearFills) = Seen(one);
            var (farColor, farFills) = Seen(other);
            if (nearFills + farFills > 0)
            {
                var pair = Image.CreateEmpty(LookSide, LookSide * 2, false, one.GetFormat());
                pair.BlitRect(one, new(0, 0, LookSide, LookSide), Vector2I.Zero);
                pair.BlitRect(other, new(0, 0, LookSide, LookSide), new(0, LookSide));
                looks.Add(new($"{kind.Path} {kind.Form}", nearColor, farColor, nearFills, farFills, pair));
            }
            full.Visible = false;
            var fills = kind.Extent * 2.4f / (LookSide / DotsPerRadian);
            var small = Math.Clamp(ShrunkTo, fills * 4, Math.Max(fills * 4, kind.Extent * DotsPerRadian / FewestDots));
            var large = await Averaged(far, fills);
            var tiny = await Averaged(far, small);
            if (large.Solid > 0 && tiny.Solid > 0) shrunk.Add(new($"{kind.Path} {kind.Form}", large.Color, tiny.Color, tiny.Solid * (small / fills) * (small / fills) / large.Solid));
            full.Free();
            copy.Free();
        }
        looks.Sort((one, other) => other.Off.CompareTo(one.Off));
        foreach (var look in looks.Take(200))
            GD.Print($"OPENNV_FAR_LOOK off={look.Off:f3} near={look.Near.R:f2},{look.Near.G:f2},{look.Near.B:f2} far={look.Far.R:f2},{look.Far.G:f2},{look.Far.B:f2} fills={look.NearFills:p2}->{look.FarFills:p2} {look.Path}");
        shrunk.Sort((one, other) => other.Off.CompareTo(one.Off));
        foreach (var one in shrunk.Take(150))
            GD.Print($"OPENNV_SHRUNK brightness={one.Brightness:f2} fullness={one.Fullness:f2} color={one.Large.R:f2},{one.Large.G:f2},{one.Large.B:f2}->{one.Small.R:f2},{one.Small.G:f2},{one.Small.B:f2} {one.Path}");
        GD.Print($"OPENNV_SHRUNK_ALL kinds={shrunk.Count} darker={shrunk.Count(one => one.Brightness < .85f)} brighter={shrunk.Count(one => one.Brightness > 1.18f)} thinner={shrunk.Count(one => one.Fullness < .8f)} fuller={shrunk.Count(one => one.Fullness > 1.25f)}");
        Directory.CreateDirectory(folder);
        SaveSheet(looks, Path.Combine(folder, "far-looks.png"));
        GD.Print($"OPENNV_FAR_LOOKS kinds={looks.Count} skipped={failed} otherColor={looks.Count(look => look.Colors > .15f)} otherFullness={looks.Count(look => look.FarFills < look.NearFills * .7f || look.FarFills > look.NearFills * 1.4f)}");
    }

    private SubViewport Stage()
    {
        var stage = new SubViewport { Size = new(LookSide, LookSide), OwnWorld3D = true, TransparentBg = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always };
        stage.AddChild(new Camera3D { Name = "Eye", Near = 1, Far = 5000 });
        stage.AddChild(new DirectionalLight3D { Basis = RetailLighting.DirectionalLightBasis(new(.4f, .7f, .6f)), LightEnergy = 1 });
        AddChild(stage);
        return stage;
    }

    // As far away as the full world reaches, with dots as large as those of a whole picture. Only what would not fit is looked at from farther off.
    private static void Aim(SubViewport stage, float extent)
    {
        var angle = LookSide / DotsPerRadian;
        var away = Math.Max(LookFrom, extent * 2.4f / angle);
        var eye = stage.GetNode<Camera3D>("Eye");
        eye.Fov = Mathf.RadToDeg(angle);
        eye.LookAtFromPosition(new Vector3(.3f, .25f, 1).Normalized() * away, Vector3.Zero);
    }

    private async Task<(Color Color, float Solid)> Averaged(SubViewport stage, float away)
    {
        stage.GetNode<Camera3D>("Eye").LookAtFromPosition(new Vector3(.3f, .25f, 1).Normalized() * away, Vector3.Zero);
        for (var frame = 0; frame < 2; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        using var picture = stage.GetTexture().GetImage();
        var sum = new Color(0, 0, 0, 0);
        for (var y = 0; y < LookSide; y++) for (var x = 0; x < LookSide; x++) sum += picture.GetPixel(x, y);
        // What was drawn is already weighed by how solid it is.
        return (sum.A > 0 ? sum / sum.A : sum, sum.A);
    }

    private static (Color Color, float Fills) Seen(Image picture)
    {
        var (sum, count) = (Behind * 0, 0f);
        for (var y = 0; y < LookSide; y++) for (var x = 0; x < LookSide; x++) if (picture.GetPixel(x, y) is { A: > .02f } dot)
        {
            sum += dot;
            count += 1;
        }
        return (count == 0 ? Behind : sum / count, count / (LookSide * LookSide));
    }

    private static void SaveSheet(List<Look> looks, string path)
    {
        const int across = 12;
        if (looks.Count == 0) return;
        using var sheet = Image.CreateEmpty(across * LookSide, WorstShown / across * LookSide * 2, false, looks[0].Pair.GetFormat());
        sheet.Fill(new(.75f, .7f, .55f));
        for (var at = 0; at < Math.Min(WorstShown, looks.Count); at++) sheet.BlendRect(looks[at].Pair, new(0, 0, LookSide, LookSide * 2), new(at % across * LookSide, at / across * LookSide * 2));
        sheet.SavePng(path);
    }
}
