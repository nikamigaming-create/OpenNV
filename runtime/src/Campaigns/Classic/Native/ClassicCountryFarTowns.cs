using System.Text.RegularExpressions;
using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Every town of the land in a lighter form that is there from the first moment: the very walls the whole town is built of, on
/// the same lines and as high, with their windows, doors and signs on one small sheet, under roofs of the town's own tiles.
/// Where the whole town is raised the light form dissolves over it, and it is back before the whole town goes, so that no
/// town ever comes out of nothing or changes its shape on the way there.
/// </summary>
internal sealed partial class ClassicCountryFarTowns : Node3D
{
    private sealed class Town
    {
        internal required Node3D Drawn;
        internal required ShaderMaterial Surface;
        internal float Shown = 1;
    }
    private const float Seconds = 1.2f;
    // A slice of a picture farther than this from the first one belongs to something else, near and far alike.
    private const float LongestPicture = 19.5f;
    private readonly Dictionary<ClassicCountryPlace, Town> _towns = [];
    internal int Count => _towns.Count;
    internal int Corners { get; private set; }

    private static readonly Lazy<Shader> Program = new(() => new Shader
    {
        Code = """
            shader_type spatial;
            render_mode cull_disabled;
            uniform sampler2D sheet : source_color, filter_linear_mipmap, repeat_disable;
            uniform float shown = 1.;
            varying vec2 ground;
            float speck(vec2 at) { return fract(sin(dot(at, vec2(12.9898, 78.233))) * 43758.5453); }
            float drift(vec2 at) {
                vec2 cell = floor(at); vec2 way = smoothstep(0., 1., at - cell);
                return mix(mix(speck(cell), speck(cell + vec2(1, 0)), way.x), mix(speck(cell + vec2(0, 1)), speck(cell + vec2(1)), way.x), way.y);
            }
            void vertex() { ground = VERTEX.xz; }
            void fragment() {
                // Paving with open ground beside it runs out under the sand.
                float sand = drift(ground * .7) * .5 + drift(ground * 2.3) * .3 + drift(ground * 7.) * .2;
                if (COLOR.r > 0. && COLOR.r * 1.3 + (sand - .5) * 1.5 > .75) discard;
                float grain = fract(52.9829189 * fract(dot(floor(FRAGCOORD.xy), vec2(.06711056, .00583715))));
                if (grain >= shown) discard;
                vec4 paint = texture(sheet, UV);
                if (paint.a < .4) discard;
                // Two centuries of sun have bleached what is paved, and the wind keeps leaving dust on it.
                float dust = COLOR.g * (.16 + .5 * smoothstep(.42, .72, drift(ground * .13) * .6 + sand * .4));
                ALBEDO = mix(paint.rgb + COLOR.g * .035, vec3(.27, .205, .14), dust); ROUGHNESS = .95; SPECULAR = .2;
            }
            """
    });

    /// <summary>One roof: the squares it covers with the picture on each, and how high it lies.</summary>
    private sealed record Roof(Dictionary<int, string> Squares, float Height);

    /// <summary>A picture among the walls that stands for a model, such as the wrecked lorries of a junkyard.</summary>
    private sealed record Wreck(string Picture, Fallout1NativeFrmFrame Frame, int Turn, int Pid, Vector3 At);

    /// <summary>One town laid out: its corners, where on the sheet each takes its paint, how much open ground lies beside each and whether it is paved, the sheet itself, and its roofs.</summary>
    private sealed record Form(Vector3[] At, Vector3[] Out, Vector2[] Paint, Color[] Sand, int[] Order, Image Sheet, Roof[] Roofs, Wreck[] Wrecks, ClassicLandmark[] Landmarks);

    /// <summary>What the pictures of the floors are, by their numbers: laid by somebody, meant for a room, or the depth of a gorge.</summary>
    private sealed record Floors(bool[] Paved, bool[] Indoors, bool[] Painted, bool[] Deep)
    {
        internal static Floors Of(IReadOnlyList<string> names, ClassicOwnedWorldAssets assets)
        {
            var grounds = names.Select((name, id) => id == 1 ? null : assets.GroundBinding(name)).ToArray();
            bool[] Named(string? pattern) => [.. names.Select((name, id) => pattern is not null && id != 1 && Regex.IsMatch(name, pattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant))];
            return new(
                [.. grounds.Select(ground => ground is { Wild: false })],
                [.. grounds.Select(ground => ground is { Enclosed: true })],
                Named(assets.Recipe.Gorge?.PaintedFloor),
                Named(assets.Recipe.Gorge?.DeepFloor));
        }

        /// <summary>
        /// The squares of a map with a floor on them. The original draws a line of carpet round what it shows of a map, and
        /// paints the depth of a gorge in purple; the whole town has neither, so they are not floors here either.
        /// </summary>
        internal bool[] Laid(uint[] tiles)
        {
            var floors = tiles.Select(tile => (int)(tile & 0xfff)).ToArray();
            var gorge = floors.Any(id => Is(Painted, id));
            bool Roofed(int square) => square >= 0 && square < tiles.Length && ((tiles[square] >> 16) & 0xfff) != 1;
            bool Sheltered(int square) => new[] { 0, 1, -1, Fo1HexMath.FloorWidth, -Fo1HexMath.FloorWidth }.Any(step => Roofed(square + step));
            return [.. floors.Select((id, square) =>
                Is(Paved, id) &&
                !(gorge && (Is(Painted, id) || Is(Deep, id))) &&
                (!Is(Indoors, id) || Sheltered(square)))];
        }

        private static bool Is(bool[] kind, int id) => id < kind.Length && kind[id];
    }

    internal void Configure(ClassicCountryMap map, ClassicMapCatalog catalog, ClassicArtCache art, ClassicOwnedWorldAssets assets)
    {
        Name = "FarTowns";
        var towns = map.Places.Where(place => !place.Under && !place.AtSea).ToArray();
        var made = new Form?[towns.Length];
        var names = Fallout1NativeLists.Read(art.Read("art/tiles/tiles.lst"));
        var policy = ClassicWorldPreview.ReadPolicy();
        var floors = Floors.Of(names, assets);
        // The pictures of the walls go through the renderer, which has to keep answering meanwhile.
        var work = Task.Run(() => Parallel.For(0, towns.Length, new ParallelOptions { MaxDegreeOfParallelism = 8 }, () => new ClassicArtCache(path => catalog.Read(path, out _)), (index, _, own) =>
        {
            try { made[index] = Shape(catalog, own, names, floors, towns[index], policy); }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException)
            {
                Console.WriteLine($"OPENNV_CLASSIC_FAR_FORM_MISSING {towns[index].Name}: {error.Message}");
            }
            return own;
        }, _ => { }));
        while (!work.IsCompleted) RenderingServer.ForceSync();
        work.GetAwaiter().GetResult();
        for (var index = 0; index < towns.Length; index++)
        {
            if (made[index] is not { At.Length: > 0 } shape) continue;
            using var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = shape.At;
            arrays[(int)Mesh.ArrayType.Normal] = shape.Out;
            arrays[(int)Mesh.ArrayType.TexUV] = shape.Paint;
            arrays[(int)Mesh.ArrayType.Color] = shape.Sand;
            arrays[(int)Mesh.ArrayType.Index] = shape.Order;
            var mesh = NativeHold.Keep(new ArrayMesh());
            mesh.AddTriangles(arrays);
            var surface = NativeHold.Keep(new ShaderMaterial { Shader = Program.Value });
            surface.SetShaderParameter("sheet", NativeHold.Keep(ImageTexture.CreateFromImage(shape.Sheet)));
            mesh.SurfaceSetMaterial(0, surface);
            shape.Sheet.Dispose();
            var place = towns[index];
            var ground = ClassicCountryMap.Ground(place.At);
            Corners += shape.At.Length;
            var drawn = new MeshInstance3D { Name = "Far" + place.Area, Mesh = mesh, Position = new Vector3(ground.X, place.Level + .03f, ground.Y) - ClassicCountry.Middle, Layers = ClassicWorldPreview.PresentationLayer };
            AddChild(drawn);
            Furnish(drawn, shape.Roofs, ClassicRooftops.For(assets));
            foreach (var wreck in shape.Wrecks) Raise(drawn, wreck, assets, policy, catalog.Campaign);
            foreach (var landmark in shape.Landmarks) drawn.AddChild(landmark.Raise(assets, ClassicWorldPreview.PresentationLayer));
            _towns.Add(place, new() { Drawn = drawn, Surface = surface });
        }
    }

    // The very model the whole town has in the same place.
    private static void Raise(Node3D town, Wreck wreck, ClassicOwnedWorldAssets assets, ClassicBlockoutPolicy policy, string? campaign)
    {
        Node3D? model;
        try
        {
            model = assets.Prop(wreck.Picture, wreck.Frame, policy.PixelsPerMeter, wreck.Turn, wreck.Pid, campaign);
        }
        catch (Exception error) when (error is FileNotFoundException or InvalidDataException or NotSupportedException)
        {
            GD.Print($"OPENNV_CLASSIC_FAR_FORM_MISSING {town.Name}: {wreck.Picture}: {error.Message}");
            return;
        }
        if (model is null) return;
        model.Rotation = new(0, -wreck.Turn * Mathf.Pi / 3, 0);
        model.Position = wreck.At + ClassicSceneryPlacement.ArtOffset(model, wreck.Frame, policy.PixelsPerMeter);
        foreach (var part in model.FindChildren("*", "VisualInstance3D", true, false).OfType<VisualInstance3D>().Where(part => part.Layers != 0)) part.Layers = ClassicWorldPreview.PresentationLayer;
        town.AddChild(model);
    }

    // The same things as on the roofs of the whole town, so they need no dissolving: one simply takes the place of the other.
    private static void Furnish(Node3D town, Roof[] roofs, ClassicRooftops rooftops)
    {
        var dwellers = 0;
        var things = new List<(ArrayMesh Shape, Transform3D[] Places)>();
        foreach (var roof in roofs) things.AddRange(rooftops.Furnish(roof.Squares.Keys, roof.Height, index => roof.Squares[index], ref dwellers));
        foreach (var kind in things.GroupBy(row => row.Shape)) town.AddChild(ClassicRooftops.Stand(kind.Key, [.. kind.SelectMany(row => row.Places)]));
    }

    // Small pictures laid out in rows on one sheet, each with a rim of its own colour, so that nothing bleeds from afar.
    private sealed class Sheet
    {
        private const int Width = 1024, Rim = 4;
        private readonly List<(Image Picture, Vector2I At)> _pictures = [];
        private int _x, _y, _row;
        internal int Take(Image picture)
        {
            int wide = picture.GetWidth() + 2 * Rim, tall = picture.GetHeight() + 2 * Rim;
            if (_x + wide > Width)
            {
                _x = 0;
                _y += _row;
                _row = 0;
            }
            _pictures.Add((picture, new(_x + Rim, _y + Rim)));
            _x += wide;
            _row = Math.Max(_row, tall);
            return _pictures.Count - 1;
        }
        internal Vector2 Spot(int picture, Vector2 at)
        {
            var (image, corner) = _pictures[picture];
            return new Vector2(corner.X + at.X * image.GetWidth(), corner.Y + at.Y * image.GetHeight());
        }
        internal Image Close(out Vector2 size)
        {
            var tall = 64;
            while (tall < _y + _row) tall *= 2;
            var sheet = Image.CreateEmpty(Width, tall, false, Image.Format.Rgba8);
            size = new(Width, tall);
            foreach (var (picture, at) in _pictures)
            {
                int w = picture.GetWidth(), h = picture.GetHeight();
                var whole = new Rect2I(0, 0, w, h);
                for (var rim = Rim; rim > 0; rim--) foreach (var step in new Vector2I[] { new(-rim, -rim), new(rim, -rim), new(-rim, rim), new(rim, rim), new(0, -rim), new(0, rim), new(-rim, 0), new(rim, 0) }) sheet.BlitRect(picture, whole, at + step);
                sheet.BlitRect(picture, whole, at);
                picture.Dispose();
            }
            sheet.GenerateMipmaps();
            return NativeHold.Keep(sheet);
        }
    }

    private static Form Shape(ClassicMapCatalog catalog, ClassicArtCache art, IReadOnlyList<string> names, Floors floors, ClassicCountryPlace place, ClassicBlockoutPolicy policy)
    {
        var level = catalog.Load(place.Ways[0].MapPath);
        var elevation = place.Ways[0].Elevation is >= 0 and var chosen ? chosen : level.Map.EnteringElevation;
        var tiles = level.Map.Elevations[elevation];
        var landmarks = ClassicLandmark.Of(tiles, names, catalog.Campaign);
        List<Vector3> at = [], away = [];
        List<Vector2> paint = [];
        List<Color> sand = [];
        List<int> order = [];
        List<Roof> covers = [];
        List<Wreck> wrecks = [];
        var sheet = new Sheet();
        void Face(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 normal, Vector2 pa, Vector2 pb, Vector2 pc, Vector2 pd)
        {
            var first = at.Count;
            at.AddRange([a, b, c, d]);
            away.AddRange([normal, normal, normal, normal]);
            paint.AddRange([pa, pb, pc, pd]);
            sand.AddRange([Colors.Black, Colors.Black, Colors.Black, Colors.Black]);
            order.AddRange([first, first + 1, first + 2, first, first + 2, first + 3]);
        }
        // The walls, set up as the whole town sets them up.
        var pictures = new Dictionary<string, int>();
        var walls = new ClassicDrawnWall(policy, (source, _) => source);
        var standing = level.Objects.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0 && row.Prototype.ObjectType is 2 or 3)
            .Select(row => (Row: row, Path: Picture(row.Fid), At: Fo1HexMath.Center(row.Tile))).Where(piece => piece.Path is not null).ToArray();
        var wholes = standing.ToLookup(piece => System.IO.Path.GetFileNameWithoutExtension(piece.Path!.Replace('\\', '/')), piece => piece.At, StringComparer.OrdinalIgnoreCase);
        foreach (var (row, found, spot) in standing.Where(piece => (piece.Row.Flags & 1) == 0 && piece.Row.Prototype.ObjectType == 3))
        {
            var path = found!;
            // What only blackens the inside of a wall is never seen, and a wire fence is nothing but air from here.
            var name = path[(path.LastIndexOfAny(['/', '\\']) + 1)..];
            if (name.StartsWith("black", StringComparison.OrdinalIgnoreCase) || ClassicWireFence.Is(path)) continue;
            var (texture, frame) = art.Frame(path, row.Rotation);
            if (frame.PaletteIndexes.All(index => index == 0)) continue;
            // The first slice of a long picture brings the model of the whole of it.
            if (ClassicOwnedWorldAssets.PartOf(path) is { } whole && wholes[whole].Any(at => at.DistanceTo(spot) < LongestPicture)) continue;
            if (ClassicOwnedWorldAssets.Fixture(path))
            {
                wrecks.Add(new(path, frame, art.Turn(path, row.Rotation), row.Pid, spot));
                continue;
            }
            _ = walls.Add($"{path}:{row.Rotation}:0", frame, texture, spot, static _ => { });
        }
        foreach (var panel in walls.Sketch())
        {
            if (!pictures.TryGetValue(panel.Key, out var picture)) pictures.Add(panel.Key, picture = sheet.Take(Small(panel.Picture, panel.Ragged)));
            Vector2 pa = sheet.Spot(picture, panel.From), pc = sheet.Spot(picture, panel.To), pb = new(pc.X, pa.Y), pd = new(pa.X, pc.Y);
            var out_ = panel.Half.Normalized();
            var ahead = (panel.B - panel.A).Normalized();
            foreach (var side in new[] { 1, -1 }) Face(panel.A + panel.Half * side, panel.B + panel.Half * side, panel.C + panel.Half * side, panel.D + panel.Half * side, out_ * side, pa, pb, pc, pd);
            if (panel.Ragged) continue;
            // The top of a wall and its two ends are as dark as its own upper edge.
            var rim = sheet.Spot(picture, (panel.From + panel.To) / 2);
            Face(panel.A - panel.Half, panel.B - panel.Half, panel.B + panel.Half, panel.A + panel.Half, Vector3.Up, rim, rim, rim, rim);
            Face(panel.A - panel.Half, panel.A + panel.Half, panel.D + panel.Half, panel.D - panel.Half, -ahead, rim, rim, rim, rim);
            Face(panel.B - panel.Half, panel.B + panel.Half, panel.C + panel.Half, panel.C - panel.Half, ahead, rim, rim, rim, rim);
        }
        Ground();
        Roofs();
        var drawn = sheet.Close(out var size);
        return new([.. at], [.. away], [.. paint.Select(spot => spot / size)], [.. sand], [.. order], drawn, [.. covers], [.. wrecks], [.. landmarks.Values.Distinct()]);

        // What an object is painted as, if its picture is there at all.
        string? Picture(uint fid)
        {
            try
            {
                return Fallout1NativePrototypeReader.ResolveArt(catalog, fid);
            }
            catch (Exception error) when (error is IOException or InvalidDataException)
            {
                return null;
            }
        }

        // The streets, yards and floors somebody laid. Everything else is the land itself.
        void Ground()
        {
            const float x = .867f, z = 1.001f, above = .09f;
            var laid = floors.Laid(tiles);
            var painted = new Dictionary<int, int>();
            for (var index = 0; index < tiles.Length; index++)
            {
                if (!laid[index]) continue;
                var id = (int)(tiles[index] & 0xfff);
                if (!painted.TryGetValue(id, out var picture)) painted.Add(id, picture = Straight("art/tiles/" + names[id]) is { } image ? sheet.Take(image) : -1);
                if (picture < 0) continue;
                var middle = Fo1HexMath.FloorPatchCenter(index) + Vector3.Up * above;
                Face(middle + new Vector3(-x, 0, -z), middle + new Vector3(x, 0, -z), middle + new Vector3(x, 0, z), middle + new Vector3(-x, 0, z), Vector3.Up,
                    sheet.Spot(picture, new(.03f, .03f)), sheet.Spot(picture, new(.97f, .03f)), sheet.Spot(picture, new(.97f, .97f)), sheet.Spot(picture, new(.03f, .97f)));
                // The columns run towards minus X.
                foreach (var (corner, side, back) in new[] { (4, 1, -1), (3, -1, -1), (2, -1, 1), (1, 1, 1) }) sand[^corner] = new(Open(index, side, back), 1, 0);
            }

            // How many of the four squares round a corner nobody paved.
            float Open(int index, int side, int back) => new[] { (side, 0), (0, back), (side, back) }.Count(step => !Paved(index % Fo1HexMath.FloorWidth + step.Item1, index / Fo1HexMath.FloorWidth + step.Item2)) / 4f;
            bool Paved(int column, int row) => column is >= 0 and < Fo1HexMath.FloorWidth && row >= 0 && row * Fo1HexMath.FloorWidth + column is var index && index < laid.Length && laid[index];
        }

        // Every roof lies on the walls below it, with a rim as thick as a roof.
        void Roofs()
        {
            var roofs = new Dictionary<int, int>();
            var tops = new Dictionary<int, int>();
            for (var index = 0; index < tiles.Length; index++)
            {
                var id = (int)((tiles[index] >> 16) & 0xfff);
                if (id == 1 || id >= names.Count || landmarks.ContainsKey(index)) continue;
                if (!tops.TryGetValue(id, out var top)) tops.Add(id, top = Straight("art/tiles/" + names[id]) is { } image ? sheet.Take(image) : -1);
                if (top >= 0) roofs.Add(index, top);
            }
            var left = roofs.Keys.ToHashSet();
            const float x = .866f, z = 1, thick = .32f;
            while (left.Count != 0)
            {
                var start = left.First();
                left.Remove(start);
                var building = new List<int> { start };
                for (var next = 0; next < building.Count; next++)
                    foreach (var beside in Beside(building[next])) if (left.Remove(beside)) building.Add(beside);
                var low = new Vector2(float.MaxValue, float.MaxValue);
                var high = -low;
                foreach (var square in building)
                {
                    var middle = Fo1HexMath.FloorPatchCenter(square);
                    low = low.Min(new Vector2(middle.X - 1.5f, middle.Z - 1.5f));
                    high = high.Max(new Vector2(middle.X + 1.5f, middle.Z + 1.5f));
                }
                var under = walls.Tops.Where(top => (top.From + top.To) / 2 is var middle && middle.X > low.X && middle.Y > low.Y && middle.X < high.X && middle.Y < high.Y).Select(top => top.Height).Order().ToArray();
                var height = Math.Clamp(under.Length == 0 ? policy.RoofHeight : under[under.Length * 3 / 4], 2, 6);
                covers.Add(new(building.ToDictionary(square => square, square => "art/tiles/" + names[(int)((tiles[square] >> 16) & 0xfff)]), height + thick));
                foreach (var square in building)
                {
                    var middle = Fo1HexMath.FloorPatchCenter(square) + Vector3.Up * (height + thick);
                    var top = roofs[square];
                    Vector3 a = middle + new Vector3(-x, 0, -z), b = middle + new Vector3(x, 0, -z), c = middle + new Vector3(x, 0, z), d = middle + new Vector3(-x, 0, z), down = Vector3.Down * thick;
                    Vector2 pa = sheet.Spot(top, new(.03f, .03f)), pb = sheet.Spot(top, new(.97f, .03f)), pc = sheet.Spot(top, new(.97f, .97f)), pd = sheet.Spot(top, new(.03f, .97f)), rim = sheet.Spot(top, new(.5f, .5f));
                    Face(a, b, c, d, Vector3.Up, pa, pb, pc, pd);
                    foreach (var (from, to, normal) in new[] { (a, b, Vector3.Forward), (b, c, Vector3.Right), (c, d, Vector3.Back), (d, a, Vector3.Left) })
                    {
                        var past = Fo1HexMath.FloorPatchCenter(square) + normal * (normal.X == 0 ? 2 : 1.732f);
                        if (building.Any(other => other != square && Fo1HexMath.FloorPatchCenter(other).DistanceSquaredTo(past) < .2f)) continue;
                        Face(from, to, to + down, from + down, normal, rim, rim, rim, rim);
                    }
                }
            }
            static IEnumerable<int> Beside(int square)
            {
                if (square % 100 > 0) yield return square - 1;
                if (square % 100 < 99) yield return square + 1;
                if (square >= 100) yield return square - 100;
                if (square < 9900) yield return square + 100;
            }
        }

        // A tile is painted as a slanted lozenge; laid flat it is an upright rectangle.
        Image? Straight(string path)
        {
            var (texture, frame) = art.Frame(path);
            if (frame.Width < 40 || frame.Height < 20 || frame.PaletteIndexes.Count(index => index != 0) < 60) return null;
            using var picture = texture.GetImage();
            const int side = 20;
            var flat = Image.CreateEmpty(side, side, false, Image.Format.Rgba8);
            var last = Colors.Gray;
            for (var down = 0; down < side; down++)
                for (var along = 0; along < side; along++)
                {
                    float east = ((along + .5f) / side - .5f) * 1.732f, south = ((down + .5f) / side - .5f) * 2;
                    int u = (int)(frame.Width / 2f + 27.7128f * east + 16 * south), v = (int)(frame.Height / 2f - 6.928f * east + 12 * south);
                    if (u >= 0 && v >= 0 && u < frame.Width && v < frame.Height && picture.GetPixel(u, v) is { A: > .5f } colour) last = colour;
                    flat.SetPixel(along, down, last with { A = 1 });
                }
            return NativeHold.Keep(flat);
        }
    }

    // Half the size it is painted in. What is not painted takes the colour beside it, and stays open only where the wall is broken.
    private static Image Small(Color[,] picture, bool ragged)
    {
        int width = picture.GetLength(0), height = picture.GetLength(1);
        var spread = (Color[,])picture.Clone();
        ClassicOutline.Spread(spread);
        int w = Math.Max(2, (width + 1) / 2), h = Math.Max(2, (height + 1) / 2);
        var bytes = new byte[w * h * 4];
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++)
            {
                // Colors.Transparent is see-through white, and would bleach every sum begun with it.
                var sum = new Color(0, 0, 0, 0);
                var solid = 0;
                for (var part = 0; part < 4; part++)
                {
                    int px = Math.Min(width - 1, x * width / w + (part & 1)), py = Math.Min(height - 1, y * height / h + (part >> 1));
                    sum += spread[px, py] with { A = 0 };
                    if (picture[px, py].A != 0) solid++;
                }
                var at = (y * w + x) * 4;
                bytes[at] = (byte)(sum.R * 63.7f);
                bytes[at + 1] = (byte)(sum.G * 63.7f);
                bytes[at + 2] = (byte)(sum.B * 63.7f);
                bytes[at + 3] = (byte)(ragged ? solid * 255 / 4 : 255);
            }
        return NativeHold.Keep(Image.CreateFromData(w, h, false, Image.Format.Rgba8, bytes));
    }

    /// <summary>Whether the simple form covers everything, so that the whole town behind it can come or go unseen.</summary>
    internal bool Covers(ClassicCountryPlace place) => !_towns.TryGetValue(place, out var town) || town.Shown >= 1;

    /// <summary>Goes on dissolving or coming back, by whether the whole town stands there.</summary>
    internal void Advance(float seconds, Func<ClassicCountryPlace, bool> whole)
    {
        foreach (var (place, town) in _towns)
        {
            var wanted = whole(place) ? 0 : 1;
            if (town.Shown == wanted) continue;
            town.Shown = Mathf.MoveToward(town.Shown, wanted, seconds / Seconds);
            town.Surface.SetShaderParameter("shown", town.Shown);
            town.Drawn.Visible = town.Shown > 0;
        }
    }
}
