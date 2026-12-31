using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicLandAudit
{
    /// <summary>"beasts" or "beasts:maddog,mascrp" photographs everything each animal of the open land can do, four moments of each clip in a row.</summary>
    private async Task Beasts(ClassicOwnedWorldAssets assets, ClassicArtCache art, string folder, string asked)
    {
        const int moments = 4, wide = 330, high = 250;
        var recipe = ClassicWildlifeRecipe.Read(Godot.FileAccess.GetFileAsBytes("res://" + ClassicWildlifeRecipe.Path));
        // The recipe covers both campaigns. Only ask for the other game's animals when explicitly named.
        var source = Fallout1NativeLists.Read(art.Read("art/critters/critters.lst"))
            .Select(row => row.Split(',')[0]).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var wanted = asked.Contains(':') ? asked.Split(':')[1].Split(',') :
            [.. recipe.Beasts.Select(beast => beast.Art).Where(source.Contains)];
        if (wanted.Length == 0) throw new InvalidDataException("No wildlife in this campaign's critter list.");
        AddChild(new MeshInstance3D { Mesh = new PlaneMesh { Size = new(60, 60) } });
        var camera = new Camera3D { Fov = 24 };
        AddChild(camera);
        camera.MakeCurrent();
        foreach (var kind in wanted)
        {
            if (assets.Animal(kind, art) is not { } body) throw new InvalidDataException($"No wildlife rig for {kind}.");
            AddChild(body);
            body.SetProcess(false);
            int[] states = [0, 1, 19, 10, 14, 16, 20, ClassicCreatureBody.LiesLeft, ClassicCreatureBody.LiesRight, ClassicCreatureBody.GoesDown, .. body.Habits];
            states = [.. states.Where(state => state == 20 || body.Clip(state) is not null)];
            GD.Print($"OPENNV_BEAST {kind} tall={body.PresentationHeight:f2} {string.Join(' ', states.Select(state => $"{state}:{body.Clip(state)?.Seconds:f1}s/{body.Clip(state)?.Metres:f2}m"))}");
            using var sheet = Image.CreateEmpty(wide * moments, high * states.Length, false, Image.Format.Rgb8);
            var size = Math.Max(1, body.PresentationHeight);
            camera.LookAtFromPosition(new Vector3(-6.4f, 2.2f, -4.2f) * size, new(0, size * .45f, 0));
            for (var row = 0; row < states.Length; row++)
                for (var moment = 0; moment < moments; moment++)
                {
                    if (!body.PublishPhase(states[row], moment / (moments - 1f)))
                        throw new InvalidDataException($"No pose for {kind} state {states[row]}.");
                    body.Face(Vector3.Forward);
                    for (var frame = 0; frame < 2; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                    using var picture = GetViewport().GetTexture().GetImage();
                    picture.Convert(Image.Format.Rgb8);
                    picture.Resize(wide, high);
                    sheet.BlitRect(picture, new(0, 0, wide, high), new(moment * wide, row * high));
                }
            if (sheet.SaveJpg(Path.Combine(folder, $"beast-{kind}.jpg"), .9f) != Error.Ok)
                throw new IOException($"Could not save the poses for {kind}.");
            body.QueueFree();
        }
        GD.Print("OPENNV_BEASTS_PASS");
    }
}
