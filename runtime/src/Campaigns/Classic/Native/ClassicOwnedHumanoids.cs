using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

internal sealed record ClassicHumanBinding(string[] ArtBases, bool Female, string Outfit, uint FaceDonor, string Remaining, string? HairColor = null,
    float ShoulderWidth = 1, float WaistWidth = 1, ClassicPropPalette[]? Palette = null,
    string? Idle = null, string? Station = null, string? Helmet = null, bool VaryResidents = false,
    uint[]? Faces = null, float Scale = 1, int? Rest = null);
internal sealed record ClassicPremadeFace(string Campaign, string Id, uint FaceDonor);
internal sealed record ClassicHeldItem(int Pid, int WeaponAnimation, string Model, string Pose, string Socket, string? Grip = null);
internal sealed record ClassicHumanRecipe(string Schema, ClassicHumanBinding[] Bindings, ClassicPremadeFace[] Premades, ClassicHeldItem[]? HeldItems = null,
    uint[]? MaleFaces = null, uint[]? FemaleFaces = null, Dictionary<string, ClassicBodyPose>? Poses = null, ClassicBodyAction[]? Actions = null);

/// <summary>Appearance donors only. No donor NPC inventory, stats, AI or reference enters the classic world.</summary>
internal sealed partial class ClassicOwnedHumanoids(RuntimeLiveContentSource source) : IDisposable
{
    private readonly FalloutPluginStack _records = FalloutPluginStack.Load(source.PluginSources);
    private readonly ClassicHumanRecipe _recipe = JsonSerializer.Deserialize<ClassicHumanRecipe>(
        Godot.FileAccess.GetFileAsString("res://config/classic-humanoids-v1.json"))
        ?? throw new InvalidDataException("Classic humanoid recipes are absent.");

    // Many different people can use the same base FRM. Select only the
    // presentation from stable MAP identity. Changing weapons, moving, or
    // visiting the level in a different order must not change that choice.
    internal static uint ResidentFace(ClassicHumanRecipe recipe, ClassicHumanBinding binding,
        int prototype, int objectId, int serial)
    {
        if (!binding.VaryResidents) return binding.FaceDonor;
        var faces = binding.Faces ?? (binding.Female ? recipe.FemaleFaces : recipe.MaleFaces);
        if (faces is not { Length: > 0 } || faces.Contains(0u) || faces.Distinct().Count() != faces.Length)
            throw new InvalidDataException("Resident appearance requires a nonempty list of distinct face sources.");
        var id = objectId < 0 ? serial : objectId;
        var key = unchecked((uint)prototype * 31u + (uint)id);
        return faces[key % (uint)faces.Length];
    }

    /// <summary>The owned weapon for what someone carries. Scripts and pictures can arm a person without a marked item; then the usual one of that hold is shown.</summary>
    internal ClassicHeldItem? Weapon(Fallout1NativeMapObject placed, int hold)
    {
        var items = placed.Inventory.Where(item => item.Prototype.ObjectType == 0 && item.Prototype.Subtype == 3).ToArray();
        return (from item in items orderby (item.Flags & 0x03000000) != 0 descending select HeldRow(item.Pid, hold, true)).FirstOrDefault(row => row is not null) ?? HeldRow(-1, hold, false);
    }
    private ClassicHeldItem? HeldRow(int pid, int hold, bool exact) =>
        _recipe.HeldItems?.FirstOrDefault(row => row.Pid == pid && row.WeaponAnimation == hold) ?? (exact ? null : _recipe.HeldItems?.FirstOrDefault(row => row.WeaponAnimation == hold));

    internal ClassicPlayerBody? Create(string artPath, Func<string, Node3D> remains, ClassicCharacterDraft? choice = null, Fallout1NativeMapObject? placed = null, ClassicInventoryEntry? equipped = null)
    {
        if (_recipe.Schema != "opennv-classic-humanoids/v1") throw new InvalidDataException("Unsupported humanoid recipe.");
        var name = Path.GetFileNameWithoutExtension(artPath.Replace('\\', '/'));
        var binding = _recipe.Bindings.SingleOrDefault(row => row.ArtBases.Any(prefix => name.Length == prefix.Length + 2 && name.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)));
        if (binding is null) return null;
        // The dead lie as their picture says and have let go of what they held.
        var rest = binding.Rest ?? (placed is null ? 0 : (int)((placed.Fid >> 16) & 0xff));
        ClassicHeldItem? held = null;
        if (!name.EndsWith("aa", StringComparison.OrdinalIgnoreCase) && rest < 20 && binding.Station is null)
        {
            if (equipped is { Definition.Weapon: { } weapon }) held = HeldRow(equipped.Object.Pid, (int)weapon.Animation, false);
            else if (placed is null) return null;
            else if ((int)((placed.Fid >> 12) & 0xf) is > 0 and var hold) held = Weapon(placed, hold);
        }
        var face = placed is not null && choice is null
            ? ResidentFace(_recipe, binding, placed.Pid, placed.ObjectId, placed.Serial)
            : _recipe.Premades.SingleOrDefault(row => row.Campaign == choice?.Campaign && row.Id == choice?.PremadeId)?.FaceDonor ?? binding.FaceDonor;
        var faceKey = new FalloutFormKey("FalloutNV.esm", face);
        var outfit = FalloutDialogueTopic.Find(_records, "ARMO", binding.Outfit);
        FalloutActorAppearanceState? state = null;
        if (choice?.Appearance is { } approved)
        {
            if (approved.AppearanceStackId != source.StackId) throw new InvalidDataException("Custom face belongs to another owned appearance stack.");
            var contract = FalloutNativeRaceSexResolver.Resolve(_records);
            FalloutNativeRaceSexResolver.Validate(contract, approved.Character);
            faceKey = contract.Player;
            state = FalloutNativeCharacterCreation.ActorState(_records, faceKey, approved.Character);
        }
        List<FalloutFormKey> armor = [outfit.FormKey];
        if (binding.Helmet is { } helmet)
            armor.Add(FalloutDialogueTopic.Find(_records, "ARMO", helmet).FormKey);
        var appearance = FalloutNpcAppearanceResolver.Resolve(_records, faceKey, equippedArmor: armor, appearanceState: state);
        if (choice?.Appearance is null && binding.HairColor is { } sourceHair)
        {
            var rgb = Convert.FromHexString(sourceHair);
            if (rgb.Length != 3) throw new InvalidDataException("Classic hair colour must contain three RGB bytes.");
            appearance = appearance with { HairColorBytes = [rgb[0], rgb[1], rgb[2], 0] };
        }
        if (appearance.Female != binding.Female || choice is not null && appearance.Female != choice.Character.Female)
            throw new InvalidDataException("Classic source sex differs from its appearance donor.");
        var body = new ClassicPlayerBody { Name = "ClassicHumanoidAnalog" };
        try
        {
            body.Configure(source, _records, appearance, binding.Palette, binding.Idle);
            if (binding.Station is not null)
            {
                if (binding.Idle is null || placed is null) throw new InvalidDataException("Station requires an actor and seated pose.");
                body.SetMeta("station_model", binding.Station);
            }
            if (choice?.Appearance is null) body.ConfigureShape(binding.ShoulderWidth, binding.WaistWidth);
            if (held is not null) body.BindHeldItem(source, held);
            body.ConfigureActions(_recipe.Actions ?? [], _recipe.Poses ?? [], remains, rest);
            body.Scale = Vector3.One * binding.Scale; body.SetMeta("source_art", artPath); body.SetMeta("presentation", "owned-3D-analog; likeness-in-progress");
            body.SetMeta("donor_face", faceKey.ToString()); body.SetMeta("donor_outfit", outfit.FormKey.ToString());
            if (armor.Count > 1) body.SetMeta("donor_helmet", armor[1].ToString());
            body.SetMeta("remaining_likeness", binding.Remaining);
            if (choice is not null) body.SetMeta("classic_identity", JsonSerializer.Serialize(choice));
            if (placed is not null) body.SetMeta("classic_inventory", JsonSerializer.Serialize(placed.Inventory));
            return body;
        }
        catch { body.Free(); throw; }
    }

    public void Dispose() => _records.Dispose();
}
