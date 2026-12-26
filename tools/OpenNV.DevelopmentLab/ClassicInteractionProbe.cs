using System.Buffers.Binary;
using System.Text.Json;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

internal static class ClassicInteractionProbe
{
    internal static int Run(string install, string campaign, string[] maps)
    {
        using IFalloutClassicOwnedSource source = campaign == "fallout-1"
            ? Fallout1OwnedContentSource.LoadInstall(install) : Fo2NativeOwnedSource.LoadInstall(install);
        using var catalog = new ClassicMapCatalog(source, campaign);
        var first = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out _))[0];
        var choice = new ClassicCharacterDraft(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId,
            first.Id, first.GcdSha256, first.BiographySha256, first.PortraitSha256, first.Character, null);
        var temporary = Path.Combine(Path.GetTempPath(), "opennv-door-" + Guid.NewGuid().ToString("N") + ".json");
        var tested = 0;
        var timerCandidates = 0;
        var timed = 0;
        var all = maps is ["--all"];
        if (!all) ClassicMessageProbe.Run();
        if (all) maps = catalog.Maps.ToArray();
        var admitted = 0;
        var scriptFailures = 0;
        var empty = 0;
        var errors = new List<string>();
        var descriptions = 0;
        try
        {
            if (maps is ["--controls"]) return CheckControls(catalog, choice, temporary);
            if (maps is ["--talk", .. var selected]) return ClassicConversationProbe.Run(catalog, choice, temporary, selected);
            if (campaign == "fallout-1" && !all)
            {
                var sourcePlayer = new ClassicPlayerSession(catalog, catalog.StartingMap, choice);
                sourcePlayer.Save(temporary);
                var current = JsonSerializer.Deserialize<ClassicPlayerSave>(File.ReadAllBytes(temporary))!;
                var oldHash = ClassicPremadeReader.Hash(catalog.ReadForNativeSaveRecovery(current.MapPath));
                var prior = current with { Schema = "opennv-classic-player/v3", MapSha256 = oldHash, Doors = null };
                File.WriteAllBytes(temporary, JsonSerializer.SerializeToUtf8Bytes(prior));
                var recovered = ClassicPlayerSession.Restore(catalog, temporary);
                if (recovered.Tile != current.Tile || recovered.HitPoints != current.HitPoints || recovered.CompletedSteps != current.CompletedSteps)
                    throw new InvalidOperationException("Verified archive correction lost player state.");
                File.WriteAllBytes(temporary, JsonSerializer.SerializeToUtf8Bytes(prior with { MapSha256 = new string('0', 64) }));
                try
                {
                    _ = ClassicPlayerSession.Restore(catalog, temporary);
                    throw new InvalidOperationException("Unknown historical source hash was accepted.");
                }
                catch (InvalidDataException) { }
                Console.WriteLine("PASS verified old-decoder save recovery retains player state and rejects arbitrary source hashes.");
            }
            foreach (var path in maps.Length == 0 ? [campaign == "fallout-1" ? "maps/v13ent.map" : "maps/arcaves.map"] : maps)
            {
                var level = catalog.Load(path);
                if (!all) ClassicEventPassProbe.Run(catalog, choice, level);
                foreach (var elevation in level.Map.Elevations.Keys)
                {
                    var navigation = new ClassicMapNavigation(level.Map, level.Objects, elevation);
                    if (navigation.Walkable.Count == 0)
                    {
                        if (level.Objects.TopLevelObjects.Any(row => row.Elevation == elevation && ClassicDoorWorld.IsDoor(row)))
                            errors.Add(path + ":" + elevation + " has doors but no walkable source floor.");
                        empty++;
                        continue;
                    }
                    var fixtureTile = navigation.Walkable.Order().First();
                    ClassicPlayerSession inspection;
                    try { inspection = new ClassicPlayerSession(catalog, path, choice, elevation, fixtureTile); }
                    catch (Exception error) when (all)
                    {
                        errors.Add(path + ":" + elevation + " " + error.Message);
                        continue;
                    }
                    admitted += inspection.Doors.Serials.Count;
                    scriptFailures += inspection.Doors.Failures.Count;
                    if (all)
                    {
                        foreach (var failure in inspection.Doors.Failures) Console.WriteLine("UNBOUND " + failure);
                        continue;
                    }
                    foreach (var serial in inspection.Doors.Serials)
                    {
                        var definition = inspection.Doors.Definition(serial);
                        Console.WriteLine(JsonSerializer.Serialize(new
                        {
                            path,
                            elevation,
                            serial,
                            definition.Script,
                            definition.Frames,
                            definition.ActionFrame,
                            definition.Fps,
                            definition.CanUse,
                            pose = inspection.Doors.Pose(serial)
                        }));
                        var adjacent = ClassicHexGrid.Neighbors(definition.Object.Tile).FirstOrDefault(navigation.Walkable.Contains, -1);
                        if (adjacent < 0) continue;
                        var player = new ClassicPlayerSession(catalog, path, choice, elevation, adjacent);
                        _ = player.Doors.TakeMessages();
                        try
                        {
                            player.Doors.Examine(serial);
                            var messages = player.Doors.TakeMessages();
                            if (messages.Length == 0) throw new InvalidOperationException("Door examination produced no source text.");
                            descriptions++;
                            Console.WriteLine(JsonSerializer.Serialize(new { examine = serial, messages }));
                        }
                        catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or FileNotFoundException)
                        { Console.WriteLine($"UNBOUND EXAMINE {definition.Script}:{serial}: {error.Message}"); }
                        if (definition.Program is not null)
                        {
                            _ = player.Doors.TakeMessages();
                            var snapshot = JsonSerializer.Serialize(player.Doors.Save());
                            var used = false;
                            var timerCandidate = campaign == "fallout-1" && definition.Script == "scripts/metldoor.int" &&
                                definition.CanUse && player.Doors.Pose(serial) is { Open: false, Locked: false };
                            if (timerCandidate) timerCandidates++;
                            try
                            {
                                player.Doors.Use(serial);
                                used = true;
                                Console.WriteLine(JsonSerializer.Serialize(new { scriptUse = definition.Script, serial, messages = player.Doors.TakeMessages(), pose = player.Doors.Pose(serial) }));
                            }
                            catch (Exception error) when (error is InvalidOperationException or InvalidDataException or NotSupportedException or FileNotFoundException)
                            {
                                if (error is NotSupportedException or InvalidDataException || error.Message.StartsWith("Classic INT", StringComparison.Ordinal))
                                    if (snapshot != JsonSerializer.Serialize(player.Doors.Save()) || player.Doors.TakeMessages().Length != 0)
                                        throw new InvalidOperationException("Rejected door script published partial state or messages.");
                                Console.WriteLine($"UNBOUND USE {definition.Script}:{serial}: {error.Message}");
                            }
                            if (used) CheckLazyLocals(player, serial, temporary, catalog);
                            if (used && timerCandidate && player.Doors.Pose(serial).Open)
                            {
                                CheckMetalDoorTimer(player, serial, temporary, catalog);
                                timed++;
                            }
                            continue;
                        }
                        if (!definition.CanUse) continue;
                        var before = player.Doors.Pose(serial);
                        player.Doors.Use(serial);
                        player.Doors.Advance(0.5 / definition.Fps);
                        var partial = player.Doors.Pose(serial);
                        player.Save(temporary);
                        var cold = ClassicPlayerSession.Restore(catalog, temporary);
                        if (cold.Doors.Pose(serial) != partial) throw new InvalidOperationException("Mid-animation door state did not survive reload.");
                        cold.Doors.Advance(definition.Frames / (double)definition.Fps);
                        var terminal = cold.Doors.Pose(serial);
                        if (terminal.Open == before.Open || terminal.Direction != 0 || terminal.Frame != (terminal.Open ? definition.Frames - 1 : 0))
                            throw new InvalidOperationException("Door did not reach its source terminal frame.");
                        if (terminal.Open && navigation.FloorBacked.Contains(definition.Object.Tile) &&
                            !level.Objects.TopLevelObjects.Any(row => row.Serial != serial && row.Elevation == elevation &&
                                row.Tile == definition.Object.Tile && row.Prototype.ObjectType is 1 or 2 or 3 && (row.Flags & 0x11) == 0) &&
                            !cold.Walkable.Contains(definition.Object.Tile)) throw new InvalidOperationException("Open door still blocks its source hex.");
                        cold.Doors.Use(serial);
                        cold.Doors.Advance(definition.Frames / (double)definition.Fps);
                        cold.Save(temporary);
                        var closed = ClassicPlayerSession.Restore(catalog, temporary);
                        if (closed.Doors.Pose(serial).Open != before.Open) throw new InvalidOperationException("Close/open reversal did not persist.");
                        var saved = JsonSerializer.Deserialize<ClassicPlayerSave>(File.ReadAllBytes(temporary))!;
                        var changed = saved.Doors!.Doors.Select(row => row.Serial == serial && row.Map == path ? row with { Identity = new string('0', 64) } : row).ToArray();
                        File.WriteAllBytes(temporary, JsonSerializer.SerializeToUtf8Bytes(saved with { Doors = saved.Doors with { Doors = changed } }));
                        try
                        {
                            _ = ClassicPlayerSession.Restore(catalog, temporary);
                            throw new InvalidOperationException("Changed source door accepted.");
                        }
                        catch (InvalidDataException) { }
                        tested++;
                    }
                    foreach (var failure in inspection.Doors.Failures) Console.WriteLine("UNBOUND " + failure);
                }
            }
            if (all)
            {
                foreach (var error in errors) Console.WriteLine("FAILED " + error);
                Console.WriteLine($"Door source admission: {campaign} maps={maps.Length} doors={admitted} emptyElevations={empty} mapFailures={errors.Count} unboundScriptInitializers={scriptFailures}; this is not script or campaign completion.");
                return errors.Count == 0 ? 0 : 1;
            }
            if (tested == 0) throw new InvalidOperationException("No ordinary source doors were exercised.");
            if (descriptions == 0) throw new InvalidOperationException("No source door descriptions were exercised.");
            if (timed != timerCandidates) throw new InvalidOperationException($"Only {timed}/{timerCandidates} source metal-door timer fixtures passed.");
            Console.WriteLine($"Native scripted timer fixtures: passed={timed} candidates={timerCandidates}; fixture placement, not campaign travel.");
            Console.WriteLine($"PASS {campaign}: {tested} owned door open/close clocks, collision, cold/mid-animation restore and source-change rejection. Fixture placement; not campaign travel.");
            return 0;
        }
        finally
        {
            if (File.Exists(temporary)) File.Delete(temporary);
        }
    }

    private static void VerifyLiveWalks(ClassicMapCatalog catalog, ClassicCharacterDraft choice, string temporary, ClassicRetailRandomContract contract)
    {
        var player = ClassicPlayerSession.Begin(catalog, choice, contract);
        var start = player.Doors.CurrentGameTime;
        for (var tick = 0; tick < 1200; tick++)
        {
            player.Doors.Advance(.1);
            player.ActorMotion.Advance(.1);
            player.Animations.Advance(.1);
            if (tick == 599)
            {
                player.Save(temporary);
                var saved = JsonSerializer.Serialize(player.ActorMotion.Save());
                player = ClassicPlayerSession.Restore(catalog, temporary, contract);
                if (JsonSerializer.Serialize(player.ActorMotion.Save()) != saved)
                    throw new InvalidDataException("Loading changed the active walk.");
            }
            if (player.Doors.CurrentGameTime is null)
                throw new InvalidDataException(string.Join(", ", player.Doors.Failures));
        }
        var walks = player.ActorMotion.Save();
        Console.WriteLine($"CONTROL_CLOCK time={player.Doors.CurrentGameTime} actors={walks.Length} busy={player.ActorMotion.BusyRequests} refused={walks.Count(move => move.Failure is not null)}");
        foreach (var contact in player.ActorMotion.ObstacleContacts)
        {
            var blocker = player.Level.Objects.TopLevelObjects.Single(obstacle => obstacle.Serial == contact.ObstacleSerial);
            if (blocker.Prototype.ObjectType is not (2 or 3) || ClassicDoorWorld.IsDoor(blocker) ||
                (blocker.Flags & 0x11) != 0 || blocker.Elevation != contact.Elevation ||
                (blocker.Tile != contact.Destination && ((blocker.Flags & 0x800) == 0 || ClassicHexGrid.Distance(blocker.Tile, contact.Destination) != 1)) || contact.Tile == contact.Destination ||
                contact.Remaining.Length != 0 || player.Walkable.Contains(contact.Destination))
                throw new InvalidDataException("Wandering critter crossed a solid source obstacle.");
            Console.WriteLine($"OBSTACLE_CONTACT actor={contact.Serial} target={contact.Destination} blocker={blocker.Serial} pid={blocker.Pid}");
        }
        if (player.ActorMotion.ObstacleContacts.Any())
        {
            player.Save(temporary);
            var restored = ClassicPlayerSession.Restore(catalog, temporary, contract);
            if (JsonSerializer.Serialize(player.ActorMotion.ObstacleContacts) != JsonSerializer.Serialize(restored.ActorMotion.ObstacleContacts))
                throw new InvalidDataException("A recorded collision changed across cold restore.");
        }
        foreach (var row in walks.Where(row => row.Failure is not null).Take(4))
            Console.WriteLine($"BLOCKED actor={row.Serial} source={row.Tile} target={row.Destination} reason={row.Failure}");
        if (start is null || player.Doors.CurrentGameTime != start + 1200 || !walks.Any(row =>
            row.Tile != player.Level.Objects.TopLevelObjects.Single(item => item.Serial == row.Serial).Tile) ||
            walks.Any(row => row.Tile == player.Tile && row.Elevation == player.Elevation) || walks.Length == 0 || player.Actors.Failures.Any())
            throw new InvalidDataException("Missing active actor schedule. " + string.Join(", ", player.Actors.Failures.Take(3)));
    }

    private static int CheckControls(ClassicMapCatalog catalog, ClassicCharacterDraft choice, string temporary)
    {
        using var policy = JsonDocument.Parse(File.ReadAllBytes("runtime/config/classic-retail-random-fo1-v1.json"));
        var contract = ClassicRetailRandomContract.Parse(policy.RootElement);
        contract.RequireCampaign(choice.Campaign);
        VerifyLiveWalks(catalog, choice, temporary, contract);
        // Exercise a full day of the control's own timer without also
        // scheduling a day of independent ambient actor events.
        var player = ClassicPlayerSession.Begin(catalog, choice);
        if (player.Combat.Active != false) throw new InvalidDataException("A fresh campaign has not entered exploration.");
        var origin = player.Tile;
        var controls = player.Level.Objects.TopLevelObjects.Where(row => player.Animations.Interactive(row.Serial))
            .OrderBy(row => ClassicHexGrid.Distance(row.Tile, origin)).ToArray();
        if (controls.Length == 0) throw new InvalidOperationException("No source controls expose a use handler.");
        var control = controls.First();
        if (ClassicHexGrid.Distance(origin, control.Tile) > 1)
        {
            try
            {
                player.Animations.Interact(control.Serial);
                throw new InvalidDataException("Remote control use bypassed the approach.");
            }
            catch (InvalidOperationException) { }
        }
        var approach = ClassicHexGrid.Neighbors(control.Tile).Where(player.Walkable.Contains)
            .Select(tile => (tile, path: ClassicHexGrid.Path(player.Tile, tile, player.Walkable)))
            .Where(row => row.path.Length > 0 || row.tile == player.Tile).MinBy(row => row.path.Length);
        if (approach.path is null || !player.RequestMove(approach.tile))
            throw new InvalidOperationException("No player path to the control.");
        while (player.Moving) player.Advance(1);
        _ = player.Doors.TakeMessages();
        player.Animations.Interact(control.Serial, examine: true);
        var description = player.Doors.TakeMessages();
        if (description.Length == 0) throw new InvalidOperationException("No examination message reached the player.");
        var doors = player.Doors.Serials.ToDictionary(serial => serial, player.Doors.Pose);
        player.Animations.Interact(control.Serial);
        var early = player.Doors.TakeMessages();
        var floaters = player.Doors.TakeFloatingMessages();
        Console.WriteLine($"CONTROL_FIRST from={origin} at={player.Tile} object={control.Serial} time={player.Doors.CurrentGameTime} " +
            $"descriptions={description.Length} messages={early.Length} overhead={floaters.Length} sounds={player.Sounds.ActiveCount}");
        if (early.Length + floaters.Length == 0 || doors.Any(pair => player.Doors.Pose(pair.Key) != pair.Value) ||
            floaters.Any(effect => effect.ObjectHandle != control.Serial + 1 || effect.Text is null || effect.Color is null))
            throw new InvalidOperationException("The initial timed refusal was not retained.");
        player.Save(temporary);
        var prefix = JsonSerializer.Serialize(player.Animations.Save());
        var resumed = ClassicPlayerSession.Restore(catalog, temporary);
        if (JsonSerializer.Serialize(resumed.Animations.Save()) != prefix || resumed.Doors.TakeMessages().Length != 0 ||
            resumed.Doors.TakeFloatingMessages().Length != 0 || resumed.Sounds.ActiveCount != 0)
            throw new InvalidOperationException("Control restore changed script locals or replayed effects.");
        // Exercise the ordinary decisecond clock through one full day without
        // overriding the clock, the script's condition, or the door's state.
        for (var i = 0; i < 864000; i++)
        {
            resumed.Doors.Advance(.1);
            if (resumed.Doors.CurrentGameTime is null) throw new InvalidDataException(string.Join(", ", resumed.Doors.Failures));
        }
        resumed.Animations.Interact(control.Serial);
        var opened = doors.Keys.Where(serial => !doors[serial].Open && resumed.Doors.Pose(serial).Open).ToArray();
        var late = resumed.Doors.TakeMessages();
        var floats = resumed.Doors.TakeFloatingMessages();
        Console.WriteLine($"CONTROL_LATER time={resumed.Doors.CurrentGameTime} messages={late.Length} overhead={floats.Length} " +
            $"voices={resumed.Sounds.ActiveCount} doors={opened.Length}");
        if (opened.Length != 1 || resumed.Doors.Pose(opened[0]).Direction != 1)
            throw new InvalidOperationException("Nested door event did not open the expected single linked door.");
        var door = opened[0];
        resumed.Doors.Advance(.11);
        resumed.Save(temporary);
        var loaded = ClassicPlayerSession.Restore(catalog, temporary, contract);
        if (loaded.Doors.Pose(door) != resumed.Doors.Pose(door) || loaded.Sounds.ActiveCount != 0 ||
            loaded.Doors.TakeFloatingMessages().Length != 0 || loaded.Doors.TakeMessages().Length != 0)
            throw new InvalidOperationException("Nested use was not stable through a mid-animation load.");
        for (var i = 0; i < 150; i++) loaded.Doors.Advance(.1);
        var end = loaded.Doors.Pose(door);
        if (!end.Open || end.Direction != 0 || end.Frame != loaded.Doors.Definition(door).Frames - 1 ||
            !loaded.Walkable.Contains(loaded.Doors.Definition(door).Object.Tile))
            throw new InvalidOperationException("Door did not reach an open, passable final frame.");
        var path = loaded.Level.Objects.TopLevelObjects.Where(row => row.Elevation == loaded.Elevation && row.InstanceValues.Count == 4 &&
                row.InstanceValues[0] > 0 && Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype))
            .Select(row => ClassicHexGrid.Path(loaded.Tile, row.Tile, loaded.Walkable))
            .Where(route => route.Length > 0).MinBy(route => route.Length);
        if (path is null || !loaded.RequestMove(path[^1])) throw new InvalidDataException("No route through the opened control.");
        while (loaded.Moving) loaded.Advance(.1);
        var exit = loaded.ExitAtPlayer(out _) ?? throw new InvalidDataException("Source exit never reached.");
        var previousMap = loaded.MapPath;
        var previousExports = loaded.Doors.Save().Externals;
        loaded.ChangeLevel(exit.MapPath, exit.Elevation, exit.Tile, exit.Rotation);
        var failures = loaded.CampaignEvents.Failures.Concat(loaded.Doors.Failures)
            .Concat(loaded.Actors.Failures).Concat(loaded.Animations.Failures).ToArray();
        Console.WriteLine($"CONTROL_EXIT map={loaded.MapPath} tile={loaded.Tile} elevation={loaded.Elevation} gridTarget={exit.Tile} residents={loaded.Level.Residents.Count} failures={failures.Length}");
        foreach (var failure in failures.Take(5)) Console.WriteLine(failure);
        foreach (var resident in loaded.Level.Residents)
            Console.WriteLine($"RESIDENT serial={resident.Object.Serial} elevation={resident.Object.Elevation} tile={resident.Object.Tile} gear={resident.Object.Inventory.Count} fid={resident.Object.Fid:X} script={resident.ScriptIndex}");
        if (failures.Length != 0) throw new InvalidDataException("Unresolved source events after entering the next map.");
        loaded.Save(temporary);
        var arrived = ClassicPlayerSession.Restore(catalog, temporary, contract);
        if (arrived.Doors.Save().InactiveExports?.GetValueOrDefault(previousMap) is not { } scope ||
            !scope.Values.OrderBy(row => row.Key).SequenceEqual(previousExports.OrderBy(row => row.Key)) ||
            arrived.MapPath != exit.MapPath || arrived.Tile != loaded.Tile || arrived.Elevation != loaded.Elevation ||
            arrived.Rotation != loaded.Rotation || JsonSerializer.Serialize(arrived.Level.Residents) != JsonSerializer.Serialize(loaded.Level.Residents) ||
            catalog.Load(exit.MapPath).Residents.Count != 0 || arrived.CampaignEvents.Failures.Count != 0)
            throw new InvalidDataException("Source exit did not survive cold load.");
        CheckElevator(arrived, catalog, contract, temporary);
        Console.WriteLine($"CLASSIC_CONTROL_PASS serial={control.Serial} target={door} frames={end.Frame + 1} coldLoads=3");
        return 0;
    }

    private static void CheckElevator(ClassicPlayerSession player, ClassicMapCatalog catalog,
        ClassicRetailRandomContract contract, string temporary)
    {
        var level = player.Level;
        var route = player.Spatial.Current.Where(site => site.Radius == 0 && site.Elevation == player.Elevation &&
            player.Spatial.Current.Count(other => other.Slot.ScriptProgramIndex == site.Slot.ScriptProgramIndex) == 3).Single();
        var planning = new ClassicMapNavigation(level.Map, level.Objects, player.Elevation, row =>
            ClassicDoorWorld.IsDoor(row) && player.Doors.Definition(row.Serial).CanUse ? false : null);
        var path = ClassicHexGrid.Path(player.Tile, route.Tile, planning.Walkable);
        if (path.Length == 0) throw new InvalidDataException("No conditional path from the scripted entrance to a lift.");
        Console.WriteLine($"CABIN_ROUTE from={player.Tile} to={route.Tile} steps={path.Length}");
        foreach (var tile in path)
        {
            if (!player.Walkable.Contains(tile))
            {
                var door = player.Doors.Serials.Single(serial => player.Doors.Definition(serial).Object.Tile == tile);
                player.Doors.Use(door);
                for (var frame = 0; frame < 120 && player.Doors.Pose(door).Direction != 0; frame++)
                    player.Doors.Advance(.1);
                Console.WriteLine($"CABIN_DOOR serial={door} tile={tile} open={player.Doors.Pose(door).Open}");
            }
            if (!player.RequestMove(tile)) throw new InvalidDataException($"Cabin path failed at {tile}: {player.Status}");
            player.Advance(1);
        }
        var lift = player.Spatial.Elevator ?? throw new InvalidDataException("No elevator signal. " + string.Join(", ", player.Spatial.Failures));
        if (lift.Current != player.Elevation || lift.Stops.Length != 3) throw new InvalidDataException("Lift stops mismatch.");
        var target = player.Spatial.Select(lift.Stops.Length - 1) ?? throw new InvalidOperationException("Elevator target missing.");
        player.ChangeLevel(target.MapPath, target.Elevation, target.Tile, target.Rotation);
        var failures = player.Doors.Failures.Concat(player.Spatial.Failures).Concat(player.Actors.Failures)
            .Concat(player.Animations.Failures).Concat(player.CampaignEvents.Failures).ToArray();
        Console.WriteLine($"LIFT_MOVED family={lift.Type} elevation={player.Elevation} tile={player.Tile} failures={failures.Length}");
        foreach (var failure in failures.Take(6)) Console.WriteLine(failure);
        if (failures.Length != 0) throw new InvalidDataException("Unresolved spatial/elevation update.");
        player.Save(temporary);
        var saved = ClassicPlayerSession.Restore(catalog, temporary, contract);
        if (saved.Elevation != target.Elevation || saved.Tile != target.Tile || saved.Spatial.Elevator is not null ||
            JsonSerializer.Serialize(saved.Spatial.Save()) != JsonSerializer.Serialize(player.Spatial.Save()) ||
            saved.Level.Residents.Count == 0 || !saved.Level.Residents.Any(row => row.Object.Elevation == saved.Elevation &&
                row.Object.Inventory.Count != 0 && saved.Actors.Contains(row.Object.Serial) && !saved.Walkable.Contains(row.Object.Tile)))
            throw new InvalidDataException("Cold load did not retain the lift destination, resident or spatial scripts.");
        static void Reject(Action load)
        {
            try { load(); }
            catch (InvalidDataException) { return; }
            throw new InvalidDataException("A stale or altered source event was accepted on restoration.");
        }
        var batch = saved.Residents.Save().Single();
        var trigger = saved.Spatial.Save().First(site => site.Activations > 0);
        Reject(() => new ClassicMapResidents(catalog).Restore([batch with { MapSha256 = "" }]));
        Reject(() => new ClassicMapResidents(catalog).Restore([batch with { ProgramSha256 = "" }]));
        Reject(() => new ClassicMapResidents(catalog).Restore([batch with { SourceIdentity = "" }]));
        Reject(() => new ClassicMapResidents(catalog).Restore([batch with { Births = [.. batch.Births.Select(birth =>
            birth.Instance is null ? birth with { Tile = -1 } : birth)] }]));
        Reject(() => new ClassicSpatialTriggers(saved).Restore([trigger, trigger]));
        Reject(() => new ClassicSpatialTriggers(saved).Restore([trigger with { MapSha256 = "" }]));
        Reject(() => new ClassicSpatialTriggers(saved).Restore([trigger with { ProgramSha256 = "" }]));
        Reject(() => new ClassicSpatialTriggers(saved).Restore([trigger with { Activations = -1 }]));
        if (catalog.Load(batch.Map).Residents.Count != 0)
            throw new InvalidDataException("A restoration modified the shared, immutable MAP.");
        Console.WriteLine($"CLASSIC_ELEVATOR_PASS steps={path.Length} stops={lift.Stops.Length} cold=true rejected=8");
    }

    private static void CheckLazyLocals(ClassicPlayerSession player, int serial, string temporary, ClassicMapCatalog catalog)
    {
        var definition = player.Doors.Definition(serial);
        var slot = player.Level.Map.LiveScripts.Single(row => row.ScriptId == definition.Object.ScriptId);
        var bytes = catalog.Read(player.MapPath, out _);
        var offset = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 24));
        var count = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(slot.SourceOffset + 28));
        if (offset != -1 || count <= 0) return;
        var before = player.Doors.Save().Doors.Single(row => row.Map == player.MapPath && row.Serial == serial);
        if (before.Failure is not null || before.ScriptState is null)
            throw new Exception("Owned lazy-local script did not complete its source event.");
        player.Save(temporary);
        var cold = ClassicPlayerSession.Restore(catalog, temporary);
        var after = cold.Doors.Save().Doors.Single(row => row.Map == player.MapPath && row.Serial == serial);
        if (after.Failure is not null || after.ScriptState is null || after.Pose != before.Pose ||
            !after.ScriptState.ScriptLocalVariables.OrderBy(row => row.Key).SequenceEqual(before.ScriptState.ScriptLocalVariables.OrderBy(row => row.Key)))
            throw new Exception("Owned lazy-local values or door pose changed across cold continuation.");
        Console.WriteLine($"PASS owned lazy locals map={player.MapPath} serial={serial} declared={count} accessed={before.ScriptState.ScriptLocalVariables.Count} cold=true fixture=true gameplay=false");
    }

    private static void CheckMetalDoorTimer(ClassicPlayerSession player, int serial, string temporary, ClassicMapCatalog catalog)
    {
        var scheduled = player.Doors.Save().Clock!;
        var pending = scheduled.Timers.Pending.Single(row => row.TargetHandle == serial + 1);
        if (pending.DueTick - scheduled.Timers.CurrentTick != 30 || pending.FixedParameter != 1)
            throw new InvalidOperationException("Owned metal-door use did not schedule its source three-second callback.");
        player.Doors.Advance(.05);
        player.Save(temporary);
        var saved = JsonSerializer.Deserialize<ClassicPlayerSave>(File.ReadAllBytes(temporary))!;
        var cold = ClassicPlayerSession.Restore(catalog, temporary);
        if (JsonSerializer.Serialize(cold.Doors.Save().Clock) != JsonSerializer.Serialize(player.Doors.Save().Clock))
            throw new InvalidOperationException("Native script clock or queue changed across cold continuation.");
        cold.Doors.Advance(.05);
        while (cold.Doors.Save().Clock!.Timers.CurrentTick < pending.DueTick)
        {
            cold.Doors.Advance(.1);
            if (cold.Doors.Save().Clock!.Failure is { } failure) throw new InvalidOperationException(failure);
        }
        if (cold.Doors.Pose(serial).Open)
            throw new InvalidOperationException("Owned metal-door timed callback did not invoke source use and close.");
        var closing = cold.Doors.Save().Clock!;
        if (closing.Timers.Pending.Single(row => row.TargetHandle == serial + 1).DueTick != pending.DueTick + 30)
            throw new InvalidOperationException("Nested source use failed to schedule its next callback from dispatch time.");
        for (var tick = 0; tick < 30; tick++) cold.Doors.Advance(.1);
        if (cold.Doors.Save().Clock is not { Failure: null, Timers.Pending.Count: 0 } || cold.Doors.Pose(serial).Open)
            throw new InvalidOperationException("Closed source door left a timer or callback failure behind.");

        var legacy = saved with { Schema = "opennv-classic-player/v5", Doors = saved.Doors! with { ExternalOwners = null } };
        File.WriteAllBytes(temporary, JsonSerializer.SerializeToUtf8Bytes(legacy));
        var upgraded = ClassicPlayerSession.Restore(catalog, temporary).Doors.Save();
        if (JsonSerializer.Serialize(upgraded.Clock) != JsonSerializer.Serialize(saved.Doors!.Clock) ||
            JsonSerializer.Serialize(upgraded.Externals) != JsonSerializer.Serialize(saved.Doors.Externals) || upgraded.ExternalOwners!.Count != 0)
            throw new InvalidOperationException("Legacy v5 upgrade changed pending time/values or invented export ownership.");

        foreach (var invalid in new[]
        {
            saved with { Doors = saved.Doors! with { Clock = null } },
            saved with { Doors = saved.Doors! with { ExternalOwners = null } },
            saved with { Doors = saved.Doors! with { ExternalOwners = new Dictionary<string, string> { ["orphan"] = "unknown-module" } } },
            saved with { Doors = saved.Doors! with { Clock = saved.Doors.Clock! with { Map = "maps/changed.map" } } },
            saved with { Doors = saved.Doors! with { Clock = saved.Doors.Clock! with
                { Timers = saved.Doors.Clock.Timers with { Pending = [pending with { TargetHandle = int.MaxValue }] } } } }
        })
        {
            File.WriteAllBytes(temporary, JsonSerializer.SerializeToUtf8Bytes(invalid));
            try
            {
                _ = ClassicPlayerSession.Restore(catalog, temporary);
                throw new Exception("Incomplete/misbound native timer save accepted.");
            }
            catch (InvalidDataException) { }
        }
        File.WriteAllBytes(temporary, JsonSerializer.SerializeToUtf8Bytes(saved));
        var cadence = ClassicPlayerSession.Restore(catalog, temporary);
        for (var frame = 0; frame < 60; frame++) cadence.Doors.Advance(1.0 / 60);
        if (cadence.Doors.Save().Clock!.Timers.CurrentTick != saved.Doors!.Clock!.Timers.CurrentTick + 10)
            throw new InvalidOperationException("Fractional frames changed the source script clock cadence.");
        var stalled = ClassicPlayerSession.Restore(catalog, temporary);
        stalled.Doors.Advance(1);
        if (stalled.Doors.Save().Clock!.Timers.CurrentTick != saved.Doors.Clock.Timers.CurrentTick + 1)
            throw new InvalidOperationException("A stalled frame incorrectly caught up multiple game ticks.");
        var manual = ClassicPlayerSession.Restore(catalog, temporary);
        for (var tick = 0; tick < 10; tick++) manual.Doors.Advance(.1);
        manual.Doors.Use(serial);
        var replaced = manual.Doors.Save().Clock!;
        if (replaced.Timers.Pending is not [{ } replacement] || replacement.Sequence == pending.Sequence ||
            replacement.DueTick != replaced.Timers.CurrentTick + 30 || manual.Doors.Pose(serial).Open)
            throw new InvalidOperationException("Repeated ordinary use did not replace the live source timer.");
        var transition = ClassicPlayerSession.Restore(catalog, temporary);
        transition.Doors.Leave(transition.MapPath);
        if (transition.Doors.Save().Clock!.Timers.Pending.Count != saved.Doors!.Clock!.Timers.Pending.Count)
            throw new InvalidOperationException("Same-map transition cancelled timers.");
        transition.Doors.Leave("maps/another-map.map");
        if (transition.Doors.Save().Clock!.Timers.Pending.Count != 0 ||
            transition.Doors.Save().Clock!.Timers.CurrentTick != saved.Doors.Clock.Timers.CurrentTick)
            throw new InvalidOperationException("Map departure failed to cancel script timers while preserving time.");

        // Inject a retained owner fault in this fixture, never into a user's save.
        var faulted = saved with
        {
            Doors = saved.Doors with
            {
                Doors = saved.Doors.Doors.Select(row =>
            row.Map == player.MapPath && row.Serial == serial ? row with { Failure = "Synthetic callback owner fault" } : row).ToArray()
            }
        };
        File.WriteAllBytes(temporary, JsonSerializer.SerializeToUtf8Bytes(faulted));
        var failed = ClassicPlayerSession.Restore(catalog, temporary);
        for (var tick = 0; tick < 30; tick++) failed.Doors.Advance(.1);
        var failedClock = failed.Doors.Save().Clock!;
        if (failedClock.Failure is null || !failedClock.Timers.Pending.Any(row => row.Sequence == pending.Sequence))
            throw new InvalidOperationException("Failed callback lost its pending work or diagnostic.");
        failed.Save(temporary);
        var failedCold = ClassicPlayerSession.Restore(catalog, temporary);
        failedCold.Doors.Advance(1);
        if (JsonSerializer.Serialize(failedCold.Doors.Save().Clock) != JsonSerializer.Serialize(failedClock))
            throw new InvalidOperationException("Cold callback fault resumed or discarded queue state.");
        Console.WriteLine($"PASS native owned scripted timer serial={serial} sourceUse=true cold=true nestedUse=true transition=true retainedFault=true fixture=true campaign=false");
    }
}
