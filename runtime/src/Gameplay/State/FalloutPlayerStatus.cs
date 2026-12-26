using System.Globalization;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Content.Definitions;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>Something at work on the player: what it is, and what it does to which value.</summary>
internal sealed record FalloutWorkingEffect(FalloutFormKey Source, string Name, IReadOnlyList<(int Value, float Amount, bool Steady)> Works);

/// <summary>How the games write what works on somebody.</summary>
internal static class FalloutEffectWords
{
    /// <summary>The short name of a value, or nothing for those that the games keep to themselves.</summary>
    internal static string? Value(FalloutPluginStack records, int value)
    {
        if (!Enum.IsDefined((FalloutActorValueId)value) || value < 0) return null;
        // Three values were given another meaning than the name of their record says, or one that is spelled otherwise.
        var name = (FalloutActorValueId)value switch
        {
            FalloutActorValueId.Survival => "Throwing",
            FalloutActorValueId.Turbo => "DetectLifeRange",
            FalloutActorValueId.SleepDeprivation => "SleepDeprevation",
            var id => id.ToString()
        };
        if (records.EffectiveRecords("AVIF").FirstOrDefault(record => Text(record, "EDID").Equals("AV" + name, StringComparison.OrdinalIgnoreCase)) is not { } found) return null;
        var text = Text(found, "ANAM").Trim();
        if (text.Length == 0) text = Text(found, "FULL").Trim();
        return text.Length == 0 ? null : text;
    }

    internal static string Amount(float amount) => (amount < 0 ? "-" : "+") + MathF.Abs(amount).ToString("0.##", CultureInfo.InvariantCulture);

    /// <summary>All that one thing does, in a line. What changes a value every second says so.</summary>
    internal static string Line(IReadOnlyList<(int Value, float Amount, bool Steady)> works, Func<int, string?> value) =>
        string.Join(", ", works.GroupBy(work => (work.Value, work.Steady)).Select(group => (group.Key, Amount: group.Sum(work => work.Amount), Name: value(group.Key.Value)))
            .Where(row => row.Name is not null && row.Amount != 0).Select(row => $"{row.Name} {Amount(row.Amount)}{(row.Key.Steady ? "/s" : "")}"));

    private static string Text(FalloutPluginRecord record, string field) =>
        record.ReadSubrecords().FirstOrDefault(row => row.Signature == field).Data is { IsEmpty: false } data ? FalloutDialogueTopic.Text(data.Span) : "";
}

/// <summary>What people call the player for the life led so far.</summary>
internal sealed record FalloutKarmaTitle(string Alignment, string Picture, string Title)
{
    // The games have a title for each of the first thirty levels, and the last one stays.
    private const int Titles = 30;

    internal static FalloutKarmaTitle Read(FalloutPluginStack records, float karma, int level)
    {
        var (words, picture, kind) = FalloutKarma.Alignment(records, karma) switch
        {
            FalloutKarmaAlignment.VeryGood => ("Very Good", "saintly", "Good"),
            FalloutKarmaAlignment.Good => ("Good", "good", "Good"),
            FalloutKarmaAlignment.Evil => ("Evil", "bad", "Evil"),
            FalloutKarmaAlignment.VeryEvil => ("Very Evil", "evil", "Evil"),
            _ => ("Neutral", "neutral", "Neutral")
        };
        return new(words, $"Interface/Icons/PipboyImages/Karma icons/karma_{picture}.dds",
            FalloutGameSettingStrings.Read(records, $"sKarmicTitle{kind}{Math.Clamp(level, 1, Titles):00}"));
    }
}

/// <summary>What a people thinks of the player.</summary>
internal sealed record FalloutStanding(FalloutFormKey People, string Name, string? Picture, string Title, string Description)
{
    private static readonly string[] Tiers = ["None", "One", "Two", "Three"];

    internal static FalloutStanding Read(FalloutPluginStack records, FalloutFormKey people, int fame, int infamy)
    {
        var record = records.GetEffective(people);
        if (record.Signature != "REPU") throw new InvalidDataException("A standing is with a people that has a reputation record.");
        var setting = $"sRepTitlePos{Tiers[fame]}Neg{Tiers[infamy]}";
        var icon = record.ReadSubrecords().FirstOrDefault(field => field.Signature == "ICON").Data;
        return new(people, FalloutRecordDisplayName.ReadOrMissing(records, record), icon.IsEmpty ? null : FalloutDialogueTopic.Text(icon.Span),
            FalloutGameSettingStrings.Read(records, setting), FalloutGameSettingStrings.Read(records, setting + "Desc"));
    }
}

/// <summary>A challenge as the player sees it: how far along it is, and whether it was done.</summary>
internal sealed record FalloutChallengeRow(FalloutFormKey Form, FalloutChallengeKind Kind, string Name, string Description, int Progress, int Needed, bool Done, bool Again, string? Icon)
{
    internal string Along => Done && !Again ? $"{Needed}/{Needed}" : $"{Math.Min(Progress, Needed)}/{Needed}";
}
internal enum FalloutChallengeKind { Damage, Kill, Other }
