using System.ComponentModel;
using OpenNV.Runtime.Campaigns.Tactics.Scenery;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("What the ground and the buildings of Tactics are made of, by the names that districts and the strips round towns use.")]
[SharedDocument("world.stuffs")]
internal sealed record WorldStuffs(SortedDictionary<string, WorldStuff> Stuffs)
{
    internal static WorldStuffs Of(TacticsSceneryTable table)
    {
        var stuffs = table.Rows.Stuffs.ToDictionary(row => row.Key, row => WorldStuff.Of(row.Value));
        return new(new SortedDictionary<string, WorldStuff>(stuffs, StringComparer.Ordinal));
    }
}

internal sealed record WorldStuff(
    [property: Description("Its colours: a path in the player's New Vegas data.")] string Picture,
    [property: Description("Its bumps, in the same way.")] string Bumps,
    [property: Description("How wide and how high the part of the picture is in the world.")] float[] Metres,
    float Rough,
    float Metal,
    [property: Description("How strong the bumps are.")] float Relief,
    [property: Description("It was laid in rows, such as planks. Everything else lies in patches that repeat nowhere.")] bool Laid,
    [property: Description("People made it, so that it is even and has true edges.")] bool Paved,
    [property: Description("How far the colours given with the points show through, from 0 to 1.")] float Guided,
    [property: Description("How much of the picture's own light and dark stays over those colours.")] float Contrast,
    [property: Description("Which part of the picture shows it: left, top, right and bottom, as shares. A part is folded back on itself where it ends.")] float[]? Part = null)
{
    internal static WorldStuff Of(TacticsStuff stuff) => new(stuff.Picture, stuff.Bumps ?? stuff.Picture.Replace(".dds", "_n.dds", StringComparison.OrdinalIgnoreCase),
        stuff.Metres, stuff.Rough, stuff.Metal, stuff.Relief, stuff.Laid, stuff.Paved, stuff.Guided, stuff.Contrast, stuff.Part);
}
