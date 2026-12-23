using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Every town of the land in a simple form that is there from the first moment: the walls and roofs of its own map, in the
/// colours of its own pictures. Where the whole town is raised the simple form dissolves over it, and it is back before the
/// whole town goes, so that no town ever comes out of nothing.
/// </summary>
internal sealed partial class ClassicCountryFarTowns : Node3D
{
    private sealed class Town
    {
        internal required MeshInstance3D Drawn; internal required ShaderMaterial Surface; internal float Shown = 1;
    }
    private const float Seconds = 1.2f;
    private readonly Dictionary<ClassicCountryPlace, Town> _towns = [];
    internal int Count => _towns.Count;
    internal int Corners { get; private set; }

    private static readonly Lazy<Shader> Program = new(() => new Shader
    {
        Code = """
            shader_type spatial;
            render_mode cull_disabled, shadows_disabled;
            uniform float shown = 1.;
            varying vec3 paint;
            void vertex() { paint = COLOR.rgb; }
            void fragment() {
                float grain = fract(52.9829189 * fract(dot(floor(FRAGCOORD.xy), vec2(.06711056, .00583715))));
                if (grain >= shown) discard;
                ALBEDO = paint; ROUGHNESS = .95; SPECULAR = .2;
            }
            """
    });

    internal void Configure(ClassicCountryMap map, ClassicMapCatalog catalog, ClassicArtCache art)
    {
        Name = "FarTowns"; var towns = map.Places.Where(place => !place.Under && !place.AtSea).ToArray(); var made = new (Vector3[] At, Vector3[] Out, Color[] Paint, int[] Order)?[towns.Length];
        var names = Fallout1NativeLists.Read(art.Read("art/tiles/tiles.lst"));
        Parallel.For(0, towns.Length, new ParallelOptions { MaxDegreeOfParallelism = 8 }, () => new ClassicArtCache(path => catalog.Read(path, out _)), (index, _, own) =>
        {
            try { made[index] = Shape(catalog, own, names, towns[index]); }
            catch (Exception error) when (error is IOException or InvalidDataException or NotSupportedException) { GD.PushWarning($"{towns[index].Name} has no far form: {error.Message}"); }
            return own;
        }, _ => { });
        for (var index = 0; index < towns.Length; index++)
        {
            if (made[index] is not { At.Length: > 0 } shape) continue;
            var arrays = new Godot.Collections.Array(); arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = shape.At; arrays[(int)Mesh.ArrayType.Normal] = shape.Out; arrays[(int)Mesh.ArrayType.Color] = shape.Paint; arrays[(int)Mesh.ArrayType.Index] = shape.Order;
            var mesh = new ArrayMesh(); mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays); var surface = new ShaderMaterial { Shader = Program.Value }; mesh.SurfaceSetMaterial(0, surface);
            var place = towns[index]; var ground = ClassicCountryMap.Ground(place.At); Corners += shape.At.Length;
            var drawn = new MeshInstance3D { Name = "Far" + place.Area, Mesh = mesh, Position = new Vector3(ground.X, place.Level + .03f, ground.Y) - ClassicCountry.Middle, Layers = ClassicWorldPreview.PresentationLayer, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
            AddChild(drawn); _towns.Add(place, new() { Drawn = drawn, Surface = surface });
        }
    }

    private static (Vector3[], Vector3[], Color[], int[]) Shape(ClassicMapCatalog catalog, ClassicArtCache art, IReadOnlyList<string> names, ClassicCountryPlace place)
    {
        const float roof = 3.5f; var level = catalog.Load(place.Ways[0].MapPath); var elevation = place.Ways[0].Elevation is >= 0 and var chosen ? chosen : level.Map.EnteringElevation; var tiles = level.Map.Elevations[elevation];
        List<Vector3> at = [], away = []; List<Color> paint = []; List<int> order = [];
        void Face(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 normal, Color colour)
        {
            var first = at.Count; at.AddRange([a, b, c, d]); for (var corner = 0; corner < 4; corner++) { away.Add(normal); paint.Add(colour); }
            order.AddRange([first, first + 1, first + 2, first, first + 2, first + 3]);
        }
        var under = new HashSet<int>();
        for (var index = 0; index < tiles.Length; index++)
        {
            var id = (int)((tiles[index] >> 16) & 0xfff); if (id == 1 || id >= names.Count || art.Mean("art/tiles/" + names[id]) is not { A: > .02f } colour) continue;
            under.Add(index); var middle = Fo1HexMath.FloorPatchCenter(index) + Vector3.Up * roof; const float x = .866f, z = 1;
            Face(middle + new Vector3(-x, 0, -z), middle + new Vector3(x, 0, -z), middle + new Vector3(x, 0, z), middle + new Vector3(-x, 0, z), Vector3.Up, colour);
        }
        foreach (var row in level.Objects.TopLevelObjects.Where(row => row.Elevation == elevation && row.Tile >= 0 && (row.Flags & 1) == 0 && row.Prototype.ObjectType == 3))
        {
            string path; try { path = Fallout1NativePrototypeReader.ResolveArt(catalog, row.Fid); } catch (Exception error) when (error is IOException or InvalidDataException) { continue; }
            if (art.Mean(path, row.Rotation) is not { A: > .02f } colour) continue; var tall = Math.Clamp(art.Tall(path, row.Rotation) / 43.1f, .5f, 6);
            // Beneath a roof a wall reaches the roof and no further.
            if (under.Contains(ClassicHexGrid.FloorIndex(row.Tile))) tall = roof - .02f;
            var foot = Fo1HexMath.Center(row.Tile); const float x = .5f, z = .5f; Vector3 a = foot + new Vector3(-x, 0, -z), b = foot + new Vector3(x, 0, -z), c = foot + new Vector3(x, 0, z), d = foot + new Vector3(-x, 0, z), up = Vector3.Up * tall;
            Face(a, b, b + up, a + up, Vector3.Forward, colour); Face(b, c, c + up, b + up, Vector3.Right, colour); Face(c, d, d + up, c + up, Vector3.Back, colour); Face(d, a, a + up, d + up, Vector3.Left, colour); Face(a + up, b + up, c + up, d + up, Vector3.Up, colour);
        }
        return ([.. at], [.. away], [.. paint], [.. order]);
    }

    /// <summary>Whether the simple form covers everything, so that the whole town behind it can come or go unseen.</summary>
    internal bool Covers(ClassicCountryPlace place) => !_towns.TryGetValue(place, out var town) || town.Shown >= 1;

    /// <summary>Goes on dissolving or coming back, by whether the whole town stands there.</summary>
    internal void Advance(float seconds, Func<ClassicCountryPlace, bool> whole)
    {
        foreach (var (place, town) in _towns)
        {
            var wanted = whole(place) ? 0 : 1; if (town.Shown == wanted) continue;
            town.Shown = Mathf.MoveToward(town.Shown, wanted, seconds / Seconds); town.Surface.SetShaderParameter("shown", town.Shown); town.Drawn.Visible = town.Shown > 0;
        }
    }
}
