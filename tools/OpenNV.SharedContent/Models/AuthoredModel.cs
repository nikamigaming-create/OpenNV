using System.Buffers.Binary;
using System.ComponentModel;
using System.Text.Json.Nodes;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.SharedContent.Models;

internal sealed record ModelNode(string Name, bool HasMesh, string? Parent = null, [property: Description("A joint that a skin hangs on.")] bool IsBone = false);

internal sealed record ModelClip(string Name, float Seconds);

/// <summary>What stands in one of our models beside its shapes: its nodes, its motions and the forms its faces can take.</summary>
internal sealed record AuthoredModel(ModelNode[] Nodes, ModelClip[] Clips, string[] FaceShapes)
{
    private const uint Magic = 0x46546C67;
    private const int LengthOfText = 12, Text = 20;

    /// <param name="user">The identity of whoever needs the model, for whoever has to find a mistake.</param>
    internal static AuthoredModel Read(string name, string user, ExportJob job, SharedPart part)
    {
        var path = SharedModels.InRepository(name);
        if (!File.Exists(Path.Combine(job.Repository, path))) throw new FileNotFoundException($"{user} needs {path}, which does not exist.");
        return Read(part.ReadRepository(job.Repository, path));
    }

    private static AuthoredModel Read(ReadOnlySpan<byte> model)
    {
        if (BinaryPrimitives.ReadUInt32LittleEndian(model) != Magic) throw new InvalidDataException("This is not a binary glTF file.");
        var content = JsonNode.Parse(model.Slice(Text, BinaryPrimitives.ReadInt32LittleEndian(model[LengthOfText..])))!;
        return new(ReadNodes(content), ReadClips(content), ReadFaceShapes(content));
    }

    private static ModelNode[] ReadNodes(JsonNode content)
    {
        var nodes = content["nodes"]!.AsArray();
        var bones = List(content["skins"]).SelectMany(skin => List(skin["joints"])).Select(joint => (int)joint).ToHashSet();
        var parents = new string?[nodes.Count];
        foreach (var node in nodes)
            foreach (var child in List(node!["children"]))
                parents[(int)child] = Name(node);
        return [.. nodes.Select((node, index) => new ModelNode(Name(node!), node!["mesh"] is not null, parents[index], bones.Contains(index)))];
    }

    // The times of a motion are its samplers' inputs, and every input says what its last time is.
    private static ModelClip[] ReadClips(JsonNode content) => [.. List(content["animations"]).Select(clip => new ModelClip(Name(clip),
        List(clip["samplers"]).Max(sampler => (float)content["accessors"]![(int)sampler["input"]!]!["max"]![0]!)))];

    private static string[] ReadFaceShapes(JsonNode content) => [.. List(content["meshes"])
        .SelectMany(mesh => List(mesh["extras"]?["targetNames"])).Select(name => (string)name!).Distinct()];

    private static IEnumerable<JsonNode> List(JsonNode? list) => (list?.AsArray() ?? []).Select(entry => entry!);

    private static string Name(JsonNode node) => (string?)node["name"] ?? throw new InvalidDataException("Something in the model has no name.");
}
