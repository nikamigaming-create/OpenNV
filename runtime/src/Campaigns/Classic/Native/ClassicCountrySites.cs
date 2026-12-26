using System.Collections.Concurrent;
using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// A spot in the open land made by hand. It lies at a point of the map, or so far along the road between two places and so many
/// metres to the right of it. Things stand around its middle: "model x,z,turn,lift,scale,pitch,roll,shade", in metres and
/// degrees, with +Z toward the road.
/// </summary>
internal sealed record ClassicSiteRecipe(string Name, string Story, string[] Things, float[]? At = null, string[]? Between = null, float Share = .5f, float Aside = 0,
    float Turn = 0, float Clear = 12);
/// <summary>Where a bomb came down: the spot of the map, how far away in metres its rim stands, and how high.</summary>
internal sealed record ClassicCrater(float[] At, float Rim, float High);
internal sealed record ClassicSiteRecipes(string Schema, Dictionary<string, ClassicSiteRecipe[]> Campaigns, Dictionary<string, ClassicCrater[]> Craters)
{
    internal static (ClassicSiteRecipe[] Sites, ClassicCrater[] Craters) Of(string campaign)
    {
        var all = JsonSerializer.Deserialize<ClassicSiteRecipes>(Godot.FileAccess.GetFileAsString("res://config/classic-country-sites-v1.json")) ?? throw new InvalidDataException("The hand-made sites are absent.");
        if (all.Schema != "opennv-classic-country-sites/v1") throw new InvalidDataException("The hand-made sites are unsupported.");
        return (all.Campaigns.GetValueOrDefault(campaign) ?? [], all.Craters.GetValueOrDefault(campaign) ?? []);
    }
}

/// <summary>A site with its place in the land. <c>Yaw</c> turns its own +Z toward the road.</summary>
internal sealed record ClassicCountrySite(ClassicSiteRecipe Recipe, Vector2 At, float Yaw, float Level)
{
    internal float Far(Vector2 at) => At.DistanceTo(at) * ClassicCountryMap.Metres;
}

/// <summary>Puts all the hand-made sites up, a few things at a time, and knows what is solid in them.</summary>
internal sealed partial class ClassicCountrySites : Node3D
{
    private const float Cell = .25f;
    // From so many times its own size away a thing is no more than a dot of the screen.
    private const float OneDot = 935;
    private sealed class Stand
    {
        internal required ClassicCountrySite Site;
        internal required (string Model, float[] Set)[] Things;
        internal Node3D? Root;
        internal int Next;
        internal bool Known;
        internal readonly HashSet<(int, int)> Solid = [];
    }
    private readonly List<Stand> _stands = [];
    private ClassicCountryMap _map = null!;
    private ClassicOwnedWorldAssets _assets = null!;
    private ShaderMaterial _earth = null!;
    internal List<string> Missing { get; } = [];
    internal IEnumerable<ClassicCountrySite> All => _stands.Select(stand => stand.Site);
    internal bool Settled => _stands.All(stand => stand.Root is null || stand.Next >= stand.Things.Length);

    internal void Configure(ClassicCountryMap map, ClassicOwnedWorldAssets assets, ShaderMaterial earth)
    {
        Name = "ClassicCountrySites";
        (_map, _assets, _earth) = (map, assets, earth);
        Missing.AddRange(map.Lost);
        foreach (var site in map.Sites) _stands.Add(new() { Site = site, Things = [.. site.Recipe.Things.Select(Read)] });
        foreach (var stand in _stands) Raise(stand);
        _work = Task.Factory.StartNew(Work, TaskCreationOptions.LongRunning);
    }

    internal static (string, float[]) Read(string thing)
    {
        var cut = thing.LastIndexOf(' ');
        if (cut < 0) return (Whole(thing), []);
        return (Whole(thing[..cut]), [.. thing[(cut + 1)..].Split(',').Select(value => float.Parse(value, CultureInfo.InvariantCulture))]);
        static string Whole(string model) => string.Join('+', model.Split('+', StringSplitOptions.TrimEntries).Select(part =>
        {
            if (part.Contains(':')) return part;
            var at = part.IndexOf('@');
            var path = at < 0 ? part : part[..at];
            return $"meshes/{path}.nif{(at < 0 ? "" : part[at..])}";
        }));
    }

    // One more thread builds the things, from its own copy of the assets, so that nobody has to wait for them on the road.
    private sealed record Built(Stand Stand, Node3D Root, int Index, Node3D? Made, Vector3[] Shape, string? Fault);
    private readonly BlockingCollection<(Stand Stand, Node3D Root, int Index)> _asked = [];
    private readonly ConcurrentQueue<Built> _built = new();
    private readonly CancellationTokenSource _over = new();
    private Task? _work;

    private void Raise(Stand stand)
    {
        Drop(stand);
        if (_map.Clearing is { } here && ClassicCountryMap.Outside(here, stand.Site.At) < stand.Site.Recipe.Clear + 4) return;
        stand.Root = new Node3D { Name = "Site" };
        AddChild(stand.Root);
        stand.Next = 0;
        for (var index = 0; index < stand.Things.Length; index++) _asked.Add((stand, stand.Root, index));
    }
    private static void Drop(Stand stand)
    {
        stand.Root?.QueueFree();
        stand.Root = null;
        stand.Solid.Clear();
    }

    /// <summary>The ground has changed round a spot of the map, so everything there is put up again on it.</summary>
    internal void Renew(Vector2 at)
    {
        var reach = new Vector2(ClassicCountryMap.HalfAcross, ClassicCountryMap.HalfAlong).Length() + 70;
        foreach (var stand in _stands.Where(stand => stand.Site.Far(at) < reach + stand.Site.Recipe.Clear)) Raise(stand);
    }
    internal void Finish()
    {
        // The other thread waits for the renderer now and then, which only this one can serve.
        while (!Settled)
        {
            if (_work is { IsFaulted: true } broken) throw broken.Exception!;
            PutUp(double.PositiveInfinity);
            RenderingServer.ForceSync();
        }
    }
    public override void _Process(double delta) => PutUp(2);
    /// <summary>Set while the land goes from one scene to another, which its helper outlives.</summary>
    internal bool Moving { get; set; }
    public override void _ExitTree()
    {
        if (Moving) return;
        _over.Cancel();
        while (_work is { IsCompleted: false }) RenderingServer.ForceSync();
        try { _work?.Wait(); } catch (AggregateException) { }
        while (_built.TryDequeue(out var row)) row.Made?.Free();
    }

    private void Work()
    {
        using var assets = _assets.Again();
        var shapes = new Dictionary<string, Vector3[]>(StringComparer.OrdinalIgnoreCase);
        try
        {
            foreach (var (stand, root, index) in _asked.GetConsumingEnumerable(_over.Token))
            {
                if (stand.Root != root) continue;
                var (model, set) = stand.Things[index];
                Node3D? made = null;
                var clock = Stopwatch.StartNew();
                try
                {
                    made = assets.Placed(model);
                    if (model.Contains("rocks/", StringComparison.OrdinalIgnoreCase) && !model.Contains("entrance", StringComparison.OrdinalIgnoreCase)) ClassicRockShell.Close(made);
                    if (set.Length > 7 && set[7] is not 1 and var shade) ClassicOwnedWorldAssets.Dye(made, [shade, shade * .92f, shade * .86f]);
                    var open = model.Contains("/plants/", StringComparison.Ordinal) || model.Contains("/flags/", StringComparison.Ordinal);
                    if (!shapes.TryGetValue(model, out var shape)) shapes.Add(model, shape = open ? [] : Shape(made));
                    _built.Enqueue(new(stand, root, index, made, shape, null));
                    if (clock.ElapsedMilliseconds > 250) GD.Print($"OPENNV_CLASSIC_SITE_SLOW {model} {clock.ElapsedMilliseconds}ms");
                }
                catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
                {
                    made?.Free();
                    _built.Enqueue(new(stand, root, index, null, [], $"{stand.Site.Recipe.Name}: {model}: {error.Message}"));
                }
            }
        }
        catch (OperationCanceledException) { }
    }

    private void PutUp(double milliseconds)
    {
        var clock = Stopwatch.StartNew();
        while (clock.Elapsed.TotalMilliseconds < milliseconds && _built.TryDequeue(out var row)) Put(row);
    }

    private void Put(Built row)
    {
        var (stand, root, index, made, shape, fault) = row;
        if (stand.Root != root)
        {
            made?.Free();
            return;
        }
        stand.Next++;
        if (made is null)
        {
            if (!Missing.Contains(fault!))
            {
                Missing.Add(fault!);
                GD.PushWarning(fault);
            }
            return;
        }
        made.SetMeta("source_site", stand.Site.Recipe.Name);
        made.SetMeta("source_model", stand.Things[index].Model);
        var set = stand.Things[index].Set;
        float Value(int at, float other = 0) => at < set.Length ? set[at] : other;
        var site = stand.Site;
        var middle = ClassicCountryMap.Ground(site.At);
        var ground = middle + new Vector2(Value(0), Value(1)).Rotated(-site.Yaw);
        made.Position = new(ground.X, _map.HeightAt(ClassicCountryMap.Map(ground)) + Value(3), ground.Y);
        made.Basis = new Basis(Vector3.Up, site.Yaw + Mathf.DegToRad(Value(2))) * Basis.FromEuler(new(Mathf.DegToRad(Value(5)), 0, Mathf.DegToRad(Value(6)))) * Basis.FromScale(Vector3.One * Value(4, 1));
        var size = ClassicSceneryPlacement.Bounds(made).Size.Length();
        foreach (var shown in made.FindChildren("*", "VisualInstance3D", true, false).OfType<VisualInstance3D>().Where(shown => shown.Layers != 0))
        {
            shown.Layers = ClassicWorldPreview.PresentationLayer;
            if (shown is not GeometryInstance3D drawn) continue;
            if (shown is MeshInstance3D { Mesh: { } mesh } built)
                for (var surface = 0; surface < mesh.GetSurfaceCount(); surface++)
                    if (built.GetActiveMaterial(surface)?.ResourceName.Split('+', '|')[0] is "soil" or "dirt") built.SetSurfaceOverrideMaterial(surface, _earth);
            drawn.VisibilityRangeEnd = size * OneDot;
            if (size < .8f) drawn.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        }
        root.AddChild(made);
        // Whatever of it is between the knee and the head of somebody who walks there is in the way.
        foreach (var point in shape)
        {
            var at = made.Transform * point;
            var high = at.Y - _map.HeightAt(ClassicCountryMap.Map(new(at.X, at.Z)));
            if (high is > .45f and < 1.75f) stand.Solid.Add((Mathf.FloorToInt(at.X / Cell), Mathf.FloorToInt(at.Z / Cell)));
        }
    }

    // Points all over the surface of a model, a hand apart.
    private static Vector3[] Shape(Node3D made)
    {
        var points = new HashSet<Vector3I>();
        foreach (var mesh in made.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Where(mesh => mesh.Mesh is not null && mesh.Layers != 0))
        {
            var place = mesh.Transform;
            for (var above = mesh.GetParent() as Node3D; above is not null && above != made; above = above.GetParent() as Node3D) place = above.Transform * place;
            var faces = mesh.Mesh.GetFaces();
            for (var at = 0; at < faces.Length; at++) faces[at] = place * faces[at];
            for (var at = 0; at + 2 < faces.Length; at += 3)
            {
                Vector3 a = faces[at], b = faces[at + 1] - a, c = faces[at + 2] - a;
                var steps = Math.Clamp((int)MathF.Ceiling(Math.Max(b.Length(), Math.Max(c.Length(), (b - c).Length())) / .2f), 1, 400);
                for (var i = 0; i <= steps; i++) for (var j = 0; j <= steps - i; j++) points.Add((Vector3I)((a + b * (i / (float)steps) + c * (j / (float)steps)) / .2f).Round());
            }
        }
        return [.. points.Select(point => (Vector3)point * .2f)];
    }

    /// <summary>Whether somebody as wide as <c>girth</c> metres would stand in something solid.</summary>
    internal bool Blocks(Vector2 at, float girth)
    {
        foreach (var stand in _stands)
        {
            if (stand.Solid.Count == 0 || stand.Site.Far(at) > stand.Site.Recipe.Clear * 2 + 30) continue;
            var ground = ClassicCountryMap.Ground(at);
            var reach = girth + Cell * .5f;
            for (var x = Mathf.FloorToInt((ground.X - reach) / Cell); x <= Mathf.FloorToInt((ground.X + reach) / Cell); x++)
                for (var y = Mathf.FloorToInt((ground.Y - reach) / Cell); y <= Mathf.FloorToInt((ground.Y + reach) / Cell); y++)
                    if (new Vector2((x + .5f) * Cell, (y + .5f) * Cell).DistanceTo(ground) < reach && stand.Solid.Contains((x, y))) return true;
        }
        return false;
    }

    /// <summary>A site the traveller has just come upon for the first time.</summary>
    internal ClassicCountrySite? Found(Vector2 at)
    {
        foreach (var stand in _stands) if (!stand.Known && stand.Root is not null && stand.Site.Far(at) < stand.Site.Recipe.Clear + 8)
        {
            stand.Known = true;
            return stand.Site;
        }
        return null;
    }
}
