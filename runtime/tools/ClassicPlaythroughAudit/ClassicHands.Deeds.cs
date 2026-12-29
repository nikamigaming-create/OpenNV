using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;

namespace OpenNV.Runtime.Tools;

/// <summary>What the hands do when somebody attacks or talks.</summary>
internal sealed partial class ClassicHands
{
    private const int MostRounds = 80, Pursuit = 8;
    private readonly HashSet<int> _met = [];
    private int _heard;

    /// <summary>Which answer to give, by the lines on offer. The last one ends most conversations.</summary>
    internal Func<ClassicConversation, int> Reply { get; set; } = turn => turn.Options.Length - 1;

    private async Task Answer()
    {
        var turn = Player.Doors.Conversation!;
        _met.Add(turn.Serial);
        _heard++;
        await Until(() => Shown<ClassicConversationScreen>() is not null, "Nobody could be heard.");
        // Longer speeches go on line by line before there is anything to answer.
        for (var line = 1; line < turn.Replies.Length; line++)
        {
            Press(Key.Key1);
            await Frames(2);
        }
        var answer = turn.Options.Length == 0 ? 0 : Reply(turn);
        Say($"OPENNV_PLAYTHROUGH_TALK serial={turn.Serial} said={string.Join(",", turn.Replies.Select(row => $"{row.List}/{row.Id}"))} " +
            $"offered={string.Join(",", turn.Options.Select(row => $"{row.Source.MessageList}/{row.Source.MessageId}"))} answer={answer}");
        Press(Key.Key1 + answer);
        await Until(() => !ReferenceEquals(Player.Doors.Conversation, turn), "The answer changed nothing.");
        await Frames(2);
    }

    private bool MyTurn => Player.Combat is { Phase: ClassicCombatPhase.PlayerTurn, PendingStrike: null } && !Player.Moving;

    /// <summary>Fights until the fight is over, one way or the other.</summary>
    internal async Task Fight()
    {
        var (started, kills) = (Player.HitPoints, Kills);
        while (Player.Combat.Active == true && !Player.Dead)
        {
            await Until(() => MyTurn || Player.Combat.Active != true || Player.Dead, "The turn never came back.", FramesPerRound);
            if (!MyTurn) break;
            if (Player.Combat.Round > MostRounds) throw new InvalidOperationException($"The fight on {Player.MapPath} did not end.");
            var points = Player.Combat.PlayerActionPoints;
            if (Nearest() is { } foe) await Act(foe);
            await Until(() => MyTurn || Player.Combat.Phase != ClassicCombatPhase.PlayerTurn, "The deed was never finished.");
            if (MyTurn && Player.Combat.PlayerActionPoints == points)
            {
                Press(Key.Space);
                await Frames(2);
            }
        }
        await Frames(4);
        var worn = Player.Inventory.Worn?.Object.Pid;
        Say($"OPENNV_PLAYTHROUGH_FIGHT map={Player.MapPath} hp={started}->{Player.HitPoints} kills={Kills - kills} weapon={Player.Inventory.Held?.Object.Pid} armor={worn} rounds={Player.Combat.Round}");
    }

    /// <summary>Goes up to somebody, strikes first, and fights it out.</summary>
    internal async Task Attack(int serial)
    {
        await Calm();
        while (Player.Combat.Active == false && Player.Combat.IsLivingTarget(serial))
        {
            await Beside(serial);
            if (Player.Dead) return;
            await ClickThing(serial, attack: true);
            await Frames(10);
            await Calm();
        }
    }

    /// <summary>Picks a fight and only ever ends the turn, until the player falls.</summary>
    internal async Task Lose()
    {
        const int fights = 20;
        for (var fight = 0; fight < fights && !Player.Dead; fight++)
        {
            // People move about in a fight, so whom to provoke next is only known after the last one.
            var nearest = Player.Level.Objects.TopLevelObjects.Where(row => row.Prototype.ObjectType == 1 && Player.Combat.IsLivingTarget(row.Serial))
                .Select(row => (row.Serial, Way: WayBeside(row.Serial))).Where(row => row.Way is not null).OrderBy(row => row.Way!.Length).Select(row => (int?)row.Serial).FirstOrDefault();
            if (nearest is not { } serial) break;
            await Beside(serial);
            if (Player.Combat.Active != true && Player.Combat.IsLivingTarget(serial)) await ClickThing(serial, attack: true);
            while (Player.Combat.Active == true && !Player.Dead)
            {
                await Until(() => MyTurn || Player.Combat.Active != true || Player.Dead, "The turn never came back.", FramesPerRound);
                if (MyTurn) Press(Key.Space);
                await Frames(2);
            }
        }
        if (!Player.Dead) throw new InvalidOperationException("Nobody on this map could beat a player who does not fight back.");
        Say($"OPENNV_PLAYTHROUGH_FELL map={Player.MapPath} rounds={Player.Combat.Round}");
    }

    /// <summary>Saves, plays a stretch, and plays it again from that save whenever the player dies on it, as a person would.</summary>
    internal async Task Through(string stretch, Func<Task> play)
    {
        const int tries = 8;
        await SaveAndReload();
        for (var attempt = 1; ; attempt++)
        {
            try { await play(); }
            catch (Exception) when (Fallen) { }
            Say($"OPENNV_PLAYTHROUGH_STRETCH {stretch} attempt={attempt} died={Fallen}");
            if (!Fallen) return;
            if (attempt == tries) throw new InvalidOperationException($"{stretch} was not survived in {tries} tries.");
            await LoadAfterDeath();
        }
    }

    private bool Fallen => browser.PlayerController is not null && Player.Dead;

    /// <summary>Sees the death through to the menu and goes on from the last save.</summary>
    internal async Task LoadAfterDeath()
    {
        await Until(() => Shown<ClassicEndingScreen>() is not null, "The death was not told.");
        for (var frame = 0; Shown<ClassicEndingScreen>() is not null; frame++)
        {
            if (frame == 60) throw new InvalidOperationException("The death screen could not be left.");
            Press(Key.Escape);
            await Frames(10);
        }
        await ClickButton("ClassicReturnToBrowser");
        await ClickButton("ClassicContinue");
        await Until(() => browser.PlayerController is not null, "The last save did not open.");
        await Frames(10);
    }

    private ClassicFighter? Nearest() => Player.Combat.Members.Where(row => row.Handle != ClassicFighter.Player && row.Fighting && Player.Combat.IsLivingTarget(row.Handle - 1))
        .Select(row => new ClassicFighter(Player, row.Handle)).Where(row => row.Team != 0).MinBy(row => ClassicHexGrid.Distance(Player.Tile, row.Tile));

    // Loads an empty weapon, strikes whoever is in reach, or walks closer.
    private async Task Act(ClassicFighter foe)
    {
        var points = Player.Combat.PlayerActionPoints;
        if (Player.Inventory.Held is { Definition.Weapon: { Capacity: > 0 } weapon } held && held.Object.InstanceValues[0] == 0 &&
            Player.Inventory.Carried.Any(row => weapon.Takes(row.Definition.Ammo)))
        {
            Press(Key.R);
            await Frames(2);
            return;
        }
        await ClickThing(foe.Handle - 1, attack: true);
        if (!MyTurn || Player.Combat.PlayerActionPoints != points || Player.Combat.StepsLeft == 0) return;
        // Whoever stands next to the foe already can only wait for the next turn.
        // Running after somebody who flees only brings in the rest of the town.
        if (Player.ActorMotion.Apart(Player.Tile, foe.Source!) is <= 1 or > Pursuit) return;
        var way = Player.ActorMotion.Beside(foe.Source!).Where(Player.Walkable.Contains).Select(tile => ClassicHexGrid.Path(Player.Tile, tile, Player.Walkable))
            .Where(path => path.Length > 0).MinBy(path => path.Length);
        // In a crowd the way can be hidden behind people. Then the turn ends here.
        if (way is not null) await TryFloor([.. way.Take(Math.Min(3, Player.Combat.StepsLeft))]);
    }
}
