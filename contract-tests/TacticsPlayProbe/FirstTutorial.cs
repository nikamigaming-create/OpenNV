using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.TacticsPlayProbe;

/// <summary>Plays the first training mission from its beginning to its end, as its teacher asks.</summary>
internal static class FirstTutorial
{
    internal static void Play(TacticsPlay play)
    {
        var player = new Player(play);
        var hero = play.Squad.Single();
        play.Command.Choose([hero]);
        player.Wait(4);
        player.Kill("room1dummy1");
        player.GoTo("Room1Dummy2");
        player.Kill("room1dummy2");
        player.Kill("room1dummy3");
        player.Empty(play.Tagged("room1dummy3").Single().Slot);
        player.GoTo("Room2");
        player.Empty(play.Stores.Single(store => store.Tag == "locker").Slot);
        TacticsHandwork.Equip(hero, hero.Pack.Single(item => item.Kind.Tag == "grenade"));
        player.Wait(3);
        foreach (var dummy in play.Tagged("dummiesRoom2").Where(dummy => dummy.IsHere).ToArray())
            if (dummy.IsHere && hero.Weapon is not null) player.Kill("dummiesRoom2");
        TacticsHandwork.Equip(hero, hero.Pack.Single(item => item.Kind.Name == "mp5Sub"));
        player.GoTo("Room3");
        player.Kill("dummyRoom3");
        // The wall to the next room has a hole that only somebody on their belly gets through.
        play.Command.Take(TacticsStance.Prone);
        player.GoTo("Room4");
        play.Command.Take(TacticsStance.Stand);
        var locked = play.Board.Gates.Single(gate => gate.Tag == "lockedDoor");
        for (var tries = 0; locked.IsLocked && tries < 50; tries++)
        {
            play.Command.UseSkill(TacticsSkill.Lockpick, locked.Slot);
            player.WaitForSquad("picking the lock");
        }
        player.GoTo("SneakZone");
        play.Command.Sneak(true);
        player.Wait(5);
        player.GoTo("BOSElder");
        play.Command.Sneak(false);
        player.Wait(5);
        player.Touch(play.Tagged("Elder").Single().Slot);
        player.Wait(6);
        play.Command.MoveTo(play.Zone("ExitGrid")!.Middle, runs: false);
        while (play.Story.End is null && play.Seconds < 2000) player.Wait(1);
        Console.WriteLine($"tut1 ends on {play.Story.End} after {play.Seconds:0} s; {play.Story.Experience} experience; told {string.Join(" ", player.Read)}");
        Check.That(play.Story.End == "World Map", "the first training mission ends well");
    }
}
