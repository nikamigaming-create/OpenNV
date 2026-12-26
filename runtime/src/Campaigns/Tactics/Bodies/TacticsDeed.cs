namespace OpenNV.Runtime.Campaigns.Tactics.Bodies;

/// <summary>What a body can do besides standing and going.</summary>
internal enum TacticsDeed
{
    Single, Burst, Swing, Thrust, ThrowSpear, Throw, Punch, Kick, Reload,
    DodgeOne, DodgeTwo, Recoil, FallForward, FallBack, GetUpForward, GetUpBack,
    PickUp, Use, UseLow, ClimbUp, ClimbDown,
}

/// <summary>How somebody dies, by the names the missions use.</summary>
internal enum TacticsDeath { Plain, Bighole, Cutinhalf, Electrify, Explode, Fire, Melt, Riddled }

/// <summary>What happens in the middle of a movement: a foot comes down, a shot leaves, a blow lands.</summary>
internal enum TacticsMoment { LeftStep, RightStep, Shot, Hit, PickedUp, Sound }
