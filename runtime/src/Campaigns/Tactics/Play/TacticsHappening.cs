namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Something that has just come about, for whoever shows it, sounds it or waits for it.</summary>
internal abstract record TacticsHappening;

internal sealed record TacticsAttacked(int Attacker, int Target, TacticsWeapon Weapon, TacticsWeaponMode Mode, bool Hit, bool Critical, int Harm) : TacticsHappening;

/// <summary>Somebody was hurt by what went off near them.</summary>
internal sealed record TacticsBlasted(int Attacker, int Target, int Harm) : TacticsHappening;

internal sealed record TacticsDied(int Soldier, int? Killer) : TacticsHappening;

internal sealed record TacticsGateMoved(int Gate, bool Open) : TacticsHappening;

internal sealed record TacticsReloaded(int Soldier) : TacticsHappening;

/// <summary>One of the squad has caught sight of an enemy that none of them saw before.</summary>
internal sealed record TacticsSpotted(int Soldier, int Enemy) : TacticsHappening;

internal sealed record TacticsSearched(int Soldier, int Slot) : TacticsHappening;

internal sealed record TacticsTalked(int Soldier, int Slot) : TacticsHappening;

internal sealed record TacticsSkillUsed(int Soldier, TacticsSkill Skill, int Slot, bool Worked) : TacticsHappening;

internal sealed record TacticsSwitchThrown(int Soldier, int Slot) : TacticsHappening;

/// <summary>Somebody could not do what they were told, and why.</summary>
internal sealed record TacticsRefused(int Soldier, TacticsRefusal Why) : TacticsHappening;

internal enum TacticsRefusal { NoWay, Locked, NoWeapon, NoAmmunition, TooFar, NotSeen, TooHeavy, WrongStance, NoKit, Hopeless }
