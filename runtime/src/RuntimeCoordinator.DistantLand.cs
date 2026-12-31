using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    // The land around each world that has been visited. It is loaded once and goes along from place to place; indoors it waits here.
    private readonly Dictionary<FalloutFormKey, RuntimeNativeExteriorLod> _nativeDistantLands = [];

    private void AttachDistantLand(NativeCellRoot root, FalloutExteriorGridScene grid)
    {
        var world = grid.Scene.Cell.Worldspace ?? throw new InvalidDataException("Distant land has no worldspace.");
        if (_nativeDistantLands.TryGetValue(world, out var land) && IsInstanceValid(land)) land.GetParent()?.RemoveChild(land);
        else
        {
            land = new RuntimeNativeExteriorLod();
            land.Configure(_nativePluginStack!, RuntimeLiveContentSource.Current!, grid, _configuration.World.GameUnitsToMeters, StandsOutdoors,
                NativeEmittance, NativeFarLight, () => _nativeReferences?.DistantLandInRuins == true);
            _nativeDistantLands[world] = land;
        }
        root.AddChild(land);
        root.DistantLand = land;
        land.Grass.Environment = root.Environment;
        land.SetDetailGrid(grid);
    }

    private RuntimeNativePlacedLight NativeFarLight(FalloutPlacedReference reference, FalloutBaseObjectDefinition known, Transform3D place) => RuntimeNativePlacedLightBuilder.Far(
        reference, known, place, _configuration.World.GameUnitsToMeters, _configuration.Renderer.PointLightEnergyScale, _configuration.Renderer.MinimumPointLightEnergy,
        _nativePluginStack!, NativeRegionEmittance);

    /// <param name="ordinary">Whether it stands as far as the records alone go.</param>
    private bool StandsOutdoors(FalloutFormKey reference, bool ordinary) => _nativeReferences is not { } world ||
        ordinary && !world.Holds(reference) || world.IsEnabled(reference);

    /// <summary>Takes the distant land out of a place that is about to be freed.</summary>
    private static void DetachDistantLand(NativeCellRoot root)
    {
        if (root.DistantLand is not { } land) return;
        root.DistantLand = null;
        if (IsInstanceValid(land) && land.GetParent() == root) root.RemoveChild(land);
    }

    /// <summary>Gives the distant land back to the place that a failed journey never left.</summary>
    private void ReturnDistantLand(NativeCellRoot root, FalloutCellScene scene)
    {
        if (scene.Cell.Worldspace is not { } world || root.DistantLand is not { } land || IsInstanceValid(land) && land.GetParent() == root) return;
        var eye = _nativePlayer!.GlobalPosition / _configuration.World.GameUnitsToMeters;
        AttachDistantLand(root, ResolveExterior(world, [eye.X, -eye.Z, eye.Y]));
    }

    private IEnumerable<Task> StopDistantLands() => _nativeDistantLands.Values.Where(IsInstanceValid).Select(land => land.StopSourceReads()).ToArray();

    private void FreeWaitingDistantLands()
    {
        foreach (var land in _nativeDistantLands.Values.Where(land => IsInstanceValid(land) && land.GetParent() is null)) land.Free();
        _nativeDistantLands.Clear();
    }
}
