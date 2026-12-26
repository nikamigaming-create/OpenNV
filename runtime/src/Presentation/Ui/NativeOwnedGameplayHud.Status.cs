using System.Xml.Linq;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Presentation.Ui;

/// <summary>Whoever the player has in their sights and is hurt. Without a fraction only the words are shown.</summary>
internal sealed record NativeHudFoe(string Name, float? Fraction, string? Numbers, bool Hostile = false);

/// <summary>How well somebody crouching goes unseen, from best to worst.</summary>
internal enum NativeHudStealth { Hidden, Detected, Caution, Danger }

/// <summary>What the rest of the display shows. Angles are seen from above, 0 straight ahead and growing to the right.</summary>
internal sealed record NativeHudStatus(NativeHudFoe? Foe, NativeHudStealth? Stealth, float Rads, float RadsPerSecond, IReadOnlySet<int> CrippledLimbs,
    float? HitAngle, long Hits, IReadOnlyList<float> Explosives, FalloutArmorShown OwnArmor, FalloutArmorShown FoeArmor, long FoeBlows,
    string? AmmoKind, IReadOnlySet<string> Needs, float RadiationStage = 0);

internal partial class NativeOwnedGameplayHud
{
    private const string PlainColor = "entity_hudmain", AlertColor = "entity_hudalt";
    private const float FoeLingers = 1.5f, HitFades = .9f, RadsLinger = 2, ArmorLingers = 3;
    private static readonly (string Tile, int Limb, Vector2 At, Vector2 Size)[] Figure =
    [
        // Where the games' own status page has each part of the body, without its enlargement.
        ("Head", 25, new(0, 0), new(85, 92)), ("Face", 0, new(14, 30), new(48, 64)), ("Torso", 26, new(-14, 86), new(102, 128)),
        ("Left_Arm", 27, new(76, 86), new(100, 52)), ("Right_Arm", 28, new(-102, 81), new(96, 54)),
        ("Left_Leg", 29, new(33, 172), new(72, 112)), ("Right_Leg", 30, new(-51, 169), new(84, 112)),
    ];
    private Func<NativeHudStatus?>? _status;
    private NativeHudStatus? _lastStatus;
    private XElement? _foe, _foeName, _foeMeter, _foeBracket, _stealth, _stealthText, _rads, _limbs, _hitLeft, _hitRight, _explosive, _ammoKind, _needs;
    private readonly XElement?[] _shields = new XElement?[4];
    private float _ownArmorShown, _foeArmorShown;
    private long _foeBlowsSeen;
    private float _foeShown, _hitShown, _radsShown, _figureClock;
    private readonly FalloutLimbFigure _figure = new();
    private long _hitsSeen;
    private float? _foeFraction;
    private string? _statusError;
    private Dictionary<NativeHudStealth, string> _stealthWords = [];
    private string _radsWord = "";

    private void InitializeStatus(FalloutPluginStack records, XElement menu, Func<string, XElement> branch, Func<string, XElement, XElement> template, Func<NativeHudStatus?>? status)
    {
        _status = status;
        if (status is null) return;
        _foe = branch("EnemyHealth");
        _tiles.Bind(_foe, "locus", 1);
        _tiles.Bind(_foe, "visible", 0);
        _foeBracket = template("template_enemy_health_bracket", _foe);
        _foeName = template("template_justify_center_text", _foe);
        _tiles.Bind(_foeName, "x", _tiles.Number(_foe, "width") / 2);
        _tiles.Bind(_foeName, "y", -32);
        _tiles.Text[_foeName] = "";
        _foeMeter = template("template_meter", _foe);
        _tiles.Bind(_foeMeter, "_OriginalX", (_tiles.Number(_foe, "width") - _tiles.Number(_foeMeter, "_TotalWidth")) / 2);
        _tiles.Bind(_foeMeter, "y", 10);
        BindMeter(_foeMeter, 1, false, 0);

        _stealth = branch("SneakMeter");
        _tiles.Bind(_stealth, "locus", 1);
        _tiles.Bind(_stealth, "visible", 0);
        // The place kept for a picture that no longer comes with the games.
        _stealth.Elements().Where(tile => (string?)tile.Attribute("name") == "sneak_nif").Remove();
        _ = template("template_sneak_bracket", _stealth);
        _stealthText = template("template_justify_center_text", _stealth);
        _tiles.Bind(_stealthText, "x", _tiles.Number(_stealth, "width") / 2);
        _tiles.Text[_stealthText] = "";
        _stealthWords = new()
        {
            [NativeHudStealth.Hidden] = FalloutGameSettingStrings.Read(records, "sSneakHidden"),
            [NativeHudStealth.Detected] = FalloutGameSettingStrings.Read(records, "sSneakDetected"),
            [NativeHudStealth.Caution] = FalloutGameSettingStrings.Read(records, "sSneakCaution"),
            [NativeHudStealth.Danger] = FalloutGameSettingStrings.Read(records, "sSneakDanger"),
        };

        _rads = branch("RadiationMeter");
        _tiles.Bind(_rads, "visible", 0);
        _radsWord = FalloutGameSettingStrings.Read(records, "sRadsPerSecond");
        foreach (var tile in _rads.Elements().Where(tile => tile.Attribute("name") is not null)) _tiles.Bind(tile, "alpha", 255);
        _tiles.Text[Named(_rads, "radiation_text_value")] = "";
        _tiles.Text[Named(_rads, "radiation_text")] = _radsWord;

        _limbs = branch("crippled_limb_indicator");
        _tiles.Bind(_limbs, "visible", 0);
        foreach (var (name, _, at, size) in Figure)
        {
            var part = Named(_limbs, name);
            _tiles.Bind(part, "x", at.X * .6f);
            _tiles.Bind(part, "y", at.Y * .6f);
            _tiles.Bind(part, "width", size.X * .6f);
            _tiles.Bind(part, "height", size.Y * .6f);
            _tiles.Bind(part, "zoom", -1);
        }

        _hitLeft = template("template_hit_direction_indicator", menu);
        _hitRight = template("template_hit_direction_indicator", menu);
        _tiles.SetFilename(_hitRight, "Interface/HUD/HitGradientRight.dds");
        _xp = branch("XPMeter");
        _tiles.Bind(_xp, "visible", 0);
        _explosive = template("template_explosive_indicator", menu);
        _tiles.Bind(_explosive, "visible", 0);
        _tiles.Bind(_explosive, "alpha", 255);
    }

    // New Vegas alone has these: shields for armor that holds or is got through, the kind of ammunition, and what the body needs.
    private void InitializeNewVegasStatus(XElement source, Func<string, XElement> branch)
    {
        if (_foe is null || !source.Elements().Any(tile => (string?)tile.Attribute("name") == "HardcoreMode")) return;
        var names = new[] { "DDTIcon", "DDTIconAP", "DDTIconEnemy", "DDTIconEnemyAP" };
        for (var index = 0; index < names.Length; index++)
        {
            _shields[index] = branch(names[index]);
            _tiles.Bind(_shields[index]!, "visible", 0);
        }
        _ammoKind = branch("AmmoTypeLabel");
        _tiles.Bind(_ammoKind, "visible", 0);
        _tiles.Text[_ammoKind] = "";
        _needs = branch("HardcoreMode");
        _tiles.Bind(_needs, "locus", 1);
        foreach (var tile in _needs.Elements().Where(tile => tile.Attribute("name") is not null)) _tiles.Bind(tile, "visible", 0);
    }

    private void LayoutNewVegasStatus()
    {
        if (_needs is null) return;
        foreach (var index in Enumerable.Range(0, 4))
        {
            var beside = index < 2 ? _hp! : _foe!;
            _tiles.Bind(_shields[index]!, "x", _tiles.Number(beside, "x") + (index < 2 ? 330 : _tiles.Number(_foe!, "width")));
            _tiles.Bind(_shields[index]!, "y", _tiles.Number(beside, "y") + (index < 2 ? 35 : 4));
        }
        _tiles.Bind(_ammoKind!, "x", _tiles.Number(_ap!, "x") + 315);
        _tiles.Bind(_ammoKind!, "y", _tiles.Number(_ap!, "y") + 104);
        _tiles.Bind(_needs, "x", _tiles.Number(_ap!, "x"));
        _tiles.Bind(_needs, "y", _tiles.Number(_ap!, "y") - 28);
    }

    private void UpdateNewVegasStatus(NativeHudStatus now, bool first, bool struck, float seconds, Action<XElement, string, float> show, Action<XElement, string> say)
    {
        if (_needs is null) return;
        _ownArmorShown = struck ? ArmorLingers : _ownArmorShown - seconds;
        var blow = now.FoeBlows != _foeBlowsSeen;
        _foeBlowsSeen = now.FoeBlows;
        _foeArmorShown = blow && !first ? ArmorLingers : _foeArmorShown - seconds;
        show(_shields[0]!, "visible", _ownArmorShown > 0 && now.OwnArmor == FalloutArmorShown.Holds ? 1 : 0);
        show(_shields[1]!, "visible", _ownArmorShown > 0 && now.OwnArmor == FalloutArmorShown.Pierced ? 1 : 0);
        var foe = _foeArmorShown > 0 && _foeShown > 0;
        show(_shields[2]!, "visible", foe && now.FoeArmor == FalloutArmorShown.Holds ? 1 : 0);
        show(_shields[3]!, "visible", foe && now.FoeArmor == FalloutArmorShown.Pierced ? 1 : 0);
        show(_ammoKind!, "visible", now.AmmoKind is null ? 0 : 1);
        if (now.AmmoKind is { } kind) say(_ammoKind!, kind);
        var x = 350f;
        foreach (var tile in _needs.Elements().Where(tile => tile.Attribute("name") is not null).Reverse())
        {
            var wanted = now.Needs.Contains((string)tile.Attribute("name")!);
            show(tile, "visible", wanted ? 1 : 0);
            if (wanted)
            {
                show(tile, "x", x);
                x -= 62;
            }
        }
        if (!now.Needs.Contains("Rads")) return;
        // From the plain colour at the first stage to that of an alarm at the last.
        var rads = Named(_needs, "Rads");
        var color = _tiles.Color.Lerp(_tiles.TileColor(_rads!), now.RadiationStage);
        show(rads, "brightness", -1);
        show(rads, "red", MathF.Round(color.R * 255));
        show(rads, "green", MathF.Round(color.G * 255));
        show(rads, "blue", MathF.Round(color.B * 255));
    }

    private static XElement Named(XElement parent, string name) => parent.Elements().Single(tile => (string?)tile.Attribute("name") == name);

    // Where the original programs put these is not written in their layout; the places are our own.
    private void LayoutStatus()
    {
        if (_foe is null || _hp is null) return;
        var edge = _tiles.Number(_hp, "x") + 20;
        _tiles.Bind(_foe, "x", (int)((Size.X - _tiles.Number(_foe, "width")) / 2));
        _tiles.Bind(_foe, "y", _tiles.Number(_hp, "y") + 31);
        _tiles.Bind(_stealth!, "x", (int)((Size.X - _tiles.Number(_stealth!, "width")) / 2));
        _tiles.Bind(_stealth!, "y", edge);
        _tiles.Bind(_rads!, "x", Size.X - edge - _tiles.Number(_rads!, "width"));
        _tiles.Bind(_rads!, "y", edge + _cornerTaken);
        _tiles.Bind(_limbs!, "x", Size.X - edge - 130);
        _tiles.Bind(_limbs!, "y", edge + _cornerTaken + 110);
        LayoutNewVegasStatus();
        foreach (var (tile, x) in new[] { (_hitLeft!, 0f), (_hitRight!, Size.X - 30) })
        {
            _tiles.Bind(tile, "x", x);
            _tiles.Bind(tile, "y", Size.Y / 2 - 90);
        }
    }

    private void UpdateStatus(float seconds)
    {
        if (_status is null || _foe is null) return;
        try
        {
            var now = _status();
            _statusError = null;
            if (now is null) return;
            var before = _lastStatus;
            _lastStatus = now;
            var changed = false;
            void Show(XElement tile, string trait, float value)
            {
                if (_tiles.Number(tile, trait) != value)
                {
                    _tiles.Bind(tile, trait, value);
                    changed = true;
                }
            }
            void Say(XElement tile, string text)
            {
                if (_tiles.Text[tile] != text)
                {
                    _tiles.Text[tile] = text;
                    changed = true;
                }
            }
            void Paint(XElement tile, bool alert)
            {
                var color = alert ? AlertColor : PlainColor;
                if (tile.Element("systemcolor")?.Value != color)
                {
                    tile.SetElementValue("systemcolor", color);
                    changed = true;
                }
            }

            // Somebody lost from the sights stays on the display for a moment.
            _foeShown = now.Foe is not null ? FoeLingers : _foeShown - seconds;
            if (now.Foe is { } foe)
            {
                Say(_foeName!, foe.Numbers is { } numbers ? $"{foe.Name}  {numbers}" : foe.Name);
                Paint(_foe, foe.Hostile);
                Show(_foeMeter!, "visible", foe.Fraction is null ? 0 : 1);
                Show(_foeBracket!, "visible", foe.Fraction is null ? 0 : 1);
                if (foe.Fraction is { } left && _foeFraction != left)
                {
                    _foeFraction = left;
                    BindMeter(_foeMeter!, left, false, left > 0 ? 1 : 0);
                    changed = true;
                }
            }
            Show(_foe, "visible", _foeShown > 0 ? 1 : 0);

            Show(_stealth!, "visible", now.Stealth is null ? 0 : 1);
            if (now.Stealth is { } stealth)
            {
                Say(_stealthText!, _stealthWords[stealth]);
                Paint(_stealthText!, stealth is NativeHudStealth.Caution or NativeHudStealth.Danger);
            }

            _radsShown = now.RadsPerSecond > .05f ? RadsLinger : _radsShown - seconds;
            Show(_rads!, "visible", _radsShown > 0 ? 1 : 0);
            if (now.RadsPerSecond > .05f) Say(Named(_rads!, "radiation_text_value"), $"+{Math.Max(1, MathF.Round(now.RadsPerSecond)):0}");

            var figure = _figure.Look(now.CrippledLimbs, seconds);
            Show(_limbs!, "visible", figure ? 1 : 0);
            if (figure)
            {
                _figureClock = (_figureClock + seconds) % 1.2f;
                var lit = _figureClock < .8f;
                foreach (var (name, limb, _, _) in Figure)
                {
                    var part = Named(_limbs!, name);
                    var broken = now.CrippledLimbs.Contains(limb);
                    Paint(part, broken);
                    Show(part, "alpha", !broken ? 110 : lit ? 255 : 150);
                }
            }

            var struck = now.Hits != _hitsSeen && before is not null;
            UpdateNewVegasStatus(now, before is null, struck, seconds, Show, Say);
            if (now.Hits != _hitsSeen)
            {
                _hitsSeen = now.Hits;
                if (before is not null) _hitShown = HitFades;
            }
            else _hitShown = Math.Max(0, _hitShown - seconds);
            var strength = _hitShown / HitFades * 255;
            var from = now.HitAngle ?? 0;
            // A blow from the front or the back is felt on both sides.
            var aside = MathF.Sin(from);
            Show(_hitLeft!, "alpha", MathF.Round(strength * (aside < -.35f ? 1 : aside > .35f ? 0 : .6f)));
            Show(_hitRight!, "alpha", MathF.Round(strength * (aside > .35f ? 1 : aside < -.35f ? 0 : .6f)));

            Show(_explosive!, "visible", now.Explosives.Count == 0 ? 0 : 1);
            if (now.Explosives.Count != 0) changed = true;
            if (changed) QueueRedraw();
        }
        catch (Exception error)
        {
            if (_statusError != error.Message) GD.PushError("OPENNV_HUD_STATUS_UNBOUND " + error.Message);
            _statusError = error.Message;
        }
    }

    // The arc for something about to blow up points at it, so it is turned about the middle of the display instead of being drawn upright.
    private bool DrawsUpright(XElement tile)
    {
        if (tile != _explosive || _lastStatus is not { } now) return true;
        var size = new Vector2(_tiles.Number(tile, "width"), _tiles.Number(tile, "height"));
        var art = _tiles.Art(tile);
        foreach (var angle in now.Explosives)
        {
            DrawSetTransform(Size / 2, angle);
            DrawTextureRectRegion(art.Texture, new Rect2(-size.X / 2, -size.Y / 2 - 40, size.X, size.Y), art.Region, _tiles.DrawingColor(tile));
        }
        DrawSetTransform(Vector2.Zero);
        return false;
    }
}
