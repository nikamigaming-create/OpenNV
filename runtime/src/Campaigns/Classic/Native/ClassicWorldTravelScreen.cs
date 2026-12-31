using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Overland travel is offered only after walking onto a source world grid.</summary>
internal sealed partial class ClassicWorldTravelScreen : Control
{
    private static readonly Rect2 Chart = new(22, 22, 450, 440);
    private static readonly Rect2 Up = new(502, 143, 32, 20), Down = new(584, 143, 31, 20);
    private static readonly Rect2 Return = new(501, 282, 48, 26), Go = new(552, 282, 63, 26);
    private const int Rows = 5;
    private ClassicPlayerSession _player = null!;
    private ClassicTravelStop[] _offers = [];
    private Texture2D _plate = null!, _button = null!, _pressed = null!, _up = null!, _down = null!;
    private Texture2D _target = null!, _site = null!;
    private Texture2D[] _tiles = [];
    private ClassicOwnedFont _font = null!;
    private int _columns, _selected;
    private int Top => _selected / Rows * Rows;
    private Action<ClassicMapExit> _travel = null!;
    private bool _showing, _paused;
    private Input.MouseModeEnum _mouse;
    private Vector2 _extent, _origin;
    private float _scale, _fit;
    private string? _failure;
    /// <summary>How far a journey has come, for the report of one that never ends.</summary>
    internal string State => $"underway={_underway} departed={_departed} refused={_failure}";
    private int _held = -1;
    private Vector2? _drag;
    private bool _moving, _underway, _departed;
    private Action<Action> _leave = null!;
    private ClassicArtCache _art = null!;
    private Func<ClassicPlayerBody?> _walker = null!;

    internal void Configure(ClassicArtCache art, ClassicPlayerSession player, Func<ClassicPlayerBody?> walker, Action<Action> leave, Action<ClassicMapExit> travel)
    {
        _player = player;
        _art = art;
        _walker = walker;
        _leave = leave;
        _offers = player.WorldDestinations();
        if (_offers.Length == 0) throw new InvalidDataException("No other overland destinations were found.");
        _travel = travel;
        Name = "ClassicWorldTravel";
        ProcessMode = ProcessModeEnum.Always;
        TextureFilter = TextureFilterEnum.Nearest;
        MouseFilter = MouseFilterEnum.Stop;
        _font = new(art.Read("font1.aaf"), art.Read("color.pal"), 992);
        Texture2D Interface(string name) => art.Frame($"art/intrface/{name}.frm").Texture;
        _plate = Interface("wmapbox");
        _button = Interface("lilredup");
        _pressed = Interface("lilreddn");
        _up = Interface("uparwoff");
        _down = Interface("dnarwoff");
        _target = Interface("wmaptarg");
        _site = Interface("wmaploc");
        Size = _plate.GetSize();
        var map = player.Catalog.TravelArt();
        _columns = map.Columns;
        _tiles = map.Paths.Select(path => art.Frame(path).Texture).ToArray();
        var tile = _tiles[0].GetSize();
        if (Size != new Vector2(640, 480) || _tiles.Any(image => image.GetSize() != tile))
            throw new InvalidDataException("Inconsistent world map artwork.");
        _extent = new(tile.X * _columns, tile.Y * (_tiles.Length / _columns));
        _fit = Math.Max(Chart.Size.X / _extent.X, Chart.Size.Y / _extent.Y);
        _scale = _fit;
        Center(_extent * .5f);
        SelectStop(0);
        GetViewport().SizeChanged += Resize;
        Resize();
        _paused = GetTree().Paused;
        _mouse = Input.MouseMode;
        _showing = true;
        Input.MouseMode = Input.MouseModeEnum.Visible;
        GetTree().Paused = true;
    }

    private void Resize()
    {
        var canvas = ClassicCanvas.Bounds(this);
        var scale = Math.Min(canvas.Size.X / Size.X, canvas.Size.Y / Size.Y);
        Scale = new(scale, scale);
        Position = (canvas.GetCenter() - Size * scale * .5f).Round();
    }

    private void Center(Vector2 where)
    {
        var offset = Chart.GetCenter() - where * _scale;
        _origin = offset.Clamp((Chart.End - _extent * _scale).Min(Chart.Position), Chart.Position);
        QueueRedraw();
    }

    private void SelectStop(int index)
    {
        _selected = Math.Clamp(index, 0, _offers.Length - 1);
        _failure = null;
        if (_offers[_selected] is { X: { } x, Y: { } y }) Center(new(x, y));
        QueueRedraw();
    }

    private static Rect2 Row(int i) => new(502, 164 + i * 23, 113, 22);

    public override void _Draw()
    {
        if (!_showing || _underway) return;
        DrawRect(new Rect2(-Position / Scale, ClassicCanvas.Bounds(this).Size / Scale), new Color("0c0d0c"));
        for (var index = 0; index < _tiles.Length; index++)
        {
            var tile = _tiles[index];
            var size = tile.GetSize() * _scale;
            var start = _origin + new Vector2(index % _columns, index / _columns) * size;
            var visible = Chart.Intersection(new(start, size));
            if (!visible.HasArea()) continue;
            var rect = new Rect2(visible.Position.Round(), visible.End.Round() - visible.Position.Round());
            DrawTextureRectRegion(tile, rect, new Rect2((visible.Position - start) / _scale, visible.Size / _scale));
        }
        foreach (var stop in _offers)
        {
            if (stop is not { X: { } x, Y: { } y }) continue;
            var center = (_origin + new Vector2(x, y) * _scale).Round();
            if (!Chart.Grow(-6).HasPoint(center)) continue;
            var marker = stop == _offers[_selected] ? _target : _site;
            DrawTexture(marker, (center - marker.GetSize() * .5f).Round());
        }
        if (_player.WorldPosition is { } here)
        {
            var at = (_origin + new Vector2(here.X, here.Y) * _scale).Round();
            DrawLine(at - new Vector2(6, 0), at + new Vector2(7, 0), Colors.Red);
            DrawLine(at - new Vector2(0, 6), at + new Vector2(0, 7), Colors.Red);
        }
        DrawTexture(_plate, Vector2.Zero);
        DrawRect(new Rect2(500, 140, 118, 171), new Color("131a11"));
        DrawRect(new Rect2(500, 140, 118, 171), new Color("4a4838"), false);
        DrawTexture(_up, Up.GetCenter() - _up.GetSize() / 2);
        DrawTexture(_down, Down.GetCenter() - _down.GetSize() / 2);
        Label($"{_selected + 1} / {_offers.Length}", new(530, 142, 57, 20));
        for (var index = 0; index < Rows && Top + index < _offers.Length; index++)
        {
            var row = Row(index);
            if (Top + index == _selected) DrawRect(row, new Color("294126"));
            DrawTexture(_held == index ? _pressed : _button, row.Position + new Vector2(2, 3));
            var next = _offers[Top + index];
            var caption = _offers.Count(other => other.Area == next.Area) > 1 ? next.Name : next.Area;
            Label(caption, new(row.Position + new Vector2(20, 0), new(91, 22)));
        }
        Bevel(Return, "Back");
        Bevel(Go, "Travel");
        var bar = new Rect2(34, 418, 426, 32);
        DrawRect(bar, new Color("0d160ef6"));
        DrawRect(bar, new Color("564f37"), false);
        var choice = _offers[_selected];
        var subtitle = choice.Area == choice.Name ? choice.Area : $"{choice.Area}  /  {choice.Name}";
        Label(_failure ?? subtitle, bar.Grow(-3));
    }

    private void Label(string text, Rect2 box) =>
        _font.Draw(this, text, box, HorizontalAlignment.Center, VerticalAlignment.Center, 2);

    private void Bevel(Rect2 box, string text)
    {
        DrawRect(box, new Color("121815"));
        DrawLine(box.Position, new(box.End.X, box.Position.Y), new Color("635c42"));
        DrawLine(box.Position, new(box.Position.X, box.End.Y), new Color("454834"));
        DrawLine(new(box.Position.X, box.End.Y), box.End, Colors.Black, 2);
        Label(text, box);
    }

    public override void _Input(InputEvent input)
    {
        if (!_showing || _underway) return;
        if (input is InputEventKey { Pressed: true, Echo: false } key)
        {
            GetViewport().SetInputAsHandled();
            switch (key.Keycode)
            {
                case Key.Up:
                    SelectStop(_selected - 1);
                    break;
                case Key.Down:
                    SelectStop(_selected + 1);
                    break;
                case Key.Pageup:
                    SelectStop(_selected - Rows);
                    break;
                case Key.Pagedown:
                    SelectStop(_selected + Rows);
                    break;
                case Key.Enter or Key.KpEnter:
                    Finish(true);
                    break;
                case Key.Escape:
                    Finish(false);
                    break;
            }
            return;
        }
        if (input is not InputEventMouse mouse) return;
        GetViewport().SetInputAsHandled();
        var point = GetGlobalTransformWithCanvas().AffineInverse() * mouse.Position;
        if (input is InputEventMouseMotion && _drag is { } anchor)
        {
            var shift = point - anchor;
            if (!_moving && shift.LengthSquared() < 9) return;
            _moving = true;
            _drag = point;
            Center((Chart.GetCenter() - _origin - shift) / _scale);
        }
        if (input is not InputEventMouseButton click) return;
        if (click is { Pressed: true, ButtonIndex: MouseButton.WheelUp or MouseButton.WheelDown })
        {
            var direction = click.ButtonIndex == MouseButton.WheelUp ? 1 : -1;
            if (!Chart.HasPoint(point))
            {
                SelectStop(_selected - direction);
                return;
            }
            var under = (point - _origin) / _scale;
            _scale = Math.Clamp(_scale * (direction > 0 ? 1.35f : 1 / 1.35f), _fit, Math.Max(_fit, 1.5f));
            Center(under + (Chart.GetCenter() - point) / _scale);
        }
        if (click.ButtonIndex != MouseButton.Left) return;
        if (click.Pressed)
        {
            _moving = false;
            if (Chart.HasPoint(point)) _drag = point;
            for (var index = 0; index < Rows && Top + index < _offers.Length; index++)
                if (Row(index).HasPoint(point))
                {
                    _held = index;
                    SelectStop(Top + index);
                    return;
                }
            return;
        }
        var drag = _drag;
        _drag = null;
        _held = -1;
        QueueRedraw();
        if (_moving) return;
        if (drag is not null)
        {
            for (var i = 0; i < _offers.Length; i++)
                if (_offers[i] is { X: { } x, Y: { } y } &&
                    point.DistanceTo(_origin + new Vector2(x, y) * _scale) <= 7)
                {
                    SelectStop(i);
                    return;
                }
            // Anywhere else is open country to walk through.
            var spot = (point - _origin) / _scale;
            Travel(spot, () =>
            {
                _offers = _player.WorldDestinations();
                _selected = Math.Clamp(_selected, 0, _offers.Length - 1);
                QueueRedraw();
            });
        }
        else if (Up.HasPoint(point)) SelectStop(Top - Rows);
        else if (Down.HasPoint(point)) SelectStop(Top + Rows);
        else if (Return.HasPoint(point)) Finish(false);
        else if (Go.HasPoint(point)) Finish(true);
    }

    private void Refuse(Exception error)
    {
        _failure = error.Message;
        QueueRedraw();
        GD.PushError($"OPENNV_CLASSIC_JOURNEY_REFUSED {error}");
    }

    private void Finish(bool accept)
    {
        ClassicMapExit? target;
        try { target = accept ? _player.ChooseDestination(_offers[_selected]) : null; }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or
            FileNotFoundException or NotSupportedException)
        {
            Refuse(error);
            return;
        }
        if (target is not null && _offers[_selected] is { X: { } x, Y: { } y }) Travel(new(x, y), () => Close(target));
        else Close(target);
    }

    private void Close(ClassicMapExit? target)
    {
        Restore();
        QueueFree();
        if (target is null) _player.StepOut();
        if (target is not null) _travel(target);
    }

    // Shows the way there before anything happens at its end.
    private void Travel(Vector2 to, Action arrived)
    {
        var start = _player.WorldPosition ?? _player.TownPosition;
        if (start is not { } from || new Vector2(from.X, from.Y).DistanceTo(to) < 4)
        {
            arrived();
            return;
        }
        ClassicPlayerBody? body = null;
        try { body = _walker(); }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or FileNotFoundException)
        {
            GD.PushWarning("Traveller: " + error.Message);
        }
        // The way there is gone first, up to where it ends or somebody is met; then it is shown.
        var car = _player.Driven(from, ((int)to.X, (int)to.Y));
        ClassicRoadTrip trip;
        try { trip = _player.SetOff((int)to.X, (int)to.Y); }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException)
        {
            Refuse(error);
            return;
        }
        var goal = to;
        var whole = new Vector2(from.X, from.Y).DistanceTo(to);
        to = new(trip.End.X, trip.End.Y);
        car = Math.Min(1, car * whole / Math.Max(1, new Vector2(from.X, from.Y).DistanceTo(to)));
        _failure = null;
        _underway = true;
        QueueRedraw();
        void Set(Action go)
        {
            if (_departed) go();
            else
            {
                _departed = true;
                _leave(go);
            }
        }
        Set(() =>
        {
            var drive = new ClassicWorldDrive();
            GetParent().AddChild(drive);
            drive.Configure(_tiles.Cast<ImageTexture>().ToArray(), _columns, new(from.X, from.Y), to, car, body,
                _offers.Where(stop => stop is { X: not null, Y: not null }).Select(stop => (stop.Area, new Vector2(stop.X!.Value, stop.Y!.Value))).Distinct(),
                () =>
                {
                    if (trip.Over) Close(null);
                    else if (trip.Meeting is { } meeting) Face(meeting, goal, arrived);
                    else
                    {
                        _underway = false;
                        QueueRedraw();
                        arrived();
                    }
                });
        });
    }

    // Whoever is seen in time can be left alone; the journey then goes on.
    private void Face(ClassicRoadMeeting meeting, Vector2 goal, Action arrived)
    {
        var meet = meeting.Sight is null;
        void Go()
        {
            if (!meet)
            {
                _underway = false;
                Travel(goal, arrived);
                return;
            }
            ClassicMapExit exit;
            try { exit = _player.Meet(meeting); }
            catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or FileNotFoundException)
            {
                _underway = false;
                Refuse(error);
                return;
            }
            Close(exit);
        }
        if (meet)
        {
            Go();
            return;
        }
        var choice = ClassicChoiceScreen.Open(GetParent(), _art, () => (_player.Catalog.Said("worldmap", 2999) ?? "Do you wish to encounter:", meeting.Sight!,
            [new("Go there", ""), new("Go round", "")]), index =>
            {
                meet = index == 0;
                return false;
            });
        choice.TreeExited += () =>
        {
            if (IsInsideTree()) Go();
        };
    }

    private void Restore()
    {
        if (!_showing) return;
        _showing = false;
        GetTree().Paused = _paused;
        Input.MouseMode = _mouse;
    }

    public override void _ExitTree()
    {
        GetViewport().SizeChanged -= Resize;
        Restore();
    }
}
