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
        for (var thing = 0; thing < things.Length; thing++) crowd.SetInstanceTransform(thing, Place(model.Box, things[thing]));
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
    private static Transform3D Place(Aabb model, TacticsStandingThing thing)
    {
        var row = thing.Row;
        var basis = row.Loose
            ? new Basis(Vector3.Up, Mathf.DegToRad(thing.Turn)).Scaled(Vector3.One * (row.Fit == TacticsFit.None ? 1 : thing.Box.Y / model.Size.Y))
            : TacticsShapes.Fitted(model.Size, row.Fit, row.Turn + thing.Turn, thing.Box, thing.LooksLeft);
        basis = basis.Scaled(Vector3.One * row.Scale * thing.Size);
        var bounds = new Transform3D(basis, Vector3.Zero) * model;
        // Whatever grows or was thrown there stands on the middle of its foot, not of its reach.
        var middle = row.Loose ? Vector3.Zero : bounds.GetCenter() with { Y = 0 };
        return new(basis, thing.Foot - middle - Vector3.Up * (row.Hangs ? bounds.End.Y : bounds.Position.Y));
    }
}
