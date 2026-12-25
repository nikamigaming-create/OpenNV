using System.Buffers.Binary;
using System.Text.Json.Nodes;

namespace OpenNV.SharedContent.Items;

/// <summary>Reads the names of the nodes in one of our models.</summary>
internal static class GlbNodes
{
    private const uint Magic = 0x46546C67;
    private const int LengthOfText = 12, Text = 20;

    internal static ModelNode[] Read(ReadOnlySpan<byte> model)
    {
        if (BinaryPrimitives.ReadUInt32LittleEndian(model) != Magic) throw new InvalidDataException("This is not a binary glTF file.");
        var content = JsonNode.Parse(model.Slice(Text, BinaryPrimitives.ReadInt32LittleEndian(model[LengthOfText..])))!;
        var nodes = content["nodes"]!.AsArray();
        var parents = new string?[nodes.Count];
        foreach (var node in nodes)
            foreach (var child in node!["children"]?.AsArray() ?? [])
                parents[(int)child!] = Name(node);
        return [.. nodes.Select((node, index) => new ModelNode(Name(node!), node!["mesh"] is not null, parents[index]))];
    }

    private static string Name(JsonNode node) => (string?)node["name"] ?? throw new InvalidDataException("A node of the model has no name.");
}
