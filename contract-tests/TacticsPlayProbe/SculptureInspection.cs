using System.Globalization;
using System.Runtime.InteropServices;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.TacticsPlayProbe;

internal static class SculptureInspection
{
    internal static void Run(string[] options)
    {
        using var install = new TacticsInstall(options[1]);
        var density = options.Length > 2 ? float.Parse(options[2], CultureInfo.InvariantCulture) : 1;
        var allowance = options.Length > 3 ? float.Parse(options[3], CultureInfo.InvariantCulture) : .25f;
        var geometry = options.Contains("--surface");
        while (Console.ReadLine() is { } name)
        {
            if (string.IsNullOrWhiteSpace(name)) continue;
            var views = TacticsSculpture.Read(install, name);
            var model = TacticsSculpture.Carve(views, density, allowance);
            if (model?.Supported == true)
            {
                try { SculptureTests.CheckSurface(model); }
                catch (InvalidDataException error) { throw new InvalidDataException(name, error); }
            }
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                name,
                angles = views.Select(v => v.Turn),
                points = model?.Points.Length ?? 0,
                triangles = (model?.Order.Length ?? 0) / 3,
                coverage = model?.Coverage,
                minimum = model?.Minimum ?? 0,
                supported = model?.Supported == true,
                cameras = views.Select(v => new[] { v.Left, v.Top }),
                mesh = geometry && model is not null ? new
                {
                    points = MemoryMarshal.AsBytes(model.Points.AsSpan()).ToArray(),
                    order = MemoryMarshal.AsBytes(model.Order.AsSpan()).ToArray(),
                    tints = MemoryMarshal.AsBytes(model.Tints.AsSpan()).ToArray(),
                    normals = MemoryMarshal.AsBytes(model.Normals.AsSpan()).ToArray()
                } : null
            }));
        }
    }
}
