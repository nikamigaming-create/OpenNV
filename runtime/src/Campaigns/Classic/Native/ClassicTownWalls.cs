using System.Text.Json;
using System.Text.RegularExpressions;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>How one family of walls is built.</summary>
/// <param name="Pattern">The names of the original pictures that belong to it.</param>
/// <param name="Build">Who builds it: "sheet", "boards" or "panels".</param>
/// <param name="Height">How high it stands, whatever its picture says; without a height it is as high as drawn.</param>
/// <param name="Framed">Whether the side the original shows is the one with the timbers.</param>
/// <param name="Tint">Colours the stuff after the original's family.</param>
/// <param name="Grille">Whether its windows are closed with rods. The original draws only the small holes between them.</param>
internal sealed record ClassicTownWall(string Pattern, string Build, float? Height = null, bool Framed = false, float[]? Tint = null, bool Grille = false)
{
    internal Color Paint => Tint is { } tint ? new Color(tint[0], tint[1], tint[2]) : Colors.White;
}

internal sealed record ClassicTownWallRecipe(string Schema, ClassicTownWall[] Walls);

/// <summary>Knows every family of wall and has each stretch built by whoever builds its kind.</summary>
internal static class ClassicTownWalls
{
    private const string Recipe = "res://config/classic-town-walls-v1.json";

    private static readonly Lazy<(Regex Pattern, ClassicTownWall Wall)[]> Families = new(() =>
    {
        var recipe = JsonSerializer.Deserialize<ClassicTownWallRecipe>(Godot.FileAccess.GetFileAsString(Recipe));
        if (recipe?.Schema != "opennv-classic-town-walls/v1") throw new InvalidDataException("The list of town walls is absent.");
        return [.. recipe.Walls.Select(wall => (new Regex(wall.Pattern, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant), wall))];
    });

    /// <summary>The family a picture belongs to, if we build that one ourselves.</summary>
    internal static ClassicTownWall? Of(string picture)
    {
        var name = picture[(picture.LastIndexOfAny(['/', '\\']) + 1)..];
        return Families.Value.FirstOrDefault(family => family.Pattern.IsMatch(name)).Wall;
    }

    internal static void Build(ClassicTownWall wall, ClassicWallPlan plan, ClassicTownMesh into)
    {
        switch (wall.Build)
        {
            case "sheet":
                ClassicSheetWall.Build(wall, plan, into);
                break;
            case "boards":
                ClassicSheetWall.Boards(wall, plan, into);
                break;
            case "panels":
                ClassicSheetWall.Panels(wall, plan, into);
                break;
            default:
                throw new InvalidDataException($"Nobody builds walls of the kind {wall.Build}.");
        }
    }
}
