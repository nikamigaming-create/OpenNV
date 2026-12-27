using System.Collections.Concurrent;
using System.Diagnostics;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Puts all the hand-made sites up, a few things at a time, and knows what is solid in them.</summary>
internal sealed partial class ClassicCountrySites : Node3D
{
    private const float Cell = ClassicSiteSurface.Cell;
    // From so many times its own size away a thing is no more than a dot of the screen.
    private const float OneDot = 935;
    // Things stand at least so many metres from the ground of a meeting on the road.
    private const float BesideMeeting = 10;
    private sealed class Stand
    {
        internal required ClassicCountrySite Site;
        internal Node3D? Root;
        internal int Awaited;
        internal bool Known;
        internal readonly HashSet<(int, int)> Solid = [];
        internal int Left, Right, Top, Bottom;
        internal void Block((int X, int Y) cell)
        {
            if (Solid.Count == 0)
            {
                Left = Right = cell.X;
                Top = Bottom = cell.Y;
            }
            if (!Solid.Add(cell)) return;
            Left = Math.Min(Left, cell.X);
            Right = Math.Max(Right, cell.X);
            Top = Math.Min(Top, cell.Y);
            Bottom = Math.Max(Bottom, cell.Y);
        }
    }
    private readonly List<Stand> _stands = [];
    private ClassicCountryMap _map = null!;
    private ClassicOwnedWorldAssets _assets = null!;
    private ShaderMaterial _earth = null!;
    internal List<string> Missing { get; } = [];
    internal IEnumerable<ClassicCountrySite> All => _stands.Select(stand => stand.Site);
    internal bool Settled => _stands.All(stand => stand.Awaited == 0);

    internal void Configure(ClassicCountryMap map, ClassicOwnedWorldAssets assets, ShaderMaterial earth)
    {
        Name = "ClassicCountrySites";
        (_map, _assets, _earth) = (map, assets, earth);
        Missing.AddRange(map.Lost);
        foreach (var site in map.Sites) _stands.Add(new() { Site = site });
        foreach (var stand in _stands) Raise(stand);
        _work = Task.Factory.StartNew(Work, TaskCreationOptions.LongRunning);
    }

    // One more thread builds the things, from its own copy of the assets, so that nobody has to wait for them on the road.
    private sealed record Built(Stand Stand, Node3D Root, int Index, Node3D? Made, float Size, (int, int)[] Solid, string? Fault);
    private readonly BlockingCollection<(Stand Stand, Node3D Root, int Index)> _asked = [];
    private readonly ConcurrentQueue<Built> _built = new();
    private readonly CancellationTokenSource _over = new();
    private Task? _work;

    private void Raise(Stand stand)
    {
        Drop(stand);
        stand.Root = new Node3D { Name = "Site" };
        AddChild(stand.Root);
        // Resolve load-bearing parts before attachments regardless of the order in the recipe.
        foreach (var index in Enumerable.Range(0, stand.Site.Things.Length)
            .OrderBy(i => ClassicSiteSupport.Suspended(stand.Site.Things[i].Model)))
        {
            if (Cleared(stand.Site.Spot(stand.Site.Things[index]).Ground)) continue;
            stand.Awaited++;
            _asked.Add((stand, stand.Root, index));
        }
    }

    /// <summary>Whether a spot of the ground is in the way of those who meet on the road.</summary>
    private bool Cleared(Vector2 ground) => _map.Clearing is { } here && ClassicCountryMap.Outside(here, ClassicCountryMap.Map(ground)) < BesideMeeting;

    private static void Drop(Stand stand)
    {
        stand.Root?.QueueFree();
        stand.Root = null;
        stand.Awaited = 0;
        stand.Solid.Clear();
    }

    /// <summary>The ground has changed round a spot of the map, so everything there is put up again on it.</summary>
    internal void Renew(Vector2 at)
    {
        var reach = new Vector2(ClassicCountryMap.HalfAcross, ClassicCountryMap.HalfAlong).Length() + 70;
        foreach (var stand in _stands.Where(stand => stand.Site.Far(at) < reach + stand.Site.Reach)) Raise(stand);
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
        var shapes = new Dictionary<string, ClassicSiteSurface>(StringComparer.OrdinalIgnoreCase);
        Node3D? previous = null;
        var support = new ClassicSiteSupport();
        float Ground(Vector2 spot) => _map.HeightAt(ClassicCountryMap.Map(spot));
        try
        {
            foreach (var (stand, root, index) in _asked.GetConsumingEnumerable(_over.Token))
            {
                if (stand.Root != root) continue;
                if (previous != root)
                {
                    previous = root;
                    support = new();
                }
                var thing = stand.Site.Things[index];
                var model = thing.Model;
                Node3D? made = null;
                var clock = Stopwatch.StartNew();
                try
                {
                    made = assets.Placed(model);
                    if (model.Contains("rocks/", StringComparison.OrdinalIgnoreCase) && !model.Contains("entrance", StringComparison.OrdinalIgnoreCase)) ClassicRockShell.Close(made);
                    if (thing.Value(7, 1) is not 1 and var shade) ClassicOwnedWorldAssets.Dye(made, [shade, shade * .92f, shade * .86f]);
                    var open = model.Contains("/plants/", StringComparison.Ordinal) || model.Contains("/flags/", StringComparison.Ordinal);
                    if (!shapes.TryGetValue(model, out var shape))
                        shapes.Add(model, shape = new(ClassicSceneryPlacement.Bounds(made), open ? [] : Faces(made)));
                    Aabb Extent(ClassicSiteThing other)
                    {
                        if (shapes.TryGetValue(other.Model, out var existing)) return existing.Bounds;
                        var sample = assets.Placed(other.Model);
                        try { return ClassicSceneryPlacement.Bounds(sample); }
                        finally { sample.Free(); }
                    }
                    var (ground, yaw) = ClassicSitePaving.Align(stand.Site, thing, shape.Bounds, Extent);
                    var turn = new Basis(Vector3.Up, yaw) * Basis.FromEuler(new(Mathf.DegToRad(thing.Value(5)), 0, Mathf.DegToRad(thing.Value(6))));
                    var scale = thing.Value(4, 1);
                    var basis = turn * Basis.FromScale(Vector3.One * scale);
                    var rise = shape.Foot(thing, ground, basis, Ground) + thing.Value(3);
                    made.Transform = support.Place(thing, shape, new(basis, new(ground.X, rise, ground.Y)), Ground);
                    var paving = ClassicSitePaving.IsCourse(thing);
                    if (paving || model == "own:hoist_ropes")
                    {
                        if (paving) ClassicSitePaving.Fit(made, stand.Site, thing, shape.Bounds, _map);
                        else support.Rig(made, shape, made.Transform, Ground);
                        var actual = Faces(made);
                        if (actual.Length == 0) throw new InvalidDataException("A fitted assembly was empty.");
                        shape = new(actual.Aggregate(new Aabb(actual[0], Vector3.Zero), (box, point) => box.Expand(point)), actual);
                    }
                    var solid = shape.Solid(made.Transform, _map.Cell);
                    support.Add(shape, made.Transform);
                    _built.Enqueue(new(stand, root, index, made, shape.Bounds.Size.Length() * scale, solid, null));
                    if (clock.ElapsedMilliseconds > 250) GD.Print($"OPENNV_CLASSIC_SITE_SLOW {model} {clock.ElapsedMilliseconds}ms");
                }
                catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
                {
                    made?.Free();
                    _built.Enqueue(new(stand, root, index, null, 0, [], $"{stand.Site.Recipe.Name}: {model}: {error.Message}"));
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
        var (stand, root, index, made, size, solid, fault) = row;
        if (stand.Root != root)
        {
            made?.Free();
            return;
        }
        stand.Awaited--;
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
        var thing = stand.Site.Things[index];
        made.SetMeta("source_model", thing.Model);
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
        foreach (var cell in solid) stand.Block(cell);
    }

    private static Vector3[] Faces(Node3D made)
    {
        var points = new List<Vector3>();
        foreach (var mesh in made.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Where(mesh => mesh.Mesh is not null && mesh.Layers != 0))
        {
            var place = mesh.Transform;
            for (var above = mesh.GetParent() as Node3D; above is not null && above != made; above = above.GetParent() as Node3D) place = above.Transform * place;
            var faces = mesh.Mesh.GetFaces();
            foreach (var point in faces) points.Add(place * point);
        }
        return [.. points];
    }

    /// <summary>Whether somebody as wide as <c>girth</c> metres would stand in something solid.</summary>
    internal bool Blocks(Vector2 at, float girth)
    {
        var ground = ClassicCountryMap.Ground(at);
        var left = Mathf.FloorToInt((ground.X - girth) / Cell);
        var right = Mathf.FloorToInt((ground.X + girth) / Cell);
        var top = Mathf.FloorToInt((ground.Y - girth) / Cell);
        var bottom = Mathf.FloorToInt((ground.Y + girth) / Cell);
        foreach (var stand in _stands)
        {
            if (stand.Solid.Count == 0 || left > stand.Right || right < stand.Left || top > stand.Bottom || bottom < stand.Top) continue;
            for (var x = left; x <= right; x++)
                for (var y = top; y <= bottom; y++)
                {
                    if (!stand.Solid.Contains((x, y))) continue;
                    var corner = new Vector2(x * Cell, y * Cell);
                    var nearest = ground.Clamp(corner, corner + Vector2.One * Cell);
                    if (nearest.DistanceSquaredTo(ground) <= girth * girth) return true;
                }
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
