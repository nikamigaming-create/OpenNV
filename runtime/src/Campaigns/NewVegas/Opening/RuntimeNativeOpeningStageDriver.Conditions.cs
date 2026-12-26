using Function = OpenNV.Runtime.Content.Definitions.FalloutConditionFunction;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    private FalloutConditionRuntime? _sharedConditions;
    /// <summary>Full health again, for tools that visit the whole land.</summary>
    internal void Refresh()
    {
        if (Vitals.HitPoints < Vitals.MaximumHitPoints) _vitals.Publish(Vitals with { HitPoints = Vitals.MaximumHitPoints });
    }
    /// <summary>Where the player stands and which way they face, in the numbers of the game.</summary>
    internal FalloutReferencePlacement? PlayerStands => SharedConditions.PlayerPlacement?.Invoke();
    private FalloutConditionRuntime SharedConditions => _sharedConditions ??= new(_pluginStack, _quests, _scripts.References)
    {
        Globals = _globals,
        Hour = () => (_gameTime ?? throw new NotSupportedException("Condition has no simulation clock.")).Hour,
        RandomPercent = () => _scripts.ScriptValues.RandomPercent(),
        PlayerFemale = () => _character.Female,
        Race = subject => _scripts.References!.ActorRace(subject),
        ActorValue = DialogueActorValue,
        ItemCount = (subject, item) => InventoryCommands.ItemCount(subject, item),
        Equipped = (subject, item) => InventoryCommands.IsEquipped(subject, item),
        WeaponInList = InventoryCommands.IsWeaponInList,
        HasPerk = (subject, perk) => subject == _pluginStack.RuntimeFormKey(0x14) ? _playerSkills.HasPerk(perk) :
            _scripts.References!.AcquiredPerks(subject).Contains(perk),
        IsDead = DialogueActorDead,
        HealthPercentage = ActorHealthPercentage,
        Sitting = ActorSitting,
        CurrentPackage = CurrentActorPackage,
        Vampire = () => _scripts.ActorQueries.GetVampire(),
        Distance = ReferenceDistance,
        SameCell = IsInSameCell,
        InZone = ReferenceInZone,
        PlayerPlacement = () =>
        {
            var position = _player.GlobalPosition / _player.UnitsToMeters;
            var facing = Formats.Gamebryo.GamebryoCoordinate.ReferenceEuler(_player.GlobalBasis.Orthonormalized());
            return new FalloutReferencePlacement(_activeCell, [position.X, -position.Z, position.Y], [0, 0, facing.Z]);
        },
        UnitsToMetres = () => _player.UnitsToMeters,
        Native = (subject, condition) => subject == _pluginStack.RuntimeFormKey(0x14) ? EvaluatePlayerNativeCondition(condition) :
            condition.Kind == Function.GetOpenState ? ReferencePresentation().GetOpenState(subject) :
            _scripts.References!.QueryNativeCondition(subject, condition),
    };

    private float EvaluatePlayerNativeCondition(FalloutConditionQuery condition) => condition.Kind switch
    {
        Function.GetActorValue => DialogueActorValue(_pluginStack.RuntimeFormKey(0x14), checked((int)condition.Argument1)),
        Function.GetIsAlignment when condition.Argument2 == 0 =>
            (uint)FalloutKarma.Alignment(_pluginStack, _playerActorValues.ReadCurrent(23)) == condition.Argument1 ? 1 : 0,
        Function.GetDead => Vitals.HitPoints == 0 ? 1 : 0,
        Function.GetKnockedState => _player.FatigueKnockedState,
        Function.GetInWorldspace => FalloutCellQueries.InWorldspace(_pluginStack, _activeCell, condition.FormArgument1) ? 1 : 0,
        Function.GetInCell or Function.GetInCellParam => _scripts.References!.IsInCell(_pluginStack.RuntimeFormKey(0x14), condition.FormArgument1, _activeCell) ? 1 : 0,
        Function.GetIsSex or Function.GetPCIsSex when condition.Argument1 <= 1 && condition.Argument2 == 0 => _character.Female == (condition.Argument1 == 1) ? 1 : 0,
        Function.GetLevel => SourcePlayerLevel,
        Function.GetSitting => _player.SittingState,
        Function.IsCurrentFurnitureRef => _player.CurrentFurniture == condition.FormArgument1 ? 1 : 0,
        Function.IsCurrentFurnitureObj => _player.CurrentFurniture is { } seat && FalloutFormList.Means(_pluginStack, condition.FormArgument1,
            _scripts.References!.Get(seat).Base, _scripts.References!.FormLists) ? 1 : 0,
        Function.GetEquipped => InventoryCommands.IsEquipped(_pluginStack.RuntimeFormKey(0x14), condition.FormArgument1) ? 1 : 0,
        Function.IsSneaking => _player.Activity.Sneaking ? 1 : 0,
        Function.IsMoving => new Godot.Vector2(_player.Velocity.X, _player.Velocity.Z).LengthSquared() > .01f ? 1 : 0,
        Function.GetAttacked => IsInCombat(_pluginStack.RuntimeFormKey(0x14)) ? 1 : 0,
        Function.IsRunning => _player.Activity.Running ? 1 : 0,
        Function.IsInCombat => IsInCombat(_pluginStack.RuntimeFormKey(0x14)) ? 1 : 0,
        Function.GetHealthPercentage => ActorHealthPercentage(_pluginStack.RuntimeFormKey(0x14)),
        Function.HasPerk => _playerSkills.HasPerk(condition.FormArgument1) ? 1 : 0,
        Function.IsHardcore => _scripts.Session.Hardcore ? 1 : 0,
        Function.PlayerInRegion => _scripts.References!.IsInRegion(_pluginStack.RuntimeFormKey(0x14), condition.FormArgument1,
            SharedConditions.PlayerPlacement?.Invoke(), _player.UnitsToMeters) ? 1 : 0,
        Function.IsSwimming => _player.Activity.Swimming ? 1 : 0,
        Function.IsWeaponOut => InventoryCommands.IsWeaponOut(_pluginStack.RuntimeFormKey(0x14)) ? 1 : 0,
        Function.GetWeaponAnimType => InventoryCommands.WeaponAnimationType(_pluginStack.RuntimeFormKey(0x14)),
        Function.IsWeaponInList => InventoryCommands.IsWeaponInList(_pluginStack.RuntimeFormKey(0x14), condition.FormArgument1) ? 1 : 0,
        Function.GetArmorRating => DialogueActorValue(_pluginStack.RuntimeFormKey(0x14), 18),
        // The player is on their feet with no blow just fallen, follows no routine, sits by the game's own rules and is no door.
        Function.IsFacingUp or Function.IsLeftUp => 1,
        Function.GetHitLocation => -1,
        Function.GetDetected when !_scripts.References!.IsResident(condition.FormArgument1) => 0,
        Function.GetCurrentAIPackage or Function.GetCurrentAIProcedure or Function.GetAlerted or Function.GetFurnitureMarkerID or
            Function.GetOpenState or Function.GetSandman or Function.GetCannibal or Function.GetUnconscious or
            Function.GetPlantedExplosive or Function.GetDialogueEmotion or Function.GetForceHitReaction => 0,
        _ => throw new NotSupportedException($"Player condition {condition.Function} has no authoritative native state owner."),
    };
}
