using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Boards at the roads. Where a road leaves a place a plank points along it and names the town it really leads to; where it
/// comes in, the town names itself. Places nobody is meant to know of are not signed.
/// </summary>
internal sealed partial class ClassicCountrySigns : Node3D
{
    private static readonly Dictionary<string, string> Towns = new(StringComparer.OrdinalIgnoreCase)
    {
        ["Shady Sands"] = "SHADY SANDS",
        ["Junktown"] = "JUNKTOWN",
        ["Hub"] = "THE HUB",
        ["The Hub"] = "THE HUB",
        ["Boneyard"] = "BONEYARD",
        ["Necropolis"] = "NECROPOLIS",
        ["Klamath"] = "KLAMATH",
        ["Den"] = "THE DEN",
        ["The Den"] = "THE DEN",
        ["Redding"] = "REDDING",
        ["Modoc"] = "MODOC",
        ["Vault City"] = "VAULT CITY",
        ["Gecko"] = "GECKO",
        ["Broken Hills"] = "BROKEN HILLS",
        ["New Reno"] = "NEW RENO",
        ["NCR"] = "N.C.R.",
        ["San Francisco"] = "SAN FRANCISCO",
    };
    private const float Seen = 320;
    private readonly List<Vector2> _stand = [];
    internal IReadOnlyList<Vector2> Standing => _stand;

    internal static string? Named(ClassicCountryPlace? place) => place is null ? null : Towns.GetValueOrDefault(place.Name.Trim());

    internal void Configure(ClassicCountryMap map, ClassicOwnedWorldAssets assets)
    {
        Name = "ClassicCountrySigns";
        var paint = NativeHold.Keep(new StandardMaterial3D { AlbedoColor = new Color("d8d0b8"), Roughness = .92f });
        var font = ThemeDB.FallbackFont;
        var welcomed = new HashSet<ClassicCountryPlace>();
        foreach (var road in map.Roads)
            foreach (var way in new[] { road, [.. road.Reverse()] })
            {
                if (way.Length < 8) continue;
                var from = map.Places.FirstOrDefault(place => place.At.DistanceTo(way[0]) < 6);
                var to = map.Places.FirstOrDefault(place => place.At.DistanceTo(way[^1]) < 6);
                if (from is null || from == to) continue;
                if (Named(to) is { } far && Spot(from, way, 7) is { } leaving) Put("waysign", leaving.At, leaving.Way, -1, 6.4f, far, null);
                if (Named(from) is { } own && !welcomed.Contains(from) && Spot(from, way, 20) is { } coming)
                {
                    welcomed.Add(from);
                    Put("townsign", coming.At, -coming.Way, 1, 7.4f, own, "WELCOME TO");
                }
            }

        // Where the road is so many metres outside a place, and which way it goes from there.
        (Vector2 At, Vector2 Way)? Spot(ClassicCountryPlace place, Vector2[] way, float metres)
        {
            var at = Array.FindIndex(way, spot => ClassicCountryMap.Outside(place, spot) >= metres);
            if (at < 1 || at + 2 >= way.Length) return null;
            return (ClassicCountryMap.Ground(way[at]), (ClassicCountryMap.Ground(way[at + 2]) - ClassicCountryMap.Ground(way[at - 1])).Normalized());
        }

        void Put(string model, Vector2 road, Vector2 way, int side, float aside, string words, string? above)
        {
            // Right of somebody who goes this way is +1. The face looks at the road and back at whoever comes along it.
            var right = new Vector2(-way.Y, way.X);
            var spot = road + right * side * aside;
            for (var move = 0; move < 6 && _stand.Any(other => other.DistanceTo(spot) < 4.5f); move++) spot += way * 5;
            // Not into the side of a bank: the other side of the road, or a little further on, is flatter.
            for (var move = 0; move < 10 && map.Slope(ClassicCountryMap.Map(spot)) > .22f; move++) spot = move % 2 == 0 ? spot - right * side * aside * 2 : spot + right * side * aside * 2 + way * 6;
            if ((spot - road).Dot(right) * side < 0) side = -side;
            var at = ClassicCountryMap.Map(spot);
            if (at.X < 3 || at.Y < 3 || at.X > map.Width - 4 || at.Y > map.Height - 4 || !map.Dry(at)) return;
            _stand.Add(spot);
            var face = (-right * side * (above is null ? .82f : .3f) - way * (above is null ? .57f : .95f)).Normalized();
            var post = assets.OwnStation("own:" + model)!;
            // Both posts stand in the ground, also where it falls away under one of them.
            var across = new Vector2(face.Y, -face.X);
            var foot = Enumerable.Range(-2, 5).Min(step => map.HeightAt(ClassicCountryMap.Map(spot + across * step * (above is null ? .3f : .95f))));
            post.Position = new(spot.X, foot - .06f, spot.Y);
            post.Rotation = new(0, Mathf.Atan2(face.X, face.Y), 0);
            AddChild(post);
            Write(words, above is null ? .30f : .36f, above is null ? 1.56f : 3.5f, above is null ? new(.04f, 2.08f, .006f) : new(0, 1.80f, .006f));
            if (above is not null) Write(above, .17f, 2.4f, new(0, 2.14f, .006f));
            foreach (var part in post.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>())
            {
                part.Layers = ClassicWorldPreview.PresentationLayer;
                part.VisibilityRangeEnd = Seen;
            }

            void Write(string line, float high, float wide, Vector3 middle)
            {
                var letters = new TextMesh { Text = line, Font = font, FontSize = 64, PixelSize = high / 64 * 1.35f, Depth = .012f, CurveStep = 3, Material = paint };
                var size = letters.GetAabb().Size;
                post.AddChild(new MeshInstance3D { Mesh = NativeHold.Keep(letters), Position = middle, Scale = new(Math.Min(1, wide / Math.Max(.01f, size.X)), 1, 1), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
            }
        }
    }
}
