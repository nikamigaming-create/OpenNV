using Godot;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Cells;

public partial class NativeLocomotionAudit
{
    private static void CheckConversationFit()
    {
        var basis = new Basis(Vector3.Right, -.69f);
        var feet = Vector3.Zero;
        foreach (var aspect in new[] { .8f, 1.33f, 1.78f })
            foreach (var head in new[] { new Vector3(1, .5f, 0), new Vector3(2, 1.6f, 0), new Vector3(-1, 3.4f, .7f) })
            {
                var fit = RuntimeNativePlayer.FitHexConversation(basis, head * .5f, feet, 1.8f, head, 4.7f, 46, aspect, .137f);
                foreach (var subject in new[] { head, head + Vector3.Up * .38f, feet, Vector3.Up * 1.85f })
                {
                    var point = basis.Inverse() * (subject - fit.Pivot);
                    var half = (fit.Distance - point.Z) * Mathf.Tan(Mathf.DegToRad(23));
                    var screen = .5f - point.Y / (2 * half);
                    if (half <= 0 || screen is < .05f or > .58f || Math.Abs(point.X) >= half * aspect)
                        throw new InvalidOperationException("A speaker or the player was obscured by the edge or reply panel.");
                }
            }
    }

    private async Task CheckHexLoot(RuntimeNativePlayer player, Func<int, Task> tick, Action<Vector3, MouseButton> click)
    {
        CheckConversationFit();
        var holder = new Node3D();
        AddChild(holder);
        var picker = new HexStackFan(true);
        holder.AddChild(picker);
        var start = player.GlobalPosition;
        var origin = start + Vector3.Right * 1.24f;
        StaticBody3D Box(Vector3 center, Vector3 size)
        {
            var body = new StaticBody3D { Position = center, CollisionLayer = player.CollisionMask };
            body.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size } });
            holder.AddChild(body);
            return body;
        }
        var low = Box(origin + Vector3.Up * .41f, new(.51f, .36f, .44f));
        var high = Box(origin + Vector3.Up * .79f, new(.51f, .36f, .44f));
        var items = new List<StaticBody3D> { low, high };
        var used = new List<Node>();
        player.StackPicker = picker;
        player.HexAction = shape => shape is StaticBody3D body && items.Contains(body)
            ? new(body, new("Search", "Supply crate", null), false, Stackable: true) : null;
        player.ActivateReference = shape =>
        {
            used.Add(shape);
            return true;
        };
        void KeyPress(Key code)
        {
            foreach (var down in new[] { true, false })
            {
                using var ev = new InputEventKey { PhysicalKeycode = code, Pressed = down };
                GetViewport().PushInput(ev, true);
            }
        }
        async Task Open(int count)
        {
            click(high.GlobalPosition, MouseButton.Left);
            await tick(15);
            if (!picker.Visible || picker.Choices != count || player.GlobalPosition.DistanceTo(start) > .015f ||
                player.HexBoard!.Remaining != 0)
                throw new InvalidOperationException($"Loot click lost a reference or moved the player. count={picker.Choices} expected={count} position={player.GlobalPosition} status={player.HexBoard!.Status}.");
        }
        try
        {
            await tick(5);
            await Open(2);
            KeyPress(Key.Escape);
            await tick(3);
            if (picker.Visible || used.Count != 0) throw new InvalidOperationException("Dismissal activated a container.");
            await Open(2);
            KeyPress(Key.Key2);
            await tick(8);
            if (picker.Visible || used.Count != 1 || used[0] != low)
                throw new InvalidOperationException("The lower crate did not receive its own activation.");
            await Open(2);
            KeyPress(Key.Key1);
            await tick(8);
            if (used.Count != 2 || used[1] != high)
                throw new InvalidOperationException("The top crate did not receive its own activation.");
            await Open(2);
            low.Hide();
            await tick(4);
            if (picker.Visible || used.Count != 2)
                throw new InvalidOperationException("A stale loot stack stayed active.");
            low.Show();
            // Check an actual intervening wall even if a stale list of
            // candidates still contains the object beyond it.
            var barrier = Box(start + Vector3.Right * .73f + Vector3.Up, new(.09f, 2, 2));
            await tick(5);
            var from = player.ActivationOrigin;
            if (player.TraceStackTarget(player.HexAction(high)!, from, high.GlobalPosition - from, [high, low]) is not null)
                throw new InvalidOperationException("Stack exclusions bypassed a solid wall.");
            barrier.QueueFree();
            await tick(4);
            for (var i = 0; i < 4; ++i) items.Add(Box(low.GlobalPosition, new(.42f, .36f, .39f)));
            await tick(5);
            await Open(6);
            KeyPress(Key.Pagedown);
            if (picker.ChoicePoint(5) is null || picker.ChoicePoint(0) is not null)
                throw new InvalidOperationException("Paged stack failed to expose the sixth reference.");
            KeyPress(Key.Key1);
            await tick(8);
            if (used.Count != 3 || used[2] == high || used[2] == low || player.GlobalPosition.DistanceTo(start) > .015f)
                throw new InvalidOperationException("Overlapping objects lost reference identity.");
            GD.Print("OPENNV_HEX_STACK_PASS upper=true lower=true dismiss=true stale=true wall=true overlap=true paging=true");
        }
        finally
        {
            player.ActivateReference = null;
            player.HexAction = null;
            player.StackPicker = null;
            RemoveChild(holder);
            holder.Free();
        }
    }
}
