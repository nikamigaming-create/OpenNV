using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Fallout2.CharacterStart;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Campaigns.NewVegas.Opening;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation.CharacterCreation;
using OpenNV.Runtime.Presentation.Ui;

namespace OpenNV.Runtime.Tools;

public sealed partial class ClassicCharacterAudit : Node
{
    public override async void _Ready()
    {
        var temporary = Path.Combine(Path.GetTempPath(), "opennv-character-audit-" + Guid.NewGuid().ToString("N"));
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length is not (3 or 4) && args is not [_, _, _, "--views", _]) throw new ArgumentException("Provide classic install, New Vegas Data, campaign and optionally a private capture directory.");
            var campaign = args[2];
            var save = Path.Combine(temporary, "campaign.json");
            Func<string, byte[]> read;
            string profile;
            IDisposable? disposable = null;
            if (campaign == "fallout-1")
            {
                var source = Fallout1OwnedContentSource.LoadInstall(args[0]);
                read = path => source.Read(path).Bytes;
                profile = source.ProfileId;
            }
            else if (campaign == "fallout-2")
            {
                var source = Fo2NativeOwnedSource.LoadInstall(args[0]);
                disposable = source;
                read = path => source.Read(path, out _);
                profile = source.ProfileId;
            }
            else throw new ArgumentException("Expected a classic campaign.");
            using var lifetime = disposable;
            var premades = ClassicPremadeReader.Load(campaign, read);
            foreach (var premade in premades)
                GD.Print($"OPENNV_CLASSIC_PREMADE id={premade.Id} name={premade.Character.Name} sex={premade.Character.Female} age={premade.Character.Age} special={string.Join(',', premade.Character.Special)} tags={string.Join(',', premade.Character.TaggedSkills)} skillBonuses={string.Join(',', premade.Character.SkillBonuses)} source={premade.GcdSha256}");
            var checkViews = args.Length >= 4 && args[3] == "--views";
            if (DisplayServer.GetName() == "headless" && !checkViews)
            {
                GetTree().Quit();
                return;
            }
            ClassicWorldBrowser BuildBrowser(bool firstPerson)
            {
                var browser = new ClassicWorldBrowser { ShowsFilms = false };
                AddChild(browser);
                IFalloutClassicOwnedSource source = campaign == "fallout-1"
                    ? Fallout1OwnedContentSource.LoadInstall(args[0]) : Fo2NativeOwnedSource.LoadInstall(args[0]);
                browser.Configure(source, save, args[1] == "-" ? null : args[1], campaign, System.Environment.GetEnvironmentVariable("OPENNV_TEST_FO3_ROOT"), firstPerson: firstPerson);
                return browser;
            }
            var session = checkViews ? BuildBrowser(true) : null;
            if (session is null && campaign == "fallout-1")
            {
                var browser = new ClassicWorldBrowser { ShowsFilms = false };
                AddChild(browser);
                browser.Configure(Fallout1OwnedContentSource.LoadInstall(args[0]), save, args[1]);
            }
            else if (session is null)
            {
                var host = new Fo2CharacterStartHost();
                host.Configure(args[0], save, args[1]);
                AddChild(host);
            }
            async Task Settle()
            {
                for (var frame = 0; frame < 6; frame++)
                    if (checkViews) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    else await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            }
            void Click(Control control)
            {
                var point = control.GetGlobalRect().GetCenter();
                if (!control.IsVisibleInTree() || !GetViewport().GetVisibleRect().HasPoint(point))
                    throw new InvalidOperationException($"Control {control.Name} is outside the visible viewport at {point}.");
                GetViewport().PushInput(new InputEventMouseMotion { Position = point, GlobalPosition = point }, true);
                foreach (var pressed in new[] { true, false }) GetViewport().PushInput(new InputEventMouseButton
                { Position = point, GlobalPosition = point, ButtonIndex = MouseButton.Left, Pressed = pressed }, true);
            }
            void Key(Godot.Key key)
            {
                foreach (var pressed in new[] { true, false }) GetViewport().PushInput(new InputEventKey
                { Keycode = key, PhysicalKeycode = key, Pressed = pressed }, true);
            }
            Button Button(string name) => GetTree().Root.FindChild(name, true, false) as Button ?? throw new InvalidOperationException($"Missing {name} button.");
            ClassicCharacterPicker Picker() => GetTree().Root.FindChild("ClassicCharacterPicker", true, false) as ClassicCharacterPicker ?? throw new InvalidOperationException("Mouse input did not open the classic character picker.");
            async Task Capture(string suffix)
            {
                if (checkViews ? args.Length != 5 || suffix == "-original-picker" : args.Length != 4) return;
                await Settle();
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                Directory.CreateDirectory(args[^1]);
                using var image = GetViewport().GetTexture().GetImage();
                if (image.SavePng(Path.Combine(args[^1], campaign + suffix + ".png")) != Error.Ok) throw new IOException("Character capture failed.");
            }
            await Settle();
            Click(Button("ClassicCharacterSelection"));
            await Settle();
            var picker = Picker();
            for (var index = 0; index < 3; index++)
            {
                if (JsonSerializer.Serialize(picker.Character) != JsonSerializer.Serialize(premades[index].Character)) throw new InvalidOperationException("Picker has wrong source character.");
                if (index != 2)
                {
                    Click(Button("NextCharacter"));
                    await Settle();
                }
            }
            await Capture("-original-picker");
            Click(Button("SaveCharacterChoice"));
            await Settle();
            if (GetTree().Paused || File.Exists(save)) throw new InvalidOperationException("Selecting a character changed progression or left the world paused.");
            var saved = ClassicCharacterDraft.Read(save + ".character.json", campaign, profile, premades);
            if (saved?.PremadeId != "diplomat") throw new InvalidOperationException("The selected premade did not persist.");
            if (session is not null)
            {
                Click(Button("ClassicEnterWorld"));
                await Settle();
                var controller = session.PlayerController ?? throw new InvalidOperationException("Begin did not enter a world.");
                var stream = controller.Player.CampaignRandom ?? throw new InvalidOperationException("Classic campaign random stream is missing.");
                var scriptFailures = controller.Player.Actors.Failures.ToArray();
                GD.Print($"OPENNV_CLASSIC_OPENING_SCRIPTS campaign={campaign} rolls={stream.Events.Count(row => row.Value.HasValue)} failures={scriptFailures.Length} first={scriptFailures.FirstOrDefault()}");
                var player = controller.Player;
                var start = player.Tile;
                var camera = GetViewport().GetCamera3D() as ClassicWorldCamera;
                if (camera is not { FirstPerson: true }) throw new InvalidOperationException("Missing first-person view.");
                await Capture("-eye");
                var target = ClassicHexGrid.Neighbors(start).First(player.Walkable.Contains);
                var heading = Fo1HexMath.Center(target) - Fo1HexMath.Center(start);
                var yaw = Mathf.Atan2(-heading.X, -heading.Z);
                GetViewport().PushInput(new InputEventMouseMotion
                {
                    Position = GetViewport().GetVisibleRect().Size / 2,
                    ButtonMask = MouseButtonMask.Right,
                    Relative = new((camera.Rotation.Y - yaw) / 0.005f, 0)
                }, true);
                await Settle();
                Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = Godot.Key.W, Keycode = Godot.Key.W, Pressed = true });
                try
                {
                    for (var frame = 0; frame < 12 && !player.Moving; frame++)
                        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                }
                finally { Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = Godot.Key.W, Keycode = Godot.Key.W }); }
                for (var frame = 0; frame < 240 && player.Moving; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                if (player.Tile != target || player.Moving || camera.Position.DistanceTo(controller.PlayerPosition + Vector3.Up * camera.SubjectHeight * 0.9f) > 0.001f)
                    throw new InvalidOperationException($"Eye or step mismatch {start} -> {player.Tile}, expected {target}, state={player.Status}.");
                Key(Godot.Key.F5);
                await Settle();
                RemoveChild(session);
                session.Free();
                await Settle();
                var restored = BuildBrowser(false);
                await Settle();
                if (restored.PlayerController is null)
                {
                    Click(Button("ClassicContinue"));
                    await Settle();
                }
                if (restored.PlayerController?.Player.Tile != target || GetViewport().GetCamera3D() is not ClassicWorldCamera { FirstPerson: false })
                    throw new InvalidOperationException("Hex Continue did not reconstruct the saved first-person step.");
                await Capture("-hex");
                RemoveChild(restored);
                restored.Free();
                await Settle();
                if (restored.PlayerController.Player.CampaignRandom?.Phase != OpenNV.Runtime.Campaigns.Classic.ClassicRetailRandomLifecyclePhase.LoadReset)
                    throw new InvalidOperationException("Continue did not restore a new source random epoch.");
                GD.Print($"OPENNV_CLASSIC_VIEW_PASS campaign={campaign} start={start} arrived={target} saved=true hexContinue=true");
                GetTree().Quit();
                return;
            }
            Click(Button("ClassicCharacterSelection"));
            await Settle();
            picker = Picker();
            if (picker.Character.Name != premades[2].Character.Name) throw new InvalidOperationException("The saved premade did not reopen.");
            if (campaign == "fallout-1")
            {
                Click(Button("PreviousCharacter"));
                await Settle();
            }
            Click(Button("CustomCharacter"));
            await Settle();
            var name = picker.FindChild("ClassicCharacterName", true, false) as LineEdit ?? throw new InvalidOperationException("Custom name control is missing.");
            name.GrabFocus();
            name.SelectAll();
            foreach (var character in "Avery") GetViewport().PushInput(new InputEventKey { Unicode = character, Pressed = true }, true);
            await Settle();
            if (picker.Character.Name != "Avery") throw new InvalidOperationException("Ordinary character-name editing failed.");
            Click(Button("EditCharacterAppearance"));
            await Settle();
            var entry = GetTree().Root.FindChild("NativeRaceSexEntry", true, false) as RuntimeNativeRaceSexEntry ?? throw new InvalidOperationException("Custom picker did not open Reflectron.");
            entry.SelectPage(12);
            Key(Godot.Key.Left);
            await Settle();
            var approved = JsonSerializer.Serialize(entry.Creation.Selection);
            entry.SelectPage(3);
            var done = entry.FindChild("RSM_next_button", true, false) as BaseButton ?? throw new InvalidOperationException("Done is absent.");
            done.GrabFocus();
            Key(Godot.Key.Enter);
            await Settle();
            var confirmation = entry.GetChildren().OfType<NativeOwnedMessageMenu>().Single();
            confirmation.GetChildren().OfType<NativeBitmapMenuButton>().Last().GrabFocus();
            Key(Godot.Key.Enter);
            await Settle();
            if (JsonSerializer.Serialize(picker.Appearance?.Character) != approved || picker.Portrait is null)
                throw new InvalidOperationException("Approved face did not enter the classic picker unchanged.");
            var mode = campaign == "fallout-1" ? ClassicPortraitMode.Illustrated : ClassicPortraitMode.Live3D;
            if (picker.PortraitMode != mode) throw new InvalidOperationException("Campaign portrait policy differs.");
            if (campaign == "fallout-1")
            {
                var actor = picker.Portrait.Actor.GetInstanceId();
                Click(Button("CharacterEnvision"));
                await Settle();
                if (picker.PortraitMode != ClassicPortraitMode.Live3D || picker.Portrait.Actor.GetInstanceId() != actor || JsonSerializer.Serialize(picker.Appearance!.Character) != approved)
                    throw new InvalidOperationException("Envision replaced the approved character.");
                Click(Button("CharacterEnvision"));
                await Settle();
            }
            await Capture("-custom-picker");
            Click(Button("SaveCharacterChoice"));
            await Settle();
            saved = ClassicCharacterDraft.Read(save + ".character.json", campaign, profile, premades);
            if (saved?.PremadeId is not null || saved?.Character.Name != "Avery" || JsonSerializer.Serialize(saved?.Appearance?.Character) != approved)
                throw new InvalidOperationException("Custom selection did not preserve the approved appearance.");
            if (saved is null) throw new InvalidOperationException("Custom selection was not written.");
            try
            {
                saved.Validate(campaign == "fallout-1" ? "fallout-2" : "fallout-1", profile, premades);
                throw new InvalidOperationException("Cross-campaign choice was admitted.");
            }
            catch (InvalidDataException) { }
            Click(Button("ClassicCharacterSelection"));
            await Settle();
            picker = Picker();
            if (JsonSerializer.Serialize(picker.Appearance?.Character) != approved || picker.Portrait is null || picker.PortraitMode != mode)
                throw new InvalidOperationException("Cold picker reconstruction changed the approved character.");
            Click(Button("BackToWorld"));
            await Settle();
            if (GetTree().Paused || File.Exists(save)) throw new InvalidOperationException("Picker left the world paused or wrote a gameplay save.");
            GD.Print($"OPENNV_CLASSIC_CHARACTER_AUDIT_PASS campaign={campaign} premades=3 sourceChoiceSaved=true customPickerFaceExact=true sameActorEnvision=true coldRestoreExact=true campaignIsolation=true ordinaryInput=true campaignProgression=false");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
        finally
        {
            var parent = Path.GetFullPath(Path.GetTempPath()).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
            if (!Path.GetFullPath(temporary).StartsWith(parent, StringComparison.OrdinalIgnoreCase)) throw new IOException("Character audit cleanup escaped its directory.");
            if (Directory.Exists(temporary)) Directory.Delete(temporary, recursive: true);
        }
    }
}
