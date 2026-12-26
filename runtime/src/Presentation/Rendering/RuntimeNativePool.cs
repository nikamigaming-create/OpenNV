using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>A placed pool: water with a shape of its own, apart from the water of the cell.</summary>
internal sealed partial class RuntimeNativePool : Node3D
{
    private static readonly List<RuntimeNativePool> All = [];
    internal required FalloutFormKey Kind { get; init; }

    public override void _EnterTree() => All.Add(this);
    public override void _ExitTree() => All.Remove(this);

    /// <summary>
    /// The water of a pool above this spot, when it stands higher than what is known already. Its shape is only the surface, so anything solid in between
    /// means that the spot is below the pool's floor and dry.
    /// </summary>
    internal static (float Level, FalloutFormKey Kind)? Over(Node3D who, Vector3 at, uint solid, (float Level, FalloutFormKey Kind)? known)
    {
        var here = who.GetWorld3D();
        foreach (var pool in All)
        {
            if (!pool.IsVisibleInTree() || pool.GetWorld3D() != here) continue;
            foreach (var part in pool.GetChildren().OfType<MeshInstance3D>())
            {
                var reach = part.GlobalTransform * part.GetAabb();
                var level = reach.End.Y;
                if (level <= at.Y || known?.Level >= level || at.X < reach.Position.X || at.X > reach.End.X || at.Z < reach.Position.Z || at.Z > reach.End.Z) continue;
                // From a little above the feet, which rest on the ground itself.
                var from = at + Vector3.Up * .1f;
                if (level > from.Y)
                {
                    using var query = NativeRays.Between(new(at.X, level, at.Z), from, solid);
                    if (who is CollisionObject3D own) query.Exclude = [own.GetRid()];
                    using var hit = here.DirectSpaceState.IntersectRay(query);
                    if (hit.Count != 0) continue;
                }
                known = (level, pool.Kind);
            }
        }
        return known;
    }
}
