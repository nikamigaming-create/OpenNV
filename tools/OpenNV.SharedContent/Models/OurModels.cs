namespace OpenNV.SharedContent.Models;

/// <summary>Our configuration calls a model of ours "own:name", and one of the owned games by its path.</summary>
internal static class OurModels
{
    private const string Mark = "own:";

    internal static bool IsOurs(string model) => model.StartsWith(Mark, StringComparison.Ordinal);

    internal static string Name(string model) => model[Mark.Length..];
}
