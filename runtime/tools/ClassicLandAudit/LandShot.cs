using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>One shot of the wildlife film: a moment, a place to watch it from, and the way of the camera through it, picture by picture.</summary>
internal sealed class LandShot
{
    private const float PicturesASecond = 1 / LandDiary.Step;
    // Seconds.
    private const float SteadyHand = .42f, SteadyLens = 1.1f, LooksAhead = .4f, Swoop = 12;
    // Metres.
    private const float WidestGroup = 11, SwoopFrom = 190, SwoopHigh = 44, SwoopOver = 9, Slides = .1f;

    internal LandMoment Moment { get; }
    internal WildlifeHide.Place Place { get; }
    internal WildlifeView[] Way { get; }

    /// <param name="swoop">Whether the camera comes down out of the sky to its place first.</param>
    internal LandShot(LandMoment moment, WildlifeHide.Place place, LandHide hide, ClassicCountry country, bool swoop)
    {
        (Moment, Place) = (moment, place);
        var pictures = (int)(moment.Length * PicturesASecond);
        var focus = new Vector3[pictures];
        var high = new float[pictures];
        for (var picture = 0; picture < pictures; picture++) (focus[picture], high[picture]) = Frame(moment, hide, place.Eye, moment.From + picture * LandDiary.Step);
        focus = WildlifeLens.Calm(focus, SteadyHand * PicturesASecond);
        high = WildlifeLens.Calm(high, SteadyLens * PicturesASecond);
        var eyes = swoop ? Descent(place.Eye, focus[0], country, pictures) : Slide(place.Eye, focus[pictures / 2], pictures);
        Way = new WildlifeView[pictures];
        for (var picture = 0; picture < pictures; picture++)
        {
            var share = picture / (float)pictures;
            // It comes a little closer all the while.
            var wide = high[picture] * Mathf.Lerp(1.12f, .94f, Mathf.SmoothStep(0, 1, share));
            var ahead = focus[Math.Min(pictures - 1, picture + (int)(LooksAhead * PicturesASecond))];
            var look = focus[picture].Lerp(ahead, .8f) + Vector3.Up * wide * .07f;
            if (swoop) wide = Mathf.Lerp(eyes[picture].DistanceTo(look) * 1.05f, wide, Mathf.SmoothStep(.35f, 1, picture / (Swoop * PicturesASecond)));
            Way[picture] = new(eyes[picture], look, wide, Math.Max(1.2f, high[picture] * .45f));
        }
    }

    /// <summary>How much of the picture an animal should fill in each kind of shot, as the height of the picture over its own.</summary>
    private static float Room(string kind) => kind switch { "portrait" => 1.75f, "kill" => 2.3f, "feast" => 2.2f, "walk" => 2.4f, "drift" => 4.2f, "hunt" or "flight" => 2.9f, _ => 2.9f };

    // Everybody who matters is in the picture, as long as they are close enough together; else the first of them leads.
    private static (Vector3 Focus, float High) Frame(LandMoment moment, LandHide hide, Vector3 eye, float seconds)
    {
        var bodies = moment.Who.Select(actor => (At: hide.Body(actor, seconds), actor.Long)).ToArray();
        var lead = bodies[0].At;
        var across = (lead - eye).Cross(Vector3.Up).Normalized();
        var (least, most) = (-bodies[0].Long / 2, bodies[0].Long / 2);
        foreach (var (at, length) in bodies.Skip(1))
        {
            var side = (at - lead).Dot(across);
            if (Math.Max(most, side + length / 2) - Math.Min(least, side - length / 2) > WidestGroup) continue;
            (least, most) = (Math.Min(least, side - length / 2), Math.Max(most, side + length / 2));
        }
        const float shape = 16f / 9;
        var tallest = moment.Kind is "hunt" or "kill" or "feast" ? moment.Who.Max(actor => actor.Tall) : moment.Who[0].Tall;
        var high = Math.Max(tallest * Room(moment.Kind), (most - least) * 1.35f / shape);
        return (lead + across * (least + most) / 2, high);
    }

    // On a rail so short that one only feels it.
    private static Vector3[] Slide(Vector3 eye, Vector3 at, int pictures)
    {
        var across = (at - eye).Cross(Vector3.Up).Normalized();
        return [.. Enumerable.Range(0, pictures).Select(picture => eye + across * (picture / (float)pictures - .5f) * pictures * LandDiary.Step * Slides)];
    }

    // Down in a wide bend, fast at first and gently in the end, always clear of the hills.
    private static Vector3[] Descent(Vector3 eye, Vector3 at, ClassicCountry country, int pictures)
    {
        var away = ((eye - at) with { Y = 0 }).Normalized();
        var start = eye + away.Rotated(Vector3.Up, .6f) * SwoopFrom + Vector3.Up * SwoopHigh;
        var bend = eye + away * 75 + Vector3.Up * 13;
        var way = new Vector3[pictures];
        var least = new float[pictures];
        for (var picture = 0; picture < pictures; picture++)
        {
            var there = 1 - MathF.Pow(1 - Math.Min(1, picture / (Swoop * PicturesASecond)), 2.3f);
            way[picture] = start.Lerp(bend, there).Lerp(bend.Lerp(eye, there), there);
            var low = Mathf.Lerp(SwoopOver, eye.Y - country.Foot(eye).Y, Mathf.SmoothStep(.5f, 1, there));
            least[picture] = Math.Max(0, country.Foot(way[picture]).Y + low - way[picture].Y);
        }
        // It rises before a hill, not at it.
        var reach = (int)(.7f * PicturesASecond);
        var early = Enumerable.Range(0, pictures).Select(picture => least[Math.Max(0, picture - reach)..Math.Min(pictures, picture + reach)].Max()).ToArray();
        var lift = WildlifeLens.Calm(early, .4f * PicturesASecond);
        for (var picture = 0; picture < pictures; picture++) way[picture] += Vector3.Up * lift[picture];
        return way;
    }
}
