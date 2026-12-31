using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Talk;

/// <summary>What people say and what happens then: every script as steps, and what the campaign as a whole keeps.</summary>
internal sealed class TalkModule : IContentModule
{
    private const string Commands = "commands", State = "state", Quests = "quests", Travel = "travel", Scripts = "scripts";
    private const string BookPath = "tools/OpenNV.SharedContent/Talk/commands.json";

    public string Name => "talk";

    public int Version => 2;

    public IReadOnlyList<string> Parts(ExportJob job) => [Commands, State, Quests, Travel, Scripts];

    public void Write(ExportJob job, IReadOnlyList<string> parts)
    {
        foreach (var name in parts)
        {
            var part = job.Begin(this, name);
            switch (name)
            {
                case Commands:
                    part.Document(name, Book(job, part), SharedOrigin.Authored);
                    break;
                case State:
                    part.Document(name, new CampaignWriter(job, part).State(), SharedOrigin.Local);
                    break;
                case Quests:
                    part.Document(name, new CampaignWriter(job, part).Quests(), SharedOrigin.Local);
                    break;
                case Travel:
                    part.Document(name, new CampaignWriter(job, part).Travel(), SharedOrigin.Local);
                    break;
                case Scripts:
                    WriteScripts(job, part);
                    break;
                default: throw new ArgumentException($"The module has no part {name}.");
            }
            part.Finish();
        }
    }

    private static CommandBook Book(ExportJob job, SharedPart part) => SharedDocument.Read<CommandBook>(part.ReadRepository(job.Repository, BookPath));

    // All scripts are one part: their lists of lines name each other, and reading them all takes seconds.
    private static void WriteScripts(ExportJob job, SharedPart part)
    {
        var writer = new ScriptWriter(job, part, Book(job, part));
        foreach (var script in writer.Names()) part.Document($"{Scripts}/{script}", writer.Write(script), SharedOrigin.Local);
    }
}
