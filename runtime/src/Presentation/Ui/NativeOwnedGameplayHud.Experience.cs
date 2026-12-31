using System.Globalization;
using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>The meter that slides in when experience is earned.</summary>
internal partial class NativeOwnedGameplayHud
{
    private const float ExperienceWidth = 400, ExperienceHeight = 130, ExperienceMargin = 50;
    private Func<FalloutExperienceShown?>? _experience;
    private FalloutExperienceShown? _lastExperience;
    private XElement? _xp;
    private string? _experienceError;
    // Whatever else stands in this corner makes room for as long as the meter is there.
    private float _cornerTaken;

    /// <summary>Whether the meter would be seen if it came now, or nothing if this display cannot show it.</summary>
    internal bool? ExperienceSeen => Error is null && _xp is not null && _experienceError is null ? Visible : null;

    internal void BindExperience(Func<FalloutExperienceShown?> experience) => _experience = experience;

    private void UpdateExperience()
    {
        if (_xp is null || _experience is null) return;
        try
        {
            var shown = _experience();
            _experienceError = null;
            if (shown == _lastExperience) return;
            _lastExperience = shown;
            _tiles.Bind(_xp, "visible", shown is null ? 0 : 1);
            var taken = shown is null ? 0 : ExperienceHeight;
            if (taken != _cornerTaken)
            {
                _cornerTaken = taken;
                LayoutStatus();
            }
            if (shown is { } now)
            {
                var edge = _tiles.Number(_hp!, "x") + 20;
                // The layout does not say where the meter stands; the upper corner on the side of its numbers is our own.
                _tiles.Bind(_xp, "x", Size.X - now.In * (ExperienceMargin + ExperienceWidth));
                _tiles.Bind(_xp, "y", edge);
                var pointer = Named(_xp, "XPPointer");
                var least = _tiles.Number(pointer, "_x_min");
                _tiles.Bind(pointer, "x", least + now.Along * (_tiles.Number(pointer, "_x_max") - least));
                Part("XPBracket", true);
                Part("XPPointer", true);
                Part("XPLastLevel", true);
                Part("XPNextLevel", true);
                Part("XPAmount", !now.LevelUp);
                Part("XPLabel", !now.LevelUp);
                Part("XPLevelUp", now.LevelUp);
                Say("XPAmount", "+" + now.Amount.ToString(CultureInfo.InvariantCulture));
                Say("XPLastLevel", now.LastLevel.ToString(CultureInfo.InvariantCulture));
                Say("XPNextLevel", now.NextLevel.ToString(CultureInfo.InvariantCulture));
            }
            QueueRedraw();
        }
        catch (Exception error)
        {
            if (_experienceError != error.Message) GD.PushError("OPENNV_HUD_EXPERIENCE_UNBOUND " + error.Message);
            _experienceError = error.Message;
            _tiles.Bind(_xp, "visible", 0);
        }
        void Part(string name, bool visible)
        {
            var tile = Named(_xp!, name);
            _tiles.Bind(tile, "visible", visible ? 1 : 0);
            _tiles.Bind(tile, "alpha", 255);
        }
        void Say(string name, string text) => _tiles.Text[Named(_xp!, name)] = text;
    }
}
