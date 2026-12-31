using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Photographs the people a campaign knows by name, each made the way the game makes them for the map they stand on: once from
/// head to foot, and once close by while they speak. Whoever has no body of their own, or cannot speak, is listed.
/// With OPENNV_CAST_TALK set they are shown on the set of the originals instead, as in a conversation seen from above.
/// Arguments: install, campaign, New Vegas Data, private output directory or --verify, and the scripts of those to be seen, or none for everybody.
/// </summary>
public sealed partial class ClassicCastAudit : Node3D
{
    private const int FramesToSettle = 4, FramesToAttend = 20;
    private const float FullFov = 32, FaceFov = 24;
    private Camera3D _camera = null!;

    public override async void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length < 4) throw new ArgumentException("Provide install, campaign, New Vegas Data, private output directory and scripts.");
            using IFalloutClassicOwnedSource source = args[1] == "fallout-2" ? Fo2NativeOwnedSource.LoadInstall(args[0]) : Fallout1OwnedContentSource.LoadInstall(args[0]);
            using var catalog = new ClassicMapCatalog(source, args[1]);
            using var assets = new ClassicOwnedWorldAssets(args[2]);
            var art = new ClassicArtCache(path => catalog.Read(path, out _));
            var verify = args[3] == "--verify";
            if (!verify && OS.GetEnvironment("OPENNV_CAST_REEL") is { Length: > 0 } reel)
                _reel = new CastReel(source, reel);
            if (!verify) Directory.CreateDirectory(args[3]);
            AddChild(new RuntimeNifApplicationClock());
            Studio();
            var seen = 0;
            var wrong = 0;
            var requested = new HashSet<string>(args[4..], StringComparer.Ordinal);
            var absent = new HashSet<string>(requested, StringComparer.Ordinal);
            foreach (var (who, placed) in Cast(catalog, requested))
            {
                absent.Remove(who.Person!.Script);
                var name = $"{who.Person!.Script}{(who.Person.Map is { } map ? "-" + map : "")}";
                try
                {
                    var body = await Show(assets, art, who, placed, verify ? null : Path.Combine(args[3], name));
                    GD.Print($"OPENNV_CLASSIC_CAST person={name} body={body} who=\"{who.Person.Who}\"");
                    seen++;
                }
                catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
                {
                    GD.PushError($"OPENNV_CLASSIC_CAST_MISSING person={name} {error.Message}");
                    wrong++;
                }
            }
            foreach (var script in absent)
            {
                GD.PushError($"OPENNV_CLASSIC_CAST_MISSING person={script} unplaced");
                wrong++;
            }
            if (seen == 0) throw new InvalidDataException("No cast members were built.");
            GD.Print($"OPENNV_CLASSIC_CAST_DONE campaign={args[1]} seen={seen} missing={wrong}");
            GetTree().Quit(wrong == 0 ? 0 : 1);
        }
        catch (Exception error)
        {
            GD.PushError($"OPENNV_CLASSIC_CAST_FAIL {error}");
            GetTree().Quit(1);
        }
    }

    // Everybody once, where they are first met.
    private static IEnumerable<(ClassicIdentity Who, Fallout1NativeMapObject Placed)> Cast(ClassicMapCatalog catalog, HashSet<string> wanted) =>
        catalog.Maps.Select(catalog.Load)
            .SelectMany(level => level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1).Select(row => (Who: catalog.People.Who(level, row), Placed: row)))
            .Where(row => row.Who.Person is { } person && (wanted.Count == 0 || wanted.Contains(person.Script)))
            .DistinctBy(row => row.Who.Person);

    private async Task<string> Show(ClassicOwnedWorldAssets assets, ClassicArtCache art, ClassicIdentity who, Fallout1NativeMapObject placed, string? file)
    {
        var (path, _) = art.Critter(placed.Fid, placed.Frame);
        Node3D body = assets.Creature(path, art, placed, ClassicWorldPreview.ReadPolicy(), who) as Node3D ?? assets.Humanoid(path, placed: placed, who: who)
            ?? throw new NotSupportedException("Nobody made their body.");
        AddChild(body);
        try
        {
            if (body is ClassicPlayerBody { Station.Length: > 0 } seated) assets.Seat(seated);
            body.Position = Vector3.Zero;
            if (body is ClassicPlayerBody person) person.Publish(false, 0, Vector3.Back);
            else if (body is ClassicCreatureBody creature) creature.Face(Vector3.Back);
            var speaker = (IClassicSpeaker)body;
            // Where the head is becomes known with the first look at somebody.
            speaker.AttendTo(new(0, 1.6f, 3), .1);
            if (file is null)
            {
                Verify(body, speaker, who.Person!);
                return speaker.SpeaksWith;
            }
            await Settle();
            if (_reel is not null)
            {
                await Record(_reel, art, speaker, who.Person!.Script, file);
                return speaker.SpeaksWith;
            }
            if (OS.GetEnvironment("OPENNV_CAST_PORTRAIT").Length > 0)
            {
                await Portrait(body, speaker, file);
                return speaker.SpeaksWith;
            }
            if (OS.GetEnvironment("OPENNV_CAST_TALK").Length > 0)
            {
                await Talk(speaker, art, who.Person!.Who);
                await Keep(file + "-talk");
                RemoveChild(_talk);
                _talk!.Free();
                return speaker.SpeaksWith;
            }
            Vector3 Face() => ClassicTalkingHead.Face(speaker);
            // A beast is wider than a person of its height.
            var tall = body is ClassicCreatureBody beast ? beast.PresentationHeight * 1.25f : Math.Max(1.2f, Face().Y + .2f);
            Aim(new Vector3(.28f, .55f, 1).Normalized() * (tall * 2.1f) + Vector3.Up * tall * .1f, Vector3.Up * tall * .5f, FullFov);
            await Keep(file + "-full");
            for (var frame = 0; frame < FramesToAttend; frame++)
            {
                Aim(Face() + new Vector3(.24f, .03f, 1.05f) * Math.Max(1, tall / 1.8f), Face(), FaceFov);
                speaker.AttendTo(_camera.Position, .1);
                speaker.Say(1, 4);
                speaker.Shape(new() { Open = .7f, Smile = .2f });
                await Settle();
            }
            await Keep(file + "-face");
            return speaker.SpeaksWith;
        }
        finally { body.Free(); }
    }

    private ClassicConversationScreen? _talk;

    // Exercise the same meshes and speaker used by conversations without recording any frames.
    private static void Verify(Node3D body, IClassicSpeaker speaker, ClassicPerson person)
    {
        var meshes = body.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()
            .Where(mesh => mesh.IsVisibleInTree() && mesh.Mesh is not null && mesh.Mesh.GetSurfaceCount() > 0).ToArray();
        if (meshes.Length == 0 || !speaker.FacePosition.IsFinite()) throw new InvalidDataException("No visible body or finite face position.");
        var skinned = meshes.Where(mesh => mesh.Skin is not null && mesh.GetNodeOrNull<Skeleton3D>(mesh.Skeleton) is not null).ToArray();
        var painted = 0;
        foreach (var mesh in skinned)
        {
            for (var i = 0; i < mesh.Mesh.GetSurfaceCount(); i++)
            {
                if (mesh.Mesh.SurfaceGetMaterial(i) is not StandardMaterial3D { VertexColorUseAsAlbedo: true, AlbedoTexture: not null }) continue;
                if (mesh.GetActiveMaterial(i) is StandardMaterial3D { VertexColorUseAsAlbedo: false })
                    throw new InvalidDataException($"Skin paint is disabled on {mesh.Name} surface {i}.");
                painted++;
            }
        }
        if (painted > 0) GD.Print($"OPENNV_CAST_PAINT person={person.Key} surfaces={painted}");
        if (skinned.Length == 0) throw new InvalidDataException("No visible mesh bound to a skeleton.");
        var rigs = skinned.Select(mesh => mesh.GetNode<Skeleton3D>(mesh.Skeleton)).Distinct().ToArray();
        var moving = Motion(body, rigs);
        var moods = 0;
        foreach (var (mood, name) in new[] { (ClassicMood.Good, "Happy"), (ClassicMood.Bad, "Anger") })
        {
            var targets = skinned.Select(mesh => (Mesh: mesh, Index: mesh.FindBlendShapeByName(name)))
                .Where(row => row.Index >= 0).ToArray();
            if (targets.Length == 0) continue;
            speaker.Feel(mood);
            for (var frame = 0; frame < 10; frame++) speaker.AttendTo(new(.1f, 1.62f, 3), .1);
            if (!targets.Any(row => row.Mesh.GetBlendShapeValue(row.Index) > .1f))
                throw new InvalidDataException($"A visible expression was not driven: {name}.");
            moods++;
        }
        speaker.Feel(ClassicMood.Neutral);
        for (var frame = 0; frame < 10; frame++) speaker.AttendTo(new(0, 1.62f, 3), .1);
        speaker.Say(.2, 2);
        var poses = 0;
        if (speaker.SpeaksWith == "face")
        {
            for (var i = 1; i <= 8; i++)
            {
                var pose = ClassicMouth.Picture(i);
                speaker.Shape(pose);
                var name = pose.Shapes.Single(row => row.Weight == 1).Shape;
                var targets = skinned.Select(mesh => (Mesh: mesh, Index: mesh.FindBlendShapeByName(name)))
                    .Where(row => row.Index >= 0).ToArray();
                if (!targets.Any(row => row.Mesh.GetBlendShapeValue(row.Index) > .01f))
                    throw new InvalidDataException($"Speech did not drive {name} on a visible skin.");
                if (i == 1 && speaker.Framing.FaceHeight.HasValue)
                {
                    // A weighted face can animate normally even when an incorrect root bind puts it underground.
                    var bounds = targets.Select(row => ClassicSceneryPlacement.MeshBounds(row.Mesh, row.Mesh.GlobalTransform))
                        .Aggregate((one, two) => one.Merge(two));
                    var face = ClassicTalkingHead.Face(speaker);
                    GD.Print($"OPENNV_CAST_PLACEMENT person={person.Key} face={face} speakingSkin={bounds}");
                    if (!bounds.Grow(.12f).HasPoint(face))
                        throw new InvalidDataException($"Conversation focus {face} is outside the posed speaking skin {bounds}.");
                }
                speaker.Shape(default);
                if (targets.Any(row => row.Mesh.GetBlendShapeValue(row.Index) > .01f))
                    throw new InvalidDataException($"Speech left {name} active at rest.");
                poses++;
            }
        }
        speaker.Say(null, 0);
        speaker.TurnAway();
        GD.Print($"OPENNV_CAST_RIG person={person.Key} meshes={meshes.Length} skins={skinned.Length} poses={poses} moods={moods} motion={moving} head={person.Head ?? person.Sculpted ?? person.Body?.Model ?? "donor"}");
    }

    private static string Motion(Node3D body, Skeleton3D[] rigs)
    {
        var walk = body is ClassicPlayerBody { Station.Length: 0, Rooted: false } or ClassicCreatureBody { Rooted: false };
        var rootedCreature = body is ClassicCreatureBody { Rooted: true };
        Transform3D[] Sample(double phase, int state)
        {
            if (body is ClassicPlayerBody actor) actor.Publish(walk, phase, Vector3.Back, .27);
            else if (body is ClassicCreatureBody creature && !creature.PublishPhase(state, phase))
                throw new InvalidDataException("No movement sequence.");
            var pose = rigs.SelectMany(rig => Enumerable.Range(0, rig.GetBoneCount()).Select(rig.GetBonePose)).ToArray();
            if (pose.Length == 0 || pose.Any(bone => !bone.IsFinite())) throw new InvalidDataException("Empty or non-finite bone pose.");
            return pose;
        }
        int Changes(int state) => Sample(.17, state).Zip(Sample(.61, state)).Count(pair => !pair.First.IsEqualApprox(pair.Second));
        var changed = Changes(walk ? 1 : 0);
        var attack = rootedCreature ? Changes(16) : 0;
        if (body is ClassicPlayerBody human) human.Publish(false, 0, Vector3.Back, .33);
        else if (body is ClassicCreatureBody creature) creature.PublishPhase(null, 0);
        if (walk && changed == 0) throw new InvalidDataException("No skeleton movement between walk phases.");
        if (rootedCreature)
        {
            if (changed == 0 || attack == 0) throw new InvalidDataException($"Rooted creature has no movement on idle ({changed}) or attack ({attack}).");
            return $"idle/{changed},attack/{attack}";
        }
        return $"{(walk ? "walk" : "idle")}/{changed}";
    }

    private async Task Portrait(Node3D body, IClassicSpeaker speaker, string file)
    {
        var lids = body.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()
            .Where(mesh => mesh.IsVisibleInTree() && mesh.Mesh is not null)
            .SelectMany(mesh => new[] { "BlinkLeft", "BlinkRight" }.Select(name => (Mesh: mesh, Index: mesh.FindBlendShapeByName(name))))
            .Where(row => row.Index >= 0).ToArray();
        var view = ClassicTalkingHead.Of(speaker, speaker.FacePosition + speaker.Facing, _camera)
            ?? throw new InvalidOperationException("The speaker is not visible.");
        view.Size = new Vector2I(776, 400);
        AddChild(view);
        try
        {
            foreach (var (mood, label) in new[] { (ClassicMood.Neutral, "neutral"), (ClassicMood.Good, "friendly"), (ClassicMood.Bad, "hostile") })
            {
                speaker.Feel(mood);
                speaker.Shape(default);
                for (var i = 0; i < FramesToAttend; i++)
                {
                    speaker.AttendTo(view.Eye, .1);
                    await Settle();
                }
                // Let a blink finish before comparing a still to an open-eyed reference.
                // An eyelid stuck shut remains visible after half a second.
                for (var wait = 0; wait < 10 && lids.Any(lid => lid.Mesh.GetBlendShapeValue(lid.Index) > .05f); wait++)
                {
                    speaker.AttendTo(view.Eye, .05);
                    await Settle();
                }
                using var picture = view.GetTexture().GetImage();
                if (picture.SavePng($"{file}-{label}.png") != Error.Ok) throw new IOException("Portrait write failed.");
            }
        }
        finally { view.Free(); }
    }

    private async Task Talk(IClassicSpeaker speaker, ClassicArtCache art, string words)
    {
        _camera.LookAtFromPosition(new Vector3(6, 9, 8), Vector3.Up);
        _talk = new ClassicConversationScreen();
        AddChild(_talk);
        _talk.Configure(art);
        var portrait = ClassicTalkingHead.Of(speaker, new Vector3(1, 1.6f, 3), _camera) ?? throw new InvalidOperationException("There is nobody to be seen.");
        _talk.Show(portrait, art.Frame("art/intrface/alltlk.frm").Texture);
        _talk.Display("", words, ["Go on.", "Goodbye."], "", _ => { }, null);
        // The portrait's camera goes after the head at a hand's pace.
        for (var frame = 0; frame < FramesToAttend * 4; frame++)
        {
            speaker.AttendTo(portrait.Eye, .1);
            speaker.Say(1, 4);
            speaker.Shape(new() { Open = .35f });
            await Settle();
        }
    }

    private void Aim(Vector3 from, Vector3 to, float fov)
    {
        _camera.Fov = fov;
        _camera.LookAtFromPosition(from, to);
    }

    private async Task Settle() => await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);

    private async Task Keep(string file)
    {
        for (var frame = 0; frame < FramesToSettle; frame++) await Settle();
        using var picture = GetViewport().GetTexture().GetImage();
        if (picture.SaveJpg(file + ".jpg", .88f) != Error.Ok) throw new IOException("The picture could not be kept.");
    }

    // The daylight of the land the two games are played in.
    private void Studio()
    {
        AddChild(new WorldEnvironment { Environment = ClassicCountrySky.Air() });
        AddChild(ClassicCountrySky.Sun());
        AddChild(_camera = new Camera3D { Near = .03f, Far = 60 });
        _camera.MakeCurrent();
    }
}
