using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>Smooth noise that pushes particles about. Worked out here, because asking the engine three times for every
/// particle and step cost more than moving them.</summary>
internal sealed class ParticleTurbulence(int seed)
{
    private const float Frequency = .01f;
    private const int Octaves = 3;

    internal float At(float x, float y, float z)
    {
        var sum = 0f;
        var weight = 1f;
        var total = 0f;
        var scale = Frequency;
        for (var octave = 0; octave < Octaves; octave++)
        {
            sum += weight * Smooth(x * scale, y * scale, z * scale, seed + octave);
            total += weight;
            weight *= .5f;
            scale *= 2;
        }
        return sum / total;
    }

    private static float Smooth(float x, float y, float z, int seed)
    {
        var floorX = MathF.Floor(x);
        var floorY = MathF.Floor(y);
        var floorZ = MathF.Floor(z);
        int cellX = (int)floorX, cellY = (int)floorY, cellZ = (int)floorZ;
        x -= floorX;
        y -= floorY;
        z -= floorZ;
        float u = Fade(x), v = Fade(y), w = Fade(z);
        return Mathf.Lerp(
            Mathf.Lerp(Mathf.Lerp(Corner(cellX, cellY, cellZ, x, y, z, seed), Corner(cellX + 1, cellY, cellZ, x - 1, y, z, seed), u),
                Mathf.Lerp(Corner(cellX, cellY + 1, cellZ, x, y - 1, z, seed), Corner(cellX + 1, cellY + 1, cellZ, x - 1, y - 1, z, seed), u), v),
            Mathf.Lerp(Mathf.Lerp(Corner(cellX, cellY, cellZ + 1, x, y, z - 1, seed), Corner(cellX + 1, cellY, cellZ + 1, x - 1, y, z - 1, seed), u),
                Mathf.Lerp(Corner(cellX, cellY + 1, cellZ + 1, x, y - 1, z - 1, seed), Corner(cellX + 1, cellY + 1, cellZ + 1, x - 1, y - 1, z - 1, seed), u), v), w);
    }

    private static float Fade(float value) => value * value * value * (value * (value * 6 - 15) + 10);

    private static float Corner(int cellX, int cellY, int cellZ, float x, float y, float z, int seed)
    {
        var hash = unchecked((uint)(seed ^ cellX * 501125321 ^ cellY * 1136930381 ^ cellZ * 1720413743) * 0x27d4eb2du);
        hash ^= hash >> 15;
        var u = (hash & 8) == 0 ? x : y;
        var v = (hash & 12) == 0 ? y : (hash & 13) == 12 ? x : z;
        return ((hash & 1) == 0 ? u : -u) + ((hash & 2) == 0 ? v : -v);
    }
}
