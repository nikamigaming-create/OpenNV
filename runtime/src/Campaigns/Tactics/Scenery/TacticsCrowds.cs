using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Stands the models of a mission's things in it. Those of one model that are near each other are drawn in one go.</summary>
internal sealed partial class TacticsCrowds : Node3D
{
    // In metres. Small enough to leave out what is not in view, large enough to be few.
    private const float Block = 48;

    private readonly List<(MultiMesh Crowd, float[] Feet)> _crowds = [];
    internal TacticsModelPaint? Receiver { get; set; }
    private float _highest = float.PositiveInfinity;

    /// <summary>Everything that has to be done, in steps small enough for one picture each.</summary>
    /// <param name="missing">Hears of models that nobody has.</param>
    internal IEnumerable<Action> Steps(IEnumerable<TacticsStandingThing> things, ClassicOwnedWorldAssets assets, Action<string> missing) =>
        things.GroupBy(thing => (thing.Model, thing.Row.Plant)).Select(alike => (Action)(() => Stand(alike.Key.Model, alike.Key.Plant, alike, assets, missing)));

    /// <summary>Leaves out everything that stands above a height.</summary>
    internal void CutAbove(float? height)
    {
        var highest = height ?? float.PositiveInfinity;
        if (highest == _highest) return;
        _highest = highest;
        foreach (var (crowd, feet) in _crowds) Show(crowd, feet);
    }

    private void Stand(string model, bool isPlant, IEnumerable<TacticsStandingThing> things, ClassicOwnedWorldAssets assets, Action<string> missing)
    {
        ClassicCountryModel shape;
        try { shape = new(assets.Parts(model, isPlant)); }
        catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
        {
            missing($"{model} ({error.Message})");
            return;
        }
        foreach (var block in things.GroupBy(thing => (Mathf.FloorToInt(thing.Foot.X / Block), Mathf.FloorToInt(thing.Foot.Z / Block)))) AddCrowd(shape, [.. block.OrderBy(thing => thing.Foot.Y)]);
    }

    private void AddCrowd(ClassicCountryModel model, TacticsStandingThing[] things)
    {
        var crowd = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = model.Shape, InstanceCount = things.Length });
        Vector3[]? faces = null;
        for (var thing = 0; thing < things.Length; thing++)
        {
            var pose = Place(model.Box, things[thing]);
            crowd.SetInstanceTransform(thing, pose);
            if (Receiver is { Count: > 0 } marks && things[thing].Origin is { } tile && marks.Needs(tile))
                marks.Place(tile, pose, faces ??= model.Shape.GetFaces());
        }
        // They are in order of height, so that all above a height can be left out by their number.
        var feet = Array.ConvertAll(things, thing => thing.Foot.Y);
        _crowds.Add((crowd, feet));
        Show(crowd, feet);
        AddChild(new MultiMeshInstance3D { Multimesh = crowd });
    }

    private void Show(MultiMesh crowd, float[] feet)
    {
        var below = Array.BinarySearch(feet, _highest);
        if (below < 0) below = ~below;
        while (below > 0 && feet[below - 1] >= _highest) below--;
        crowd.VisibleInstanceCount = below;
    }

    /// <summary>Stands a model on its spot, as large as its row says and turned as it was painted.</summary>
    internal static Transform3D Place(Aabb model, TacticsStandingThing thing)
    {
        var row = thing.Row;
        // The pivot of rooted vegetation is the soil line. A root below the pivot belongs
        // underground and must not lift the trunk or count towards its above-ground height.
        var rooted = row.Plant && !row.Hangs && model.Position.Y < 0 && model.End.Y > 0;
        var size = rooted ? model.Size with { Y = model.End.Y } : model.Size;
        var basis = row.ByFoot ? new Basis(Vector3.Up, Mathf.DegToRad(row.Turn + thing.Turn - (thing.LooksLeft ? 90 : 0)))
            : row.Loose
            ? new Basis(Vector3.Up, Mathf.DegToRad(thing.Turn)).Scaled(Vector3.One * (row.Fit == TacticsFit.None ? 1 : thing.Box.Y / size.Y))
            : TacticsShapes.Fitted(size, row.Fit, row.Turn + thing.Turn, thing.Box, thing.LooksLeft);
        basis = basis.Scaled(Vector3.One * row.Scale * thing.Size);
        // One section of something large need not touch the floor of its tile, nor fill it.
        if (row.ByFoot) return new(basis, thing.Foot);
        var bounds = new Transform3D(basis, Vector3.Zero) * model;
        // Whatever grows or was thrown there stands on the middle of its foot, not of its reach.
        var middle = row.Loose ? Vector3.Zero : bounds.GetCenter() with { Y = 0 };
        return new(basis, thing.Foot - middle - Vector3.Up * (row.Hangs ? bounds.End.Y : rooted ? 0 : bounds.Position.Y));
    }
}
