using Godot;
using OpenNV.Runtime.World.Guns;

/// <summary>Loading a gun by hand: no order of doing things may lose or make a round, and a gun's own movement says how it is loaded.</summary>
internal static class GunWorkContracts
{
    private sealed class Bag(int loose, int capacity) : IGunSupply
    {
        internal int Loose = loose;
        public int Rounds { get; set; }
        public int Capacity => capacity;
        public bool Spare => Loose > 0;
        public bool Switching => false;
        public string? Next() => null;
        public bool Pay() => true;
        public void Return(int keep)
        {
            Loose += Rounds - keep;
            Rounds = keep;
        }
        public int Load(int most)
        {
            var more = Math.Min(most, Math.Min(capacity - Rounds, Loose));
            Loose -= more;
            Rounds += more;
            return more;
        }
    }
    // Two kinds of ammunition for one gun.
    private sealed class Pair(int capacity) : IGunSupply
    {
        internal readonly int[] Loose = [20, 20];
        internal int Kind;
        private int? _wanted;
        public int Rounds { get; private set; }
        public int Capacity => capacity;
        public bool Spare => Loose[_wanted ?? Kind] > 0;
        public bool Switching => _wanted is { } wanted && wanted != Kind;
        public string? Next()
        {
            _wanted = 1 - (_wanted ?? Kind);
            if (_wanted == Kind) _wanted = null;
            return "other";
        }
        public bool Pay() => true;
        public void Return(int keep)
        {
            Loose[Kind] += Rounds - keep;
            Rounds = keep;
        }
        public int Load(int most)
        {
            if (Rounds > 0 && Switching) return 0;
            Kind = _wanted ?? Kind;
            _wanted = null;
            var more = Math.Min(most, Math.Min(capacity - Rounds, Loose[Kind]));
            Loose[Kind] -= more;
            Rounds += more;
            return more;
        }
    }
    private static readonly Vector3 Pouch = new(0, -5, 0);
    private static readonly GunHandling Pistol = new(new("magazine", "clip", [0, -.1f, 0], [0, 0, 0]), new("slide", [-.05f, 0, 0], [0, .2f, 0], Springs: true, Stays: true, Chambers: true));
    private static readonly GunHandling Rifle = new(new("magazine", "clip", [0, -.1f, 0], [0, 0, 0], Pull: true), new("bolt", [-.05f, 0, 0], [0, .2f, 0], Chambers: true));
    private static readonly GunHandling Break = new(new("rounds", "shell", [-.1f, 0, 0], [0, 0, 0], Open: true), new("stock", [0, -.1f, 0], [.3f, .2f, 0]));

    internal static void Run()
    {
        foreach (var how in new[] { Pistol, Rifle, Break }) how.Validate("contract");
        Magazine();
        Bolt();
        Shells();
        Kinds();
        Fumbles();
        Reads();
        Sounds();
        Console.WriteLine("GUN_WORK_PASS magazine=true bolt=true singleRounds=true twoKinds=true fumbles=3000 movement=true sounds=true");
    }

    private static void Require(bool good, string why)
    {
        if (!good) throw new InvalidDataException("Gun work: " + why);
    }
    private static void Move(WorkedGun gun, Vector3 from, Vector3 to, bool grip, int steps = 12)
    {
        for (var step = 1; step <= steps; step++) gun.Advance(new(from.Lerp(to, step / (float)steps), grip, false, to == Pouch, 1 / 60.0));
    }
    private static void Still(WorkedGun gun, Vector3 at, bool grip, bool button = false, int frames = 1)
    {
        for (var frame = 0; frame < frames; frame++) gun.Advance(new(at, grip, button && frame == 0, at == Pouch, 1 / 60.0));
    }
    private static void Bring(WorkedGun gun)
    {
        Still(gun, Pouch, false);
        Still(gun, Pouch, true);
        Require(gun.Carrying, "nothing came from the belt");
        var home = GunHandling.Three(gun.How.Feed.Grab);
        var way = GunHandling.Three(gun.How.Feed.Way);
        Move(gun, home + way * 1.2f, home, true);
        Still(gun, home, false);
    }
    private static void Work(WorkedGun gun)
    {
        var grab = GunHandling.Three(gun.How.Work!.Grab);
        var way = GunHandling.Three(gun.How.Work.Way);
        var at = grab + way * gun.Open;
        Still(gun, at, false);
        Still(gun, at, true);
        Move(gun, at, grab + way * 1.05f, true);
        if (!gun.How.Work.Springs) Move(gun, grab + way * 1.05f, grab, true);
        Still(gun, gun.How.Work.Springs ? grab + way : grab, false, frames: 20);
    }

    private static void Magazine()
    {
        var bag = new Bag(30, 12);
        var gun = new WorkedGun(Pistol, bag);
        Require(gun is { Ready: false, Caught: true, Step: GunStep.Eject }, "an empty pistol is not held open");
        Still(gun, Vector3.One, false, true);
        Require(gun is { Seated: false, Step: GunStep.TakeSpare }, "the button does not drop the magazine");
        Bring(gun);
        Require(bag is { Rounds: 12, Loose: 18 } && !gun.Ready, "a magazine alone makes it ready");
        Work(gun);
        Require(gun.Ready, "the slide brings no round up");
        bag.Rounds--;
        Still(gun, Vector3.One, false);
        Require(gun.Kicked, "a shot does not move the slide");
        Still(gun, Vector3.One, false, frames: 20);
        Require(gun is { Ready: true, Kicked: false }, "it does not load itself");
        Still(gun, Vector3.One, false, true);
        Require(bag is { Rounds: 1, Loose: 28 } && gun.Chambered, "the round that is up went with the magazine");
        Bring(gun);
        Require(bag.Rounds == 12 && gun.Ready, "a round was up, and it still has to be worked");
        bag.Rounds = 0;
        Still(gun, Vector3.One, false);
        Require(gun is { Caught: true, Ready: false }, "the last shot does not leave it open");
    }

    private static void Bolt()
    {
        var bag = new Bag(10, 5);
        var gun = new WorkedGun(Rifle, bag);
        Still(gun, Vector3.One, false, true);
        Bring(gun);
        Work(gun);
        Require(gun.Ready && bag.Rounds == 5, "the bolt brings no round up");
        bag.Rounds--;
        Still(gun, Vector3.One, false);
        Require(gun is { Ready: false, Step: GunStep.Work }, "it fires twice without the bolt");
        Work(gun);
        Require(gun.Ready && bag is { Rounds: 4, Loose: 5 }, "working it after a shot loses a round");
        Work(gun);
        Require(gun.Ready && bag is { Rounds: 3, Loose: 6 }, "a live round thrown out does not go back to the bag");
    }

    private static void Shells()
    {
        var bag = new Bag(3, 2);
        var gun = new WorkedGun(Break, bag);
        Require(gun.Step == GunStep.Open, "it is loaded shut");
        Still(gun, Vector3.One, false, true, 40);
        Require(gun.Step == GunStep.TakeSpare, "it does not open");
        Bring(gun);
        Require(bag.Rounds == 1 && gun.Step is GunStep.Close, "one shell does not go in by itself");
        Bring(gun);
        Require(bag is { Rounds: 2, Loose: 1 }, "no second shell");
        Still(gun, Vector3.One, false, true, 40);
        Require(gun.Ready, "it does not shut");
    }

    private static void Kinds()
    {
        foreach (var how in new[] { Pistol, Rifle, Break })
        {
            var bag = new Pair(5);
            var gun = new WorkedGun(how, bag);
            Follow(gun);
            Require(gun.Ready && bag.Kind == 0, "the first kind does not go in");
            for (var frame = 0; frame < 55; frame++) gun.Advance(new(Pouch, false, false, true, 1 / 60.0, true, true));
            gun.Advance(new(Pouch, false, false, true, 1 / 60.0));
            Require(gun.Switching, "the trigger at the belt does nothing");
            Still(gun, Vector3.One, false, true, 40);
            Bring(gun);
            Follow(gun);
            Require(gun is { Ready: true, Switching: false } && bag.Kind == 1 && bag.Loose[0] == 20 && bag.Loose[1] + bag.Rounds == 20 && bag.Rounds > 0, $"changing to another kind loses rounds: {bag.Loose[0]} and {bag.Loose[1]} with {bag.Rounds} in it");
        }
    }

    // Whatever was done to it, doing what the guide says always ends with a gun that is ready.
    private static void Follow(WorkedGun gun)
    {
        Still(gun, Vector3.One, false, frames: 30);
        for (var step = 0; !gun.Ready; step++)
        {
            Require(step < 12, "the guide does not end: " + gun.Step);
            switch (gun.Step)
            {
                case GunStep.TakeSpare or GunStep.Insert:
                    Bring(gun);
                    break;
                case GunStep.Work or GunStep.LetGo:
                    Work(gun);
                    break;
                case GunStep.NoAmmunition: throw new InvalidDataException("Gun work: the rounds are gone");
                default:
                    Still(gun, Vector3.One, false, true, 40);
                    break;
            }
        }
        Still(gun, Pouch, false);
    }

    // Two hands doing anything at all, for a long time.
    private static void Fumbles()
    {
        var random = new Random(4711);
        foreach (var how in new[] { Pistol, Rifle, Break })
        {
            var bag = new Bag(40, 6);
            var gun = new WorkedGun(how, bag);
            var spots = new[] { Pouch, Vector3.One, GunHandling.Three(how.Feed.Grab), GunHandling.Three(how.Feed.Grab) + GunHandling.Three(how.Feed.Way) * 1.2f, GunHandling.Three(how.Work!.Grab), GunHandling.Three(how.Work.Grab) + GunHandling.Three(how.Work.Way) };
            var at = Pouch;
            var fired = 0;
            for (var turn = 0; turn < 1000; turn++)
            {
                var to = spots[random.Next(spots.Length)];
                Move(gun, at, to, random.Next(3) > 0, random.Next(1, 14));
                at = to;
                Still(gun, at, random.Next(2) == 0, random.Next(4) == 0, random.Next(1, 8));
                if (turn % 25 == 24)
                {
                    Follow(gun);
                    at = Pouch;
                }
                if (gun.Ready && (turn % 25 == 24 || random.Next(5) == 0))
                {
                    bag.Rounds--;
                    bag.Loose++;
                    fired++;
                    Still(gun, at, false);
                }
                Require(bag.Loose + bag.Rounds == 40 && bag.Rounds is >= 0 and <= 6 && gun.Open is >= 0 and <= 1 && (!gun.Ready || bag.Rounds > 0), $"a round was lost or made on turn {turn}");
            }
            Require(fired >= 40, "it could hardly ever be fired");
        }
    }

    // A movement written down by hand: the clip goes out with the hand and a new one comes in, then the slide is pulled and springs back.
    private static GunMotion Movement(bool work)
    {
        Transform3D At(Vector3 at) => new(Basis.Identity, at);
        var moments = new List<GunMoment>();
        Vector3 clip = Vector3.Zero, slide = new(0, .06f, 0), hand = new(.3f, -.3f, 0);
        for (var step = 0; step <= 120; step++)
        {
            var time = step / 60f;
            hand = new(.3f, -.3f, 0);
            clip = Vector3.Zero;
            slide = new(0, .06f, 0);
            if (time is > .2f and <= .5f) hand = clip = new(0, -(time - .2f) / .3f * .3f, 0);
            else if (time is > .5f and <= .8f) hand = clip = new(0, -.3f * (.8f - time) / .3f, 0);
            else if (work && time is > 1.1f and <= 1.3f)
            {
                hand = slide = new(-(time - 1.1f) / .2f * .05f, .06f, 0);
            }
            else if (work && time is > 1.3f and <= 1.36f) slide = new(-(1.36f - time) / .06f * .05f, .06f, 0);
            moments.Add(new(time, At(hand), At(new(0, -.02f, 0)), [At(clip), At(slide)], [true, true]));
        }
        return GunMotion.Of(["Clip", "Slide"], [.. moments]);
    }

    private static void Reads()
    {
        var read = GunMovement.Read(Movement(true), null, 0, out var why) ?? throw new InvalidDataException("Gun work: " + why);
        read.How.Validate("movement");
        Require(read.How.Feed is { Kind: "magazine", Piece: "Clip" } && read.How.Feed.Way[1] < -.05f && MathF.Abs(read.How.Feed.Way[0]) < .01f, "the clip does not come out the way the movement has it");
        Require(read.How.Work is { Piece: "Slide" } slide && slide.Way[0] < -.045f && read.In is > .7f and < .9f && read.Peak is > 1.2f and < 1.4f, "the slide is not worked the way the movement has it");
        Require(GunMovement.Read(Movement(false), null, 0, out _)!.How.Work is null, "it works a part that never moves");
        var motion = Movement(true);
        for (var share = 0f; share <= 1; share += .25f) Require(MathF.Abs(motion.At(read.TimeAt(motion, share))[1].Origin.X + share * .05f) < .003f, "the slide is not as far open as the hand has it");
    }

    private static void Sounds()
    {
        var read = GunMovement.Read(Movement(true), null, 0, out _)!;
        var parts = SourceGunPlan.Parts(read, [(.1f, "Sound: out"), (.7f, "Sound: in"), (1.1f, "Sound: slide")]);
        Require(parts[GunEvent.Eject] is ["Sound: out"] && parts[GunEvent.Insert] is ["Sound: in"] && parts[GunEvent.Pull] is ["Sound: slide"], "a sound goes with the wrong part of the movement");
        Require(SourceGunPlan.Parts(read, [(0, "Sound: all")])[GunEvent.Insert] is ["Sound: all"], "a single sound is not heard when it is loaded");
    }
}
