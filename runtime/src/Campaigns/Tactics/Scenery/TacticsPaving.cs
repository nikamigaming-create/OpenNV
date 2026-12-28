using Godot;

namespace OpenNV.Runtime.Campaigns.Tactics.Scenery;

/// <summary>Paving stones cut from a picture of plain stone, for patterns no owned picture shows. The picture fits on to itself on all sides.</summary>
internal static class TacticsPaving
{
    private const int Side = 512;
    /// <summary>How many squares lie along the picture, or along its diagonal each way where they lie aslant.</summary>
    private const int Squares = 8;
    /// <summary>After so many squares along a row a herringbone begins again.</summary>
    private const int Course = 4;
    /// <summary>How far a stone is worn round beside its joint, as a share of its width.</summary>
    private const float Worn = .1f;
    private const float Steepness = 5;
    private static readonly Color Moss = new(.52f, .52f, .3f);

    private readonly record struct Spot(int Stone, bool Along, float FromEdge, float Joint)
    {
        /// <summary>None in the joint, whole on the stone.</summary>
        internal float Height => Mathf.SmoothStep(Joint * .5f, Joint + Worn, FromEdge);
    }

    /// <summary>The colours of the stones, each cut from another place of the grain and a little lighter or darker than the next.</summary>
    internal static Image Colours(Image grain, TacticsLaying laying) => Drawn((x, y) =>
    {
        var spot = At(laying, x, y);
        var shade = .9f + .2f * Chance(spot.Stone);
        var from = new Vector2I((int)(Chance(spot.Stone + 1) * Side), (int)(Chance(spot.Stone + 2) * Side));
        var stone = grain.GetPixelv(new Vector2I(Mathf.PosMod((spot.Along ? x : y) + from.X, Side), Mathf.PosMod((spot.Along ? y : x) + from.Y, Side))) * shade;
        return (stone * Moss).Lerp(stone, spot.Height) with { A = 1 };
    });

    /// <summary>The lean of the stones towards their joints, with their shine behind it as in the bumps of the owned pictures.</summary>
    internal static Image Bumps(TacticsLaying laying) => Drawn((x, y) =>
    {
        var lean = new Vector3(Height(x - 1, y) - Height(x + 1, y), Height(x, y - 1) - Height(x, y + 1), 1 / Steepness).Normalized();
        return new Color(lean.X * .5f + .5f, lean.Y * .5f + .5f, lean.Z * .5f + .5f, .2f);

        float Height(int right, int down) => At(laying, right, down).Height;
    });

    private static Image Drawn(Func<int, int, Color> colour)
    {
        var image = Image.CreateEmpty(Side, Side, false, Image.Format.Rgba8);
        for (var y = 0; y < Side; y++)
            for (var x = 0; x < Side; x++) image.SetPixel(x, y, colour(x, y));
        return image;
    }

    private static Spot At(TacticsLaying laying, int x, int y) => laying is TacticsLaying.Squares ? InSquares(x, y) : InHerringbone(x, y);

    private static Spot InSquares(int x, int y)
    {
        const float HalfJoint = .04f;
        float across = Mathf.PosMod(x, Side) * (float)Squares / Side, down = Mathf.PosMod(y, Side) * (float)Squares / Side;
        int column = (int)across, row = (int)down;
        float right = across - column, below = down - row;
        return new Spot(column * 1009 + row * 9176, true, Math.Min(Math.Min(right, 1 - right), Math.Min(below, 1 - below)), HalfJoint);
    }

    /// <summary>The stone at a dot of the picture. In each row of squares two lie along it and the next two across, one square further on than in the row before.</summary>
    private static Spot InHerringbone(int x, int y)
    {
        const float HalfJoint = .1f;
        var across = (x + y) * (float)Squares / Side;
        var down = (y - x) * (float)Squares / Side;
        int column = Mathf.FloorToInt(across), row = Mathf.FloorToInt(down);
        float right = across - column, below = down - row;
        var along = Mathf.PosMod(column - row, Course);
        var lies = along < 2;
        if (along == 1) (column, right) = (column - 1, right + 1);
        if (along == 2) (row, below) = (row - 1, below + 1);
        var edge = Math.Min(Math.Min(right, (lies ? 2 : 1) - right), Math.Min(below, (lies ? 1 : 2) - below));
        return new Spot(Number(column, row), lies, edge, HalfJoint);
    }

    /// <summary>One number for a stone and for the same stone where the picture begins again.</summary>
    private static int Number(int column, int row)
    {
        // A step of one picture to the right is Squares columns on and as many rows back; a step down is as many of both on.
        var right = Mathf.FloorToInt((column - row) / (2f * Squares));
        var down = Mathf.FloorToInt((column + row) / (2f * Squares));
        return (column - (right + down) * Squares) * 1009 + (row - (down - right) * Squares) * 9176;
    }

    private static float Chance(int seed) => (float)(new Random(seed).NextDouble());
}
