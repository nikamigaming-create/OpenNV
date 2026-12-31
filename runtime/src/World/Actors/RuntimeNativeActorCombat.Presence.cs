using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    // Replaced whole when somebody comes or goes, so that nobody's look round is upset by it.
    private static RuntimeNativeActorCombat[] _present = [];
    private static readonly Dictionary<FalloutFormKey, RuntimeNativeActorCombat> PresentByReference = [];

    private Godot.Collections.Array<Rid>? _ownBodies;

    /// <summary>What of this one is solid, and so stops no look or shot of their own. Whoever adds to it takes a copy.</summary>
    internal Godot.Collections.Array<Rid> CollisionRids => _ownBodies ??= new(_actor
        .FindChildren("*", nameof(CollisionObject3D), true, false).Prepend(_actor).OfType<CollisionObject3D>().Select(body => body.GetRid()));

    private static void ForgetBodies(Node node)
    {
        if (node is CollisionObject3D && Find(node) is { } owner) owner._ownBodies = null;
    }

    public override void _EnterTree()
    {
        if (_present.Length == 0)
        {
            SceneTreeWatch.Observe(GetTree());
            SceneTreeWatch.Entered += ForgetBodies;
            SceneTreeWatch.Left += ForgetBodies;
        }
        _ownBodies = null;
        _present = [.. _present, this];
        PresentByReference[_state.Reference] = this;
    }

    public override void _ExitTree()
    {
        _present = [.. _present.Where(actor => actor != this)];
        if (_present.Length == 0)
        {
            SceneTreeWatch.Entered -= ForgetBodies;
            SceneTreeWatch.Left -= ForgetBodies;
        }
        // Whoever has taken this one's place keeps it.
        if (PresentByReference.GetValueOrDefault(_state.Reference) == this) PresentByReference.Remove(_state.Reference);
        RetireSourceBindings(leaving: true);
    }

    /// <summary>Everybody with a body in the scene.</summary>
    internal static IEnumerable<RuntimeNativeActorCombat> Present => _present.Where(actor => !actor.IsQueuedForDeletion());

    /// <summary>The one with this reference, when they have a body in the scene.</summary>
    internal static RuntimeNativeActorCombat? PresentAs(FalloutFormKey reference) =>
        PresentByReference.GetValueOrDefault(reference) is { } actor && !actor.IsQueuedForDeletion() ? actor : null;

    private bool SharesWorld(RuntimeNativeActorCombat other) => ReferenceEquals(other._world, _world) && ReferenceEquals(other._context, _context);

    private IEnumerable<RuntimeNativeActorCombat> CombatActors => Present.Where(SharesWorld);

    private RuntimeNativeActorCombat? CombatActor(FalloutFormKey reference) => PresentAs(reference) is { } actor && SharesWorld(actor) ? actor : null;
}
