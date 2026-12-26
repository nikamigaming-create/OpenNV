using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

/// <summary>
/// What a tool needs to play a quest in the running game: it goes to somebody, talks, takes, reads, kills and opens as a player does,
/// and looks at what came of it. The way there is a script's own move. Nothing here sets a stage or answers for the game.
/// </summary>
public partial class RuntimeCoordinator
{
    internal Diagnostics.Parity.RuntimeLiveHarness? LiveHarness { get; private set; }
    internal FalloutFormKey PlayKey(uint form) => _nativePluginStack!.RuntimeFormKey(form);
    internal FalloutQuestState PlayQuests => _nativeQuestState!;
    internal bool PlayExists(uint form)
    {
        try { return _nativePluginStack!.TryGetEffective(PlayKey(form), out _); } catch (Exception) { return false; }
    }

    /// <summary>Why somebody or something cannot be met now, or nothing.</summary>
    internal string? PlayAbsent(FalloutFormKey reference)
    {
        var world = _nativeReferences!;
        try
        {
            return !world.IsEnabled(reference) ? "switched off" : world.Get(reference) is { Deleted: true } or { DeletePending: true } ? "gone" : null;
        }
        catch (Exception error) { return error.Message; }
    }
    internal bool PlayDead(FalloutFormKey reference) => _nativeReferences!.IsDead(reference);
    internal string PlayKind(FalloutFormKey reference) => _nativePluginStack!.GetEffective(_nativeReferences!.Get(reference).Base).Signature;
    internal Node3D? PlayNode(FalloutFormKey reference) => _nativeReferencePresentation?.Nodes.GetValueOrDefault(reference) is { } node && IsInstanceValid(node) && node.IsInsideTree() ? node : null;
    internal bool PlayNear(FalloutFormKey reference) => PlayNode(reference) is { } node && node.GlobalPosition.DistanceTo(_nativePlayer!.GlobalPosition) < 25;
    internal float PlayAway(FalloutFormKey reference)
    {
        if (PlayNode(reference) is { } node) return node.GlobalPosition.DistanceTo(_nativePlayer!.GlobalPosition);
        // A marker is nowhere to be seen, but it has its spot.
        if (PlayKind(reference) != "STAT" || !PlaySamePlace(reference)) return float.MaxValue;
        var spot = _nativeReferences!.Placement(reference).Position;
        return (new Vector3(spot[0], spot[2], -spot[1]) * PlayMetres).DistanceTo(_nativePlayer!.GlobalPosition);
    }
    internal void PlayGo(FalloutFormKey reference) => _nativeReferences!.PlayerMoves.Enqueue(new FalloutPlayerMove(_nativePluginStack!.RuntimeFormKey(0x14), reference, 0, 0, 0));

    /// <summary>Stands a step in front of somebody or something, facing it.</summary>
    internal void PlayFace(FalloutFormKey reference, float metres)
    {
        if (PlayNode(reference) is not { } node) return;
        // Whoever already stands there only turns.
        if (metres is > 0 and < 2 && PlayAway(reference) is > .5f and < 2.6f)
        {
            _nativePlayer!.LookToward(node.GlobalPosition + Vector3.Up * 1.2f);
            return;
        }
        var side = node.GlobalBasis.Orthonormalized() * Vector3.Forward;
        side.Y = 0;
        if (side.LengthSquared() < .01f) side = Vector3.Forward;
        _nativePlayer!.GlobalPosition = node.GlobalPosition + side.Normalized() * metres + Vector3.Up * (_configuration.Player.SpawnCenterHeightMeters + .05f);
        _nativePlayer.LookToward(node.GlobalPosition + Vector3.Up * 1.2f);
    }

    /// <summary>The ground around the player's feet as rays find it: how much higher or lower, how steep, and whose it is. For whoever wants to know why nobody gets on.</summary>
    internal string PlayGround(int reach, float step)
    {
        var from = _nativePlayer!.GlobalPosition;
        var space = _nativePlayer.GetWorld3D().DirectSpaceState;
        var rows = new List<string>();
        var owners = new Dictionary<string, char>();
        for (var z = -reach; z <= reach; z++)
        {
            var row = "";
            for (var x = -reach; x <= reach; x++)
            {
                var over = from + new Vector3(x * step, 1.2f, z * step);
                using var ray = NativeRays.Between(over, over + Vector3.Down * 4, _nativePlayer.CollisionMask);
                ray.Exclude = [_nativePlayer.GetRid()];
                var met = space.IntersectRay(ray);
                if (met.Count == 0)
                {
                    row += "        -";
                    continue;
                }
                var owner = _nativeReferenceEvents?.CollisionReference(met["collider"].AsGodotObject().GetInstanceId())?.ToString() ?? "land";
                if (!owners.TryGetValue(owner, out var letter)) owners.Add(owner, letter = (char)('a' + owners.Count % 26));
                row += $" {met["position"].AsVector3().Y - from.Y,5:f2}{Mathf.RadToDeg(met["normal"].AsVector3().AngleTo(Vector3.Up)),2:f0}{letter}";
            }
            rows.Add(row);
        }
        return $"at {from:f2} every {step:f2} m, x to the right, z down; {string.Join(' ', owners.Select(owner => $"{owner.Value}={owner.Key}"))}\n{string.Join('\n', rows)}";
    }
    /// <summary>What the search for the player's way is doing: its step, its reach and what the tries before it came to.</summary>
    internal string PlaySearch => _botRouteRequest is not { } now ? "no search" : string.Create(System.Globalization.CultureInfo.InvariantCulture,
        $"spacing={now.Spacing:f2} prefix={now.PrefixLength:f0} extended={now.ExtendedPrefix} wide={now.WideGridAttempt} retained={now.RetainedPrefix} partial={now.PartialRoute} to={now.LocalTarget:f2} radius={now.ArrivalRadius:f1} source={now.SourceMilliseconds:f0}ms work={NativeCapsuleNavigation.Work(now.Search) ?? now.Work} coarse={now.CoarseError} waiting={NativeCapsuleNavigation.RegisteredSearches}");
    /// <summary>The ground along the way that the walking map lays out, as rays find it: height, steepness and whose it is, every quarter of a metre.</summary>
    internal string PlayTrail
    {
        get
        {
            if (_botRouteRequest is not { WorldPath.Length: > 0 } now) return "no way";
            var space = _nativePlayer!.GetWorld3D().DirectSpaceState;
            var at = _nativePlayer.GlobalPosition;
            var said = new System.Text.StringBuilder();
            var length = 0f;
            foreach (var corner in now.WorldPath)
            {
                var from = at;
                var parts = Math.Max(1, (int)MathF.Ceiling(from.DistanceTo(corner) / .25f));
                for (var part = 1; part <= parts; part++)
                {
                    at = from.Lerp(corner, (float)part / parts);
                    using var ray = NativeRays.Between(at + Vector3.Up * 1.2f, at + Vector3.Down * 1.5f, _nativePlayer.CollisionMask);
                    ray.Exclude = [_nativePlayer.GetRid()];
                    var met = space.IntersectRay(ray);
                    said.Append(met.Count == 0 ? $"\n {at:f2} nothing" : $"\n {at:f2} ground {met["position"].AsVector3().Y:f2} {Mathf.RadToDeg(met["normal"].AsVector3().AngleTo(Vector3.Up)):f0} deg {_nativeReferenceEvents?.CollisionReference(met["collider"].AsGodotObject().GetInstanceId())?.ToString() ?? "land"}");
                }
                said.Append(" CORNER");
                if ((length += from.DistanceTo(corner)) > 10) break;
            }
            return said.ToString();
        }
    }
    internal float PlayMetres => _configuration.World.GameUnitsToMeters;
    internal bool PlayWithin(FalloutFormKey place) => _nativeActiveCell is { } cell && (cell.Cell.FormKey == place || cell.Cell.Worldspace == place);
    internal Vector3[] PlayWay => _botRouteRequest?.WorldPath ?? [];
    /// <summary>The way over the walking map to somebody or something of this place, corner by corner, with the thing itself at its end. Nothing where the map knows none.</summary>
    internal Vector3[] PlayPath(FalloutFormKey reference)
    {
        Vector3 goal;
        if (PlayNode(reference) is { } node) goal = node.GlobalPosition;
        else
        {
            var spot = _nativeReferences!.Placement(reference).Position;
            goal = new Vector3(spot[0], spot[2], -spot[1]) * PlayMetres;
        }
        try
        {
            var from = _nativePlayer!.GlobalPosition + Vector3.Down * _configuration.Player.SpawnCenterHeightMeters;
            Vector3[] way = [.. FindNativeNavigationRoute(new(from.X, from.Y, from.Z), new(goal.X, goal.Y, goal.Z), false).Select(corner => new Vector3(corner.X, corner.Y, corner.Z))];
            return way.Length != 0 && new Vector2(way[^1].X - goal.X, way[^1].Z - goal.Z).Length() is > .4f and < 6 ? [.. way, goal] : way;
        }
        catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or KeyNotFoundException)
        {
            return [];
        }
    }
    internal bool PlayMayMove => _nativePlayer!.SourceControls.Movement;
    internal bool PlayRuns => _nativePlayer!.Running;
    internal string PlayAheadAction => _configuration.Player.DesktopInput.MoveForward.Action;
    internal string[] PlaySideActions => [_configuration.Player.DesktopInput.MoveLeft.Action, _configuration.Player.DesktopInput.MoveRight.Action];
    internal string PlayJumpAction => _configuration.Player.DesktopInput.Jump.Action;
    internal void PlayDuck(bool low)
    {
        if (_nativePlayer!.Activity.Sneaking != low) Input.ParseInputEvent(NativeHold.Keep(new InputEventAction { Action = InputSystem.RuntimeNativeInputControls.Action(8), Pressed = true }));
    }
    internal void PlayLook(Vector3 point) => _nativePlayer!.LookToward(point);
    internal Vector3 PlayStands => _nativePlayer!.GlobalPosition;
    internal string PlayWhere => $"{_nativePlayer!.GlobalPosition:f1} health={_nativeOpeningStageDriver?.Vitals.HitPoints}";
    /// <summary>What somebody is about, for whoever watches from outside.</summary>
    internal string PlayAbout(FalloutFormKey who) => PlayNode(who) is not { } node ? "not shown" :
        $"{node.GlobalPosition:f1} away={PlayAway(who):f1} package={_nativeReferences!.CurrentPackage(who)}{(PlayDead(who) ? " dead" : "")}{(_nativeReferences.Get(who).Engagement is not null ? " fighting" : "")}" +
        (World.Actors.RuntimeNativeActorCombat.Find(node) is { } gait ? " " + gait.Gait : "");
    internal float PlayHour => _nativeGameTime!.ClockHour;
    /// <summary>Waits an hour as the menu for it would, unless something nearby forbids it.</summary>
    internal bool PlayWaitHour() => NativeRestRefusal(null, false) is null && PassNativeHour(false);
    internal FalloutFormKey PlayPlace => _nativeReferences!.TravelRegion(_nativeActiveCell!.Cell.FormKey);
    /// <summary>The ten-metre corner of the place where the player stands, so that a way learned from here is known again.</summary>
    internal string PlayCorner => $"{Mathf.FloorToInt(_nativePlayer!.GlobalPosition.X / 10)},{Mathf.FloorToInt(_nativePlayer.GlobalPosition.Z / 10)}";
    internal bool PlaySamePlace(FalloutFormKey reference)
    {
        var world = _nativeReferences!;
        return world.TravelRegion(world.Placement(reference).Cell) == world.TravelRegion(_nativeActiveCell!.Cell.FormKey);
    }
    /// <summary>The doors from here to somebody or something: none in the same place, nothing where no way is known.</summary>
    internal IReadOnlyList<FalloutFormKey>? PlayDoors(FalloutFormKey reference)
    {
        var world = _nativeReferences!;
        var here = _nativeActiveCell!.Cell.FormKey;
        var there = world.Placement(reference).Cell;
        var known = new Dictionary<FalloutFormKey, bool>();
        // A door on a roof or behind a fence is no way out of here for whoever stands below, as long as another one is.
        bool Near(FalloutFormKey door)
        {
            if (known.TryGetValue(door, out var open)) return open;
            return known[door] = PlayNode(door) is not { } node || node.GlobalPosition.DistanceTo(_nativePlayer!.GlobalPosition) > 160 || PlayWalkable(_nativePlayer.GlobalPosition, node.GlobalPosition);
        }
        foreach (var open in new Func<FalloutFormKey, bool>?[] { Near, null })
            try { return world.PlayerDoors(here, there, open); }
            catch (Exception error) when (error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException) { }
        return null;
    }

    /// <summary>Whether the walking map leads from one spot of this place to another.</summary>
    private bool PlayWalkable(Vector3 from, Vector3 to)
    {
        try
        {
            var end = FindNativeNavigationRoute(new(from.X, from.Y - _configuration.Player.SpawnCenterHeightMeters, from.Z), new(to.X, to.Y, to.Z), false)[^1];
            return new Vector2(end.X - to.X, end.Z - to.Z).Length() < 4 && Math.Abs(end.Y - to.Y) < 3;
        }
        catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or KeyNotFoundException)
        {
            return false;
        }
    }

    /// <summary>For somebody or something of this place that no walk leads to, a roof or a yard: the door inside a building that opens onto the same ground.</summary>
    internal FalloutFormKey? PlayRoundabout(FalloutFormKey reference)
    {
        if (PlayNode(reference) is not { } node || _nativeReferencePresentation is not { } shown) return null;
        var goal = node.GlobalPosition;
        foreach (var (door, body) in shown.Nodes.Where(row => row.Value is { } one && IsInstanceValid(one) && one.IsInsideTree() && one.GlobalPosition.DistanceTo(goal) < 160 && PlayKind(row.Key) == "DOOR")
            .OrderBy(row => row.Value!.GlobalPosition.DistanceTo(goal)).ToArray())
        {
            if (FalloutCellSceneReader.ReadTeleport(_nativePluginStack!.GetEffective(door)) is not { Door: var within } || _nativeReferences!.TravelRegion(_nativeReferences.Placement(within).Cell) == PlayPlace) continue;
            if (PlayWalkable(body!.GlobalPosition + Vector3.Up * _configuration.Player.SpawnCenterHeightMeters, goal) && !PlayWalkable(_nativePlayer!.GlobalPosition, body.GlobalPosition)) return within;
        }
        return null;
    }
    /// <summary>The locked doors round somebody, as those of a cell they sit in.</summary>
    internal FalloutFormKey[] PlayBars(FalloutFormKey who, float metres) => PlayNode(who) is not { } middle ? [] :
        [.. _nativeReferencePresentation!.Nodes.Where(row => row.Value is { } node && IsInstanceValid(node) && node.IsInsideTree() && node.GlobalPosition.DistanceTo(middle.GlobalPosition) < metres)
            .Select(row => row.Key).Where(key => PlayKind(key) == "DOOR" && _nativeReferences!.GetLocked(key) != 0)];
    /// <summary>A shut door of this place that stands in the way ahead, within reach.</summary>
    internal FalloutFormKey? PlayShutDoor(IReadOnlySet<FalloutFormKey> tried, IEnumerable<Vector3>? ahead = null)
    {
        var at = _nativePlayer!.GlobalPosition;
        Vector3[] way = [at, .. (ahead ?? PlayWay).TakeWhile(corner => corner.DistanceTo(at) < 12)];
        float Off(Vector3 door)
        {
            var least = way.Length == 1 ? new Vector2(door.X - at.X, door.Z - at.Z).Length() : float.PositiveInfinity;
            for (var index = 1; index < way.Length; index++)
            {
                var near = Geometry3D.GetClosestPointToSegment(door, way[index - 1], way[index]);
                least = Math.Min(least, new Vector2(door.X - near.X, door.Z - near.Z).Length());
            }
            return least;
        }
        return _nativeReferencePresentation!.Nodes.Where(row => row.Value is { } node && IsInstanceValid(node) && node.IsInsideTree() && !tried.Contains(row.Key) &&
                PlayAway(row.Key) < 2.5f && PlayKind(row.Key) == "DOOR" && Off(node.GlobalPosition) < 1.6f)
            .OrderBy(row => row.Value!.GlobalPosition.DistanceTo(at)).Select(row => (FalloutFormKey?)row.Key)
            .FirstOrDefault(key => _nativeReferenceEvents!.PlayerRouteDoor(key!.Value) is { Open: false, Moving: false } door && (door.Error is null || _nativeReferences!.GetLocked(key.Value) != 0));
    }
    internal bool PlayDoorSettled(FalloutFormKey door) => _nativeReferenceEvents!.PlayerRouteDoor(door) is { Pending: false, Moving: false };
    internal void PlayUnfelled() => _nativeOpeningStageDriver!.KeepStanding();
    internal bool PlayTouch(FalloutFormKey reference) => PlayNode(reference) is { } node && _nativeReferenceEvents!.TryActivate(node);
    internal bool PlayKill(FalloutFormKey reference) => _nativeReferences!.KillActor(reference, NativePlayerReference, 1, _nativeGlobals);
    internal string PlaySay(FalloutFormKey who, string line)
    {
        try
        {
            _nativeReferenceEvents!.Say(who, line);
            return "ok";
        }
        catch (Exception error) { return error.Message; }
    }
    internal bool PlayModal => GetTree().Paused || _nativePlayer is { ModalInput: true };
    /// <summary>The guns of the pack: the one in hand first, then the newest.</summary>
    internal string[] PlayGuns
    {
        get
        {
            var held = _nativePlayer!.WeaponConditionHud?.Weapon;
            return [.. _nativeInventory.Items.Where(row => row.RecordType == "WEAP" && FalloutWeaponPresentation.Read(_nativePluginStack!, row.FormKey).WeaponAnimationType is >= 3 and <= 9).Reverse().OrderBy(row => row.FormKey == held ? 0 : 1).Select(row => row.EditorId)];
        }
    }
    /// <summary>The rounds in the gun in hand and in the bag for it, and whether it is drawn.</summary>
    internal (int Loaded, int Reserve, bool Drawn) PlayRounds => _nativePlayer!.CarriedAmmunition is { } rounds ? (rounds.Loaded, rounds.Reserve, _nativePlayer.WeaponDrawn) : (0, 0, false);
    /// <summary>Nothing stands between the player's eye and the middle of this thing.</summary>
    internal bool PlaySees(FalloutFormKey reference)
    {
        if (PlayMiddle(reference) is not { } middle || GetViewport().GetCamera3D() is not { } eye) return false;
        var ray = NativeRays.Between(eye.GlobalPosition, middle);
        ray.Exclude = [_nativePlayer!.GetRid()];
        var met = _nativePlayer.GetWorld3D().DirectSpaceState.IntersectRay(NativeHold.Keep(ray));
        return met.Count == 0 || met["position"].AsVector3().DistanceTo(middle) < .35f;
    }
    internal void PlayAim(FalloutFormKey reference)
    {
        if (PlayMiddle(reference) is { } middle) _nativePlayer!.LookToward(middle);
    }
    private Vector3? PlayMiddle(FalloutFormKey reference)
        => PlayNode(reference) is not { } node ? null : node.FindChildren("*", "VisualInstance3D", true, false).OfType<VisualInstance3D>().Where(part => part.IsVisibleInTree()).Select(part => (Vector3?)(part.GlobalTransform * part.GetAabb()).GetCenter()).FirstOrDefault() ?? node.GlobalPosition;
    internal FalloutFormKey PlayBase(FalloutFormKey reference) => _nativeReferences!.Get(reference).Base;
    internal bool PlayQuestless(uint form) => _nativePluginStack!.GetEffective(PlayKey(form)).Signature != "QUST";
    internal bool PlayTopic(uint topic) => _nativeOpeningStageDriver!.BroughtUp(PlayKey(topic));
    internal double PlayGlobal(uint form) => _nativeGlobals!.Get(PlayKey(form));
    internal double PlayVariable(uint owner, uint index) => _nativeReferences!.ReadVariable(_nativeQuestState!, PlayKey(owner), index);
    internal double PlayHas(FalloutFormKey item) => _nativeInventory.Items.Where(row => row.FormKey == item).Sum(row => (double)row.Count);
    internal double PlayLaid(FalloutFormKey chest, FalloutFormKey item) => _nativeReferences!.Inventory(chest, _nativeOpeningStageDriver!.PlayerLevel, _nativeGlobals).Contents.Items.Where(row => row.FormKey == item).Sum(row => (double)row.Count);
    internal bool PlayBusy(FalloutFormKey who) => _nativeOpeningStageDriver!.Busy(who);
    internal RuntimeNativeConversation? PlayTalk => _nativeOpeningStageDriver?.PlayTalk;
    internal string? PlayFault => _nativeOpeningStageDriver?.BlockingExecutionFault ?? _nativeQuestScripts?.StartupError;
    internal bool PlayReading => _nativeTerminalMenu is { } menu && IsInstanceValid(menu) && menu.IsInsideTree();
    internal string PlayHello(FalloutFormKey who)
    {
        try { return _nativeOpeningStageDriver!.Hello(who); } catch (Exception error) { return error.Message; }
    }
}
