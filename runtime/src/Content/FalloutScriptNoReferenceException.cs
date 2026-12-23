namespace OpenNV.Runtime.Content;

/// <summary>
/// A script asked something of a reference variable that holds nobody. The game's own scripts stop there for that run and start again at the
/// next, so this ends the run and is no fault of the script.
/// </summary>
internal sealed class FalloutScriptNoReferenceException(string name) : Exception($"Script reference variable {name} holds nobody yet.")
{
    internal string Variable { get; } = name;
}
