using System.Buffers.Binary;
using OpenNV.Runtime.Content;

internal static class FaceMaterialSynthetic
{
    internal static void Run(FalloutPluginStack stack, FalloutNpcAppearance appearance)
    {
        var detail = FalloutNpcFaceMaterial.DefaultDetailMod();
        Require(detail.Width == 32 && detail.Height == 32 && detail.LogicalPath is null &&
            Enumerable.Range(0, 1024).All(i => detail.Rgba8.AsSpan(i * 4, 4).SequenceEqual(new byte[] { 62, 65, 62, 64 })),
            "native detail default bytes and extent");
        Require(FalloutNpcFaceMaterial.DefaultBaseMod().Rgba8.All(value => value == 128), "native base default");
        var settings = FalloutNpcFaceMaterial.ParseSettings(
            ["[Other]", "bFaceGenTexturing=0", "[General]", "bFaceGenTexturing=1", "bLoadFaceGenHeadEGTFiles=0 ; observed mode"], "fixture.ini");
        Require(settings.FaceGenTexturing && !settings.LoadHeadEgtFiles, "source INI section and boolean semantics");
        Throws(() => FalloutNpcFaceMaterial.ParseSettings(["[General]", "bFaceGenTexturing=guess"], "fixture.ini"));
        var npc = new FalloutFormKey("fixture.esm", 0x812);
        var race = new FalloutFormKey("fixture.esm", 0x900);
        Require(FalloutNpcFaceMaterial.PreprocessedBaseModPath(npc, "fixture.esm", false, false, race) ==
            "textures/characters/facemods/fixture.esm/00000812_0.dds", "source identity path");
        Require(FalloutNpcFaceMaterial.PreprocessedBaseModPath(npc, "fixture.esm", true, true, race) ==
            "textures/characters/facemods/fixture.esm/F00000900_00000812_0.dds", "all-races sex/race path");
        Require(FalloutNpcFaceMaterial.PreprocessedBaseModPath(npc, "Update.esm", false, false, race).Contains("/FalloutNV.esm/"),
            "source update-master folder rule");
        Throws(() => FalloutNpcFaceMaterial.PreprocessedBaseModPath(npc, "../escape.esm", false, false, race));

        var dds = new byte[128];
        "DDS "u8.CopyTo(dds);
        BinaryPrimitives.WriteUInt32LittleEndian(dds.AsSpan(12), 64);
        BinaryPrimitives.WriteUInt32LittleEndian(dds.AsSpan(16), 128);
        var head = appearance.Models.Single(part => part.Role == "head") with { TexturePath = "textures/head-old.dds" };
        var resolved = FalloutNpcFaceMaterial.Resolve(stack, appearance, head, "textures/head.dds", "textures/head_n.dds",
            "textures/head_sk.dds", settings, _ => dds);
        Require(resolved.CanRender && resolved.BaseTexturePath == "textures/head-old.dds" &&
            resolved.NormalTexturePath == "textures/head-old_n.dds" && resolved.ScatteringTexturePath == "textures/head-old_sk.dds" &&
            resolved.BaseMod.LogicalPath == "textures/characters/facemods/base.esm/00000100_0.dds" &&
            resolved.BaseMod.Width == 128 && resolved.BaseMod.Height == 64, "head overrides and owned DDS binding");
        var absent = FalloutNpcFaceMaterial.Resolve(stack, appearance, head, "textures/head.dds", "textures/head_n.dds",
            null, settings, path => path.Contains("facemods/") ? null : dds);
        Require(!absent.CanRender && absent.Blockers.Any(value => value.StartsWith("facegen-base-mod-resource-absent:")),
            "missing face DDS remains visible");
        var shared = FalloutNpcFaceMaterial.Resolve(stack, appearance, head, "textures/head.dds", "textures/head_n.dds",
            "textures/head_sk.dds", settings, path => path is "textures/head-old_sk.dds" or "textures/head-old_n.dds" ? null : dds);
        Require(shared.CanRender && shared.BaseTexturePath == head.TexturePath && shared.NormalTexturePath == "textures/head_n.dds" &&
            shared.ScatteringTexturePath == "textures/head_sk.dds", "diffuse-only race skin keeps the model maps");
        var missingSkin = FalloutNpcFaceMaterial.Resolve(stack, appearance, head, "textures/head.dds", "textures/head_n.dds",
            "textures/head_sk.dds", settings, path => path.EndsWith("_sk.dds", StringComparison.Ordinal) ? null : dds);
        Require(!missingSkin.CanRender && missingSkin.Blockers.Contains("facegen-material-resource-absent:textures/head_sk.dds"),
            "missing explicit head scattering source remains visible");
        var torso = head with { Role = "body", TexturePath = "textures/painted.dds", BipedSlots = 4 };
        var hand = head with { Role = "hand-left", TexturePath = "textures/hand.dds", BipedSlots = 8 };
        var outfit = torso with { Role = "armor", TexturePath = null };
        var exposed = FalloutNpcFaceMaterial.ExposedSkin(outfit, [torso, hand]);
        Require(exposed.TexturePath == torso.TexturePath && exposed.TextureSource == torso.Source &&
            exposed.ModelPath == outfit.ModelPath && exposed.Role == "armor", "armor preserves geometry while exposing race skin");
        var normal = FalloutNpcFaceMaterial.ResolvePartTexturePaths(exposed, "textures/default.dds", "textures/default_n.dds", null,
            path => path == "textures/painted_n.dds");
        Require(normal.NormalTexturePath == "textures/painted_n.dds" && normal.ScatteringTexturePath is null,
            "skin normal comes from available race companion");
        Require(FalloutNpcFaceMaterial.ExposedSkin(outfit with { BipedSlots = 12 }, [torso, hand]).TexturePath is null &&
            FalloutNpcFaceMaterial.ExposedSkin(outfit with { TexturePath = "explicit" }, [torso]).TexturePath == "explicit",
            "ambiguous slots and explicit texture overrides must not be replaced");
        var eye = head with { Role = "eye-left", TexturePath = "textures/blue-eye.dds" };
        var mouth = head with { Role = "mouth", TexturePath = "textures/raider-mouth.dds" };
        var sharedNormal = FalloutNpcFaceMaterial.ResolvePartTexturePaths(mouth, "textures/mouth.dds", "textures/mouth_n.dds", null, _ => false);
        Require(sharedNormal.BaseTexturePath == mouth.TexturePath && sharedNormal.NormalTexturePath == "textures/mouth_n.dds",
            "an absent inferred companion must retain the source NIF normal");
        var ownedNormal = FalloutNpcFaceMaterial.ResolvePartTexturePaths(mouth, "textures/mouth.dds", "textures/mouth_n.dds", null, _ => true);
        Require(ownedNormal.NormalTexturePath == "textures/raider-mouth_n.dds", "owned record companion normal is selected");
        var eyeInputs = FalloutNpcFaceMaterial.Resolve(stack, appearance, eye, "textures/eye.dds", "textures/shared/flat_n.dds",
            null, settings, _ => dds);
        Require(eyeInputs.BaseTexturePath == "textures/blue-eye.dds" && eyeInputs.NormalTexturePath == "textures/shared/flat_n.dds",
            "eye diffuse override retains source normal");
        foreach (var role in new[] { "body", "hand-left", "hand-right" })
        {
            var mixedModel = head with { Role = role };
            Require(FalloutNpcFaceMaterial.UsesRecordTexture(mixedModel, 14) &&
                !FalloutNpcFaceMaterial.UsesRecordTexture(mixedModel, 1),
                "race skin override must preserve clothing surfaces in a mixed model");
        }
        Require(FalloutNpcFaceMaterial.UsesRecordTexture(eye, 1) &&
            !FalloutNpcFaceMaterial.UsesRecordTexture(head with { TexturePath = null }, 14),
            "independent head-part texture overrides retain their ownership");
        Console.WriteLine("OPENNV_FACEGEN_MATERIAL_INPUTS_OK nativeDefaults=true ownedDds=true sourceIni=true textureIdentity=true missingResourceVisible=true");
    }

    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
    }
    private static void Throws(Action action)
    {
        try { action(); }
        catch (InvalidDataException) { return; }
        throw new InvalidOperationException("Invalid FaceGen material input was accepted.");
    }
}
