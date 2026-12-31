using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    // A line for every model and object that arrives costs real time while the land moves by.
    private static readonly bool ObjectLog = System.Environment.GetEnvironmentVariable("OPENNV_OBJECT_LOG") == "1";

    private readonly FalloutCompassActors _nativeCompassActors = new();

    private FalloutCompassFrame NativeCompass(float stripWidth)
    {
        using var frameWork = Diagnostics.RuntimeFrameWork.Measure(Diagnostics.RuntimeFrameWork.Owner.Compass);
        var player = _nativePlayer!;
        var position = NativePipBoyMapPosition(player);
        var rotation = GamebryoCoordinate.ReferenceEuler(player.GlobalBasis);
        // Only for this one look: people walk, and doors open.
        var sight = new Dictionary<FalloutFormKey, bool>();
        return _nativeReferences!.Compass(new(_nativeActiveCell!.Cell.FormKey,
            [position.X, position.Y, position.Z], [rotation.X, rotation.Y, rotation.Z]),
            player.UnitsToMeters, stripWidth, _nativeQuestState!, _nativeOpeningStageDriver!.EvaluateTargetCondition, Sight, _nativeCompassActors);

        bool? Sight(FalloutFormKey reference)
        {
            if (sight.TryGetValue(reference, out var cached)) return cached;
            if (RuntimeNativeActorCombat.PresentAs(reference) is not { Dead: false, EffectiveEnabled: true } target) return null;
            // Player LOS admits any clear candidate. Its third candidate is
            // always the source bounds quarter-height, even when cached bone
            // nodes replace the first two. One clear exact candidate suffices.
            var quarter = target.DetectionQuarterHeightPoint;
            var exclusions = NativeHold.Keep(new Godot.Collections.Array<Rid>(player.CombatCollisionRids));
            using var query = NativeRays.Between(player.DetectionOrigin, quarter,
                player.CollisionMask | player.CollisionLayer, exclusions);
            using var hit = player.GetWorld3D().DirectSpaceState.IntersectRay(query);
            var visible = hit.Count == 0 || hit["collider"].AsGodotObject() is Node collider && RuntimeNativeActorCombat.Find(collider) == target;
            sight.Add(reference, visible);
            return visible;
        }
    }
}
