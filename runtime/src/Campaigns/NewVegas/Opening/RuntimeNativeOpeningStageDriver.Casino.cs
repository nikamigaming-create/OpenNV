using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

// The casinos of New Vegas: sitting down at a table or a machine, the chips that change hands, and what the house thinks of it.
internal partial class RuntimeNativeOpeningStageDriver
{
    private readonly FalloutSoundRandomState _menuSoundRandom = new((ulong)Random.Shared.NextInt64());

    private FalloutCasino Casino(FalloutFormKey form) => FalloutCasino.Read(_pluginStack.GetEffective(form));

    internal int CasinoWinningsLevel(FalloutFormKey form) => _scripts.CasinoWinnings.Level(Casino(form));

    private void OpenCasinoGame(string game, FalloutFormKey form, int least, int most, int earnedBefore)
    {
        var casino = Casino(form);
        var winnings = _scripts.CasinoWinnings;
        int Chips() => _inventory.Item(casino.Chip)?.Count ?? 0;
        var refused = winnings.Level(casino) >= FalloutCasinoWinnings.Banned ? "sGamblingBannedText" : Chips() < Math.Max(1, least) ? "sGamblingBrokeText" :
            earnedBefore > 0 && winnings.Earned(form) < earnedBefore ? "sGamblingMinWinText" : null;
        if (refused is not null)
        {
            SayPlainly(FalloutGameSettingStrings.Read(_pluginStack, refused));
            GD.Print($"OPENNV_CASINO_REFUSED casino={form} game={game} reason={refused}");
            return;
        }
        var fortune = new FalloutFortune(Math.Clamp((int)_playerSkills.Value("Luck"), 1, 10), Random.Shared.NextDouble);
        var seat = new NativeCasinoSeat(casino, least, most, fortune, Chips, change =>
        {
            if (change != 0) InventoryCommands.Execute(new(change > 0 ? FalloutInventoryCommandKind.Add : FalloutInventoryCommandKind.Remove, _pluginStack.RuntimeFormKey(0x14), Item: casino.Chip, Count: Math.Abs(change), Silent: true));
        }, () => winnings.Earned(form), change =>
        {
            winnings.Earn(casino, change);
            // Somebody of the house comes along once the player has won enough to be noticed. Who, and what they say, is that casino's own quest.
            if (casino.WinningsQuest is { } quest && winnings.Level(casino) > 0) _quests.SetRunning(quest, true);
        }, () => winnings.Level(casino) >= FalloutCasinoWinnings.Banned, () => Tally(game switch { "blackjack" => "Blackjack Games Played", "roulette" => "Roulette Games Played", _ => "Slots Games Played" }), MenuSound);
        OpenServiceMenu(close => game switch
        {
            "blackjack" => new NativeOwnedBlackjackMenu(_pluginStack, seat, close),
            "roulette" => new NativeOwnedRouletteMenu(_pluginStack, seat, close),
            _ => new NativeOwnedSlotMachineMenu(_pluginStack, seat, close),
        });
        if (_serviceMenu is { } table) ShowHelpOnce(table, game switch { "blackjack" => "HelpBlackjack", "roulette" => "HelpRoulette", _ => "HelpSlots" });
    }

    private void MenuSound(string editorId)
    {
        try
        {
            var record = FalloutSoundRecordReader.Find(_pluginStack, editorId);
            var player = NativeOwnedSoundPlayback.CreateMenu(FalloutSoundRecordReader.Read(_pluginStack, record.FormKey), _pluginStack, RuntimeLiveContentSource.Current!, _menuSoundRandom);
            player.ProcessMode = ProcessModeEnum.Always;
            AddChild(player);
            player.Finished += player.QueueFree;
            player.Play();
        }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException or KeyNotFoundException or FileNotFoundException)
        {
            GD.PushWarning($"OPENNV_MENU_SOUND_UNBOUND sound={editorId} reason={error.Message}");
        }
    }
}
