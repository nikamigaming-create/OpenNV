namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What the player has heard of, and can therefore ask other people about.</summary>
internal sealed partial class ClassicPlayerSession
{
    private readonly HashSet<string> _wordsMet = new(StringComparer.Ordinal);

    /// <summary>Somebody said this to the player, or the player read it.</summary>
    internal void Meet(string text)
    {
        // Only the first game lets the player ask.
        if (Choice.Campaign == "fallout-1") _wordsMet.UnionWith(ClassicTopics.Words(text));
    }

    /// <summary>Every word the player has come across, along with the places on their map and the tasks in their journal.</summary>
    internal IReadOnlySet<string> WordsMet()
    {
        foreach (var place in KnownPlaces()) Meet(place.Area);
        var progress = Doors.Globals;
        foreach (var task in ClassicJournal.Read(Catalog))
            if (progress.GetValueOrDefault(task.Variable) >= task.Shown) Meet(task.Name);
        return _wordsMet;
    }
}
