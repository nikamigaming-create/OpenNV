using System.Globalization;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.Presentation.Ui;

internal sealed partial class NativeOwnedPipBoyMenu
{
    private void BindRadiationPanel(GameplayVitals vitals)
    {
        Bind("StatsMenu", "user1", FalloutBodilyStage.DisplayRads(vitals.RadiationRads));
        Bind("StatsMenu", "user2", FalloutBodilyStage.MenuMaximum(_records));
        _tiles.BindText(_tiles.Root, "_rads", Setting("sHUDRads").ToUpperInvariant());
        var resistance = (_actorValue ?? throw new NotSupportedException("RAD panel has no actual RadResist owner."))("RadResist");
        var maximum = _records.NumericSettings.Float("fPlayerMaxResistance");
        if (!float.IsFinite(resistance) || !float.IsFinite(maximum) || maximum < int.MinValue || (double)maximum > int.MaxValue ||
            (double)MathF.Floor(resistance) < int.MinValue || (double)MathF.Floor(resistance) > int.MaxValue)
            throw new InvalidDataException("RAD panel resistance exceeds source integer storage.");
        var shown = Math.Min((int)MathF.Floor(resistance), (int)maximum);
        Text("stats_rad_resist_level", shown.ToString(CultureInfo.InvariantCulture) + "%");
        BindStageEffects("rad", FalloutBodilyStage.At(_records, "RADS", vitals.RadiationRads)?.Spell);
    }

    // The pages after the first three are only for those who play with thirst, hunger and tiredness.
    private static readonly (string Button, string Kind, string Setting, string Label, string Page)[] Wants =
        [("H20", "DEHY", "sStatsH20Abbrev", "_h20", "h20"), ("FOD", "HUNG", "sStatsFODAbbrev", "_hunger", "hunger"), ("SLP", "SLPD", "sStatsSLPAbbrev", "_sleep", "sleep")];
    internal Func<FalloutPlayerNeedLevels>? BodilyNeeds { get; init; }
    internal Func<IReadOnlyList<FalloutWorkingEffect>>? EffectsAtWork { get; init; }

    private void BindWantButtons()
    {
        if (_records.IsStandaloneFallout3) return;
        if (InventoryHardcore?.Invoke() != true)
        {
            foreach (var (button, _, _, _, _) in Wants) Hide($"stats_{button}_button");
            if (_statusMode > 2)
            {
                _statusMode = 0;
                Bind("stats_status_container", "user0", 0);
            }
            return;
        }
        foreach (var (index, want) in Wants.Index()) Target(Tile($"stats_{want.Button}_button"), want.Button, () =>
        {
            _statusMode = 3 + index;
            Refresh();
        });
    }

    private void BindWantPanel()
    {
        var needs = (BodilyNeeds ?? throw new NotSupportedException("The pages of thirst, hunger and tiredness have no owner."))();
        var (_, kind, setting, label, page) = Wants[_statusMode - 3];
        var level = _statusMode switch { 3 => needs.Dehydration, 4 => needs.Hunger, _ => needs.SleepDeprivation };
        var maximum = FalloutBodilyStage.Last(_records, kind)?.Threshold is { } last and > 0 ? (float)last : throw new NotSupportedException("The scale of a bodily need has no end.");
        Bind("StatsMenu", $"user{_statusMode + 8}", Math.Min(maximum, FalloutBodilyStage.DisplayRads(level)));
        Bind("StatsMenu", "user2", maximum);
        _tiles.BindText(_tiles.Root, label, Setting(setting));
        BindStageEffects(page, FalloutBodilyStage.At(_records, kind, level)?.Spell);
    }

    // What a stage does, in the bracket that the page keeps for it.
    private void BindStageEffects(string page, FalloutFormKey? spell)
    {
        if (spell is not { } source || (EffectsAtWork?.Invoke() ?? []).FirstOrDefault(effect => effect.Source == source) is not { } state) return;
        var bracket = Tile($"stats_{page}_effects_bracket");
        _tiles.Bind(bracket, "visible", 1);
        foreach (var (index, work) in state.Works.Where(work => work.Amount != 0).Select(work => (Name: FalloutEffectWords.Value(_records, work.Value), work.Amount)).Where(work => work.Name is not null).Take(6).Index())
        {
            var tile = new System.Xml.Linq.XElement(_templates["stats_rad_effects_template"]);
            tile.SetAttributeValue("name", "StageEffect" + index);
            bracket.Add(tile);
            _tiles.Bind(tile, "listindex", index);
            _tiles.Text[tile] = FalloutEffectWords.Amount(work.Amount);
            _tiles.BindText(tile, "string", FalloutEffectWords.Amount(work.Amount));
            _tiles.BindText(tile, "user1", work.Name!);
        }
    }

    private void BindEffectsPanel()
    {
        var effects = (EffectsAtWork ?? throw new NotSupportedException("The page of effects has no owner."))()
            .Select(effect => (effect.Name, Line: FalloutEffectWords.Line(effect.Works, value => FalloutEffectWords.Value(_records, value)))).Where(effect => effect.Line.Length != 0).ToArray();
        Bind("stats_no_effects", "visible", effects.Length == 0 ? 1 : 0);
        var list = Tile("stats_effects_container");
        var available = _tiles.Number(list, "height");
        if (available <= 0) _tiles.Bind(list, "height", available = 480);
        _offset = Math.Clamp(_offset, 0, Math.Max(0, effects.Length - 1));
        _tiles.Bind(list, "_highlight_y", -100);
        var y = 0f;
        var shown = 0;
        foreach (var (name, line) in effects.Skip(_offset))
        {
            var tile = new System.Xml.Linq.XElement(_templates["stats_effects_template"]);
            tile.SetAttributeValue("name", "EffectRow" + shown);
            list.Add(tile);
            _tiles.BindText(tile, "user0", name);
            _tiles.BindText(tile, "user1", line);
            _tiles.Bind(tile, "listindex", shown);
            var texts = tile.Descendants("text").ToArray();
            // The names stand in a column of three hundred, and what they do in the rest of the line.
            foreach (var (text, width) in texts.Zip([285f, _tiles.Number(list, "width") - 360])) text.SetElementValue("wrapwidth", width);
            var height = Math.Max(56, texts.Max(text => _tiles.Number(text, "height")) + 28);
            if (y > 0 && y + height > available)
            {
                tile.Remove();
                break;
            }
            _tiles.Bind(tile, "height", height);
            _tiles.Bind(tile, "_y", y);
            _tiles.Bind(tile, "y", y);
            y += height;
            shown++;
        }
        BindListNavigation(list, effects.Length, shown);
    }
}
