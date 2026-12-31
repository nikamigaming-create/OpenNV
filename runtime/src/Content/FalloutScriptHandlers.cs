namespace OpenNV.Runtime.Content;

/// <summary>Something that happens in play and that a script may ask to be told about.</summary>
internal enum FalloutScriptOccasion { Hit, HitWith, ActorEquip, Add, MenuOpen, MenuClose, Craft, LocationDiscovered, ProjectileImpact, AidUsed }

/// <summary>One occasion: whose it is, the two things it is about, and what the function is handed.</summary>
internal sealed record FalloutScriptHappening(FalloutScriptOccasion Occasion, FalloutFormKey? Caller, FalloutFormKey? First, FalloutFormKey? Second,
    IReadOnlyList<double> Arguments, uint Menu = 0)
{
    /// <summary>What holds only while the functions that are told of it run, such as the shot they may ask about.</summary>
    internal Func<IDisposable>? While { get; init; }
    /// <summary>Who runs the functions, where the occasion knows it only when its turn comes, and what to do with them afterwards.</summary>
    internal Func<FalloutFormKey?>? Stand { get; init; }
}

internal sealed record FalloutScriptHandlerState(FalloutScriptOccasion Occasion, FalloutFormKey Script, FalloutFormKey? First, FalloutFormKey? Second,
    uint? Menu, long Executions, string? Error);

// The functions that scripts have asked to be called when something happens. They hold names and not the world they were made in,
// as they outlive a change of place and a saved game being loaded. What happens is put in a row where it happens and told at the
// start of the next frame, when no script is running.
internal sealed class FalloutScriptHandlers
{
    private sealed class Handler(FalloutScriptOccasion occasion, FalloutFormKey script, FalloutFormKey? first, FalloutFormKey? second, uint? menu, int parameters)
    {
        internal readonly FalloutScriptOccasion Occasion = occasion;
        internal readonly FalloutFormKey Script = script;
        internal readonly FalloutFormKey? First = first, Second = second;
        internal readonly uint? Menu = menu;
        internal readonly int Parameters = parameters;
        internal long Executions;
        internal string? Error;
    }

    // Occasions that nobody gets round to telling, as in a loading screen, are not kept without end.
    private const int LongestRow = 1024;
    private readonly List<Handler> _handlers = [];
    private readonly Queue<(FalloutScriptHappening What, Handler[] Told)> _row = [];

    /// <summary>Looks at what only shows by comparing one frame with the last.</summary>
    internal Action? Watch { get; set; }
    internal int Pending => _row.Count;
    internal IReadOnlyList<FalloutScriptHandlerState> State => [.. _handlers.Select(handler =>
        new FalloutScriptHandlerState(handler.Occasion, handler.Script, handler.First, handler.Second, handler.Menu, handler.Executions, handler.Error))];

    internal bool Wants(FalloutScriptOccasion occasion) => _handlers.Exists(handler => handler.Occasion == occasion && handler.Error is null);

    /// <summary>Asks for a function to be told, or no longer. Asking twice is as good as once; taking away without a filter takes them all.</summary>
    internal void Set(FalloutPluginStack records, FalloutScriptOccasion occasion, FalloutFormKey script, bool add,
        FalloutFormKey? first = null, FalloutFormKey? second = null, uint? menu = null)
    {
        var definition = records.GetEffective(script);
        if (definition.Signature != "SCPT") throw new InvalidDataException("An event handler is not a script.");
        bool Same(Handler handler) => handler.Occasion == occasion && handler.Script == script && handler.First == first && handler.Second == second && handler.Menu == menu;
        if (!add)
        {
            var all = first is null && second is null && menu is null;
            _handlers.RemoveAll(handler => all ? handler.Occasion == occasion && handler.Script == script : Same(handler));
            return;
        }
        foreach (var filter in new[] { first, second }) if (filter is { } form) _ = records.GetEffective(form);
        if (_handlers.Exists(Same)) return;
        _handlers.Add(new(occasion, script, first, second, menu, FalloutUserFunction.Read(definition).Parameters.Count));
    }

    /// <summary>Puts an occasion in the row for everybody who asked for it. The world says whether a filter fits a thing.</summary>
    internal void Raise(FalloutScriptHappening what, Func<FalloutFormKey, FalloutFormKey?, bool> fits)
    {
        var told = _handlers.Where(handler => handler.Occasion == what.Occasion && handler.Error is null && (handler.Menu is null || handler.Menu == what.Menu) &&
            (handler.First is not { } first || fits(first, what.First)) && (handler.Second is not { } second || fits(second, what.Second))).ToArray();
        if (told.Length == 0) return;
        if (_row.Count == LongestRow)
        {
            var lost = _row.Dequeue().What;
            Console.WriteLine($"OPENNV_SCRIPT_EVENT_LOST occasion={lost.Occasion} first={lost.First} second={lost.Second}");
        }
        _row.Enqueue((what, told));
    }

    /// <summary>Tells what has happened since the last time. What the functions themselves bring about waits for the next.</summary>
    internal void Drain(FalloutUserFunctionInvoker invoke, double seconds)
    {
        for (var left = _row.Count; left > 0 && _row.Count > 0; left--)
        {
            var (what, told) = _row.Dequeue();
            try
            {
                using var around = what.While?.Invoke();
                var caller = what.Stand is { } stand ? stand() : what.Caller;
                foreach (var handler in told)
                {
                    if (handler.Error is not null || !_handlers.Contains(handler)) continue;
                    try
                    {
                        _ = invoke(handler.Script, caller, [.. what.Arguments.Take(handler.Parameters)], seconds);
                        ++handler.Executions;
                    }
                    catch (Exception error) when (Expected(error))
                    {
                        handler.Error = error.Message;
                        Console.WriteLine($"OPENNV_SCRIPT_EVENT_FAILED occasion={what.Occasion} script={handler.Script} reason={error.Message}");
                    }
                }
            }
            catch (Exception error) when (Expected(error))
            {
                Console.WriteLine($"OPENNV_SCRIPT_EVENT_UNBOUND occasion={what.Occasion} caller={what.Caller} reason={error.Message}");
            }
        }
    }

    /// <summary>Forgets what was about to be told, as when the world it happened in goes away. Who asked stays.</summary>
    internal void ForgetRow() => _row.Clear();

    private static bool Expected(Exception error) => error is InvalidDataException or NotSupportedException or InvalidOperationException or KeyNotFoundException or OverflowException;

    /// <summary>The names scripts use for occasions that any two things can be the filter of, or null for one this game does not send.</summary>
    internal static FalloutScriptOccasion? Named(string name) => name.ToLowerInvariant() switch
    {
        "onhit" => FalloutScriptOccasion.Hit,
        "onhitwith" => FalloutScriptOccasion.HitWith,
        "onactorequip" => FalloutScriptOccasion.ActorEquip,
        "onadd" => FalloutScriptOccasion.Add,
        _ => null,
    };
}
