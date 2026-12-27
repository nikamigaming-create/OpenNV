using OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicPortraitFlowContracts
{
    internal static void Run()
    {
        var seated = new ClassicPortraitTake("guest", new(Pose: new(Bend: 32, ArmSpread: .4f)), "lounge");
        var standing = new ClassicPortraitTake("guest", new(Pose: new(Nod: -7)));
        var frame = new ClassicFraming(Takes: [standing, seated]);
        if (frame.Select("Guest", "LOUNGE") != seated || frame.Select("Guest", "outside") != standing ||
            frame.Select("guest", null) != standing || frame.Select("another", "lounge") is not null ||
            frame.Select(null, null) is not null || new ClassicFraming().Select("guest", null) is not null)
            throw new InvalidDataException("Dialogue variants selected the wrong costume or camera.");
        seated.Camera.Pose!.Validate();
        foreach (var pose in new ClassicPortraitPose[] { new(Bend: -90), new(ArmSpread: float.NaN), new(ArmSpread: 1.01f) })
        {
            try { pose.Validate(); }
            catch (InvalidDataException) { continue; }
            throw new InvalidOperationException("Accepted an invalid portrait stance.");
        }
        Console.WriteLine("OPENNV_CLASSIC_PORTRAIT_VARIANTS_PASS selection=6 invalid=3");
        var palette = new byte[768];
        for (var i = 0; i < 256; i++) Array.Fill(palette, (byte)(i / 4), 3 * i, 3);
        var rest = Frame(0, 0, 0);
        var fixedFrame = Frame(0, 0, 0);
        Check(rest.Follow(fixedFrame), 0, 0, 0);
        foreach (var (x, y, roll) in new[] { (1.4, 1.6, 3.04), (-4.7, 3.2, -4.3), (.5, -1.2, 0) })
        {
            var moved = Frame(x, y, roll);
            Check(rest.Follow(moved), x, y, roll);
            Check(rest.Follow(moved, true), 0, 0, 0);
        }
        if (rest.Follow(new([0], 1, 1, -1, -1, palette)).Samples != 0) throw new InvalidDataException("Empty foreground produced motion.");
        Console.WriteLine("OPENNV_CLASSIC_PORTRAIT_FLOW_PASS moving=3 stationary=4 empty=1");
        foreach (var (cycle, mood) in new[] { ("nf1", 0f), ("gf1", 1f), ("bf1", -1f) })
        {
            if (ClassicPortraitExpression.Frame(cycle, 0, 2) != new ClassicPortraitExpression(mood, 0) ||
                ClassicPortraitExpression.Frame(cycle, 1, 2) != new ClassicPortraitExpression(mood, 1) ||
                ClassicPortraitExpression.Frame(cycle, 1, 5).Blink != 0 ||
                ClassicPortraitExpression.Frame(cycle, 1, 8).Blink != 0)
                throw new InvalidDataException($"Idle duration did not select the recorded eyelid cue in {cycle}.");
        }
        foreach (var (cycle, from, to) in new[] { ("ng", 0f, 1f), ("gn", 1f, 0f), ("nb", 0f, -1f), ("bn", -1f, 0f) })
        {
            var samples = Enumerable.Range(0, 9).Select(i => ClassicPortraitExpression.Frame(cycle, i, 9)).ToArray();
            if (samples[0].Mood != from || samples[4].Mood != .5f * (from + to) || samples[^1].Mood != to ||
                samples.Any(e => e.Blink != 0 || e.Happy * e.Anger != 0))
                throw new InvalidDataException($"Reaction timing did not follow {cycle}.");
        }
        if (ClassicPortraitExpression.Frame("gp", 1, 9).Happy != .5f ||
            ClassicPortraitExpression.Frame("bp", 1, 9).Anger != .8f ||
            ClassicPortraitExpression.Frame("nf2", 1, 2).Blink != 0)
            throw new InvalidDataException("Idle and speech frames collided.");
        foreach (var (cycle, index, count) in new[] { ("nf1", -1, 2), ("np", 9, 9), ("bn", 0, 0), ("bz", 0, 2), ("np0", 0, 1) })
        {
            try { ClassicPortraitExpression.Frame(cycle, index, count); }
            catch (InvalidDataException) { continue; }
            throw new InvalidOperationException($"Accepted malformed portrait cue {cycle} {index}/{count}.");
        }
        Console.WriteLine("OPENNV_CLASSIC_EXPRESSION_PASS paired=3 reactions=4 invalid=5");

        ClassicPortraitPlate Frame(double dx, double dy, double degrees)
        {
            var pixels = new byte[388 * 200];
            var (s, c) = Math.SinCos(Math.PI / 180 * degrees);
            for (var y = 0; y < 200; ++y)
                for (var x = 0; x < 388; ++x)
                {
                    var u = x + .5 - 194;
                    var v = y + .5 - ClassicPortraitPlate.Brow;
                    if (y < 124)
                    {
                        var (a, b) = (u - dx, v - dy);
                        u = a * c + b * s;
                        v = -a * s + b * c;
                        if (Math.Abs(u) > 54) continue;
                    }
                    pixels[y * 388 + x] = (byte)(120 + 45 * Math.Sin(u / 4 + v / 8) + 36 * Math.Cos(v / 5 - u / 6) +
                        21 * Math.Cos(.62 * u) * Math.Sin(.56 * v));
                }
            return new(pixels, 388, 200, 0, 0, palette);
        }

        static void Check(ClassicPortraitFlow f, double x, double y, double roll)
        {
            if (f.Samples < 100 || Math.Abs(f.X - x) > .12 || Math.Abs(f.Y - y) > .12 ||
                Math.Abs(f.Approach) > .005 || Math.Abs(f.Roll - roll) > .15)
                throw new InvalidDataException($"Measured {f} for {x}, {y}, {roll}");
        }
    }
}
