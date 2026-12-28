namespace OpenNV.Runtime.Gameplay.Bots;

/// <summary>A carried thing the player ought to use or put on now, and the inventory page that lists it.</summary>
internal sealed record BotPocketNeed(string Item, int Page);

// Opens the Pip-Boy as a player does when a gun runs dry or a wound gets
// serious, picks the thing from its list and puts the device away again.
internal sealed class BotPockets
{
    internal const float RestSeconds = 2, PutAwaySeconds = 2;
    // A thing that has been taken out this often and is still wanted does not help.
    internal const int MaximumOpenings = 6;
    private string? _item;
    private int _openings;
    private float _rest, _puttingAway;
    private bool _pageTurned, _taken;

    internal static IEnumerable<BotCampaignChoice> Offered(IReadOnlyList<BotCampaignControl> controls) =>
        controls.Where(control => control.Kind is "inventory-item" or "inventory-page" or "list-further").Select(control => new BotCampaignChoice(
            control.Identity ?? throw new InvalidDataException("An inventory row has no identity."),
            control.Path, control.Text, control.Kind!, control.Menu ?? ""));

    /// <summary>What to do about the player's pockets, or nothing when they need no attention.</summary>
    internal BotCampaignCommand? Tick(BotPocketNeed? need, IReadOnlyList<BotCampaignChoice> offered, bool handsFree, float seconds)
    {
        _rest = Math.Max(0, _rest - seconds);
        if (need?.Item != _item)
        {
            _item = need?.Item;
            _openings = 0;
            _pageTurned = _taken = false;
        }
        if (offered.Count != 0) return InOpenPockets(need, offered, seconds);
        _pageTurned = _taken = false;
        _puttingAway = 0;
        if (need is null || !handsFree || _rest > 0 || _openings >= MaximumOpenings) return null;
        ++_openings;
        _rest = RestSeconds;
        return new(BotCampaignCommandKind.OpenPockets);
    }

    private BotCampaignCommand InOpenPockets(BotPocketNeed? need, IReadOnlyList<BotCampaignChoice> offered, float seconds)
    {
        if (need is not null && !_taken)
        {
            if (offered.FirstOrDefault(row => row.Kind == "inventory-item" && row.Identity.StartsWith(need.Item + ":", StringComparison.Ordinal)) is { } thing)
            {
                _taken = true;
                return new(BotCampaignCommandKind.Choice, Path: thing.Path);
            }
            if (!_pageTurned && offered.FirstOrDefault(row => row.Kind == "inventory-page" && row.Identity == need.Page.ToString()) is { } page)
            {
                _pageTurned = true;
                return new(BotCampaignCommandKind.Choice, Path: page.Path);
            }
            // A long list goes on below its frame, until its last row stands alone.
            if (offered.Count(row => row.Kind == "inventory-item") > 1 && offered.FirstOrDefault(row => row.Kind == "list-further") is { } further)
                return new(BotCampaignCommandKind.Choice, Path: further.Path);
        }
        var asked = _puttingAway > 0;
        _puttingAway = asked ? _puttingAway - seconds : PutAwaySeconds;
        _rest = RestSeconds;
        return new(asked ? BotCampaignCommandKind.None : BotCampaignCommandKind.ClosePockets);
    }
}
