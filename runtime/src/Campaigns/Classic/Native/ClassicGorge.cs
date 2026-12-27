using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicGorgeBinding(string PaintedFloor, string DeepFloor, float Depth, string Rock, string RockNormal, string Bed, string BedNormal, string Bridge, string BridgeWood, string BridgeRope, float BridgeSag, string[] Boulders);

/// <summary>
/// A chasm that was painted on the floor, cut into the ground for real: two sheer rock faces with ledges and rubble, a bed far
/// below, and a hanging bridge where people walked across the picture. It narrows and closes past the painted part.
/// Where one can walk stays as it was.
/// </summary>
internal sealed class ClassicGorge
{
    private const float Step = .5f, Closing = 52, Ledge = .55f;
    private static readonly float Left = Fo1HexMath.FloorPatchCenter(9999).X - Fo1HexMath.ColumnSpacingMeters, Front = Fo1HexMath.FloorPatchCenter(0).Z - 1;
    private static readonly int Across = (int)MathF.Ceiling((Fo1HexMath.FloorPatchCenter(0).X + Fo1HexMath.ColumnSpacingMeters - Left) / Step) + 1;
    private readonly float[] _near = new float[Across], _far = new float[Across];
    private readonly FastNoiseLite _noise = new() { Seed = 77, Frequency = .11f, FractalOctaves = 4 };
    private int _first = int.MaxValue, _last = -1;

    /// <summary>The part of the ground the bridge covers.</summary>
    internal Rect2 Bridge { get; private set; }
    internal Node3D? Landform { get; private set; }
    internal Node3D? Span { get; private set; }
    internal ImageTexture Mask { get; private set; } = null!;
    internal static Vector2 Origin => new(Left, Front);
    internal const int MaskSide = 1024;
    internal const float MaskWidth = 204.8f;

    private static float Column(float x) => (x - Left) / Step;
    private (float Near, float Far)? Edges(float x)
    {
        var at = Column(x);
        var low = (int)MathF.Floor(at);
        if (low < _first || low + 1 > _last) return null;
        return (Mathf.Lerp(_near[low], _near[low + 1], at - low), Mathf.Lerp(_far[low], _far[low + 1], at - low));
    }

    /// <summary>How far into the chasm a spot lies, in metres; negative on firm ground.</summary>
    internal float Inside(Vector3 spot) => Edges(spot.X) is { } edge ? Math.Min(spot.Z - edge.Near, edge.Far - spot.Z) : -99;
    private float _sag;
    /// <summary>How far the bridge hangs down under a spot.</summary>
    internal float Sag(Vector3 spot)
    {
        if (!Bridge.HasPoint(new(spot.X, spot.Z))) return 0;
        var share = (spot.Z - Bridge.GetCenter().Y) / (Bridge.Size.Y / 2);
        return _sag * (1 - share * share);
    }
    /// <summary>What was painted here to look like rock, rope or rail.</summary>
    internal bool Covers(Vector3 spot) => Inside(spot) > -.4f || Bridge.Size.X > 0 && Bridge.Grow(1.6f).HasPoint(new(spot.X, spot.Z));
    internal bool Open(Vector3 spot) => Inside(spot) > 0 && !Bridge.HasPoint(new(spot.X, spot.Z));

    internal static ClassicGorge? Find(ClassicGorgeBinding? binding, int[] tiles, IReadOnlyList<string> names, ClassicArtCache art, ClassicMapNavigation ways, bool profileOnly = false)
    {
        if (binding is null) return null;
        bool Named(int id, string pattern) => id != 1 && id < names.Count && Regex.IsMatch(names[id], pattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
        var painted = tiles.Distinct().Where(id => Named(id, binding.PaintedFloor)).ToHashSet();
        if (painted.Count == 0) return null;
        var deep = tiles.Distinct().Where(id => Named(id, binding.DeepFloor)).ToHashSet();
        const int width = 100;
        var gorge = new HashSet<int>();
        var open = new Queue<int>(Enumerable.Range(0, tiles.Length).Where(index => painted.Contains(tiles[index])));
        while (open.TryDequeue(out var cell))
        {
            if (!gorge.Add(cell)) continue;
            // A marked edge may run through the deep part.
            foreach (var step in new[] { 1, -1, width, -width })
                for (var far = 1; far <= 3; far++)
                {
                    var next = cell + step * far;
                    if (next < 0 || next >= tiles.Length || Math.Abs(step) == 1 && next / width != cell / width) break;
                    if (!deep.Contains(tiles[next])) continue;
                    if (far > 1 && step != 1 && step != -1) break;
                    for (var between = 1; between <= far; between++) open.Enqueue(cell + step * between);
                    break;
                }
        }
        var result = new ClassicGorge();
        var half = Fo1HexMath.ColumnSpacingMeters;
        // The painted depth is purple; what is only deep is known by its tile.
        var holes = new List<Vector3>();
        foreach (var kind in gorge.GroupBy(index => tiles[index]))
        {
            const int pixels = 12;
            using var image = painted.Contains(kind.Key) ? art.FloorImage("art/tiles/" + names[kind.Key], pixels) : null;
            foreach (var index in kind)
                for (var u = 0; u < pixels; u++)
                    for (var v = 0; v < pixels; v++)
                    {
                        if (image is not null && image.GetPixel(u, v) is var color && !(color.R > color.G * 1.55f && color.B > color.G * 1.5f)) continue;
                        holes.Add(Fo1HexMath.FloorPatchCenter(index) + new Vector3(half - 2 * half * (u + .5f) / pixels, 0, -1 + 2 * (v + .5f) / pixels));
                    }
        }
        if (holes.Count == 0) return null;
        var reached = new HashSet<int>();
        var pending = new Queue<int>(ways.FloorBacked.Where(tile => ways.Walkable.Contains(tile) && !gorge.Contains(ClassicHexGrid.FloorIndex(tile))));
        var sunk = holes.Select(spot => Fo1HexMath.NearestTile(spot)).ToHashSet();
        while (pending.TryDequeue(out var tile))
        {
            if (sunk.Contains(tile) || !reached.Add(tile)) continue;
            foreach (var next in Fo1HexMath.Neighbors(tile)) if (ways.Walkable.Contains(next)) pending.Enqueue(next);
        }
        // Somebody walking with the deep on both sides is on the bridge.
        var bins = holes.ToLookup(spot => ((int)MathF.Floor(spot.X), (int)MathF.Floor(spot.Z)));
        bool Deep(Vector3 at, int way) => Enumerable.Range(1, 5).Any(far => bins[((int)MathF.Floor(at.X + way * far), (int)MathF.Floor(at.Z))].Any());
        var crossing = reached.Select(tile => (Tile: tile, At: Fo1HexMath.Center(tile))).Where(row => gorge.Contains(ClassicHexGrid.FloorIndex(row.Tile)) && Deep(row.At, 1) && Deep(row.At, -1)).ToArray();
        var ground = reached.Except(crossing.Select(row => row.Tile)).Select(Fo1HexMath.Center).Concat(Enumerable.Range(0, tiles.Length).Where(index => tiles[index] != 1 && !gorge.Contains(index)).Select(Fo1HexMath.FloorPatchCenter)).ToArray();
        float? Mid(float x)
        {
            var here = holes.Where(spot => Math.Abs(spot.X - x) < 1.2f).ToArray();
            return here.Length == 0 ? null : (here.Min(spot => spot.Z) + here.Max(spot => spot.Z)) / 2;
        }
        float?[] near = new float?[Across], far_ = new float?[Across];
        for (var column = 0; column < Across; column++)
        {
            var x = Left + column * Step;
            if (Mid(x) is not { } middle) continue;
            var here = holes.Where(spot => Math.Abs(spot.X - x) < .8f).ToArray();
            if (here.Length == 0) continue;
            var before = ground.Where(spot => Math.Abs(spot.X - x) < 1.1f && spot.Z < middle).Select(spot => spot.Z).DefaultIfEmpty(float.NaN).Max();
            var after = ground.Where(spot => Math.Abs(spot.X - x) < 1.1f && spot.Z >= middle).Select(spot => spot.Z).DefaultIfEmpty(float.NaN).Min();
            // The rock face was painted below the far edge: the edge itself is halfway up it.
            var top = here.Min(spot => spot.Z);
            var bottom = here.Max(spot => spot.Z);
            if (!float.IsNaN(before) && top - before < 9) near[column] = Math.Max(before + .75f, (before + .75f + top) / 2);
            if (!float.IsNaN(after) && after - bottom < 9) far_[column] = Math.Min(after - .75f, (after - .75f + bottom) / 2);
        }
        void Settle(float?[] raw, float[] edge)
        {
            var known = Enumerable.Range(0, Across).Where(at => raw[at] is not null).ToArray();
            for (var at = 0; at < Across; at++)
            {
                var close = known.OrderBy(other => Math.Abs(other - at)).Take(5).ToArray();
                var away = Math.Abs(close[0] - at) * Step;
                edge[at] = close.Average(other => raw[other]!.Value) + (away < 1 ? 0 : (float)(result._noise.GetNoise2D(at * Step * .45f, edge == result._near ? 0 : 90) * Math.Min(away, 9) * .55f));
            }
        }
        if (near.All(value => value is null) || far_.All(value => value is null)) return null;
        Settle(near, result._near);
        Settle(far_, result._far);
        int from = Array.FindIndex(near, value => value is not null), to = Array.FindLastIndex(near, value => value is not null);
        from = Math.Min(from, Array.FindIndex(far_, value => value is not null));
        to = Math.Max(to, Array.FindLastIndex(far_, value => value is not null));
        for (var at = 0; at < Across; at++)
        {
            var past = Math.Max(0, Math.Max(from - at, at - to)) * Step;
            float room = (at < from ? from : Across - 1 - to) * Step - 6;
            var closing = Math.Min(Closing, room);
            var share = Math.Clamp(1 - past / closing, 0, 1);
            var middle = (result._near[at] + result._far[at]) / 2 + MathF.Sin(past * .06f) * past * .16f;
            var wide = (result._far[at] - result._near[at]) / 2 * MathF.Pow(share, .75f);
            result._near[at] = middle - wide;
            result._far[at] = middle + wide;
            if (wide > .05f)
            {
                result._first = Math.Min(result._first, at);
                result._last = Math.Max(result._last, at);
            }
        }
        // Firm ground stays firm wherever somebody can stand.
        foreach (var spot in ground)
            for (var at = (int)Column(spot.X - 1); at <= (int)Column(spot.X + 1) + 1; at++)
            {
                if (at < from || at > to || at < 0 || at >= Across) continue;
                var middle = (result._near[at] + result._far[at]) / 2;
                if (spot.Z < middle) result._near[at] = Math.Max(result._near[at], Math.Min(spot.Z + .62f, middle)); else result._far[at] = Math.Min(result._far[at], Math.Max(spot.Z - .62f, middle));
            }
        if (crossing.Length != 0)
        {
            var row = crossing.GroupBy(tile => MathF.Round(tile.At.X, 2)).Where(line => line.Count() > 5).Select(line => line.Key).ToArray();
            if (row.Length == 0) row = [crossing.Average(tile => tile.At.X)];
            float low = row.Min() - .62f, high = row.Max() + .62f;
            var middle = (int)Column((low + high) / 2);
            var start = Enumerable.Range(-3, 7).Min(off => result._near[Math.Clamp(middle + off, 0, Across - 1)]);
            var end = Enumerable.Range(-3, 7).Max(off => result._far[Math.Clamp(middle + off, 0, Across - 1)]);
            result.Bridge = new(low, start - .5f, high - low, end - start + 1);
        }
        if (profileOnly) return result;
        for (var index = 0; index < tiles.Length; index++) if (gorge.Contains(index)) tiles[index] = 1;
        GD.Print($"OPENNV_CLASSIC_GORGE squares={gorge.Count} columns={result._first}..{result._last} bridge={result.Bridge} crossing={crossing.Length}");
        using var mask = Image.CreateEmpty(MaskSide, MaskSide, false, Image.Format.L8);
        for (var x = 0; x < MaskSide; x++)
            for (var y = 0; y < MaskSide; y++)
            {
                var inside = result.Inside(new(Left + (x + .5f) * MaskWidth / MaskSide, 0, Front + (y + .5f) * MaskWidth / MaskSide));
                if (inside < -1) continue;
                var value = Math.Clamp(.5f + inside * .8f, 0, 1);
                mask.SetPixel(x, y, new(value, value, value));
            }
        result.Mask = NativeHold.Keep(ImageTexture.CreateFromImage(mask));
        return result;
    }

    // How a rock face goes down: how far in, how deep. Sheer, with two ledges and a heap of rubble at its foot.
    private static readonly Vector2[] Profile = [new(-1.15f, .0f), new(-.35f, .0f), new(.05f, .0f), new(.3f, .05f), new(.45f, .16f), new(.95f, .185f), new(1.2f, .36f), new(1.45f, .52f), new(2.5f, .555f), new(2.8f, .74f), new(3.5f, .84f), new(5.6f, .93f), new(8.2f, 1)];
    private static Vector2 Down(float share)
    {
        var at = share * (Profile.Length - 1);
        var low = Math.Min((int)at, Profile.Length - 2);
        return Profile[low].Lerp(Profile[low + 1], at - low);
    }

    internal void Build(Node3D parent, ClassicOwnedWorldAssets assets, ClassicGorgeBinding binding, Vector3 soil)
    {
        const int rows = 60, bed = 14;
        const float along = .4f;
        float from = Left + _first * Step + .02f, to = Left + _last * Step - .02f;
        var columns = (int)((to - from) / along) + 1;
        var spots = new Vector3[columns, 2 * rows + bed];
        for (var column = 0; column < columns; column++)
        {
            var x = Math.Min(from + column * along, to);
            var (near, far) = Edges(x)!.Value;
            var wide = (far - near) / 2;
            var squeeze = Math.Min(1, wide / 9.2f);
            var depth = binding.Depth * MathF.Pow(squeeze, .8f);
            for (var side = 0; side < 2; side++)
                for (var row = 0; row < rows; row++)
                {
                    var spot = Down(row / (rows - 1f));
                    var way = side == 0 ? 1 : -1;
                    var edge = side == 0 ? near : far;
                    var y = spot.X < .05f ? -.13f + .19f * MathF.Sin(Math.Clamp((spot.X + 1.15f) / 1.2f, 0, 1) * Mathf.Pi * .62f) : .04f - spot.Y * depth;
                    // Cracks and bulges, more of them further down. The edge itself stays where it is.
                    var free = Math.Clamp((spot.X - .05f) / .5f, 0, 1);
                    var rough = _noise.GetNoise3D(x * 1.1f, y * .8f, edge + way * 3) * 2.1f + _noise.GetNoise3D(x * 4.3f, y * 3.1f, side * 40) * .55f;
                    var pillar = MathF.Abs(_noise.GetNoise2D(x * 2.4f, side * 71 + y * .12f)) * 1.7f;
                    var into = spot.X * (spot.X > 0 ? squeeze : 1) + free * squeeze * (rough + pillar * .8f - .2f);
                    into = Math.Min(into, wide * .93f);
                    if (free > 0) into = Math.Max(into, -.15f - .5f * free);
                    spots[column, side == 0 ? row : 2 * rows + bed - 1 - row] = new(x, y + free * _noise.GetNoise3D(x * 3, y * 2, side * 9) * .5f * squeeze, edge + way * into);
                }
            Vector3 first = spots[column, rows - 1], last = spots[column, rows + bed];
            for (var row = 0; row < bed; row++)
            {
                var share = (row + 1f) / (bed + 1);
                var at = first.Lerp(last, share);
                at.Y -= MathF.Sin(share * Mathf.Pi) * 1.1f * squeeze - _noise.GetNoise2D(at.X * 2, at.Z * 2) * .8f * squeeze;
                spots[column, rows + row] = at;
            }
        }
        var tool = new SurfaceTool();
        tool.Begin(Mesh.PrimitiveType.Triangles);
        var all = 2 * rows + bed;
        for (var column = 0; column < columns; column++) for (var row = 0; row < all; row++)
        {
            tool.SetSmoothGroup(0);
            tool.AddVertex(spots[column, row]);
        }
        for (var column = 0; column + 1 < columns; column++)
            for (var row = 0; row + 1 < all; row++)
            {
                int a = column * all + row, b = a + 1, c = a + all, d = c + 1;
                foreach (var corner in new[] { a, c, b, b, c, d }) tool.AddIndex(corner);
            }
        tool.GenerateNormals();
        var look = NativeHold.Keep(new ShaderMaterial { Shader = Look });
        look.SetShaderParameter("rock", assets.Texture(binding.Rock));
        look.SetShaderParameter("rock_n", assets.Texture(binding.RockNormal));
        look.SetShaderParameter("bed", assets.Texture(binding.Bed));
        look.SetShaderParameter("bed_n", assets.Texture(binding.BedNormal));
        look.SetShaderParameter("depth", binding.Depth);
        look.SetShaderParameter("soil", soil);
        tool.SetMaterial(look);
        _sag = binding.BridgeSag;
        var root = new Node3D { Name = "Gorge" };
        parent.AddChild(root);
        Landform = root;
        root.AddChild(new MeshInstance3D { Name = "Rock", Mesh = NativeHold.Keep(NativeHold.Keep(tool).Commit()), Layers = ClassicWorldPreview.ModelLayer });
        // Fallen rocks along the edges, on the ledges and all over the bed.
        var random = new RandomNumberGenerator { Seed = 4711 };
        var stones = binding.Boulders.Select(model => ClassicRockShell.Close(assets.Parts(model, false))).Where(parts => parts.Length != 0).ToArray();
        void Drop(Vector3 at, float size)
        {
            var parts = stones[random.RandiRange(0, stones.Length - 1)];
            var bounds = parts.Select(part => part.At * part.Mesh.GetAabb()).Aggregate((one, other) => one.Merge(other));
            var scale = size / Math.Max(.05f, Math.Max(bounds.Size.X, bounds.Size.Z));
            var turned = new Basis(Vector3.Up, random.Randf() * Mathf.Tau) * new Basis(Vector3.Right, random.RandfRange(-.35f, .35f)) * Basis.FromScale(Vector3.One * scale);
            var middle = bounds.GetCenter();
            foreach (var (mesh, place) in parts) root.AddChild(new MeshInstance3D { Mesh = mesh, MaterialOverride = look, Transform = new Transform3D(turned, at - turned * middle) * place, Layers = ClassicWorldPreview.ModelLayer });
        }
        if (stones.Length != 0)
            for (var column = 4; column < columns - 4; column++)
            {
                var wide = Math.Min(1, (Edges(spots[column, 0].X)!.Value.Far - Edges(spots[column, 0].X)!.Value.Near) / 18);
                foreach (var side in new[] { 0, 1 })
                {
                    int At(int row) => side == 0 ? row : all - 1 - row;
                    var x = spots[column, 0].X;
                    var bridged = Bridge.Size.X > 0 && x > Bridge.Position.X - 1.3f && x < Bridge.End.X + 1.3f;
                    if (!bridged && random.Randf() < .16f) Drop(spots[column, At(random.RandiRange(9, 13))] + Vector3.Down * .1f, random.RandfRange(.5f, 1.5f) * wide);
                    if (random.Randf() < .14f) Drop(spots[column, At(random.RandiRange(37, 41))], random.RandfRange(.8f, 2.2f) * wide);
                    if (random.Randf() < .55f) Drop(spots[column, At(random.RandiRange(49, 59))], random.RandfRange(.7f, 3.1f) * wide);
                }
                if (random.Randf() < .3f) Drop(spots[column, rows + random.RandiRange(1, bed - 2)], random.RandfRange(.4f, 1.8f) * wide);
            }
        if (Bridge.Size.X > 0 && ResourceLoader.Exists(binding.Bridge))
        {
            var bridge = NativeHold.Keep(ResourceLoader.Load<PackedScene>(binding.Bridge)).Instantiate<Node3D>();
            bridge.Name = "Bridge";
            root.AddChild(bridge);
            Span = bridge;
            bridge.Position = new(Bridge.GetCenter().X, 0, Bridge.GetCenter().Y);
            foreach (var mesh in bridge.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
            {
                mesh.Layers = ClassicWorldPreview.ModelLayer;
                for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
                {
                    var wood = mesh.Mesh.SurfaceGetMaterial(surface)?.ResourceName.Contains("wood") == true;
                    mesh.SetSurfaceOverrideMaterial(surface, NativeHold.Keep(new StandardMaterial3D
                    {
                        AlbedoTexture = assets.Texture(wood ? binding.BridgeWood : binding.BridgeRope),
                        NormalEnabled = true,
                        NormalTexture = assets.Texture((wood ? binding.BridgeWood : binding.BridgeRope).Replace(".dds", "_n.dds")),
                        NormalScale = .8f,
                        Uv1Scale = wood ? new(.75f, 1.6f, 1) : new(2.4f, 5, 1),
                        VertexColorUseAsAlbedo = true,
                        AlbedoColor = wood ? new("c79a6c") : new("d8bf94"),
                        Roughness = .93f,
                        MetallicSpecular = .2f,
                        TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic
                    }));
                }
            }
        }
    }

    private static readonly Shader Look = new()
    {
        Code = """
        shader_type spatial;
        render_mode cull_disabled;
        uniform sampler2D rock : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D rock_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D bed : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D bed_n : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform float depth;
        uniform vec3 soil;
        varying vec3 place;
        varying vec3 lie;
        void vertex() { place = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz; lie = normalize(mat3(MODEL_MATRIX) * NORMAL); }
        void fragment() {
            vec3 up = normalize(lie); vec3 side = pow(abs(up), vec3(5.)); side /= side.x + side.y + side.z;
            vec3 p = place / 3.4, q = place.yzx / 9.1;
            vec3 stone = texture(rock, p.zy).rgb * side.x + texture(rock, p.xz).rgb * side.y + texture(rock, p.xy).rgb * side.z;
            float broad = dot(texture(rock, q.yx).rgb * side.x + texture(rock, q.zy).rgb * side.y + texture(rock, q.zx).rgb * side.z, vec3(.4));
            float band = .5 + .5 * sin(place.y * 1.35 + broad * 9. + place.x * .05); float low = clamp(-place.y / depth, 0., 1.);
            stone *= (.62 + broad * 1.6) * mix(vec3(.9, .82, .76), vec3(1.16, .98, .82), band);
            vec3 dirt = texture(bed, place.xz / 3.9).rgb; float flat_ = smoothstep(.62, .86, abs(up.y) + (broad - .3) * .3);
            vec3 rim = soil * (.5 + dot(dirt, vec3(.3, .59, .11)) * 3.6); vec3 ground = mix(rim, dirt * 1.05, smoothstep(.0, .12, low));
            ALBEDO = mix(stone, ground, flat_); vec3 n = texture(rock_n, p.zy).rgb * side.x + texture(rock_n, p.xz).rgb * side.y + texture(rock_n, p.xy).rgb * side.z;
            vec3 bump = mix(n, texture(bed_n, place.xz / 3.9).rgb, flat_) * 2. - 1.;
            NORMAL = normalize((VIEW_MATRIX * vec4(normalize(up + vec3(bump.x * side.y + bump.y * side.x + bump.x * side.z, bump.y * (side.x + side.z) * .6, bump.y * side.y + bump.x * side.x) * .8), 0.)).xyz);
            ROUGHNESS = .95; SPECULAR = .16; AO = mix(1., .42, smoothstep(.0, .9, low)); AO_LIGHT_AFFECT = .35;
        }
        """
    };
}
