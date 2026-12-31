namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>Something that has just come about, for whoever shows it, sounds it or waits for it.</summary>
internal abstract record TacticsHappening;

internal sealed record TacticsAttacked(int Attacker, int Target, TacticsArms Weapon, TacticsArmsMode Mode, bool Hit, bool Critical, int Harm) : TacticsHappening;

/// <summary>Somebody was hurt by what went off near them.</summary>
internal sealed record TacticsBlasted(int Attacker, int Target, int Harm) : TacticsHappening;

internal sealed record TacticsDied(int Soldier, int? Killer) : TacticsHappening;

/// <summary>A bad hit has left something behind.</summary>
internal sealed record TacticsInjured(int Soldier, TacticsBodyPart Part, TacticsInjury Injury) : TacticsHappening;

/// <summary>Somebody has reached a new level.</summary>
internal sealed record TacticsRose(int Soldier, int Level) : TacticsHappening;

internal sealed record TacticsGateMoved(int Gate, bool Open) : TacticsHappening;

internal sealed record TacticsReloaded(int Soldier) : TacticsHappening;

/// <summary>One of the squad has caught sight of an enemy that none of them saw before.</summary>
internal sealed record TacticsSpotted(int Soldier, int Enemy) : TacticsHappening;

internal sealed record TacticsSearched(int Soldier, int Slot) : TacticsHappening;

/// <summary>Somebody has laid something on the ground.</summary>
internal sealed record TacticsDropped(int Soldier, int Slot) : TacticsHappening;

internal sealed record TacticsTalked(int Soldier, int Slot) : TacticsHappening;

internal sealed record TacticsSkillUsed(int Soldier, TacticsSkill Skill, int Slot, bool Worked) : TacticsHappening;

/// <summary>A switch, a lamp or a machine went on or off.</summary>
internal sealed record TacticsSwitched(int Thing, bool On) : TacticsHappening;

/// <summary>Somebody could not do what they were told, and why.</summary>
internal sealed record TacticsRefused(int Soldier, TacticsRefusal Why) : TacticsHappening;

internal enum TacticsRefusal { NoWay, Locked, NoWeapon, NoAmmunition, TooFar, NotSeen, TooHeavy, WrongStance, NoKit, Hopeless, NoPoints, NotNow, Crippled }

/// <summary>In a fight by turns it is somebody else's turn now.</summary>
/// <param name="Soldier">Whose turn it is. Null when a whole side acts at once.</param>
internal sealed record TacticsTurnBegan(int? Soldier, bool IsPlayers) : TacticsHappening;

/// <summary>A fight by turns is over, and everybody acts at once again.</summary>
internal sealed record TacticsTurnsEnded : TacticsHappening;

/// <summary>A trigger went off.</summary>
internal sealed record TacticsTriggered(string Name) : TacticsHappening;

/// <summary>Somebody says something in passing. The key of its text is given.</summary>
internal sealed record TacticsSpoke(int Soldier, string Text) : TacticsHappening;

/// <summary>The player is to look at whatever has this tag.</summary>
internal sealed record TacticsLookHere(string Tag) : TacticsHappening;

internal sealed record TacticsSounded(string File, string AtTag) : TacticsHappening;
