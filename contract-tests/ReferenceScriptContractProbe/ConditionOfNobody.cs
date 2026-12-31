/// <summary>A condition about somebody it does not name, or about something no file holds, may be refused or answered with nothing. It may never
/// be true of whoever happens to be asked.</summary>
internal static class ConditionOfNobody
{
    internal static void NotTrue(Func<float> evaluate)
    {
        float value;
        try { value = evaluate(); }
        catch (Exception error) when (error is NotSupportedException or InvalidDataException) { return; }
        if (value != 0 && !float.IsNaN(value)) throw new InvalidDataException($"A condition about nobody was answered with {value}.");
    }
}
