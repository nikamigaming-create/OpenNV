using Function = OpenNV.Runtime.Content.Definitions.FalloutConditionFunction;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Cells;

internal sealed partial class FalloutReferenceInstance
{
    internal Func<FalloutConditionQuery, float>? QueryNativeCondition { get; set; }
}

internal sealed partial class FalloutReferenceWorld
{
    private Func<FalloutConditionQuery, float>? _playerCondition;
    private Func<FalloutFormKey, bool>? _greetingPlayer;
    private Func<FalloutFormKey, bool>? _talking;
    internal void BindTalking(Func<FalloutFormKey, bool> query)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        if (_talking is not null && _talking != query)
            throw new InvalidOperationException("Actor talking already has a speech process owner.");
        _talking = query;
    }

    internal void UnbindTalking(Func<FalloutFormKey, bool> query)
    {
        if (_talking == query) _talking = null;
    }

    internal bool IsTalking(FalloutFormKey subject)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        return (_talking ?? throw new NotSupportedException("Talking query has no actor speech process owner."))(subject);
    }

    internal void BindGreetingPlayer(Func<FalloutFormKey, bool> query)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        if (_greetingPlayer is not null && _greetingPlayer != query)
            throw new InvalidOperationException("Actor greeting already has a speech process owner.");
        _greetingPlayer = query;
    }

    internal void UnbindGreetingPlayer(Func<FalloutFormKey, bool> query)
    {
        if (_greetingPlayer == query) _greetingPlayer = null;
    }

    internal bool IsGreetingPlayer(FalloutFormKey subject)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        return (_greetingPlayer ?? throw new NotSupportedException("Greeting query has no actor speech process owner."))(subject);
    }

    internal void BindPlayerConditions(Func<FalloutConditionQuery, float> query)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        _playerCondition = query;
    }

    internal float QueryNativeCondition(FalloutFormKey subject, FalloutCondition condition) =>
        QueryNativeCondition(subject, new FalloutConditionQuery(condition));

    internal float QueryMenuMode(FalloutConditionQuery condition)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        if (condition.Argument2 != 0)
            throw new InvalidDataException("MenuMode condition has an unexpected second argument.");
        return (float)Menus.Query(condition.Argument1);
    }

    // Somebody or something in another place has no body here: it stands still with its hands empty, a door is as it was left, and a routine is
    // the one that the hour gives.
    private float? Unseen(FalloutFormKey subject, FalloutConditionQuery condition)
    {
        if (subject == records.RuntimeFormKey(0x14) || Get(subject).QuerySpatialPlacement is not null) return null;
        return condition.Kind switch
        {
            Function.GetCurrentAIPackage => UnloadedPackages?.Due(subject) is { } package &&
                package.ReadSubrecords().FirstOrDefault(field => field.Signature == "PKDT").Data is { Length: >= 5 } declared ? FalloutPackageData.CurrentAiPackageCode(declared.Span[4]) : 0,
            Function.GetIsCurrentPackage => UnloadedPackages?.Due(subject)?.FormKey == condition.FormArgument1 ? 1 : 0,
            Function.GetOpenState => Get(subject).DoorOpen ? 1 : 3,
            Function.IsMoving or Function.IsRunning or Function.IsSneaking or Function.IsWeaponOut or Function.IsInCombat or
                Function.IsCurrentFurnitureRef or Function.IsCurrentFurnitureObj or Function.GetKnockedState or Function.GetWeaponAnimType or
                Function.GetSitting or Function.GetSleeping or Function.GetAttacked or Function.GetHitLocation or Function.IsSwimming or
                Function.GetFurnitureMarkerID or Function.GetCurrentAIProcedure or Function.IsFacingUp or Function.IsLeftUp or Function.GetDetected or Function.GetAlerted or
                Function.GetDialogueEmotion or Function.GetForceHitReaction or Function.GetPlantedExplosive or Function.GetArmorRating => 0,
            _ => null,
        };
    }

    internal float QueryNativeCondition(FalloutFormKey subject, FalloutConditionQuery condition)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        if (condition.Kind == Function.MenuMode) return QueryMenuMode(condition);
        var query = subject == records.RuntimeFormKey(0x14) ? _playerCondition : Get(subject).QueryNativeCondition;
        var owner = condition.Kind switch
        {
            Function.GetDead or Function.GetHealthPercentage => "authoritative vitals",
            Function.GetInCell or Function.GetInCellParam or Function.GetInWorldspace => "live cell",
            _ => "authoritative native process",
        };
        if (query is null && Unseen(subject, condition) is { } unseen) return unseen;
        return (query ?? throw new NotSupportedException(
            $"Condition {condition.Function} has no {owner} owner for {subject}."))(condition with
            { Declaration = condition.Declaration with { RunOn = 0, Reference = 0, Flags = (byte)(condition.Declaration.Flags & ~2) } });
    }
}
