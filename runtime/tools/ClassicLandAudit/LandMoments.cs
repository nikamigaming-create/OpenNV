using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>Something worth a picture: what it is, when, and who takes part, the most important first.</summary>
/// <param name="Worth">How much there is to see, from nought up.</param>
internal sealed record LandMoment(string Kind, float From, float To, LandActor[] Who, float Worth)
{
    internal float Length => To - From;
}

/// <summary>Reads the moments worth a picture out of a diary.</summary>
internal static class LandMoments
{
    // Seconds.
    private const float ChaseBefore = 15, CutBefore = 3.2f, KillAfter = 7.5f, Feast = 10, Graze = 12, Portrait = 8, Walk = 9, Flight = 4;
    // Metres.
    private const float ChaseBegins = 48, RoundTheTable = 5, Together = 16;

    internal static LandMoment[] Of(LandDiary diary)
    {
        return [.. Drifts(diary).Concat(Kills(diary)).Concat(Herds(diary)).Concat(Portraits(diary)).Concat(Walks(diary)).Concat(Flights(diary))];
    }

    private static LandActor[] Cast(LandDiary diary, params ClassicAnimal[] animals) => [.. animals.Select(diary.Actor)];

    private const float Drift = 9;

    private static int Notes(float seconds) => (int)(seconds / LandDiary.Pause);
    private static float Seconds(int note) => note * LandDiary.Pause;

    // A dry bush on its way, the farther the better.
    private static IEnumerable<LandMoment> Drifts(LandDiary diary)
    {
        foreach (var bush in diary.Bushes)
        {
            LandMoment? best = null;
            for (var from = bush.From; from + Notes(Drift) < bush.From + bush.Way.Count; from += Notes(1))
            {
                var way = bush.Way.GetRange(from - bush.From, Notes(Drift));
                var gone = way[0].DistanceTo(way[^1]);
                var springs = way.Zip(way.Skip(1)).Count(pair => pair.Second.Y - pair.First.Y > .05f);
                var worth = Math.Min(gone, 45) * .1f + Math.Min(springs, 20) * .15f;
                if (gone > 14 && worth > (best?.Worth ?? 0)) best = new("drift", Seconds(from), Seconds(from) + Drift, [diary.Actor(bush)], worth);
            }
            if (best is not null) yield return best;
        }
    }

    private static IEnumerable<LandMoment> Kills(LandDiary diary)
    {
        foreach (var victim in diary.Animals)
        {
            var (fell, _) = diary.Stretches(victim, note => !note.Alive).FirstOrDefault();
            if (fell < Notes(ChaseBefore)) continue;
            var killer = Nearest(diary, victim, fell);
            if (killer is null) continue;
            var begins = fell;
            while (begins > fell - Notes(ChaseBefore) && Apart(diary, killer, victim, begins) < ChaseBegins) begins--;
            var cut = fell - Notes(CutBefore);
            var last = Seconds(diary.Count - 1);
            if (cut - begins > Notes(4)) yield return new("hunt", Seconds(begins), Seconds(cut), Cast(diary, victim, killer), 8);
            if (Seconds(fell) + KillAfter < last) yield return new("kill", Seconds(cut), Seconds(fell) + KillAfter, Cast(diary, victim, killer), 10);
            if (Meal(diary, victim, fell) is { } meal) yield return meal;
        }
    }

    private static float Apart(LandDiary diary, ClassicAnimal one, ClassicAnimal other, int note) =>
        diary[one, note] is { } here && diary[other, note] is { } there ? here.At.DistanceTo(there.At) : float.PositiveInfinity;

    private static ClassicAnimal? Nearest(LandDiary diary, ClassicAnimal victim, int note) =>
        diary.Animals.Where(other => other.Pack != victim.Pack && diary[other, note] is { Alive: true }).MinBy(other => Apart(diary, other, victim, note));

    // Those who brought it down, standing round it.
    private static LandMoment? Meal(LandDiary diary, ClassicAnimal victim, int fell)
    {
        for (var note = fell + Notes(KillAfter); note + Notes(Feast) < Math.Min(diary.Count, fell + Notes(70)); note += Notes(1))
        {
            var guests = diary.Animals.Where(other => other.Pack != victim.Pack && diary[other, note] is { Alive: true, Speed: 0 } && Apart(diary, other, victim, note) < RoundTheTable).ToArray();
            if (guests.Length < 2) continue;
            return new("feast", Seconds(note), Seconds(note) + Feast, Cast(diary, [victim, .. guests.Take(4)]), 5 + guests.Length * .5f);
        }
        return null;
    }

    // A pack at peace: some graze, some walk, some look up.
    private static IEnumerable<LandMoment> Herds(LandDiary diary)
    {
        foreach (var pack in diary.Animals.GroupBy(animal => animal.Pack).Where(pack => pack.Count() >= 3))
        {
            LandMoment? best = null;
            for (var from = Notes(4); from + Notes(Graze) < diary.Count; from += Notes(3))
            {
                var seen = pack.SelectMany(animal => Enumerable.Range(0, 7).Select(part => diary[animal, from + part * Notes(Graze) / 7])).ToArray();
                if (seen.Any(note => note is not { Alive: true, Hunts: false, Flees: false })) continue;
                var middle = seen.Aggregate(Vector2.Zero, (sum, note) => sum + note!.Value.At) / seen.Length;
                if (seen.Any(note => note!.Value.At.DistanceTo(middle) > Together)) continue;
                var walking = seen.Average(note => note!.Value.Speed > 0 ? 1f : 0);
                var worth = seen.Select(note => note!.Value.Deed).Distinct().Count() + 3 * Math.Min(walking, .5f) + pack.Count() * .15f;
                if (best is null || worth > best.Worth) best = new("herd", Seconds(from), Seconds(from) + Graze, Cast(diary, [.. pack.OrderBy(animal => diary[animal, from]!.Value.At.DistanceTo(middle))]), worth);
            }
            if (best is not null) yield return best;
        }
    }

    // One animal and a habit of its kind.
    private static IEnumerable<LandMoment> Portraits(LandDiary diary)
    {
        foreach (var animal in diary.Animals)
            foreach (var (from, _) in diary.Stretches(animal, note => note.Deed == ClassicDeed.Habit).Take(6))
            {
                var begins = from - Notes(2);
                if (begins < 0 || begins + Notes(Portrait) >= diary.Count) continue;
                var seen = Enumerable.Range(0, 9).Select(part => diary[animal, begins + part * Notes(Portrait) / 9]).ToArray();
                if (seen.Any(note => note is not { Alive: true, Hunts: false, Flees: false })) continue;
                yield return new("portrait", Seconds(begins), Seconds(begins) + Portrait, Cast(diary, animal), seen.Select(note => note!.Value.Deed).Distinct().Count());
            }
    }

    private static IEnumerable<LandMoment> Walks(LandDiary diary)
    {
        foreach (var animal in diary.Animals)
            foreach (var (from, to) in diary.Stretches(animal, note => note.Deed == ClassicDeed.Walk))
                if (to - from > Notes(Walk) * .8f)
                    yield return new("walk", Seconds(from), Math.Min(Seconds(to) + 1.5f, Seconds(from) + Walk), Cast(diary, animal), 2 + diary[animal, from]!.Value.At.DistanceTo(diary[animal, to - 1]!.Value.At) * .1f);
    }

    // The timid, running for it.
    private static IEnumerable<LandMoment> Flights(LandDiary diary)
    {
        foreach (var pack in diary.Animals.Where(animal => animal.Record.Kind.Timid).GroupBy(animal => animal.Pack))
        {
            var first = pack.First();
            foreach (var (from, to) in diary.Stretches(first, note => note is { Flees: true, Alive: true }))
            {
                var along = pack.Where(animal => diary[animal, from + (to - from) / 2] is { Flees: true, Alive: true }).ToArray();
                if (to - from < Notes(Flight) || along.Length < 2) continue;
                yield return new("flight", Seconds(from) - 1, Math.Min(Seconds(to) + 1, Seconds(from) + 9), Cast(diary, [first, .. along.Where(animal => animal != first)]), 5 + along.Length * .4f);
            }
        }
    }
}
