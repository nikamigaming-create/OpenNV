using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A creature or person shaped from the six original pictures of its present pose.</summary>
internal sealed partial class ClassicDrawnActor : MeshInstance3D
{
    private ClassicDrawnActors _shapes = null!;
    private (string Path, int Frame, bool Resting) _shown = ("", -1, false);

    internal void Configure(ClassicDrawnActors shapes) => _shapes = shapes;

    internal void Show(string path, int frame, bool resting, Vector3 facing)
    {
        if (_shown != (path, frame, resting) && _shapes.Shape(path, frame, resting, Mesh is null) is { } mesh)
        {
            Mesh = mesh;
            _shown = (path, frame, resting);
        }
        Rotation = new(0, ClassicDrawnActors.Ahead.SignedAngleTo(facing, Vector3.Up), 0);
    }
}

/// <summary>
/// The original artists drew every pose from six sides. A body that fits all six outlines at once is the pose in the
/// round, so it is cut from a block by them and painted with whichever of the six shows each part best.
/// </summary>
internal sealed class ClassicDrawnActors(ClassicArtCache art, ClassicBlockoutPolicy policy)
{
    /// <summary>The way the first of the six pictures faces.</summary>
    internal static readonly Vector3 Ahead = Fo1HexMath.Center(ClassicHexGrid.Neighbor(20100, 0)) - Fo1HexMath.Center(20100);
    private const float Fineness = .034f;
    private const int Most = 46;
    private readonly Dictionary<(string, int, bool), ArrayMesh> _shapes = [];
    private ulong _built;

    /// <summary>The pose's shape. At most one new one is made in a frame, unless there is nothing to show meanwhile.</summary>
    internal ArrayMesh? Shape(string path, int frame, bool resting, bool now)
    {
        var key = (path.ToLowerInvariant(), frame, resting);
        if (_shapes.TryGetValue(key, out var shape)) return shape;
        if (!now && _built == Engine.GetProcessFrames()) return null;
        _built = Engine.GetProcessFrames();
        _shapes.Add(key, shape = Make(path, frame, resting));
        return shape;
    }

    private ArrayMesh Make(string path, int frame, bool resting)
    {
        var pictures = Enumerable.Range(0, 6).Select(rotation => art.Frame(path, rotation, frame)).ToArray();
        const int gap = 2;
        int wide = pictures.Max(row => row.Frame.Width) + gap, tall = pictures.Max(row => row.Frame.Height) + gap;
        using var sheet = Image.CreateEmpty(wide * 3, tall * 2, false, Image.Format.Rgba8);
        var views = new ClassicSolidView[6];
        float reach = 0, crown = 0;
        for (var side = 0; side < 6; side++)
        {
            var (texture, picture) = pictures[side];
            var corner = new Vector2I(side % 3 * wide, side / 3 * tall);
            using (var image = ClassicDrawnProps.Spread(texture, picture)) sheet.BlitRect(image, new(Vector2I.Zero, image.GetSize()), corner);
            var origin = new Vector2(-picture.Width / 2f + picture.DirectionX + (resting ? 0 : picture.FrameX), -picture.Height + picture.DirectionY + (resting ? 0 : picture.FrameY));
            var mask = picture.PaletteIndexes.Select(index => index != 0).ToArray();
            views[side] = new(new(new(Vector3.Up, -side * Mathf.Pi / 3), Vector3.Zero), mask, picture.Width, picture.Height, origin,
                new(new Vector2(corner.X / (wide * 3f), corner.Y / (tall * 2f)), new Vector2(picture.Width / (wide * 3f), picture.Height / (tall * 2f))));
            reach = Math.Max(reach, Math.Max(Math.Abs(origin.X), Math.Abs(origin.X + picture.Width)) / ClassicSceneryPlacement.ScreenX.Length());
            crown = Math.Max(crown, -origin.Y);
        }
        sheet.GenerateMipmaps();
        reach = Math.Max(.15f, reach);
        var span = new Vector3(reach * 2, (crown + ClassicSceneryPlacement.ScreenY(0).Length() * reach) / policy.PixelsPerMeter, reach * 2);
        var count = new Vector3I(Math.Clamp((int)(span.X / Fineness), 4, Most), Math.Clamp((int)(span.Y / Fineness), 4, Most + 16), Math.Clamp((int)(span.Z / Fineness), 4, Most));
        var solid = new ClassicSolid(new(-reach, 0, -reach), span, count, policy.PixelsPerMeter);
        var mesh = NativeHold.Keep(new ArrayMesh());
        solid.Close(mesh, solid.Carve(views, 1), views, NativeHold.Keep(new StandardMaterial3D
        {
            Roughness = .9f,
            AlbedoTexture = NativeHold.Keep(ImageTexture.CreateFromImage(sheet)),
            TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
        }));
        return mesh;
    }
}
