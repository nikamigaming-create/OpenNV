using System.Text.Json;
using System.Text.RegularExpressions;
using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>How one family of walls is built.</summary>
/// <param name="Pattern">The names of the original pictures that belong to it.</param>
/// <param name="Build">Who builds it: "sheet", "boards", "panels", "house" for mud brick,
/// "yard" for the wall round it, "partition" for the walls between its rooms, "screen" for hides on a frame,
/// "tubes" for steel railings, "logs" for field fences,
/// "ship" for the rusty riveted plates of a hull, "plates" for sound ones, "base" for the pressed panels of bases and vaults,
/// "cloister" for the arches and columns of the Cathedral, "counter" for bars, "shop" for service stations, "tank" for round water tanks, "blockhouse" for the guard house over the military base, or "great gate" for the gate of Vault City.</param>
/// <param name="Height">How high it stands, whatever its picture says; without a height it is as high as drawn.</param>
/// <param name="Framed">Whether the side the original shows is the one with the timbers.</param>
/// <param name="Tint">Colours the stuff after the original's family.</param>
/// <param name="Grille">Whether its windows are closed with rods. The original draws only the small holes between them.</param>
/// <param name="Outside">Of a house, whether the original shows this wall from the open air ("front") or from within ("back").</param>
/// <param name="Campaign">Set where the other game uses the same names for other pictures.</param>
/// <param name="Pieces">What the pictures show in the wall.</param>
internal sealed record ClassicTownWall(string Pattern, string Build, float? Height = null, bool Framed = false, float[]? Tint = null, bool Grille = false,
    string? Outside = null, string? Campaign = null, ClassicWallPiece[]? Pieces = null)
{
    internal Color Paint => Tint is { } tint ? new Color(tint[0], tint[1], tint[2]) : Colors.White;

    /// <summary>Whether its openings are listed here and not looked for in the picture.</summary>
    internal bool Listed => Build is "house" or "yard" or "partition" or "screen" or "tubes" or "logs" or "ship" or "plates" or "base" or "cloister" or "counter" or "shop" or "tank" or "blockhouse" or ClassicGreatGate.Kind;

    internal ClassicWallPiece? Piece(string picture) => Pieces?.FirstOrDefault(piece => Regex.IsMatch(ClassicTownWalls.Name(picture), "^(?:" + piece.Art + ")\\.", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant));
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
    internal static ClassicTownWall? Of(string picture, string? campaign = null)
    {
        var name = Name(picture);
        return Families.Value.FirstOrDefault(family => family.Pattern.IsMatch(name) && (family.Wall.Campaign is not { } only || only == campaign)).Wall;
    }

    internal static string Name(string picture) => picture[(picture.LastIndexOfAny(['/', '\\']) + 1)..];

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
            case "ship":
                ClassicSteelWall.Plates(wall, plan, into, rusty: true);
                break;
            case "plates":
                ClassicSteelWall.Plates(wall, plan, into, rusty: false);
                break;
            case "base":
                ClassicSteelWall.Base(wall, plan, into);
                break;
            case "cloister":
                ClassicCloisterWall.Build(plan, into);
                break;
            case "shop":
                ClassicShopWall.Build(wall, plan, into);
                break;
            case ClassicGreatGate.Kind:
                ClassicGreatGate.Build(plan, into);
                break;
            case "blockhouse":
                ClassicBlockhouseWall.Build(wall, plan, into);
                break;
            case "tank":
                ClassicTankWall.Build(wall, plan, into);
                break;
            case "counter":
                ClassicCounterWall.Build(plan, into);
                break;
            case "tubes":
                ClassicRailWall.Tubes(wall, plan, into);
                break;
            case "logs":
                ClassicRailWall.Logs(wall, plan, into);
                break;
            case "screen":
                ClassicScreenWall.Build(plan, into);
                break;
            case "house" or "yard" or "partition":
                ClassicMudBrickWall.Build(wall, plan, into);
                break;
            default:
                throw new InvalidDataException($"Nobody builds walls of the kind {wall.Build}.");
        }
    }
}
