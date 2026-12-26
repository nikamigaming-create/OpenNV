using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>A lamp, fire or glow that a mission sets somewhere.</summary>
/// <param name="Colour">How brightly it shines right beside it. One is as bright as a picture was painted.</param>
/// <param name="Beat">How bright it is, one letter after another: a is dark, m is usual, z is twice that. Empty when it is steady.</param>
/// <param name="SecondsEachBeat">How long each letter lasts.</param>
internal sealed record TacticsLamp(Vector3 Place, Color Colour, float Radius, string Beat, float SecondsEachBeat, bool NightOnly)
{
    // What a lamp has when its mission does not say otherwise.
    private const float UsualRadius = 6;

    internal static List<TacticsLamp> All(TacticsMission mission) =>
        mission.Entities.Where(entity => entity.Kind == "Light" && entity.Has("frame")).Select(Of).ToList();

    private static TacticsLamp Of(TacticsEntity entity)
    {
        var colour = Colors.White;
        if (entity.Has("Color1"))
        {
            var written = new TacticsReader(entity.Values["Color1"], "Color1");
            // Some lamps take a little of one colour away. A lamp here can only add.
            colour = new(Math.Max(written.Float(), 0), Math.Max(written.Float(), 0), Math.Max(written.Float(), 0));
        }
        var radius = entity.Has("Radius (meters)") ? new TacticsReader(entity.Values["Radius (meters)"], "Radius").Float() : UsualRadius;
        var beat = entity.Has("Intensity string (a-z)") ? entity.Text("Intensity string (a-z)").ToLowerInvariant() : "";
        var wait = entity.Has("Rate of change (ms)") ? entity.Int("Rate of change (ms)") / 1000f : 0;
        var night = entity.Has("Night Only") && entity.Values["Night Only"][0] != 0;
        return new(TacticsFigure.PlaceOf(entity), colour, radius, wait > 0 ? beat : "", wait, night);
    }

    /// <summary>How brightly it shines after so many seconds, where one is its usual brightness.</summary>
    internal float Strength(double seconds)
    {
        if (Beat.Length == 0) return 1;
        var letter = Beat[(int)(seconds / SecondsEachBeat % Beat.Length)];
        return Math.Max(letter - 'a', 0) / (float)('m' - 'a');
    }
}
