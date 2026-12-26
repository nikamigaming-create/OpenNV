using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Creatures;

/// <summary>The original's records of its kinds of people and animals.</summary>
internal sealed class CritterWriter(ExportJob job, SharedPart part)
{
    private const int Critter = 1 << 24;

    private readonly ClassicMapCatalog _catalog = job.OpenGame(part);

    internal CritterKinds Write()
    {
        var kinds = Fallout1NativeLists.Read(_catalog.Read("proto/critters/critters.lst", out _)).Count;
        var words = ClassicItemDefinitions.Messages(_catalog.Read("text/english/game/pro_crit.msg", out _));
        var pictures = Fallout1NativeLists.Read(_catalog.Read("art/critters/critters.lst", out _));
        return new([.. Enumerable.Range(1, kinds).Select(number => Describe(number, words, pictures)).OfType<CritterKind>()]);
    }

    private CritterKind? Describe(int number, Dictionary<int, string> words, IReadOnlyList<string> pictures)
    {
        var id = SharedIdentity.Critter(job.Game, number);
        try
        {
            var kind = ClassicCritterDefinition.Read(_catalog.Read(Fallout1NativeObjectGraphReader.ResolvePrototype(_catalog, Critter | number).LogicalPath!, out _));
            return new(id, pictures[(int)(kind.Fid & 0xfff)].Split(',')[0].Trim().ToLowerInvariant(), kind.Experience, kind.KilledAs, kind.Body, kind.AiPacket, kind.Team, kind.Flags, kind.Trades,
                kind.Stats, kind.Skills, words.GetValueOrDefault(kind.Message), words.GetValueOrDefault(kind.Message + 1), Talk(kind.Script), kind.DamageType);
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
        {
            part.Unsupported(id, error.Message);
            return null;
        }
    }

    // The upper byte of a script number says what kind of thing it belongs to.
    private string? Talk(int script) => script < 0 ? null
        : SharedIdentity.Talk(job.Game, Path.GetFileNameWithoutExtension(_catalog.ScriptPath(script & 0xffffff)));
}
