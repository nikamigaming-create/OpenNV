using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// What stands about in the land: brush, trees, boulders, and beside the roads the wrecks, poles and ruins of the old world.
/// Where each thing stands follows from its spot alone, so it is there again on the way back.
/// </summary>
internal sealed partial class ClassicCountryGrowth : Node3D
{
    private enum Ground { Open, Slope, Side, Ruin, Cliff }
    private sealed record Kind(string Model, Ground Where, float Reach, float Every, float Least, float Most, float Block, bool Upright = false, float Sink = .05f, float Turn = -1);
    // Every: one chance in each square of so many metres. Block: the radius nobody walks through, for its full size.
    private static readonly Kind[] Kinds =
    [
        .. Many(Ground.Open, 78, .95f, .8f, 1.35f, 0, "landscape/grass/grasswasteland01", "landscape/grass/grasswasteland03", "landscape/grass/grasswasteland05", "landscape/grass/grasswasteland07"),
        .. Many(Ground.Open, 420, 6.2f, .55f, 1.75f, 0, "trees/wastelandshrub01#WastelandShrub01Foliage.dds#171677", "trees/wastelandshrub01#WastelandShrub01Foliage.dds#4711", "trees/wastelandshrub01#WastelandShrub01Foliage.dds#90210"),
        .. Many(Ground.Open, 280, 11, .75f, 1.3f, 0, "landscape/plants/nvsagebrush", "trees/barrel_cactus/nv_barrelcactus02", "trees/prickly_pear_cactus/nv_pricklypearcactus02"),
        .. Many(Ground.Open, 420, 17, .85f, 1.3f, 0, "landscape/trees/yuccaanv", "landscape/trees/yuccabnv", "landscape/trees/yuccacnv"),
        .. Many(Ground.Open, 1100, 26, .8f, 1.3f, .35f, "landscape/trees/treejoshanv", "landscape/trees/treejoshbnv", "landscape/trees/treejoshcnv", "landscape/trees/treejoshdnv"),
        .. Many(Ground.Open, 900, 150, .7f, 1, .4f, "landscape/trees/treedead01", "landscape/trees/nvsassafrasdead01", "landscape/trees/nvhoneymesquitewithered"),
        .. Many(Ground.Slope, 320, 13, .6f, 1.4f, 0, "landscape/rocks/pebblepilenv", "landscape/nv_rocks/nvn_rockcanyonrubblepile05", "landscape/nv_rocks/nvn_rockcanyonrubblepile01"),
        .. Many(Ground.Open, 700, 15, .8f, 1.5f, .5f, "landscape/nv_rocks/nvn_rockcanyon12", "landscape/nv_rocks/nvn_rockcanyon06", "landscape/nv_rocks/nvn_rockcanyon13"),
        .. Many(Ground.Slope, 800, 12, .9f, 2.1f, .8f, "landscape/nv_rocks/nvn_rockcanyon12", "landscape/nv_rocks/nvn_rockcanyon06", "landscape/nv_rocks/nvn_rockcanyon13", "landscape/nv_rocks/nvn_rockcanyon19"),
        .. Many(Ground.Slope, 1100, 28, .7f, 1.5f, 2, "landscape/nv_rocks/nvn_rockcanyon01", "landscape/nv_rocks/nvn_rockcanyon03", "landscape/nv_rocks/nvn_rockcanyon07", "landscape/nv_rocks/nvn_rockcanyon08", "landscape/nv_rocks/nvn_rockcanyon14"),
        .. Many(Ground.Cliff, 2200, 17, .8f, 1.35f, 5, "landscape/nv_rocks/nvn_cliffcanyonl01", "landscape/nv_rocks/nvn_cliffcanyonl02", "landscape/nv_rocks/nvn_cliffcanyonm01", "landscape/nv_rocks/nvn_rockcanyon11", "landscape/nv_rocks/nvn_rockcanyon17"),
        .. Many(Ground.Side, 600, 95, 1, 1, 1.5f, "vehicles/carhulk01", "vehicles/carhulk02", "vehicles/carhulk03", "vehicles/truckhulk01", "vehicles/car10hulk", "vehicles/motorcycle01hulk"),
        .. Many(Ground.Side, 900, 340, 1, 1, .6f, "own:ad_nuka", "own:ad_vault_future", "own:ad_highwayman", "own:ad_poseidon", "own:ad_bonds", "own:ad_diner"),
        .. Many(Ground.Ruin, 1100, 420, 1, 1, 5, "architecture/suburban/houseruined01", "architecture/suburban/houseruined02", "architecture/suburban/houseruined03", "vehicles/camper01", "vehicles/wreckage/bushulkbackstatic01"),
    ];
    private static Kind[] Many(Ground where, float reach, float every, float least, float most, float block, params string[] models) =>
        [.. models.Select(model => new Kind(model, where, reach, every * MathF.Sqrt(models.Length), least, most, block, where is Ground.Side or Ground.Ruin || model.Contains("/trees/") || where == Ground.Cliff, where == Ground.Slope && model.Contains("rocks") ? .35f : .05f, where == Ground.Side && model.StartsWith("own:ad_") ? 0 : -1))];

    // Metres round the place looked from in which everything is drawn with all its corners.
    private const float Near = 92, Longest = 48;
    // Over so many metres one form of a thing turns into the next.
    private const float Blend = 22;
    // Beyond this nothing throws a shadow any more, and a thing is a few dozen corners at the most.
    private const float Shaded = 330;
    private sealed class Stand
    {
        internal required Kind Kind; internal required (Mesh Mesh, Transform3D At)[] Parts; internal required MultiMeshInstance3D[] Drawn, Far, Faint; internal required int Seed; internal float Half, Front, Tall; internal Aabb Box; internal float Block, Slack;
        internal (int X, int Y) Centre = (int.MinValue, 0); internal Task<(float[][][] Rings, List<(Vector2 At, float Reach)> Solid)>? Work; internal List<(Vector2 At, float Reach)> Solid = [];
    }

    private ClassicCountryMap _map = null!;
    private readonly List<Stand> _stands = [];
    private Vector2 _around;
    internal int Drawn => _stands.Sum(stand => stand.Drawn.Length == 0 ? 0 : stand.Drawn[0].Multimesh.InstanceCount + (stand.Far.Length == 0 ? 0 : stand.Far[0].Multimesh.InstanceCount) + (stand.Faint.Length == 0 ? 0 : stand.Faint[0].Multimesh.InstanceCount));
    internal string Counts => string.Join("\n", _stands.Select(stand => { int Corners(MultiMeshInstance3D[] drawn) => drawn.Sum(part => part.Multimesh.InstanceCount * (part.Multimesh.Mesh.GetFaces().Length / 3)) / 1000; return $"{stand.Kind.Model.Split((char)47)[^1]} near={stand.Drawn[0].Multimesh.InstanceCount} {Corners(stand.Drawn)}k shadow={stand.Drawn[0].CastShadow} far={(stand.Far.Length == 0 ? 0 : stand.Far[0].Multimesh.InstanceCount)} {Corners(stand.Far)}k shadow={(stand.Far.Length == 0 ? "" : stand.Far[0].CastShadow)} faint={(stand.Faint.Length == 0 ? 0 : stand.Faint[0].Multimesh.InstanceCount)} {Corners(stand.Faint)}k parts={stand.Parts.Length}"; }));
    internal List<string> Missing { get; } = [];
    internal bool Settled => _stands.All(stand => stand.Work is null && stand.Centre.X != int.MinValue);

    internal void Configure(ClassicCountryMap map, ClassicOwnedWorldAssets assets)
    {
        Name = "ClassicCountryGrowth"; _map = map;
        for (var index = 0; index < Kinds.Length; index++)
        {
            var kind = Kinds[index]; (Mesh, Transform3D)[] parts;
            try { parts = assets.Parts(kind.Model.Contains('#') ? kind.Model + ".spt" : kind.Model.StartsWith("own:", StringComparison.Ordinal) ? kind.Model : "meshes/" + kind.Model + ".nif", kind.Model.Contains("/trees/") || kind.Model.Contains("/plants/") || kind.Model.Contains("/grass/")); }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException) { Missing.Add(kind.Model + ": " + error.Message); continue; }
            var (front, tall) = kind.Where == Ground.Cliff ? Facing(parts) : (0, 0); if (kind.Model.Contains("rocks/")) parts = ClassicRockShell.Close(parts);
            var rings = kind.Reach < Near * 1.5f || kind.Model.StartsWith("own:", StringComparison.Ordinal) ? 1 : kind.Reach < Shaded * 1.3f || kind.Model.Contains('#') ? 2 : 3; var goes = Math.Min(60, kind.Reach * .2f);
            Mesh Ring(Mesh mesh, int ring) => ClassicDistance.Between(mesh, ring == 0 ? -2 : (ring == 1 ? Near : Shaded) - Blend, ring == 0 ? -1 : ring == 1 ? Near : Shaded,
                ring == rings - 1 ? kind.Reach - goes : (ring == 0 ? Near : Shaded) - Blend, ring == rings - 1 ? kind.Reach : ring == 0 ? Near : Shaded);
            var drawn = parts.Select(part => new MultiMeshInstance3D
            {
                Multimesh = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = Ring(part.Item1, 0) }),
                Layers = ClassicWorldPreview.PresentationLayer,
                CastShadow = kind.Reach < 100 || kind.Reach < 430 && kind.Block == 0 && !kind.Model.Contains('#') ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On,
            }).ToArray();
            // Beyond the near ring everything is drawn with few corners, and only what is big enough to darken the ground there throws a shadow.
            var beyond = rings < 2 ? [] : (kind.Model.Contains('#') ? assets.Parts(kind.Model + ".spt", true, true) : [.. parts.Select(part => (ClassicOwnedWorldAssets.Coarse(part.Item1), part.Item2))]).Select(part => new MultiMeshInstance3D
            {
                Multimesh = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = Ring(part.Item1, 1) }),
                Layers = ClassicWorldPreview.PresentationLayer,
                CastShadow = kind.Block >= 2 ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off,
            }).ToArray();
            var faint = rings < 3 ? [] : parts.Select(part => new MultiMeshInstance3D
            {
                Multimesh = NativeHold.Keep(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = Ring(ClassicOwnedWorldAssets.Coarse(part.Item1, 270), 2) }),
                Layers = ClassicWorldPreview.PresentationLayer,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            }).ToArray();
            foreach (var node in drawn.Concat(beyond).Concat(faint)) AddChild(node);
            var block = Math.Clamp(kind.Reach * .16f, 14, Longest);
            _stands.Add(new() { Block = block, Slack = block * .71f + (kind.Reach < 100 ? 4 : 14), Box = parts.Select(part => part.Item2 * part.Item1.GetAabb()).Aggregate((one, two) => one.Merge(two)), Front = front, Tall = tall, Kind = kind, Parts = parts, Drawn = drawn, Far = beyond, Faint = faint, Seed = index * 17 + 3, Half = parts.Select(part => part.Item2 * part.Item1.GetAabb()).Max(box => Math.Max(Math.Max(-box.Position.X, box.End.X), Math.Max(-box.Position.Z, box.End.Z))) });
        }
    }

    // Which way the face of a piece of cliff looks, and how high it stands.
    private static (float Front, float Tall) Facing((Mesh Mesh, Transform3D At)[] parts)
    {
        var sum = Vector3.Zero; float top = 0;
        foreach (var (mesh, at) in parts)
        {
            var faces = mesh.GetFaces(); for (var index = 0; index + 2 < faces.Length; index += 3) { Vector3 a = at * faces[index], b = at * faces[index + 1], c = at * faces[index + 2]; sum += (c - a).Cross(b - a); top = Math.Max(top, Math.Max(a.Y, Math.Max(b.Y, c.Y))); }
        }
        return (Mathf.Atan2(sum.X, sum.Z), top);
    }

    internal void Look(Vector2 at) => _around = at;
    internal void Renew() { foreach (var stand in _stands) { stand.Work?.Wait(); stand.Work = null; stand.Centre = (int.MinValue, 0); } Finish(); }
    internal void Finish() { do { foreach (var stand in _stands) { stand.Work?.Wait(); } _Process(0); } while (_stands.Any(stand => stand.Work is not null)); }

    /// <summary>Whatever solid stands at a spot of the map, for somebody as wide as <c>girth</c> metres.</summary>
    internal bool Blocks(Vector2 at, float girth)
    {
        foreach (var stand in _stands) foreach (var (spot, reach) in stand.Solid) if (spot.DistanceSquaredTo(at) * 9 < (reach + girth) * (reach + girth)) return true;
        return false;
    }

    public override void _Process(double delta)
    {
        foreach (var stand in _stands)
        {
            if (stand.Work is { IsCompleted: true } work)
            {
                stand.Work = null; var (rings, solid) = work.GetAwaiter().GetResult(); stand.Solid = solid;
                foreach (var (nodes, rows) in new[] { (stand.Drawn, rings[0]), (stand.Far, rings[1]), (stand.Faint, rings[2]) })
                    for (var part = 0; part < nodes.Length; part++)
                    {
                        var many = nodes[part].Multimesh; many.InstanceCount = rows[part].Length / 12;
                        if (rows[part].Length != 0) many.Buffer = rows[part];
                    }
            }
            var block = stand.Block / ClassicCountryMap.Metres; var centre = ((int)MathF.Floor(_around.X / block), (int)MathF.Floor(_around.Y / block));
            if (stand.Work is not null || centre == stand.Centre) continue;
            stand.Centre = centre; var middle = (new Vector2(centre.Item1, centre.Item2) + Vector2.One * .5f) * block; stand.Work = Task.Run(() => Grow(stand, middle));
        }
    }

    private readonly System.Collections.Concurrent.ConcurrentDictionary<ClassicCountryPlace, ClassicCountryYard> _yards = [];
    /// <summary>The ground of a map is known now, and brush can grow where nobody built.</summary>
    internal void Yard(ClassicCountryPlace place, ClassicCountryYard yard)
    {
        if (_yards.TryGetValue(place, out var known) && known == yard) return; _yards[place] = yard;
        foreach (var stand in _stands) stand.Centre = (int.MinValue, 0);
    }
    /// <summary>Boards somebody has to be able to read. Whatever is higher than grass keeps away from them.</summary>
    internal IReadOnlyList<Vector2> Keep { get; set; } = [];

    private bool Taken(ClassicCountryPlace place, Vector2 at, Kind kind, float half)
    {
        // Nothing stands in the air over a gorge, nor half over its edge.
        if (_yards.TryGetValue(place, out var known) && known.Open(ClassicCountryMap.Ground(at) - ClassicCountryMap.Ground(place.At), Math.Clamp(half * .7f, .5f, 9))) return true;
        if (ClassicCountryMap.Outside(place, at) >= 5 + kind.Block) return false;
        // The bigger things would stand in the way of whoever walks there.
        return !_yards.TryGetValue(place, out var yard) || kind.Block > 1 || !yard.Grows(ClassicCountryMap.Ground(at) - ClassicCountryMap.Ground(place.At), kind.Block > 0);
    }

    private (float[][][], List<(Vector2, float)>) Grow(Stand stand, Vector2 middle)
    {
        var kind = stand.Kind; var every = kind.Every / ClassicCountryMap.Metres; var reach = (kind.Reach + stand.Slack) / ClassicCountryMap.Metres; var solid = new List<(Vector2, float)>();
        List<float>[] rows = [.. stand.Parts.Select(_ => new List<float>())], beyond = [.. stand.Far.Select(_ => new List<float>())], faint = [.. stand.Faint.Select(_ => new List<float>())];
        for (var row = (int)MathF.Floor((middle.Y - reach) / every); row <= (middle.Y + reach) / every; row++)
            for (var column = (int)MathF.Floor((middle.X - reach) / every); column <= (middle.X + reach) / every; column++)
            {
                float Dice(int number) => ClassicCountryMap.Hash(column, row, stand.Seed * 31 + number);
                var at = new Vector2(column + Dice(0), row + Dice(1)) * every;
                if (at.DistanceTo(middle) > reach || at.X < 2 || at.Y < 2 || at.X >= _map.Width - 2 || at.Y >= _map.Height - 2) continue;
                var index = (int)at.Y * _map.Width + (int)at.X; float road = _map.Road[index] * ClassicCountryMap.Metres, wild = _map.Rugged[index];
                if (!_map.Dry(at) || _map.Water[index]) continue;
                var slope = _map.Slope(at); var thick = ClassicCountryMap.Fractal(at.X * .02f, at.Y * .02f, 3, stand.Seed % 5 + 50); var turn = Dice(2) * Mathf.Tau; float chance;
                switch (kind.Where)
                {
                    case Ground.Open:
                        chance = road < 6 ? 0 : Mathf.SmoothStep(.38f, .62f, thick) * (1 - .55f * wild) * (slope > .5f ? .15f : 1);
                        // Bushes stand together where water stays, with bare ground between.
                        if (kind.Reach >= 100 && kind.Block <= 0) chance *= Mathf.SmoothStep(.42f, .6f, ClassicCountryMap.Fractal(at.X * .13f, at.Y * .13f, 2, stand.Seed % 3 + 70));
                        break;
                    case Ground.Slope: chance = road < 9 ? 0 : Mathf.SmoothStep(.25f, .6f, wild * .5f + slope * .8f) * Mathf.SmoothStep(.22f, .5f, thick) + .06f; break;
                    case Ground.Cliff:
                        // Rock breaks out where the ground falls away, and faces the way it falls.
                        if (road < 10 || slope < .42f) continue;
                        chance = Mathf.SmoothStep(.42f, .68f, slope) * (.55f + .45f * Mathf.SmoothStep(.3f, .55f, thick));
                        var fall = -(ClassicCountryMap.East * (_map.HeightAt(at + Vector2.Right * 2) - _map.HeightAt(at - Vector2.Right * 2)) + ClassicCountryMap.South * (_map.HeightAt(at + Vector2.Down * 2) - _map.HeightAt(at - Vector2.Down * 2)));
                        turn = Mathf.Atan2(fall.X, fall.Y) - stand.Front + (Dice(6) - .5f) * .5f; break;
                    case Ground.Side:
                    case Ground.Ruin:
                        // Moved over to stand beside the nearest road, or not there at all.
                        var limit = kind.Where == Ground.Ruin ? 60 : kind.Every * .9f;
                        if (road > limit || road < .1f) continue;
                        var off = new Vector2(Way(index + 1) - Way(index - 1), Way(index + _map.Width) - Way(index - _map.Width)); if (off.LengthSquared() < .01f) continue;
                        off = off.Normalized(); var aside = kind.Where == Ground.Ruin ? 17 + 14 * Dice(5) : kind.Turn == 0 ? 11 : Dice(5) < .3f ? 2.6f : 5 + 3 * Dice(5);
                        at += off * (aside - road) / ClassicCountryMap.Metres; var across = Mathf.Atan2(ClassicCountryMap.Ground(off).X, ClassicCountryMap.Ground(off).Y);
                        turn = kind.Turn == 0 ? across + Mathf.Pi / 2 + (Dice(6) - .5f) * .5f : kind.Where == Ground.Ruin ? across + (Dice(6) < .5f ? 0 : Mathf.Pi) + (Dice(7) - .5f) * .4f : across + Mathf.Pi / 2 + (Dice(6) - .5f) * 1.6f;
                        if (!_map.Dry(at) || _map.Slope(at) > .28f) continue;
                        chance = .8f; break;
                    default: continue;
                }
                if (Dice(3) >= chance || _map.Places.Any(place => Taken(place, at, kind, stand.Half)) || _map.Clearing is { } here && Taken(here, at, kind, stand.Half)) continue;
                // Earth that steep does not hold a root.
                if (kind.Where == Ground.Open && slope > (kind.Reach < Near ? .62f : .8f)) continue;
                // Grass grows between the things people left; nothing bigger does.
                if (kind.Reach >= 100 && _map.Sites.Any(site => site.Far(at) < site.Recipe.Clear + 1 + kind.Block)) continue;
                if (Keep.Count != 0 && ClassicCountryMap.Ground(at) is var near && Keep.Any(board => board.DistanceSquaredTo(near) < (kind.Block > 0 || stand.Tall > .7f ? 15 * 15 : 2.2f * 2.2f))) continue;
                var size = Mathf.Lerp(kind.Least, kind.Most, Dice(4)); var ground = ClassicCountryMap.Ground(at); var height = _map.HeightAt(at);
                // Something wide sits as low as the lowest ground under it.
                if (kind.Block >= 2) for (var side = 0; side < 16; side++) height = Math.Min(height, _map.HeightAt(at + Vector2.FromAngle(side % 8 * Mathf.Tau / 8) * stand.Half * size * (side < 8 ? .45f : .85f) / ClassicCountryMap.Metres));
                // Over the brow of a bank one half of a tuft would stand in the air: it sits as deep as that, or not there at all.
                if (kind.Block < 2)
                {
                    var wide = Math.Min(stand.Half * size, 1.6f) * (kind.Upright ? .35f : .8f) / ClassicCountryMap.Metres; float hangs = 0;
                    for (var side = 0; side < 4; side++)
                    {
                        var way = Vector2.FromAngle(side * Mathf.Pi / 4) * wide; float one = _map.HeightAt(at + way) - height, other = _map.HeightAt(at - way) - height;
                        hangs = Math.Min(hangs, kind.Upright ? Math.Min(one, other) : (one + other) / 2);
                    }
                    if (hangs < -.5f) continue; height += hangs;
                }
                // A cliff reaches from below the foot of the fall to a little over its brow.
                if (kind.Where == Ground.Cliff) height = _map.HeightAt(at) - stand.Tall * size * .62f;
                var stands = new Basis(Vector3.Up, turn);
                // No rock hangs in the air: its underside is in the ground all the way across, or it is not there.
                if (kind.Block > 0 && kind.Model.Contains("rocks/"))
                {
                    var under = float.PositiveInfinity;
                    for (var across = -2; across <= 2; across++)
                        for (var along = -2; along <= 2; along++)
                        {
                            var foot = stands * (stand.Box.GetCenter() + new Vector3(stand.Box.Size.X * across * .21f, 0, stand.Box.Size.Z * along * .21f)) * size;
                            under = Math.Min(under, _map.HeightAt(ClassicCountryMap.Map(ground + new Vector2(foot.X, foot.Z))));
                        }
                    var low = height + stand.Box.Position.Y * size - under + .15f * size; if (low > stand.Box.Size.Y * size * .45f) continue; if (low > 0) height -= low;
                    if (height + stand.Box.End.Y * size < _map.HeightAt(at) + .2f) continue;
                }
                if (!kind.Upright && kind.Block < 5)
                {
                    float east = (_map.HeightAt(at + Vector2.Right * .5f) - _map.HeightAt(at - Vector2.Right * .5f)) / ClassicCountryMap.Metres, south = (_map.HeightAt(at + Vector2.Down * .5f) - _map.HeightAt(at - Vector2.Down * .5f)) / ClassicCountryMap.Metres;
                    var up = new Vector3(-east * ClassicCountryMap.East.X - south * ClassicCountryMap.South.X, 1, -east * ClassicCountryMap.East.Y - south * ClassicCountryMap.South.Y).Normalized();
                    if (up.Y < .9999f) stands = new Basis(Vector3.Up.Cross(up).Normalized(), Vector3.Up.AngleTo(up)) * stands;
                }
                var whole = new Transform3D(stands.Scaled(Vector3.One * size), new(ground.X, height - kind.Sink * size * (kind.Where == Ground.Slope && !kind.Upright ? 4 : 1), ground.Y));
                var away = at.DistanceTo(middle) * ClassicCountryMap.Metres;
                // Where two forms meet both stand there; which of them is seen hangs on the eye alone.
                for (var ring = 0; ring < 3; ring++)
                {
                    var into = ring == 0 ? rows : ring == 1 ? beyond : faint; if (into.Length == 0) continue; var last = ring == 2 || (ring == 0 ? beyond : faint).Length == 0;
                    if (ring > 0 && away < (ring == 1 ? Near : Shaded) - Blend - stand.Slack || !last && away > (ring == 0 ? Near : Shaded) + stand.Slack) continue;
                    // Far off the ground is drawn with fewer corners and can lie lower than it is.
                    var lowered = ring == 2 ? new Vector3(0, Math.Min(0, _map.HeightAt(at, 4) - _map.HeightAt(at)), 0) : Vector3.Zero;
                    for (var part = 0; part < into.Length; part++)
                    {
                        var t = whole.Translated(lowered) * stand.Parts[part].At;
                        into[part].AddRange([t.Basis.X.X, t.Basis.Y.X, t.Basis.Z.X, t.Origin.X, t.Basis.X.Y, t.Basis.Y.Y, t.Basis.Z.Y, t.Origin.Y, t.Basis.X.Z, t.Basis.Y.Z, t.Basis.Z.Z, t.Origin.Z]);
                    }
                }
                if (kind.Block > 0) solid.Add((at, kind.Block * size));
            }
        return ([[.. rows.Select(row => row.ToArray())], [.. beyond.Select(row => row.ToArray())], [.. faint.Select(row => row.ToArray())]], solid);
        float Way(int index) => _map.Road[Math.Clamp(index, 0, _map.Road.Length - 1)];
    }
}
