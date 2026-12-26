using Godot;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Views;

/// <summary>What is drawn on the world for the player: rings round the chosen, and words over people's heads.</summary>
internal sealed partial class TacticsMarks : Node3D
{
    private const float AboveHead = 2.3f, Rises = .5f, SecondsOfNumbers = 1.4f;
    // So long somebody takes to read a word.
    private const float SecondsEachWord = .45f, SecondsAtLeast = 2;

    private readonly TorusMesh _ring = NativeHold.Keep(new TorusMesh
    {
        InnerRadius = .42f,
        OuterRadius = .5f,
        Material = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new(.4f, .95f, .35f), ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded }),
    });
    private readonly Dictionary<int, MeshInstance3D> _rings = [];

    internal void Advance(TacticsPlay play, TacticsPeople people, bool shown)
    {
        foreach (var soldier in play.Command.Members)
        {
            if (!_rings.TryGetValue(soldier.Slot, out var ring))
            {
                _rings[soldier.Slot] = ring = new() { Mesh = _ring, Scale = new(1, .25f, 1), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
                AddChild(ring);
            }
            ring.Visible = shown && soldier.IsHere && play.Command.IsChosen(soldier);
            ring.Position = people.PlaceOf(soldier) + Vector3.Up * .04f;
        }
    }

    internal void Number(Vector3 place, string text, Color colour) => Write(place, text, colour, SecondsOfNumbers, Rises);

    internal void Speech(Vector3 place, string text) => Write(place, text, Colors.White, Math.Max(SecondsAtLeast, text.Split(' ').Length * SecondsEachWord), 0);

    private void Write(Vector3 place, string text, Color colour, float seconds, float rises)
    {
        var label = new Label3D
        {
            Text = text,
            Modulate = colour,
            Position = place + Vector3.Up * AboveHead,
            Billboard = BaseMaterial3D.BillboardModeEnum.Enabled,
            NoDepthTest = true,
            FixedSize = true,
            PixelSize = .0012f,
            FontSize = 26,
            OutlineSize = 8,
            Width = 420,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        AddChild(label);
        var fading = label.CreateTween();
        fading.TweenProperty(label, "position:y", label.Position.Y + rises, seconds);
        fading.TweenCallback(Callable.From(label.QueueFree));
    }
}
