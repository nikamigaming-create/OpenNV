using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>
/// The land around a mission. It begins with the height, the stuffs and the colours that the edge of the mission has, grows into low
/// hills and goes on as far as one can see.
/// </summary>
internal sealed class TacticsBeyond
{
    // How far the rings lie from the edge, in shares of half the mission.
    private static readonly float[] Rings = [0, .012f, .03f, .06f, .1f, .16f, .24f, .35f, .5f, .75f, 1.1f, 1.7f, 2.6f, 4, 6.5f, 10, 16];

    private readonly (Vector3 Place, TacticsSoil Soil)[] _edge;
    private readonly Vector3 _middle;
    private readonly Vector2 _half;
    private readonly float _level;

    internal TacticsLandFabric Fabric { get; } = new();

    /// <param name="edge">The corners of the land along the edge of the mission, once round it, so that its inside lies to the left.</param>
    internal TacticsBeyond((Vector3 Place, TacticsSoil Soil)[] edge)
    {
        _edge = edge;
        var (least, most) = (edge.Aggregate(edge[0].Place, (all, one) => all.Min(one.Place)), edge.Aggregate(edge[0].Place, (all, one) => all.Max(one.Place)));
        _middle = (least + most) / 2;
        _half = new((most.X - least.X) / 2, (most.Z - least.Z) / 2);
        _level = edge.Average(corner => corner.Place.Y);
        Build();
    }

    /// <summary>How high the land lies at a place outside the mission.</summary>
    internal float Height(Vector2 at)
    {
        var out2 = (at - new Vector2(_middle.X, _middle.Z)) / _half;
        var far = Math.Max(Math.Abs(out2.X), Math.Abs(out2.Y));
        var border = new Vector2(_middle.X, _middle.Z) + out2 / Math.Max(far, .001f) * _half;
        var nearest = _edge.MinBy(corner => new Vector2(corner.Place.X, corner.Place.Z).DistanceSquaredTo(border));
        return Height(at, nearest.Place.Y, far - 1);
    }

    private float Height(Vector2 at, float edge, float far)
    {
        var place = new Vector3(at.X, 0, at.Y);
        var hills = TacticsRoughness.Waves(place / 34, 51) * 1.6f * Mathf.SmoothStep(0, .3f, far)
            + (TacticsRoughness.Waves(place / 210, 61) + .35f) * 15 * Mathf.SmoothStep(.25f, 2.5f, far)
            + (TacticsRoughness.Waves(place / 620, 71) + .3f) * 85 * Mathf.SmoothStep(2, 9, far);
        return Mathf.Lerp(edge, _level, Mathf.SmoothStep(0, .5f, far)) + hills;
    }

    private void Build()
    {
        var usual = _edge.Aggregate(default(TacticsSoil), (all, corner) => all + corner.Soil * (1f / _edge.Length));
        for (var ring = 0; ring < Rings.Length; ring++)
            foreach (var (place, soil) in _edge)
            {
                var at = new Vector2(_middle.X, _middle.Z) + new Vector2(place.X - _middle.X, place.Z - _middle.Z) * (1 + Rings[ring]);
                var height = ring == 0 ? place.Y : Height(at, place.Y, Rings[ring]);
                Fabric.Point(new(at.X, height, at.Y), TacticsSoil.Mixed(soil, usual, Mathf.SmoothStep(0, .4f, Rings[ring])));
            }
        for (var ring = 0; ring + 1 < Rings.Length; ring++)
            for (var corner = 0; corner < _edge.Length; corner++)
            {
                var next = (corner + 1) % _edge.Length;
                Fabric.Square(ring * _edge.Length + corner, ring * _edge.Length + next, (ring + 1) * _edge.Length + next, (ring + 1) * _edge.Length + corner);
            }
    }
}
