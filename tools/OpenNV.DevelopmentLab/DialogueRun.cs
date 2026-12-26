using OpenNV.Runtime.Content;

// Reads every line of dialogue in the loaded game and asks whether the engine would let it be said. It does not ask whether somebody is there to say it.
internal static class DialogueRun
{
    internal static void Run(FalloutPluginStack records)
    {
        var lines = 0;
        var silent = 0;
        var refused = new Dictionary<string, List<string>>();
        foreach (var record in records.EffectiveRecords("INFO"))
        {
            ++lines;
            try
            {
                var info = FalloutDialogueTopic.Decode(record);
                var radio = (FalloutDialogueCategory)info.Type == FalloutDialogueCategory.Radio;
                if (info.Responses.Count == 0) ++silent;
                FalloutDialogueTopic.RequireFlags(info, randomSelection: true, npcConversation: info.NextSpeaker != 0, immediateResults: true, radio: radio);
                _ = info.Asked;
            }
            catch (Exception error)
            {
                var reason = error.Message.Replace(record.FormKey.ToString(), "*");
                if (!refused.TryGetValue(reason, out var named)) refused[reason] = named = [];
                named.Add(record.FormKey.ToString());
            }
        }
        foreach (var (reason, named) in refused.OrderByDescending(row => row.Value.Count)) Console.WriteLine($"{named.Count,5} dialogue: {reason} | {string.Join(' ', named.Take(6))}");
        Console.WriteLine($"DIALOGUE lines={lines} without_words={silent} refused={refused.Values.Sum(named => named.Count)}");
    }
}
