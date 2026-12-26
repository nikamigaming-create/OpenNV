using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics;

/// <summary>The colour someone wears on one layer, and how strongly it dyes what is painted there.</summary>
internal readonly record struct TacticsDye(float Red, float Green, float Blue, float Strength)
{
    internal static readonly TacticsDye None = default;

    internal static TacticsDye Of(TacticsEntity entity, string layer)
    {
        if (!entity.Has(layer)) return None;
        var colour = new TacticsReader(entity.Values[layer], layer);
        return new(colour.Float(), colour.Float(), colour.Float(), colour.Float());
    }

    internal (byte Red, byte Green, byte Blue) On(byte red, byte green, byte blue) => (Dyed(red, Red), Dyed(green, Green), Dyed(blue, Blue));

    private byte Dyed(byte painted, float colour) => (byte)Math.Clamp(painted * (1 + (colour - 1) * Strength), 0, 255);
}

/// <summary>The colours somebody wears on all layers.</summary>
internal readonly record struct TacticsColours(TacticsDye Base, TacticsDye Skin, TacticsDye Hair, TacticsDye Team)
{
    internal static TacticsColours Of(TacticsEntity entity) => new(TacticsDye.Of(entity, "Base"), TacticsDye.Of(entity, "Skin"), TacticsDye.Of(entity, "Hair"), TacticsDye.Of(entity, "Team"));

    internal static TacticsColours Of(Content.TacticsDyes dyes) => new(One(dyes.Base), One(dyes.Skin), One(dyes.Hair), One(dyes.Team));

    private static TacticsDye One(Content.TacticsDyed? dye) => dye is null ? TacticsDye.None : new(dye.Colour.X, dye.Colour.Y, dye.Colour.Z, dye.First);

    internal TacticsDye[] Layers => [Base, Skin, Hair, Team];
}
