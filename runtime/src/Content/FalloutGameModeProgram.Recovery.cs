namespace OpenNV.Runtime.Content;

internal sealed partial class FalloutGameModeProgram
{
    internal bool CanRetryInitialPlayerDeathRead(Func<string, FalloutScriptFunction?> functions)
    {
        if (_lines.Count == 0 || !_lines[0][0].Equals("if", StringComparison.OrdinalIgnoreCase)) return false;
        var operand = _lines[0].Skip(1).SkipWhile(token => token == "(").FirstOrDefault();
        return operand is not null && operand.Split('.') is [var receiver, var operation] &&
            FalloutScriptBindings.IsPlayer(receiver) && operation.Equals("GetDead", StringComparison.OrdinalIgnoreCase) &&
            functions(operand) is { ReadOnly: true } && CanRetryMissingRead(operand, functions);
    }

    internal bool CanRetryMissingCommand(string command, Func<string, FalloutScriptFunction?> functions, int argumentCount = 2)
    {
        var found = false;
        var priorMutation = false;
        foreach (var tokens in _lines)
        {
            if (tokens[0].Equals(command, StringComparison.OrdinalIgnoreCase))
            {
                if (priorMutation || tokens.Length != argumentCount + 1) return false;
                if (tokens.Skip(1).Any(token => functions(token) is { ReadOnly: false } ||
                    token.Equals("eval", StringComparison.OrdinalIgnoreCase) || token.Equals("call", StringComparison.OrdinalIgnoreCase) ||
                    FalloutNvseNumericExpression.IsAssignment(token) || token is "++" or "--" or ".")) return false;
                found = true;
                // This exact command always failed in the legacy runtime. A
                // later alternative cannot follow an executed earlier effect.
                continue;
            }
            if (tokens[0].ToLowerInvariant() is not ("if" or "elseif" or "else" or "endif"))
            {
                priorMutation = true;
                continue;
            }
            foreach (var token in tokens.Skip(1))
                if (token.Equals("eval", StringComparison.OrdinalIgnoreCase) || token.Equals("call", StringComparison.OrdinalIgnoreCase) ||
                    FalloutNvseNumericExpression.IsAssignment(token) || token is "++" or "--" or "." || functions(token) is { ReadOnly: false })
                    return false;
        }
        return found;
    }

    // Legacy saves have no instruction cursor. Retry only a missing read that
    // necessarily preceded every mutation, without invoking any query here.
    internal bool CanRetryMissingRead(string operand, Func<string, FalloutScriptFunction?> functions)
    {
        if (functions(operand) is null) return false;
        var firstMutation = _lines.Count;
        for (var index = 0; index < _lines.Count; ++index)
            if (_lines[index][0].ToLowerInvariant() is not ("if" or "elseif" or "else" or "endif"))
            {
                firstMutation = index;
                break;
            }
        var occurrences = Enumerable.Range(0, _lines.Count).Where(index =>
            _lines[index].Contains(operand, StringComparer.OrdinalIgnoreCase)).ToArray();
        if (occurrences.Length == 0 || occurrences[0] > firstMutation) return false;
        var first = _lines[occurrences[0]];
        var assignment = first.Length >= 4 && first[0].Equals("set", StringComparison.OrdinalIgnoreCase) &&
            first[2].Equals("to", StringComparison.OrdinalIgnoreCase);
        if (occurrences[0] == firstMutation && !assignment) return false;
        // An unconditional first assignment stops at its first missing operand.
        // Otherwise later occurrences may follow already executed effects.
        var unconditional = occurrences[0] == 0 && assignment &&
            first.Skip(3).SkipWhile(token => token == "(").FirstOrDefault()?.Equals(operand, StringComparison.OrdinalIgnoreCase) == true;
        if (!unconditional && occurrences.Any(index => index > firstMutation)) return false;
        for (var index = 0; index <= occurrences[0]; ++index)
        {
            var tokens = _lines[index];
            var start = index == firstMutation ? 3 : 1;
            foreach (var token in tokens.Skip(start))
            {
                if (token.Equals("eval", StringComparison.OrdinalIgnoreCase) || token.Equals("call", StringComparison.OrdinalIgnoreCase) ||
                    FalloutNvseNumericExpression.IsAssignment(token) || token is "++" or "--" or ".") return false;
                if (!token.Equals(operand, StringComparison.OrdinalIgnoreCase) && functions(token) is { ReadOnly: false }) return false;
            }
        }
        return true;
    }
}
