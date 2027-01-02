extern alias Native;
using Godot;
using Native::OpenNV.Runtime;
using Native::OpenNV.Runtime.Content;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using Native::OpenNV.Runtime.Gameplay.State;
using Native::OpenNV.Runtime.Presentation.Rendering;
using Native::OpenNV.Runtime.World.Actors;
using Native::OpenNV.Runtime.World.Cells;

public partial class Atlas
{
    // Actor physics and animation use metres. The map itself is in cells.
    private const float Units = .0142875f;
    private float mapScale = 1;
    private Node3D? population;
    private FalloutReferenceWorld? state;
    private FalloutPluginStack? records;
    private FalloutGameTime? clock;
    private FalloutQuestState? quests;
    private FalloutGlobalState? globals;
    private readonly Dictionary<FalloutFormKey, RuntimeNativeNpc> residents = [];
    private readonly Dictionary<FalloutFormKey, FalloutCellScene> scenes = [];
    private readonly HashSet<FalloutFormKey> attempted = [];
    private readonly Dictionary<FalloutFormKey, Vector3> origins = [];
    private readonly HashSet<FalloutFormKey> walking = [];
    private bool testing;
    private bool scheduling;
    private readonly Dictionary<FalloutFormKey, (FalloutFormKey? Package, string? Error)> lastPackages = [];
    private readonly HashSet<FalloutFormKey> changing = [];
    private readonly HashSet<FalloutFormKey> failedProcedures = [];

    private void SampleSchedules()
    {
        // Allow movement and package transitions to run between the same one-hour
        // advances exposed by T. This samples a day, not a full-day simulation.
        if (ticks % 120 != 0) return;
        foreach (var (id, actor) in residents)
        {
            var issue = actor.AiError ?? actor.AnimationError ?? actor.Combat?.Error;
            if (issue != null) failedProcedures.Add(id);
            if (lastPackages.TryGetValue(id, out var last))
            {
                if (last == (actor.CurrentPackage, issue)) continue;
                if (last.Package != actor.CurrentPackage && last.Error == null && issue == null) changing.Add(id);
            }
            lastPackages[id] = (actor.CurrentPackage, issue);
            GD.Print("Schedule " + System.Text.Json.JsonSerializer.Serialize(new
            {
                hour = clock!.Hour,
                reference = id.ToString(),
                person = sightNames[actor],
                package = actor.CurrentPackage?.ToString(),
                problem = issue,
                walking = actor.Combat?.PackageMoving == true,
                clip = actor.Combat?.PackageAnimationSelection?.Path
            }));
        }
        if (ticks < 25 * 120)
        {
            clock!.AdvanceFastTravel(1);
            return;
        }
        GD.Print($"Schedule samples=25 residents={residents.Count} walking={walking.Count} changing={changing.Count} divergent={failedProcedures.Count}");
        GetTree().Quit(residents.Count == 0 ? 1 : 0);
    }
    private bool hardcore, inspectClothing;
    private readonly Dictionary<Node3D, string> sightNames = [];
    private FalloutFormKey? subject;
    private Label? status;

    private double reportAfter;

    private void CycleResident()
    {
        if (citizens.Count > 0)
        {
            var active = citizens.Where(c => c.Root.Visible).ToList();
            if (active.Count == 0) return;
            if (roaming) SetRoaming(false);
            int i = following == null ? active.FindIndex(c => c.Moving) : active.IndexOf(following) + 1;
            following = active[Math.Max(0, i) % active.Count];
            Follow();
            return;
        }
        if (island.Count > 0)
        {
            if (roaming) SetRoaming(false);
            watchingIsland = watchingIsland < 0 ? Math.Max(0, island.FindIndex(w => w.Moving)) : (watchingIsland + 1) % island.Count;
            Follow();
            return;
        }
        if (residents.Count == 0) return;
        if (roaming) SetRoaming(false);
        var ids = residents.Keys.Where(id => residents[id].Visible).ToList();
        if (ids.Count == 0) return;
        int index = subject is { } previous ? ids.IndexOf(previous) + 1 : ids.FindIndex(id => residents[id].Combat?.PackageMoving == true);
        subject = ids[Math.Max(0, index) % ids.Count];

        Follow();
    }

    private void Follow()
    {
        if (watchingIsland >= 0 || following != null)
        {
            float units = following == null ? 8192 : 4096;
            var at = (following?.Root ?? island[watchingIsland].Root).GlobalPosition + Vector3.Up * (62f / units);
            camera.Near = .0001f;
            camera.Far = .5f;
            camera.Fov = 40;
            camera.LookAtFromPosition(at + new Vector3(Mathf.Cos(yaw), .38f, Mathf.Sin(yaw)) * (205f / units * zoom), at);
            caption.Modulate = Colors.Transparent;
            return;
        }
        if (subject is not { } id || !residents.TryGetValue(id, out var actor)) return;
        var target = actor.GlobalPosition + Vector3.Up;
        var offset = new Vector3(Mathf.Cos(yaw), .65f, Mathf.Sin(yaw)) * (4 * zoom);
        camera.Near = .04f;
        camera.Far = 400;
        camera.Fov = 40;
        camera.LookAtFromPosition(target + offset, target);
        caption.Modulate = Colors.Transparent;
    }

    private void EndFollow()
    {
        subject = null;
        watchingIsland = -1;
        following = null;
        camera.Fov = 19;
    }

    private void UpdateStatus(double delta)
    {
        if (clock == null || status == null) return;
        reportAfter -= delta;
        if (reportAfter > 0) return;
        reportAfter = .25;
        string time = TimeSpan.FromHours(clock.Hour).ToString(@"hh\:mm");
        string detail = $"Residents {residents.Count}     N  Follow      T  Advance one hour";
        if (subject is { } id && residents.TryGetValue(id, out var actor))
        {
            var active = actor.AiError ?? actor.AnimationError ?? actor.Combat?.Error;
            string activity = active != null ? "Unsupported procedure" :
                actor.Combat?.PackageMoving == true ? "Walking" : "Stationary";
            detail = $"{id}     {activity}     {actor.CurrentPackage}     N  Next     Esc  Orbit";
        }
        status.Text = $"{time}     {detail}";
        status.Visible = caption.Visible && !menu.Visible;
    }
    private int ticks;

    private void LoadInstallation(string master, string[] args)
    {
        string name = Path.GetFileName(master);
        if (name is not ("FalloutNV.esm" or "Fallout3.esm")) return;
        string root = Directory.GetParent(Path.GetDirectoryName(Path.GetFullPath(master))!)!.FullName;
        bool nv = name == "FalloutNV.esm";
        hardcore = args.Contains("--hardcore");
        inspectClothing = args.Contains("--clothing");
        string? expansion = args.SingleOrDefault(a => a.StartsWith("--plugin="))?[9..];
        var layers = args.Where(a => a.StartsWith("--content=")).Select(a => Path.GetFullPath(a[10..])).ToList();
        var order = new List<string> { name };
        if (expansion != null)
        {
            expansion = Path.GetFullPath(expansion);
            layers.Add(Path.GetDirectoryName(expansion)!);
            order.AddRange(FalloutPlugin.ReadMasterNames(expansion).Where(p => !p.Equals(name, StringComparison.OrdinalIgnoreCase)));
            order.Add(Path.GetFileName(expansion));
        }
        // A selected loose-file fix must win over loose copies in the plugin folder.
        // The plugin itself still has to resolve to the explicitly requested file.
        layers.AddRange(args.Where(a => a.StartsWith("--overlay=")).Select(a => Path.GetFullPath(a[10..])));
        RuntimeLiveContentSource.Configure(root, nv ? RuntimeLiveContentSource.FalloutNewVegasGame :
            RuntimeLiveContentSource.Fallout3Game, layers, order,
            settings: expansion == null ? null : [new("General", "bLoadFaceGenHeadEGTFiles", "1")],
            includeImplicitPlugins: false);
        var selected = RuntimeLiveContentSource.Current!;
        if (expansion != null && !selected.PluginSources.Any(p => p.AbsolutePath.Equals(expansion, StringComparison.OrdinalIgnoreCase)))
            throw new InvalidDataException("Requested expansion was shadowed by another plugin");
        records = FalloutPluginStack.Load(selected.PluginSources);
        GD.Print($"Native source {records.Plugins.Count} plugins, {records.EffectiveRecordCount} winning records");
    }

    private void BeginResidents(string master)
    {
        if (records == null) return;
        string root = Directory.GetParent(Path.GetDirectoryName(Path.GetFullPath(master))!)!.FullName;
        bool nv = Path.GetFileName(master).Equals("FalloutNV.esm", StringComparison.OrdinalIgnoreCase);
        if (current != null)
            current.Diffuse[0] = FalloutLandscapeTransportResolver.ReadDefaultTexture(
                FalloutInstallationSettings.Read(RuntimeLiveContentSource.Current!)).DiffusePath;
        state = new FalloutReferenceWorld(records);
        state.BindHardcore(() => hardcore);
        globals = FalloutGlobalState.Read(records);
        quests = new FalloutQuestState(records);
        clock = new FalloutGameTime(globals, FalloutGameTimeBindings.Read(records),
            FalloutCalendar.Read(Path.Combine(root, nv ? "FalloutNV.exe" : "Fallout3.exe")));
        if (observationHour is { } hour && clock.Hour != hour) clock.AdvanceFastTravel((hour - clock.Hour + 24) % 24);
        mapScale = 4096 * Units;
        Scale = Vector3.One * mapScale;
        population = new Node3D { TopLevel = true };
        AddChild(population);
        status = new Label { Position = new Vector2(24, 0), Modulate = new Color("ecdfbe") };
        status.AddThemeColorOverride("font_shadow_color", Colors.Black);
        status.AddThemeConstantOverride("shadow_offset_y", 2);
        AddChild(status);
        status.SetAnchorsPreset(Control.LayoutPreset.BottomLeft);
        status.Position = new(24, GetViewport().GetVisibleRect().Size.Y - 46);
        GD.Print($"Resident clock {clock.Hour}, time scale {clock.TimeScale}");
    }

    private Transform3D Placement(FalloutPlacedReference reference)
    {
        var p = state!.Placement(reference.FormKey);
        return new(GamebryoCoordinate.ConvertReferenceEuler(new(p.RotationRadians[0], p.RotationRadians[1], p.RotationRadians[2]), reference.Scale),
            GamebryoCoordinate.ConvertVector(new(p.Position[0], p.Position[1], p.Position[2])) * Units);
    }

    private void Admit(Landscape.Placement source)
    {
        if (records == null || state == null || population == null) return;
        var key = records.RuntimeFormKey(source.Reference);
        if (!attempted.Add(key)) return;
        var content = RuntimeLiveContentSource.Current!;
        RuntimeNativeNpc? actor = null;
        try
        {
            var instance = state.Get(key);
            if (!scenes.TryGetValue(instance.Cell, out var cell))
            {
                cell = FalloutCellSceneReader.Read(records, instance.Cell);
                state.LoadCell(cell);
                scenes.Add(instance.Cell, cell);
            }
            if (!state.IsEnabled(key) || records.GetEffective(instance.Base).Signature != "NPC_")
                throw new NotSupportedException("Not an enabled humanoid");
            var placed = cell.References.Single(v => v.FormKey == key);
            var templates = state.InitializeActorTemplates(key, 1, globals!);
            if (templates.Absent) throw new NotSupportedException("Absent leveled actor");
            actor = RuntimeNativeNpc.Create(records, content, placed, Units,
                (appearance, part, nif, geometry) =>
                {
                    var material = NativeNpcMaterial.Resolve(appearance, part, nif, geometry, records, exteriorAmbient, content);
                    if (material is ShaderMaterial { ResourceName: NativeFaceGenMaterial.ResourceIdentity } face)
                        skin.Add(face);
                    return material;
                }, state.EquippedArmor(key, 1, globals), templates,
                state.ActorAppearanceOverride(key), state.FormLists);
            actor.Transform = Placement(placed);
            actor.ConfigureContactShapes(2);
            actor.ResolvePackageTarget = target => residents.GetValueOrDefault(target);
            NativeActorNavigationRoute Route(Vector3 start, Vector3 end, float radius) =>
                RuntimeCoordinator.FindActorRoute(state.TravelNavigation(instance.Cell), Units, start, end, radius);
            var context = new NativeActorCombatContext(() => null,
                () => throw new NotSupportedException("No player in atlas"),
                (_, _) => throw new NotSupportedException("No player combat in atlas"),
                (from, to) => Route(from, to, 0).Points,
                point => chunks.ContainsKey(new(Mathf.FloorToInt(point.X / mapScale), Mathf.FloorToInt(-point.Z / mapScale))),
                () => 1, globals!, .4f, 9.8f, ActivationDistanceMeters: 2.5f, RouteRegion: Route, DialogueBusy: Interviewing);
            actor.Combat = RuntimeNativeActorCombat.Attach(actor, actor.Skeleton, actor.Appearance.SkeletonPath,
                state, instance, records, content, 2, 3, context, true, true);
            actor.ConfigureAi(records, quests!, cell, Placement, () => state.ActorFactions(key), clock, globals, state);
            population.AddChild(actor);
            residents.Add(key, actor);
            origins.Add(key, actor.GlobalPosition);
            var owner = records.GetEffective(placed.Base);
            string caption = System.Text.Encoding.Latin1.GetString(owner.ReadSubrecords().FirstOrDefault(row => row.Signature == "FULL").Data.Span).TrimEnd('\0');
            sightNames.Add(actor, caption.Length > 0 ? caption : key.ToString());
            GD.Print($"Resident {key} {caption} {actor.CurrentPackage} {actor.AiError}");
            if (inspectClothing)
            {
                var outfit = actor.Appearance;
                var equipped = outfit.Models.Where(part => outfit.EquippedArmor.Contains(part.Source))
                    .Select(part => $"{part.Source}={part.ModelPath}");
                GD.Print($"Clothing {key} {caption} worn={string.Join(",", equipped)} hair={Convert.ToHexString(outfit.HairColorBytes)} parts={actor.Parts.Count} blocked={string.Join(",", outfit.Blockers)}");
            }
            actor = null;
        }
        catch (Exception e) when (e is InvalidOperationException or InvalidDataException or NotSupportedException or IOException or ArgumentException or KeyNotFoundException)
        {
            GD.Print($"Resident unsupported {key}: {e.Message}");
        }
        finally { actor?.Free(); }
    }

    public override void _PhysicsProcess(double delta)
    {
        if (!ready) return;
        islandTime += delta;
        foreach (var surface in movingSurfaces) surface.Animate(islandTime);
        if (island.Count > 0)
        {
            foreach (var person in island)
                person.Tick((float)delta, testing || camera.IsPositionInFrustum(person.Root.GlobalPosition + Vector3.Up * .007f));
            if (testing && ++ticks == residentTicks)
            {
                foreach (var person in island) person.Report();
                int count = island.Count(w => w.Walked > 10);
                GD.Print($"Population {island.Count} moved {count}");
                GetTree().Quit(count == 0 ? 1 : 0);
            }
        }
        if (routine != null)
        {
            TickCitizens((float)delta);
            if (checkingSight) TestView(delta);
        }
        foreach (var actor in modern.Values)
            if (actor.Root.IsVisibleInTree()) actor.Advance((float)delta);
        if (clock == null) return;
        state!.ObserveSandboxProcessClock(GetTree().Paused);
        clock.AdvanceSimulation((float)delta);
        RefreshLight();
        ticks++;
        foreach (var (key, actor) in residents)
        {
            var distance = (actor.GlobalPosition - origins[key]).Slide(Vector3.Up).Length();
            if (actor.Combat?.PackageMoving == true && actor.Combat.PackageAnimationSelection != null && distance > .1f && walking.Add(key))
                GD.Print($"Walking {key} package={actor.CurrentPackage} animation={actor.Combat.PackageAnimationSelection} distance={distance}");
        }
        if (scheduling) { SampleSchedules(); return; }
        if (checkingSight) { TestView(delta); return; }
        if (!testing || ticks < 300) return;
        foreach (var (key, actor) in residents)
            GD.Print($"Result {key} {actor.CurrentPackage} {actor.GlobalPosition - origins[key]} ai={actor.AiError} combat={actor.Combat?.Error} animation={actor.AnimationError}");
        GD.Print($"Population {residents.Count} walking {walking.Count} hour {clock.Hour}");
        GetTree().Quit(walking.Count == 0 ? 1 : 0);
    }

    private void TestView(double delta)
    {
        try { Observe((float)delta); } catch (Exception e) { GD.PushError(e.ToString()); ready = false; GetTree().Quit(1); return; }
        if (ticks % 300 == 0 && requestedSubject != null)
            GD.Print($"Sight {ticks} eye={camera.GlobalPosition} actor={requestedSubject.GlobalPosition} land={Floor(requestedSubject.GlobalPosition, 0)}");
        if (ticks < Math.Ceiling(60 * SightTestDuration)) return;
        var seen = (closeShot ? indoorEye.HasValue : watch!.Shown.Count > 0) && CheckInterviewView();
        GD.Print($"Sighted {seen} lines={completedReadings}/{readings.Count}");
        GetTree().Quit(seen && completedReadings == readings.Count ? 0 : 1);
    }

    private void EndResidents()
    {
        if (population == null && records == null) return;
        state?.Dispose();
        records?.Dispose();
        RuntimeLiveContentSource.Clear();
    }
}
