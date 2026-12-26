namespace OpenNV.Runtime.Campaigns.Classic;

internal sealed record ClassicCombatContracts(ClassicSkillContract Skill)
{
    internal void Validate() => Skill.Validate();
}
