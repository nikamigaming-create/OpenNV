using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Presentation.Speech;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicStudioAudit
{
    private async Task CheckConversation(ClassicPlayerController live, string output, RuntimeVoiceStudio? studio, Func<Task> settle, Action<Key> key)
    {
        var player = live.Player;
        var world = live.GetParent<ClassicWorldPreview>();
        var source = player.Actors.Save().Entries.Where(e => e.Map == player.MapPath && e.Failure is null && !e.Retired).ToArray();
        var actorSelected = int.TryParse(OS.GetEnvironment("OPENNV_TALK_ACTOR"), out int actorNumber);
        var options = player.Level.Objects.TopLevelObjects.Where(actor => actor.Elevation == player.Elevation &&
            (!actorSelected || actor.Serial == actorNumber) && source.Any(entry => entry.Serial == actor.Serial) && player.Combat.IsLivingTarget(actor.Serial))
            .Select(actor => (Actor: actor, Tile: player.ActorMotion.CurrentTile(actor))).OrderBy(a => ClassicHexGrid.Distance(player.Tile, a.Tile)).ToArray();
        GD.Print($"OPENNV_TALK_CANDIDATES start={player.Tile} actors=" + string.Join(",", options.Take(12).Select(a => $"{a.Actor.Serial}@{a.Tile}")) +
            $" failures={string.Join(", ", player.Actors.Failures.Take(2))}");
        void Press(Vector2 point)
        {
            GetViewport().PushInput(new InputEventMouseMotion { Position = point, GlobalPosition = point }, true);
            foreach (var pressed in new[] { true, false })
                GetViewport().PushInput(new InputEventMouseButton
                { Position = point, GlobalPosition = point, ButtonIndex = MouseButton.Left, Pressed = pressed }, true);
        }
        void Capture(string name)
        {
            if (output == "-") return;
            using var image = GetViewport().GetTexture().GetImage();
            if (image.SavePng(Path.Combine(output, "conversation-" + name + ".png")) != Error.Ok)
                throw new IOException("Cannot save the requested private conversation check.");
        }
        // Plan only on real surfaces. An operable door supplies a candidate,
        // never permission to walk through a closed or locked passage.
        var navigation = new ClassicMapNavigation(player.Level.Map, player.Level.Objects, player.Elevation, row =>
            ClassicDoorWorld.IsDoor(row) && player.Doors.Definition(row.Serial).CanUse ? false : null);
        var routes = options.SelectMany(row => ClassicHexGrid.Neighbors(row.Tile).Where(navigation.Walkable.Contains)
            .Select(tile => (row.Actor, row.Tile, Approach: tile, Path: ClassicHexGrid.Path(player.Tile, tile, navigation.Walkable))))
            .Where(entry => entry.Approach == player.Tile || entry.Path.Length != 0).OrderBy(entry => entry.Path.Length).ToArray();
        if (routes.Length == 0) throw new InvalidOperationException($"No reachable live actor. landing={player.Tile} " +
            $"navigation={navigation.Walkable.Count} walkable={player.Walkable.Count} candidates={options.Length}");
        var chosen = routes[0];
        var speaker = chosen.Actor;
        if (world.Camera.FirstPerson)
        {
            key(Key.V);
            await settle();
        }
        var deadline = Time.GetTicksMsec() + 92000;
        while (studio is { ReadyForLines: false, Failure: null } && Time.GetTicksMsec() < deadline) await settle();
        if (studio is { ReadyForLines: false }) throw new InvalidOperationException("Voice renderer unavailable: " + studio.Failure);
        using var excerpt = PlayExcerpt.Begin(this);
        foreach (int tile in chosen.Path)
        {
            if (player.Walkable.Contains(tile)) continue;
            var door = player.Doors.Serials.Single(s => player.Doors.Definition(s).Object.Tile == tile);
            var anchor = Fo1HexMath.Center(tile);
            var picked = false;
            foreach (var yaw in new[] { .27f, 3.41f, 1.1f, -1.71f })
            {
                world.Camera.Focus = anchor + Vector3.Up;
                world.Camera.Distance = 7;
                world.Camera.InspectOrbit(yaw, .78f);
                await settle();
                foreach (var height in new[] { 1.1f, 1.8f, .6f, 2.2f })
                {
                    var point = world.Camera.UnprojectPosition(anchor + Vector3.Up * height);
                    if (ClassicWorldPicking.Item(world, player, point)?.Serial != door) continue;
                    Press(point);
                    picked = true;
                    break;
                }
                if (picked) break;
            }
            if (!picked) throw new InvalidOperationException($"Unreachable door surface {door} at {tile}.");
            var timeout = Time.GetTicksMsec() + 20000;
            do { await settle(); } while ((player.Moving || player.Doors.Pose(door) is not { Open: true, Direction: 0 })
                && Time.GetTicksMsec() < timeout);
            if (!player.Walkable.Contains(tile)) throw new InvalidOperationException($"No passage {door}/{tile} after use. {player.Status}");
            GD.Print($"OPENNV_TALK_APPROACH door={door} tile={tile} steps={player.CompletedSteps}");
        }
        var feet = world.Relief.Foot(Fo1HexMath.Center(chosen.Tile));
        world.Camera.Focus = feet + Vector3.Up * .85f;
        world.Camera.Distance = 6.5f;
        world.Camera.InspectOrbit(.3f, .62f);
        await settle();
        Vector2 Aim()
        {
            foreach (var height in new[] { 1.4f, 1, 1.62f, .6f, 1.2f, .4f })
            {
                var at = world.Camera.UnprojectPosition(feet + height * Vector3.Up);
                if (GetViewport().GetVisibleRect().HasPoint(at) && ClassicWorldPicking.Actor(world, player, at)?.Serial == speaker.Serial) return at;
            }
            throw new InvalidOperationException($"No unobstructed body pick on {speaker.Serial}.");
        }
        SkinInputs(world, speaker.Serial);
        await MeasureView("hex", world);
        Capture("target");
        if (excerpt is not null)
        {
            key(Key.G);
            var look = Time.GetTicksMsec() + 1400;
            while (Time.GetTicksMsec() < look) await settle();
            key(Key.G);
        }
        var near = ClassicHexGrid.Neighbors(chosen.Tile).Where(player.Walkable.Contains)
            .Select(tile => (Tile: tile, Path: ClassicHexGrid.Path(player.Tile, tile, player.Walkable)))
            .Where(a => a.Tile == player.Tile || a.Path.Length > 0).OrderBy(a => a.Path.Length).First();
        if (near.Tile != player.Tile)
        {
            var point = world.Camera.UnprojectPosition(world.Relief.Foot(Fo1HexMath.Center(near.Tile)));
            Press(point);
            world.Camera.FocusHex(live.PlayerPosition);
            if (excerpt is not null) key(Key.G);
            var until = Time.GetTicksMsec() + 45000;
            do { await settle(); } while (player.Moving && Time.GetTicksMsec() < until);
            if (excerpt is not null) key(Key.G);
            if (player.Tile != near.Tile || player.Moving)
                throw new InvalidDataException($"Ordinary approach failed at {player.Tile} expected={near.Tile} {player.Status}");
        }
        // Seen from above, the speaker shows on the set of the originals. At eye level they stand before the player.
        if (OS.GetEnvironment("OPENNV_TALK_VIEW") == "hex")
        {
            world.Camera.Focus = feet + Vector3.Up * .85f;
            await settle();
        }
        else
        {
            if (!world.Camera.FirstPerson) key(Key.V);
            await settle();
            var direction = (feet + Vector3.Up * 1.45f - world.Camera.GlobalPosition).Normalized();
            var delta = Mathf.AngleDifference(world.Camera.Rotation.Y, Mathf.Atan2(-direction.X, -direction.Z));
            GetViewport().PushInput(new InputEventMouseMotion
            {
                ButtonMask = MouseButtonMask.Right,
                Relative = new Vector2(-delta / .005f, (world.Camera.Pitch - Mathf.Asin(direction.Y)) / .004f),
            }, true);
            await settle();
            await MeasureView("eye", world);
            Capture("aim");
            if (excerpt is not null)
            {
                var look = Time.GetTicksMsec() + 900;
                while (Time.GetTicksMsec() < look) await settle();
            }
        }
        Press(Aim());
        await settle();
        await MeasureView("turn", world);
        Capture("turn");
        if (Measure && world.Contours is { Visible: true } outline && output != "-")
        {
            outline.Visible = false;
            try
            {
                await settle();
                Capture("unlined");
            }
            finally { outline.Visible = true; }
        }
        var turns = 0;
        var heard = 0;
        async Task Listen()
        {
            var end = Time.GetTicksMsec() + 60000;
            var voice = live.GetChildren().OfType<SpatialSpeech>().FirstOrDefault(v => !v.Ended);
            if (voice is null) return;
            bool sampled = false;
            while (!voice.Ended && Time.GetTicksMsec() < end)
            {
                await settle();
                if (!sampled && heard == 0 && voice.ArticulatedFrames > 10)
                {
                    sampled = true;
                    Capture("speaking");
                }
            }
            if (!voice.Ended || voice.Failure is not null || !voice.Started || voice.Underruns > 0)
                throw new InvalidDataException($"Utterance failed at {turns}. skips={voice.Underruns} {voice.Failure}");
            GD.Print($"OPENNV_TALK_MIX heard={heard} animated={voice.ArticulatedFrames} samples={voice.SamplesFed} skips={voice.Underruns}");
            heard++;
        }
        if (player.Doors.Conversation is null) await Listen();
        while (player.Doors.Conversation is { } turn && turns < 10)
        {
            if (!GetTree().Paused || turn.Serial != speaker.Serial) throw new InvalidDataException("Lost dialogue focus.");
            var visible = GetTree().Root.FindChild("ClassicConversation", true, false) as ClassicConversationScreen;
            if (visible is null || visible.AnswerCount != Math.Max(1, turn.Options.Length))
                throw new InvalidDataException("The response list differs from the actor's source options.");
            await Listen();
            key(turns == 0 ? Key.Key1 : Key.Key1 + (visible.AnswerCount - 1));
            await settle();
            if (ReferenceEquals(turn, player.Doors.Conversation)) await Listen();
            if (ReferenceEquals(turn, player.Doors.Conversation)) throw new InvalidDataException("Choice did not advance.");
            turns++;
        }
        if (turns == 0 && heard > 0 && !GetTree().Paused)
        {
            GD.Print($"OPENNV_TALK_REMARK campaign={player.Choice.Campaign} serial={speaker.Serial} voices={heard} steps={player.CompletedSteps}");
            return;
        }
        if (turns == 0 || GetTree().Paused || studio is not null && heard < turns)
            throw new InvalidDataException($"Conversation did not complete. turns={turns} voices={heard} paused={GetTree().Paused}");
        key(Key.F5);
        await settle();
        if (excerpt is not null)
        {
            var look = Time.GetTicksMsec() + 1600;
            while (Time.GetTicksMsec() < look) await settle();
        }
        GD.Print($"OPENNV_TALK_PASS campaign={player.Choice.Campaign} serial={speaker.Serial} turns={turns} voices={heard} mouse=true keys=true steps={player.CompletedSteps}");
    }
}
