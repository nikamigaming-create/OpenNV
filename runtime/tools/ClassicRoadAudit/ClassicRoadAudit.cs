using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Starts a campaign, walks out of the first map on foot, crosses the world map and meets whoever is there or arrives.
/// Changes between the original pictures and the models on the way and checks that nothing moves by it.
/// Arguments: install, campaign, New Vegas data, folder for a few pictures, town to walk to, number of legs.
/// </summary>
public sealed partial class ClassicRoadAudit : Node
{
    public override async void _Ready()
    {
        var temporary = Path.Combine(Path.GetTempPath(), "opennv-classic-road-" + Guid.NewGuid().ToString("N"));
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length != 6) throw new ArgumentException("Provide install, campaign, New Vegas Data, output folder, town and legs.");
            Directory.CreateDirectory(temporary);
            Directory.CreateDirectory(args[3]);
            var campaign = args[1];
            var save = Path.Combine(temporary, "campaign.json");
            IFalloutClassicOwnedSource Source() => campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(args[0]) : Fo2NativeOwnedSource.LoadInstall(args[0]);
            var config = ProjectSettings.GlobalizePath("res://config/");
            JsonElement Rules(string name) => JsonDocument.Parse(File.ReadAllBytes(Path.Combine(config, name))).RootElement;
            using (var source = Source()) using (var catalog = new ClassicMapCatalog(source, campaign))
            {
                var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out var _))[0];
                var begun = ClassicPlayerSession.Begin(catalog, new(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId, premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null),
                    ClassicRetailRandomContract.Parse(Rules(campaign == "fallout-1" ? "classic-retail-random-fo1-v1.json" : "classic-retail-random-fo2-1.02-v1.json")),
                    combatContracts: campaign == "fallout-1" ? null : new(ClassicSkillContract.Parse(Rules("classic-skill-fo2-1.02-v1.json"))));
                // The second game opens inside a trial; its first way out into the world is past the bridge.
                if (campaign == "fallout-2")
                {
                    var bridge = catalog.Load("maps/arbridge.map").Map;
                    begun.ChangeLevel("maps/arbridge.map", bridge.EnteringElevation, bridge.EnteringTile, bridge.EnteringRotation);
                }
                begun.Save(save);
            }
            var browser = new ClassicWorldBrowser { ShowsFilms = false };
            AddChild(browser);
            browser.Configure(Source(), save, args[2] == "-" ? null : args[2], campaign);
            async Task Frames(int frames)
            {
                for (var frame = 0; frame < frames; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
            async Task Until(Func<bool> done, int frames, string what)
            {
                for (var frame = 0; frame < frames; frame++)
                {
                    if (done()) return;
                    await Frames(1);
                }
                throw new InvalidOperationException(what);
            }
            void Press(Key key)
            {
                foreach (var pressed in new[] { true, false }) GetViewport().PushInput(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = pressed }, true);
            }
            // Some keys are read as held down.
            async Task Hold(Key key)
            {
                foreach (var pressed in new[] { true, false })
                {
                    Input.ParseInputEvent(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = pressed });
                    await Frames(2);
                }
            }
            var shots = 0;
            async Task Shot(string name)
            {
                if (DisplayServer.GetName() == "headless") return;
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                using var picture = GetViewport().GetTexture().GetImage();
                picture.SaveJpg(Path.Combine(args[3], $"{++shots:00}-{name}.jpg"), .85f);
            }
            T? Shown<T>() where T : Node => FindChildren("*", "", true, false).OfType<T>().FirstOrDefault(row => !row.IsQueuedForDeletion());
            await Frames(6);
            if (browser.PlayerController is null)
            {
                var resume = FindChild("ClassicContinue", true, false) as Button ?? throw new InvalidOperationException("Continue is absent.");
                if (resume.Disabled) throw new InvalidOperationException("The new campaign cannot be continued.");
                resume.EmitSignal(BaseButton.SignalName.Pressed);
            }
            await Until(() => browser.PlayerController is not null, 600, "The campaign did not open.");
            await Frames(40);
            ClassicPlayerSession Player() => browser.PlayerController?.Player ?? throw new InvalidOperationException("Nobody is playing.");
            // Both looks of everything on the map stand where they stood after a change and back, and the player never notices.
            async Task Switch(string when)
            {
                var world = Shown<ClassicWorldPreview>()!;
                var player = Player();
                Dictionary<ulong, Transform3D> Places() => world.FindChildren("*", "Node3D", true, false).OfType<Node3D>().Where(node => node.HasMeta("source_serial") && node.GetMeta("source_serial").AsInt32() is var serial && serial >= 0 &&
                    player.Level.Objects.TopLevelObjects.Any(row => row.Serial == serial && row.Prototype.ObjectType != 1)).ToDictionary(node => node.GetInstanceId(), node => node.GlobalTransform);
                var tile = player.Tile;
                var focus = world.Camera.GlobalTransform;
                var models = world.ShowModels;
                var before = Places();
                var goal = player.Moving;
                await Hold(Key.F4);
                if (world.ShowModels == models) throw new InvalidOperationException($"The view did not change {when}.");
                await Shot(when + (models ? "-pictures" : "-models"));
                var changed = Places();
                await Hold(Key.F4);
                if (world.ShowModels != models) throw new InvalidOperationException($"The view did not change back {when}.");
                var after = Places();
                var moved = before.Count(row => !after.TryGetValue(row.Key, out var place) || !place.IsEqualApprox(row.Value) || changed.TryGetValue(row.Key, out var between) && !between.IsEqualApprox(row.Value));
                if (moved != 0 || !goal && (player.Tile != tile || !world.Camera.GlobalTransform.IsEqualApprox(focus))) throw new InvalidOperationException($"Changing the view {when} moved {moved} things.");
                GD.Print($"OPENNV_CLASSIC_ROAD_VIEW when={when} things={before.Count} moved=0 walking={goal}->{player.Moving}");
            }
            // Whoever attacks on the way is fought off, one swing or shot after another.
            async Task Fight(ClassicPlayerSession player)
            {
                for (var frame = 0; frame < 12000 && player.HitPoints > 0 && (player.Combat.Active == true || player.Combat.Phase != ClassicCombatPhase.Exploration); frame++)
                {
                    if (frame % 12 == 0 && player.Combat.Phase == ClassicCombatPhase.PlayerTurn && player.Combat.PendingStrike is null && !player.Moving)
                    {
                        var points = player.Combat.PlayerActionPoints;
                        var foe = player.Combat.Members.Where(row => row.Handle != ClassicCombatEncounter.PlayerHandle && player.Combat.IsLivingTarget(row.Handle - 1)).Select(row => row.Handle - 1)
                            .OrderBy(serial => ClassicHexGrid.Distance(player.Tile, player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial).Tile)).FirstOrDefault(-1);
                        if (foe >= 0) try { player.Combat.RequestPlayerAttack(foe); } catch (InvalidOperationException) { }
                        if (player.Combat.Phase == ClassicCombatPhase.PlayerTurn && player.Combat.PendingStrike is null && player.Combat.PlayerActionPoints == points) Press(Key.Space);
                    }
                    await Frames(1);
                }
            }
            await Shot("start");
            await Switch("standing");
            var clock = Player().Doors.CurrentGameTime ?? 0;
            for (var leg = 0; leg < int.Parse(args[5]); leg++)
            {
                var player = Player();
                var from = player.MapPath;
                for (var step = 0; step < 6 && Shown<ClassicWorldTravelScreen>() is null; step++)
                {
                    var exits = player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == player.Elevation && (row.Flags & 1) == 0 && Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype) &&
                        row.InstanceValues is [ClassicMapCatalog.WorldExitIndex or ClassicMapCatalog.TownExitIndex, ..]).Select(row => row.Tile).ToHashSet();
                    var way = exits.Select(tile => ClassicHexGrid.Path(player.Tile, tile, player.Walkable)).Where(path => path.Length != 0).MinBy(path => path.Length)
                        ?? throw new InvalidOperationException($"No way on foot out of {from} from {player.Tile}; exits {exits.Count}.");
                    await Fight(player);
                    if (player.HitPoints <= 0) break;
                    if (!player.RequestMove(way[^1])) throw new InvalidOperationException("The walk out was refused: " + player.Status);
                    await Frames(20);
                    if (player.Moving) await Switch("walking");
                    for (var frame = 0; frame < 3000 && player.Moving && player.Combat.Active != true && Shown<ClassicWorldTravelScreen>() is null; frame++) await Frames(1);
                    await Frames(10);
                    if (player.HitPoints <= 0)
                    {
                        GD.Print($"OPENNV_CLASSIC_ROAD_DIED on={from}");
                        GetTree().Quit();
                        return;
                    }
                }
                await Until(() => Shown<ClassicWorldTravelScreen>() is not null, 60, $"The edge of {from} did not open the world map: {player.Status}");
                await Frames(20);
                await Shot("map");
                var stops = player.WorldDestinations();
                var wanted = Math.Max(0, Array.FindIndex(stops, row => row.Area.Contains(args[4], StringComparison.OrdinalIgnoreCase)));
                var out_ = player.WorldPosition;
                for (var step = 0; step < wanted; step++)
                {
                    Press(Key.Down);
                    await Frames(2);
                }
                Press(Key.Enter);
                await Frames(25);
                await Shot("leaving");
                await Frames(25);
                await Until(() => Shown<ClassicWorldDrive>() is not null, 1500, "The walk over the map was not shown.");
                await Frames(70);
                await Shot("road");
                await Until(() => player.MapPath != from || Shown<ClassicChoiceScreen>() is not null, 6000, "The journey did not end.");
                if (Shown<ClassicChoiceScreen>() is not null)
                {
                    await Frames(5);
                    await Shot("asked");
                    Press(Key.Enter);
                    await Until(() => player.MapPath != from, 1200, "Those met were never reached.");
                }
                await Until(() => browser.PlayerController is not null && Shown<ClassicWorldPreview>() is not null, 1200, "The new place did not open.");
                await Frames(50);
                player = Player();
                await Shot("there");
                await Switch("arrived");
                GD.Print($"OPENNV_CLASSIC_ROAD_LEG {leg} from={from} at={out_} to={player.MapPath} at={player.WorldPosition} people={player.Level.Residents.Count} drawn={Shown<ClassicWorldPreview>()!.FindChildren("*", "Node3D", true, false).Count(node => node.HasMeta("source_serial"))} days={((player.Doors.CurrentGameTime ?? 0) - clock) / 864000.0:f1} fight={player.Combat.Active}");
            }
            GD.Print("OPENNV_CLASSIC_ROAD_PASS");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
        finally
        {
            if (Directory.Exists(temporary)) Directory.Delete(temporary, true);
        }
    }
}
