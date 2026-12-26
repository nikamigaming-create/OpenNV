using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SceneGraph;
using static OpenNV.Runtime.Campaigns.Classic.Films.ClassicFilmLight;

namespace OpenNV.Runtime.Campaigns.Classic.Films;

/// <summary>
/// How the second Fallout begins. In the cinema of a vault a cheerful cartoon explains how one leaves it. Then the great door
/// opens, a family steps into the light, and those who wait outside have not come to welcome them.
/// </summary>
internal sealed partial class ClassicLeavingFilm(ClassicFilmSet set) : ClassicCutFilm(set, Length, darkens: .5f)
{
    private const string Cinema = "cinema", Strip = "strip", Passage = "passage", Hall = "hall", Night = "night", Gun = "gun";
    private const float Length = 167;
    private const float LampsGoOut = 21.4f, StripBegins = 25, FullPicture = 29.4f, Tears = 109.6f, BackInTheRoom = 111, RoomFades = 118.2f;
    private const float PassageSeen = 119, Parts = 121, Apart = 122.8f, TubesWake = 123.6f, PassageFades = 127;
    private const float HallSeen = 128.4f, Pulls = 137, Rolls = 141, Rolled = 148.8f, DayBreaksIn = 148.6f;
    private const float SoldierSeen = 150.2f, SoldierLit = 153.2f, FamilySeen = 155.3f, Waves = 156.6f, Fires = 157.8f, EyesSeen = 160.4f, White = 162.2f, Dark = 163.4f;

    private static readonly Vector3 HallEye = new(-.1f, 2.0f, 7.7f), HallAim = new(-.1f, 2.45f, 0);

    // What is drawn on a card lies between a band above and one below it.
    private const float DrawingFov = 28.7f;
    private static readonly Vector3 Whole = new(0, 0, 1.45f), Near = new(0, -.03f, 1.45f), Drawing = new(0, -.03f, 0);

    protected override ClassicShot[] Shots => Cuts;
    private static readonly ClassicShot[] Cuts =
    [
        new(0, Cinema, new(-1.5f, 2.2f, 5.2f), new(-4.6f, 3.36f, 4.10f), new(-1.7f, 2.25f, 5.1f), new(-4.6f, 3.40f, 4.10f), 25),
        new(17, Cinema, new(.55f, 1.9f, 8.6f), new(.25f, 3.0f, 2), new(.35f, 2.0f, 7.4f), new(.15f, 2.85f, 1), 52),
        new(LampsGoOut, Cinema, new(.35f, 2.0f, 7.4f), new(.15f, 2.85f, 1), new(0, 2.6f, 4.6f), new(0, 2.72f, 0), 52),
        // A lesson begins with its whole card. Then the drawing alone fills the picture.
        new(FullPicture, Strip, Near, Drawing, Near, Drawing, DrawingFov),
        new(33.6f, Strip, Whole, Vector3.Zero, Whole, Vector3.Zero, 38),
        new(41.2f, Strip, Near, Drawing, Near, Drawing, DrawingFov),
        new(54, Strip, Whole, Vector3.Zero, Whole, Vector3.Zero, 38),
        new(56.4f, Strip, Near, Drawing, Near, Drawing, DrawingFov),
        new(78.5f, Strip, Whole, Vector3.Zero, Whole, Vector3.Zero, 38),
        new(81, Strip, Near, Drawing, Near, Drawing, DrawingFov),
        new(95.6f, Strip, Whole, Vector3.Zero, Whole, Vector3.Zero, 38),
        new(103.8f, Strip, Near, Drawing, Near, Drawing, DrawingFov),
        new(BackInTheRoom, Cinema, new(.5f, 2.2f, 5.0f), new(.2f, 2.85f, 0), new(.75f, 2.2f, 7.8f), new(.25f, 2.85f, 0), 50),
        new(PassageSeen, Passage, new(.05f, 1.65f, 4.2f), new(0, 1.80f, 0), new(0, 1.6f, 3.1f), new(0, 1.66f, 0), 48),
        new(HallSeen, Hall, HallEye, HallAim, HallEye + new Vector3(0, 0, -.35f), HallAim, 44),
        new(SoldierSeen, Night, new(.35f, 1.8f, 2), new(-.3f, 1.9f, 0), new(.35f, 1.8f, 2), new(-.3f, 1.9f, 0), 40),
        new(FamilySeen, Hall, HallEye, HallAim, HallEye + new Vector3(0, 0, -.25f), HallAim, 44),
        new(Fires, Gun, new(-.98f, -.02f, .56f), new(-.96f, -.07f, 0), new(-.95f, -.03f, .50f), new(-.93f, -.07f, 0), 36),
        new(EyesSeen, Night, new(0, 1.9f, 1), new(0, 1.9f, 0), new(0, 1.9f, 1), new(0, 1.9f, 0), 24),
    ];

    // The cartoon tells its lessons slowly. A picture stands as long as the voice needs it.
    private static readonly ClassicShowing[] Programme =
    [
        new(0, ClassicPictureStrip.Title),
        new(FullPicture, ClassicPictureStrip.World, First: 1, Last: 1),
        new(33.6f, ClassicPictureStrip.Title),
        new(38.6f, ClassicPictureStrip.Rules),
        new(54, ClassicPictureStrip.Eyes, First: 1, Last: 1),
        new(58.5f, ClassicPictureStrip.Eyes, First: 1, Last: 2),
        new(65, ClassicPictureStrip.Eyes, First: 3, Last: 3),
        new(71, ClassicPictureStrip.Eyes, First: 4, Last: 4),
        new(78.5f, ClassicPictureStrip.GardenKit, First: 1, Last: 1),
        new(82, ClassicPictureStrip.GardenKit, First: 2, Last: 3, Once: true),
        new(88, ClassicPictureStrip.GardenKit, First: 4, Last: 5, Once: true),
        new(95.6f, ClassicPictureStrip.WhiteHouse),
        new(103.8f, ClassicPictureStrip.World, First: 1, Last: 1),
        new(104.8f, ClassicPictureStrip.World, First: 2, Last: 2),
    ];

    private static readonly ClassicFilmName[] Written =
    [
        new(.4f, 4.8f, .30f, false, "", "BLACK ISLE STUDIOS", "A DIVISION OF INTERPLAY PRODUCTIONS"),
        new(5, 8.4f, .74f, true, "", "FALLOUT"),
        new(7.6f, 12.6f, .74f, true, "", "FALLOUT 2"),
    ];

    private readonly ClassicOldFilm _print = new();
    private readonly ClassicFilmNames _names = new(Written);
    private readonly ClassicPictureShow _show = new(Programme, tube: false, colour: 0);

    protected override void Build()
    {
        VaultCinema();
        TheStrip();
        SlideDoor(Place(Passage, Indoors(new("39434e"), .07f)));
        DoorHall();
        WaitingOutside();
        TheGun();
        AddChild(_print);
        AddChild(_names);
    }

    internal override void Show(TimeSpan at)
    {
        var seconds = (float)at.TotalSeconds;
        Cut(seconds);
        RunCinema(seconds);
        OpenPassage(seconds);
        OpenHall(seconds);
        Wait(seconds);
        Shoot(seconds);
        var strip = seconds is > FullPicture and < BackInTheRoom;
        _print.Show(seconds, strip ? 1 : 0, Light(seconds));
        _names.Show(seconds);
    }

    /// <summary>How bright the whole picture is. It is dark between the parts of the film.</summary>
    private static float Light(float seconds)
    {
        if (seconds < 4) return 0;
        var opens = Mathf.SmoothStep(8.6f, 11.4f, seconds);
        foreach (var (from, until) in new[] { (28.7f, FullPicture + .6f), (RoomFades, PassageSeen + .7f), (PassageFades, HallSeen + 1.2f) })
            if (seconds > from && seconds < until)
                return seconds < (from + until) / 2 ? 1 - Mathf.SmoothStep(from, (from + until) / 2, seconds) : Mathf.SmoothStep((from + until) / 2, until, seconds);
        // One white moment, and nothing more.
        if (seconds > White) return seconds < Dark ? 1 + 14 * Mathf.SmoothStep(White, White + .25f, seconds) : 0;
        return opens;
    }
}
