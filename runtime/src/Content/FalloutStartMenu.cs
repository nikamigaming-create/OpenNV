namespace OpenNV.Runtime.Content;

// One title lifetime. A suspended page still owns the title, but it must
// release its input before the parent accepts another action.
internal sealed class FalloutStartMenu
{
    internal enum Phase { Indexing, Ready, Child, Loading, Failed, Retired }
    internal Phase State { get; private set; } = Phase.Indexing;
    internal string? Child { get; private set; }
    internal static IReadOnlyList<string> Actions { get; } = Array.AsReadOnly(new[]
        { "sContinue", "sNew", "sLoad", "sSettings", "sCrew", "sDownloads", "sQuit" });
    internal IReadOnlyList<string> Addons { get; private set; } = [];
    private bool _canContinue;
    private bool _bound;

    internal void CollectMenus(ISet<uint> codes)
    {
        if (State is not (Phase.Ready or Phase.Child)) return;
        codes.Add(4);
        codes.Add(1013);
    }

    internal void Bind(IEnumerable<string> plugins, bool canContinue)
    {
        if (State != Phase.Indexing) throw new InvalidOperationException("Title already initialized.");
        Addons = RuntimeLiveContentSource.ActiveAddons(plugins);
        _canContinue = canContinue;
        _bound = true;
        State = Phase.Ready;
    }

    internal bool Enabled(string action) => State switch
    {
        Phase.Failed => action == "sQuit",
        Phase.Ready => Actions.Contains(action) && (action != "sContinue" || _canContinue),
        _ => false,
    };

    internal void Open(string action)
    {
        if (!Enabled(action) || action is "sContinue" or "sQuit")
            throw new InvalidOperationException($"Cannot open {action} from {State}.");
        Child = action;
        State = Phase.Child;
    }

    internal void Return(string action)
    {
        if (State != Phase.Child || Child != action) throw new InvalidOperationException("Stale start-menu return.");
        Child = null;
        State = Phase.Ready;
    }

    internal void Loading()
    {
        if (State == Phase.Retired) throw new InvalidOperationException("Title is retired.");
        Child = null;
        State = Phase.Loading;
    }

    internal void Fail(bool retry)
    {
        if (State == Phase.Retired || retry && !_bound) throw new InvalidOperationException("No bound title to recover.");
        Child = null;
        State = retry ? Phase.Ready : Phase.Failed;
    }

    internal void Retire()
    {
        Child = null;
        State = Phase.Retired;
    }
}
