using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicRidgeProbe
{
    internal static void Run(string plans)
    {
        var recipes = ClassicLandformRecipes.Read(File.ReadAllText(plans));
        var tested = 0;
        foreach (var (campaign, recipe) in recipes.Campaigns)
        {
            for (int index = 0; index < recipe.Forms.Length; index++)
            {
                var r = recipe.Forms[index];
                if (r.Kind != ClassicLandformKind.Hogback) continue;
                // Preserve the actual seed and orientation while removing
                // neighbouring landforms from the measurement.
                var field = new ClassicCountryLandforms(recipe.Forms.Take(index).Select(
                    other => other with { Kind = ClassicLandformKind.Hogback, Way = null, At = [-5000, -5000] }).Append(r), (_, _) => 0);
                var centre = new Vector2(r.At[0], r.At[1]);
                var along = Vector2.FromAngle(Mathf.DegToRad(r.Turn));
                float Height(int x, int y)
                {
                    var at = centre + x * along + y * along.Orthogonal();
                    var top = field.Shape(0, at.X, at.Y);
                    if (!float.IsFinite(top) || top < 0 || top > 1.8f * r.High)
                        throw new InvalidDataException($"Invalid ridge height {top} in {r.Name}.");
                    return top;
                }
                int half = (int)Math.Ceiling(r.Long * r.Wide / ClassicCountryMap.Metres) + 6;
                int width = (int)Math.Ceiling(2.5f * r.Wide / ClassicCountryMap.Metres) + 6;
                float highest = 0, steep = 0, alongMax = 0;
                int cut = 0, run = 0;
                double sum = 0;
                var prev = new float[width * 2 + 1];
                for (var x = -half; x <= half; ++x)
                {
                    float prior = 0;
                    int wall = 0;
                    for (var y = -width; y <= width; ++y)
                    {
                        var h = Height(x, y);
                        if ((Math.Abs(x) == half || Math.Abs(y) == width) && h != 0)
                            throw new InvalidDataException($"Nonzero margin in {r.Name}.");
                        var delta = Math.Abs(h - prev[y + width]);
                        var rise = Math.Max(delta, Math.Abs(h - prior));
                        if (delta > 5) run = Math.Max(run, ++wall);
                        else wall = 0;
                        if (rise > 5) cut++;
                        alongMax = Math.Max(alongMax, delta);
                        steep = Math.Max(steep, rise);
                        highest = Math.Max(highest, h);
                        sum += h * ClassicCountryMap.Metres * ClassicCountryMap.Metres;
                        prior = prev[y + width] = h;
                    }
                }
                Console.WriteLine($"RIDGE {campaign} {index} cells={cut} run={run} across={steep:F2} along={alongMax:F2} high={highest:F2} volume={sum:F0} {r.Name}");
                tested++;
            }
        }
        if (tested == 0) throw new InvalidDataException("No ridges were measured.");
        Console.WriteLine($"OPENNV_CLASSIC_RIDGES_PASS count={tested}");
    }
}
