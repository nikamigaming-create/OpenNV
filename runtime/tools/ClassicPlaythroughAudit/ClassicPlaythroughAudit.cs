using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Plays the opening of a classic campaign from its first map with the mouse and the keys only: Vault 13 to Shady Sands,
/// or the Temple of Trials to Klamath. It saves and reloads on arrival, then wins a fight armed and armored and loses one.
/// Arguments: install, campaign, New Vegas data or "-", and how far to go: "road" or "fights". With "talks" and a list of
/// people as map:serial it holds their conversations instead; :+55 after that puts an item in the player's pockets, :17=1 sets a fact.
/// </summary>
public sealed partial class ClassicPlaythroughAudit : Node
{
    private ClassicHands _hands = null!;
    private ClassicPlayerSession Player => _hands.Player;

    public override async void _Ready()
    {
        var folder = Path.Combine(Path.GetTempPath(), "opennv-classic-playthrough-" + Guid.NewGuid().ToString("N"));
        var code = 1;
        try
        {
            if (OS.GetCmdlineUserArgs() is not [var install, "fallout-1" or "fallout-2", var assets, "road" or "fights" or "talks", .. var people] args)
                throw new ArgumentException("Provide install, campaign, New Vegas data or -, and road, fights or talks with people.");
            var campaign = args[1];
            // Without a display the window has no size of its own.
            GetWindow().Size = new(1280, 720);
            Directory.CreateDirectory(folder);
            var browser = new ClassicWorldBrowser { ShowsFilms = false };
            AddChild(browser);
            IFalloutClassicOwnedSource source = campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
            var slot = Path.Combine(folder, "campaign.json");
            browser.Configure(source, slot, assets == "-" ? null : assets, campaign);
            _hands = new(browser);
            if (args[3] == "talks") _hands.Reply = _hands.Explore;
            ClassicHands.Say($"OPENNV_PLAYTHROUGH_OPEN campaign={campaign} screen={GetViewport().GetVisibleRect().Size}");
            await _hands.BeginCampaign();
            if (args[3] == "talks") await Talks(folder, slot, people);
            else await Openings(campaign, fights: args[3] == "fights");
            code = 0;
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
        }
        finally
        {
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            GetTree().Quit(code);
        }
    }

    private async Task Openings(string campaign, bool fights)
    {
        if (campaign == "fallout-1") await VaultToShadySands();
        else await TempleToKlamath();
        await _hands.SaveAndReload();
        ClassicHands.Say($"OPENNV_CLASSIC_PLAYTHROUGH_ROAD_PASS campaign={campaign} at={Player.MapPath} steps={Player.CompletedSteps} kills={_hands.Kills} hp={Player.HitPoints} input=pointer+keys saved=true");
        if (fights) await Fights(campaign == "fallout-1" ? Rifleman : Loner);
    }

    private async Task VaultToShadySands()
    {
        await _hands.Equip(row => row.Definition.Weapon is { Capacity: > 0 }, "EquipRightHand");
        await _hands.Through("vault-to-shady-sands", () => _hands.Travel("Shady Sands", "maps/shady", towards: "Vault 15"));
    }

    private const int PlasticExplosives = 85, LitPlasticExplosives = 209;
    // Where things stand in the Temple of Trials: a jar with explosives, the door they are for, the last chest and the last opponent.
    private const int ExplosivesJar = 2400, SealedDoor = 2008, OfferingChest = 3844, Challenger = 3394;
    private static readonly int[] ReadyToFight = [106, 109, 115, 120, 134, 136, 141, 143];

    private async Task TempleToKlamath()
    {
        await _hands.Equip(row => row.Definition.Weapon is not null, "EquipRightHand");
        await _hands.Through("temple-entrance", async () =>
        {
            await _hands.Leave(row => row.InstanceValues[0] == Player.Catalog.MapIndex("maps/arcaves.map"));
            await _hands.Leave(row => row.InstanceValues[2] == 1);
        });
        // A door that only gives way to an explosion.
        await _hands.Through("temple-door", async () =>
        {
            await _hands.TakeAll(ExplosivesJar);
            await _hands.Blast(SealedDoor, PlasticExplosives, LitPlasticExplosives);
            await _hands.Leave(row => row.InstanceValues[2] == 2);
        });
        await _hands.Through("temple-trial", Trial);
        await _hands.Through("arroyo-to-klamath", async () =>
        {
            await _hands.Equip(row => row.Definition.Weapon is not null, "EquipRightHand");
            await _hands.Leave(row => row.InstanceValues[0] == Player.Catalog.MapIndex("maps/arbridge.map"));
            await _hands.Travel("Klamath", "maps/kla");
        });
    }

    // The last trial is fought with bare hands and empty pockets.
    private async Task Trial()
    {
        await _hands.LeaveAll(OfferingChest);
        _hands.Reply = turn => Math.Max(0, Array.FindIndex(turn.Options, row => ReadyToFight.Contains(row.Source.MessageId)));
        try { await _hands.Meet(Challenger); }
        finally { _hands.Reply = turn => turn.Options.Length - 1; }
        await _hands.TakeAll(OfferingChest);
        await _hands.Leave(row => row.InstanceValues[0] == Player.Catalog.MapIndex("maps/arvillag.map"));
    }

    // A guard with a rifle in Shady Sands, and a man with a crowbar in a quiet corner of Klamath, where everybody else would come to his help.
    private const int Rifleman = 396, Loner = 3146;
    private const int LeatherArmor = 1;

    private async Task Fights(int opponent)
    {
        // Neither opening leads past armor that a new character could win, so the check hands it over.
        Player.Inventory.Give(LeatherArmor, 1);
        await _hands.Equip(row => row.Definition.Armor is not null, "EquipArmor");
        // A fumble can cost the weapon in the middle of the fight.
        var (kills, weapon) = (_hands.Kills, Player.Inventory.Held?.Object.Pid ?? throw new InvalidDataException("The fight would begin with bare hands."));
        await _hands.Through("armed-fight", () => _hands.Attack(opponent));
        if (_hands.Kills == kills || Player.Combat.Active != false || Player.Inventory.Worn is null) throw new InvalidDataException("The armed fight ended without being won.");
        ClassicHands.Say($"OPENNV_CLASSIC_PLAYTHROUGH_WON campaign={Player.Choice.Campaign} weapon={weapon} stillHeld={Player.Inventory.Held is not null} armor={Player.Inventory.Worn.Object.Pid} hp={Player.HitPoints} " +
            $"kills={_hands.Kills - kills} experience={Player.Experience} armorFrom=diagnostic-setup");
        await _hands.SaveAndReload();
        await _hands.Lose();
        var fell = Player.MapPath;
        await _hands.LoadAfterDeath();
        if (Player.HitPoints <= 0 || Player.Inventory.Worn is null) throw new InvalidDataException("The game before the lost fight did not come back.");
        ClassicHands.Say($"OPENNV_CLASSIC_PLAYTHROUGH_LOST campaign={Player.Choice.Campaign} on={fell} lastSaveKept=true hp={Player.HitPoints}");
    }
}
