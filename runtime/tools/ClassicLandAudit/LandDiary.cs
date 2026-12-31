using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>What one animal does at one moment.</summary>
internal readonly record struct LandNote(Vector2 At, float Speed, ClassicDeed Deed, bool Hunts, bool Flees, Vector2 Facing)
{
    internal bool Alive => Deed is not (ClassicDeed.Fall or ClassicDeed.Lie);
}

/// <summary>
/// The next minutes of a country, learned from a second one that lives the same life ahead of time. Like somebody who knows
/// the place, the camera can then wait where something will happen, and nothing has to be made to happen.
/// </summary>
internal sealed class LandDiary
{
    internal const float Step = 1 / 30f;
    /// <summary>The time between two notes.</summary>
    internal const float Pause = Step * StepsANote;
    private const int StepsANote = 3;

    private readonly Dictionary<ClassicAnimal, LandNote?[]> _notes = [];
    internal int Count { get; }
    internal IEnumerable<ClassicAnimal> Animals => _notes.Keys;

    /// <summary>The way of one dry bush, a note at a time, from the note at which it came.</summary>
    internal sealed record Bush(ClassicTumbleweed Key, int From, List<Vector3> Way);
    private readonly Dictionary<ClassicTumbleweed, Bush> _bushes = [];
    private readonly Func<ClassicAnimal, float> _tall;
    internal IEnumerable<Bush> Bushes => _bushes.Values;

    /// <param name="tall">How high an animal stands, in metres.</param>
    internal LandDiary(ClassicWildlife ahead, ClassicTumbleweeds bushes, Vector2 middle, float seconds, Func<ClassicAnimal, float> tall)
    {
        Count = (int)(seconds / Pause);
        _tall = tall;
        ahead.Advance(0, middle);
        bushes.Advance(0, middle);
        for (var note = 0; note < Count; note++)
        {
            foreach (var animal in ahead.Awake) Row(animal)[note] = Note(animal);
            foreach (var bush in bushes.All) Row(bush, note).Way.Add(bush.At);
            for (var step = 0; step < StepsANote; step++)
            {
                ahead.Advance(Step, middle);
                bushes.Advance(Step, middle);
            }
        }
    }

    private LandNote?[] Row(ClassicAnimal animal) => _notes.TryGetValue(animal, out var row) ? row : _notes[animal] = new LandNote?[Count];

    private Bush Row(ClassicTumbleweed bush, int note) => _bushes.TryGetValue(bush, out var row) ? row : _bushes[bush] = new(bush, note, []);

    internal LandActor Actor(ClassicAnimal animal) =>
        new(animal, animal.Record.Kind.Art, _tall(animal), animal.Record.Kind.Girth * 2.4f, seconds => (At(animal, seconds), _tall(animal) * .5f),
            seconds => this[animal, Mathf.RoundToInt(seconds / Pause)]?.Facing ?? animal.Heading);

    internal LandActor Actor(Bush bush)
    {
        return new(bush.Key, "tumbleweed", bush.Key.Round * 2, bush.Key.Round * 2, Way);

        (Vector2, float) Way(float seconds)
        {
            var note = Math.Clamp(seconds / Pause - bush.From, 0, bush.Way.Count - 1);
            var first = Mathf.FloorToInt(note);
            var at = bush.Way[first].Lerp(bush.Way[Math.Min(first + 1, bush.Way.Count - 1)], note - first);
            return (new(at.X, at.Z), bush.Key.Round);
        }
    }

    private static LandNote Note(ClassicAnimal animal) =>
        new(animal.At, animal.Speed, animal.Deed, animal.Pack.Quarry is not null, animal.Fear.Left > 0, animal.Heading);

    internal LandNote? this[ClassicAnimal animal, int note] => _notes[animal][Math.Clamp(note, 0, Count - 1)];

    /// <summary>Where an animal is at a time, between two notes if need be.</summary>
    internal Vector2 At(ClassicAnimal animal, float seconds)
    {
        var note = seconds / Pause;
        var first = Mathf.FloorToInt(note);
        var here = this[animal, first]?.At ?? animal.At;
        var next = this[animal, first + 1]?.At ?? here;
        return here.Lerp(next, note - first);
    }

    /// <summary>The longest stretches of time in which something holds for an animal.</summary>
    internal IEnumerable<(int From, int To)> Stretches(ClassicAnimal animal, Func<LandNote, bool> holds)
    {
        var from = -1;
        for (var note = 0; note <= Count; note++)
        {
            var now = note < Count && this[animal, note] is { } known && holds(known);
            if (now && from < 0) from = note;
            if (now || from < 0) continue;
            yield return (from, note);
            from = -1;
        }
    }
}
