using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>What a creature carries: the owned weapon model in the hand of the owned skeleton.</summary>
internal static class ClassicHeldWeapon
{
    internal static Node3D Attach(RuntimeNativeNifSkeleton skeleton, RuntimeLiveContentSource source, string path, string socket, Func<string, Node3D?>? own = null)
    {
        if (own?.Invoke(path) is { } made)
        {
            var fist = new BoneAttachment3D { Name = "ClassicHeldItemSocket", BoneIdx = skeleton.BoneIndex(socket) };
            skeleton.Node.AddChild(fist);
            fist.AddChild(made);
            return made;
        }
        if (!source.TryRead(path, null, out var bytes, out _)) throw new FileNotFoundException(path);
        var nif = FalloutNifFile.Read(bytes);
        var declared = nif.Blocks.Where(block => block.TypeName is "NiNode" or "NiTriShape" or "NiTriStrips")
            .Select(block => nif.ReadObject(block.Index) is FalloutNifNode node ? node.Name : nif.ReadGeometry(block.Index).Name)
            .ToHashSet(StringComparer.Ordinal);
        var model = RuntimeNativeNifMeshBuilder.Build(nif, skeleton.UnitsToMetres, externalTransformTargets: declared, contentSource: source).Root;
        List<BoneAttachment3D> worn = [];
        try
        {
            ClassicDonorPresentation.Prepare(model);
            ClassicDonorPresentation.BindEnvironment(model, new Vector3(.22f, .24f, .22f));
            var objects = model.FindChildren("*", "", true, false).OfType<Node3D>().Prepend(model)
                .Where(node => node.HasMeta("opennv_nif_source_name")).ToArray();
            NativeActorWeaponAttachment.BindBodyAttachments(nif, skeleton, objects, worn);
            var hand = new BoneAttachment3D { Name = "ClassicHeldItemSocket", BoneIdx = skeleton.BoneIndex(socket) };
            skeleton.Node.AddChild(hand);
            hand.AddChild(model);
            return model;
        }
        catch
        {
            foreach (var part in worn) part.Free();
            model.Free();
            throw;
        }
    }
}
