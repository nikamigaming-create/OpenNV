using System.Text.Json;
using Godot;

namespace OpenNV.Runtime.World.Guns;

/// <summary>
/// What goes into a gun. A <c>Kind</c> of "magazine" goes in whole, "rounds" go in <c>Each</c> at a time. <c>Way</c> is how it comes out,
/// from home, and <c>Grab</c> where the hand has it. <c>Open</c> says the gun has to be opened first, <c>Pull</c> that the hand can draw it out without a catch.
/// Everything is in metres in the model's own space: X towards the muzzle, Y up and Z to the right.
/// </summary>
internal sealed record GunFeed(string Kind, string Piece, float[] Way, float[] Grab, bool Open = false, bool Pull = false, int Each = 1);
/// <summary>
/// What the other hand works: a slide, bolt, pump, hinge or cylinder. It moves along <c>Way</c>, or turns by <c>Degrees</c> about <c>Axis</c> through <c>Pivot</c>, with <c>Way</c> the path of the hand.
/// <c>Lift</c>: a bolt handle that turns up so many degrees about the line of the barrel through <c>Pivot</c> before the bolt comes back.
/// <c>Springs</c>: goes home by itself. <c>Stays</c>: is caught open over an empty magazine. <c>Chambers</c>: brings up the next round.
/// </summary>
internal sealed record GunWork(string Piece, float[] Way, float[] Grab, bool Springs = false, bool Stays = false, bool Chambers = false,
    float[]? Pivot = null, float[]? Axis = null, float Degrees = 0, string? Name = null, float Lift = 0)
{
    /// <summary>The share of the hand's path after which a bolt handle is up and the bolt comes back.</summary>
    internal const float LiftShare = .2f;
}
internal sealed record GunTrigger(float[] Pivot, float Degrees);
/// <summary>Barrels that turn about the line of the barrel through <c>Pivot</c> while it fires.</summary>
internal sealed record GunSpin(string Piece, float[] Pivot);
internal sealed record GunHandling(GunFeed Feed, GunWork? Work = null, GunTrigger? Trigger = null, string? Round = null, float[]? Port = null, float[]? Seat = null, GunSpin? Spin = null)
{
    internal const string Path = "config/classic-gun-handling-v1.json";
    private sealed record Recipe(string Schema, Dictionary<string, GunHandling> Guns);
    private static readonly Lazy<Dictionary<string, GunHandling>> Guns = new(() => Read(Godot.FileAccess.GetFileAsBytes("res://" + Path)));
    internal static Dictionary<string, GunHandling> Read(ReadOnlySpan<byte> bytes)
    {
        var recipe = JsonSerializer.Deserialize<Recipe>(bytes) ?? throw new InvalidDataException("Gun handling is absent.");
        if (recipe.Schema != "opennv-classic-gun-handling/v1") throw new InvalidDataException("Unsupported gun handling.");
        foreach (var (name, gun) in recipe.Guns) gun.Validate(name);
        return recipe.Guns;
    }
    internal static IReadOnlyDictionary<string, GunHandling> All => Guns.Value;
    /// <summary>How one of our own guns is worked by hand, or nothing for a weapon that is not loaded.</summary>
    internal static GunHandling? For(string model) =>
        model.StartsWith("own:", StringComparison.Ordinal) ? Guns.Value.GetValueOrDefault(model[4..].Split('@')[0]) : null;
    internal static Vector3 Three(float[] row) => row.Length == 3 ? new(row[0], row[1], row[2]) : throw new InvalidDataException("A place on a gun has three numbers.");
    internal IEnumerable<string> Pieces => new[] { Feed.Piece, Work?.Piece, Trigger is null ? null : "trigger", Round, Spin?.Piece }.OfType<string>().Distinct();
    internal void Validate(string name)
    {
        void Require(bool good, string why)
        {
            if (!good) throw new InvalidDataException($"{name}: {why}");
        }
        Require(Feed.Kind is "magazine" or "rounds", "unknown feed");
        Require(Three(Feed.Way).Length() is > .01f and < .5f && Three(Feed.Grab).IsFinite() && Feed.Each > 0, "feed has no way out");
        Require(Work is null || Three(Work.Way).Length() is > .01f and < .4f && Three(Work.Grab).IsFinite(), "work has no path");
        Require(Work is not { Degrees: not 0 } || Work.Pivot is { Length: 3 } && Work.Axis is { Length: 3 }, "turning work has no hinge");
        Require(Work is not { Lift: not 0 } || Work is { Pivot.Length: 3, Degrees: 0 }, "a bolt handle has no middle to turn about");
        Require(!Feed.Open || Work is { Springs: false } or { Stays: true }, "nothing holds it open");
    }
}

/// <summary>The bag and the action points as a gun sees them.</summary>
internal interface IGunSupply
{
    int Rounds { get; }
    int Capacity { get; }
    /// <summary>How many rounds one pull of the trigger takes. With fewer the gun is as good as empty.</summary>
    int Use => 1;
    /// <summary>Whether rounds that fit are carried.</summary>
    bool Spare { get; }
    /// <summary>Puts rounds back into the bag until only <paramref name="keep"/> are left in the gun.</summary>
    void Return(int keep);
    int Load(int most);
    /// <summary>Another kind of ammunition has been chosen than the one in the gun, so nothing of the old may stay in it.</summary>
    bool Switching { get; }
    /// <summary>Chooses the next kind of ammunition carried for this gun and names it, or nothing when there is only one.</summary>
    string? Next();
    /// <summary>Pays for a reload. False when it is not affordable now.</summary>
    bool Pay();
}

internal enum GunStep { Ready, NoAmmunition, Eject, TakeSpare, Insert, Open, Close, Work, LetGo }
internal enum GunEvent { Eject, Draw, PutBack, Insert, Pull, LiveRound, Chamber, Close, CaughtOpen, Click }

/// <summary>What the two hands do this frame, in the gun's own space.</summary>
internal readonly record struct GunHands(Vector3 Other, bool Grip, bool Button, bool AtPouch, double Seconds, bool Tracked = true, bool Choose = false);

/// <summary>
/// One gun being loaded and worked by hand. The original counts only the rounds in a gun, and that count stays the truth.
/// Here is what the hands add to it: whether the magazine is in, a round is up, and where the moving part stands.
/// </summary>
internal sealed class WorkedGun
{
    /// <summary>The player holds a controller in each hand, and those must never have to touch. What is pushed home is there while the real hand
    /// is still this far short, and a slide is taken hold of from that much further off. Only how far the hand then pulls counts.</summary>
    internal Vector3 Short { get; set; }
    internal const float Near = .15f, Mouth = .06f, Home = .009f;
    private readonly GunHandling _how;
    private readonly IGunSupply _supply;
    private readonly Vector3 _way, _feedGrab, _workWay, _workGrab;
    private int _known, _handful;
    private bool _gripped, _drawn, _paid, _fresh, _away = true;
    private float _from, _aim;
    private double _kick, _choosing;
    /// <summary>What was just chosen at the belt.</summary>
    internal string? Chosen { get; private set; }

    internal GunHandling How => _how;
    /// <summary>The magazine is home. Always so for guns loaded round by round.</summary>
    internal bool Seated { get; private set; }
    internal bool Chambered { get; private set; }
    /// <summary>How far the moving part is from home, 0 to 1.</summary>
    internal float Open { get; private set; }
    internal bool Caught { get; private set; }
    /// <summary>A shot is throwing the moving part back.</summary>
    internal bool Kicked => _kick > 0;
    internal bool Working { get; private set; }
    /// <summary>The other hand has a magazine or rounds in it.</summary>
    internal bool Carrying { get; private set; }
    /// <summary>How far the thing in the other hand still is from home along its way, once it is in the mouth of the gun.</summary>
    internal float? Entering { get; private set; }
    internal string? Refusal { get; private set; }
    internal List<GunEvent> Events { get; } = [];

    internal WorkedGun(GunHandling how, IGunSupply supply)
    {
        _how = how;
        _supply = supply;
        _way = GunHandling.Three(how.Feed.Way);
        _feedGrab = GunHandling.Three(how.Feed.Grab);
        if (how.Work is { } work)
        {
            _workWay = GunHandling.Three(work.Way);
            _workGrab = GunHandling.Three(work.Grab);
        }
        Settle();
    }

    internal int Rounds => _supply.Rounds;
    internal int Capacity => _supply.Capacity;
    internal bool HasSpare => _supply.Spare;
    /// <summary>Another kind of ammunition was asked for and is not in it yet.</summary>
    internal bool Switching => _supply.Switching;
    private bool Magazine => _how.Feed.Kind == "magazine";
    private bool Chambers => _how.Work?.Chambers == true;
    // A break or a cylinder stays where it is put and is opened by a catch.
    private bool Latched => _how.Work is { Springs: false, Chambers: false };
    private bool Shut => Open < .1f && !Caught && !Working;
    // Nothing goes in or out while the cover is on.
    private bool Closed => _how.Feed.Open && Open < .9f;
    private bool Dry => _supply.Rounds < _supply.Use;
    internal bool Ready => !Dry && Shut && (Chambers ? Chambered : Seated);

    /// <summary>As the gun lies when it was loaded some other way: from the bag, by a companion, or in an earlier sitting.</summary>
    internal void Settle()
    {
        _known = _supply.Rounds;
        Seated = true;
        Carrying = Working = _drawn = false;
        Entering = null;
        _handful = 0;
        Chambered = Chambers && !Dry;
        Caught = _how.Work is { Stays: true } && Dry;
        Open = _aim = Caught ? 1 : 0;
    }

    /// <summary>The count went down because the gun was fired.</summary>
    internal void Fired()
    {
        _known = _supply.Rounds;
        _paid = false;
        if (!Chambers || _how.Work is not { } work) return;
        if (!work.Springs)
        {
            Chambered = false;
            return;
        }
        // Self-loading: the round just fired works the gun.
        _kick = .11;
        Open = 1;
        Chambered = !Dry && (Seated || !Magazine);
        if (Dry && work.Stays && Seated)
        {
            Caught = true;
            _kick = 0;
        }
    }

    internal GunStep Step
    {
        get
        {
            if (Ready) return GunStep.Ready;
            if (Working && Open >= .9f) return GunStep.LetGo;
            if (Magazine)
            {
                if (!Seated) return !Carrying && !_supply.Spare ? GunStep.NoAmmunition : Closed ? GunStep.Open : Carrying ? GunStep.Insert : GunStep.TakeSpare;
                if (Dry) return !_supply.Spare ? GunStep.NoAmmunition : Closed ? GunStep.Open : GunStep.Eject;
                return Open >= .1f && !Chambers ? GunStep.Close : GunStep.Work;
            }
            if (Dry)
                return !Carrying && !_supply.Spare ? GunStep.NoAmmunition : _how.Feed.Open && Open < .9f ? GunStep.Open : Carrying ? GunStep.Insert : GunStep.TakeSpare;
            return Chambers && !Chambered ? GunStep.Work : GunStep.Close;
        }
    }

    internal void Advance(GunHands hands)
    {
        Events.Clear();
        Refusal = null;
        Chosen = null;
        if (_supply.Rounds < _known && !Working) Fired(); else if (_supply.Rounds != _known) Settle();
        var seconds = (float)Math.Clamp(hands.Seconds, 0, .1);
        if (hands.Button) Press();
        // Lost tracking keeps what is held where it is. It never lets go of it.
        if (hands.Tracked)
        {
            var pressed = hands.Grip && !_gripped;
            var let = !hands.Grip && _gripped;
            _gripped = hands.Grip;
            // The trigger held at the belt for a while changes to the next kind of ammunition.
            var before = _choosing;
            _choosing = hands.Choose && hands.AtPouch && !Carrying && !Working ? _choosing + seconds : 0;
            if (_choosing >= .8 && before < .8)
            {
                Chosen = _supply.Next();
                if (Chosen is null) Refusal = "You carry no other ammunition for this weapon."; else Events.Add(GunEvent.Click);
            }
            if (pressed) Take(hands);
            if (Carrying) Carry(hands);
            if (Working) Follow(hands.Other);
            if (let) Release(hands.AtPouch);
        }
        if (!Working) Return(seconds);
    }

    private void Press()
    {
        if (Working) return;
        if (Latched && (!Magazine || _how.Feed.Open))
        {
            // Under an open cover the same catch lets go of what is spent. With a full one in place it shuts.
            if (Magazine && Open >= .9f && Seated && (_supply.Switching || _supply.Rounds < _supply.Capacity && !_fresh))
            {
                Drop();
                return;
            }
            _aim = Open < .5f ? 1 : 0;
            Events.Add(GunEvent.Click);
            return;
        }
        if (!Magazine)
        {
            Refusal = "It is loaded one round at a time.";
            return;
        }
        if (Caught && Seated && !Dry)
        {
            Caught = false;
            _drawn = true;
            return;
        }
        if (Seated) Drop();
    }

    private void Drop()
    {
        var keep = Chambered && !_supply.Switching ? _supply.Use : 0;
        try
        {
            if (_supply.Rounds > keep) _supply.Return(keep);
        }
        catch (InvalidOperationException error)
        {
            Refusal = error.Message;
            return;
        }
        _known = _supply.Rounds;
        Seated = _fresh = false;
        Entering = null;
        if (keep == 0) Chambered = false;
        Events.Add(GunEvent.Eject);
    }

    private void Take(GunHands hands)
    {
        if (Carrying || Working) return;
        var work = _workGrab + _workWay * Open;
        var feed = Magazine && Seated && _how.Feed.Pull && !Closed ? hands.Other.DistanceTo(_feedGrab) : float.MaxValue;
        var reach = _how.Work is null ? float.MaxValue : hands.Other.DistanceTo(work);
        if (feed < Near && feed < reach)
        {
            Drop();
            if (!Seated)
            {
                Events.Clear();
                Carrying = true;
                _handful = 1;
                Events.Add(GunEvent.Draw);
            }
            return;
        }
        if (reach < Near)
        {
            Working = true;
            _from = (hands.Other.Dot(_workWay) / _workWay.LengthSquared()) - Open;
            _drawn = Open >= .9f && (_drawn || Caught);
            _kick = 0;
            return;
        }
        if (!hands.AtPouch) return;
        if (!_supply.Spare)
        {
            Refusal = "No ammunition for this weapon.";
            return;
        }
        Carrying = true;
        _away = true;
        _handful = Magazine ? 1 : Math.Max(_how.Feed.Each, 4);
        Events.Add(GunEvent.Draw);
    }

    private void Carry(GunHands hands)
    {
        var off = hands.Other - _feedGrab;
        var length = _way.Length();
        var along = off.Dot(_way) / length;
        var across = off - _way * (along / length);
        // The real hand may stop short, so anywhere between there and the true line is on the way in.
        var wide = Short - _way * (Short.Dot(_way) / (length * length));
        var aside = wide.LengthSquared() < .000001f ? across.Length() : across.DistanceTo(wide * Math.Clamp(across.Dot(wide) / wide.LengthSquared(), 0, 1));
        along -= Short.Dot(_way) / length;
        if (!_away)
        {
            _away = aside > Mouth || along > length * .7f;
            if (!_away)
            {
                Entering = null;
                return;
            }
        }
        var room = Magazine ? !Seated : _supply.Switching || _supply.Rounds < _supply.Capacity;
        // The mouth is forgiving to get into and holds on to what is in it.
        if (Entering is null && (!room || aside > Mouth || along > length * 1.25f || along < length * .35f)) return;
        if (_how.Feed.Open && Open < .9f)
        {
            Entering = null;
            Refusal = Near > aside ? "Open it first." : null;
            return;
        }
        if (Entering is not null && (aside > Mouth * 1.8f || along > length * 1.4f))
        {
            Entering = null;
            return;
        }
        Entering = Math.Clamp(along, 0, length);
        if (along > Home) return;
        if (!_paid && _supply.Spare && !_supply.Pay())
        {
            Entering = length;
            _away = false;
            Refusal = "Reloading takes 2 action points on your turn.";
            return;
        }
        // One payment covers filling a gun that takes its rounds singly.
        _paid = !Magazine;
        int loaded;
        try
        {
            // Rounds of another kind come out before the first of the new ones goes in.
            if (!Magazine && _supply.Switching && _supply.Rounds > 0)
            {
                _supply.Return(0);
                Chambered = false;
            }
            loaded = _supply.Load(Magazine ? int.MaxValue : _how.Feed.Each);
        }
        catch (InvalidOperationException error)
        {
            Entering = null;
            _away = false;
            Refusal = error.Message;
            return;
        }
        _known = _supply.Rounds;
        Entering = null;
        Events.Add(GunEvent.Insert);
        if (Magazine)
        {
            Seated = _fresh = true;
            Carrying = false;
            return;
        }
        _handful -= Math.Max(1, loaded);
        _away = false;
        if (_handful <= 0 || !_supply.Spare || _known >= _supply.Capacity)
        {
            Carrying = false;
            _handful = 0;
        }
    }

    private void Follow(Vector3 other)
    {
        Open = Math.Clamp((other.Dot(_workWay) / _workWay.LengthSquared()) - _from, 0, 1);
        _aim = Open;
        if (Open >= .9f && !_drawn)
        {
            _drawn = true;
            Events.Add(GunEvent.Pull);
            if (Chambered)
            {
                // Working a loaded gun throws out the round that was up. It goes back to the bag.
                Chambered = false;
                try
                {
                    _supply.Return(Math.Max(0, _supply.Rounds - _supply.Use));
                    _known = _supply.Rounds;
                    Events.Add(GunEvent.LiveRound);
                }
                catch (InvalidOperationException error) { Refusal = error.Message; }
            }
        }
        if (Open < .9f) Caught = false;
        if (Open < .1f) Shutting();
    }

    private void Release(bool atPouch)
    {
        if (Working)
        {
            Working = false;
            var work = _how.Work!;
            Caught = work.Stays && Open >= .9f && Seated && Dry;
            _aim = Caught ? 1 : work.Springs ? 0 : Open;
            if (Caught)
            {
                _drawn = false;
                Events.Add(GunEvent.CaughtOpen);
            }
            // What does not spring back is nudged the last little way, as a detent would.
            else if (!work.Springs) _aim = Open < .25f ? 0 : Open > .75f ? 1 : Open;
        }
        if (!Carrying) return;
        // Let go in the mouth of the gun it stays in the hand's reach; anywhere else it goes back to the belt.
        Carrying = false;
        Entering = null;
        _handful = 0;
        Events.Add(atPouch ? GunEvent.PutBack : GunEvent.Eject);
    }

    private void Return(float seconds)
    {
        if (_kick > 0)
        {
            _kick -= seconds;
            Open = _kick > 0 ? (float)Math.Clamp(_kick / .11 * 1.4, 0, 1) : 0;
            _aim = 0;
            return;
        }
        if (Caught)
        {
            Open = 1;
            return;
        }
        if (_how.Work is { Springs: true }) _aim = 0;
        Open = Mathf.MoveToward(Open, _aim, seconds * (_how.Work is { Springs: true } ? 16 : 5));
        if (Latched && Open >= .9f) _drawn = true;
        if (Open < .1f) Shutting();
    }

    private void Shutting()
    {
        if (!_drawn) return;
        _drawn = _paid = _fresh = false;
        if (Chambers && !Chambered && !Dry && Seated)
        {
            Chambered = true;
            Events.Add(GunEvent.Chamber);
        }
        else Events.Add(GunEvent.Close);
    }
}
