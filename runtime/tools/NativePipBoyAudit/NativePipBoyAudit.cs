using System.Text.Json;
using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Cells;

// Read a real checkpoint into disposable owners. Never writes that checkpoint.
public partial class NativePipBoyAudit : Node
{
    public override async void _Ready()
    {
        var exitCode = 0;
        var inputOnly = OS.GetCmdlineUserArgs().SequenceEqual(new[] { "--input-lifetime" });
        var catalogOnly = OS.GetCmdlineUserArgs() is ["--radio-catalog", _];
        var damageOnly = OS.GetCmdlineUserArgs() is ["--weapon-damage", _];
        try
        {
            if (OS.GetCmdlineUserArgs() is ["--radio-catalog", var data]) InspectRadioCatalog(data);
            else if (OS.GetCmdlineUserArgs() is ["--weapon-damage", var weapons]) InspectWeaponDamage(weapons);
            else if (inputOnly) await ExerciseNativePointerCancellation();
            else
            {
                await ExerciseOwnedPages();
                await ExerciseNativePointerCancellation();
            }
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            exitCode = 1;
        }
        try
        {
            RuntimeLiveContentSource.Clear();
            // Page changes queue old controls for deletion. Let them leave the tree
            // and release the completed audit's managed resource wrappers while
            // Godot's native object registry is still alive.
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            GC.Collect();
            GC.WaitForPendingFinalizers();
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        catch (Exception error)
        {
            GD.PushError("OPENNV_PIPBOY_AUDIT_CLEANUP_FAILED " + error);
            exitCode = 1;
        }
        if (exitCode == 0)
            GD.Print(catalogOnly ? "OPENNV_RADIO_CATALOG_COMPLETE playback=unverified" :
                damageOnly ? "OPENNV_WEAPON_DAMAGE_PASS" :
                inputOnly ? "OPENNV_NATIVE_PIPBOY_INPUT_LIFETIME_AUDIT_PASS cleanup=complete recording=off" :
                "OPENNV_NATIVE_PIPBOY_AUDIT_PASS source-menus=true saved-items-quests-markers=true pointer-cancellation=true cleanup=complete recording=off visual-and-input-acceptance=separate");
        GetTree().Quit(exitCode);
    }

    private async Task ExerciseOwnedPages()
    {
        NativeOwnedPipBoyMenu? menu = null;
        try
        {
            var cropped = NativeUiImage.Sample(new(0, 0, 123.25f, 133.4f), new(0, 0, 128, 128), 145, Vector2.Zero)!.Value;
            if (!cropped.Source.Size.IsEqualApprox(new(85, 92))) throw new InvalidOperationException("Zoomed status art was stretched instead of cropped.");
            var shifted = NativeUiImage.Sample(new(10, 20, 60, 40), new(100, 200, 128, 128), 200, new(20, 10))!.Value;
            if (!shifted.Source.Position.IsEqualApprox(new(110, 205)) || !shifted.Source.Size.IsEqualApprox(new(30, 20)))
                throw new InvalidOperationException("Atlas crop/zoom lost source coordinates.");
            var stretched = NativeUiImage.Sample(new(0, 0, 400, 200), new(0, 0, 128, 64), -1, Vector2.Zero)!.Value;
            if (stretched.Source.Size != new Vector2(128, 64) || NativeUiImage.Sample(new(0, 0, 1, 1), new(0, 0, 1, 1), 0, Vector2.Zero) is not null)
                throw new InvalidOperationException("Explicit UI stretch/hide semantics failed.");
            var args = OS.GetCmdlineUserArgs();
            if (args.Length is < 2 or > 3 || args.Length == 3 && args[2] is not (RuntimeLiveContentSource.Fallout3Game or RuntimeLiveContentSource.FalloutNewVegasGame))
                throw new ArgumentException("Expected owned Data, a native campaign checkpoint and an optional game.");
            RuntimeLiveContentSource.Configure(args[0], args.Length == 3 ? args[2] : RuntimeLiveContentSource.FalloutNewVegasGame);
            var content = RuntimeLiveContentSource.Current!;
            var badgeImage = new XElement("image", new XAttribute("name", "badge"));
            var badgeNumber = new XElement("text", new XAttribute("name", "requirement"));
            var badgeTree = new NativeOwnedMenuTree(new XElement("menu", badgeImage, badgeNumber));
            NativeOwnedPipBoyMenu.BindWeaponSkillBadge(badgeTree, badgeImage, badgeNumber,
                new(41, 25, FalloutWeaponSkillBadge.IconFor(41)));
            if (badgeTree.Number(badgeImage, "visible") != 1 || badgeTree.String(badgeNumber) != "25")
                throw new InvalidDataException("Known source weapon skill badge was not admitted.");
            NativeOwnedPipBoyMenu.BindWeaponSkillBadge(badgeTree, badgeImage, badgeNumber, new(36, 30, null));
            if (badgeImage.Element("filename")?.Value != "" || badgeTree.Number(badgeImage, "visible") != 0 ||
                badgeTree.Number(badgeNumber, "visible") != 1 || badgeTree.String(badgeNumber) != "30")
                throw new InvalidDataException("Native null weapon skill icon retained prior art or hid its independent number.");

            var originalMenu = FalloutMenuXml.Read(content, "menus/main/hud_main_menu.xml");
            var expectedMenu = originalMenu.ToString();
            originalMenu.RemoveNodes();
            if (FalloutMenuXml.Read(content, "menus/main/hud_main_menu.xml").ToString() != expectedMenu)
                throw new InvalidDataException("One menu mutated the retained source declaration.");
            var firstArt = NativeOwnedMediaLoader.LoadTexture("textures/interface/icons/misc/glow_cursor.dds");
            var secondArt = NativeOwnedMediaLoader.LoadTexture("textures/interface/icons/misc/glow_cursor.dds");
            if (!ReferenceEquals(firstArt, secondArt))
                throw new InvalidDataException("Repeated UI art rebuilt its native texture.");
            var fontSettings = FalloutInstallationSettings.Read(content);
            if (!ReferenceEquals(NativeBitmapFontAsset.Read(fontSettings, 2), NativeBitmapFontAsset.Read(fontSettings, 2)))
                throw new InvalidDataException("Repeated UI font rebuilt its native atlas.");
            var childRoot = System.Xml.Linq.XElement.Parse("<menu name='Probe'><image name='divider'><alpha><copy src='child()' trait='alpha'/></alpha><rect name='meter'><alpha>123</alpha></rect></image></menu>");
            var numericRoot = System.Xml.Linq.XElement.Parse("<menu name='NumericProbe'><user2/><text name='mid'><string><copy src='NumericProbe' trait='user2'/><div>2</div></string></text></menu>");
            var numericTree = new NativeOwnedMenuTree(numericRoot);
            numericTree.Bind(numericRoot, "user2", 1001);
            if (numericTree.String(numericRoot.Element("text")!) != "500" || numericTree.String(numericRoot, "user2") != "1001")
                throw new InvalidDataException("Numeric string arithmetic/copy lost its actual bound trait or native integer conversion.");
            var childTree = new NativeOwnedMenuTree(childRoot);
            if (childTree.Number(childRoot.Element("image")!, "alpha") != 123)
                throw new InvalidDataException("Unnamed child reference did not resolve its unique named tile.");
            using var records = FalloutPluginStack.Load(content.PluginSources);
            var sourceMarkers = await Task.Run(() => FalloutWorldMap.SourceMarkers(records));
            if (!ReferenceEquals(sourceMarkers, FalloutWorldMap.SourceMarkers(records)))
                throw new InvalidDataException("Prepared map declarations were rebuilt on the UI thread.");
            var saved = JsonSerializer.Deserialize<FalloutNativeCampaignState>(File.ReadAllText(args[1]))!;
            using var references = new FalloutReferenceWorld(records);
            references.Restore(saved.References!);
            references.RestoreActorOverrides(saved.ActorOverrides);
            var inventory = new FalloutPlayerInventory();
            var items = FalloutCampaignInventoryResolver.Resolve(records, saved.Inventory.Select(item =>
                new FalloutCampaignInventoryRequest(item.RuntimeFormId, item.EditorId, item.RecordType, item.Count)).ToArray(), null);
            inventory.Restore(items, saved.EquippedRuntimeFormIds.ToArray(), saved.InventoryRandomState);
            var quests = new FalloutQuestState(records);
            quests.Restore(saved.Quests!);
            var state = new FalloutPipBoyState(records, inventory);
            state.SetOpen(true);
            var values = saved.PlayerActorValues is { } valueSnapshot ? new FalloutPlayerActorValues(records, valueSnapshot) :
                new FalloutPlayerActorValues(records, legacy: saved.Special);
            var globals = FalloutGlobalState.Read(records);
            if (saved.Globals is { } globalSnapshot) globals.Restore(globalSnapshot);
            var playerSource = FalloutNativeRaceSexResolver.Resolve(records).Player;
            var skillsOwner = new FalloutPlayerSkills(records, () => values.BaseSpecial,
                name => saved.TagSkills.Any(skill => FalloutPlayerSkills.SkillName(records, skill).Equals(name, StringComparison.OrdinalIgnoreCase)),
                () => saved.Traits, globals, inventory, playerSource,
                () => records.RuntimeFormKey(saved.Character.RaceRuntimeFormId),
                () => saved.Scripts?.Session?.Hardcore ?? false,
                () => references.AcquiredPerks(records.RuntimeFormKey(0x14)), values);
            values.BindConstantModifiers(skillsOwner.Modifiers);
            skillsOwner.HealthPercentage = () => saved.Vitals!.ExactHitPoints / saved.Vitals!.MaximumHitPoints;
            var mapSource = FalloutPipBoyMapSource.Resolve(records, references, saved.ActiveCell,
                new(saved.PlayerPosition[0] / .0142875f, -saved.PlayerPosition[2] / .0142875f, saved.PlayerPosition[1] / .0142875f));
            menu = new NativeOwnedPipBoyMenu(records, state, inventory, quests, references, () => saved.Vitals!, () => saved.Special,
                saved.PlayerName, FalloutNativeTagSkillResolver.ResolveSkills(records), saved.TagSkills, saved.Traits,
                mapSource.World, new(mapSource.Position.X, mapSource.Position.Y, mapSource.Position.Z), 0, actorValue: skillsOwner.Value)
            {
                InventoryHardcore = () => saved.Scripts?.Session?.Hardcore ?? false,
                InventoryCarryCapacity = () => FalloutPlayerPerkNumericEffects.Apply(22, skillsOwner.Value("CarryWeight"),
                    skillsOwner.PerkEntries, skillsOwner.AbilityCondition),
                ActiveEffects = () => saved.Ingestibles ?? new FalloutIngestiblesSnapshot([]),
                LocalMap = color => new NativeOwnedLocalMap(GetViewport().World3D,
                    new(saved.PlayerPosition[0], saved.PlayerPosition[1], saved.PlayerPosition[2]), color, 0,
                    OpenNV.Runtime.RuntimeCoordinator.ReadNativeLocalMapSource(records, references, saved.ActiveCell,
                        new(saved.PlayerPosition[0] / .0142875f, -saved.PlayerPosition[2] / .0142875f, saved.PlayerPosition[1] / .0142875f), .0142875f), new())
            };
            AddChild(menu);
            var failures = new List<string>();
            var selections = new[] { (FalloutPipBoyPage.Stats, 0), (FalloutPipBoyPage.Stats, 1),
                (FalloutPipBoyPage.Stats, 2), (FalloutPipBoyPage.Stats, 3), (FalloutPipBoyPage.Stats, 4),
                (FalloutPipBoyPage.Items, 0), (FalloutPipBoyPage.Items, 1), (FalloutPipBoyPage.Items, 2),
                (FalloutPipBoyPage.Items, 3), (FalloutPipBoyPage.Items, 4), (FalloutPipBoyPage.Data, 1), (FalloutPipBoyPage.Data, 2),
                (FalloutPipBoyPage.Data, 3), (FalloutPipBoyPage.Data, 0) };
            foreach (var (page, index) in selections)
            {
                menu.Select(page, index);
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                if (menu.Error is { } error)
                {
                    failures.Add($"{page}/{index}: {error}");
                    continue;
                }
                var children = menu.GetChildren();
                var buttons = children.OfType<BaseButton>().Where(button => button.Visible).ToArray();
                if (buttons.Any(button => button.Size.X <= 0 || button.Size.Y <= 0)) failures.Add($"{page}/{index}: empty button target");
                GD.Print($"OPENNV_PIPBOY_PAGE_BOUND {page}/{index} buttons={buttons.Length} refreshMs={JsonSerializer.SerializeToElement(menu.State).GetProperty("refreshMilliseconds").GetDouble():F3}");
            }
            menu.Select(FalloutPipBoyPage.Stats, 0);
            foreach (var status in new[] { "RAD" })
            {
                menu.GetChildren().OfType<NativeBitmapMenuButton>().Single(button => button.Text == status).EmitSignal(BaseButton.SignalName.Pressed);
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                if (menu.Error is { } statusError) failures.Add($"Stats/{status}: {statusError}");
            }
            menu.GetChildren().OfType<NativeBitmapMenuButton>().Single(button => button.Text == "EFF").EmitSignal(BaseButton.SignalName.Pressed);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            if (menu.Error != "EFF source list completeness requires its ability/equipment/ingestible/poison visibility owner.")
                failures.Add("Stats/EFF did not retain its explicit source-list completeness boundary.");
            GD.Print("OPENNV_PIPBOY_EFF_UNBOUND source-list-completeness");
            menu.GetChildren().OfType<NativeBitmapMenuButton>().Single(button => button.Text == "CND").EmitSignal(BaseButton.SignalName.Pressed);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            if (menu.Error is { } conditionError) failures.Add("Stats/CND: " + conditionError);
            if (failures.Count != 0) throw new InvalidOperationException(string.Join("\n", failures));
            await ExerciseNavigation(menu, records, inventory);
            await ExerciseNoteRemoval(menu, records, references, state, inventory);
        }
        finally
        {
            if (IsInstanceValid(menu)) menu!.Free();
            menu?.Dispose();
        }
    }
}
