using Godot;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

/// <summary>Tells how a cloud of small things comes and goes.</summary>
internal static class FilmEffects
{
    private const int CurvePoints = 9;
    private const string Words =
        "count things are on their way at a time, each for so many seconds of life. They begin at random places in a ball or box around the node (ball: radius, box: half its sides) and " +
        "fly off in a random direction within spread radians of the direction towards, at a random speed between the two in speed. pull is added to their speed each second, " +
        "slowing (from, to) taken from it. Each is sized by a random share between the two in sizes, times what size_over_life says at its age, and is as solid as solid_over_life says; " +
        "both hold values at even steps from birth to death. angle is the range of the turn they have in the picture. Each faces the camera. Where before is given, " +
        "they have already been going for so many seconds when the film begins. Where once is given, all of them come within the first (1 - once) share of one life after On, and none after that.";

    internal static FilmEffect Read(GpuParticles3D cloud, SharedShapes shapes, FilmTrack on)
    {
        var moves = (ParticleProcessMaterial)cloud.ProcessMaterial;
        var values = new SortedDictionary<string, float[]>(StringComparer.Ordinal)
        {
            ["count"] = [cloud.Amount],
            ["life"] = [(float)cloud.Lifetime],
            ["towards"] = moves.Direction.Normalized().Row(),
            ["spread"] = [Mathf.DegToRad(moves.Spread)],
            ["speed"] = [moves.InitialVelocityMin, moves.InitialVelocityMax],
            ["pull"] = moves.Gravity.Row(),
            ["sizes"] = [moves.ScaleMin, moves.ScaleMax],
        };
        switch (moves.EmissionShape)
        {
            case ParticleProcessMaterial.EmissionShapeEnum.Sphere: values["ball"] = [moves.EmissionSphereRadius]; break;
            case ParticleProcessMaterial.EmissionShapeEnum.Box: values["box"] = moves.EmissionBoxExtents.Row(); break;
            case ParticleProcessMaterial.EmissionShapeEnum.Point: values["ball"] = [0]; break;
            default: throw new NotSupportedException($"Nobody has described small things that begin in a {moves.EmissionShape}.");
        }
        if (moves.DampingMax > 0) values["slowing"] = [moves.DampingMin, moves.DampingMax];
        if (moves.AngleMax != moves.AngleMin) values["angle"] = [Mathf.DegToRad(moves.AngleMin), Mathf.DegToRad(moves.AngleMax)];
        if (cloud.Preprocess > 0) values["before"] = [(float)cloud.Preprocess];
        if (cloud.OneShot) values["once"] = [cloud.Explosiveness];
        if (Curve(moves.ScaleCurve) is { } sizes) values["size_over_life"] = sizes;
        if (Curve(moves.AlphaCurve) is { } solid) values["solid_over_life"] = solid;
        return new(Words, values, on, cloud.DrawPass1 is { } look ? shapes.Number(look, [Transform3D.Identity]) : null);
    }

    private static float[]? Curve(Texture2D? curve) => curve is CurveTexture { Curve: { } drawn }
        ? [.. Enumerable.Range(0, CurvePoints).Select(point => drawn.Sample(point / (CurvePoints - 1f)))] : null;
}
