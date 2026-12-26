using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceWorld
{
    private readonly Dictionary<FalloutFormKey, IReadOnlyList<string?>> _activationFilters = [];

    /// <summary>
    /// Whether somebody may go through a locked door: as its owner, as a member of the faction it belongs to, with its key, or
    /// because the door has a script of its own that is asked when they try it. None of this unlocks it for anybody else.
    /// </summary>
    private bool AdmitsThroughLock(FalloutFormKey door, FalloutFormKey actor)
    {
        // A place's default rank belongs to the place. A person named as owner owns the door whatever that rank is.
        var owner = Ownership(door, inheritRank: false);
        if (owner.Owner is { } named)
        {
            if (records.GetEffective(named).Signature == "FACT")
            {
                if (BelongsTo(actor, named, owner.FactionRank ?? 0)) return true;
            }
            else if (owner.Global is null && owner.FactionRank is null && (named == Get(actor).Base || named == actor)) return true;
        }
        return EffectiveLock(door).Source?.Key is { } key && Carries(actor, key) || AsksItsScript(door, actor);
    }

    // Somebody whose record cannot be read has no claim to anything, and stands at the door like any stranger.
    private bool BelongsTo(FalloutFormKey actor, FalloutFormKey faction, int least)
    {
        try { return ActorFactions(actor).TryGetValue(faction, out var rank) && rank >= Math.Max(0, least); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException or OverflowException)
        {
            return false;
        }
    }

    /// <summary>Whether somebody has this thing on them. Asking does not fill the pockets of people whose belongings nobody has looked at yet.</summary>
    private bool Carries(FalloutFormKey actor, FalloutFormKey item)
    {
        if (Get(actor).Inventory is { } carried) return carried.Contents.Item(item)?.Count > 0;
        try { return InventorySourceContribution(actor, item) > 0; }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException or OverflowException)
        {
            return false;
        }
    }

    // A door with something to say about being tried is tried. Whether it lets anybody through is for its script to say.
    private bool AsksItsScript(FalloutFormKey door, FalloutFormKey actor)
    {
        if (Get(door) is not { Script: { } script, ScriptError: null }) return false;
        if (!_activationFilters.TryGetValue(script.Record.FormKey, out var filters))
        {
            try
            {
                filters = FalloutGameModeProgram.ReadEvents(FalloutDialogueTopic.ScriptText(script.Record.ReadSubrecords().Single(field => field.Signature == "SCTX").Data.Span))
                    .Where(block => block.Event.Equals("OnActivate", StringComparison.OrdinalIgnoreCase)).Select(block => block.Filter).ToArray();
            }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException) { filters = []; }
            _activationFilters.Add(script.Record.FormKey, filters);
        }
        return filters.Any(filter => filter is null || NameOf(actor).Equals(filter, StringComparison.OrdinalIgnoreCase) ||
            NameOf(Get(actor).Base).Equals(filter, StringComparison.OrdinalIgnoreCase));
    }

    private string NameOf(FalloutFormKey form)
    {
        var name = records.GetEffective(form).ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID").Data;
        return name.IsEmpty ? "" : FalloutDialogueTopic.Text(name.Span);
    }
}
