using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>A pair of hands on the mouse and the keyboard. The game is read to decide what to press and never changed any other way.</summary>
internal sealed partial class ClassicHands(ClassicWorldBrowser browser)
{
    private const int LongestStride = 8, FramesPerDeed = 3600;
    // A deck full of creatures takes minutes until each of them has had its turn.
    private const int FramesPerRound = FramesPerDeed * 5;
    private static readonly float[] Turns = [-.45f, .97f, 2.25f, -1.45f, -2.8f];
    private static readonly float[] Shares = [0, -.2f, .2f, -.4f, .4f];
    // Where on a hex to click: its middle, or towards a side when somebody stands in front of the middle.
    private static readonly Vector3[] Spots = [Vector3.Zero, new(.3f, 0, 0), new(-.3f, 0, 0), new(0, 0, .3f), new(0, 0, -.3f)];
    private static readonly float[] Heights = [1, 1.4f, .6f, .3f, 1.8f, .1f];
    private Viewport Screen => browser.GetViewport();
    internal ClassicPlayerSession Player => browser.PlayerController?.Player ?? throw new InvalidOperationException("Nobody is playing.");
    private ClassicWorldPreview World => browser.PlayerController!.GetParent<ClassicWorldPreview>();
    internal int Kills => Player.Combat.Kills;
    /// <summary>Whether the story is over.</summary>
    internal bool Finished => browser.PlayerController is not null && Player.Finished;
    /// <summary>Whether a fight goes on, or has just cost the player their life.</summary>
    internal bool Fighting => browser.PlayerController is not null && (Player.Dead || Player.Combat.Active == true);

    // ------------------------------------------------ keys, clicks and waiting

    internal async Task Frames(int count)
    {
        for (var frame = 0; frame < count; frame++) await browser.ToSignal(browser.GetTree(), SceneTree.SignalName.ProcessFrame);
    }

    /// <summary>Tells how far the play has come, with the seconds it took. The console passes it on at once.</summary>
    internal static void Say(string what) => Console.WriteLine($"{what} seconds={Time.GetTicksMsec() / 1000} frame={Engine.GetProcessFrames()}");

    private async Task Until(Func<bool> done, string what, int most = FramesPerDeed)
    {
        for (var frame = 0; !done(); frame++)
        {
            if (frame == most) throw new InvalidOperationException($"{what} Status: {browser.PlayerController?.Player.Status} {Obstacles()}");
            await Frames(1);
        }
    }

    private void Press(Key key)
    {
        foreach (var pressed in new[] { true, false }) Screen.PushInput(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = pressed }, true);
    }

    private void Click(Vector2 point, bool attack = false)
    {
        Screen.PushInput(new InputEventMouseMotion { Position = point, GlobalPosition = point }, true);
        foreach (var pressed in new[] { true, false })
            Screen.PushInput(new InputEventMouseButton { Position = point, GlobalPosition = point, ButtonIndex = MouseButton.Left, Pressed = pressed, CtrlPressed = attack }, true);
    }

    // Every screen lies on a layer of its own right under the player, or on one over the screen that opened it.
    private T? Shown<T>() where T : Node
    {
        static IEnumerable<Node> On(Node owner) => owner.GetChildren().OfType<CanvasLayer>().SelectMany(layer => layer.GetChildren().Concat(On(layer)));
        return browser.PlayerController is { } player ? On(player).OfType<T>().FirstOrDefault(row => !row.IsQueuedForDeletion()) : null;
    }

    private async Task ClickButton(string name)
    {
        const int longest = 120;
        await Until(() => browser.FindChild(name, true, false) is Button { Disabled: false } ready && ready.IsVisibleInTree(), $"The button {name} never came up.", longest);
        var button = (Button)browser.FindChild(name, true, false);
        var middle = button.GetGlobalTransformWithCanvas() * (button.Size / 2);
        if (!Screen.GetVisibleRect().HasPoint(middle)) throw new InvalidOperationException($"The button {name} lies at {middle}, off a screen of {Screen.GetVisibleRect().Size}.");
        Click(middle);
        await Frames(4);
    }

    // ------------------------------------------------ starting, saving and loading

    internal async Task BeginCampaign()
    {
        await Frames(6);
        await ClickButton("ClassicCharacterSelection");
        await ClickButton("SaveCharacterChoice");
        await ClickButton("ClassicEnterWorld");
        await Until(() => browser.PlayerController is not null, "The campaign did not begin.");
        await Frames(10);
    }

    internal async Task SaveAndReload()
    {
        await Calm();
        var before = Player;
        string State(ClassicPlayerSession player) => JsonSerializer.Serialize(new
        {
            player.MapPath,
            player.Elevation,
            player.Tile,
            player.HitPoints,
            player.CompletedSteps,
            player.Experience,
            player.Choice.Character.Name,
            Items = player.Inventory.State,
            player.Doors.Globals,
        });
        var saved = State(before);
        Press(Key.Escape);
        await ClickButton("ClassicReturnToBrowser");
        await ClickButton("ClassicContinue");
        await Until(() => browser.PlayerController is not null, "The saved campaign did not go on.");
        if (ReferenceEquals(before, Player) || State(Player) != saved) throw new InvalidDataException("The campaign was not the same after loading.");
        await Frames(10);
    }

    // ------------------------------------------------ lists and pockets

    private async Task Choose(int index)
    {
        await Until(() => Shown<ClassicChoiceScreen>() is not null, "No list came up.");
        for (var step = 0; step < index; step++) Press(Key.Down);
        Press(Key.Enter);
        await Frames(4);
    }

    /// <summary>Puts on or takes in hand the first carried item that fits.</summary>
    internal async Task Equip(Func<ClassicInventoryEntry, bool> wanted, string slot)
    {
        await Calm();
        var index = Enumerable.Range(0, Player.Inventory.Carried.Count).FirstOrDefault(at => wanted(Player.Inventory.Carried[at]), -1);
        if (index < 0) throw new InvalidOperationException($"Nothing for {slot} among {string.Join(", ", Player.Inventory.Carried.Select(row => row.Definition.Name))}.");
        var item = Player.Inventory.Carried[index];
        Press(Key.I);
        await Until(() => Shown<ClassicInventoryScreen>() is not null, "The inventory did not open.");
        var screen = Shown<ClassicInventoryScreen>()!;
        var offset = Math.Max(0, index - 5);
        for (var step = 0; step < offset; step++)
        {
            var row = screen.GetGlobalTransformWithCanvas() * new Vector2(76, 60);
            Screen.PushInput(new InputEventMouseButton { Position = row, GlobalPosition = row, ButtonIndex = MouseButton.WheelDown, Pressed = true }, true);
        }
        Click(screen.GetGlobalTransformWithCanvas() * new Vector2(76, 60 + (index - offset) * 50));
        await ClickButton(slot);
        Press(Key.Escape);
        await Frames(4);
        var inventory = Player.Inventory;
        if (item.Id != inventory.RightHand && item.Id != inventory.LeftHand && item.Id != inventory.Armor) throw new InvalidOperationException($"{item.Definition.Name} was not equipped.");
        Say($"OPENNV_PLAYTHROUGH_EQUIP pid={item.Object.Pid} slot={slot}");
    }

    private async Task Loot(int host)
    {
        // Whoever is attacked while reaching for it fights first and then reaches again.
        const int tries = 5;
        for (var attempt = 0; attempt < tries && Shown<ClassicInventoryScreen>() is null; attempt++)
        {
            await Beside(host);
            if (Player.Dead) return;
            if (!await ClickThing(host)) throw Unclickable(host);
            await Until(() => Shown<ClassicInventoryScreen>() is not null || Player.Combat.Active == true, $"{host} on {Player.MapPath} did not open.");
        }
        if (Shown<ClassicInventoryScreen>() is null) throw new InvalidOperationException($"{host} on {Player.MapPath} could not be opened in peace.");
    }

    internal async Task TakeAll(int host)
    {
        await Loot(host);
        await ClickButton("TakeAllInventoryItems");
        Press(Key.Escape);
        await Frames(4);
        Say($"OPENNV_PLAYTHROUGH_TOOK host={host} left={Player.Inventory.Contents(host).Count} carried={string.Join(",", Player.Inventory.Carried.Select(row => $"{row.Object.Pid}x{row.Amount}"))}");
    }

    /// <summary>Puts everything the player carries into a container.</summary>
    internal async Task LeaveAll(int host)
    {
        await Loot(host);
        var screen = Shown<ClassicInventoryScreen>()!;
        while (Player.Inventory.Carried is [var first, ..])
        {
            var count = Player.Inventory.Carried.Count;
            Click(screen.GetGlobalTransformWithCanvas() * new Vector2(76, 60));
            await Frames(2);
            if (first.Amount > 1)
            {
                await ClickButton("QuantityAll");
                await ClickButton("QuantityConfirm");
            }
            if (Player.Inventory.Carried.Count == count) throw new InvalidOperationException($"{first.Definition.Name} could not be put down.");
        }
        Press(Key.Escape);
        await Frames(4);
    }

    /// <summary>Lights a charge beside a door, drops it, and waits at a distance until the way is open.</summary>
    internal async Task Blast(int door, int charge, int lit)
    {
        await Beside(door);
        var there = Player.Tile;
        Press(Key.U);
        await Choose(Player.Inventory.Carried.ToList().FindIndex(row => row.Object.Pid == charge));
        await Choose(0);
        await Drop(lit);
        await Go(Player.Walkable.Where(tile => ClassicHexGrid.Distance(tile, there) is >= 12 and <= 16 && Way(tile).Length is > 0 and < 30).Min());
        var way = Player.Level.Objects.TopLevelObjects.Single(row => row.Serial == door).Tile;
        // No fuse burns while somebody fights.
        while (!Player.Dead && !Player.Walkable.Contains(way))
        {
            await Until(() => Player.Walkable.Contains(way) || Player.Combat.Active == true || Player.Dead, "The blast did not open the way.");
            await Calm();
        }
        await Calm();
        Say($"OPENNV_PLAYTHROUGH_BLAST door={door} hp={Player.HitPoints}");
    }

    private async Task Drop(int pid)
    {
        var index = Player.Inventory.Carried.ToList().FindIndex(row => row.Object.Pid == pid);
        if (index is < 0 or > 5) throw new InvalidOperationException($"Item {pid} is not on the first page of the pockets.");
        Press(Key.I);
        await Until(() => Shown<ClassicInventoryScreen>() is not null, "The inventory did not open.");
        Click(Shown<ClassicInventoryScreen>()!.GetGlobalTransformWithCanvas() * new Vector2(76, 60 + index * 50));
        await ClickButton("DropInventoryItem");
        Press(Key.Escape);
        await Frames(4);
        if (Player.Inventory.Carried.Any(row => row.Object.Pid == pid)) throw new InvalidOperationException($"Item {pid} was not dropped.");
    }

    // ------------------------------------------------ walking

    /// <summary>Waits until nobody walks, fights or talks. Fights that break out are fought, and talk is answered.</summary>
    internal async Task Calm()
    {
        for (var frame = 0; frame < FramesPerDeed * 10; frame++)
        {
            if (browser.PlayerController is null || Shown<ClassicWorldTravelScreen>() is not null) return;
            if (Player.Dead) return;
            if (Player.Combat.Active == true) await Fight();
            else if (Player.Doors.Conversation is not null) await Answer();
            else if (!Player.Moving) return;
            await Frames(1);
        }
        throw new InvalidOperationException("The world never came to rest: " + Player.Status);
    }

    private HashSet<int> Exits => Player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == Player.Elevation && (row.Flags & 1) == 0 &&
        Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype)).Select(row => row.Tile).ToHashSet();

    /// <summary>The way on foot to a hex, through doors that may still be shut, and past the edges of the map until the end.</summary>
    private int[] Way(int goal)
    {
        var exits = Exits;
        int[] Through(bool people)
        {
            // People count where they stand now, and the dead can be stepped over.
            var open = new ClassicMapNavigation(Player.Level.Map, Player.Level.Objects, Player.Elevation,
                row => ClassicDoorWorld.IsDoor(row) || people && row.Prototype.ObjectType == 1 || Player.Combat.Dead(row.Serial) ? false : null,
                row => Player.ActorMotion.Tile(Player.MapPath, row)).Walkable;
            return ClassicHexGrid.Path(Player.Tile, goal, tile => open.Contains(tile) && (tile == goal || !exits.Contains(tile)));
        }
        // Somebody who fills a passage moves on sooner or later.
        return Through(people: false) is { Length: > 0 } way ? way : Through(people: true);
    }

    /// <summary>Walks to a hex by clicking the floor, opening the doors on the way. Ends early when the player leaves the map.</summary>
    internal async Task Go(int goal)
    {
        var (map, floor) = (Player.MapPath, Player.Elevation);
        var refused = 0;
        while (true)
        {
            await Calm();
            if (Player.Dead || Shown<ClassicWorldTravelScreen>() is not null || Player.MapPath != map || Player.Elevation != floor || Player.Tile == goal) return;
            var from = Player.Tile;
            var way = Way(goal);
            if (way.Length == 0) throw new InvalidOperationException($"No way on foot from {from} to {goal} on {map}: {Standstill(from, goal)}");
            var clear = way.TakeWhile(Player.Walkable.Contains).Take(LongestStride).ToArray();
            if (clear.Length == 0 && Player.Doors.Serials.FirstOrDefault(serial => Player.Doors.Definition(serial).Object.Tile == way[0], -1) is >= 0 and var door) await Open(door, way[0]);
            else if (clear.Length > 0) await ClickFloor(clear);
            await Calm();
            if (browser.PlayerController is not null && Player.Tile == from && Player.MapPath == map)
            {
                if (++refused == 12) throw new InvalidOperationException($"The walk from {from} to {goal} on {map} was refused: {Player.Status} {Obstacles()} {Standstill(from, way[0])}");
                await Frames(30);
            }
            else refused = 0;
        }
    }

    // Why nobody could walk there, even past other people: what stands on both ends, and whether they are open at all.
    private string Standstill(int from, int goal)
    {
        var open = new ClassicMapNavigation(Player.Level.Map, Player.Level.Objects, Player.Elevation, row => row.Prototype.ObjectType == 1 || ClassicDoorWorld.IsDoor(row) ? false : null,
            row => Player.ActorMotion.Tile(Player.MapPath, row)).Walkable;
        string On(int tile) => $"{tile} open={open.Contains(tile)} edge={Exits.Contains(tile)} neighbors={ClassicHexGrid.Neighbors(tile).Count(open.Contains)} things=" +
            string.Join(",", Player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == Player.Elevation && Player.ActorMotion.CurrentTile(row) == tile).Select(row => $"{row.Serial}/{row.Pid:x}"));
        return On(from) + "; " + On(goal);
    }

    // What can keep a click on the floor from being a walk, for the report of a walk that never began.
    private string Obstacles() =>
        $"over={Screen.GuiGetHoveredControl()?.GetPath()} choosing={browser.PlayerController?.StackPicker.Visible} scene={Player.Progress.InterfaceDisabled} fight={Player.Combat.Active} phase={Player.Combat.Phase} round={Player.Combat.Round} turn={Player.Combat.TurnHandle - 1} dead={Player.Dead}";

    private Fallout1NativeMapObject Thing(int serial) => Player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial);
    private int Standing(int serial) => Player.ActorMotion.CurrentTile(Thing(serial));
    private bool Near(int serial) => Player.ActorMotion.Apart(Player.Tile, Thing(serial)) <= 1;

    // Large creatures fill the hexes around them, and nobody can be walked to there.
    private bool Free(int tile) => !Player.Level.Objects.TopLevelObjects.Any(row => row.Prototype.ObjectType == 1 && row.Elevation == Player.Elevation && (row.Flags & 0x11) == 0 &&
        ClassicActorMotion.Breadth(row) > 0 && !Player.Combat.Dead(row.Serial) && Player.ActorMotion.Apart(tile, row) == 0);

    // The way to the nearest hex next to something. Null when there is none, and empty for whoever is there already.
    private int[]? WayBeside(int serial) => Near(serial) ? [] : Player.ActorMotion.Beside(Thing(serial)).Where(Free).Select(Way).Where(way => way.Length > 0).MinBy(way => way.Length);

    /// <summary>Walks up to something that stands on the map.</summary>
    internal async Task Beside(int serial)
    {
        await Calm();
        while (!Player.Dead && !Near(serial))
        {
            var way = WayBeside(serial) ?? throw new InvalidOperationException($"No way on foot from {Player.Tile} up to {serial} on {Player.MapPath}.");
            await Go(way[^1]);
            if (_met.Contains(serial)) return;
        }
    }

    /// <summary>Goes up to somebody and talks, and sees whatever comes of it through.</summary>
    internal async Task Meet(int serial)
    {
        _met.Remove(serial);
        await Beside(serial);
        // Some people speak up before anybody reaches them.
        if (!_met.Contains(serial) && !await ClickThing(serial)) throw Unclickable(serial);
        await Frames(10);
        await Calm();
    }

    private bool OnScreen(Vector2 point)
    {
        var hud = browser.PlayerController!.Hud;
        var screen = Screen.GetVisibleRect();
        return screen.Grow(-16).HasPoint(point) && point.Y < screen.End.Y - hud.Size.Y * hud.Scale.Y - 16;
    }

    // The farthest hex of the way whose floor can be seen from where the camera is.
    private async Task ClickFloor(int[] way)
    {
        if (!await TryFloor(way)) throw new InvalidOperationException($"No hex of the way from {Player.Tile} on {Player.MapPath} can be clicked.");
    }

    private async Task<bool> TryFloor(int[] way)
    {
        // The walk takes the shortest way to the hex that is clicked. That must not lead over the edge of the map.
        var exits = Exits;
        var safe = way.Where(tile => !ClassicHexGrid.Path(Player.Tile, tile, Player.Walkable).SkipLast(1).Any(exits.Contains)).Reverse().ToArray();
        foreach (var turn in Turns)
        {
            World.Camera.StopShot();
            World.Camera.Focus = World.Relief.Foot(Fo1HexMath.Center(way[0]));
            World.Camera.InspectOrbit(turn, 1.1f);
            await Frames(1);
            foreach (var (tile, spot) in safe.SelectMany(tile => Spots.Select(spot => (tile, spot))))
            {
                var point = World.Camera.UnprojectPosition(World.Relief.Foot(Fo1HexMath.Center(tile) + spot));
                if (!OnScreen(point) || World.Relief.Pick(World.Camera.ProjectRayOrigin(point), World.Camera.ProjectRayNormal(point)) != tile ||
                    ClassicWorldPicking.Actor(World, Player, point) is not null || ClassicWorldPicking.Item(World, Player, point) is not null) continue;
                Click(point);
                await Frames(2);
                return true;
            }
        }
        return false;
    }

    // Places all over the original picture of something, which may be small and stand beside the middle of its hex.
    private IEnumerable<Vector3> Painted(int serial)
    {
        var across = World.Camera.GlobalBasis.Orthonormalized();
        foreach (var picture in World.GetChildren().OfType<Sprite3D>().Where(row => row.IsVisibleInTree() && row.HasMeta("source_serial") && row.GetMeta("source_serial").AsInt32() == serial))
            foreach (var share in Shares.SelectMany(x => Shares.Select(y => new Vector2(x, y))))
            {
                var from = (picture.Offset + share * picture.Texture.GetSize()) * picture.PixelSize;
                yield return picture.GlobalPosition + across.X * from.X + across.Y * from.Y;
            }
    }

    // What the pointer found instead of the thing it was after, for the report of a click that could not be made.
    private readonly SortedSet<string> _inTheWay = new(StringComparer.Ordinal);
    private InvalidOperationException Unclickable(int serial) => new($"{serial} at {Standing(serial)} on {Player.MapPath} cannot be clicked from {Player.Tile}. " +
        $"Pictures: {Painted(serial).Count() / (Shares.Length * Shares.Length)}. The pointer found: {string.Join(", ", _inTheWay)}.");

    /// <summary>Clicks something that stands on the map, looking at it from another side when it is hidden.</summary>
    internal async Task<bool> ClickThing(int serial, bool attack = false)
    {
        var tile = Player.ActorMotion.CurrentTile(Player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial));
        var foot = World.Relief.Foot(Fo1HexMath.Center(tile));
        _inTheWay.Clear();
        foreach (var turn in Turns)
        {
            World.Camera.StopShot();
            World.Camera.Focus = foot + Vector3.Up * .7f;
            World.Camera.InspectOrbit(turn, .78f);
            await Frames(1);
            foreach (var spot in Heights.Select(height => foot + Vector3.Up * height).Concat(Painted(serial)))
            {
                var point = World.Camera.UnprojectPosition(spot);
                var picked = ClassicWorldPicking.Actor(World, Player, point) ?? (attack ? null : ClassicWorldPicking.Item(World, Player, point));
                // Something that lies about loose goes by the name of its stack.
                var found = picked?.Serial ?? Player.Inventory.GroundItems.FirstOrDefault(row => row.Id == picked?.ItemId)?.Object.Serial;
                if (!OnScreen(point) || found != serial)
                {
                    _inTheWay.Add(!OnScreen(point) ? "off the screen" : picked is null ? "nothing" : $"{picked.Serial}{picked.ItemId}");
                    continue;
                }
                Click(point, attack);
                await Frames(2);
                return true;
            }
        }
        return false;
    }

    private async Task Open(int door, int tile)
    {
        for (var attempt = 0; attempt < 30 && !Player.Walkable.Contains(tile); attempt++)
        {
            if (attempt > 0) await UseSkill(ClassicPlayerSession.Lockpick, door);
            if (!await ClickThing(door)) throw Unclickable(door);
            await Calm();
            await Frames(60);
        }
        Say($"OPENNV_PLAYTHROUGH_DOOR map={Player.MapPath} serial={door} open={Player.Walkable.Contains(tile)}");
    }

    /// <summary>Picks a skill from its list and clicks what it is for.</summary>
    internal async Task UseSkill(int skill, int serial)
    {
        Press(Key.K);
        await Choose(Array.IndexOf(ClassicPlayerController.UsableSkills, skill));
        if (!await ClickThing(serial)) throw Unclickable(serial);
        await Calm();
    }

    // ------------------------------------------------ from place to place

    /// <summary>Walks onto the nearest edge of this map that leads where it should.</summary>
    internal async Task Leave(Func<Fallout1NativeMapObject, bool> leads)
    {
        var (map, floor) = (Player.MapPath, Player.Elevation);
        while (Shown<ClassicWorldTravelScreen>() is null && Player.MapPath == map && Player.Elevation == floor)
        {
            await Calm();
            if (Player.Dead) throw new InvalidOperationException($"The player died on {map} at {Player.Tile}.");
            var edge = Player.Level.Objects.TopLevelObjects.Where(row => (row.Flags & 1) == 0 && Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype) && row.Elevation == floor && leads(row))
                .Select(row => (row.Tile, Way(row.Tile).Length)).Where(row => row.Length > 0).OrderBy(row => row.Length).ToArray();
            if (edge.Length == 0) throw new InvalidOperationException($"No way out of {map} from {Player.Tile}.");
            await Go(edge[0].Tile);
            await Frames(90);
        }
        Say($"OPENNV_PLAYTHROUGH_LEFT map={map}/{floor} now={Player.MapPath}/{Player.Elevation} tile={Player.Tile} steps={Player.CompletedSteps} hp={Player.HitPoints} kills={Kills}");
    }

    /// <summary>
    /// Goes out into the world and over its map until the player stands in the town, through whatever is met on the road.
    /// A town nobody has heard of yet is looked for on the way to one that is known.
    /// </summary>
    internal async Task Travel(string town, string maps, string? towards = null)
    {
        for (var leg = 0; !Player.MapPath.StartsWith(maps, StringComparison.OrdinalIgnoreCase); leg++)
        {
            if (leg == 12) throw new InvalidOperationException($"{town} was never reached; the player is on {Player.MapPath}.");
            var from = Player.MapPath;
            await Leave(row => row.InstanceValues is [ClassicMapCatalog.WorldExitIndex or ClassicMapCatalog.TownExitIndex, ..]);
            await Until(() => Shown<ClassicWorldTravelScreen>() is not null, "The world map did not open.");
            var stop = Offered(town);
            if (stop < 0 && towards is not null) stop = Offered(towards);
            if (stop < 0) throw new InvalidOperationException(town + " is not offered on the world map.");
            for (var step = 0; step < stop; step++) Press(Key.Down);
            Press(Key.Enter);
            for (var frame = 0; Player.MapPath == from; frame++)
            {
                if (frame == FramesPerDeed * 4) throw new InvalidOperationException($"The journey to {town} did not end: {Shown<ClassicWorldTravelScreen>()?.State ?? "the map is closed"} drive={Shown<ClassicWorldDrive>() is not null} at={Player.WorldPosition} hp={Player.HitPoints} travel={Player.PendingTravel}");
                if (Shown<ClassicChoiceScreen>() is not null) await Choose(0);
                await Frames(1);
            }
            await Until(() => browser.PlayerController is not null && Shown<ClassicWorldTravelScreen>() is null, "The place at the end of the road did not open.");
            await Frames(30);
            Say($"OPENNV_PLAYTHROUGH_ROAD from={from} to={Player.MapPath} world={Player.WorldPosition} hp={Player.HitPoints}");
            await Calm();
        }
    }

    private int Offered(string town) => Array.FindIndex(Player.WorldDestinations(), row => row.Area.Contains(town, StringComparison.OrdinalIgnoreCase));
}
