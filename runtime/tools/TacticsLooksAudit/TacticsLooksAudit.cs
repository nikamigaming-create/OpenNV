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
        var models = new List<(Node3D Stand, int Pair, bool Back)>();
        for (var number = 0; number < everybody.Length; number++)
        {
            foreach (var (body, back) in Pair(everybody[number]))
            {
                var stand = new Node3D();
                models.Add((stand, number, back));
                stage.AddChild(stand);
                stand.AddChild(body);
                if (body is ITacticsBody somebody) bodies.Add(somebody);
                else if (!back) body.Basis = Basis.LookingAt(_facing);
            }
        }
        _camera.Position = new(0, 5, 9);
        _camera.LookAt(Vector3.Zero);
        var last = ("stand", 0d);
        foreach (var step in steps) last = Do(bodies, step);
        // The painted ones are unpacked meanwhile.
        for (var picture = 0; picture < 90; picture++)
        {
            Show(bodies, last, 0);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        Frame(models, everybody);
        for (var picture = 0; picture < 3; picture++)
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        using var image = GetViewport().GetTexture().GetImage();
        if (image.SaveJpg(Path.Combine(folder, name + ".jpg"), .9f) != Error.Ok) throw new IOException("The picture could not be written.");
        stage.Free();
    }

    // Fit both the posed skins and the source pictures. A six-legged machine needs more room than a rifleman.
    private void Frame(List<(Node3D Stand, int Pair, bool Back)> models, string[] names)
    {
        var extent = models.Select(item => item.Back ? ClassicSceneryPlacement.Extent(item.Stand) : Posed(item.Stand)).ToArray();
        var width = new float[names.Length];
        for (var index = 0; index < models.Count; index++)
        {
            var (_, pair, back) = models[index];
            if (extent[index] is not { } bounds)
            {
                if (!back) throw new InvalidDataException($"No model for {names[pair]}.");
                GD.Print($"TACTICS_LOOKS_UNPAINTED {names[pair]}");
                continue;
            }
            width[pair] = Math.Max(width[pair], bounds.Size.X);
            if (!back) GD.Print($"TACTICS_LOOKS_BOUNDS {names[pair]} feet={bounds.Position.Y:f3} top={bounds.End.Y:f3} size={bounds.Size}");
        }
        var gap = Math.Max(.22f, width.Max() * .08f);
        var view = _camera.Basis.Transposed();
        var highest = 0f;
        var corners = new List<Vector3>();
        for (var row = 0; row < 2; row++)
        {
            var back = row == 1;
            var behind = back ? (highest + gap) / -view.Z.Y : 0;
            for (var index = 0; index < models.Count; index++)
            {
                var (stand, pair, painted) = models[index];
                if (painted != back || extent[index] is not { } bounds) continue;
                var x = width.Take(pair).Sum() + gap * pair + width[pair] * .5f;
                stand.Position = new(x - bounds.GetCenter().X, 0, -behind - bounds.End.Z);
                for (var corner = 0; corner < 8; corner++)
                {
                    var projected = view * (bounds.GetEndpoint(corner) + stand.Position);
                    if (!back) highest = Math.Max(highest, projected.Y);
                    corners.Add(projected);
                }
            }
        }
        var middle = corners.Aggregate(new Aabb(corners[0], Vector3.Zero), (box, point) => box.Expand(point)).GetCenter();
        var angle = MathF.Tan(Mathf.DegToRad(_camera.Fov * .5f));
        var aspect = GetViewport().GetVisibleRect().Size.Aspect();
        var distance = corners.Select(point => point - middle)
            .Max(d => d.Z + 1.08f * Math.Max(Math.Abs(d.X) / aspect, Math.Abs(d.Y)) / angle);
        var eye = _camera.Basis * (middle + Vector3.Back * distance);
        var centre = _camera.Basis * middle;
        foreach (var (stand, _, _) in models) stand.Position -= new Vector3(centre.X, 0, centre.Z);
        _camera.Position = eye - new Vector3(centre.X, 0, centre.Z);
    }

    // A rest-pose AABB reports a standing person's height even while they are crawling.
    // Measure the posed skin including attached armour, in metres relative to the feet.
    private static Aabb? Posed(Node3D stand)
    {
        Aabb? extent = null;
        var relative = stand.GlobalTransform.AffineInverse();
        foreach (var mesh in stand.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            if (!mesh.IsVisibleInTree() || mesh.Mesh is null) continue;
            using var posed = mesh.Skin is null ? null : mesh.BakeMeshFromCurrentSkeletonPose();
            var box = relative * mesh.GlobalTransform * (posed?.GetAabb() ?? mesh.Mesh.GetAabb());
            extent = extent?.Merge(box) ?? box;
        }
        return extent ?? ClassicSceneryPlacement.Extent(stand);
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
        return new(motions, _painter, new(sprite, colours), null, 0, _ => sprite);
    }

    private (string What, double Share) Do(List<ITacticsBody> bodies, string step)
    {
        const string Death = "die:";
        var parts = step.Split('@');
        var (what, share) = (parts[0], parts.Length > 1 ? double.Parse(parts[1], CultureInfo.InvariantCulture) : 0);
        foreach (var body in bodies)
        {
            var seconds = 0d;
            if (body is TacticsHumanBody human) human.Resting = what == "sleep";
            if (what == "sleep")
            {
                body.Hold(null);
                body.Take(TacticsStance.Prone, atOnce: true);
            }
            else if (Enum.TryParse<TacticsStance>(what, true, out var stance)) body.Take(stance, atOnce: true);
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
