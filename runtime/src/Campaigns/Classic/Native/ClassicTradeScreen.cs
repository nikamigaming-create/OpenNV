using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>Both sides' goods, what is laid on the table, and what it is worth.</summary>
internal sealed partial class ClassicTradeScreen : Control
{
    private const int Rows = 13, Column = 300;
    private static readonly Rect2 Offer = new(196, 262, 110, 22), Leave = new(314, 262, 110, 22);
    private static readonly Color Green = new("86f498"), Cream = new("fbeabc"), Dim = new("6f8a77");
    private ClassicOwnedFont _font = null!;
    private ClassicPlayerSession _player = null!;
    private int _merchant;
    private readonly Dictionary<string, int>[] _laid = [[], []];
    private readonly int[] _top = [0, 0];
    private string _note = "Click to add one. Shift-click adds all. Right-click takes one back.";
    private bool _paused;

    internal static ClassicTradeScreen Open(Node owner, ClassicArtCache art, ClassicPlayerSession player, int merchant)
    {
        var layer = new CanvasLayer { Name = "ClassicTradeLayer", Layer = 10, ProcessMode = ProcessModeEnum.Always };
        owner.AddChild(layer);
        var screen = new ClassicTradeScreen
        {
            Name = "ClassicTrade",
            ProcessMode = ProcessModeEnum.Always,
            TextureFilter = TextureFilterEnum.Nearest,
            MouseFilter = MouseFilterEnum.Stop,
            Size = new(620, 296),
            _font = new(art.Read("font1.aaf"), art.Read("color.pal"), 32767),
            _player = player,
            _merchant = merchant,
        };
        layer.AddChild(screen);
        screen.TreeExiting += layer.QueueFree;
        screen._paused = screen.GetTree().Paused;
        screen.GetTree().Paused = true;
        screen.GetViewport().SizeChanged += screen.Fit;
        screen.Fit();
        return screen;
    }

    private IReadOnlyList<ClassicInventoryEntry> Goods(int side) => side == 0 ? _player.Inventory.Pockets(_merchant) : _player.Inventory.Carried;
    private (ClassicInventoryEntry Entry, int Amount)[] Laid(int side) => [.. Goods(side).Where(row => _laid[side].GetValueOrDefault(row.Id) > 0).Select(row => (row, Math.Min(row.Amount, _laid[side][row.Id])))];
    private Rect2 Line(int side, int index) => new(8 + side * (Column + 4), 36 + (index - _top[side]) * 16, Column, 15);

    private void Fit()
    {
        var canvas = ClassicCanvas.Bounds(this);
        var scale = Math.Max(1, Math.Min(canvas.Size.X / 640, canvas.Size.Y / 480));
        Scale = new(scale, scale);
        Position = (canvas.GetCenter() - Size * scale / 2).Round();
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (_font is null) return;
        DrawRect(new Rect2(Vector2.Zero, Size), new Color("0d1514fa"));
        DrawRect(new Rect2(Vector2.Zero, Size), new Color("847557"), false);
        for (var side = 0; side < 2; side++)
        {
            var left = 8 + side * (Column + 4);
            _font.Draw(this, side == 0 ? _player.Inventory.HostName(_merchant) : "You", new Rect2(left, 8, Column, _font.LineHeight), maximumLines: 1, tint: Cream);
            _font.Draw(this, side == 0 ? $"Price {_player.Price(_merchant, Laid(0))}" : $"Offer {Laid(1).Sum(row => _player.Worth(row.Entry, row.Amount))}",
                new Rect2(left, 8, Column - 6, _font.LineHeight), HorizontalAlignment.Right, maximumLines: 1, tint: Cream);
            var goods = Goods(side);
            _top[side] = Math.Clamp(_top[side], 0, Math.Max(0, goods.Count - Rows));
            for (var index = _top[side]; index < Math.Min(goods.Count, _top[side] + Rows); index++)
            {
                var row = Line(side, index);
                var item = goods[index];
                var laid = _laid[side].GetValueOrDefault(item.Id);
                DrawRect(row, laid > 0 ? new Color("384a39") : new Color("121d17"));
                _font.Draw(this, item.Definition.Name, new Rect2(row.Position + new Vector2(4, 1), new(Column - 90, _font.LineHeight)), maximumLines: 1, tint: laid > 0 ? Cream : Green);
                _font.Draw(this, laid > 0 ? $"{laid} of {item.Amount}" : item.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
                    new Rect2(row.End.X - 86, row.Position.Y + 1, 82, _font.LineHeight), HorizontalAlignment.Right, maximumLines: 1, tint: laid > 0 ? Cream : Dim);
            }
        }
        _font.Draw(this, _note, new Rect2(8, 246, 604, _font.LineHeight), HorizontalAlignment.Center, maximumLines: 1, tint: Dim);
        foreach (var (box, text) in new[] { (Offer, "Offer"), (Leave, "Done") })
        {
            DrawRect(box, new Color("1c2b20"));
            DrawRect(box, new Color("635c42"), false);
            _font.Draw(this, text, box, HorizontalAlignment.Center, VerticalAlignment.Center, 1, tint: Green);
        }
    }

    private void Propose()
    {
        try
        {
            _note = _player.Trade([.. Laid(0).Select(row => (row.Entry.Id, row.Amount))], [.. Laid(1).Select(row => (row.Entry.Id, row.Amount))]) ?? "It's a deal.";
            if (_note == "It's a deal.") foreach (var side in _laid) side.Clear();
        }
        catch (Exception error) when (error is InvalidDataException or InvalidOperationException or NotSupportedException or OverflowException)
        {
            _note = error.Message;
        }
        QueueRedraw();
    }

    internal void Close()
    {
        if (IsQueuedForDeletion()) return;
        GetTree().Paused = _paused;
        QueueFree();
    }

    public override void _Input(InputEvent input)
    {
        if (_font is null || IsQueuedForDeletion()) return;
        if (input is InputEventKey { Pressed: true } key)
        {
            GetViewport().SetInputAsHandled();
            if (key.PhysicalKeycode == Key.Escape) Close();
            else if (key.PhysicalKeycode is Key.Enter or Key.KpEnter) Propose();
            return;
        }
        if (input is not InputEventMouse mouse) return;
        GetViewport().SetInputAsHandled();
        if (input is not InputEventMouseButton { Pressed: true } click) return;
        var point = GetGlobalTransformWithCanvas().AffineInverse() * mouse.Position;
        if (Offer.HasPoint(point))
        {
            Propose();
            return;
        }
        if (Leave.HasPoint(point))
        {
            Close();
            return;
        }
        for (var side = 0; side < 2; side++)
        {
            if (!new Rect2(8 + side * (Column + 4), 36, Column, Rows * 16).HasPoint(point)) continue;
            if (click.ButtonIndex is MouseButton.WheelUp or MouseButton.WheelDown)
            {
                _top[side] += click.ButtonIndex == MouseButton.WheelUp ? -2 : 2;
                QueueRedraw();
                return;
            }
            var goods = Goods(side);
            for (var index = _top[side]; index < Math.Min(goods.Count, _top[side] + Rows); index++)
            {
                if (!Line(side, index).HasPoint(point)) continue;
                var laid = _laid[side].GetValueOrDefault(goods[index].Id) + (click.ButtonIndex == MouseButton.Right ? -1 : 1);
                _laid[side][goods[index].Id] = click.ShiftPressed ? click.ButtonIndex == MouseButton.Right ? 0 : goods[index].Amount : Math.Clamp(laid, 0, goods[index].Amount);
                QueueRedraw();
                return;
            }
        }
    }

    public override void _ExitTree()
    {
        if (_font is not null) GetViewport().SizeChanged -= Fit;
    }
}
