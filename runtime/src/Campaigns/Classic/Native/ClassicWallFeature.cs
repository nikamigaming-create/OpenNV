using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>How a stretch of wall ends: it goes on, stops, or turns away from the open air or towards it.</summary>
internal enum ClassicWallEnd { Straight, Free, Outer, Inner }

/// <summary>What one original picture shows of a wall.</summary>
/// <param name="Art">Which pictures.</param>
/// <param name="Kind">What is in the wall there, a name of <see cref="ClassicWallFeature"/>; null for plain wall.</param>
/// <param name="Column">Where its middle is, in columns of the picture. It may lie in the neighbour's picture.</param>
/// <param name="From">The first column that is wall. What stands out beside it belongs to the frame.</param>
/// <param name="To">The column behind the last.</param>
/// <param name="Arms">Of railings that meet at a post in this picture: which way each goes from there, and through which columns. The post stands at the column.</param>
internal sealed record ClassicWallPiece(string Art, string? Kind = null, float Column = 0, int From = 0, int To = int.MaxValue, ClassicWallArm[]? Arms = null)
{
    /// <summary>The kind of a picture that shows only what is above a gate.</summary>
    internal const string Above = "above";
}

/// <summary>One of several stretches that a single picture shows, "along x" or "along z" of the map.</summary>
internal sealed record ClassicWallArm(string Way, int From, int To);

/// <summary>One hole through a wall: from where to where, and how low and high it is at every place between.</summary>
internal sealed record ClassicWallHole(float From, float To, Func<float, float> Low, Func<float, float> High, int Steps = 1)
{
    internal float Middle => (From + To) / 2;

    internal IEnumerable<float> Stops => Enumerable.Range(0, Steps + 1).Select(step => Middle - (To - From) / 2 * MathF.Cos(MathF.PI * step / Steps));
}

/// <summary>A door or window of a known kind, as wide and as high as a grown person needs it.</summary>
internal sealed record ClassicWallFeature(string Kind, float Middle, float Half, ClassicWallHole[] Holes, bool Door)
{
    internal const float ArchHalf = .62f, ArchSpring = 1.43f, LogHalf = .56f, LogHigh = 2.08f, WheelRadius = .52f, WheelMiddle = 1.46f;
    internal const float WindowHalf = .64f, WindowSill = 1.0f, WindowSpring = 1.42f, WindowRise = .42f, GateHalf = 2.45f, GateHigh = 2.02f, PostHalf = .27f, DoorwayHalf = .56f, DoorwaySpring = 1.50f;
    internal const float HatchHalf = .60f, HatchSill = .10f, HatchHigh = 2.06f, HatchRound = .26f, PortalHalf = .72f, EntranceHalf = .92f, HouseDoorHalf = .82f, LiftHalf = 1.36f, BunkerDoorHalf = 1.19f, BreachHalf = 1.72f, BreachHigh = 2.06f, GreatGateHalf = 2.2f, PorchHalf = 1.2f, RoundWindowHalf = .82f, RoundWindowMiddle = 1.36f, GreatGateHigh = 2.12f, RoundDoorHalf = 1.43f, RoundDoorMiddle = 1.14f, RoundDoorRise = 1.06f, GlassHalf = .52f, ShopReach = 3.6f, ShopSill = .62f, ShopTop = 1.96f, ShutterHalf = 1.82f, PortalHigh = 2.12f, PortalRound = .16f;
    internal const float BayHalf = 1.88f, BayHigh = 2.05f, BaySlant = .80f;
    internal const float PaneHalf = 2, PaneLow = .98f, PaneHigh = 1.92f, BraceHalf = .82f, LouvreHalf = .30f, PierHalf = .14f, ColumnHalf = .52f;
    internal static readonly (float Low, float High)[] TwoSlots = [(.92f, 1.14f), (1.62f, 1.84f)], OneSlot = [(1.34f, 1.58f)];

    internal float From => Middle - Half;
    internal float To => Middle + Half;

    internal static ClassicWallFeature Of(string kind, float middle, bool alongX)
    {
        ClassicWallFeature Shape(float half, bool door, params ClassicWallHole[] holes) => new(kind, middle, half, holes, door);
        ClassicWallHole Round(float half, float low, float spring, float rise, int steps) => new(middle - half, middle + half, _ => low, along => spring + rise * Bow((along - middle) / half), steps);
        ClassicWallFeature Portal(float half) => Shape(half, true, new ClassicWallHole(middle - half, middle + half, _ => 0, along => PortalHigh - PortalRound + Shoulder(along - middle, half, PortalRound), 12));
        ClassicWallHole Square(float half, float low, float high) => new(middle - half, middle + half, _ => low, _ => high);
        return kind switch
        {
            "arch" => Shape(ArchHalf, true, Round(ArchHalf, 0, ArchSpring, ArchHalf, 14)),
            "doorway" => Shape(DoorwayHalf, true, Round(DoorwayHalf, 0, DoorwaySpring, DoorwayHalf, 14)),
            "hatch" => Shape(HatchHalf, true, new ClassicWallHole(middle - HatchHalf, middle + HatchHalf, _ => HatchSill, along => HatchHigh - HatchRound + Shoulder(along - middle, HatchHalf, HatchRound), 12)),
            "portal" => Portal(PortalHalf),
            "entrance" => Portal(EntranceHalf),
            "bay" => Shape(BayHalf, true, new ClassicWallHole(middle - BayHalf, middle + BayHalf, _ => 0, along => BayHigh - Math.Max(0, Math.Abs(along - middle) - (BayHalf - BaySlant)), 12)),
            "pane" => Shape(PaneHalf, false, Square(PaneHalf, PaneLow, PaneHigh)),
            "brace" or "louvres" or "signal" => Shape(kind == "brace" ? BraceHalf : LouvreHalf, false),
            "logs" => Shape(LogHalf, true, Square(LogHalf, 0, LogHigh)),
            "gate" => Shape(GateHalf, true, Round(GateHalf, 0, 0, GateHigh, 26)),
            "wheel" => Shape(WheelRadius, false, new ClassicWallHole(middle - WheelRadius, middle + WheelRadius,
                along => WheelMiddle - WheelRadius * Bow((along - middle) / WheelRadius), along => WheelMiddle + WheelRadius * Bow((along - middle) / WheelRadius), 16)),
            "window" => Shape(WindowHalf, false, Round(WindowHalf, WindowSill, WindowSpring, WindowRise, 14)),
            "post" or "corner" or "lamps ahead" or "lamps behind" => Shape(PostHalf, false),
            "lift door" => Portal(LiftHalf),
            "round door" => Shape(RoundDoorHalf, true, new ClassicWallHole(middle - RoundDoorHalf, middle + RoundDoorHalf,
                along => RoundDoorMiddle - RoundDoorRise * Bow((along - middle) / RoundDoorHalf), along => RoundDoorMiddle + RoundDoorRise * Bow((along - middle) / RoundDoorHalf), 24)),
            // One of the many panes of a window of any length.
            "glass" => Shape(GlassHalf, false, Square(GlassHalf, PaneLow, PaneHigh)),
            "porch" => Shape(PorchHalf, true, Square(PorchHalf, 0, 2.18f)),
            "round window" => Shape(RoundWindowHalf, false, new ClassicWallHole(middle - RoundWindowHalf, middle + RoundWindowHalf,
                along => RoundWindowMiddle - RoundWindowHalf * Bow((along - middle) / RoundWindowHalf), along => RoundWindowMiddle + RoundWindowHalf * Bow((along - middle) / RoundWindowHalf), 28)),
            "bunker door" => Shape(BunkerDoorHalf, true, Square(BunkerDoorHalf, 0, 1.98f)),
            "breach" => Shape(BreachHalf, true, new ClassicWallHole(middle - BreachHalf, middle + BreachHalf, _ => 0, along => BreachHigh - .9f + Shoulder(along - middle, BreachHalf, .9f) + .09f * (MathF.Sin(along * 6.1f) + .7f * MathF.Sin(along * 10.7f)), 60)),
            ClassicGreatGate.Kind => Shape(GreatGateHalf, true, new ClassicWallHole(middle - GreatGateHalf, middle + GreatGateHalf, _ => 0, along => GreatGateHigh * Bow((along - middle) / GreatGateHalf), 28)),
            "window box" => Shape(.70f, false),
            "emitter" or "guard" or "tank" => Shape(LouvreHalf, false),
            // From the door of the shop its window goes both ways, further to the left.
            "shop front" => Shape(ShopReach, true, Square(.50f, 0, 2.08f), new ClassicWallHole(middle - ShopReach, middle - .58f, _ => ShopSill, _ => ShopTop), new ClassicWallHole(middle + .65f, middle + 2.96f, _ => ShopSill, _ => ShopTop)),
            "shop window" => Shape(.70f, false, Square(.70f, ShopSill, ShopTop)),
            "shutter" => Shape(ShutterHalf, false, new ClassicWallHole(middle - ShutterHalf, middle + ShutterHalf, _ => 0, along => 2.02f - .26f + Shoulder(along - middle, ShutterHalf, .26f), 16)),
            "poster" => Shape(.40f, false),
            "brick" or "engine" => Shape(LouvreHalf, false),
            "house door" => Portal(alongX ? HouseDoorHalf : HouseDoorHalf * .77f),
            "pier" or "pier before a wall" or "pier behind a wall" => Shape(PierHalf, false),
            "column" or "column alone" => Shape(ColumnHalf, false),
            "slots" => Slots(TwoSlots, alongX ? 1.05f : .88f),
            "slot" => Slots(OneSlot, 1.35f),
            _ => throw new InvalidDataException($"Nobody knows how to build a {kind} into a wall."),
        };
        ClassicWallFeature Slots((float Low, float High)[] rows, float half) => Shape(half, false, [.. rows.Select(row => Square(half, row.Low, row.High))]);
    }

    // How much of a rounded corner stands above its foot, so far from the middle of the opening.
    private static float Shoulder(float off, float half, float round) => round * Bow(Math.Max(0, Math.Abs(off) - (half - round)) / round);

    // The upper half of a circle, one wide on either side.
    private static float Bow(float share) => MathF.Sqrt(Math.Max(0, 1 - share * share));
}
