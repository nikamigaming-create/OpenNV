using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Made-up hunters and prey live on a made-up plain for a while. Nobody tells them what to do.</summary>
internal static class ClassicWildlifeProbe
{
    private const float Step = 1 / 30f;
    // Whoever falls on the run slides on for a moment, in metres.
    private const float MostSkid = 4;
    private static readonly ClassicBeastRecord Hunter = new(1, new("hunter", 1.2f, 7, .5f, Hunts: ["prey"]), 20, 6, 10);
    private static readonly ClassicBeastRecord Prey = new(2, new("prey", 1, 5, .4f, Timid: true), 8, 1, 5);

    internal static void Run()
    {
        HuntsAndRests();
        StaysOffClosedGround();
        KeepsOutOfTheWay();
        LivesTheSameEveryTime();
        Console.WriteLine("OPENNV_CLASSIC_WILDLIFE_PASS hunts=true dead=true escapes=true closedGround=true passerBy=true sameSettlers=true fixture=true bodies=false");
    }

    // Every other square belongs to hunters, the rest to their prey.
    private static (string?, ClassicBeastRecord[]) Packs(Vector2 at, Random dice) => (null, [.. Enumerable.Repeat(dice.Next(2) == 0 ? Hunter : Prey, 5)]);

    private static ClassicWildlife Plain(Func<Vector2, bool>? open = null) => new(Packs, (_, to, _) => open?.Invoke(to) ?? true, seed: 7);

    private static void Live(ClassicWildlife life, float seconds, Action? look = null)
    {
        for (var time = 0f; time < seconds; time += Step)
        {
            life.Advance(Step, Vector2.Zero);
            look?.Invoke();
        }
    }

    private static void HuntsAndRests()
    {
        var life = Plain();
        var fallen = new Dictionary<ClassicAnimal, Vector2>();
        var (moving, all) = (0, 0);
        Live(life, 1200, () =>
        {
            foreach (var animal in life.Awake)
            {
                all++;
                if (animal.Speed > 0) moving++;
                if (animal.Alive)
                {
                    Expect(!fallen.ContainsKey(animal), "The dead rose again.");
                    continue;
                }
                Expect(animal.Record == Prey || animal.Record == Hunter && fallen.Count > 0, "A hunter died before it met anybody.");
                if (fallen.TryAdd(animal, animal.At)) continue;
                Expect(fallen[animal].DistanceTo(animal.At) < MostSkid, "The dead went for a walk.");
                if (animal.Deed == ClassicDeed.Lie) Expect(animal.Speed == 0, "The dead never came to rest.");
            }
        });
        Expect(life.Kills > 0, "Nobody ever caught anything.");
        Expect(life.Kills == fallen.Count, "The kills were not counted.");
        Expect(life.Awake.Any(animal => animal is { Alive: true, Record.Kind.Timid: true }), "Not one of the prey got away.");
        Expect(moving < all * .6, "They never rest.");
    }

    private static void StaysOffClosedGround()
    {
        static bool Dry(Vector2 at) => MathF.Abs(at.X) > 12;
        var life = Plain(Dry);
        Live(life, 400, () => Expect(life.Awake.All(animal => Dry(animal.At)), "An animal walked where it cannot walk."));
    }

    private static void KeepsOutOfTheWay()
    {
        var life = Plain();
        Live(life, 1);
        var shy = life.Awake.First(animal => animal.Record == Prey);
        var walker = shy.At + new Vector2(8, 0);
        for (var time = 0f; time < 4; time += Step)
        {
            life.Pass(walker, driving: false);
            life.Advance(Step, Vector2.Zero);
        }
        Expect(shy.At.DistanceTo(walker) > 16, "The timid stood and waited.");
        var bold = life.Awake.First(animal => animal.Record == Hunter);
        Expect(life.Pass(bold.At, driving: true) is null, "They went for a car.");
        Expect(life.Pass(bold.At, driving: false) is { } pack && pack == bold.Pack, "Hunters let somebody walk right through them.");
        life.Leave(bold.Pack);
        Live(life, 1);
        Expect(!life.Awake.Contains(bold), "Those who left are still here.");
    }

    private static void LivesTheSameEveryTime()
    {
        static Vector2[] Homes(params Vector2[] ways)
        {
            var life = Plain();
            foreach (var eye in ways) life.Advance(Step, eye);
            return [.. life.Awake.Select(animal => animal.Pack.Home).Distinct().OrderBy(home => home.X)];
        }
        Expect(Homes(Vector2.Zero).SequenceEqual(Homes(new(900, 0), new(400, 300), Vector2.Zero)), "Who lives where depends on the way somebody came.");
    }

    private static void Expect(bool holds, string otherwise)
    {
        if (!holds) throw new InvalidOperationException(otherwise);
    }
}
