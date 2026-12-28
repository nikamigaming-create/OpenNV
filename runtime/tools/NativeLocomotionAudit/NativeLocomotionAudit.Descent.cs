using Godot;
using OpenNV.Runtime.World.Cells;

public partial class NativeLocomotionAudit
{
    /// <summary>
    /// Somebody on a counter gets down on the side that is open, holds them and leads on: not through the wall behind them, not into a drop
    /// without a floor, not onto a floor that leads nowhere, and never by being moved.
    /// </summary>
    private async Task CheckDescent()
    {
        await CheckDescent(contactOffset: 0);
        // A dog touches the ground a little above its root.
        await CheckDescent(contactOffset: .009f);
        GD.Print("OPENNV_NATIVE_DESCENT_PASS openSide=true wallRefused=true deadEndRefused=true depthRefused=true unloadedRefused=true walked=true lowBody=true fixture=synthetic");
    }

    private async Task CheckDescent(float contactOffset)
    {
        var scene = new Node3D();
        AddChild(scene);
        LandingBox(scene, new(0, -.5f, 0), new(12, 1, 12));
        LandingBox(scene, new(0, .55f, 0), new(3, 1.1f, .8f));
        LandingBox(scene, new(0, 1.5f, -.75f), new(8, 3, .3f));
        var body = CorridorBody(scene, new(0, 1.2f, 0));
        body.GetChild<CollisionShape3D>(0).Position += Vector3.Up * contactOffset;
        NativeCharacterStep.SetRootContactOffset(body, contactOffset);
        try
        {
            await SettleCorridorBody(body);
            var pose = body.GlobalTransform;
            if (!body.IsOnFloor() || body.GlobalPosition.Y < 1) throw new InvalidOperationException("The descent fixture does not start on its counter.");
            var target = new Vector3(0, 0, -4);
            Vector3? Find(float drop, Func<Vector3, bool> leadsOn) =>
                NativeCapsuleNavigation.FindDescent(body, target, .4f, drop, _ => true, leadsOn);
            if (Find(2.5f, _ => true) is not { } landing || Math.Abs(landing.Y) > .05f || landing.Z < .4f)
                throw new InvalidOperationException("Nobody got down from the open side of the counter.");
            if (Find(2.5f, _ => false) is not null) throw new InvalidOperationException("A descent led onto a floor without a way on.");
            if (Find(.8f, _ => true) is not null) throw new InvalidOperationException("A descent was deeper than allowed.");
            if (NativeCapsuleNavigation.FindDescent(body, target, .4f, 2.5f, point => point.Y > .5f, _ => true) is not null)
                throw new InvalidOperationException("A descent led into a place that is not loaded.");
            if (body.GlobalTransform != pose) throw new InvalidOperationException("Looking for a way down moved the body.");
            await WalkCorridorBody(body, [landing], .05f);
            await SettleCorridorBody(body);
            if (!body.IsOnFloor() || body.GlobalPosition.DistanceTo(landing) > .12f)
                throw new InvalidOperationException($"The body did not come to rest where the way down ends: {landing} against {body.GlobalPosition}.");
            if (Find(2.5f, _ => true) is not null) throw new InvalidOperationException("Somebody already on the floor looked for a way down.");
        }
        finally { scene.Free(); }
    }
}
