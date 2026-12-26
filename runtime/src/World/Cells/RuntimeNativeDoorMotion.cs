using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativeDoorMotion : Node
{
    private readonly FalloutReferenceInstance _state;
    private readonly Action _changed;
    private readonly RuntimeNifControllerPlayer _controller;
    private readonly string _open, _close;
    private readonly IReadOnlyList<RuntimeNifControllerPlayer> _managed;
    private readonly Func<IReadOnlyList<FalloutObjectAnimationSnapshot>> _capture;
    private bool _captureBound;
    private Exception? _readyFailure;
    private bool? _next;

    internal static bool HasOpenClose(IReadOnlyList<RuntimeNifControllerPlayer> controllers) => controllers.Any(controller =>
        controller.HasSequence("Open") || controller.HasSequence("Close"));

    internal static bool OpensAndCloses(IReadOnlyList<RuntimeNifControllerPlayer> controllers) => controllers.Count(controller =>
        controller.HasSequence("Open") && controller.HasSequence("Close")) == 1;

    private RuntimeNativeDoorMotion(FalloutReferenceInstance state, RuntimeNifControllerPlayer controller,
        IReadOnlyList<RuntimeNifControllerPlayer> managed, string open, string close, Action changed)
    {
        _state = state;
        _changed = changed;
        _controller = controller;
        _open = open;
        _close = close;
        _managed = managed;
        _capture = () => managed.Select(value => value.CaptureObjectState()).OfType<FalloutObjectAnimationSnapshot>().ToArray();
    }

    internal static RuntimeNativeDoorMotion Attach(Node parent, FalloutReferenceInstance state,
        IReadOnlyList<RuntimeNifControllerPlayer> controllers, Action changed)
    {
        ArgumentNullException.ThrowIfNull(parent);
        ArgumentNullException.ThrowIfNull(state);
        ArgumentNullException.ThrowIfNull(controllers);
        ArgumentNullException.ThrowIfNull(changed);
        if (!GodotObject.IsInstanceValid(parent) || parent.IsQueuedForDeletion())
            throw new InvalidOperationException("Door motion has no live attachment owner.");
        // A Godot Node already exists when its managed constructor runs. Admit
        // every deterministic source/clock refusal before allocating that Node.
        var candidates = controllers.Where(controller =>
            controller.SequenceNames.Any(name => name.Equals("Open", StringComparison.OrdinalIgnoreCase)) &&
            controller.SequenceNames.Any(name => name.Equals("Close", StringComparison.OrdinalIgnoreCase))).ToArray();
        if (candidates.Length != 1) throw new NotSupportedException("Door has no unique source Open/Close controller.");
        var controller = candidates[0];
        var open = controller.SequenceNames.Single(name => name.Equals("Open", StringComparison.OrdinalIgnoreCase));
        var close = controller.SequenceNames.Single(name => name.Equals("Close", StringComparison.OrdinalIgnoreCase));
        controller.RequireManagedFiniteSequence(open);
        controller.RequireManagedFiniteSequence(close);
        RequireSavedSourceMatch(state, controller);
        var managed = controllers.Where(value => value.SourceController >= 0).ToArray();
        if (managed.GroupBy(value => (value.SourceSha256, value.SourceController)).Any(group => group.Count() != 1))
            throw new NotSupportedException($"Reference {state.Reference} has ambiguous source animation controllers.");
        var motion = new RuntimeNativeDoorMotion(state, controller, managed, open, close, changed);
        try
        {
            parent.AddChild(motion);
            if (motion.GetParent() != parent)
                throw new InvalidOperationException("Door motion attachment was rejected by its native parent.");
            // An attached live parent enters Ready during AddChild. Retain its
            // real callback failure instead of accepting Godot's log alone.
            if (motion._readyFailure is { } error)
                System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(error).Throw();
            return motion;
        }
        catch
        {
            if (GodotObject.IsInstanceValid(motion)) motion.Free();
            throw;
        }
    }

    internal static void RequireSavedSourceMatch(FalloutReferenceInstance state, RuntimeNifControllerPlayer controller)
    {
        if (state.DoorMotion is { } saved)
        {
            var clocks = state.CaptureObjectAnimations?.Invoke() ?? state.ObjectAnimations;
            saved.Validate(state.DoorOpen, clocks);
            if (saved.Controller != controller.SourceController ||
                !saved.Sha256.Equals(controller.SourceSha256, StringComparison.OrdinalIgnoreCase))
                throw new NotSupportedException("Saved door motion differs from its winning model controller.");
            var clock = clocks!.Single(value => value.Controller == saved.Controller &&
                value.Sha256.Equals(saved.Sha256, StringComparison.OrdinalIgnoreCase));
            controller.ValidateScriptState(clock);
            if (saved.ScriptSequence is null && !saved.Moving && (controller.IsPlayingState(clock) || clock.StartPending))
                throw new InvalidDataException("Saved settled door has an unfinished source animation.");
        }
    }
    public override void _Ready()
    {
        try
        {
            // A model can own other clocks beside Open/Close. Preserve every
            // saved controller before this full-model capture becomes current.
            var saved = _state.CaptureObjectAnimations?.Invoke() ?? _state.ObjectAnimations ?? [];
            var restored = saved.Select(clock =>
            {
                var controller = _managed.SingleOrDefault(value => value.SourceController == clock.Controller &&
                    value.SourceSha256.Equals(clock.Sha256, StringComparison.OrdinalIgnoreCase)) ??
                    throw new NotSupportedException($"Reference {_state.Reference} saved animation differs from its winning model.");
                controller.ValidateObjectState(clock);
                return (Controller: controller, Clock: clock);
            }).ToArray();
            foreach (var (controller, clock) in restored) controller.RestoreObjectState(clock);
            InitializeAtReady();
            // Exterior prefetch enters the tree before presentation residency.
            // Publishing DoorMotion therefore owns its real clocks even when
            // that prepared model is cancelled without ever being registered.
            _state.BindObjectAnimationCapture(_capture);
            _captureBound = true;
        }
        catch (Exception error)
        {
            _readyFailure = error;
            throw;
        }
    }

    public override void _ExitTree()
    {
        if (!_captureBound) return;
        _state.UnbindObjectAnimationCapture(_capture);
        _captureBound = false;
    }

    private void InitializeAtReady()
    {
        if (_state.DoorMotion is { } saved)
        {
            var clocks = _state.CaptureObjectAnimations?.Invoke() ?? _state.ObjectAnimations;
            saved.Validate(_state.DoorOpen, clocks);
            if (saved.Controller != _controller.SourceController ||
                !saved.Sha256.Equals(_controller.SourceSha256, StringComparison.OrdinalIgnoreCase))
                throw new NotSupportedException("Saved door motion differs from its winning model controller.");
            var clock = clocks!.Single(value => value.Controller == saved.Controller &&
                value.Sha256.Equals(saved.Sha256, StringComparison.OrdinalIgnoreCase));
            _controller.RestoreScriptState(clock);
            if (saved.ScriptSequence is null && !saved.Moving && (_controller.Playing || clock.StartPending))
                throw new InvalidDataException("Saved settled door has an unfinished source animation.");
            return;
        }
        var sequence = _state.DoorOpen ? _open : _close;
        _controller.RequestSourceSequence(sequence, 1);
        _controller.SeekSourceTime(_controller.SequenceRange(sequence).StopTime);
        _controller.SetProcess(false);
        _state.DoorMotion = new(_controller.SourceController, _controller.SourceSha256, _state.DoorOpen, false);
    }
    internal void Activate()
    {
        if (_state.DoorMotion?.Moving == true) return;
        SetOpen(!_state.DoorOpen);
    }

    internal int OpenState()
    {
        Synchronize();
        return (_state.DoorMotion ?? throw new InvalidOperationException("Door source state is absent.")).OpenState;
    }

    internal void SetOpen(bool open)
    {
        Synchronize();
        var previous = _state.DoorMotion ?? throw new InvalidOperationException("Door source state is absent.");
        // A door on its way finishes that first and then does what it was last told.
        if (previous.Moving)
        {
            _next = open == previous.Open ? null : open;
            return;
        }
        var requested = previous.Request(open);
        if (requested == previous) return;
        _next = null;
        _controller.RequestSourceSequence(open ? _open : _close, 1);
        if (_state.DoorOpen != open) _state.Happen(open ? "OnOpen" : "OnClose");
        _state.DoorOpen = open;
        _state.DoorMotion = requested;
    }

    internal void RequireScriptSelection(RuntimeNifControllerPlayer controller)
    {
        if (controller != _controller) return;
        // Whatever a script plays instead takes over from here; the door already counts as open or shut.
        if (_state.DoorMotion is { Moving: true } moving)
        {
            _state.DoorMotion = moving with { Moving = false };
            _next = null;
            _changed();
        }
    }

    internal void ScriptSelected(RuntimeNifControllerPlayer controller)
    {
        if (controller != _controller) return;
        var state = _state.DoorMotion ?? throw new InvalidOperationException("Door source state is absent.");
        var clock = _controller.CaptureScriptState() ?? throw new InvalidDataException("Scripted door has no retained source animation.");
        _state.DoorMotion = state with { ScriptSequence = clock.Sequence };
    }
    public override void _Process(double delta)
    {
        Synchronize();
    }

    internal void Synchronize()
    {
        var state = _state.DoorMotion ?? throw new InvalidOperationException("Door source state is absent.");
        if (state.ScriptSequence is not null)
        {
            // A source PlayGroup changes presentation without inventing a
            // gameplay Open/Close transition. Its saved object clock also owns
            // any queued successor and its actual completion.
            ScriptSelected(_controller);
            return;
        }
        if (!_controller.ActiveSequence!.Equals(state.Open ? _open : _close, StringComparison.OrdinalIgnoreCase))
            throw new NotSupportedException("Another animation command replaced the door's source motion.");
        if (!state.Moving || _controller.Playing) return;
        _state.DoorMotion = state with { Moving = false };
        _changed();
        GD.Print($"OPENNV_NATIVE_DOOR_MOTION reference={_state.Reference} open={_state.DoorOpen} sourceClock=complete");
        if (_next is { } next)
        {
            _next = null;
            SetOpen(next);
        }
    }
}
