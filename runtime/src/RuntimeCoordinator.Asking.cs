using System.Globalization;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime;

/// <summary>The state of quests, globals and things in plain lines, for laying two games side by side. It only reads.</summary>
public partial class RuntimeCoordinator
{
    private uint PlayForm(FalloutFormKey key) => _nativePluginStack!.RuntimeFormId(key);
    private static string PlayVariables(IEnumerable<KeyValuePair<uint, double>> variables) => string.Concat(variables.Where(row => row.Value != 0)
        .OrderBy(row => row.Key).Select(row => string.Create(CultureInfo.InvariantCulture, $"{row.Key}:{row.Value:G9},")));

    /// <summary>Gives an open message its first answer, as a player in a hurry does, and says what it said.</summary>
    internal string? PlayAnswer() => _nativeQuestScripts?.AnswerFirst();

    internal void PlayQuestLedger(TextWriter to)
    {
        foreach (var quest in _nativeQuestState!.Capture())
            to.WriteLine($"Q {PlayForm(quest.Quest):x8} runs={(quest.Running == true ? 1 : 0)} ended={(quest.Completed ? 1 : 0)} failed={(quest.Failed ? 1 : 0)} stage={quest.Stage} " +
                $"done={string.Concat(quest.EnteredStages.Order().Select(stage => $"{stage},"))} goals={string.Concat((quest.Objectives ?? []).Where(goal => goal.Displayed || goal.Completed)
                    .OrderBy(goal => goal.Index).Select(goal => $"{goal.Index}:{(goal.Displayed ? 1 : 0) + (goal.Completed ? 2 : 0)},"))} vars={PlayVariables(quest.Variables)}");
        foreach (var known in _nativePluginStack!.EffectiveRecords("GLOB"))
            to.WriteLine(string.Create(CultureInfo.InvariantCulture, $"G {PlayForm(known.FormKey):x8} {_nativeGlobals!.Get(known.FormKey):G9}"));
    }

    private readonly Dictionary<FalloutFormKey, Dictionary<FalloutFormKey, FalloutDialogueInfo>> _playLines = [];
    /// <summary>One line of dialogue, found through its topic.</summary>
    private FalloutDialogueInfo PlayLine(uint topic, uint info)
    {
        var key = PlayKey(topic);
        if (!_playLines.TryGetValue(key, out var lines)) _playLines.Add(key, lines = FalloutDialogueTopic.Read(_nativePluginStack!, key).Infos.ToDictionary(line => line.Record.FormKey));
        return lines[PlayKey(info)];
    }
    internal string PlayJudge(uint topic, uint info, uint speaker)
    {
        try { return $"C {info:x8} {speaker:x8} {_nativeOpeningStageDriver!.Judge(PlayLine(topic, info), PlayKey(speaker))}"; }
        catch (Exception error) { return $"C {info:x8} {speaker:x8} none {error.Message.ReplaceLineEndings(" ")}"; }
    }
    /// <summary>FUNCTION ARGUMENT ARGUMENT RUNON SPEAKER, an f before an argument that names a form.</summary>
    internal string PlayWorth(string row)
    {
        var word = row.Split(' ');
        try
        {
            var asked = new FalloutCondition(_nativePluginStack!.GetEffective(PlayKey(0x7)), 0x60, 0, ushort.Parse(word[0], CultureInfo.InvariantCulture),
                Convert.ToUInt32(word[1].TrimStart('f').PadLeft(1, '0'), 16), Convert.ToUInt32(word[2].TrimStart('f').PadLeft(1, '0'), 16), uint.Parse(word[3], CultureInfo.InvariantCulture), 0);
            // The player has no lines: asked about the player, it is asked of whoever somebody speaks to.
            var who = PlayKey(Convert.ToUInt32(word[4], 16));
            if (PlayForm(who) == 0x14)
            {
                asked = asked with { RunOn = 1 };
                who = PlayKey(0x104e85);
            }
            var worth = _nativeOpeningStageDriver!.Worth(asked, who);
            return $"V {row} {(float.IsNaN(worth) ? "false" : worth.ToString("g7", CultureInfo.InvariantCulture))}";
        }
        catch (Exception error) { return $"V {row} ? {error.GetType().Name} {error.Message.ReplaceLineEndings(" ")}"; }
    }
    internal string? PlayConclude(uint topic, uint info, uint speaker, bool begin)
    {
        try
        {
            _nativeOpeningStageDriver!.Conclude(PlayLine(topic, info), PlayKey(speaker), begin);
            return null;
        }
        catch (Exception error) { return $"REFUSED line {info:x8} by {speaker:x8}: {error.Message.ReplaceLineEndings(" ")}"; }
    }

    internal string PlayReferenceLine(uint form)
    {
        try
        {
            var key = PlayKey(form);
            var one = _nativeReferences!.Get(key);
            var body = PlayKind(key) is "NPC_" or "CREA";
            return $"R {form:x8} off={(_nativeReferences.IsEnabled(key) ? 0 : 1)} gone={(one.Deleted || one.DeletePending || one.Taken ? 1 : 0)}{(body ? $" dead={(_nativeReferences.IsDead(key) ? 1 : 0)}" : "")} vars={PlayVariables(one.Variables)}";
        }
        catch (Exception error) { return $"R {form:x8} none {error.Message.ReplaceLineEndings(" ")}"; }
    }
}
