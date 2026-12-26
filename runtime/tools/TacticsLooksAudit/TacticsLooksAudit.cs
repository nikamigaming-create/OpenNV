using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Tactics;
using OpenNV.Runtime.Campaigns.Tactics.Bodies;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Stands the bodies of people and things of an owned Fallout Tactics in a row, with the pictures the game painted of them behind, and photographs both.
/// Arguments: install folder, New Vegas data folder, folder for pictures, and then one group each as NAME|WHO,WHO,...|STEP STEP ...
/// WHO is the sprite of somebody in the missions, with #2 after it for the second of them and so on, or thing: and the sprite of a thing.
/// STEP is stand, crouch or prone, go@SECONDS or run@SECONDS, a deed such as Single@SHARE, or die:HOW@SHARE. The last one is still under way in the picture.
/// </summary>
public sealed partial class TacticsLooksAudit : Node3D
{
    private const float Apart = 1.9f, Behind = 3.2f;
    private const double Moment = 1 / 30.0;

    private readonly Vector3 _facing = new Vector3(.55f, 0, 1).Normalized();
    private readonly TacticsGearReader _gear = new();
    private readonly Camera3D _camera = new() { Fov = 28 };
    private TacticsInstall _install = null!;
    private TacticsBodyMaker _maker = null!;
    private TacticsPainter _painter = null!;
    private TacticsActor[] _actors = [];

    public override async void _Ready()
    {
        try
        {
            var arguments = OS.GetCmdlineUserArgs();
            using var install = _install = new TacticsInstall(arguments[0]);
            var content = new TacticsContent(install);
            using var maker = _maker = new TacticsBodyMaker(content, arguments[1]);
            _painter = new(install);
            _actors = [.. install.Files(".mis").AsParallel().AsOrdered().SelectMany(name => content.Mission(name).Actors)];
            Stage();
            foreach (var group in arguments[3..])
            {
                var parts = group.Split('|');
                await Photograph(parts[0], parts[1].Split(','), parts[2].Split(' ', StringSplitOptions.RemoveEmptyEntries), arguments[2]);
            }
            foreach (var what in maker.StillMissing) GD.Print($"TACTICS_LOOKS_MISSING {what}");
            GD.Print("TACTICS_LOOKS_PASS");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError($"TACTICS_LOOKS_FAILED {error}");
            GetTree().Quit(1);
        }
    }

    private void Stage()
    {
        AddChild(new WorldEnvironment { Environment = ClassicCountrySky.Air() });
        AddChild(ClassicCountrySky.Sun());
        AddChild(new MeshInstance3D { Mesh = new PlaneMesh { Size = new(60, 60) }, MaterialOverride = new StandardMaterial3D { AlbedoColor = new("8a8578") } });
        AddChild(_camera);
    }

    private async Task Photograph(string name, string[] everybody, string[] steps, string folder)
    {
        var stage = new Node3D();
        AddChild(stage);
        var bodies = new List<ITacticsBody>();
        for (var number = 0; number < everybody.Length; number++)
        {
            var place = Vector3.Right * (number - (everybody.Length - 1) / 2f) * Apart;
            foreach (var (body, back) in Pair(everybody[number]))
            {
                var stand = new Node3D { Position = place + Vector3.Forward * (back ? Behind : 0) };
                stage.AddChild(stand);
                stand.AddChild(body);
                if (body is ITacticsBody somebody) bodies.Add(somebody);
                else if (!back) body.Basis = Basis.LookingAt(_facing);
            }
        }
        var across = Math.Max(3.4f, everybody.Length * Apart);
        _camera.Position = new(0, across * .75f + 1, across * 1.25f + 1);
        _camera.LookAt(new(0, .9f, -Behind / 2));
        var last = ("stand", 0d);
        foreach (var step in steps) last = Do(bodies, step);
        // The painted ones are unpacked meanwhile.
        for (var picture = 0; picture < 90; picture++)
        {
            Show(bodies, last, 0);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        using var image = GetViewport().GetTexture().GetImage();
        if (image.SaveJpg(Path.Combine(folder, name + ".jpg"), .9f) != Error.Ok) throw new IOException("The picture could not be written.");
        stage.Free();
    }

    /// <summary>The body somebody has now, and the painted one.</summary>
    private IEnumerable<(Node3D Body, bool Back)> Pair(string who)
    {
        const string Thing = "thing:";
        if (who.StartsWith(Thing, StringComparison.Ordinal))
        {
            var sprite = "sprites/" + who[Thing.Length..];
            yield return (_maker.ForItem(sprite), false);
            yield return (Painted(sprite, default), true);
            yield break;
        }
        var parts = who.Split('#');
        var number = parts.Length > 1 ? int.Parse(parts[1], CultureInfo.InvariantCulture) - 1 : 0;
        var actor = _actors.Where(actor => TacticsLooks.Plain(actor.Placed.Sprite ?? "") == parts[0]).Skip(number).FirstOrDefault() ?? throw new ArgumentException($"Nobody in the missions is painted as {who}.");
        var held = _gear.Gear(actor.Hands.First);
        GD.Print($"TACTICS_LOOKS_WHO {who} {actor.Placed.Name} holds {held?.Kind.Sprite ?? "nothing"}");
        var body = _maker.For(actor);
        body.Hold(held);
        if (body.Missing is { } what) GD.Print($"TACTICS_LOOKS_WITHOUT {who} {what}");
        yield return (body.Node, false);
        var painted = Painted(actor.Placed.Sprite!, TacticsColours.Of(actor.Dyes));
        painted.Hold(held);
        yield return (painted, true);
    }

    private TacticsPaintedBody Painted(string sprite, TacticsColours colours)
    {
        const int Beginning = 1 << 17;
        var motions = TacticsMotions.Of(TacticsSprite.ReadBeginning(new(_install.ReadBeginning(sprite, Beginning), sprite)));
        return new(motions, _painter, new(sprite, colours), "", 0, _ => sprite);
    }

    private (string What, double Share) Do(List<ITacticsBody> bodies, string step)
    {
        const string Death = "die:";
        var parts = step.Split('@');
        var (what, share) = (parts[0], parts.Length > 1 ? double.Parse(parts[1], CultureInfo.InvariantCulture) : 0);
        foreach (var body in bodies)
        {
            var seconds = 0d;
            if (Enum.TryParse<TacticsStance>(what, true, out var stance)) body.Take(stance, atOnce: true);
            else if (Enum.TryParse<TacticsDeed>(what, true, out var deed)) seconds = body.Do(deed);
            else if (what is "go" or "run") seconds = 1;
            else if (what.StartsWith(Death, StringComparison.Ordinal)) seconds = body.Die(Enum.Parse<TacticsDeath>(what[Death.Length..], true));
            Show([body], (what, share), 0);
            // Whatever is softened at the beginning of a deed is over by its end.
            for (var gone = 0d; gone < seconds * share; gone += Moment) Show([body], (what, share), Moment);
        }
        return (what, share);
    }

    private void Show(List<ITacticsBody> bodies, (string What, double Share) now, double delta)
    {
        foreach (var body in bodies)
        {
            var speed = now.What == "run" ? TacticsBearing.RunMetresPerSecond : now.What == "go" ? TacticsBearing.Of(body.Stance).MetresPerSecond : 0;
            body.Publish(_facing, speed, delta);
        }
    }
}
