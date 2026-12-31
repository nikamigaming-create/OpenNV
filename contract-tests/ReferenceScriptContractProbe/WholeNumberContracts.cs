using OpenNV.Runtime.Content;

/// <summary>Whole numbers in scripts, with the answers the original gives.</summary>
internal static class WholeNumberContracts
{
    internal static void Run()
    {
        foreach (var (text, expected) in new[]
        {
            ("7 / 2", 3d), ("7.0 / 2", 3.5), ("1 / 4 * 8", 0), ("-7 / 2", -3), ("1.5 * 3 / 2", 2.25), ("7 / 2 * 1.0", 3), ("level / 4", 12.5), ("9 / level", .18),
        })
        {
            var tokens = FalloutGameModeProgram.Tokens(text);
            double Variable(string name) => name == "level" ? 50 : throw new InvalidDataException(name);
            var plain = FalloutGameModeProgram.Evaluate(tokens, Variable);
            var typed = FalloutNvseNumericExpression.EvaluateValue(tokens, new(name => Variable(name), (_, _) => { }), nvseLogical: false).Number;
            if (Math.Abs(plain - expected) > 1e-9 || Math.Abs(typed - expected) > 1e-9)
                throw new InvalidDataException($"{text} is {expected} in the original, not {plain} or {typed}.");
        }
        Console.WriteLine("Whole numbers in scripts: passed");
    }
}
