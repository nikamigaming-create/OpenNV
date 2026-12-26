using Godot;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Views;

/// <summary>The rings on the ground: white round the chosen, and red round an enemy who is pointed at.</summary>
internal sealed partial class TacticsMarks : Node3D
{
    private const float Side = 1.5f, AboveGround = .04f;

    private static readonly Shader Rings = new()
    {
        Code = """
            shader_type spatial;
            render_mode unshaded, shadows_disabled;
            uniform vec3 ink : source_color;
            // Two circles, the outer one stronger, as shares of the way from the middle to the edge.
            float circle(float far, float at, float wide) { return 1. - smoothstep(wide, wide + fwidth(far) * 1.5, abs(far - at)); }
            void fragment() {
                float far = length(UV - .5) * 2.;
                ALBEDO = ink;
                ALPHA = max(circle(far, .9, .035) * .8, circle(far, .72, .02) * .45);
            }
            """,
    };

    private readonly PlaneMesh _chosen = MeshOf(Colors.White), _enemy = MeshOf(Colors.Red);
    private readonly Dictionary<int, MeshInstance3D> _rings = [];
    private readonly MeshInstance3D _aim;

    internal TacticsMarks() => AddChild(_aim = Ring(_enemy));

    private static PlaneMesh MeshOf(Color ink)
    {
        var rings = NativeHold.Keep(new ShaderMaterial { Shader = Rings });
        rings.SetShaderParameter("ink", ink);
        return NativeHold.Keep(new PlaneMesh { Size = new(Side, Side), Material = rings });
    }

    private static MeshInstance3D Ring(Mesh mesh) => new() { Mesh = mesh, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };

    /// <param name="shown">Whether the squad is seen from above.</param>
    /// <param name="foe">The enemy who is pointed at, if one is.</param>
    internal void Advance(TacticsPlay play, TacticsPeople people, bool shown, TacticsSoldier? foe)
    {
        foreach (var soldier in play.Command.Members)
        {
            if (!_rings.TryGetValue(soldier.Slot, out var ring)) AddChild(_rings[soldier.Slot] = ring = Ring(_chosen));
            ring.Visible = shown && soldier.IsHere && play.Command.IsChosen(soldier);
            ring.Position = people.PlaceOf(soldier) + Vector3.Up * AboveGround;
        }
        _aim.Visible = foe is not null;
        if (foe is not null) _aim.Position = people.PlaceOf(foe) + Vector3.Up * AboveGround;
    }
}
