using System.Buffers.Binary;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>A book that teaches a skill when it is read, and is gone afterwards.</summary>
internal static class FalloutSkillBook
{
    /// <summary>How much one book teaches: New Vegas says so in a setting, Fallout 3 gives one point.</summary>
    internal static float Points(FalloutPluginStack records) => records.IsStandaloneFallout3 ? 1 : records.NumericSettings.Float("fBookPerkBonus");

    /// <summary>The skill that a book teaches, by the number of its value; nothing for any other thing.</summary>
    internal static int? Skill(FalloutPluginStack records, FalloutFormKey form)
    {
        var source = records.GetEffective(form);
        if (source.Signature != "BOOK") return null;
        var data = source.ReadSubrecords().Single(field => field.Signature == "DATA").Data.Span;
        if (data.Length != 10) throw new NotSupportedException($"Book {form} data extent {data.Length} is unbound.");
        var skill = unchecked((sbyte)data[1]);
        // New Vegas keeps the place of the big guns skill, but nobody has it.
        return skill < 0 || skill == 1 && !FalloutNativeTagSkillResolver.UsesFallout3Skills(records) ? null : 32 + skill;
    }
}
