using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private FalloutFormKey? _bodyLook;

    /// <summary>A script had this body turn to somebody as a whole. It stays turned to them while it stands.</summary>
    internal bool LooksWithBody => _bodyLook is not null;

    /// <summary>Turns the whole body to somebody from now on, or lets it go its own way again.</summary>
    internal void LookWithBody(FalloutFormKey? target) => _bodyLook = target == _state.Reference ? null : target;

    private bool Walks => _actor is CharacterBody3D { Velocity: var speed } && speed.X * speed.X + speed.Z * speed.Z > .05f * .05f;

    /// <summary>Whoever walks looks where they walk, and whoever fights at their enemy; the turning goes on when they stand again.</summary>
    internal void AdvanceBodyLook(double delta)
    {
        if (_bodyLook is not { } target || Dead || OwnsPose || _state.Unconscious || Walks) return;
        if (DeedPoint(target) is not { } point) return;
        var way = point - _actor.GlobalPosition;
        way.Y = 0;
        if (way.LengthSquared() > .01f) FacePackageDirection(way.Normalized(), delta);
    }
}
