using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    private Presentation.FreeFlight _flight = null!;
    internal Presentation.FreeFlight Flight => _flight;
    internal float FlightUnits => _configuration.World.GameUnitsToMeters;
    internal (int Arrivals, int Warm, int Uploads) FlightBacklog => (_nativeArrivalOrder.Count,
        _nativeReferencePresentation?.WarmNodeCount ?? 0, _nativeGridUploads?.Count ?? 0);

    // The near grid can lag behind distant terrain. This is a residency check only.
    internal bool FlightResident(Vector3 origin)
    {
        if (_nativeGridError is { Length: > 0 } error) throw new InvalidOperationException(error);
        return UnderOpenSky && NativeCollisionResident(origin);
    }

    /// <summary>The player stands in a loaded cell and nothing is being moved.</summary>
    internal bool FlightReady => _nativePlayer is { } player && player.IsInsideTree() && _nativeActiveCell is not null && !_nativeDoorLoading && !_nativeSessionTransitioning && _nativeReferences?.PlayerMoves.Pending == false;
    internal bool UnderOpenSky => FlightReady && _nativeActiveCell!.Cell.Worldspace is not null;
    /// <summary>How the land beyond the full world stands, for tools.</summary>
    internal string FarLand => _nativeCurrentCellRoot?.DistantLand is { } far ? System.Text.Json.JsonSerializer.Serialize(far.State) : "none";
    /// <summary>What is loaded and enabled and has a model, but does not stand or cannot be seen: how many, and the nearest few to an eye. Nothing should ever be.</summary>
    internal string Absent(Vector3 eye)
    {
        if (_nativeActiveCell is not { } cell || _nativeArrivalOrder.Count != 0) return "still arriving";
        var absent = cell.References.Where(reference => cell.BaseObjects[reference.Base] is { ModelPath: { } model, Signature: "STAT" or "SCOL" or "ACTI" or "TREE" or "FURN" or "DOOR" or "MSTT" } &&
                !model.Contains("marker", StringComparison.OrdinalIgnoreCase) && _nativeReferences!.IsEnabled(reference.FormKey) &&
                !(_nativeReferencePresentation!.Nodes.GetValueOrDefault(reference.FormKey) is { Visible: true } node && node.IsInsideTree()))
            .Select(reference => (reference, Away: (GamebryoCoordinate.ConvertVector(new(reference.Position[0], reference.Position[1], reference.Position[2])) * _configuration.World.GameUnitsToMeters).DistanceTo(eye)))
            .OrderBy(row => row.Away).ToArray();
        return $"{absent.Length} {string.Join(' ', absent.Take(8).Select(row => $"{row.reference.FormKey}={Path.GetFileName(cell.BaseObjects[row.reference.Base].ModelPath!.Replace('\\', '/'))}@{row.Away:f0}m{(_nativeReferencePresentation!.Nodes.ContainsKey(row.reference.FormKey) ? " hidden" : "")}"))}";
    }
    internal bool GroundSettled => _nativeGridRead is null && _nativeGridUploads is null or { Count: 0 };
    /// <summary>Everything around the player stands: the land they are in is the one that is loaded, and nothing of it is still arriving.</summary>
    private bool GroundWholeAroundPlayer => _nativePlayer is not { } player || _nativeActiveCell?.Cell is not { Worldspace: not null } cell ||
        GroundSettled && _nativeArrivalOrder.Count == 0 && cell.Coordinates == NativeCellAt(player.GlobalPosition);
    internal string FlightState => $"cell={_nativeActiveCell?.Cell.FormKey} at={_nativeActiveCell?.Cell.Coordinates} resident={_nativeWalkableGrid.Count} reading={_nativeGridRead is not null} uploads={_nativeGridUploads?.Count ?? 0} player={_nativePlayer?.GlobalPosition} paused={GetTree().Paused} modal={_nativePlayer?.ModalInput} error={_nativeGridError}";

    /// <summary>Every place the owned world map names, in metres.</summary>
    internal (string Name, FalloutFormKey Marker, FalloutFormKey? World, Vector3 Place)[] NamedPlaces() =>
        [.. FalloutWorldMap.SourceMarkers(_nativePluginStack ?? throw new InvalidOperationException("Nothing is loaded.")).Where(row => _nativeReferences!.IsEnabled(row.Marker.Reference)).Select(row =>
        {
            var at = _nativeReferences!.Placement(row.Marker.Reference).Position;
            return (row.Marker.Name, row.Marker.Reference, (FalloutFormKey?)row.World, GamebryoCoordinate.ConvertVector(new(at[0], at[1], at[2])) * _configuration.World.GameUnitsToMeters);
        })];

    /// <summary>Everybody who is in the land around and can be seen, with the height of their eyes.</summary>
    internal (string Name, Vector3 Feet, bool Person)[] SeenPeople() => _nativeReferencePresentation is not { } shown ? [] :
        [.. shown.Nodes.Values.Where(node => IsInstanceValid(node) && node is World.Actors.RuntimeNativeNpc or World.Actors.RuntimeNativeCreature).Where(node => node.IsVisibleInTree())
            .Select(node => (node.Name.ToString() + " " + (node is World.Actors.RuntimeNativeNpc one ? one.Appearance.Reference?.ToString() : ""), node.GlobalPosition, node is World.Actors.RuntimeNativeNpc))];

    /// <summary>Somebody or something alive in the land around, or dead: a person or a creature, and whom it fights.</summary>
    internal readonly record struct Being(FalloutFormKey Key, Node3D Body, bool Person, FalloutFormKey? Foe, bool Dead);
    internal IEnumerable<Being> Living()
    {
        if (_nativeReferencePresentation is not { } shown || _nativeReferences is not { } world) yield break;
        foreach (var (key, node) in shown.Nodes)
        {
            if (!IsInstanceValid(node) || node is not (World.Actors.RuntimeNativeCreature or World.Actors.RuntimeNativeNpc) || !node.IsVisibleInTree()) continue;
            var state = world.Get(key);
            yield return new(key, node, node is World.Actors.RuntimeNativeNpc, state.Engagement?.Target, state.Injury?.Dead == true);
        }
    }

    internal FalloutFormKey PlayerKey => NativePlayerReference;

    /// <summary>What the records call the kind of somebody or something.</summary>
    internal string KindOf(FalloutFormKey key) =>
        _nativePluginStack!.GetEffective(_nativeReferences!.Get(key).Base).ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID") is { } name ? FalloutDialogueTopic.Text(name.Data.Span) : key.ToString();

    /// <summary>Every loaded thing that can be seen and nobody is: plants, stones, fences, walls.</summary>
    internal IEnumerable<(FalloutFormKey Key, Node3D Body)> Things() => _nativeReferencePresentation is not { } shown ? [] :
        shown.Nodes.Where(pair => IsInstanceValid(pair.Value) && pair.Value is not (World.Actors.RuntimeNativeCreature or World.Actors.RuntimeNativeNpc) && pair.Value.IsVisibleInTree()).Select(pair => (pair.Key, pair.Value));

    /// <summary>What a person is made of and where each piece stands above the feet, for tools.</summary>
    internal string Pieces(string name) => _nativeReferencePresentation?.Nodes.Values.OfType<World.Actors.RuntimeNativeNpc>().FirstOrDefault(node => IsInstanceValid(node) && name.StartsWith(node.Name.ToString(), StringComparison.Ordinal)) is not { } person ? "gone" :
        string.Join(" ", person.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>().Where(piece => piece.Layers != 0).Select(piece =>
            {
                var box = piece.GlobalTransform * piece.GetAabb();
                return $"{piece.GetParent().Name}/{piece.Name}:{(piece.IsVisibleInTree() ? "" : "HIDDEN ")}{box.GetCenter().Y - person.GlobalPosition.Y:f2}^{box.Size.Y:f2}";
            }));

    /// <summary>Has forms put beside the player exactly as a script's PlaceAtMe does, for tools. What comes back finds out how they stand.</summary>
    internal Func<(string Name, string State, bool Stands)[]> PlaceBeside(IEnumerable<string> editorIds)
    {
        var records = _nativePluginStack!;
        var me = records.RuntimeFormKey(0x14);
        var place = _nativeReferences!.PlaceAtMe(() => me, () => _nativeOpeningStageDriver!.PlayerStands, () => _configuration.World.GameUnitsToMeters);
        var side = 0;
        var placed = editorIds.Select(name =>
        {
            var basis = new[] { "NPC_", "CREA", "ACTI", "CONT", "FURN", "AMMO", "WEAP", "MISC", "MSTT", "STAT", "LIGH", "PROJ", "EXPL" }.SelectMany(records.EffectiveRecords).First(row => row.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID") is { } id && System.Text.Encoding.ASCII.GetString(id.Data.Span).TrimEnd('\0') == name);
            var made = place.InvokeValue([new(FalloutScriptValue.Form(records.RuntimeFormId(basis.FormKey))), new(1), new(OS.GetEnvironment("OPENNV_PLACE_FAR") is { Length: > 0 } far ? float.Parse(far, System.Globalization.CultureInfo.InvariantCulture) : 260), new(side++ % 4)]);
            return (Name: name + ":" + basis.Signature, Key: made.FormKey(records));
        }).ToArray();
        return () => [.. placed.Select(one =>
        {
            var node = _nativeReferencePresentation?.Nodes.GetValueOrDefault(one.Key);
            var shown = node is not null && IsInstanceValid(node) && node.IsVisibleInTree();
            return (one.Name, $"{one.Key} node={node?.GetType().Name} visible={shown} away={(shown ? node!.GlobalPosition.DistanceTo(_nativePlayer!.GlobalPosition) : -1):f1} resident={_nativeReferences.IsResident(one.Key)}", shown);
        })];
    }

    /// <summary>Travels over the map as the Pip-Boy does and is interrupted on the way, for tools.</summary>
    internal void TravelAndMeet(FalloutFormKey marker)
    {
        MeetSomeone = true;
        _nativePendingFastTravel = marker;
    }
    internal void Travel(FalloutFormKey marker)
    {
        RemoveMeta("opennv_fast_travel_error");
        _nativePendingFastTravel = marker;
    }
    internal void Refresh() => _nativeOpeningStageDriver?.Refresh();
    /// <summary>What went wrong on the last journey, and whether the traveller stands where the marker leads.</summary>
    internal string Arrival(FalloutFormKey marker)
    {
        if (HasMeta("opennv_fast_travel_error")) return "FAILED " + GetMeta("opennv_fast_travel_error").AsString();
        var wished = NativeFastTravelPlacement(marker);
        var at = GamebryoCoordinate.ConvertVector(new(wished.Position[0], wished.Position[1], wished.Position[2])) * _configuration.World.GameUnitsToMeters;
        var stands = _nativePlayer!.GlobalPosition;
        // Some markers hang over a street or a metro shaft: where one lands below them is right, so only the way across counts.
        var off = new Vector2(at.X - stands.X, at.Z - stands.Z).Length();
        return off > 12 ? $"FAILED off={off:f0}m" : _nativePlayer.IsOnFloor() ? "ok" : $"FAILED no ground at={_nativePlayer.GlobalPosition} marked={at} paused={GetTree().Paused}";
    }
    internal bool Travelling => _nativePendingFastTravel is not null || _nativeDoorLoading;
    /// <summary>Everything placed at runtime that stands in the loaded land, with how far it is from the player.</summary>
    internal (string What, float Away)[] PlacedAround() => _nativeReferencePresentation is not { } shown ? [] :
        [.. shown.Nodes.Where(pair => FalloutPluginStack.IsPlaced(pair.Key) && IsInstanceValid(pair.Value) && pair.Value.IsVisibleInTree()).Select(pair => ($"{_nativeReferences!.Get(pair.Key).Base}", pair.Value.GlobalPosition.DistanceTo(_nativePlayer!.GlobalPosition)))];

    /// <summary>Has the nearest person carry out one line of script and says what became of it, for tools.</summary>
    internal string Say(string line)
    {
        var who = _nativeReferencePresentation!.Nodes.Where(pair => IsInstanceValid(pair.Value) && pair.Value is World.Actors.RuntimeNativeNpc && pair.Value.IsVisibleInTree())
            .OrderBy(pair => pair.Value.GlobalPosition.DistanceSquaredTo(_nativePlayer!.GlobalPosition)).Select(pair => pair.Key).FirstOrDefault(NativePlayerReference);
        try
        {
            _nativeReferenceEvents!.Say(who, line);
            return $"{who} ok {MenuState}";
        }
        catch (Exception error) { return $"{who} REFUSED {error.Message}"; }
    }
    internal Vector2? PanelKey(string name) => _nativeTacticalConsole?.Reach(Enum.Parse<TacticalAction>(name));
    internal string PanelState => $"hex={_nativePlayer?.HexWorldView} pipboy={_nativePipBoy is { Visible: true }} paused={GetTree().Paused} vats={_nativePlayer?.VatsMenuActive} status={_nativePlayer?.HexBoard?.Status} console={_nativeTacticalConsole?.Error ?? "ok"}";
    internal string MenuState => $"menu={_nativeOpeningStageDriver?.ServiceMenu?.Name} error={_nativeOpeningStageDriver?.ServiceMenuError} time={(_nativeGameTime is null ? "" : NativeRestTime())} " +
        $"{_nativeOpeningStageDriver?.EffectState} health={_nativeOpeningStageDriver?.Vitals.ExactHitPoints:f0}/{_nativeOpeningStageDriver?.Vitals.MaximumHitPoints} sleeping={_nativeSleeping} notice={_nativeInventory.Notifications.Current?.Event.Text}";
    /// <summary>Uses the nearest thing of this kind as the player would, for tools.</summary>
    internal string UseNearest(string kind)
    {
        var near = _nativeReferencePresentation!.Nodes.Where(pair => IsInstanceValid(pair.Value) && pair.Value.IsVisibleInTree()).Select(pair => (pair.Key, pair.Value, Base: _nativePluginStack!.GetEffective(_nativeReferences!.Get(pair.Key).Base)))
            .Where(row => row.Base.Signature == "FURN" && FalloutDialogueTopic.Text(row.Base.ReadSubrecords().Single(field => field.Signature == "EDID").Data.Span).Contains(kind, StringComparison.OrdinalIgnoreCase))
            .OrderBy(row => row.Value.GlobalPosition.DistanceSquaredTo(_nativePlayer!.GlobalPosition)).ToArray();
        if (near.Length == 0) return "nothing of the kind";
        _nativeReferenceEvents!.ScriptActivate(near[0].Key, NativePlayerReference, true);
        return $"{near[0].Key} {MenuState}";
    }

    /// <summary>Stands the player a step from the nearest person, facing them, for tools.</summary>
    internal string FaceNearest(float metres, bool behind)
    {
        if (NearestPerson() is not { } who) return "nobody is here";
        var side = who.Body.GlobalBasis.Orthonormalized() * Vector3.Forward * (behind ? -1 : 1);
        side.Y = 0;
        _nativePlayer!.GlobalPosition = who.Body.GlobalPosition + side.Normalized() * metres + Vector3.Up * (_configuration.Player.SpawnCenterHeightMeters + .05f);
        _nativePlayer.LookToward(who.Body.GlobalPosition + Vector3.Up * 1.2f);
        return $"{who.Key}";
    }

    private (FalloutFormKey Key, Node3D Body)? NearestPerson() => _nativeReferencePresentation!.Nodes.Where(pair => IsInstanceValid(pair.Value) && pair.Value is World.Actors.RuntimeNativeNpc && pair.Value.IsVisibleInTree())
        .OrderBy(pair => pair.Value.GlobalPosition.DistanceSquaredTo(_nativePlayer!.GlobalPosition)).Select(pair => ((FalloutFormKey, Node3D)?)(pair.Key, pair.Value)).FirstOrDefault();

    internal string HandState => _nativePlayer!.HandState;
    internal string FireAction => _configuration.Player.DesktopInput.Fire.Action;
    internal string ReloadAction => _configuration.Player.DesktopInput.Reload.Action;

    /// <summary>What the player is offered to do with the nearest person, and doing it, for tools.</summary>
    internal string TouchNearest()
    {
        if (NearestPerson() is not { } who) return "nobody is here";
        var offered = _nativeOpeningStageDriver?.PerkActionOn(who.Key)?.Words;
        var done = _nativeReferenceEvents!.TryActivate(who.Body);
        return $"{who.Key} offered={offered} done={done} dead={_nativeReferences!.IsDead(who.Key)} health={_nativeReferences.Health(who.Key).Current:f0} eaten={_nativeReferences.ScriptFact(FalloutScriptFactKind.Eaten, who.Key)?.Number}";
    }

    /// <summary>Stands before the nearest person who greets passers-by, for tools. What they say is up to them.</summary>
    internal string Hello()
    {
        var near = _nativeReferencePresentation!.Nodes.Where(pair => IsInstanceValid(pair.Value) && pair.Value is World.Actors.RuntimeNativeNpc && pair.Value.IsVisibleInTree()).ToArray();
        var who = near.Where(pair => _nativeOpeningStageDriver!.Greets(pair.Key)).OrderBy(pair => pair.Value.GlobalPosition.DistanceSquaredTo(_nativePlayer!.GlobalPosition)).FirstOrDefault();
        if (who.Value is null) return $"nobody of {near.Length} greets";
        var side = who.Value.GlobalBasis.Orthonormalized() * Vector3.Forward;
        side.Y = 0;
        _nativePlayer!.GlobalPosition = who.Value.GlobalPosition + side.Normalized() * 1.4f + Vector3.Up * (_configuration.Player.SpawnCenterHeightMeters + .05f);
        _nativePlayer.LookToward(who.Value.GlobalPosition + Vector3.Up * 1.5f);
        return $"{who.Key} of {near.Length} busy={_nativeOpeningStageDriver!.Hello(who.Key)}";
    }
    /// <summary>What the place around the player is made of and why any of it might not be drawn, for tools.</summary>
    /// <summary>Everybody within so many metres.</summary>
    internal string Near(float metres) => string.Join(" | ", _nativeReferencePresentation!.Nodes.Where(pair => IsInstanceValid(pair.Value) && pair.Value is World.Actors.RuntimeNativeNpc or World.Actors.RuntimeNativeCreature)
        .Select(pair => (pair.Key, pair.Value, Far: pair.Value.GlobalPosition.DistanceTo(_nativePlayer!.GlobalPosition))).Where(row => row.Far <= metres).OrderBy(row => row.Far)
        .Select(row => $"{row.Key} {_nativeReferences!.ActorDisplayName(row.Key)} {row.Far:f1}m at={row.Value.GlobalPosition:f1} seen={row.Value.IsVisibleInTree()} parts={row.Value.FindChildren("*", "MeshInstance3D", true, false).Count}"))
        + string.Join("", _nativeReferences!.CapturePlacedAtRuntime().Select(one => $" | put {one.Id:x8} of {one.Base} in {_nativeReferences.Get(_nativePluginStack!.RuntimeFormKey(one.Id)).Cell} node={(_nativeReferencePresentation.Nodes.TryGetValue(_nativePluginStack.RuntimeFormKey(one.Id), out var node) ? node.GetType().Name + node.GetChildCount() : "none")}"));

    /// <summary>What the light and the picture's grading come to where the player stands.</summary>
    internal string LightState()
    {
        var children = _nativeCurrentCellRoot!.GetChildren();
        var sky = children.OfType<Presentation.Rendering.RuntimeNativeExteriorEnvironment>().SingleOrDefault();
        var frame = children.OfType<Presentation.Rendering.RuntimeNativeImageSpace>().SingleOrDefault()?.Frame;
        return $"weather={sky?.GetMeta("opennv_source_weather")} {sky?.LightState} luminance={frame?.TargetLuminance} cinematic={frame?.Cinematic} tint={frame?.Tint} fade={frame?.Fade} sun={frame?.SunlightDimmer} sky={frame?.SkyScale} "
            + $"over={string.Join(",", frame?.Active.Select(one => one.Source.EditorId) ?? [])} slots={string.Join(",", frame?.Weather?.Select(one => $"{one.Slot}:{one.Strength:f2}:{one.Source?.EditorId}") ?? [])}";
    }

    internal string Room()
    {
        var eye = GetViewport().GetCamera3D();
        var counts = new SortedDictionary<string, int>(StringComparer.Ordinal);
        foreach (var drawn in GetTree().Root.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>())
        {
            var root = drawn.GetPath().ToString().Split('/').Skip(3).Take(2);
            var key = $"{string.Join('/', root)} {drawn.GetType().Name} shown={drawn.IsVisibleInTree()} seen={(drawn.Layers & eye.CullMask) != 0} range={drawn.VisibilityRangeEnd:f0} kind={drawn.GetInstanceShaderParameter("opennv_detail_kind")} fade={drawn.Transparency:f1}";
            counts[key] = counts.GetValueOrDefault(key) + 1;
        }
        foreach (var (key, count) in counts.OrderByDescending(row => row.Value).Take(30)) GD.Print($"OPENNV_ROOM {count} {key}");
        return $"eye={eye.GlobalPosition} far={eye.Far:f0} mask={eye.CullMask:x} kinds={counts.Count}";
    }

    internal string AimAt(int count) => _nativePlayer!.AimAt(count);
    internal string AimState => _nativePlayer!.AimState;
    internal string Pick(string words) => _nativeOpeningStageDriver!.Pick(words);
    internal string Talk => _nativeOpeningStageDriver!.Talk;
    internal string DeedState => _nativeOpeningStageDriver!.DeedState;
    /// <summary>Takes the nearest thing that belongs to somebody else, for tools.</summary>
    internal string StealNearest()
    {
        var near = _nativeReferencePresentation!.Nodes.Where(pair => IsInstanceValid(pair.Value) && pair.Value.IsVisibleInTree() &&
                FalloutReferenceWorld.IsInventoryItem(_nativePluginStack!.GetEffective(_nativeReferences!.Get(pair.Key).Base).Signature) && _nativeOpeningStageDriver!.StolenFrom(pair.Key) is not null)
            .OrderBy(pair => pair.Value.GlobalPosition.DistanceSquaredTo(_nativePlayer!.GlobalPosition)).Select(pair => (Key: (FalloutFormKey?)pair.Key, pair.Value)).FirstOrDefault();
        if (near.Key is not { } thing) return "nothing here is anybody's";
        var owner = _nativeOpeningStageDriver!.StolenFrom(thing);
        return $"{thing} owner={owner} done={_nativeReferenceEvents!.TryActivate(near.Value)}";
    }

    /// <summary>Kills the nearest person and blows one part of them apart, for tools.</summary>
    internal string BurstNearest(byte part)
    {
        if (NearestPerson() is not { } who) return "nobody is here";
        // The first time it is killed; the next, when it lies there, the part goes.
        if (_nativeReferences!.KillActor(who.Key, NativePlayerReference, 1, _nativeGlobals)) return $"{who.Key} killed";
        var limb = _nativeReferences.BodyParts(who.Key).Parts.Single(one => one.Type == part);
        World.Actors.RuntimeNativeActorCombat.Find(who.Body)!.BurstLimb(limb);
        return $"{who.Key} burst={string.Join(',', _nativeReferences.Get(who.Key).Injury?.BurstParts ?? [])} severed={string.Join(',', _nativeReferences.Get(who.Key).Injury?.SeveredParts ?? [])}";
    }

    /// <summary>Reads or takes something as from the Pip-Boy, for tools.</summary>
    internal string TakeAid(string id)
    {
        var item = new[] { "BOOK", "ALCH" }.SelectMany(_nativePluginStack!.EffectiveRecords).First(row => row.ReadSubrecords().FirstOrDefault(field => field.Signature == "EDID") is { Data.Length: > 0 } name &&
            FalloutDialogueTopic.Text(name.Data.Span).Equals(id, StringComparison.OrdinalIgnoreCase));
        var skill = FalloutSkillBook.Skill(_nativePluginStack!, item.FormKey);
        float Now() => skill is { } value ? _nativeReferences!.PlayerValue!(value) : 0;
        var before = Now();
        _nativeOpeningStageDriver!.UseAid(item.FormKey);
        return $"{item.FormKey} skill={skill} from={before} to={Now()}";
    }

    /// <summary>Sets the clock as a script's SetGameHour would; the sky, the lights and everyone's day follow it.</summary>
    /// <summary>The scene a new game opens with lays its own haze over the eyes and takes it away at its end. A flight skips the scene.</summary>
    /// <summary>Goes on from the save this player has, as "Continue" does, instead of beginning anew.</summary>
    internal void PlayContinue() => _launcherEntry = Presentation.Ui.NativeGodotLauncherEntry.Continue;
    /// <summary>Asks for a save; true once it is written.</summary>
    internal bool PlaySaved(bool ask)
    {
        if (ask) _nativeOpeningStageDriver!.RequestWorldSave();
        return !_nativeOpeningStageDriver!.WorldSaveRequested;
    }
    internal string? PlaySaveHeld => _nativeOpeningStageDriver!.WorldSaveHeldBy;
    internal void ClearEyes()
    {
        // Fallout 3's birth goes on by its own clock and would lay the haze down again, and Doc Mitchell asks for a name in the middle of anything.
        foreach (var birth in _nativePluginStack!.EffectiveRecords("QUST").Where(quest => quest.ReadSubrecords().Any(field => field.Signature == "EDID" && System.Text.Encoding.ASCII.GetString(field.Data.Span).TrimEnd('\0') is "CG00" or "VCG00" or "VCG01")).ToArray())
            if (_nativeQuestState!.Capture().Any(quest => quest.Quest == birth.FormKey && quest.Running == true))
                GD.Print($"OPENNV_FLIGHT_BIRTH {PlaySay(PlayKey(0x14), $"stopquest {birth.FormKey.ObjectId:x8}")} {PlaySay(PlayKey(0x14), "player.removescriptpackage")} {PlaySay(PlayKey(0x14), "enableplayercontrols")} {PlaySay(PlayKey(0x14), "setinchargen 0")}");
        foreach (var left in _nativeImageSpaceState.Active.ToArray()) _nativeImageSpaceState.Remove(left.Source.Form);
    }
    internal void SetHour(float hour)
    {
        _nativeGameTime!.SetHour(hour);
        _nativeGameTime.AdvanceSimulation(0);
    }

    /// <summary>Moves the player as a script of the game would, through the same queue.</summary>
    internal void StandAt(FalloutFormKey marker) =>
        _nativeReferences!.PlayerMoves.Enqueue(new FalloutPlayerMove(_nativePluginStack!.RuntimeFormKey(0x14), _nativeReferences.GetLinkedRef(marker) ?? marker, 0, 0, 0));
}
