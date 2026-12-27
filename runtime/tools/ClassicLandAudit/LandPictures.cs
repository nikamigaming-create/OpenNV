using System.Globalization;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Takes the pictures of the survey: into a picture of its own, so that neither the size of the window nor whether anybody
/// sees it matters, and with the number of the square written on every one.
/// </summary>
internal sealed partial class LandPictures : SubViewport
{
    internal static readonly Vector2I Shot = new(640, 360);
    /// <summary>The four sides, as the way from the middle of a square to whoever looks at it.</summary>
    internal static readonly (string Name, Vector3 Way)[] Sides = [("north", -LandGrid.South), ("east", LandGrid.East), ("south", LandGrid.South), ("west", -LandGrid.East)];

    private const float FieldOfView = 60, Pitch = 35;
    // The picture is wider than the square, so it looks down over the peaks of the squares beside it as well.
    private const float Overhead = 200;
    // After a change the shadows and the simpler forms of things take a few frames to follow.
    private const int Frames = 5;

    private readonly Camera3D _camera = new() { Far = 9000, CullMask = LandThings.Seen };
    private readonly Label _caption = Text("", 20, new(10, 6));
    private readonly Control _marks = new();

    internal LandPictures()
    {
        Size = Shot;
        RenderTargetUpdateMode = UpdateMode.Always;
        Msaa3D = Msaa.Msaa4X;
        AddChild(_camera);
        AddChild(_marks);
        AddChild(_caption);
    }

    /// <summary>The whole land from above, north up, one point for each cell, with every square and its number.</summary>
    internal async Task<Image> Whole(LandGrid grid, ClassicCountryMap map, string title)
    {
        Size = new(map.Width, map.Height);
        _caption.Text = title;
        LookDown(Vector3.Zero, 2500, map.Height * ClassicCountryMap.Metres);
        foreach (var square in grid.Squares)
        {
            _marks.AddChild(new ReferenceRect { Position = square.Cells.Position, Size = square.Cells.Size, BorderColor = Colors.Yellow, BorderWidth = 1, EditorOnly = false });
            _marks.AddChild(Text(Written(square.Number), 30, square.Cells.Position + new Vector2(8, 22)));
        }
        var picture = await Take();
        Clear();
        Size = Shot;
        return picture;
    }

    /// <summary>A square from straight above. It is as high as the picture; two lines show where it ends to the west and east.</summary>
    internal async Task<Image> Above(LandSquare square, float highest)
    {
        _caption.Text = $"{square.Number}  from above";
        LookDown(Vector3.Zero, highest + Overhead, square.Metres.Y);
        var half = square.Metres.X / square.Metres.Y * Shot.Y / 2;
        foreach (var side in new[] { -half, half }) _marks.AddChild(new ColorRect { Position = new(Shot.X / 2f + side, 0), Size = new(1, Shot.Y), Color = Colors.Yellow });
        var picture = await Take();
        Clear();
        return picture;
    }

    /// <summary>Where somebody has to be to have a whole square in view from one side.</summary>
    internal static Vector3 Eye(LandSquare square, Vector3 middle, Vector3 way)
    {
        // The near edge has to fit into the picture from end to end.
        var half = Math.Max(square.Metres.X, square.Metres.Y) / 2;
        var down = Mathf.DegToRad(Pitch);
        var far = half * MathF.Cos(down) + half / (MathF.Tan(Mathf.DegToRad(FieldOfView / 2)) * Shot.X / Shot.Y);
        return middle + (way * MathF.Cos(down) + Vector3.Up * MathF.Sin(down)) * far;
    }

    internal async Task<Image> Side(LandSquare square, string name, Vector3 eye, Vector3 middle)
    {
        _caption.Text = $"{square.Number}  from the {name}";
        _camera.Projection = Camera3D.ProjectionType.Perspective;
        _camera.Fov = FieldOfView;
        _camera.LookAtFromPosition(eye, middle);
        return await Take();
    }

    internal async Task<Image> Detail(string label, Vector3 eye, Vector3 target)
    {
        _caption.Text = label;
        _camera.Projection = Camera3D.ProjectionType.Perspective;
        _camera.Fov = FieldOfView;
        _camera.LookAtFromPosition(eye, target);
        return await Take();
    }

    /// <summary>What the scan found: its chart of the ground, each finding by its number, and the first of them in words.</summary>
    internal async Task<Image> Findings(LandSquare square, Image chart, IReadOnlyList<LandFinding> findings)
    {
        const int words = 21, line = 15, most = 45;
        _caption.Text = $"{square.Number}  scan";
        _marks.AddChild(new ColorRect { Size = Shot, Color = new("181818") });
        _marks.AddChild(new TextureRect { Texture = ImageTexture.CreateFromImage(chart) });
        for (var index = 0; index < findings.Count; index++)
        {
            var at = findings[index].At;
            _marks.AddChild(Text(Written(index + 1), 11, new Vector2(at.X / square.Metres.X * chart.GetWidth() - 5, at.Z / square.Metres.Y * chart.GetHeight() - 8), Shade(findings[index].Kind)));
        }
        for (var index = 0; index < Math.Min(words, findings.Count); index++)
        {
            var finding = findings[index];
            var what = finding.Model.Length != 0 ? finding.Model[(finding.Model.LastIndexOfAny(['/', '\\']) + 1)..] : finding.Name;
            var row = string.Create(CultureInfo.InvariantCulture, $"{index + 1} {finding.Kind} {finding.Metres:f1} m {what}");
            _marks.AddChild(Text(row[..Math.Min(most, row.Length)], 11, new(chart.GetWidth() + 8, 8 + index * line), Shade(finding.Kind)));
        }
        if (findings.Count > words) _marks.AddChild(Text($"and {findings.Count - words} more", 11, new(chart.GetWidth() + 8, 8 + words * line)));
        var picture = await Take();
        Clear();
        return picture;
    }

    private static Color Shade(string kind) => kind switch { "terrain-hole" or "height" or "hole" => Colors.Magenta, "hanging" => Colors.Cyan, "sunk" => Colors.LightGreen, "road" or "gap" => Colors.Red, "centreline" => Colors.CornflowerBlue, "step" => Colors.Orange, _ => Colors.Yellow };

    // Straight down, north up, so that so many metres of the land are as high as the picture.
    private void LookDown(Vector3 middle, float high, float metres)
    {
        _camera.Projection = Camera3D.ProjectionType.Orthogonal;
        _camera.Size = metres;
        _camera.Transform = new(new Basis(LandGrid.East, -LandGrid.South, Vector3.Up), new(middle.X, high, middle.Z));
    }

    private async Task<Image> Take()
    {
        _camera.MakeCurrent();
        for (var frame = 0; frame < Frames; frame++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        var picture = GetTexture().GetImage();
        picture.Convert(Image.Format.Rgb8);
        return picture;
    }

    private void Clear()
    {
        foreach (var mark in _marks.GetChildren())
        {
            _marks.RemoveChild(mark);
            mark.Free();
        }
    }

    private static string Written(int number) => number.ToString(CultureInfo.InvariantCulture);
    private static Label Text(string words, int size, Vector2 at, Color? colour = null) => new()
    {
        Text = words,
        Position = at,
        LabelSettings = new() { FontSize = size, FontColor = colour ?? Colors.White, OutlineSize = size / 4, OutlineColor = Colors.Black },
    };
}
