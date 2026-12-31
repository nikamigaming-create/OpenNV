using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// The lamps of a country that nobody is near. They burn from the start and out to the horizon, so no wall brightens or darkens because
/// somebody comes closer. The full world brings the same lamp with it; while that one is there this one stands aside.
/// </summary>
internal sealed partial class NativeFarLamps : Node3D
{
    /// <summary>A lamp as it was read: where it hangs, and the records that say how it shines.</summary>
    internal readonly record struct Placed(FalloutPlacedReference Reference, FalloutBaseObjectDefinition Base, Transform3D Place);
    private sealed record Lamp(FalloutFormKey Reference, bool Ordinary, RuntimeNativePlacedLight Light);

    private const int LampsLookedOverAFrame = 60;
    private readonly Dictionary<FalloutFormKey, Lamp> _lamps = [];
    private readonly List<Lamp> _inTurn = [];
    private readonly Func<FalloutFormKey, bool, bool> _stands = null!;
    private readonly Func<FalloutPlacedReference, FalloutBaseObjectDefinition, Transform3D, RuntimeNativePlacedLight> _light = null!;
    private int _next;

    public NativeFarLamps() { }

    /// <param name="stands">Whether a reference stands in the world now, given whether the records alone would have it stand.</param>
    /// <param name="light">Makes the light of a lamp at a place.</param>
    internal NativeFarLamps(Func<FalloutFormKey, bool, bool> stands, Func<FalloutPlacedReference, FalloutBaseObjectDefinition, Transform3D, RuntimeNativePlacedLight> light)
    {
        Name = "FarLamps";
        (_stands, _light) = (stands, light);
    }

    internal int Count => _lamps.Count;

    public override void _EnterTree() => RuntimeNativePlacedLight.CameOrWent += Recheck;
    public override void _ExitTree() => RuntimeNativePlacedLight.CameOrWent -= Recheck;

    internal void Put(Placed placed)
    {
        var reference = placed.Reference;
        var lamp = new Lamp(reference.FormKey, FalloutCellSceneReader.StandsByItself(reference), _light(reference, placed.Base, placed.Place));
        if (!_lamps.TryAdd(lamp.Reference, lamp))
        {
            lamp.Light.Free();
            return;
        }
        _inTurn.Add(lamp);
        Recheck(lamp);
        AddChild(lamp.Light);
    }

    /// <summary>A quest may put out or light a lamp while nobody is near it. A few of them are looked over in each frame.</summary>
    internal void Follow()
    {
        for (var turn = Math.Min(LampsLookedOverAFrame, _inTurn.Count); turn > 0; turn--)
        {
            _next = (_next + 1) % _inTurn.Count;
            Recheck(_inTurn[_next]);
        }
    }

    private void Recheck(FalloutFormKey reference)
    {
        if (_lamps.TryGetValue(reference, out var lamp)) Recheck(lamp);
    }

    private void Recheck(Lamp lamp) => lamp.Light.Visible = !RuntimeNativePlacedLight.IsNear(lamp.Reference) && _stands(lamp.Reference, lamp.Ordinary);
}
