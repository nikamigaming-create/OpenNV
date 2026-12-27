using Godot;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Blast hollows are drawn as four interlocking courses. Locate the common survey centre
/// from the actual tile extents and elevations. A damaged ring can have sectors missing.</summary>
internal sealed class TacticsCraters
{
    private const float Unit = TacticsPoint.Metres;
    private sealed record Patch(TacticsPlacement At, TacticsCraterPart Kind, TacticsPoint[] Candidates, Vector3 Tint)
    {
        public bool Used { get; set; }
    }
    private sealed class Bowl(TacticsPoint centre)
    {
        internal TacticsPoint Centre => centre;
        internal Patch? Base;
        internal (TacticsSoil Soil, float Elevation)? Surround;
        internal readonly Patch?[,] Sectors = new Patch?[3, 4];

        internal void Put(Patch patch)
        {
            var tile = patch.At;
            var x = tile.From.X + tile.To.X - 2 * centre.X;
            var z = tile.From.Z + tile.To.Z - 2 * centre.Z;
            var side = Math.Abs(x) > Math.Abs(z) ? (x > 0 ? 0 : 2) : (z > 0 ? 1 : 3);
            ref var slot = ref (patch.Kind == TacticsCraterPart.Base ? ref Base : ref Sectors[(int)patch.Kind - 1, side]);
            if (slot is not null) throw new InvalidDataException($"Overlapping crater course at {tile.From}.");
            slot = patch;
        }

        internal TacticsLandJoint At(TacticsLandJoint floor, bool count)
        {
            var place = floor.Place;
            var x = place.X / Unit - centre.X;
            var z = -place.Z / Unit - centre.Z;
            float radius = MathF.Sqrt(x * x + z * z);
            if (radius >= 14 || Math.Abs(place.Y / Unit - centre.Y) > 4) return floor;
            var noiseAt = new Vector3(place.X, centre.Y * Unit, place.Z);
            var ripple = TacticsRoughness.Waves(noiseAt / .83f, 802);
            var chips = TacticsRoughness.Wave(noiseAt / .22f, 815);
            var r = radius + 1.08f * ripple + .41f * chips;
            var elevation = place.Y;
            var soil = floor.Soil;
            if (Surround is { } top && floor.Highest <= centre.Y + 3)
            {
                var cover = 1 - Mathf.SmoothStep(8.15f, 13.9f, radius);
                var mineral = Mathf.SmoothStep(4.15f, 8.13f, r);
                soil = TacticsSoil.Mixed(soil, top.Soil, cover * mineral);
                var high = top.Elevation + .035f * ripple;
                var bed = centre.Y * Unit;
                elevation = Mathf.Lerp(elevation, Mathf.Lerp(bed, high, Mathf.SmoothStep(2.8f, 6.7f, r)), cover);
            }
            var colour = soil.Colour;
            void Apply(Patch? patch, float share, float drop)
            {
                if (patch is null || share <= 0) return;
                if (count && share > .01f) patch.Used = true;
                elevation = Mathf.Lerp(elevation, (patch.At.To.Y - drop) * Unit, share);
                colour = colour.Lerp(patch.Tint, share * .82f);
            }
            Apply(Base, 1 - Mathf.SmoothStep(3.4f, 6.7f, r), .08f - .11f * ripple - .05f * chips);
            if (r > 2.3f && r < 9.76f)
            {
                var reach = Math.Max(.01f, radius);
                for (int side = 0; side < 4; ++side)
                {
                    var toward = (side switch { 0 => x, 1 => z, 2 => -x, _ => -z }) / reach;
                    if (toward < .55f) continue;
                    var share = Mathf.SmoothStep(.55f, .79f, toward);
                    Apply(Sectors[0, side], share * Band(2.3f, 4.7f, 5.6f, 7.2f), .13f - .12f * chips);
                    Apply(Sectors[1, side], share * Band(4.8f, 6.6f, 8.3f, 9.75f), .19f - .25f * ripple - .08f * chips);
                    Apply(Sectors[2, side], share * Band(6, 7.1f, 7.3f, 8.2f) * Math.Clamp(.64f + .57f * chips, 0, 1), .13f);
                }
            }
            soil.Colour = colour;
            return floor with { Place = place with { Y = elevation }, Soil = soil };

            float Band(float start, float up, float down, float end) =>
                Mathf.SmoothStep(start, up, r) * (1 - Mathf.SmoothStep(down, end, r));
        }
    }
    private readonly List<Patch> _parts = [];
    private readonly Dictionary<TacticsPoint, Bowl> _bowls = [];
    private readonly Dictionary<(int, int), List<Bowl>> _near = [];
    private readonly HashSet<TacticsPlacement> _made = [];
    internal int Count => _bowls.Count;
    internal int Pieces => _parts.Count;
    internal IEnumerable<TacticsPlacement> Pending => _parts.Where(part => !part.Used).Select(part => part.At);
    internal bool Has(TacticsPlacement placed) => _made.Contains(placed);
    internal bool RisesToRim(int x, int z, int lower, int upper) =>
        _near.TryGetValue((x, z), out var bowls) && bowls.Any(b => b.Base is not null &&
            lower == b.Centre.Y - 1 && upper == b.Centre.Y + 2 &&
            Math.Abs(x * 3 - b.Centre.X) <= 14 && Math.Abs(z * 3 - b.Centre.Z) <= 14);

    internal bool Near(int x, int z) => _near.ContainsKey((x, z));
    internal IEnumerable<TacticsPlacement> Bases => _parts.Where(part => part.Kind == TacticsCraterPart.Base).Select(part => part.At);

    internal void Add(TacticsPlacement at, TacticsCraterPart kind, TacticsTile tile)
    {
        var size = at.To - at.From;
        var (shorter, longer) = (Math.Min(size.X, size.Z), Math.Max(size.X, size.Z));
        if (size.Y != 1 || (shorter, longer) != (kind switch
        {
            TacticsCraterPart.Base => (18, 18),
            TacticsCraterPart.Segment => (6, 12),
            TacticsCraterPart.Rim => (4, 14),
            TacticsCraterPart.Lip => (2, 14),
            _ => throw new InvalidDataException("Unknown crater course.")
        })) throw new InvalidDataException($"Unexpected crater extent {size} at {at.From}.");
        var x = (at.From.X + at.To.X) / 2;
        var z = (at.From.Z + at.To.Z) / 2;
        var y = at.To.Y - (int)kind;
        var along = longer / 2;
        var offset = shorter / 2 * (kind == TacticsCraterPart.Rim ? 1 : -1);
        var (dx, dz) = size.X < size.Z ? (along, offset) : (-offset, along);
        TacticsPoint[] centres = kind == TacticsCraterPart.Base ? [new(x, y, z)] :
            [new(x - dx, y, z - dz), new(x + dx, y, z + dz)];
        var pixels = tile.Picture.Rgba;
        int dots = 0;
        var sum = Vector3.Zero;
        for (int atPixel = 0; atPixel < pixels.Length; atPixel += 4)
        {
            if (pixels[atPixel + 3] < 128) continue;
            var c = Color.Color8(pixels[atPixel], pixels[atPixel + 1], pixels[atPixel + 2]).SrgbToLinear();
            sum += new Vector3(c.R, c.G, c.B);
            dots++;
        }
        if (dots == 0) throw new InvalidDataException("A visible crater tile is blank.");
        _parts.Add(new(at, kind, centres, sum / dots));
    }

    internal void Assemble(int spacing)
    {
        var votes = new Dictionary<TacticsPoint, int>();
        foreach (var part in _parts)
            foreach (var point in part.Candidates)
                votes[point] = votes.GetValueOrDefault(point) + (part.Kind == TacticsCraterPart.Base ? 16 : 1);
        foreach (var part in _parts)
        {
            var key = part.Candidates.MaxBy(point => votes[point]);
            if (part.Candidates.Count(point => votes[point] == votes[key]) != 1 || votes[key] < 2) continue;
            if (!_bowls.TryGetValue(key, out var bowl))
            {
                _bowls.Add(key, bowl = new(key));
                for (int x = (key.X - 15) / spacing - 1; x <= (key.X + 15) / spacing; x++)
                    for (int z = (key.Z - 15) / spacing - 1; z <= (key.Z + 15) / spacing; z++)
                    {
                        if (!_near.TryGetValue((x, z), out var parts)) _near[(x, z)] = parts = [];
                        parts.Add(bowl);
                    }
            }
            bowl.Put(part);
        }
        foreach (var list in _near.Values) list.Sort((a, b) => (a.Centre.X, a.Centre.Y, a.Centre.Z).CompareTo((b.Centre.X, b.Centre.Y, b.Centre.Z)));
    }

    internal TacticsLandJoint Sculpt(int x, int z, TacticsLandJoint value, bool built)
    {
        if (_near.TryGetValue((x, z), out var parts))
            foreach (var part in parts) value = part.At(value, built);
        return value;
    }

    // Some dirt strips overlap a second strip at a higher elevation around
    // a crater. A touching floor supplies the material for the exposed apron.
    internal void Aprons(Dictionary<(int X, int Z), TacticsLandJoint[]> joints, int spacing)
    {
        foreach (var bowl in _bowls.Values)
        {
            if (bowl.Base is null) continue;
            var sum = default(TacticsSoil);
            float level = 0;
            int seen = 0;
            var key = bowl.Centre;
            int cx = key.X / spacing, cz = key.Z / spacing;
            for (var x = cx - 6; x <= cx + 6; x++)
                for (var z = cz - 6; z <= cz + 6; z++)
                {
                    int dx = x * spacing - key.X, dz = z * spacing - key.Z;
                    var d = dx * dx + dz * dz;
                    if (d < 144 || d > 289 || !joints.TryGetValue((x, z), out var samples)) continue;
                    foreach (var sample in samples)
                        if (sample.Lowest == key.Y + 2 && sample.Highest <= key.Y + 3)
                        {
                            sum += sample.Soil;
                            level += sample.Place.Y;
                            seen++;
                        }
                }
            if (seen > 0) bowl.Surround = (sum * (1f / seen), level / seen);
        }
    }

    internal void Finish()
    {
        foreach (var patch in _parts) if (patch.Used) _made.Add(patch.At);
    }
}
