using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicSupportProbe
{
    internal static void Run()
    {
        // A raised triangle leaves half of the square empty. A box-only support
        // query would leave both test pieces suspended.
        var support = new ClassicSiteSupport();
        var baseShape = new ClassicSiteSurface(new(Vector3.Zero, new(2, 2, 2)),
            [new(0, 2, 0), new(2, 2, 0), new(0, 2, 2)]);
        support.Add(baseShape, Transform3D.Identity);
        var load = new ClassicSiteSurface(new(Vector3.Zero, Vector3.One * .1f),
            [Vector3.Zero, new(.1f, 0, 0), new(0, 0, .1f)]);
        var raised = ClassicSiteThing.Read("vehicles/boxcar 0,0,0,3");
        Transform3D Settle(float x, float z) => support.Place(raised, load, new(Basis.Identity, new(x, 3, z)), _ => .25f);
        if (Settle(.5f, .25f).Origin.Y != 2 || Settle(1.75f, 1.75f).Origin.Y != .25f)
            throw new InvalidDataException("A stacked object missed the deck or rested on empty space.");

        var wheels = new ClassicSiteSurface(new(new(-1, 0, -2), new(2, 1, 4)),
            [new(-1, 0, -2), new(1, 0, -2), new(-1, 0, 2), new(1, 0, -2), new(1, 0, 2), new(-1, 0, 2)]);
        static float Bank(Vector2 p) => .085f * p.X - .07f * p.Y;
        var settled = new ClassicSiteSupport().Place(raised, wheels, Transform3D.Identity, Bank);
        foreach (var point in wheels.Faces.Select(v => settled * v))
            if (Math.Abs(point.Y - Bank(new(point.X, point.Z))) > .002f)
                throw new InvalidDataException("A wheel failed to meet the sloping street.");
        var tilted = ClassicSiteThing.Read("vehicles/boxcar 0,0,0,1,1,0,87");
        var overturned = new Transform3D(new Basis(Vector3.Back, Mathf.DegToRad(87)), Vector3.Zero);
        if (new ClassicSiteSupport().Place(tilted, wheels, overturned, Bank).Basis != overturned.Basis)
            throw new InvalidDataException("Ground contact rotated an explicitly tilted wreck.");

        var sunken = ClassicSiteThing.Read("vehicles/boxcar 0,0,0,-1");
        var fixedPose = new Transform3D(Basis.Identity, Vector3.Down);
        if (support.Place(sunken, load, fixedPose, _ => 0) != fixedPose ||
            support.Place(ClassicSiteThing.Read("=vehicles/boxcar 0,0,0,2"), load, fixedPose, _ => 0) != fixedPose)
            throw new InvalidDataException("A deliberate burial or original pivot was moved.");

        var line = new ClassicSiteSurface(new(Vector3.Zero, new(.02f, 3, .02f)),
            [Vector3.Zero, new(.02f, 0, .02f), new(0, 3, 0)]);
        var end = ClassicSiteThing.Read("own:hanging_rope 0,0,0,2");
        var tied = support.Place(end, line, new(Basis.Identity, new(1, 2, 0)), _ => 0);
        var knot = tied * new Vector3(0, 3, 0);
        if (knot.DistanceTo(new(1, 2, 0)) > .02f || tied.Origin.Y < 0)
            throw new InvalidDataException("The attachment missed its support or passed through the ground.");
        var loose = new ClassicSiteSupport().Place(end, line, new(Basis.Identity, new(1, 2, 0)), _ => .5f);
        if (Math.Abs(loose.Basis.Y.Y) > .001f || Math.Abs(line.Faces.Min(p => (loose * p).Y) - .5f) > .001f)
            throw new InvalidDataException("The unattached line is not resting on the ground.");
        var elevatedPivot = new ClassicSiteSurface(new(new(-.25f, -.7f, -.1f), new(.5f, 1.2f, .4f)),
            [new(-.25f, -.7f, 0), new(.25f, -.7f, 0), new(0, .5f, 0)]);
        var buried = ClassicSiteThing.Read("clutter/skeleton/bone 0,0,0,-.125");
        var foot = support.Place(buried, elevatedPivot, new(Basis.Identity, new(0, 1, 0)), _ => .75f);
        if (Math.Abs(elevatedPivot.Faces.Min(v => (foot * v).Y) - .625f) > .0001f)
            throw new InvalidDataException("Burial was measured at the pivot of a skeleton.");
        Suspensions();
        Console.WriteLine("OPENNV_CLASSIC_SITE_SUPPORT_PASS deck=true open=true pivot=true buried=true tied=true loose=true slings=true suspended=true");
    }

    private static void Suspensions()
    {
        var supports = new ClassicSiteSupport();
        var hook = new ClassicSiteSurface(new(Vector3.Zero, new(.1f, 0, .1f)),
            [Vector3.Zero, new Vector3(.1f, 0, 0), new Vector3(0, 0, .1f)]);
        supports.Add(hook, new(Basis.Identity, new(0, 8, 0)));
        for (var side = -1; side <= 1; side += 2) supports.Add(hook, new(Basis.Identity, new(side * .9f, 1.8f, 0)));
        var ropes = new ClassicSiteSurface(new(new(-2.5f, 0, -.1f), new(5, 3.5f, .2f)), []);
        var pair = supports.Haul(ropes, new(Basis.Identity, new(0, 2, 0)), _ => 0);
        if (pair.Length != 2 || pair[0].Upper != pair[1].Upper || pair[0].Upper.Y != 8 ||
            pair[0].Lower.X >= -.75f || pair[1].Lower.X <= .75f || pair.Any(line => Math.Abs(line.Lower.Y - 1.8f) > .001f))
            throw new InvalidDataException("The slings missed the hook or their separate load points.");
        foreach (var cable in pair)
        {
            var foot = new Vector3(-2.4f, -.05f, 0);
            var tip = foot + Vector3.Up * 3.5f;
            var first = cable.Section(foot, 3.5f, 1, 0, 2);
            var last = cable.Section(foot, 3.5f, 1, 1, 2);
            if ((first * foot).DistanceTo(cable.Lower) > .023f || (last * tip).DistanceTo(cable.Upper) > .023f ||
                (first * tip).DistanceTo(last * foot) > .044f || first.Basis.Determinant() <= 0)
                throw new InvalidDataException("A fitted cable lost an attachment or broke between turns.");
        }
        var line = new ClassicSiteSurface(new(new(-.9f, 0, 0), new(1.8f, 1.2f, .1f)),
            [new(-.9f, 1.2f, 0), new(.9f, 1.2f, 0), Vector3.Zero]);
        var fitted = supports.Festoon(line, new(Basis.Identity, new(0, .65f, 0)), _ => 0);
        if (fitted.Basis.Y != Vector3.Up || line.Faces.Take(2).Any(p => Math.Abs((fitted * p).Y - 1.8f) > .001f))
            throw new InvalidDataException("A line did not sag between two real supports.");
    }
}
