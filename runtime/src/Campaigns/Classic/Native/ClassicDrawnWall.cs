using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Solid walls cut from their original pictures. Each picture is straightened onto the upright planes it was painted
/// for, stood on the same line as its neighbours, given the thickness of a wall and closed all round its outline.
/// Openings, rails and broken edges stay as drawn.
/// </summary>
internal sealed class ClassicDrawnWall(ClassicBlockoutPolicy policy, Func<StandardMaterial3D, bool, Material> dress, ClassicFinishes? finishes = null, string? campaign = null)
{
    // Walls run along two axes, which the original view shows at these two slopes.
    private const float Shallow = -.25f, Steep = .75f;
    private const int ShortestSide = 6, Stride = 4;
    private const float Thin = .09f, Shade = .075f;
    // How far a wall may stand off the line of its neighbours and still belong to it, in hexes.
    private const float Astray = 1.1f, Beside = .55f, Along = 3.2f;

    private sealed class Run
    {
        internal int From, To;
        internal float Slope, Foot, Rise;
        internal List<Vector2[]>? Outline;
        internal Color[,] Picture = null!;
        internal int Lowest;
        internal bool Open, Wire;
    }
    private sealed record Drawing(int Top, Run[] Runs)
    {
        internal float Edge { get; init; }
        internal bool Sure { get; init; }
    }
    private sealed class Wall
    {
        internal required Drawing Drawing;
        internal required string Key;
        internal required Fallout1NativeFrmFrame Frame;
        internal required Texture2D Picture;
        internal required Vector3 Anchor;
        internal required Action<Node3D> Place;
    }
    private readonly Dictionary<string, Drawing?> _drawings = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<(string, int, int, int, int, int, int, string), ArrayMesh> _meshes = [];
    private readonly Dictionary<(string, int), (Material Face, Material Edge)> _surfaces = [];
    private readonly List<Wall> _walls = [];
    private readonly List<Action<ClassicCanvasCover>> _skirts = [];
    internal void Fasten(ClassicCanvasCover cover)
    {
        foreach (var fit in _skirts) fit(cover);
        _skirts.Clear();
    }

    private ClassicWireFence? _wire;
    private Material? _town;
    internal int BuiltRuns { get; private set; }
    private readonly List<(bool Shallow, float Across, float From, float To, float Front, float Low, float High)> _faces = [];

    /// <summary>The upper edges of the finished walls: their line on the ground, and how high they are.</summary>
    internal List<(Vector2 From, Vector2 To, float Height)> Tops { get; } = [];

    /// <summary>Takes a wall that was built some other way into account, by the box it fills.</summary>
    internal void Stand(Aabb box)
    {
        if (box.Size.Y < 1) return;
        var heart = box.GetCenter();
        Tops.Add(box.Size.X >= box.Size.Z ? (new(box.Position.X, heart.Z), new(box.End.X, heart.Z), box.End.Y) : (new(heart.X, box.Position.Z), new(heart.X, box.End.Z), box.End.Y));
        // The visible faces look towards +Z and towards -X.
        if (box.Size.X >= box.Size.Z * .85f) _faces.Add((true, box.End.Z, box.Position.X, box.End.X, box.End.Z, box.Position.Y, box.End.Y));
        if (box.Size.Z >= box.Size.X * .85f) _faces.Add((false, box.Position.X, box.Position.Z, box.End.Z, box.Position.X, box.Position.Y, box.End.Y));
    }

    /// <summary>Direction towards the original eye with no change in screen position.</summary>
    internal Vector3 Sightline => new(-1, 16 * MathF.Sqrt(3) / policy.PixelsPerMeter, MathF.Sqrt(3));

    /// <summary>The face of the finished wall that runs this way past this place, if one stands close by.</summary>
    internal float? Face(bool shallow, float along, float across, float reach = 1.3f, float? standOff = null)
    {
        float? best = null;
        foreach (var face in _faces)
        {
            if (face.Shallow != shallow) continue;
            var plane = standOff.HasValue ? face.Front : face.Across;
            var step = plane - across;
            if (Math.Abs(step) >= reach) continue;
            var hit = along;
            if (standOff is { } clearance)
            {
                var move = step + (shallow ? clearance : -clearance);
                hit -= shallow ? move / MathF.Sqrt(3) : move * MathF.Sqrt(3);
            }
            if (hit <= face.From - .02f || hit >= face.To + .02f) continue;
            best = plane;
            reach = Math.Abs(step);
        }
        return best;
    }

    /// <summary>Finds the plane that supports the greatest number of visible strokes across adjacent segments.</summary>
    internal float? PaintedFace(bool shallow, float across, IReadOnlyList<Vector2> strokes, Vector2 drift, float reach = 1.3f)
    {
        if (strokes.Count == 0) return null;
        var low = strokes.Min(p => p.X) - Math.Abs(drift.X) * reach - .02f;
        var high = strokes.Max(p => p.X) + Math.Abs(drift.X) * reach + .02f;
        var nearby = _faces.Where(f => f.Shallow == shallow && Math.Abs(f.Front - across) < reach && f.From < high && f.To > low).ToArray();
        float? best = null;
        var count = 0;
        foreach (var front in nearby.Select(f => f.Front).Distinct().OrderBy(z => Math.Abs(z - across)))
        {
            var shift = drift * (front - across);
            // Adjacent pieces of plaster need not be exactly flush.
            var row = nearby.Where(f => Math.Abs(f.Front - front) < .12f).ToArray();
            var seen = 0;
            foreach (var point in strokes)
            {
                var hit = point + shift;
                foreach (var panel in row)
                {
                    if (hit.X < panel.From - .02f || hit.X > panel.To + .02f ||
                        hit.Y < panel.Low - .02f || hit.Y > panel.High + .02f) continue;
                    seen++;
                    break;
                }
            }
            if (seen <= count) continue;
            (best, count) = (front, seen);
            if (count == strokes.Count) break;
        }
        return best;
    }

    /// <summary>Takes on one wall. It is built once every wall of the floor is known.</summary>
    internal bool Add(string key, Fallout1NativeFrmFrame frame, Texture2D picture, Vector3 anchor, Action<Node3D> place)
    {
        if (!_drawings.TryGetValue(key, out var drawing)) _drawings.Add(key, drawing = Read(WallOnly(key, frame), picture, fence: ClassicWireFence.Is(key[..key.IndexOf(':')]), cloth: IsCloth(key), met: Met(key)));
        if (drawing is null) return false;
        _walls.Add(new Wall { Drawing = drawing, Key = key, Frame = frame, Picture = picture, Anchor = anchor, Place = place });
        return true;
    }

    // What stands out beside a wall, the end of a lintel or the turn of an arch, is no part of its length.
    private Fallout1NativeFrmFrame WallOnly(string key, Fallout1NativeFrmFrame frame)
    {
        var picture = key[..key.IndexOf(':')];
        if (finishes is null || ClassicTownWalls.Of(picture, campaign) is not { Listed: true } family || family.Piece(picture) is not { } piece || piece is { From: 0, To: int.MaxValue }) return frame;
        return frame with { PaletteIndexes = [.. frame.PaletteIndexes.Select((index, at) => at % frame.Width >= piece.From && at % frame.Width < piece.To ? index : (byte)0)] };
    }

    // Railings that meet are too thin to be told apart by looking, so where they go is listed.
    private ClassicWallPiece? Met(string key)
    {
        var picture = key[..key.IndexOf(':')];
        return finishes is not null && ClassicTownWalls.Of(picture, campaign)?.Piece(picture) is { Arms: not null } piece ? piece : null;
    }

    /// <summary>How a stretch of a mud-brick wall ends on either side, and where, along the map.</summary>
    private readonly record struct Ends(ClassicWallEnd Left, float From, ClassicWallEnd Right, float To);

    private bool IsCloth(string key) => finishes?.Of(key[..key.IndexOf(':')])?.Canvas == true;

    // A post looks the same from both sides. The walls next to it tell which way the row runs.
    private void Agree()
    {
        var spots = _walls.Select(wall => ((int)MathF.Round(wall.Anchor.X / .8660254f), wall.Anchor.Z)).GroupBy(spot => spot.Item1).ToDictionary(group => group.Key, group => group.Select(spot => spot.Z).ToArray());
        foreach (var wall in _walls)
        {
            if (wall.Drawing is not { Sure: false, Runs: [var run] }) continue;
            var column = (int)MathF.Round(wall.Anchor.X / .8660254f);
            bool Stands(int at, float reach) => (spots.GetValueOrDefault(at) ?? []).Any(z => Math.Abs(z - wall.Anchor.Z) is > .1f and var away && away < reach);
            var beside = Stands(column, 1.3f);
            var past = Stands(column - 1, .8f) || Stands(column + 1, .8f);
            var slope = beside == past ? run.Slope : beside ? Steep : Shallow;
            if (slope == run.Slope) continue;
            wall.Key += ">" + slope;
            if (!_drawings.TryGetValue(wall.Key, out var other)) _drawings.Add(wall.Key, other = Read(WallOnly(wall.Key, wall.Frame), wall.Picture, slope, ClassicWireFence.Is(wall.Key[..wall.Key.IndexOf(':')]), IsCloth(wall.Key)));
            wall.Drawing = other ?? wall.Drawing;
        }
    }

    /// <summary>One straight stretch of a finished wall, seen only as the panel it fills: its corners from the upper left on round, half its thickness, and its straightened picture.</summary>
    internal sealed record Panel(string Key, Vector3 A, Vector3 B, Vector3 C, Vector3 D, Vector3 Half, Vector2 From, Vector2 To, Color[,] Picture, bool Ragged);

    /// <summary>Where the walls would stand and what is painted on them, for whoever only sees them from afar.</summary>
    internal List<Panel> Sketch()
    {
        var panels = new List<Panel>();
        Build(panels);
        return panels;
    }

    internal void Build(List<Panel>? sketch = null)
    {
        Agree();
        // Every run as its line on the ground: where along the axis it is, and how far across it stands.
        var lines = _walls.SelectMany(wall => wall.Drawing.Runs.Select((run, index) =>
        {
            var foot = Point(wall.Drawing, run, (run.From + run.To) / 2f, run.Foot) + wall.Anchor;
            var shallow = run.Slope == Shallow;
            return (Wall: wall, Index: index, Shallow: shallow, Along: shallow ? foot.X : foot.Z, Across: shallow ? foot.Z : foot.X,
                Home: shallow ? wall.Anchor.Z : wall.Anchor.X);
        })).ToArray();
        var ranks = lines.GroupBy(line => (line.Shallow, Cell: (int)Math.Floor(line.Along / Along))).ToDictionary(group => group.Key, group => group.ToArray());
        var settled = new Dictionary<(Wall, int), float>();
        foreach (var line in lines)
        {
            var cell = (int)Math.Floor(line.Along / Along);
            var near = Enumerable.Range(cell - 1, 3).SelectMany(at => ranks.GetValueOrDefault((line.Shallow, at)) ?? []).Where(other =>
                Math.Abs(other.Along - line.Along) <= Along && Math.Abs(other.Home - line.Home) <= (line.Shallow ? Beside : Beside * 1.8f) &&
                Math.Abs(other.Across - line.Across) <= Astray).Select(other => other.Across).Order().ToArray();
            // A foot can only be hidden or missing, never too low, so the lower ones of a row tell where it stands.
            // Lower in the picture is nearer: towards positive Z for one axis, towards negative X for the other.
            settled[(line.Wall, line.Index)] = near[line.Shallow ? (near.Length - 1) * 3 / 4 : near.Length / 4] - line.Across;
        }
        // Walls that carry on from one another are one wall: the whole length of it stands on one line.
        static string Family(Wall wall)
        {
            var name = wall.Key[..wall.Key.IndexOf(':')];
            name = name[(name.LastIndexOfAny(['\\', '/']) + 1)..];
            var end = name.IndexOf('.');
            if (end < 0) end = name.Length;
            while (end > 0 && char.IsDigit(name[end - 1])) end--;
            return name[..end];
        }
        var stands = lines.Select((line, at) =>
        {
            var run = line.Wall.Drawing.Runs[line.Index];
            Vector3 a = Point(line.Wall.Drawing, run, run.From, run.Foot) + line.Wall.Anchor, b = Point(line.Wall.Drawing, run, run.To, run.Foot) + line.Wall.Anchor;
            float from = line.Shallow ? a.X : a.Z, to = line.Shallow ? b.X : b.Z;
            return (line.Wall, line.Index, line.Shallow, line.Across, Stood: line.Across + settled[(line.Wall, line.Index)], From: Math.Min(from, to), To: Math.Max(from, to), Family: Family(line.Wall), run.Open);
        }).ToArray();
        var lead = Enumerable.Range(0, stands.Length).ToArray();
        int Lead(int at)
        {
            while (lead[at] != at) at = lead[at] = lead[lead[at]];
            return at;
        }
        foreach (var side in Enumerable.Range(0, stands.Length).GroupBy(at => stands[at].Shallow))
        {
            var order = side.OrderBy(at => stands[at].From).ToArray();
            for (var one = 0; one < order.Length; one++)
                for (var two = one + 1; two < order.Length && stands[order[two]].From < stands[order[one]].To + .2f; two++)
                {
                    var (a, b) = (stands[order[one]], stands[order[two]]);
                    if (a.Open == b.Open && Math.Min(a.To, b.To) - b.From < .3f && Math.Abs(a.Stood - b.Stood) < (a.Family == b.Family ? .42f : .2f)) lead[Lead(order[two])] = Lead(order[one]);
                }
        }
        foreach (var row in Enumerable.Range(0, stands.Length).GroupBy(Lead))
        {
            var stood = row.Select(at => stands[at].Stood).Order().ToArray();
            var line = stood[stood.Length / 2];
            var members = row.ToArray();
            foreach (var at in members)
            {
                // A row that wanders goes by its own neighbourhood.
                if (stood[^1] - stood[0] > .8f)
                {
                    var close = members.Where(other => Math.Abs(stands[other].From - stands[at].From) < 5 && Math.Abs(stands[other].Stood - stands[at].Stood) < .45f).Select(other => stands[other].Stood).Order().ToArray();
                    line = close[close.Length / 2];
                }
                settled[(stands[at].Wall, stands[at].Index)] = line - stands[at].Across;
            }
        }
        // A plastered wall is one face from corner to corner: all its pieces stand on the line that most of them stand on.
        // The posts of a yard are drawn with a broad foot, which makes them seem to stand further out.
        var smooth = lines.Where(line => sketch is null && FamilyOf(line.Wall.Key, line.Wall.Drawing.Runs[line.Index]) is { Listed: true })
            .Select(line => (Line: line, At: line.Across + settled[(line.Wall, line.Index)], FamilyOf(line.Wall.Key, line.Wall.Drawing.Runs[line.Index])!.Build)).ToArray();
        foreach (var piece in smooth)
        {
            var row = smooth.Where(other => other.Line.Shallow == piece.Line.Shallow && other.Build == piece.Build && Math.Abs(other.At - piece.At) < (piece.Build == "yard" ? .65f : .3f)).Select(other => other.At).Order().ToArray();
            settled[(piece.Line.Wall, piece.Line.Index)] += row[row.Length / 2] - piece.At;
        }
        // Where each run begins and ends on the ground once it stands in its row. Neighbours meet, corners close.
        var spans = lines.Select(line =>
        {
            var run = line.Wall.Drawing.Runs[line.Index];
            var shift = settled[(line.Wall, line.Index)];
            Vector3 a = Point(line.Wall.Drawing, run, run.From - .5f, run.Foot) + line.Wall.Anchor, b = Point(line.Wall.Drawing, run, run.To - .5f, run.Foot) + line.Wall.Anchor;
            return (line.Wall, line.Index, line.Shallow, Across: line.Across + shift, From: line.Shallow ? a.X : a.Z, To: line.Shallow ? b.X : b.Z, Run: run);
        }).ToArray();
        var same = spans.GroupBy(span => (span.Shallow, Cell: (int)Math.Floor(span.Across))).ToDictionary(group => group.Key, group => group.ToArray());
        var turned = spans.GroupBy(span => (span.Shallow, Cell: (int)Math.Floor(span.From / 4))).ToDictionary(group => group.Key, group => group.ToArray());
        var fitted = new Dictionary<(Wall, int), (int Before, int After, int Top)>();
        foreach (var span in spans)
        {
            var row = Enumerable.Range((int)Math.Floor(span.Across) - 1, 3).SelectMany(cell => same.GetValueOrDefault((span.Shallow, cell)) ?? []).Where(other => (other.Wall != span.Wall || other.Index != span.Index) && Math.Abs(other.Across - span.Across) < .12f).ToArray();
            var pixel = Math.Abs(span.To - span.From) / (span.Run.To - span.Run.From);
            int Reach(float end, float outward)
            {
                if (span.Run.Open) return 0;
                // On to the next wall of the row when there is a sliver of light between them.
                var gap = row.Where(other => !other.Run.Open).SelectMany(other => new[] { other.From, other.To }).Select(at => (at - end) * outward).Where(at => at is > -.02f and < .42f).DefaultIfEmpty(-1).Min();
                if (gap > .004f) return (int)MathF.Ceiling((gap / 2 + .004f) / pixel * 8);
                if (gap >= -.02f) return 1;
                // Round the corner to the far side of the wall that stands across.
                foreach (var other in Enumerable.Range((int)Math.Floor(span.Across / 4) - 2, 5).SelectMany(cell => turned.GetValueOrDefault((!span.Shallow, cell)) ?? []))
                    if (!other.Run.Open && Math.Abs(other.Across - end) < .34f && span.Across > Math.Min(other.From, other.To) - .34f && span.Across < Math.Max(other.From, other.To) + .34f)
                        return (int)MathF.Round(((other.Across - end) * outward + policy.VaultWallThickness / 2 - .006f) / pixel * 8);
                return 0;
            }
            var way = Math.Sign(span.To - span.From);
            var height = span.Run.Foot - span.Run.Rise;
            var level = row.Where(other => !other.Run.Open && Math.Abs(other.Run.Foot - other.Run.Rise - height) < 7 && Math.Min(Math.Abs(other.From - span.To), Math.Abs(other.To - span.From)) < 3).Select(other => other.Run.Foot - other.Run.Rise).Append(height).Order().ToArray();
            fitted[(span.Wall, span.Index)] = (Reach(span.From, -way), Reach(span.To, way), span.Run.Open ? 0 : (int)MathF.Round(level[level.Length / 2]));
        }
        // Mud brick goes round its corners in one piece, so every stretch has to know which way the next one turns.
        var rounded = new Dictionary<(Wall, int), Ends>();
        ClassicWallPiece? PieceOf(string key, Run run) => FamilyOf(key, run)?.Piece(key[..key.IndexOf(':')]);
        // What is only drawn above a gate says nothing of where it stands. The gate is built from both its sides.
        bool Above(string key, Run run) => sketch is null && PieceOf(key, run)?.Kind == ClassicWallPiece.Above;
        var listed = spans.Where(span => sketch is null && !Above(span.Wall.Key, span.Run) && FamilyOf(span.Wall.Key, span.Run) is { Listed: true }).Select(span => (Span: span, Family: FamilyOf(span.Wall.Key, span.Run)!,
            Low: Math.Min(span.From, span.To), High: Math.Max(span.From, span.To))).ToArray();
        foreach (var (span, family, low, high) in listed)
        {
            // Of one row are those that stand on one line, whichever of their two sides is drawn.
            var row = listed.Where(other => other.Span.Shallow == span.Shallow && other.Family.Build == family.Build && Math.Abs(other.Span.Across - span.Across) < .5f && (other.Span.Wall != span.Wall || other.Span.Index != span.Index)).ToArray();
            var across = listed.Where(other => other.Span.Shallow != span.Shallow && other.Family.Build == family.Build).ToArray();
            // The front looks towards +Z on one axis and towards -X on the other.
            var open = (span.Shallow ? 1 : -1) * (family.Outside == "back" ? -1 : 1);
            (ClassicWallEnd, float) End(float end, int way)
            {
                // The drawings of two neighbours overlap where a frame stands out from both, or leave a crack.
                const float crack = .45f, longer = .2f;
                var next = row.Where(other => way > 0 ? other.High > end + longer && other.Low < end + crack && other.Low > low : other.Low < end - longer && other.High > end - crack && other.High < high)
                    .Select(other => way > 0 ? other.Low : other.High).OrderBy(at => Math.Abs(at - end)).ToArray();
                if (next.Length > 0) return (ClassicWallEnd.Straight, (end + next[0]) / 2);
                // Within a house the front hides where the walls behind it meet, so the original does not draw them up to there.
                var reach = family.Build is "house" or "logs" ? 1.6f : 1.05f;
                var start = way > 0 ? low : high;
                var turns = across.Where(other => Math.Abs(other.Span.Across - end) < reach && (other.Span.Across - start) * way > longer && other.Low - reach < span.Across && other.High + reach > span.Across).ToArray();
                if (turns.Length == 0 && PieceOf(span.Wall.Key, span.Run) is { Kind: "gate" or "portal" or "entrance" or "bay" } gate &&
                    Mathf.Lerp(span.From, span.To, (gate.Column - span.Run.From) / (span.Run.To - span.Run.From)) is var arch && (arch - end) * way > 0) return (ClassicWallEnd.Straight, arch);
                if (turns.Length == 0) return (ClassicWallEnd.Free, end);
                var line = turns.MinBy(other => Math.Abs(other.Span.Across - end)).Span.Across;
                var away = across.Where(other => Math.Abs(other.Span.Across - line) < .2f && other.Low - reach < span.Across && other.High + reach > span.Across).Average(other => (other.Low + other.High) / 2) - span.Across;
                return (away * open < 0 ? ClassicWallEnd.Outer : ClassicWallEnd.Inner, line);
            }
            var (left, from) = End(low, -1);
            var (right, to) = End(high, 1);
            rounded[(span.Wall, span.Index)] = new(left, from, right, to);
        }
        foreach (var span in spans.Where(span => !span.Run.Open && !Above(span.Wall.Key, span.Run)))
        {
            var height = FamilyOf(span.Wall.Key, span.Run)?.Height ?? fitted[(span.Wall, span.Index)].Top / policy.PixelsPerMeter;
            var front = span.Across + (span.Shallow ? .5f : -.5f) * policy.VaultWallThickness;
            _faces.Add((span.Shallow, span.Across, Math.Min(span.From, span.To), Math.Max(span.From, span.To),
                front, span.Wall.Anchor.Y, span.Wall.Anchor.Y + height));
            Tops.Add(span.Shallow ? (new(span.From, span.Across), new(span.To, span.Across), height)
                : (new(span.Across, span.From), new(span.Across, span.To), height));
        }
        foreach (var wall in _walls)
        {
            // The distant town consumes panels only. It never parents individual wall nodes.
            var root = sketch is null ? new Node3D { Position = wall.Anchor } : null;
            for (var index = 0; index < wall.Drawing.Runs.Length; index++)
            {
                var run = wall.Drawing.Runs[index];
                var pixels = settled[(wall, index)] * (run.Slope == Shallow ? 16 : -16 * MathF.Sqrt(3));
                var lift = (int)MathF.Round(pixels * 16);
                var (before, after, top) = fitted[(wall, index)];
                if (sketch is not null)
                {
                    sketch.Add(Flat($"{wall.Key}/{index}", wall.Drawing, run, lift / 16f, before / 8f, after / 8f, top, wall.Anchor));
                    continue;
                }
                if (Above(wall.Key, run)) continue;
                var family = FamilyOf(wall.Key, run);
                if (family is null && IsCloth(wall.Key))
                {
                    // Geometry depends on this tent's canopy, even when another
                    // tent uses the same painted panel and map orientation.
                    var cloth = new MeshInstance3D();
                    root!.AddChild(cloth);
                    var slot = index;
                    _skirts.Add(cover => cloth.Mesh = Shape(wall.Key, slot, wall.Drawing, run,
                        lift / 16f, before / 8f, after / 8f, top, null, 0, cover, wall.Anchor));
                    continue;
                }
                if (family is not null) BuiltRuns++;
                // Vary the construction independently of load order, while sharing meshes on large maps.
                var number = family is null ? 0 : (int)(8 * ClassicCountryMap.Hash(
                    Mathf.RoundToInt(wall.Anchor.X * 10), Mathf.RoundToInt(wall.Anchor.Z * 10), index));
                Ends? ends = rounded.TryGetValue((wall, index), out var turn) ? turn : null;
                var key = (wall.Key, index, lift, before, after, top, number, ends is null ? "" : $"{ends} {wall.Anchor}");
                if (!_meshes.TryGetValue(key, out var mesh))
                    _meshes.Add(key, mesh = Shape(wall.Key, index, wall.Drawing, run, lift / 16f, before / 8f, after / 8f, top, family, number, anchor: wall.Anchor, ends: ends));
                root!.AddChild(new MeshInstance3D { Mesh = mesh });
            }
            if (root is not null) wall.Place(root);
        }
        _walls.Clear();
    }

    // A point of the straightened picture in the world, for a foot this far down the original picture.
    private Vector3 Point(Drawing drawing, Run run, float x, float foot, float height = 0)
    {
        var ground = ClassicMapProjection.World(4816 + drawing.Edge + x, 11 + drawing.Top + foot + run.Slope * x);
        return new((float)ground.X, height / policy.PixelsPerMeter, (float)ground.Z);
    }

    private static Drawing? Read(Fallout1NativeFrmFrame frame, Texture2D picture, float? along = null, bool fence = false, bool cloth = false, ClassicWallPiece? met = null)
    {
        int width = frame.Width, height = frame.Height;
        using var image = picture.GetImage();
        var pixels = new Color[width, height];
        var solid = 0;
        for (var x = 0; x < width; x++)
            for (var y = 0; y < height; y++)
                if (frame.PaletteIndexes[y * width + x] != 0)
                {
                    pixels[x, y] = image.GetPixel(x, y) with { A = 1 };
                    solid++;
                }
        if (solid < 8) return null;
        float Light(int x, int y) => x < 0 || y < 0 || x >= width || y >= height || pixels[x, y].A == 0 ? -.35f : pixels[x, y].Luminance;
        // Along its own axis a wall repeats itself; across the other one it does not.
        float[] Strain(float slope) => [.. Enumerable.Range(0, width).Select(x => x + Stride >= width ? 0 :
            Enumerable.Range(-Stride, height + 2 * Stride).Sum(y => Math.Abs(Light(x, y) - Light(x + Stride, y + (int)(Stride * slope)))))];
        float[] shallow = Strain(Shallow), steep = Strain(Steep);
        float a = shallow.Sum(), b = steep.Sum();
        (int From, int To, float Slope)[] best = [(0, width, along ?? (a <= b ? Shallow : Steep))];
        // A corner has to be plainly better than one straight wall.
        var least = Math.Min(a, b) * .8f;
        if (met?.Arms is { } arms) best = [.. arms.Select(arm => (arm.From, Math.Min(arm.To, width), arm.Way == "along x" ? Shallow : Steep))];
        for (var turn = ShortestSide; met is null && along is null && turn <= width - ShortestSide; turn++)
        {
            float before = 0, after = 0, across = 0, beyond = 0;
            for (var x = 0; x < width; x++) if (x < turn)
            {
                before += shallow[x];
                across += steep[x];
            }
            else
            {
                after += steep[x];
                beyond += shallow[x];
            }
            if (before + after < least)
            {
                least = before + after;
                best = [(0, turn, Shallow), (turn, width, Steep)];
            }
            if (across + beyond < least)
            {
                least = across + beyond;
                best = [(0, turn, Steep), (turn, width, Shallow)];
            }
        }
        var runs = new List<Run>();
        foreach (var part in best)
        {
            var feet = new List<float>();
            float top = float.PositiveInfinity, low = float.NegativeInfinity;
            var filled = 0;
            for (var x = part.From; x < part.To; x++)
            {
                var foot = -1;
                for (var y = 0; y < height; y++)
                {
                    if (pixels[x, y].A == 0) continue;
                    foot = y;
                    filled++;
                    top = Math.Min(top, y - part.Slope * x);
                    low = Math.Max(low, y - part.Slope * x);
                }
                if (foot >= 0) feet.Add(foot - part.Slope * x);
            }
            if (feet.Count == 0) continue;
            feet.Sort();
            // Rails carry their painted shadow along; the light throws a real one. Wire is as dark as a shadow all over.
            var open = fence || !cloth && filled < .62f * (part.To - part.From) * (low - top);
            var bright = 0;
            for (var x = part.From; open && x < part.To; x++) for (var y = 0; y < height; y++) if (pixels[x, y].A != 0 && pixels[x, y].Luminance >= Shade) bright++;
            var wire = open && (fence || bright < filled * .5f);
            int first = (int)MathF.Floor(top) - 1, rows = (int)MathF.Ceiling(low) - first + 2;
            var straight = new Color[part.To - part.From, rows];
            for (var x = part.From; x < part.To; x++)
                for (var y = 0; y < height; y++)
                    if (pixels[x, y].A != 0 && !(open && !wire && pixels[x, y].Luminance < Shade))
                        straight[x - part.From, Math.Clamp((int)MathF.Floor(y - part.Slope * x + .5f) - first, 0, rows - 1)] = pixels[x, y];
            runs.Add(new Run { From = part.From, To = part.To, Slope = part.Slope, Foot = feet[(feet.Count - 1) * 19 / 20] + 1, Rise = top, Picture = straight, Lowest = first, Open = open, Wire = wire });
        }
        if (runs.Count == 0) return null;
        // Both sides of a corner stand on the same spot.
        if (met is not null)
        {
            var post = (int)met.Column;
            var foot = Enumerable.Range(0, height).Last(y => pixels[post, y].A != 0) + 1;
            foreach (var run in runs) run.Foot = foot - run.Slope * post;
        }
        else if (runs.Count == 2)
        {
            var turn = runs[1].From;
            var foot = Math.Max(runs[0].Foot + runs[0].Slope * turn, runs[1].Foot + runs[1].Slope * turn);
            foreach (var run in runs) run.Foot = foot - run.Slope * turn;
        }
        return new(-height + frame.DirectionY + frame.FrameY, [.. runs]) { Edge = -width / 2f + frame.DirectionX + frame.FrameX, Sure = met is not null || Math.Abs(a - b) > .3f * Math.Max(a, b) && !runs[0].Open };
    }

    // The outline of a run in its straightened picture. Solid walls are squared; what is broken or wired stays as drawn.
    private static List<Vector2[]> Edges(Run run)
    {
        if (run.Outline is not null) return run.Outline;
        int width = run.To - run.From, rows = run.Picture.GetLength(1);
        var filled = new bool[width, rows];
        for (var x = 0; x < width; x++) for (var y = 0; y < rows; y++) filled[x, y] = run.Picture[x, y].A != 0;
        var loops = ClassicOutline.Trace(run.Open ? filled : ClassicOutline.Clean(filled), run.Open ? .72f : 1.25f, run.Open ? 2 : 9);
        if (!run.Open)
        {
            ClassicOutline.Square(loops, 2.2f);
            if (loops.Count == 0) return run.Outline = loops;
            var points = loops.SelectMany(loop => loop).ToArray();
            float left = points.Min(point => point.X), right = points.Max(point => point.X), low = run.Foot - run.Lowest;
            foreach (var loop in loops)
                for (var at = 0; at < loop.Length; at++)
                {
                    if (loop[at].X - left < 1.6f) loop[at].X = left <= 1.6f ? 0 : left; else if (right - loop[at].X < 1.6f) loop[at].X = right >= width - 1.6f ? width : right;
                    // Down to the ground and a little into it.
                    if (loop[at].Y > low - 4.5f) loop[at].Y = low + 2;
                }
        }
        return run.Outline = loops;
    }

    private Panel Flat(string key, Drawing drawing, Run run, float lift, float before, float after, int height, Vector3 anchor)
    {
        int width = run.To - run.From, rows = run.Picture.GetLength(1);
        var foot = run.Foot + lift;
        float low = run.Foot - run.Lowest, top = run.Open ? 0 : low - height;
        Vector3 At(float x, float y) => anchor + Point(drawing, run, run.From + x - .5f, foot, low - y);
        var normal = (At(1, 0) - At(0, 0)).Normalized().Cross(Vector3.Up).Normalized();
        var painted = 0;
        var room = 0;
        for (var x = 0; x < width; x++) for (var y = Math.Max(0, (int)top); y < Math.Min(rows, (int)low); y++)
        {
            room++;
            if (run.Picture[x, y].A != 0) painted++;
        }
        return new(key, At(-before, top), At(width + after, top), At(width + after, low + 2), At(-before, low + 2), normal * ((run.Open ? Thin : policy.VaultWallThickness) / 2),
            new(.5f / width, Math.Clamp(top / rows, .5f / rows, 1)), new(1 - .5f / width, Math.Clamp(low / rows, 0, 1 - .5f / rows)), run.Picture, run.Open || painted < room * .9f);
    }

    private ClassicTownWall? FamilyOf(string key, Run run) =>
        finishes is null || run.Wire ? null : ClassicTownWalls.Of(key[..key.IndexOf(':')], campaign);

    private ArrayMesh Shape(string key, int index, Drawing drawing, Run run, float lift, float before, float after, int height, ClassicTownWall? family, int number, ClassicCanvasCover? cover = null, Vector3 anchor = default, Ends? ends = null)
    {
        if (run.Open && finishes is not null && ClassicWireFence.Is(key[..key.IndexOf(':')]))
            return (_wire ??= new ClassicWireFence()).Build(run.Picture, run.Foot - run.Lowest, policy.PixelsPerMeter, (x, y) => Point(drawing, run, run.From + x - .5f, run.Foot + lift, run.Foot - run.Lowest - y));
        int width = run.To - run.From, rows = run.Picture.GetLength(1);
        var foot = run.Foot + lift;
        if (family is not null)
        {
            Vector3 Ground(float x) => Point(drawing, run, run.From + x - .5f, foot);
            var plan = ends is { } turn ? Listed(turn) : ClassicWallPlan.FromDrawing(run.Slope == Shallow, Ground(0), Ground(width),
                before, after, run.Picture, run.Foot - run.Lowest, height > 0 ? height : run.Foot - run.Rise,
                policy.PixelsPerMeter, family.Height, number);
            ClassicWallPlan Listed(Ends turn)
            {
                var shallow = run.Slope == Shallow;
                var world = shallow ? anchor.X : anchor.Z;
                float At(float column) => shallow ? Ground(column - run.From).X : Ground(column - run.From).Z;
                return ClassicWallPlan.FromList(new(shallow, shallow ? Ground(0).Z : Ground(0).X), turn.From - world, turn.To - world, family.Height ?? height / policy.PixelsPerMeter,
                    family.Piece(key[..key.IndexOf(':')]) is { } piece && (index == 0 || piece.Kind != "corner") ? piece : null, At, number, turn.Left, turn.Right, world);
            }
            var built = new ClassicTownMesh();
            ClassicTownWalls.Build(family, plan, built);
            // A piece may lie altogether within the gate it is part of.
            if (built.Triangles == 0 && !family.Listed) throw new InvalidDataException($"Empty town wall {key}, stretch {index}.");
            _town ??= ClassicTownSurface.Wear(dress(NativeHold.Keep(new StandardMaterial3D()), false));
            return built.Close(_town);
        }
        var finish = finishes?.Of(key[..key.IndexOf(':')]);
        if (!_surfaces.TryGetValue((key, index), out var surface))
        {
            using var sheet = Image.CreateEmpty(width, rows, false, Image.Format.Rgba8);
            double red = 0, green = 0, blue = 0, count = 0;
            for (var x = 0; x < width; x++)
                for (var y = 0; y < rows; y++)
                {
                    var color = run.Picture[x, y];
                    if (color.A == 0) continue;
                    sheet.SetPixel(x, y, color);
                    red += color.R;
                    green += color.G;
                    blue += color.B;
                    count++;
                }
            if (finishes is not null)
            {
                var spread = (Color[,])run.Picture.Clone();
                ClassicOutline.Spread(spread);
                for (var x = 0; x < width; x++) for (var y = 0; y < rows; y++) sheet.SetPixel(x, y, spread[x, y] with { A = 1 });
                sheet.GenerateMipmaps();
            }
            else sheet.FixAlphaEdges();
            var tone = count == 0 ? Colors.Gray : new Color((float)(red / count), (float)(green / count), (float)(blue / count));
            surface = (dress(NativeHold.Keep(new StandardMaterial3D { AlbedoTexture = NativeHold.Keep(ImageTexture.CreateFromImage(sheet)), Roughness = .9f }), true),
                dress(NativeHold.Keep(new StandardMaterial3D { AlbedoColor = tone, Roughness = .94f }), false));
            if (finishes is not null)
            {
                // Rails, wire and signs keep their own paint; what is not known gets the plain finish of the list.
                var cloth = finish?.Canvas == true;
                finishes.Apply(surface.Face, run.Wire && !cloth ? null : finish);
                finishes.Apply(surface.Edge, run.Wire && !cloth ? null : finish);
            }
            _surfaces.Add((key, index), surface);
        }

        Vector3 At(float x, float y) => Point(drawing, run, run.From + x - .5f, foot, foot - run.Lowest - y);
        var normal = (At(1, 0) - At(0, 0)).Normalized().Cross(Vector3.Up).Normalized();
        var ahead = (At(1, 0) - At(0, 0)).Normalized();
        // Black fill stands in one line with the walls it backs. It keeps a finger's breadth inside them, so that the wall is what shows.
        var fill = System.IO.Path.GetFileName(key[..key.IndexOf(':')].Replace('\\', '/')).StartsWith("black", StringComparison.OrdinalIgnoreCase);
        var half = normal * ((run.Wire ? .02f : run.Open ? Thin : policy.VaultWallThickness - (fill ? .036f : 0)) / 2);
        var face = new Faces();
        var edge = new Faces();
        var loops = Edges(run).Select(loop => loop.ToArray()).ToList();
        var top = foot - lift - run.Lowest - height + (fill ? .8f : 0);
        if (!run.Open)
            foreach (var loop in loops)
                for (var at = 0; at < loop.Length; at++)
                {
                    if (loop[at].Y < run.Rise - run.Lowest + 2.6f) loop[at].Y = top; // One height along the row.
                    if (loop[at].X <= .01f) loop[at].X -= before; else if (loop[at].X >= width - .01f) loop[at].X += after;
                }
        loops = [.. loops.Select(ClassicOutline.Slitless).Where(loop => loop.Length > 2)];
        Vector2 Spot(float across, float along) => new(Math.Clamp(across / width, .5f / width, 1 - .5f / width), Math.Clamp(along / rows, .5f / rows, 1 - .5f / rows));
        if (cover != null && loops.Count > 0)
        {
            Vector3 Foot(float x) => anchor + Point(drawing, run, run.From + x - .5f, foot);
            return ClassicCanvasPanels.Hang(cover, loops, Foot, Spot, normal, anchor, policy.RoofSoffit, surface.Face);
        }
        foreach (var (left, right, above, below) in ClassicOutline.Pieces(loops))
            foreach (var side in new[] { -1, 1 })
                face.Quad(At(left, above.X) + half * side, At(right, above.Y) + half * side, At(right, below.Y) + half * side, At(left, below.X) + half * side,
                    normal * side, Spot(left, above.X), Spot(right, above.Y), Spot(right, below.Y), Spot(left, below.X));
        foreach (var loop in loops)
            for (var at = 0; at < loop.Length; at++)
            {
                Vector2 a = loop[at], b = loop[(at + 1) % loop.Length];
                Vector3 from = At(a.X, a.Y), to = At(b.X, b.Y);
                if (from.DistanceTo(to) < .001f) continue;
                // Filled is to the right of the way with Y downwards: out is to its left.
                var out_ = (ahead * (b - a).Normalized().Y + Vector3.Up * (b - a).Normalized().X).Normalized();
                edge.Quad(from - half, to - half, to + half, from + half, out_);
            }
        var mesh = NativeHold.Keep(new ArrayMesh());
        face.Close(mesh, surface.Face);
        edge.Close(mesh, surface.Edge);
        return mesh;
    }
}
