using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>How the people of some pictures are put together. With KnownOnly that goes for those known by name, and the rest are creatures.</summary>
internal sealed record ClassicHumanBinding(string[] ArtBases, bool Female, string Outfit, uint FaceDonor, string Remaining, string? HairColor = null,
    float ShoulderWidth = 1, float WaistWidth = 1, ClassicPropPalette[]? Palette = null,
    string? Idle = null, string? Station = null, string? Helmet = null, bool VaryResidents = false,
    string? Cast = null, string[]? Races = null, string[]? Outfits = null, float Scale = 1, int? Rest = null,
    ClassicBuild? Build = null, bool KnownOnly = false);
internal sealed record ClassicPremadeFace(string Campaign, string Id, uint FaceDonor);
/// <summary>What is worn on the fist or kept in the palm has no Pose: the body stands as the empty-handed do. At (millimetres) and Turn (degrees)
/// lay the model in the hand, whose X runs to the knuckles, Y to the thumb side and Z out of its back. Curl closes the fingers, 1 being a fist, and Size fits the model to them.
/// Other is the model on the left hand. Covers is for what is worn over the hand and hides it.</summary>
internal sealed record ClassicHeldItem(int Pid, int WeaponAnimation, string Model, string? Pose, string Socket, string? Grip = null,
    float[]? At = null, float[]? Turn = null, float Curl = 1, string? Other = null, float Size = 1, bool Covers = false);
internal sealed record ClassicHumanRecipe(string Schema, ClassicHumanBinding[] Bindings, ClassicPremadeFace[] Premades, ClassicHeldItem[]? HeldItems = null,
    Dictionary<string, ClassicBodyPose>? Poses = null, ClassicBodyAction[]? Actions = null, Dictionary<string, ClassicOwnOutfit>? OwnOutfits = null);

/// <summary>Appearance donors only. No donor NPC inventory, stats, AI or reference enters the classic world.</summary>
internal sealed partial class ClassicOwnedHumanoids(RuntimeLiveContentSource source, Func<string, Node3D?>? own = null) : IDisposable
{
    private readonly FalloutPluginStack _records = FalloutPluginStack.Load(source.PluginSources);
    private readonly ClassicHumanRecipe _recipe = JsonSerializer.Deserialize<ClassicHumanRecipe>(
        Godot.FileAccess.GetFileAsString("res://config/classic-humanoids-v1.json"))
        ?? throw new InvalidDataException("Classic humanoid recipes are absent.");

    private ClassicCast? _cast;
    private ClassicLikeness? _likeness;
    private readonly Dictionary<string, FalloutFormKey> _garments = new(StringComparer.OrdinalIgnoreCase);
    internal ClassicCast Cast => _cast ??= new(_records, source.StackId);
    private FalloutFormKey Garment(string name) { lock (_garments) return _garments.TryGetValue(name, out var known) ? known : _garments[name] = FalloutDialogueTopic.Find(_records, "ARMO", name).FormKey; }

    /// <summary>Clothes by name: what we made ourselves, and the owned garments under and beside it.</summary>
    private (ClassicOwnOutfit[] Ours, FalloutFormKey[] Owned) Wardrobe(string[] clothes)
    {
        ClassicOwnOutfit? Ours(string name) => _recipe.OwnOutfits?.GetValueOrDefault(name);
        var owned = clothes.Select(name => Ours(name) is { } own ? own.Over : name).OfType<string>().Distinct();
        return ([.. clothes.Select(Ours).OfType<ClassicOwnOutfit>()], [.. owned.Select(Garment)]);
    }

    /// <summary>The owned weapon for what someone carries. Scripts and pictures can arm a person without a marked item; then the usual one of that hold is shown.</summary>
    internal ClassicHeldItem? Weapon(Fallout1NativeMapObject placed, int hold)
    {
        var items = placed.Inventory.Where(item => item.Prototype.ObjectType == 0 && item.Prototype.Subtype == 3).ToArray();
        return (from item in items orderby (item.Flags & 0x03000000) != 0 descending select HeldRow(item.Pid, hold, true)).FirstOrDefault(row => row is not null) ?? HeldRow(-1, hold, false);
    }
    private ClassicHeldItem? HeldRow(int pid, int hold, bool exact) =>
        _recipe.HeldItems?.FirstOrDefault(row => row.Pid == pid && row.WeaponAnimation == hold) ?? (exact || hold == 0 ? null : _recipe.HeldItems?.FirstOrDefault(row => row.WeaponAnimation == hold));

    internal ClassicPlayerBody? Create(string artPath, Func<string, Node3D> remains, ClassicCharacterDraft? choice = null, Fallout1NativeMapObject? placed = null, ClassicInventoryEntry? equipped = null, HashSet<uint>? taken = null, ClassicIdentity? who = null)
    {
        if (_recipe.Schema != "opennv-classic-humanoids/v1") throw new InvalidDataException("Unsupported humanoid recipe.");
        var name = Path.GetFileNameWithoutExtension(artPath.Replace('\\', '/'));
        var binding = _recipe.Bindings.SingleOrDefault(row => row.ArtBases.Any(prefix => name.Length == prefix.Length + 2 && name.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)));
        if (binding is null || binding.KnownOnly && who?.Person?.Face is null) return null;
        // The dead lie as their picture says and have let go of what they held.
        var rest = binding.Rest ?? (placed is null ? 0 : (int)((placed.Fid >> 16) & 0xff));
        ClassicHeldItem? held = null;
        var emptyHanded = name.EndsWith("aa", StringComparison.OrdinalIgnoreCase);
        if (emptyHanded && rest < 20 && binding.Station is null)
        {
            // The original draws gloves, knuckledusters and things to throw as empty hands. The item in use says what is in them.
            var inUse = equipped is { Definition.Weapon.Animation: 0 } ? equipped.Object.Pid : placed?.Inventory.FirstOrDefault(item => (item.Flags & 0x03000000) != 0 && item.Prototype is { ObjectType: 0, Subtype: 3 })?.Pid;
            if (inUse is { } pid) held = HeldRow(pid, 0, true);
        }
        else if (!emptyHanded && rest < 20 && binding.Station is null)
        {
            if (equipped is { Definition.Weapon: { } weapon }) held = HeldRow(equipped.Object.Pid, (int)weapon.Animation, false);
            else if (placed is null) return null;
            else if ((int)((placed.Fid >> 12) & 0xf) is > 0 and var hold) held = Weapon(placed, hold);
        }
        // Whoever is known by name looks like themselves, whatever picture they were given. Many different people are drawn with one picture:
        // who they are hangs on their identity alone, so another weapon, a walk, or coming to the place in a different order must not change it.
        // Some women were given a man's picture. Their record says who they are.
        var person = choice is null && who?.Person is { Face: not null } known ? known : null;
        var look = placed is not null && choice is null && person is null && (binding.VaryResidents || who is not null && who.Female != binding.Female)
            ? Cast.Look(binding, who?.Number ?? (placed.ObjectId < 0 ? placed.Serial : placed.ObjectId), who?.Female, taken) : null;
        var female = person?.Female ?? look?.Female ?? binding.Female; var face = person?.Face ?? look?.Face.ObjectId ?? _recipe.Premades.SingleOrDefault(row => row.Campaign == choice?.Campaign && row.Id == choice?.PremadeId)?.FaceDonor ?? binding.FaceDonor;
        var faceKey = new FalloutFormKey("FalloutNV.esm", face);
        FalloutActorAppearanceState? state = null;
        if (choice?.Appearance is { } approved)
        {
            if (approved.AppearanceStackId != source.StackId) throw new InvalidDataException("Custom face belongs to another owned appearance stack.");
            var contract = FalloutNativeRaceSexResolver.Resolve(_records);
            FalloutNativeRaceSexResolver.Validate(contract, approved.Character);
            faceKey = contract.Player;
            state = FalloutNativeCharacterCreation.ActorState(_records, faceKey, approved.Character);
        }
        // A helmet that belongs to the picture would hide a known face, so the known say themselves what they have on their heads.
        string[] clothes = person is not null ? person.Wears ?? [binding.Outfit]
            : binding.Helmet is { } helmet ? [look?.Outfit ?? binding.Outfit, helmet] : [look?.Outfit ?? binding.Outfit];
        var (ours, armor) = Wardrobe(clothes);
        var appearance = person is not null ? (_likeness ??= new(source, _records)).Resolve(person, armor)
            : FalloutNpcAppearanceResolver.Resolve(_records, faceKey, equippedArmor: armor, appearanceState: state);
        if (choice?.Appearance is null && person is null && look is null && binding.HairColor is { } sourceHair)
        {
            var rgb = Convert.FromHexString(sourceHair);
            if (rgb.Length != 3) throw new InvalidDataException("Classic hair colour must contain three RGB bytes.");
            appearance = appearance with { HairColorBytes = [rgb[0], rgb[1], rgb[2], 0] };
        }
        if (look is not null) appearance = WithNaturalHair(appearance);
        if (appearance.Female != female || choice is not null && appearance.Female != choice.Character.Female)
            throw new InvalidDataException("Classic source sex differs from its appearance donor.");
        var body = new ClassicPlayerBody { Name = "ClassicHumanoidAnalog" };
        try
        {
            body.Configure(source, _records, appearance, person?.Palette ?? binding.Palette, binding.Idle, ours, person?.Glows, person?.Paint);
            if (binding.Station is not null)
            {
                if (binding.Idle is null || placed is null) throw new InvalidDataException("Station requires an actor and seated pose.");
                body.SetMeta("station_model", binding.Station);
            }
            if (choice?.Appearance is null) body.ConfigureShape(person?.Shoulders ?? look?.Shoulders ?? binding.ShoulderWidth, person?.Waist ?? look?.Waist ?? binding.WaistWidth, binding.Build);
            if (held is not null) body.BindHeldItem(source, held, own);
            body.ConfigureActions(_recipe.Actions ?? [], _recipe.Poses ?? [], remains, rest);
            body.Scale = Vector3.One * binding.Scale * (person?.Height ?? look?.Height ?? 1); body.SetMeta("source_art", artPath); body.SetMeta("presentation", "owned-3D-analog; likeness-in-progress");
            body.SetMeta("donor_face", faceKey.ToString()); body.SetMeta("donor_outfit", armor[0].ToString());
            if (armor.Length > 1) body.SetMeta("donor_helmet", armor[1].ToString());
            if (who is not null) body.SetMeta("classic_who", who.Key);
            body.SetMeta("remaining_likeness", binding.Remaining);
            if (choice is not null) body.SetMeta("classic_identity", JsonSerializer.Serialize(choice));
            if (placed is not null) body.SetMeta("classic_inventory", JsonSerializer.Serialize(placed.Inventory));
            return body;
        }
        catch { body.Free(); throw; }
    }

    /// <summary>Somebody no record names. Who they look like hangs on their number alone.</summary>
    internal ClassicPlayerBody Stranger(ClassicHumanBinding binding, int number, HashSet<uint> taken)
    {
        var look = Cast.Look(binding, number, taken: taken);
        var (ours, owned) = Wardrobe([look.Outfit]);
        var body = new ClassicPlayerBody { Name = "Stranger" };
        try
        {
            body.Configure(source, _records, WithNaturalHair(FalloutNpcAppearanceResolver.Resolve(_records, look.Face, equippedArmor: owned)), ours: ours);
            body.ConfigureShape(look.Shoulders, look.Waist);
            body.Scale = Vector3.One * look.Height;
            return body;
        }
        catch { body.Free(); throw; }
    }

    /// <summary>Dyes that glow were meant for one person in one place, not for whoever borrows the face.</summary>
    private static FalloutNpcAppearance WithNaturalHair(FalloutNpcAppearance appearance)
    {
        if (appearance.HairColorBytes is not { Length: >= 3 } dye) return appearance;
        Color.Color8(dye[0], dye[1], dye[2]).ToHsv(out var hue, out var strength, out var bright);
        if (strength <= .66f || bright <= .45f) return appearance;
        var shade = Color.FromHsv(hue is > .13f and < .95f ? .09f : hue, .5f, Math.Min(bright, .62f));
        return appearance with { HairColorBytes = [(byte)shade.R8, (byte)shade.G8, (byte)shade.B8, 0] };
    }

    public void Dispose() => _records.Dispose();
}
