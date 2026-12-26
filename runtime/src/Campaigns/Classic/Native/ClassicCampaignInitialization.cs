using System.Buffers.Binary;
using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicInitialItem(ClassicItemOrigin Origin, Fallout1NativeMapObject Object, ClassicItemLocation Location);
internal sealed record ClassicCampaignInitialization(string Identity, string Map, string? Program, int? Light,
    ClassicIntMapStartOverride? Arrival, IReadOnlyList<ClassicInitialItem> Items, ClassicIntProcedureState? ScriptState)
{
    internal string? PreviousIdentity { get; init; }
    internal IReadOnlyDictionary<string, int> ExternalVariables { get; init; } = new Dictionary<string, int>();
    internal IReadOnlyDictionary<string, string> ExternalOwners { get; init; } = new Dictionary<string, string>();
    /// <summary>Runs the actual campaign entry program, with no prepared program or item list.</summary>
    internal static ClassicCampaignInitialization Execute(ClassicMapCatalog catalog, ClassicCharacterDraft choice, ClassicRetailRandomContract? randomContract)
    {
        var firstGame = catalog.Campaign == "fallout-1";
        if (!firstGame && catalog.Campaign != "fallout-2") throw new NotSupportedException("This campaign still requires its own source initialization contract.");
        if (!firstGame && randomContract is null) throw new NotSupportedException("FO2 initialization requires its source random owner.");
        randomContract?.RequireCampaign(catalog.Campaign);
        var level = catalog.Load(catalog.StartingMap);
        if (level.Map.MapScriptIndex == 0)
            return new(ClassicPremadeReader.Hash(Encoding.UTF8.GetBytes(level.Sha256)), level.Path, null, null, null, [], null);
        var names = Fallout1NativeLists.Read(catalog.Read("scripts/scripts.lst", out _));
        var index = level.Map.MapScriptIndex - 1;
        if (index < 0 || index >= names.Count) throw new InvalidDataException("Campaign entry script is outside scripts.lst.");
        var path = ClassicMapCatalog.Canonical("scripts/" + names[index]);
        var bytes = catalog.Read(path, out _);
        var program = ClassicNativeIntReader.Read(bytes, path);
        var globalsBytes = catalog.Read("data/vault13.gam", out _);
        var globals = Variables(globalsBytes, "GAME_GLOBAL_VARS");
        var mapBytes = catalog.Read(level.Path, out _);
        var mapVariables = MapVariables(mapBytes);
        var random = randomContract is null ? null : ClassicRetailRandomLifecycle.ResetForNewGame(
            ClassicRetailRandomLifecycle.Initialize(0, randomContract), randomContract);
        var state = new ClassicIntProcedureState(new Dictionary<int, int>(), new Dictionary<int, int>(), new Dictionary<int, int>(), mapVariables, globals, [], random);
        var factory = new ItemFactory(catalog, level, firstGame);
        const int dude = int.MaxValue;
        const int mapController = int.MaxValue - 1;
        var world = ClassicIntWorldObjectState.Empty with
        {
            Objects = new Dictionary<int, ClassicIntWorldObject> { [dude] = new(dude, 0x01000000, level.Map.EnteringTile, level.Map.EnteringElevation, true) },
        };
        if (firstGame) world = world with
        {
            Objects = new Dictionary<int, ClassicIntWorldObject>(world.Objects)
            { [mapController] = new(mapController, -1, 1, 0, false) },
        };
        // Stock FO2 starts with 302400 decisecond ticks (08:24), in July.
        // A running game clock and modded start-date overrides remain separate owners.
        var stats = ClassicStartingStats.From(choice.Character);
        var special = firstGame ? ClassicFo1StartingSkills.Special(choice.Character, 721) : stats.Special;
        var critterStats = Enumerable.Range(0, 7).ToDictionary(stat => (dude, stat), stat => special[stat]);
        critterStats[(dude, 34)] = choice.Character.Female ? 1 : 0;
        var context = new ClassicIntExpressionContext(state.ProgramVariables, state.LocalVariables, state.ScriptLocalVariables,
            state.MapVariables, state.GlobalVariables, dude, 0, null, null, critterStats,
            new Dictionary<(int, int), int> { [(14, 0)] = 1 }, new Dictionary<int, int>(), new Dictionary<(int, int), int>(),
            new Dictionary<string, int>(), 302400, 824, 7, factory, CurrentMapIndex: level.Map.MapIndex);
        if (firstGame)
        {
            var firstRun = (BinaryPrimitives.ReadInt32BigEndian(mapBytes.AsSpan(40)) & 1) == 0 ? 1 : 0;
            var skills = ClassicFo1StartingSkills.Resolve(choice.Character, 721, ClassicSkillDifficulty.Normal);
            context = context with
            {
                SelfObject = mapController,
                ScriptAction = 15,
                FixedParameter = firstRun,
                GameTime = 264600,
                GameTimeHour = 721,
                Month = 12,
                MetaruleValues = new Dictionary<(int, int), int> { [(14, 0)] = firstRun },
                Skills = Enumerable.Range(0, 18).ToDictionary(skill => (dude, skill), skill => skills[skill]),
                Traits = Enumerable.Range(0, 16).ToDictionary(trait => (2, dude, trait), trait => choice.Character.Traits.Contains(trait) ? 1 : 0),
            };
        }
        var result = ClassicIntEvents.Execute(program, catalog.Campaign, 15, state, context, world, randomContract, 100000,
            initializeModule: true);
        // No partially applied event: reached effects without an owner keep
        // the campaign entry closed, including messages, timers and actors.
        if (result.MessageEffects.Count != 0 || result.SoundEffects.Count != 0 || result.WorldObjects.Doors.Count != 0 ||
            result.WorldObjects.Movements.Count != 0 || result.WorldObjects.TraitAssignments.Count != 0 ||
            result.WorldObjects.AttackRequests.Count != 0 || result.WorldObjects.Timers.Pending.Count != 0 ||
            result.WorldObjects.DialogueSystemEntered || result.WorldObjects.DialogueStart is not null ||
            result.WorldObjects.ScriptOverrides || result.State.ValueStack.Count != 0 ||
            result.WorldObjects.Objects[dude] != world.Objects[dude])
            throw new NotSupportedException($"Campaign entry reached unbound world effects: {path}:map entry.");
        state = result.State;
        world = result.WorldObjects;
        // Preserve existing source/result save identities: module opcodes
        // were previously decoded without inclusion in event counts.
        var executed = result.ExecutedInstructions - result.ModuleInitializationInstructions;
        context = context with { ExternalVariables = result.ExternalVariables, ExternalOwners = result.ExternalOwners };
        if (world.Inventory.Any(row => row.OwnerHandle != dude) ||
            (!firstGame && world.CreatedObjects.Count != world.Inventory.Count) ||
            (firstGame && world.Objects.Keys.Any(handle => handle != dude && handle != mapController && world.Inventory.All(row => row.ObjectHandle != handle))) ||
            world.Inventory.Select(row => row.ObjectHandle).Distinct().Count() != world.Inventory.Count)
            throw new NotSupportedException("Campaign entry created world objects or non-player inventories requiring their runtime owner.");
        var items = world.Inventory.Select(entry => factory.Item(entry.ObjectHandle, entry.Quantity,
            firstGame ? world.ItemInstances[entry.ObjectHandle] : null)).ToArray();
        string IdentityFor(ClassicIntProcedureState entryState) => ClassicPremadeReader.Hash(JsonSerializer.SerializeToUtf8Bytes(new
        {
            level.Path,
            level.Sha256,
            script = path,
            scriptSha256 = ClassicPremadeReader.Hash(bytes),
            globalsSha256 = ClassicPremadeReader.Hash(globalsBytes),
            state = entryState,
            world = world.Save(),
            executed,
            creations = factory.Requests,
        }));
        // Older saves include the old process mixer in their entry hash. New game
        // always resets the shuffle using the explicit seed. Only reconstruct the
        // obsolete book-keeping for hash comparison, never for a gameplay roll.
        string? previousIdentity = null;
        if (state.RandomState is { } current)
        {
            if (firstGame && current.Events.Count == 2)
                previousIdentity = IdentityFor(state with { RandomState = null });
            else if (!firstGame && current.Phase == ClassicRetailRandomLifecyclePhase.NewGameReset)
            {
                const uint previousMixer = unchecked(2531011U * 214013U + 2531011U);
                var previous = current with { SeedState = current.SeedState with { MixerState = previousMixer } };
                previousIdentity = IdentityFor(state with { RandomState = previous });
            }
        }
        return new(IdentityFor(state), level.Path, path, world.LightLevel, world.MapStartOverride, items, state)
        { ExternalVariables = context.ExternalVariables, ExternalOwners = context.ExternalOwners!, PreviousIdentity = previousIdentity };
    }

    internal static Dictionary<int, int> Variables(byte[] bytes, string section) =>
        Declared(bytes, section).Select((variable, index) => (variable.Start, index)).ToDictionary(row => row.index, row => row.Start);

    /// <summary>Position of a named variable, so its number always follows the installed game.</summary>
    internal static int VariableIndex(byte[] bytes, string section, string name)
    {
        var index = Array.FindIndex(Declared(bytes, section), variable => variable.Name == name || variable.Name == "GVAR_" + name);
        return index >= 0 ? index : throw new InvalidDataException("GAM has no variable named " + name + ".");
    }

    /// <summary>The variables a section declares, in their order, with the values they start with.</summary>
    internal static (string Name, int Start)[] Declared(byte[] bytes, string section)
    {
        var result = new List<(string, int)>();
        var active = false;
        var found = false;
        foreach (var line in Encoding.Latin1.GetString(bytes).Replace("\r", "", StringComparison.Ordinal).Split('\n'))
        {
            var text = line.Split("//", 2)[0].Trim();
            if (text.Length == 0 || text.StartsWith(';')) continue;
            if (text.EndsWith(':'))
            {
                active = text[..^1] == section;
                found |= active;
                continue;
            }
            if (!active) continue;
            var match = Regex.Match(text, @"^([A-Za-z_][A-Za-z_0-9]*)\s*:=\s*(-?\d+)\s*;?\s*$", RegexOptions.CultureInvariant);
            if (!match.Success) throw new InvalidDataException("Unsupported GAM variable declaration: " + text);
            result.Add((match.Groups[1].Value, int.Parse(match.Groups[2].Value, CultureInfo.InvariantCulture)));
        }
        return found ? [.. result] : throw new InvalidDataException("GAM has no " + section + " section.");
    }

    internal static Dictionary<int, int> MapVariables(byte[] bytes)
    {
        var count = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(0x30));
        if (count < 0 || count > (bytes.Length - 0xec) / 4) throw new InvalidDataException("MAP global variable extent is invalid.");
        return Enumerable.Range(0, count).ToDictionary(index => index, index => BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(0xec + index * 4)));
    }

    internal sealed class ItemFactory(ClassicMapCatalog catalog, ClassicMapLevel level, bool bindInstances, ClassicItemDefinitions? definitions = null) : IClassicIntObjectFactory
    {
        private readonly Dictionary<int, ClassicIntObjectCreationRequest> _requests = [];
        private readonly ClassicItemDefinitions _definitions = definitions ?? new(catalog);
        internal IReadOnlyDictionary<int, ClassicIntObjectCreationRequest> Requests => _requests;
        /// <summary>Told about every item whose own program nobody runs yet.</summary>
        internal Action<int>? Scripted { get; init; }
        public int Create(ClassicIntObjectCreationRequest request)
        {
            var definition = _definitions.Read(request.Source.Pid);
            if (request.Source.ScriptId != -1 || definition.Script != -1) Scripted?.Invoke(request.Source.Pid);
            var handle = checked(_requests.Count + 1);
            _requests.Add(handle, request);
            return handle;
        }
        public ClassicIntItemInstance? DescribeItem(int handle)
        {
            if (!bindInstances) return null;
            var item = Item(handle, 1).Object;
            var definition = _definitions.Read(item.Pid);
            var data = new int[8];
            for (var index = 0; index < item.InstanceValues.Count; index++) data[4 + index] = item.InstanceValues[index];
            var flags = item.Flags & 0xb0001818;
            foreach (var flag in new uint[] { 0x8000, 0x10000, 0x20000, 0x40000, 0x80000, 0x4000 })
                if ((item.Flags & flag) != 0)
                {
                    flags |= flag;
                    break;
                }
            return new(item.Pid, -1, flags, definition.Subtype, data, definition.Ammo?.PackSize ?? 0);
        }
        internal ClassicInitialItem Item(int handle, int quantity, ClassicIntItemInstance? instance = null)
        {
            if (quantity <= 0) throw new InvalidDataException("Created source item has invalid quantity.");
            var request = _requests[handle];
            var creation = request.Source;
            var prototype = Fallout1NativeObjectGraphReader.ResolvePrototype(catalog, creation.Pid);
            var bytes = catalog.Read(prototype.LogicalPath!, out _);
            var definition = _definitions.Read(creation.Pid);
            int[] values = definition.Subtype switch
            {
                3 => [definition.Weapon!.Capacity, definition.Weapon.AmmoPid],
                4 => [definition.Ammo!.PackSize],
                5 => [definition.Misc!.Charges],
                6 => [definition.KeyCode!.Value],
                _ => [],
            };
            if (instance is not null)
                values = values.Select((_, index) => instance.Data[4 + index]).ToArray();
            var serial = -handle;
            var origin = new ClassicItemOrigin(level.Path, level.Sha256, serial, creation.Pid);
            var placed = new Fallout1NativeMapObject(serial, request.InstructionOffset, "source-INT-created", -handle,
                instance is null ? creation.Tile : -1, 0, 0, 0, 0, prototype.Fid!.Value, instance?.Flags ?? BinaryPrimitives.ReadUInt32BigEndian(bytes.AsSpan(20)),
                creation.Elevation, creation.Pid, uint.MaxValue, 0, 0, values, 0, prototype, [], quantity,
                BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(12)), BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(16)));
            return new(origin, placed, ClassicItemLocation.Player);
        }
    }
}
