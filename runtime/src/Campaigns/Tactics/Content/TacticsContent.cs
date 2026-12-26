using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Content;

/// <summary>Everything an installed Fallout Tactics has to tell, read from it and nowhere else. Missions and entities are read when they are asked for.</summary>
internal sealed class TacticsContent(TacticsInstall install)
{
    private static readonly TacticsEntityReader Alone = new(new Dictionary<int, TacticsEntity>());

    internal TacticsInstall Install => install;
    internal TacticsGameTables Tables { get; } = TacticsGameTables.Read(install);
    internal TacticsGameTexts Texts { get; } = new(install);
    internal TacticsSounds Sounds { get; } = TacticsSounds.Read(install);
    internal TacticsCampaignContent Campaign { get; } = TacticsCampaignContent.Read(install);

    internal TacticsMissionContent Mission(string name) => TacticsMissionContent.Read(TacticsMission.Read(install.Read(name), name), name);

    internal TacticsVoices Voices(TacticsMissionContent mission) => TacticsVoices.Read(install, Texts.OfMission(mission.File.Head), mission);

    /// <summary>Somebody from a file of their own: a recruit, a finished character or a member of a force.</summary>
    internal TacticsActor Actor(string name) => TacticsActor.Read(Entity(name, "Actor"), Alone);

    /// <summary>A thing from a file of its own, such as the quartermaster gets it.</summary>
    internal TacticsItem Item(string name)
    {
        var entity = TacticsEntity.ReadFile(install.Read(name), name);
        return TacticsItem.Kinds.Contains(entity.Kind) ? TacticsItem.Read(entity, Alone) : throw new InvalidDataException($"{name} is a {entity.Kind} and cannot be carried.");
    }

    private TacticsEntity Entity(string name, string kind)
    {
        var entity = TacticsEntity.ReadFile(install.Read(name), name);
        return entity.Kind == kind ? entity : throw new InvalidDataException($"{name} is a {entity.Kind} and no {kind}.");
    }
}
