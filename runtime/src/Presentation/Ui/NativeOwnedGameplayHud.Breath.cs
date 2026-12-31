using System.Xml.Linq;
using Godot;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>
/// The breath of somebody under water. The games keep a place for it on their display and fill it with a small moving model; this fills the same
/// place, in the same size and colour, with a ring that empties.
/// </summary>
internal partial class NativeOwnedGameplayHud
{
    private float _breathSize;
    private float? _breath;

    /// <summary>What is left of the breath, or null above the water.</summary>
    internal Func<float?>? Breath { get; init; }

    private void InitializeBreath(XElement source)
    {
        var place = source.Elements().FirstOrDefault(tile => (string?)tile.Attribute("name") == "BreathMeter");
        _breathSize = float.TryParse(place?.Element("width")?.Value, System.Globalization.CultureInfo.InvariantCulture, out var width) ? width : 0;
    }

    private void UpdateBreath()
    {
        var now = _breathSize > 0 ? Breath?.Invoke() : null;
        if (now == _breath) return;
        _breath = now;
        QueueRedraw();
    }

    private void DrawBreath()
    {
        if (_breath is not { } left || _hp is null) return;
        var colour = _tiles.DrawingColor(_hp) with { A = 1 };
        var radius = _breathSize / 2 - 4;
        var middle = new Vector2(_tiles.Number(_hp, "x") + 20 + _breathSize / 2, _tiles.Number(_hp, "y") - _breathSize / 2);
        DrawArc(middle, radius, 0, MathF.Tau, 48, colour with { A = .25f }, 7, true);
        if (left > 0) DrawArc(middle, radius, -MathF.PI / 2, -MathF.PI / 2 + MathF.Tau * left, 48, colour, 7, true);
    }
}
