using Godot;
using OpenNV.Runtime.World.Guns;

namespace OpenNV.SharedContent.Items;

/// <summary>
/// Loads an empty gun the way a player does who follows the running game's own guide, and notes every step the guide names. The
/// steps are therefore those of the game and not a description of them.
/// </summary>
internal sealed class LoadingGuide
{
    private const double Frame = 1 / 60.0;
    private const int MostSteps = 12;

    private static readonly Vector3 AtPouch = new(0, -5, 0), Idle = Vector3.One;

    private readonly WorkedGun _gun;
    private readonly GunHandling _how;
    private readonly List<GunStep> _steps = [];

    private LoadingGuide(GunHandling how) => (_how, _gun) = (how, new WorkedGun(how, new FullBelt(how.Feed.Each)));

    internal static GunStep[] Follow(GunHandling how) => new LoadingGuide(how).Load();

    private GunStep[] Load()
    {
        for (var step = 0; !_gun.Ready; step++)
        {
            if (step == MostSteps) throw new InvalidDataException($"The guide does not come to an end: {string.Join(", ", _steps)}.");
            Note();
            Do(_gun.Step);
        }
        return [.. _steps];
    }

    private void Do(GunStep step)
    {
        var opensByCatch = _how.Work is not { Chambers: true };
        switch (step)
        {
            case GunStep.TakeSpare:
                Hold(AtPouch, grip: false);
                Hold(AtPouch, grip: true);
                break;
            case GunStep.Insert:
                var home = GunHandling.Three(_how.Feed.Grab);
                Move(home + GunHandling.Three(_how.Feed.Way) * 1.2f, home);
                Hold(home, grip: false);
                break;
            case GunStep.Eject:
            case GunStep.Open or GunStep.Close when opensByCatch:
                Press();
                break;
            case GunStep.Open:
                Work(andHome: false);
                break;
            default:
                Work(andHome: true);
                break;
        }
    }

    /// <summary>Pulls the moving part all the way and brings it home, unless it springs there or is to stay open.</summary>
    private void Work(bool andHome)
    {
        var work = _how.Work!;
        var home = GunHandling.Three(work.Grab);
        var back = home + GunHandling.Three(work.Way) * 1.05f;
        var from = home + GunHandling.Three(work.Way) * _gun.Open;
        Hold(from, grip: false);
        Hold(from, grip: true);
        Move(from, back);
        var pushes = andHome && !work.Springs;
        if (pushes) Move(back, home);
        for (var frame = 0; frame < 20; frame++) Hold(pushes ? home : back, grip: false);
    }

    private void Press()
    {
        for (var frame = 0; frame < 40; frame++) Advance(new(Idle, Grip: false, Button: frame == 0, AtPouch: false, Frame));
    }

    private void Move(Vector3 from, Vector3 to)
    {
        const int frames = 12;
        for (var frame = 1; frame <= frames; frame++) Hold(from.Lerp(to, frame / (float)frames), grip: true);
    }

    private void Hold(Vector3 hand, bool grip) => Advance(new(hand, grip, Button: false, hand == AtPouch, Frame));

    private void Advance(GunHands hands)
    {
        _gun.Advance(hands);
        if (_gun.Working && _gun.Step == GunStep.LetGo) Note();
    }

    private void Note()
    {
        if (_steps.Count == 0 || _steps[^1] != _gun.Step) _steps.Add(_gun.Step);
    }

    /// <summary>Always enough at the belt. The gun holds what goes in at one go.</summary>
    private sealed class FullBelt(int capacity) : IGunSupply
    {
        public int Rounds { get; private set; }
        public int Capacity => capacity;
        public bool Spare => true;
        public bool Switching => false;
        public string? Next() => null;
        public bool Pay() => true;
        public void Return(int keep) => Rounds = keep;

        public int Load(int most)
        {
            var added = Math.Min(most, capacity - Rounds);
            Rounds += added;
            return added;
        }
    }
}
