using Godot;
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
/// Arguments: install, campaign, New Vegas Data, private output directory, and the scripts of those to be seen, or none for everybody.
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
            Directory.CreateDirectory(args[3]);
            AddChild(new RuntimeNifApplicationClock());
            Studio();
            var seen = 0;
            var wrong = 0;
            foreach (var (who, placed) in Cast(catalog, [.. args[4..]]))
            {
                var name = $"{who.Person!.Script}{(who.Person.Map is { } map ? "-" + map : "")}";
                try
                {
                    var body = await Show(assets, art, who, placed, Path.Combine(args[3], name));
                    GD.Print($"OPENNV_CLASSIC_CAST person={name} body={body} who=\"{who.Person.Who}\"");
                    seen++;
                }
                catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException)
                {
                    GD.PushError($"OPENNV_CLASSIC_CAST_MISSING person={name} {error.Message}");
                    wrong++;
                }
            }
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

    private async Task<string> Show(ClassicOwnedWorldAssets assets, ClassicArtCache art, ClassicIdentity who, Fallout1NativeMapObject placed, string file)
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
            await Settle();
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
