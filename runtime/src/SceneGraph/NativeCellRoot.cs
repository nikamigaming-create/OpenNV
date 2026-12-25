using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.SceneGraph;

/// <summary>
/// The scene of one loaded place. Everything placed there is a child of it, thousands of nodes in all, so the few parts others keep asking for
/// are named here instead of being searched for among them.
/// </summary>
internal sealed partial class NativeCellRoot : Node3D
{
    private readonly HashSet<RuntimeNativeLandscapeTransport> _landscapes = [];

    internal Presentation.Rendering.RayTracing.NativeRayScene Rays { get; } = new();
    internal RuntimeNativeExteriorEnvironment? Environment { get; set; }
    internal RuntimeNativeExteriorLod? DistantLand { get; set; }
    internal RuntimeNativeGrassOwner? Grass { get; set; }
    internal RuntimeNativeWater? Water { get; set; }

    /// <summary>The pieces of land in this place, resident or kept for a return, without those that were freed.</summary>
    internal IReadOnlyCollection<RuntimeNativeLandscapeTransport> Landscapes
    {
        get
        {
            _landscapes.RemoveWhere(land => !IsInstanceValid(land) || land.IsQueuedForDeletion());
            return _landscapes;
        }
    }

    internal void AddLandscape(RuntimeNativeLandscapeTransport land)
    {
        _landscapes.Add(land);
        AddChild(land);
        Presentation.Rendering.RayTracing.NativeRayScene.Admit(land, Presentation.Rendering.RayTracing.NativeRayScene.Near, shown: true);
    }

    public override void _Notification(int what)
    {
        if (what == NotificationPredelete) Rays.Retire();
    }
}
