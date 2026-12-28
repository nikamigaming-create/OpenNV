using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// How one human looks: everything that is decided before a body is built. Person is set for whoever is known by name and Look
/// for a member of the crowd. Clothes are the names they are dressed by, Owned the garments of the owned game under and beside ours.
/// </summary>
internal sealed record ClassicDressed(ClassicHumanBinding Binding, ClassicPerson? Person, ClassicLook? Look, FalloutFormKey Face,
    FalloutNpcAppearance Appearance, string[] Clothes, ClassicOwnOutfit[] Ours, FalloutFormKey[] Owned, ClassicHeldItem? Held, int Rest)
{
    internal ClassicPropPalette[]? Palette => Person?.Palette ?? Binding.Palette;
    internal float Shoulders => Person?.Shoulders ?? Look?.Shoulders ?? Binding.ShoulderWidth;
    internal float Waist => Person?.Waist ?? Look?.Waist ?? Binding.WaistWidth;
    internal float Scale => Binding.Scale * (Person?.Height ?? Look?.Height ?? 1);
}

/// <summary>
/// Decides who looks how. The known look like themselves whatever picture they were given. Everybody else is one of the owned
/// game's people, picked by their identity alone, so another weapon, a walk, or coming to the place in a different order does
/// not change them. No donor's inventory, statistics or behaviour enters the classic world.
/// </summary>
internal sealed class ClassicDressing(RuntimeLiveContentSource source, FalloutPluginStack records, ClassicHumanRecipe recipe, ClassicLocalFaces? localFaces = null)
{
    private const string Owner = "FalloutNV.esm";
    // From here on the original's animation numbers are falls and what is left of somebody.
    private const int FirstFall = 20;
    private const uint InEitherHand = 0x03000000;
    // Dyes stronger and brighter than this were meant for one person in one place, not for whoever borrows the face.
    private const float LoudStrength = .66f, LoudBrightness = .45f, QuietStrength = .5f, QuietBrightness = .62f, Brown = .09f;

    private readonly ClassicLikeness _likeness = new(source, records, localFaces);
    private readonly Dictionary<string, FalloutFormKey> _garments = new(StringComparer.OrdinalIgnoreCase);

    internal ClassicCast Cast { get; } = new(records, source.StackId);

    /// <summary>Null where the picture is not that of a human we can dress.</summary>
    internal ClassicDressed? Dress(string artPath, ClassicCharacterDraft? choice = null, Fallout1NativeMapObject? placed = null,
        ClassicInventoryEntry? equipped = null, HashSet<uint>? taken = null, ClassicIdentity? who = null)
    {
        var picture = Path.GetFileNameWithoutExtension(artPath.Replace('\\', '/'));
        var binding = recipe.Binding(picture);
        if (binding is null || binding.KnownOnly && who?.Person?.Face is null) return null;
        // The dead lie as their picture says and have let go of what they held.
        var rest = binding.Rest ?? (placed is null ? 0 : (int)((placed.Fid >> 16) & 0xff));
        ClassicHeldItem? held = null;
        if (rest < FirstFall && binding.Station is null)
        {
            var emptyHanded = picture.EndsWith("aa", StringComparison.OrdinalIgnoreCase);
            if (!emptyHanded && equipped?.Definition.Weapon is null && placed is null) return null;
            held = emptyHanded ? InPalm(placed, equipped) : InHands(placed, equipped);
        }
        var person = choice is null && who?.Person is { Face: not null } known ? known : null;
        // Some women were given a man's picture. Their record says who they are.
        var isOneOfMany = binding.VaryResidents || who is not null && who.Female != binding.Female;
        var look = placed is not null && choice is null && person is null && isOneOfMany
            ? Cast.Look(binding, who?.Number ?? (placed.ObjectId < 0 ? placed.Serial : placed.ObjectId), who?.Female, taken) : null;
        return Dress(binding, person, look, choice, held, rest);
    }

    /// <summary>Somebody known by name as they are, whatever picture a map gives them.</summary>
    internal ClassicDressed Portray(ClassicPerson person) => Dress(new([], person.Female, person.Wears![0], person.Face!.Value, Remaining: ""), person, look: null, choice: null, held: null, rest: 0);

    /// <summary>Somebody no record names, picked by their number alone.</summary>
    internal ClassicDressed DressStranger(ClassicHumanBinding binding, int number, HashSet<uint> taken, string? hairColor = null) =>
        Dress(binding, person: null, Cast.Look(binding, number, taken: taken) with { HairColor = hairColor }, choice: null, held: null, rest: 0);

    /// <summary>Somebody known by name who has no face of their own yet: they start from one of the crowd, which is then described.</summary>
    internal ClassicDressed DressDescribed(ClassicHumanBinding binding, int number, Func<ClassicLook, ClassicPerson> describe) =>
        Dress(binding, describe(Cast.Look(binding, number)), look: null, choice: null, held: null, rest: 0);

    private ClassicDressed Dress(ClassicHumanBinding binding, ClassicPerson? person, ClassicLook? look, ClassicCharacterDraft? choice, ClassicHeldItem? held, int rest)
    {
        // A helmet that belongs to the picture would hide a known face, so the known say themselves what they have on their heads.
        string[] clothes = person is not null ? person.Wears ?? [binding.Outfit]
            : binding.Helmet is { } helmet ? [look?.Outfit ?? binding.Outfit, helmet] : [look?.Outfit ?? binding.Outfit];
        var (ours, owned) = Wardrobe(clothes);
        var face = person is not null ? _likeness.Donor(person) : look?.Face ?? new(Owner, PremadeFace(choice) ?? binding.FaceDonor);
        FalloutNpcAppearance appearance;
        if (person is not null) appearance = _likeness.Resolve(person, owned);
        else if (choice?.Appearance is { } approved) (face, appearance) = Chosen(approved, owned);
        else
        {
            appearance = Dyed(FalloutNpcAppearanceResolver.Resolve(records, face, equippedArmor: owned), binding, look);
            if (choice is null) appearance = _likeness.Stranger(appearance);
        }

        var female = person?.Female ?? look?.Female ?? binding.Female;
        if (appearance.Female != female || choice is not null && appearance.Female != choice.Character.Female)
            throw new InvalidDataException("Classic source sex differs from its appearance donor.");
        return new(binding, person, look, face, appearance, clothes, ours, owned, held, rest);
    }

    /// <summary>Clothes by name: what we made ourselves, and the owned garments under and beside it.</summary>
    internal (ClassicOwnOutfit[] Ours, FalloutFormKey[] Owned) Wardrobe(string[] clothes)
    {
        ClassicOwnOutfit? Ours(string name) => recipe.OwnOutfits?.GetValueOrDefault(name);
        var owned = clothes.Select(name => Ours(name) is { } own ? own.Over : name).OfType<string>().Distinct();
        return ([.. clothes.Select(Ours).OfType<ClassicOwnOutfit>()], [.. owned.Select(Garment)]);
    }

    /// <summary>
    /// The weapon for what someone carries. Scripts and pictures can arm a person without a marked item; then the usual one of
    /// that hold is shown.
    /// </summary>
    internal ClassicHeldItem? Weapon(Fallout1NativeMapObject placed, int hold) =>
        placed.Inventory.Where(IsWeapon).OrderByDescending(item => (item.Flags & InEitherHand) != 0)
            .Select(item => HeldRow(item.Pid, hold)).FirstOrDefault(row => row is not null) ?? UsualOf(hold);

    // The original draws gloves, knuckledusters and things to throw as empty hands. The item in use says what is in them.
    private ClassicHeldItem? InPalm(Fallout1NativeMapObject? placed, ClassicInventoryEntry? equipped)
    {
        var inUse = equipped is { Definition.Weapon.Animation: 0 } ? equipped.Object.Pid
            : placed?.Inventory.FirstOrDefault(item => (item.Flags & InEitherHand) != 0 && IsWeapon(item))?.Pid;
        return inUse is { } pid ? HeldRow(pid, hold: 0) : null;
    }

    private ClassicHeldItem? InHands(Fallout1NativeMapObject? placed, ClassicInventoryEntry? equipped)
    {
        if (equipped is { Definition.Weapon: { } weapon })
            return HeldRow(equipped.Object.Pid, (int)weapon.Animation) ?? UsualOf((int)weapon.Animation);
        return placed is not null && (int)((placed.Fid >> 12) & 0xf) is > 0 and var hold ? Weapon(placed, hold) : null;
    }

    private static bool IsWeapon(Fallout1NativeMapObject item) => item.Prototype is { ObjectType: 0, Subtype: 3 };

    private ClassicHeldItem? HeldRow(int pid, int hold) => recipe.HeldItems?.FirstOrDefault(row => row.Pid == pid && row.WeaponAnimation == hold);

    private ClassicHeldItem? UsualOf(int hold) => hold == 0 ? null : recipe.HeldItems?.FirstOrDefault(row => row.WeaponAnimation == hold);

    private uint? PremadeFace(ClassicCharacterDraft? choice) =>
        recipe.Premades.SingleOrDefault(row => row.Campaign == choice?.Campaign && row.Id == choice?.PremadeId)?.FaceDonor;

    /// <summary>The face the player made for themselves.</summary>
    private (FalloutFormKey Face, FalloutNpcAppearance Appearance) Chosen(ClassicAppearanceDraft approved, FalloutFormKey[] clothes)
    {
        if (approved.AppearanceStackId != source.StackId) throw new InvalidDataException("Custom face belongs to another owned appearance stack.");
        var contract = FalloutNativeRaceSexResolver.Resolve(records);
        FalloutNativeRaceSexResolver.Validate(contract, approved.Character);
        var state = FalloutNativeCharacterCreation.ActorState(records, contract.Player, approved.Character);
        return (contract.Player, FalloutNpcAppearanceResolver.Resolve(records, contract.Player, equippedArmor: clothes, appearanceState: state));
    }

    private static FalloutNpcAppearance Dyed(FalloutNpcAppearance appearance, ClassicHumanBinding binding, ClassicLook? look)
    {
        if ((look is null ? binding.HairColor : look.HairColor) is { } hair) return appearance with { HairColorBytes = [.. ReadColour(hair), 0] };
        if (look is null) return appearance;
        if (appearance.HairColorBytes is not { Length: >= 3 } dye) return appearance;
        var shade = Color.Color8(dye[0], dye[1], dye[2]);
        shade.ToHsv(out var hue, out var strength, out var brightness);
        if (strength <= LoudStrength || brightness <= LoudBrightness) return appearance;
        // Red to orange and the last of the violet are colours hair can have; all between them become brown.
        shade = Color.FromHsv(hue is > .13f and < .95f ? Brown : hue, QuietStrength, Math.Min(brightness, QuietBrightness));
        return appearance with { HairColorBytes = [(byte)shade.R8, (byte)shade.G8, (byte)shade.B8, 0] };
    }

    private static byte[] ReadColour(string text) => Convert.FromHexString(text) is { Length: 3 } colour ? colour
        : throw new InvalidDataException("Classic hair colour must contain three RGB bytes.");

    private FalloutFormKey Garment(string name)
    {
        lock (_garments)
            return _garments.TryGetValue(name, out var known) ? known : _garments[name] = FalloutDialogueTopic.Find(records, "ARMO", name).FormKey;
    }
}
