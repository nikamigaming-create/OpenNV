using Godot;
using OpenNV.Runtime.Campaigns.Tactics.People;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Screens;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Views;

/// <summary>The player's hand on mouse and keys, in both views. What it wants of the squad goes to the controls.</summary>
internal sealed partial class TacticsHand : Node3D
{
    // A mouse that moves less than this while a button is down was meant to stay where it was, in dots.
    private const float Trembles = 6;
    private const float RadiansEachDot = .0022f;
    private const double SecondsBetweenCuts = .15;

    private readonly TacticsControls _controls;
    private readonly TacticsKeys _keys;
    private readonly TacticsOverhead _overhead = new() { Name = "Overhead" };
    private readonly TacticsEyes _eyes = new() { Name = "Eyes" };
    private readonly HashSet<Key> _held = [];
    private readonly TacticsBand _box = new();
    private TacticsPlay _play = null!;
    private TacticsPeople _people = null!;
    private TacticsPointer _pointer = null!;
    private TacticsSoldier? _led;
    private Vector2? _pressedAt;
    private double _nextCut;
    private bool _isFree, _isInside;

    internal bool IsAbove { get; private set; }
    /// <summary>Above which height the world is cut away. Null when all of it is shown.</summary>
    internal float? CutHeight { get; private set; }
    internal TacticsPointed Pointed { get; private set; }
    internal Vector2 PointedAt => IsAbove ? GetViewport().GetMousePosition() : GetViewport().GetVisibleRect().Size / 2;
    internal Camera3D? Observer { get; set; }
    internal Camera3D Camera => Observer ?? (IsAbove ? _overhead.Camera : _eyes.Camera);

    internal TacticsHand(TacticsControls controls, TacticsKeys keys, bool atEyeLevel)
    {
        (_controls, _keys, IsAbove) = (controls, keys, !atEyeLevel);
        AddChild(_overhead);
        AddChild(_eyes);
        var layer = new CanvasLayer { Layer = 1 };
        layer.AddChild(_box);
        AddChild(layer);
    }

    internal void Take(TacticsPlay play, TacticsPeople people)
    {
        (_play, _people, _pointer, _led) = (play, people, new(play), null);
        if (play.Squad.FirstOrDefault(soldier => soldier.IsHere) is { } first) _overhead.Focus = first.Spot.Metres();
        Begin();
    }

    /// <summary>Looks on and leads on as another hand did, whose squad has come here from a space that is counted from elsewhere.</summary>
    internal void GoOnFrom(TacticsHand other, Vector3 moved)
    {
        (IsAbove, _isInside) = (other.IsAbove, other._isInside);
        Begin();
        _overhead.GoOnFrom(other._overhead, moved);
        _held.UnionWith(other._held);
        if (!IsAbove)
        {
            Lead();
            _eyes.GoOnFrom(other._eyes);
        }
        Advance(0, free: true);
    }

    internal void SwitchView()
    {
        IsAbove = !IsAbove;
        if (IsAbove && _led is not null) _overhead.Focus = _people.PlaceOf(_led);
        Begin();
    }

    /// <summary>Begins to look from where the view is now.</summary>
    private void Begin()
    {
        if (_led is not null) _play.Command.LetGo(_led);
        (_led, _people.Within, _people.OnlySeen) = (null, null, IsAbove);
        (CutHeight, _nextCut, _pressedAt, _box.Visible) = (null, 0, null, false);
        _held.Clear();
        Input.MouseMode = Input.MouseModeEnum.Hidden;
        Camera.MakeCurrent();
    }

    /// <summary>What of the mission is in sight, for the small map.</summary>
    internal TacticsOutlook Outlook()
    {
        var edges = IsAbove ? _overhead.Seen().Select(place => place.Units()).ToArray() : [];
        var middle = IsAbove || _led is null ? _overhead.Focus.Units() : _led.Spot;
        return new(middle, edges, _people.IsShown);
    }

    internal void LookAt(Vector3 place) => _overhead.Focus = place;

    /// <summary>What only the views know how to do.</summary>
    internal bool Do(string function)
    {
        switch (function)
        {
            case "rotateLeft": _overhead.TurnStep(-1); return true;
            case "rotateRight": _overhead.TurnStep(1); return true;
            // These go on for as long as the key is held.
            case "scrollUp" or "scrollDown" or "scrollLeft" or "scrollRight": return true;
            default: return false;
        }
    }

    /// <param name="free">Whether nothing lies between the player and the world.</param>
    internal void Advance(double delta, bool free)
    {
        // A detached observer follows the running mission without taking the mouse,
        // assigning a squad member to the first-person view or sending movement.
        if (Observer is not null)
        {
            _isFree = false;
            _held.Clear();
            return;
        }
        _isFree = free;
        if (!free) _held.Clear();
        if (IsAbove) AdvanceAbove(delta);
        else AdvanceWithin(delta);
        var (from, to) = TacticsOverhead.Under(Camera, PointedAt);
        Pointed = _pointer.At(from, to, soldier => soldier != _led && _people.IsShown(soldier), CutHeight / TacticsPoint.Metres ?? float.PositiveInfinity);
    }

    private void AdvanceAbove(double delta)
    {
        var edge = EdgeUnderMouse();
        _overhead.Advance(new(Held(Key.Right) - Held(Key.Left) + edge.X, Held(Key.Up) - Held(Key.Down) - edge.Y), delta);
        _nextCut -= delta;
        if (_nextCut > 0) return;
        _nextCut = SecondsBetweenCuts;
        var those = _play.Command.Chosen.Count > 0 ? _play.Command.Chosen : _play.Command.Members;
        CutHeight = those.MinBy(soldier => soldier.Spot.Metres().DistanceSquaredTo(_overhead.Focus)) is { } nearest ? TacticsOverhead.CutOver(_play, nearest) : null;
    }

    /// <summary>Which edge of the window the mouse pushes against, to the right and down. Nothing once it has left the window.</summary>
    internal Vector2I EdgeUnderMouse()
    {
        if (!IsAbove || !_isFree || !_isInside) return Vector2I.Zero;
        var (mouse, last) = (GetViewport().GetMousePosition(), GetViewport().GetVisibleRect().Size - Vector2.One);
        return new((mouse.X >= last.X ? 1 : 0) - (mouse.X <= 0 ? 1 : 0), (mouse.Y >= last.Y ? 1 : 0) - (mouse.Y <= 0 ? 1 : 0));
    }

    public override void _Notification(int what)
    {
        if (what == NotificationWMMouseEnter) _isInside = true;
        else if (what == NotificationWMMouseExit) _isInside = false;
    }

    private void AdvanceWithin(double delta)
    {
        Lead();
        // While a window is open the mouse belongs to it.
        var wanted = _isFree ? Input.MouseModeEnum.Captured : Input.MouseModeEnum.Hidden;
        if (Input.MouseMode != wanted) Input.MouseMode = wanted;
        if (_led is null) return;
        if (_isFree) _eyes.Lead(_play.Command, _led, new(Held(Key.D) - Held(Key.A), Held(Key.W) - Held(Key.S)), _held.Contains(Key.Shift));
        _eyes.Advance(_led, _people.PlaceOf(_led), delta);
    }

    /// <summary>At eye level the player is whoever is chosen first, and the others come along.</summary>
    private void Lead()
    {
        var leader = _play.Command.Chosen.FirstOrDefault() ?? _play.Command.Members.FirstOrDefault(soldier => soldier.IsHere);
        if (leader == _led) return;
        if (_led is not null) _play.Command.LetGo(_led);
        (_led, _people.Within) = (leader, leader?.Slot);
        if (leader is null) return;
        _play.Command.Choose([leader]);
        _play.Command.LeadBy(leader);
        _eyes.LookWith(leader);
    }

    private int Held(Key key) => _held.Contains(key) ? 1 : 0;

    public override void _UnhandledInput(InputEvent @event)
    {
        if (_play is null) return;
        switch (@event)
        {
            case InputEventKey { Pressed: false } key: _held.Remove(key.Keycode); break;
            case InputEventKey { Echo: false } key when _isFree: Press(key); break;
            // The keys that open windows also lead from one to the other and close them.
            case InputEventKey { Echo: false } key: _controls.Do([.. _keys.FunctionsOf(key).Where(TacticsWindows.IsWindow)]); break;
            case InputEventMouseButton button when _isFree && IsAbove: Press(button); break;
            case InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } when _isFree: Strike(); break;
            case InputEventMouseMotion motion when _isFree && IsAbove: Move(motion); break;
            case InputEventMouseMotion motion when _isFree: _eyes.Turn(motion.Relative * RadiansEachDot); break;
        }
    }

    private void Press(InputEventKey key)
    {
        _held.Add(key.Keycode);
        var isPlain = !key.AltPressed && !key.CtrlPressed;
        if (key.Keycode == Key.V && isPlain) SwitchView();
        else if (IsAbove || !AtEyeLevel(key.Keycode, isPlain)) _controls.Do(_keys.FunctionsOf(key));
    }

    /// <summary>At eye level some keys walk and use, as they do in every game that is played that way.</summary>
    private bool AtEyeLevel(Key key, bool isPlain)
    {
        switch (key)
        {
            case Key.W or Key.A or Key.S or Key.D when isPlain: return true;
            case Key.Shift or Key.Alt: return true;
            case Key.Ctrl: _controls.Do(_led?.Stance == TacticsStance.Crouch ? "stand" : "crouch"); return true;
            case Key.E when isPlain:
                if (_led is not null && !Climbs()) _controls.Click(Pointed, runs: false, more: false);
                return true;
            default: return false;
        }
    }

    /// <summary>Whoever uses nothing in particular beside a ladder climbs it.</summary>
    private bool Climbs() => Pointed.Target is TacticsTarget.Ground or TacticsTarget.Nothing && _play.Legs.Climb(_led!);

    /// <summary>At eye level one hits what one aims at.</summary>
    private void Strike()
    {
        if (Pointed is { Target: TacticsTarget.Person } at && _play.Soldier(at.Slot) is { IsHere: true } other && other.Sheet.Player != TacticsPlay.Human) _play.Command.Attack(other, at.Part);
    }

    private void Press(InputEventMouseButton button)
    {
        switch (button)
        {
            case { Pressed: true, ButtonIndex: MouseButton.WheelUp }: _overhead.Zoom(-1); break;
            case { Pressed: true, ButtonIndex: MouseButton.WheelDown }: _overhead.Zoom(1); break;
            case { Pressed: true, ButtonIndex: MouseButton.Left }: _pressedAt = button.Position; break;
            case { Pressed: false, ButtonIndex: MouseButton.Left } when _pressedAt is { } from:
                (_pressedAt, _box.Visible) = (null, false);
                if (from.DistanceTo(button.Position) > Trembles) ChooseWithin(new Rect2(from, button.Position - from).Abs(), button.ShiftPressed);
                else _controls.Click(Pointed, runs: button.CtrlPressed || button.DoubleClick, more: button.ShiftPressed);
                break;
        }
    }

    private void Move(InputEventMouseMotion motion)
    {
        if ((motion.ButtonMask & (MouseButtonMask.Right | MouseButtonMask.Middle)) != 0) _overhead.Turn(motion.Relative);
        if (_pressedAt is not { } from) return;
        if (from.DistanceTo(motion.Position) > Trembles) _box.Show(new Rect2(from, motion.Position - from).Abs());
        else _box.Hide();
    }

    private void ChooseWithin(Rect2 box, bool more)
    {
        var inside = _play.Command.Members.Where(soldier => soldier.IsHere && box.HasPoint(Camera.UnprojectPosition(_people.PlaceOf(soldier) + Vector3.Up))).ToArray();
        if (inside.Length > 0) _play.Command.Choose(inside, more);
    }
}
