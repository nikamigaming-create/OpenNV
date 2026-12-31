using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    // How far a companion's eye helps, and how often it looks again. Both are our own.
    private const float SpotReach = 80, FindReach = 30;
    private const ulong SpotEvery = 250;
    private readonly Dictionary<GeometryInstance3D, Material> _spotted = [];
    private readonly HashSet<string> _spotRefused = [];
    private StandardMaterial3D? _spotFoe, _spotThing;
    private ulong _spotAsked;

    /// <summary>With the right companion about, aiming marks out foes, or guns, ammunition and medicine that lie nearby.</summary>
    private void AdvanceHighlights()
    {
        var now = Time.GetTicksMsec();
        if (now - _spotAsked < SpotEvery) return;
        _spotAsked = now;
        var wanted = new Dictionary<GeometryInstance3D, Material>();
        try
        {
            if (_nativePlayer is { AimsDown: true } player && player.IsInsideTree() && _nativeReferences is { } world)
            {
                var self = _nativePluginStack!.RuntimeFormKey(0x14);
                var from = player.GlobalPosition;
                void Mark(Node3D root, StandardMaterial3D with)
                {
                    foreach (var part in root.FindChildren("*", "", true, false).OfType<GeometryInstance3D>()) if (part is MeshInstance3D && (part.MaterialOverlay is null || _spotted.ContainsKey(part))) wanted[part] = with;
                }
                if (world.Perks.Has(FalloutPerkPoint.SpotsFoes, self))
                    foreach (var actor in RuntimeNativeActorCombat.PlayerMeleeTargets(player))
                        if (!actor.Dead && (actor.FightsPlayer || actor.WarnsPlayer || world.ActorRelation(actor.Who, self) == 1) && actor.GetParent() is Node3D body && body.GlobalPosition.DistanceTo(from) < SpotReach)
                            Mark(body, _spotFoe ??= Glow(new(1, .25f, .1f)));
                if (world.Perks.Has(FalloutPerkPoint.SpotsThings, self))
                    foreach (var (key, node) in _nativeReferencePresentation?.Nodes ?? (IReadOnlyDictionary<FalloutFormKey, Node3D>)new Dictionary<FalloutFormKey, Node3D>())
                        if (IsInstanceValid(node) && node.IsInsideTree() && node.IsVisibleInTree() && node.GlobalPosition.DistanceTo(from) < FindReach && Useful(world.Get(key).Base)) Mark(node, _spotThing ??= Glow(new(.2f, 1, .4f)));
            }
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException)
        {
            if (_spotRefused.Add(error.Message)) GD.PushError("OPENNV_HIGHLIGHT_UNBOUND " + error.Message);
        }
        foreach (var (part, with) in _spotted) if (IsInstanceValid(part) && part.MaterialOverlay == with && !wanted.ContainsKey(part)) part.MaterialOverlay = null;
        _spotted.Clear();
        foreach (var (part, with) in wanted)
        {
            part.MaterialOverlay = with;
            _spotted.Add(part, with);
        }
    }

    private bool Useful(FalloutFormKey form) => _nativePluginStack!.TryGetEffective(form, out var thing) && (thing.Signature is "WEAP" or "AMMO" ||
        thing.Signature == "ALCH" && thing.ReadSubrecords().FirstOrDefault(field => field.Signature == "ENIT").Data is { Length: > 4 } data && (data.Span[4] & 4) != 0);

    private static StandardMaterial3D Glow(Color colour) => NativeHold.Keep(new StandardMaterial3D()
    { AlbedoColor = colour with { A = .3f }, ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, Transparency = BaseMaterial3D.TransparencyEnum.Alpha, BlendMode = BaseMaterial3D.BlendModeEnum.Add });
}
