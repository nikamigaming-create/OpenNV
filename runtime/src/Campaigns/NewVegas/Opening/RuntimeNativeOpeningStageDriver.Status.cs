using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

/// <summary>What the player's device tells about the player.</summary>
internal partial class RuntimeNativeOpeningStageDriver
{
    internal IReadOnlyList<FalloutWorkingEffect> EffectsAtWork => _playerSkills.AtWork((form, error) => Unanswered($"effect {form}", error));

    internal FalloutKarmaTitle KarmaTitle => FalloutKarmaTitle.Read(_pluginStack, _playerActorValues.ReadCurrent(23), SourcePlayerLevel);

    /// <summary>The peoples whom the player has met: by what was done to them, or by having found a place of theirs.</summary>
    internal IReadOnlyList<FalloutStanding> Standings
    {
        get
        {
            var world = _scripts.References!;
            var result = new List<FalloutStanding>();
            var found = FalloutWorldMap.SourceMarkers(_pluginStack).Where(marker => marker.Marker.Reputation is not null && world.MapMarkerState(marker.Marker).CanTravel)
                .Select(marker => marker.Marker.Reputation!.Value).ToHashSet();
            foreach (var record in _pluginStack.EffectiveRecords("REPU"))
                try
                {
                    var people = record.FormKey;
                    if (found.Contains(people) || world.Reputation(people, 0) != 0 || world.Reputation(people, 1) != 0)
                        result.Add(FalloutStanding.Read(_pluginStack, people, world.ReputationTier(people, 1), world.ReputationTier(people, 0)));
                }
                catch (Exception error) when (error is NotSupportedException or InvalidDataException or KeyNotFoundException)
                {
                    Unanswered($"standing {record.FormKey}", error);
                }
            return [.. result.OrderBy(standing => standing.Name, StringComparer.CurrentCultureIgnoreCase)];
        }
    }

    /// <summary>Everything that is counted, under the name that the game gives it. A count is missing when an old save did not know it.</summary>
    internal IReadOnlyList<(string Name, int? Count)> DeedCounts =>
        [.. FalloutMiscStatisticNames.All(RuntimeLiveContentSource.Current ?? throw new NotSupportedException("The player's deeds have no owned list.")).Select((name, index) => (name, _scripts.MiscStatistics.TryRead(index)))];

    internal IReadOnlyList<FalloutChallengeRow> ChallengeRows => _scripts.Challenges.Rows((form, error) => Unanswered($"challenge {form}", error));

    /// <summary>Treats one part of the body with whatever the game lets one treat it, or says why not.</summary>
    internal string? TreatLimb(int part)
    {
        foreach (var slot in new[] { FalloutDefaultObject.Stimpak, FalloutDefaultObject.DoctorsBag })
        {
            if (slot == FalloutDefaultObject.DoctorsBag && _pluginStack.IsStandaloneFallout3) continue;
            if (FalloutDefaultObjects.Read(_pluginStack, slot) is not { } form || _inventory.Item(form) is not { Count: > 0 } || !_ingestibles.TreatsLimbs(form)) continue;
            CommitAidUse(form, _ingestibles.PrepareLimb(form, part));
            return null;
        }
        return "Nothing you carry can treat this.";
    }
}
