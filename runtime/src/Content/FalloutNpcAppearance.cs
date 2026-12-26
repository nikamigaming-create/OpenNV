using System.Buffers.Binary;
using System.Text;

namespace OpenNV.Runtime.Content;

internal sealed record FalloutNpcTextureOverride(string ShapeName, int ShapeIndex, FalloutFormKey TextureSet,
    IReadOnlyDictionary<string, string> Textures, byte[] SourceBytes);

internal sealed record FalloutNpcAppearancePart(string Role, FalloutFormKey Source, string? ModelPath,
    string? TexturePath, uint BipedSlots, byte FaceGenModelFlags,
    IReadOnlyList<FalloutNpcTextureOverride> AlternateTextures, FalloutFormKey? TextureSource = null);

internal sealed record FalloutNpcFaceGen(FalloutFormKey Source, byte[] SymmetricGeometry,
    byte[] AsymmetricGeometry, byte[] SymmetricTexture);

internal sealed record FalloutActorAppearanceState(bool? Female, FalloutFormKey? Race,
    FalloutFormKey? Hair, FalloutFormKey? Eyes, FalloutNpcFaceGen? FaceGen = null,
    byte[]? HairColor = null, byte[]? HairLength = null, IReadOnlyList<FalloutFormKey>? HeadParts = null,
    bool PlayerYoung = false, float? Height = null, bool HairOverridden = false);

internal sealed record FalloutNpcInventoryItem(FalloutFormKey Source, FalloutFormKey Item, string Signature,
    int Count, byte[]? ExtraData, IReadOnlyList<FalloutFormKey> PossibleArmor);

internal sealed record FalloutNpcArmor(FalloutFormKey Source, uint BipedSlots, byte GeneralFlags,
    FalloutNpcAppearancePart Model, IReadOnlyList<FalloutNpcAppearancePart> Addons);

internal sealed record FalloutNpcAppearance(FalloutFormKey Npc, FalloutFormKey? Reference,
    FalloutFormKey TraitsOwner, FalloutFormKey ModelOwner, FalloutFormKey InventoryOwner,
    bool Female, FalloutFormKey Race, string SkeletonPath, float RaceHeight, float RaceWeight,
    byte[] NpcHeightBytes, byte[] NpcWeightBytes, byte[] HairColorBytes, byte[] HairLengthBytes,
    FalloutNpcFaceGen FaceGen, FalloutNpcFaceGen RaceFaceGen,
    IReadOnlyList<FalloutNpcAppearancePart> RaceParts, IReadOnlyList<FalloutNpcAppearancePart> Models,
    IReadOnlyList<FalloutNpcInventoryItem> Inventory, IReadOnlyList<FalloutNpcArmor> Armor,
    IReadOnlyList<FalloutFormKey> EquippedArmor, IReadOnlyList<string> Blockers,
    FalloutFormKey? Hair, FalloutFormKey? Eyes, bool RuntimeFace = false, float? HeightOverride = null,
    FalloutFormKey? BipedWeapon = null)
{
    internal bool CanConstruct => Blockers.Count == 0;
    internal float Height => HeightOverride is { } height ? FalloutNpcHeight.Require(height) : FalloutNpcHeight.Normalize(NpcHeightBytes, RaceHeight);
}

/// <summary>
/// Resolves the winning NPC/RACE/HAIR/EYES/HDPT and ARMO/BIPL/ARMA graph.
/// Binary layouts follow xEdit FNV definitions; template groups are independent.
/// Inventory candidates are not a replacement for runtime inventory state.
/// </summary>
internal static class FalloutNpcAppearanceResolver
{
    private static readonly string[] HeadRoles = ["head", "ears", "mouth", "teeth-lower", "teeth-upper", "tongue", "eye-left", "eye-right"];
    private static readonly string[] BodyRoles = ["body", "hand-left", "hand-right", "body-texture"];

    internal static FalloutNpcAppearance Resolve(FalloutPluginStack stack, FalloutFormKey npcKey,
        FalloutFormKey? reference = null, IReadOnlyList<FalloutFormKey>? equippedArmor = null,
        FalloutActorAppearanceState? appearanceState = null, FalloutActorTemplateSelection? selection = null,
        IFalloutFormLists? formLists = null)
    {
        var npc = Require(stack, npcKey, "NPC_");
        if (reference is { } referenceKey)
        {
            var placed = Require(stack, referenceKey, "ACHR");
            if (!Same(RequiredForm(placed, "NAME"), npc.FormKey))
                throw Error(placed, "NAME does not match the requested NPC");
        }
        var traits = FalloutActorTemplateOwner.Resolve(stack, npc, 1, selection);
        var model = FalloutActorTemplateOwner.Resolve(stack, npc, 64, selection);
        var inventoryOwner = FalloutActorTemplateOwner.Resolve(stack, npc, 256, selection);
        var female = appearanceState?.Female ?? ((BinaryPrimitives.ReadUInt32LittleEndian(Bytes(traits, "ACBS", 24)) & 1) != 0);
        var race = Require(stack, appearanceState?.Race ?? RequiredForm(traits, "RNAM"), "RACE");
        var raceData = Bytes(race, "DATA", 36);
        var raceParts = ReadRaceParts(stack, race, female, out var raceFace);
        var parts = new List<FalloutNpcAppearancePart>(raceParts.Where(part => part.ModelPath?.EndsWith(".nif", StringComparison.OrdinalIgnoreCase) == true));
        // ENAM overrides the race eye model's authored material. Its absence
        // retains the RACE/NIF texture; it does not require choosing a random
        // entry from the race's list of available eyes.
        var eye = appearanceState?.Eyes ?? OptionalForm(model, "ENAM");
        if (eye is { } eyeKey)
        {
            var eyes = Require(stack, eyeKey, "EYES");
            var texture = PathField(eyes, "ICON", "textures", required: true);
            for (var index = 0; index < parts.Count; ++index)
                if (parts[index].Role is "eye-left" or "eye-right")
                    parts[index] = parts[index] with { TexturePath = texture, TextureSource = eyes.FormKey };
        }
        var young = appearanceState?.PlayerYoung == true;
        var defaults = young ? OptionalBytes(race, "DNAM", 8) : [];
        var hair = young ? defaults.Length == 0 ? null : race.Plugin.AdjustOptionalFormId(
            BinaryPrimitives.ReadUInt32LittleEndian(defaults.AsSpan(female ? 4 : 0))) : appearanceState?.HairOverridden == true
                ? appearanceState.Hair : appearanceState?.Hair ?? OptionalForm(model, "HNAM");
        if (hair is { } hairKey)
        {
            var hairRecord = Require(stack, hairKey, "HAIR");
            parts.Add(ReadModel(stack, hairRecord, "hair", "MODL", "MODS", "MODD", 2,
                PathField(hairRecord, "ICON", "textures", required: true)));
        }
        var added = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var headParts = young ? [] : appearanceState?.HeadParts ?? model.ReadSubrecords().Where(row => row.Signature == "PNAM")
            .Select(row => model.Plugin.AdjustFormId(UInt32(row.Data.Span, model, "PNAM"))).ToArray();
        foreach (var headPart in headParts) AddHeadParts(stack, headPart, parts, added, []);

        var inventory = ReadInventory(stack, inventoryOwner);
        var armorKeys = inventory.Where(item => item.Signature == "ARMO" && item.Count > 0).Select(item => item.Item)
            .Concat(equippedArmor ?? []).DistinctBy(key => key.ToString(), StringComparer.OrdinalIgnoreCase).ToArray();
        var armors = armorKeys.Select(key => ReadArmor(stack, key, female, formLists)).ToArray();
        var blockers = new List<string>();
        foreach (var item in inventory.Where(item => item.Count < 0))
            blockers.Add($"negative-inventory-count-semantics-required:{item.Item}");
        var selected = equippedArmor?.ToArray() ?? armorKeys;
        if (equippedArmor is null)
        {
            foreach (var item in inventory.Where(item => item.Signature == "LVLI" && item.PossibleArmor.Count != 0 && item.Count > 0))
                blockers.Add($"inventory-leveled-equipment-selection-required:{item.Item}");
        }
        uint primarySlots = 0;
        foreach (var key in selected)
        {
            var armor = armors.Single(item => Same(item.Source, key));
            if ((primarySlots & armor.BipedSlots) != 0)
                blockers.Add($"equipment-slot-conflict:{key}:0x{primarySlots & armor.BipedSlots:x8}");
            primarySlots |= armor.BipedSlots;
        }
        uint occupied = 0;
        foreach (var key in selected)
        {
            var armor = armors.Single(item => Same(item.Source, key));
            // BIPL supplies additional body parts. A separately equipped item
            // owns its primary slot over those additions; sex-specific addons
            // with no model do not suppress that sex's race body part.
            var armorParts = new[] { armor.Model }.Concat(armor.Addons.Where(part => part.ModelPath is not null &&
                (part.BipedSlots & (primarySlots & ~armor.BipedSlots)) == 0)).ToArray();
            foreach (var armorPart in armorParts.Where(part => part.ModelPath is null && part.BipedSlots != 0))
                blockers.Add($"sex-specific-equipped-model-absent:{armorPart.Source}");
            var slots = armorParts.Where(part => part.ModelPath is not null).Aggregate(0u, (mask, part) => mask | part.BipedSlots);
            occupied |= slots;
            parts.AddRange(armorParts.Where(part => part.ModelPath is not null));
        }
        parts.RemoveAll(part => ReplacesHeadPart(part, occupied));
        parts.RemoveAll(part => Same(part.Source, race.FormKey) &&
            part.Role is "body" or "hand-left" or "hand-right" && (part.BipedSlots & occupied) != 0);
        return new FalloutNpcAppearance(npc.FormKey, reference, traits.FormKey, model.FormKey, inventoryOwner.FormKey,
            female, race.FormKey, Bones(PathField(model, "MODL", "meshes", required: false)),
            Float(raceData, female ? 20 : 16, race), Float(raceData, female ? 28 : 24, race),
            OptionalBytes(traits, "NAM6", 4), OptionalBytes(traits, "NAM7", 4),
            appearanceState?.HairColor ?? Bytes(model, "HCLR", 4), appearanceState?.HairLength ?? OptionalBytes(model, "LNAM", 4),
            appearanceState?.FaceGen ?? ReadFaceGen(model, model.ReadSubrecords().ToArray()),
            raceFace, raceParts, parts, inventory, armors, selected, blockers, hair, eye, appearanceState is not null, appearanceState?.Height);
    }

    // Some people who fill themselves from a template name only the editor's marker as their model. Every person stands on the same bones.
    private static string Bones(string? path) => path is null || path.EndsWith("marker_creature.nif", StringComparison.OrdinalIgnoreCase)
        ? "meshes/Characters/_Male/skeleton.nif" : path;

    // BMDT bit 0 replaces the race head. The face meshes, recursive HDPT
    // attachments and hair need that head, even when the helmet omits bit 1.
    // Hair-only equipment leaves the race face and its attachments in place.
    internal static bool ReplacesHeadPart(FalloutNpcAppearancePart part, uint occupied)
    {
        if (part.Role is "armor" or "armor-addon") return false;
        if (part.Role == "hair") return (occupied & 3) != 0;
        return (occupied & 1) != 0 && (part.Role == "head-addon" || (part.BipedSlots & 1) != 0);
    }

    internal static FalloutPluginRecord TemplateOwner(FalloutPluginStack stack, FalloutPluginRecord record, ushort group)
        => FalloutActorTemplateOwner.Resolve(stack, record, group);

    private static IReadOnlyList<FalloutNpcAppearancePart> ReadRaceParts(FalloutPluginStack stack,
        FalloutPluginRecord race, bool female, out FalloutNpcFaceGen face)
    {
        var parts = new List<FalloutNpcAppearancePart>();
        var rows = race.ReadSubrecords().ToArray();
        string? section = null;
        bool? sectionFemale = null;
        var faceRows = new List<FalloutPluginSubrecord>();
        for (var index = 0; index < rows.Length; ++index)
        {
            var row = rows[index];
            if (row.Signature is "NAM0" or "NAM1")
            {
                section = row.Signature;
                sectionFemale = null;
                continue;
            }
            if (row.Signature is "MNAM" or "FNAM")
            {
                sectionFemale = row.Signature == "FNAM";
                continue;
            }
            if (row.Signature is "HNAM" or "ENAM")
            {
                section = "face";
                sectionFemale = null;
                continue;
            }
            if (sectionFemale != female) continue;
            if (section == "face" && row.Signature is "FGGS" or "FGGA" or "FGTS")
            {
                faceRows.Add(row);
                continue;
            }
            if (row.Signature != "INDX" || section is not ("NAM0" or "NAM1")) continue;
            var partIndex = UInt32(row.Data.Span, race, "INDX");
            var roles = section == "NAM0" ? HeadRoles : BodyRoles;
            if (partIndex >= roles.Length) throw Error(race, $"unknown {section} part index {partIndex}");
            var fields = new List<FalloutPluginSubrecord>();
            while (index + 1 < rows.Length && rows[index + 1].Signature is "MODL" or "MODT" or "MODS" or "MODD" or "ICON")
                fields.Add(rows[++index]);
            var role = roles[partIndex];
            if (parts.Any(part => part.Role == role)) throw Error(race, $"duplicate {role} part");
            var mask = section == "NAM1" ? partIndex switch { 0 => 4u, 1 => 8u, 2 => 16u, _ => 0u } : 1u;
            parts.Add(ReadModel(stack, race, role, "MODL", "MODS", "MODD", mask,
                PathField(race, "ICON", "textures", false, fields), fields));
        }
        face = ReadFaceGen(race, faceRows);
        if (parts.Count == 0) throw Error(race, "sex-specific race parts are absent");
        return parts;
    }

    private static void AddHeadParts(FalloutPluginStack stack, FalloutFormKey key,
        List<FalloutNpcAppearancePart> result, HashSet<string> added, HashSet<string> ancestors)
    {
        if (!ancestors.Add(key.ToString())) throw new InvalidDataException($"HDPT cycle at {key}.");
        if (added.Add(key.ToString()))
        {
            var record = Require(stack, key, "HDPT");
            var part = ReadModel(stack, record, "head-addon", "MODL", "MODS", "MODD", 0, null);
            if (part.ModelPath is not null) result.Add(part);
            foreach (var row in record.ReadSubrecords().Where(row => row.Signature == "HNAM"))
                AddHeadParts(stack, record.Plugin.AdjustFormId(UInt32(row.Data.Span, record, "HNAM")), result, added, ancestors);
        }
        ancestors.Remove(key.ToString());
    }

    private static IReadOnlyList<FalloutNpcInventoryItem> ReadInventory(FalloutPluginStack stack, FalloutPluginRecord owner)
    {
        var result = new List<FalloutNpcInventoryItem>();
        var rows = owner.ReadSubrecords().ToArray();
        for (var index = 0; index < rows.Length; ++index)
        {
            if (rows[index].Signature != "CNTO") continue;
            var data = rows[index].Data.Span;
            if (data.Length != 8) throw Error(owner, "CNTO must contain FormID and signed count");
            var key = owner.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(data));
            var item = stack.GetEffective(key);
            var count = BinaryPrimitives.ReadInt32LittleEndian(data[4..]);
            byte[]? extra = null;
            if (index + 1 < rows.Length && rows[index + 1].Signature == "COED")
            {
                extra = rows[++index].Data.ToArray();
                if (extra.Length != 12) throw Error(owner, "COED must contain owner, rank/global and condition");
            }
            var possible = new List<FalloutFormKey>();
            CollectPossibleArmor(stack, item, possible, new HashSet<string>(StringComparer.OrdinalIgnoreCase));
            result.Add(new FalloutNpcInventoryItem(owner.FormKey, key, item.Signature, count, extra, possible));
        }
        return result;
    }

    private static void CollectPossibleArmor(FalloutPluginStack stack, FalloutPluginRecord record,
        List<FalloutFormKey> result, HashSet<string> ancestors)
    {
        if (record.Signature == "ARMO")
        {
            result.Add(record.FormKey);
            return;
        }
        if (record.Signature != "LVLI") return;
        if (!ancestors.Add(record.FormKey.ToString())) throw Error(record, "leveled inventory cycle");
        foreach (var row in record.ReadSubrecords().Where(row => row.Signature == "LVLO"))
        {
            if (row.Data.Length != 12) throw Error(record, "LVLO layout must be 12 bytes");
            var raw = BinaryPrimitives.ReadUInt32LittleEndian(row.Data.Span[4..]);
            if (raw != 0) CollectPossibleArmor(stack, stack.GetEffective(record.Plugin.AdjustFormId(raw)), result, ancestors);
        }
        ancestors.Remove(record.FormKey.ToString());
    }

    internal static bool ArmorListsMatch(FalloutPluginStack stack, FalloutNpcAppearance appearance, IFalloutFormLists formLists)
    {
        foreach (var armor in appearance.Armor)
        {
            var source = Require(stack, armor.Source, "ARMO");
            if (OptionalForm(source, "BIPL") is not { } list) continue;
            if (!FalloutFormList.Entries(stack, list, formLists).Where(entry => entry is { } member && stack.GetEffective(member).Signature == "ARMA").SequenceEqual(
                armor.Addons.Select(part => (FalloutFormKey?)part.Source))) return false;
        }
        return true;
    }

    private static FalloutNpcArmor ReadArmor(FalloutPluginStack stack, FalloutFormKey key, bool female, IFalloutFormLists? formLists)
    {
        var record = Require(stack, key, "ARMO");
        var data = Bytes(record, "BMDT", 8);
        var mask = BinaryPrimitives.ReadUInt32LittleEndian(data);
        // ARMO's female model is an optional override of the male model.
        // Carry the chosen model's material swaps and flags with that geometry.
        var femaleModel = female && PathField(record, "MOD3", "meshes", required: false) is not null;
        var part = ReadModel(stack, record, "armor", femaleModel ? "MOD3" : "MODL", femaleModel ? "MO3S" : "MODS",
            femaleModel ? "MOSD" : "MODD", mask, null);
        var addons = new List<FalloutNpcAppearancePart>();
        if (OptionalForm(record, "BIPL") is { } listKey)
        {
            foreach (var entry in FalloutFormList.Entries(stack, listKey, formLists))
            {
                if (entry is not { } member) throw new InvalidDataException("Armor addon list has a null member.");
                if (stack.GetEffective(member).Signature != "ARMA") continue; // Tesla armour lists a whole suit among its parts
                var addon = Require(stack, member, "ARMA");
                var addonMask = BinaryPrimitives.ReadUInt32LittleEndian(Bytes(addon, "BMDT", 8));
                addons.Add(ReadModel(stack, addon, "armor-addon", female ? "MOD3" : "MODL", female ? "MO3S" : "MODS",
                    female ? "MOSD" : "MODD", addonMask, null));
            }
        }
        return new FalloutNpcArmor(record.FormKey, mask, data[4], part, addons);
    }

    internal static FalloutNpcAppearancePart ReadModel(FalloutPluginStack stack, FalloutPluginRecord record, string role,
        string modelSignature, string alternateSignature, string flagsSignature, uint mask, string? texture,
        IReadOnlyList<FalloutPluginSubrecord>? fields = null)
    {
        fields ??= record.ReadSubrecords().ToArray();
        var flags = Optional(record, flagsSignature, fields);
        if (flags is not null && flags.Value.Length != 1) throw Error(record, $"{flagsSignature} must contain one byte");
        var alternates = Optional(record, alternateSignature, fields);
        return new FalloutNpcAppearancePart(role, record.FormKey, PathField(record, modelSignature, "meshes", false, fields),
            texture, mask, flags?.Span[0] ?? 0,
            alternates is null ? [] : ReadAlternates(stack, record, alternates.Value), texture is null ? null : record.FormKey);
    }

    private static IReadOnlyList<FalloutNpcTextureOverride> ReadAlternates(FalloutPluginStack stack,
        FalloutPluginRecord owner, ReadOnlyMemory<byte> source)
    {
        var data = source.Span;
        if (data.Length < 4) throw Error(owner, "alternate texture count is absent");
        var count = BinaryPrimitives.ReadUInt32LittleEndian(data);
        var offset = 4;
        var result = new List<FalloutNpcTextureOverride>();
        for (uint index = 0; index < count; ++index)
        {
            var start = offset;
            if (data.Length - offset < 4) throw Error(owner, "alternate texture name length is absent");
            var length = BinaryPrimitives.ReadUInt32LittleEndian(data[offset..]);
            offset += 4;
            if (length > data.Length - offset - 8) throw Error(owner, "alternate texture entry is truncated");
            var name = Encoding.UTF8.GetString(data.Slice(offset, checked((int)length))).TrimEnd('\0');
            offset += (int)length;
            var textureKey = owner.Plugin.AdjustFormId(BinaryPrimitives.ReadUInt32LittleEndian(data[offset..]));
            offset += 4;
            var shapeIndex = BinaryPrimitives.ReadInt32LittleEndian(data[offset..]);
            offset += 4;
            var texture = Require(stack, textureKey, "TXST");
            var paths = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (var row in texture.ReadSubrecords().Where(row => row.Signature.StartsWith("TX0", StringComparison.Ordinal)))
                paths.Add(row.Signature, NormalizePath(Text(row.Data.Span, texture), "textures"));
            result.Add(new FalloutNpcTextureOverride(name, shapeIndex, textureKey, paths, data[start..offset].ToArray()));
        }
        if (offset != data.Length) throw Error(owner, "alternate textures contain trailing bytes");
        return result;
    }

    internal static FalloutNpcFaceGen ReadFaceGen(FalloutPluginRecord record, IReadOnlyList<FalloutPluginSubrecord> fields) =>
        new(record.FormKey, Bytes(record, "FGGS", 200, fields), Bytes(record, "FGGA", 120, fields), Bytes(record, "FGTS", 200, fields));

    internal static FalloutNpcFaceGen ReadRaceFaceGen(FalloutPluginRecord race, bool female)
    {
        if (race.Signature != "RACE") throw new InvalidDataException("Face geometry default is not RACE.");
        bool? section = null;
        var faces = new List<FalloutPluginSubrecord>();
        foreach (var field in race.ReadSubrecords())
        {
            if (field.Signature is "MNAM" or "FNAM") section = field.Signature == "FNAM";
            if (section == female && field.Signature is "FGGS" or "FGGA" or "FGTS") faces.Add(field);
        }
        return ReadFaceGen(race, faces);
    }

    private static FalloutPluginRecord Require(FalloutPluginStack stack, FalloutFormKey key, string signature)
    {
        var record = stack.GetEffective(key);
        if (record.Signature != signature) throw Error(record, $"expected {signature}");
        return record;
    }

    private static ReadOnlyMemory<byte>? Optional(FalloutPluginRecord record, string signature,
        IReadOnlyList<FalloutPluginSubrecord>? fields = null)
    {
        var rows = (fields ?? record.ReadSubrecords().ToArray()).Where(row => row.Signature == signature).ToArray();
        if (rows.Length > 1) throw Error(record, $"duplicate {signature}");
        if (rows.Length == 0) return null;
        return rows[0].Data;
    }

    private static byte[] Bytes(FalloutPluginRecord record, string signature, int length,
        IReadOnlyList<FalloutPluginSubrecord>? fields = null)
    {
        var data = Optional(record, signature, fields);
        if (data is null || data.Value.Length != length) throw Error(record, $"{signature} must contain {length} bytes");
        return data.Value.ToArray();
    }

    private static byte[] OptionalBytes(FalloutPluginRecord record, string signature, int length) =>
        Optional(record, signature) is null ? [] : Bytes(record, signature, length);

    private static FalloutFormKey? OptionalForm(FalloutPluginRecord record, string signature)
    {
        var data = Optional(record, signature);
        if (data is null) return null;
        var raw = UInt32(data.Value.Span, record, signature);
        return raw == 0 ? null : record.Plugin.AdjustFormId(raw);
    }

    private static FalloutFormKey RequiredForm(FalloutPluginRecord record, string signature) =>
        OptionalForm(record, signature) ?? throw Error(record, $"{signature} must identify a form");

    private static uint UInt32(ReadOnlySpan<byte> data, FalloutPluginRecord record, string signature) =>
        data.Length == 4 ? BinaryPrimitives.ReadUInt32LittleEndian(data) : throw Error(record, $"{signature} must contain four bytes");

    private static float Float(byte[] data, int offset, FalloutPluginRecord owner)
    {
        var value = BinaryPrimitives.ReadSingleLittleEndian(data.AsSpan(offset));
        return float.IsFinite(value) ? value : throw Error(owner, "non-finite race dimension");
    }

    internal static string? PathField(FalloutPluginRecord record, string signature, string prefix, bool required,
        IReadOnlyList<FalloutPluginSubrecord>? fields = null)
    {
        var data = Optional(record, signature, fields);
        if (data is null || data.Value.Span.SequenceEqual(new byte[] { 0 }))
            return required ? throw Error(record, $"{signature} path is absent") : null;
        return NormalizePath(Text(data.Value.Span, record), prefix);
    }

    private static string Text(ReadOnlySpan<byte> data, FalloutPluginRecord owner)
    {
        var end = data.IndexOf((byte)0);
        if (end != data.Length - 1) throw Error(owner, "path must have one trailing null");
        return new UTF8Encoding(false, true).GetString(data[..end]);
    }

    private static string NormalizePath(string path, string prefix)
    {
        path = path.Replace('\\', '/');
        if (path.StartsWith("data/", StringComparison.OrdinalIgnoreCase)) path = path[5..];
        if (!path.StartsWith(prefix + "/", StringComparison.OrdinalIgnoreCase)) path = prefix + "/" + path;
        if (path.Contains(':') || path.Split('/').Any(part => part is "" or "." or ".."))
            throw new InvalidDataException($"Invalid owned resource path: {path}");
        return path;
    }

    private static bool Same(FalloutFormKey left, FalloutFormKey right) =>
        left.ObjectId == right.ObjectId && left.OwnerPlugin.Equals(right.OwnerPlugin, StringComparison.OrdinalIgnoreCase);
    private static InvalidDataException Error(FalloutPluginRecord record, string message) =>
        new($"{record.Signature} {record.FormKey}: {message}.");
}
