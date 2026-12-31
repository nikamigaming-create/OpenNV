using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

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
    float[]? At = null, float[]? Turn = null, float Curl = 1, string? Other = null, float Size = 1, bool Covers = false)
{
    /// <summary>
    /// One of our own weapons, turned the way the later games' weapon models lie in the hand. Launchers point straight out of the
    /// fist where every other weapon lies along it: "own:name@degrees" tips them so.
    /// </summary>
    internal static (string Model, Basis Turn) Lay(string name)
    {
        var words = name.Split('@');
        var tip = words.Length > 1 ? Mathf.DegToRad(float.Parse(words[1], System.Globalization.CultureInfo.InvariantCulture)) : 0;
        return (words[0], new Basis(Vector3.Right, -Mathf.Pi / 2) * new Basis(Vector3.Back, tip));
    }

    /// <summary>Where a thing without a Pose lies in the palm.</summary>
    internal Transform3D InPalm(bool left)
    {
        static Vector3 Three(float[]? row) => row is null ? Vector3.Zero : row.Length == 3 ? new(row[0], row[1], row[2]) : throw new InvalidDataException("A place in the hand has three numbers.");
        var at = Three(At) / 1000;
        var turn = Three(Turn) * (Mathf.Pi / 180);
        // Held weapons are turned on their side for the later games' weapon bone. The hand needs them as they were made.
        var basis = Basis.FromEuler(turn) * new Basis(Vector3.Right, Mathf.Pi / 2) * Basis.FromScale(Vector3.One * Size);
        return new(basis, left ? new(at.X, -at.Y, at.Z) : at);
    }
}
internal sealed record ClassicHumanRecipe(string Schema, ClassicHumanBinding[] Bindings, ClassicPremadeFace[] Premades, ClassicHeldItem[]? HeldItems = null,
    Dictionary<string, ClassicBodyPose>? Poses = null, ClassicBodyAction[]? Actions = null, Dictionary<string, ClassicOwnOutfit>? OwnOutfits = null)
{
    internal const string Path = "config/classic-humanoids-v1.json";

    internal static ClassicHumanRecipe Read(ReadOnlySpan<byte> bytes)
    {
        var recipe = JsonSerializer.Deserialize<ClassicHumanRecipe>(bytes) ?? throw new InvalidDataException("Classic humanoid recipes are absent.");
        return recipe.Schema == "opennv-classic-humanoids/v1" ? recipe : throw new InvalidDataException("Unsupported humanoid recipe.");
    }

    /// <summary>How the people of a picture are put together. Its name ends with two letters for the pose.</summary>
    internal ClassicHumanBinding? Binding(string picture) => Bindings.SingleOrDefault(row =>
        row.ArtBases.Any(kind => picture.Length == kind.Length + 2 && picture.StartsWith(kind, StringComparison.OrdinalIgnoreCase)));
}

/// <summary>Builds the bodies of humans the way <see cref="ClassicDressing"/> says they look.</summary>
internal sealed partial class ClassicOwnedHumanoids : IDisposable
{
    private readonly RuntimeLiveContentSource _source;
    private readonly Func<string, Node3D?>? _own;
    private readonly Func<string, Node3D>? _sculpted;
    private readonly FalloutPluginStack _records;
    private readonly ClassicHumanRecipe _recipe = ClassicHumanRecipe.Read(Godot.FileAccess.GetFileAsBytes("res://" + ClassicHumanRecipe.Path));
    private readonly ClassicDressing _dressing;

    internal ClassicOwnedHumanoids(RuntimeLiveContentSource source, Func<string, Node3D?>? own = null, Func<string, Node3D>? sculpted = null)
    {
        (_source, _own, _sculpted) = (source, own, sculpted);
        _records = FalloutPluginStack.Load(source.PluginSources);
        _dressing = new(source, _records, _recipe, ClassicLocalFaces.ReadIfPresent(ProjectSettings.GlobalizePath("user://" + ClassicLocalFaces.FileName)));
    }

    internal ClassicHumanRecipe Recipe => _recipe;

    internal ClassicHeldItem? Weapon(Fallout1NativeMapObject placed, int hold) => _dressing.Weapon(placed, hold);

    internal ClassicPlayerBody? Create(string artPath, Func<string, Node3D> remains, ClassicCharacterDraft? choice = null,
        Fallout1NativeMapObject? placed = null, ClassicInventoryEntry? equipped = null, HashSet<uint>? taken = null, ClassicIdentity? who = null, string? idle = null)
    {
        if (_dressing.Dress(artPath, choice, placed, equipped, taken, who) is not { } dressed) return null;
        var (binding, person) = (dressed.Binding, dressed.Person);
        var body = new ClassicPlayerBody { Name = "ClassicHumanoidAnalog" };
        try
        {
            body.Configure(_source, _records, dressed.Appearance, dressed.Palette, idle ?? binding.Idle, dressed.Ours, person?.Glows, person?.Paint, Sculpture("creatures", person?.Sculpted), Sculpture("heads", person?.Head));
            // Only somebody of a map sits at their place there. In a film the scene gives them their seat.
            if (binding.Station is not null && (placed is not null || who is null))
            {
                if (placed is null) throw new InvalidDataException("Station requires an actor.");
                body.Station = binding.Station;
            }
            if (choice?.Appearance is null) body.ConfigureShape(dressed.Shoulders, dressed.Waist, binding.Build);
            if (dressed.Held is { } held) body.BindHeldItem(_source, held, _own);
            body.ConfigureActions(_recipe.Actions ?? [], _recipe.Poses ?? [], remains, dressed.Rest, person?.Stance);
            body.Scale = Vector3.One * dressed.Scale;
            if (person?.Lamps is { } lamps) body.Lamps = lamps;
            if (person?.Framing is { } framing) body.Framing = framing;
            body.Rooted = person?.Rooted == true;
            body.SetMeta("source_art", artPath);
            body.SetMeta("presentation", "owned-3D-analog; likeness-in-progress");
            body.SetMeta("donor_face", dressed.Face.ToString());
            body.SetMeta("donor_outfit", dressed.Owned[0].ToString());
            if (dressed.Owned.Length > 1) body.SetMeta("donor_helmet", dressed.Owned[1].ToString());
            if (who is not null) body.SetMeta("classic_who", who.Key);
            body.SetMeta("remaining_likeness", binding.Remaining);
            if (choice is not null) body.SetMeta("classic_identity", JsonSerializer.Serialize(choice));
            if (placed is not null) body.SetMeta("classic_inventory", JsonSerializer.Serialize(placed.Inventory));
            return body;
        }
        catch
        {
            body.Free();
            throw;
        }
    }

    /// <summary>Somebody no record names. Who they look like hangs on their number alone.</summary>
    /// <param name="sculpture">A model of ours on the bones of people, which takes the place of the whole body.</param>
    internal ClassicPlayerBody Stranger(ClassicHumanBinding binding, int number, HashSet<uint> taken, string? hairColor = null, Node3D? sculpture = null) =>
        Build("Stranger", _dressing.DressStranger(binding, number, taken, hairColor), sculpture is null ? null : skeleton => ClassicOwnSkin.Dress(sculpture, skeleton));

    /// <summary>Somebody whom words describe, on a face picked by their number.</summary>
    internal ClassicPlayerBody Described(ClassicHumanBinding binding, int number, Func<ClassicLook, ClassicPerson> describe) =>
        Build("Described", _dressing.DressDescribed(binding, number, describe));

    private ClassicPlayerBody Build(string name, ClassicDressed dressed, Func<RuntimeNativeNifSkeleton, Node3D>? sculpted = null)
    {
        var body = new ClassicPlayerBody { Name = name };
        try
        {
            body.Configure(_source, _records, dressed.Appearance, ours: dressed.Ours, sculpted: sculpted);
            body.ConfigureShape(dressed.Shoulders, dressed.Waist);
            body.Scale = Vector3.One * dressed.Scale;
            return body;
        }
        catch
        {
            body.Free();
            throw;
        }
    }

    private Func<RuntimeNativeNifSkeleton, Node3D>? Sculpture(string folder, string? name)
    {
        if (name is null) return null;
        var load = _sculpted ?? throw new InvalidOperationException($"No model loader for {folder}/{name}.");
        return skeleton => ClassicOwnSkin.Dress(load($"{folder}/{name}"), skeleton);
    }

    public void Dispose() => _records.Dispose();
}
