using System.Globalization;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    private (int Won, int Lost)? _caravanStatistics;
    internal object? CaravanState => (_serviceMenu as NativeCaravanMenu)?.State;

    private void OpenCaravanMenu(FalloutCaravanCommandRequest request)
    {
        if (AnotherMenuOpen || _player.FurnitureActive) throw new InvalidOperationException("Caravan cannot open while another player interaction owns input.");
        var world = _scripts.References ?? throw new InvalidOperationException("Caravan has no shared world owner.");
        var actor = world.Get(request.Opponent);
        if (actor.Deleted || actor.Destroyed || world.IsUnconscious(request.Opponent) || DialogueActorDead(request.Opponent))
            throw new InvalidOperationException("The Caravan opponent is unavailable.");
        var actorSource = _pluginStack.GetEffective(actor.Base);
        var fields = actorSource.ReadSubrecords().ToArray();
        var name = fields.SingleOrDefault(field => field.Signature == "FULL").Data;
        var opponentName = name.IsEmpty ? FalloutDialogueTopic.Text(fields.Single(field => field.Signature == "EDID").Data.Span) :
            FalloutDialogueTopic.Text(name.Span);
        var opponentInventory = world.Inventory(request.Opponent, SourcePlayerLevel, _globals).Contents;
        var caps = FalloutDialogueTopic.Find(_pluginStack, "MISC", "Caps001").FormKey;
        var source = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Caravan owned presentation source is absent.");
        var statistics = _caravanStatistics ??= ResolveCaravanStatistics(source);
        var session = new FalloutCaravanSession(_pluginStack, world.PlayerCaravanCards, request, _inventory, opponentInventory, caps,
            prepareCompleted: won =>
            {
                var index = won ? statistics.Won : statistics.Lost;
                _scripts.MiscStatistics.RequireIncrement(index);
                _scripts.Challenges.RequireStatisticIncrement(checked((ushort)index));
            }, completed: won =>
            {
                var index = won ? statistics.Won : statistics.Lost;
                // The statistic's changed event owns challenge publication.
                _scripts.MiscStatistics.Increment(index);
                GD.Print($"OPENNV_NATIVE_CARAVAN_RESULT opponent={request.Opponent} playerWon={won} statistic={index} " +
                    "owner=shared-inventory;misc-statistic;source-challenges parity=unverified");
            });
        // The game says this in just these words, which no setting holds.
        if (session.PlayerCurrency == 0)
        {
            SayPlainly("You do not have funds to play Caravan.");
            return;
        }
        var path = FalloutExecutableStringTable.ReadCaravanMenuPath(source.FalloutExecutablePath);
        var seat = new NativeCaravanSeat(opponentName, PlayerName, () => (_scripts.MiscStatistics.TryRead(statistics.Won) ?? 0, _scripts.MiscStatistics.TryRead(statistics.Lost) ?? 0), MenuSound);
        OpenServiceMenu(close => new NativeCaravanMenu(_pluginStack, path, session, seat, close));
        if (_serviceMenu is { } table) ShowHelpOnce(table, "HelpCaravanBetting", "HelpCaravanDeckBuilding", "HelpCaravanStartingCaravans", "HelpCaravanContractWar");
        GD.Print($"OPENNV_NATIVE_CARAVAN_MENU_OPEN opponent={request.Opponent} deck={request.Deck.Form} difficulty={request.AiType} " +
            $"maxBetFraction={request.BetPercentage.ToString(CultureInfo.InvariantCulture)} source={path} " +
            "owner=shared-caravan-match;source-card-collection;source-currency-inventories native-ai-strategy-and-matched-ui=unverified");
    }

    private static (int Won, int Lost) ResolveCaravanStatistics(RuntimeLiveContentSource source)
    {
        var names = FalloutExecutableStringTable.ReadMiscStatisticNames(source.FalloutExecutablePath);
        int Resolve(bool won)
        {
            var matches = names.Where(name => name.Contains("Caravan", StringComparison.OrdinalIgnoreCase) &&
                (won ? name.EndsWith("Won", StringComparison.OrdinalIgnoreCase) || name.EndsWith("Wins", StringComparison.OrdinalIgnoreCase) :
                    name.EndsWith("Lost", StringComparison.OrdinalIgnoreCase) || name.EndsWith("Losses", StringComparison.OrdinalIgnoreCase))).ToArray();
            if (matches.Length != 1) throw new NotSupportedException("Owned Caravan outcome statistic name is absent or ambiguous.");
            return FalloutMiscStatisticNames.Index(source, matches[0]);
        }
        return (Resolve(true), Resolve(false));
    }

    public override void _ExitTree() => CloseServiceMenu();
}
