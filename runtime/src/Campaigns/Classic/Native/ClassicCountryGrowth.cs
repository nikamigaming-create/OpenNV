using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// What stands about in the land: brush, trees, boulders, and beside the roads the wrecks, poles and ruins of the old world.
/// Where each thing stands follows from its spot alone, so it is there again on the way back.
/// </summary>
internal sealed partial class ClassicCountryGrowth : Node3D
{
    private enum Ground { Open, Slope, Side, Ruin }
    private sealed record Kind(string Model, Ground Where, float Reach, float Every, float Least, float Most, float Block, bool Upright = false, float Sink = .05f, float Turn = -1);
    // Every: one chance in each square of so many metres. Block: the radius nobody walks through, for its full size.
    private static readonly Kind[] Kinds =
    [
        .. Many(Ground.Open, 78, .95f, .8f, 1.35f, 0, "landscape/grass/grasswasteland01", "landscape/grass/grasswasteland03", "landscape/grass/grasswasteland05", "landscape/grass/grasswasteland07"),
        .. Many(Ground.Open, 270, 7.5f, .7f, 1.4f, 0, "landscape/plants/nvsagebrush", "landscape/plants/nvfalsespireaplant", "landscape/trees/yuccaanv", "landscape/trees/yuccabnv", "landscape/trees/yuccacnv"),
        .. Many(Ground.Open, 750, 34, .75f, 1.25f, .35f, "landscape/trees/treejoshanv", "landscape/trees/treejoshbnv", "landscape/trees/treejoshcnv", "landscape/trees/treejoshdnv", "landscape/trees/nvhoneymesquitewithered"),
        .. Many(Ground.Open, 750, 75, .8f, 1.2f, .4f, "landscape/trees/treedead01", "landscape/trees/treedead03", "landscape/trees/nvsassafrasdead01", "landscape/trees/nvficusdead01"),
        .. Many(Ground.Slope, 750, 27, .7f, 1.15f, .45f, "landscape/trees/treewastelandevergreen03", "landscape/trees/treewastelandevergreen04"),
        .. Many(Ground.Open, 240, 13, .6f, 1.4f, 0, "landscape/rocks/pebblepilenv", "landscape/rocks/boulder/nvbouldersm"),
        .. Many(Ground.Slope, 900, 38, .5f, 1.1f, 2, "landscape/nv_rocks/nvn_rockcanyon01", "landscape/nv_rocks/nvn_rockcanyon03", "landscape/nv_rocks/nvn_rockcanyon07", "landscape/nv_rocks/nvn_rockcanyon12", "landscape/nv_rocks/nvn_rockcanyon14"),
        .. Many(Ground.Slope, 1500, 95, 1.2f, 1.9f, 5, "landscape/nv_rocks/nvn_rockcanyon11", "landscape/nv_rocks/nvn_rockcanyon17", "landscape/nv_rocks/nvn_rockcanyon07"),
        .. Many(Ground.Side, 600, 95, 1, 1, 1.5f, "vehicles/carhulk01", "vehicles/carhulk02", "vehicles/carhulk03", "vehicles/truckhulk01", "vehicles/car10hulk", "vehicles/motorcycle01hulk"),
        .. Many(Ground.Side, 900, 340, 1, 1, .6f, "clutter/billboards/billboard01cv1", "clutter/billboards/billboard05cv1", "clutter/billboards/billboardempty01a", "clutter/billboards/billboard08b"),
        .. Many(Ground.Ruin, 1100, 420, 1, 1, 5, "architecture/suburban/houseruined01", "architecture/suburban/houseruined02", "architecture/suburban/houseruined03", "vehicles/camper01", "vehicles/wreckage/bushulkbackstatic01"),
    ];
    private static Kind[] Many(Ground where, float reach, float every, float least, float most, float block, params string[] models) =>
        [.. models.Select(model => new Kind(model, where, reach, every * MathF.Sqrt(models.Length), least, most, block, where is Ground.Side or Ground.Ruin || model.Contains("/trees/"), where == Ground.Slope && model.Contains("rocks") ? .35f : .05f, where == Ground.Side && model.Contains("billboard") ? 0 : -1))];

    private sealed class Stand
    {
        internal required Kind Kind; internal required (Mesh Mesh, Transform3D At)[] Parts; internal required MultiMeshInstance3D[] Drawn; internal required int Seed; internal float Half;
        internal (int X, int Y) Centre = (int.MinValue, 0); internal Task<(float[][] Rows, List<(Vector2 At, float Reach)> Solid)>? Work; internal List<(Vector2 At, float Reach)> Solid = [];
    }

    private ClassicCountryMap _map = null!;
    private readonly List<Stand> _stands = [];
    private Vector2 _around;
    internal int Drawn => _stands.Sum(stand => stand.Drawn.Length == 0 ? 0 : stand.Drawn[0].Multimesh.InstanceCount);
    internal string Counts => string.Join(" ", _stands.Select(stand => $"{stand.Kind.Model.Split((char)47)[^1]}={stand.Drawn[0].Multimesh.InstanceCount}x{stand.Parts.Length}:{stand.Drawn[0].GetAabb().Size:f1}"));
    internal List<string> Missing { get; } = [];
    internal bool Settled => _stands.All(stand => stand.Work is null && stand.Centre.X != int.MinValue);

    internal void Configure(ClassicCountryMap map, ClassicOwnedWorldAssets assets)
    {
        Name = "ClassicCountryGrowth"; _map = map;
        for (var index = 0; index < Kinds.Length; index++)
        {
            var kind = Kinds[index]; (Mesh, Transform3D)[] parts;
            try { parts = assets.Parts("meshes/" + kind.Model + ".nif", kind.Model.Contains("/trees/") || kind.Model.Contains("/plants/") || kind.Model.Contains("/grass/")); }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException or InvalidOperationException) { Missing.Add(kind.Model + ": " + error.Message); continue; }
            var drawn = parts.Select(part => new MultiMeshInstance3D
            {
                Multimesh = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = part.Item1 },
                Layers = ClassicWorldPreview.PresentationLayer,
                CastShadow = kind.Reach < 100 ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On,
            }).ToArray();
            foreach (var node in drawn) AddChild(node);
            _stands.Add(new() { Kind = kind, Parts = parts, Drawn = drawn, Seed = index * 17 + 3, Half = parts.Select(part => part.Item2 * part.Item1.GetAabb()).Max(box => Math.Max(Math.Max(-box.Position.X, box.End.X), Math.Max(-box.Position.Z, box.End.Z))) });
        }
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
                stand.Work = null; var (rows, solid) = work.GetAwaiter().GetResult(); stand.Solid = solid;
                for (var part = 0; part < stand.Drawn.Length; part++)
                {
                    var many = stand.Drawn[part].Multimesh; many.InstanceCount = rows[part].Length / 12;
                    if (rows[part].Length != 0) many.Buffer = rows[part];
                }
            }
            var block = Math.Max(16, stand.Kind.Reach * .16f / ClassicCountryMap.Metres); var centre = ((int)MathF.Floor(_around.X / block), (int)MathF.Floor(_around.Y / block));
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
    private bool Taken(ClassicCountryPlace place, Vector2 at, Kind kind)
    {
        if (ClassicCountryMap.Outside(place, at) >= 5 + kind.Block) return false;
        // The bigger things would stand in the way of whoever walks there.
        return !_yards.TryGetValue(place, out var yard) || kind.Block > 1 || !yard.Grows(ClassicCountryMap.Ground(at) - ClassicCountryMap.Ground(place.At), kind.Block > 0);
    }

    private (float[][], List<(Vector2, float)>) Grow(Stand stand, Vector2 middle)
    {
        var kind = stand.Kind; var every = kind.Every / ClassicCountryMap.Metres; var reach = kind.Reach / ClassicCountryMap.Metres; var solid = new List<(Vector2, float)>();
        var rows = stand.Parts.Select(_ => new List<float>()).ToArray();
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
                    case Ground.Open: chance = road < 6 ? 0 : Mathf.SmoothStep(.38f, .62f, thick) * (1 - .55f * wild) * (slope > .5f ? .15f : 1); break;
                    case Ground.Slope: chance = road < 11 ? 0 : Mathf.SmoothStep(.35f, .7f, wild * .75f + slope * .7f) * Mathf.SmoothStep(.3f, .6f, thick) + (kind.Model.Contains("canyon01") ? .1f : 0); break;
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
                if (Dice(3) >= chance || _map.Places.Any(place => Taken(place, at, kind)) || _map.Clearing is { } here && Taken(here, at, kind)) continue;
                // Grass grows between the things people left; nothing bigger does.
                if (kind.Reach >= 100 && _map.Sites.Any(site => site.Far(at) < site.Recipe.Clear + 1 + kind.Block)) continue;
                var size = Mathf.Lerp(kind.Least, kind.Most, Dice(4)); var ground = ClassicCountryMap.Ground(at); var height = _map.HeightAt(at);
                // Something wide sits as low as the lowest ground under it.
                if (kind.Block >= 2) for (var side = 0; side < 16; side++) height = Math.Min(height, _map.HeightAt(at + Vector2.FromAngle(side % 8 * Mathf.Tau / 8) * stand.Half * size * (side < 8 ? .45f : .85f) / ClassicCountryMap.Metres));
                var stands = new Basis(Vector3.Up, turn);
                if (!kind.Upright && kind.Block < 5)
                {
                    float east = (_map.HeightAt(at + Vector2.Right * .5f) - _map.HeightAt(at - Vector2.Right * .5f)) / ClassicCountryMap.Metres, south = (_map.HeightAt(at + Vector2.Down * .5f) - _map.HeightAt(at - Vector2.Down * .5f)) / ClassicCountryMap.Metres;
                    var up = new Vector3(-east * ClassicCountryMap.East.X - south * ClassicCountryMap.South.X, 1, -east * ClassicCountryMap.East.Y - south * ClassicCountryMap.South.Y).Normalized();
                    if (up.Y < .9999f) stands = new Basis(Vector3.Up.Cross(up).Normalized(), Vector3.Up.AngleTo(up)) * stands;
                }
                var whole = new Transform3D(stands.Scaled(Vector3.One * size), new(ground.X, height - kind.Sink * size * (kind.Where == Ground.Slope && !kind.Upright ? 4 : 1), ground.Y));
                for (var part = 0; part < rows.Length; part++)
                {
                    var t = whole * stand.Parts[part].At;
                    rows[part].AddRange([t.Basis.X.X, t.Basis.Y.X, t.Basis.Z.X, t.Origin.X, t.Basis.X.Y, t.Basis.Y.Y, t.Basis.Z.Y, t.Origin.Y, t.Basis.X.Z, t.Basis.Y.Z, t.Basis.Z.Z, t.Origin.Z]);
                }
                if (kind.Block > 0) solid.Add((at, kind.Block * size));
            }
        return ([.. rows.Select(row => row.ToArray())], solid);
        float Way(int index) => _map.Road[Math.Clamp(index, 0, _map.Road.Length - 1)];
    }
}
