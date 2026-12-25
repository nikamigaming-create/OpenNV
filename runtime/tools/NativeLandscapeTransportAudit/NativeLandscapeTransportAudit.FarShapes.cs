using System.Globalization;
using Godot;
using OpenNV.Runtime;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering;

/// <summary>
/// Compares every model in a folder with its shapes for the distance: how much of what faces up, down and to each of the four sides is still
/// there. A roof or a wall that is gone shows at once, whichever way the model was simplified.
/// </summary>
public partial class NativeLandscapeTransportAudit
{
    private const int Sides = 6;

    private static async Task RunFarShapesAsync(string[] args)
    {
        if (args is not [_, var ownedRoot, var folder, var nearest]) throw new ArgumentException("Expected owned Data root, model folder and nearest distance in metres.");
        RuntimeLiveContentSource.Configure(ownedRoot, File.Exists(Path.Combine(ownedRoot, "FalloutNV.esm")) ? RuntimeLiveContentSource.FalloutNewVegasGame : RuntimeLiveContentSource.Fallout3Game);
        using var content = RuntimeLiveContentSource.Current!;
        var units = RuntimeConfiguration.Load().World.GameUnitsToMeters; var from = float.Parse(nearest, CultureInfo.InvariantCulture);
        var models = content.ResourcePathsUnder(folder).Where(path => path.EndsWith(".nif", StringComparison.OrdinalIgnoreCase)).ToArray();
        var compared = await Task.WhenAll(models.Select(path => FalloutContentWorkers.Run(() => Compare(content, path, units, from))));
        foreach (var (path, lost, step, side, whole) in compared.Where(row => row.Lost > .15f).OrderByDescending(row => row.Lost * row.Whole))
            GD.Print($"OPENNV_FAR_LOSS {path} step={step} side={"+x -x +y -y +z -z".Split(' ')[side]} lost={lost:p0} ofSquareMetres={whole:f0}");
        GD.Print($"OPENNV_FAR_SHAPES models={models.Length} losing={compared.Count(row => row.Lost > .15f)}");
    }

    private static (string Path, float Lost, int Step, int Side, float Whole) Compare(RuntimeLiveContentSource content, string path, float units, float nearest)
    {
        var worst = (Path: path, Lost: 0f, Step: 0, Side: 0, Whole: 0f);
        if (!content.TryRead(path, null, out var bytes, out _)) return worst;
        try
        {
            var model = FalloutNifFile.Read(bytes); var whole = new float[Sides];
            foreach (var surface in RuntimeNativeNifMeshBuilder.FarSurfaces(model, units))
                Measure(whole, surface.Indices, corner => surface.Place * surface.Vertices[corner]);
            var shapes = NativeFarShape.Of(model, units, nearest, CancellationToken.None);
            for (var step = 0; step < NativeFarShape.Strays.Length; step++)
            {
                var kept = new float[Sides];
                foreach (var shape in shapes.Select(shape => shape.At(step))) Measure(kept, shape.Faces[0], corner => shape.Corners[corner].Point);
                for (var side = 0; side < Sides; side++)
                    if (whole[side] > whole.Sum() * .03f && (whole[side] - kept[side]) * whole[side] > worst.Lost * worst.Whole * worst.Whole)
                        worst = (path, 1 - kept[side] / whole[side], step, side, whole[side]);
            }
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException) { }
        return worst;
    }

    private static void Measure(float[] sides, int[] faces, Func<int, Vector3> point)
    {
        for (var at = 0; at < faces.Length; at += 3)
        {
            var from = point(faces[at]); var across = (point(faces[at + 1]) - from).Cross(point(faces[at + 2]) - from) / 2;
            var axis = (int)across.Abs().MaxAxisIndex();
            sides[axis * 2 + (across[axis] > 0 ? 0 : 1)] += across.Length();
        }
    }
}
