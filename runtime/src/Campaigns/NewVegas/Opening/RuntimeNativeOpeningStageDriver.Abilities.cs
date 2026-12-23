using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    private FalloutPlayerAbilityScripts _playerAbilities = null!;
    private FalloutDeliveredEffects _deliveredEffects = null!;

    private void BindPlayerAbilityState(FalloutNativeCampaignRestore? restore, FalloutGameTime? gameTime)
    {
        if (restore is not null && (restore.State.PlayerSkillValues is null || restore.State.PlayerAbilityScripts is null))
            throw new InvalidDataException("Current gameplay restore requires complete player skill/effect authority.");
        if (restore?.State.PlayerSkillValues is { } skills) _playerSkills.RestoreValues(skills);
        _playerAbilities = new(_pluginStack, _playerSkills.SelectedConstantEffects, _playerSkills.AbilityCondition,
            restore?.State.PlayerAbilityScripts, restore?.OriginalAbilityAdmission);
        var executor = new FalloutReferenceScripts(_pluginStack, _scripts.References!, _quests,
            new(AbilityCurrentFurniture, ApplyReferenceEffect, _scripts.MessageResults.Take,
                actor => (_speech ?? throw new NotSupportedException("Ability speech query requires initialized native speech.")).IsTalking(actor),
                ActorValue, IsPlayerTagSkill, _globals, ApplyNativeSourceCommand, IsInCombat, IsInSameCell, _scripts.Events,
                ReferenceDistance, IsInInterior,
                (reference, group, initialization) => ReferencePresentation().PlayGroup(reference, group, initialization),
                (reference, group) => ReferencePresentation().IsAnimPlaying(reference, group),
                () => (_vitals ?? throw new NotSupportedException("Ability level query requires initialized player vitals.")).State.Level,
                () => _scripts.Session.LocationSpecificLoadScreensOnly, () => _scripts.Session.InCharGen,
                reference => ReferencePresentation().GetOpenState(reference),
                ReadActorValue: ReadActorValue, ChangeActorValue: ChangeActorValue, Inventory: InventoryCommands,
                Challenges: _scripts.Challenges, HeadingAngle: ReferenceHeadingAngle,
                ResetPlayerHealth: () => (_vitals ?? throw new NotSupportedException("Ability ResetHealth requires initialized player vitals.")).ResetHealth(),
                CurrentPackage: CurrentActorPackage, Sitting: ActorSitting, TagSkills: _tagSkills, IsInCell: IsInCell,
                IsHardcore: () => _scripts.Session.Hardcore,
                RewardXp: value => (_experience ?? throw new NotSupportedException("Ability XP command requires initialized experience.")).Reward(value),
                GameTime: gameTime, RewardKarma: RewardPlayerKarma, Engine: ScriptEngine,
                PlayerPlacement: () => PlayerStands, UnitsToMetres: () => _player.UnitsToMeters));
        _playerAbilities.BindExecutor(executor.ExecuteActiveEffect);
        _runOnPlayer = (script, program) => executor.ExecuteActiveEffect(PlayerKey, script, program, new(script));
        _deliveredEffects = new(_pluginStack, executor.ExecuteActiveEffect, restore?.State.DeliveredEffects)
        {
            Exists = actor => _pluginStack.RuntimeFormId(actor) == 0x14 || _scripts.References!.StillThere(actor),
            Failed = (state, error) => Godot.GD.PushError($"OPENNV_EFFECT_SCRIPT_UNBOUND target={state.Target} source={state.Source} effect={state.Effect} {error.Message}"),
        };
        _playerSkills.BindAbilityScripts(_playerAbilities);
        _playerActorValues.BindAbilityLifecycle(_playerAbilities.Synchronize);
    }

    private bool AbilityCurrentFurniture(FalloutFormKey actor, FalloutFormKey furniture)
    {
        if (_pluginStack.RuntimeFormId(actor) == 0x14) return _player.CurrentFurniture == furniture;
        return GetTree().Root.FindChildren("*", "", true, false).OfType<RuntimeNativeNpc>()
            .Single(npc => npc.Appearance.Reference == actor).CurrentFurniture == furniture;
    }
    private void ChangePlayerActorValue(string name, string operation, double value)
    {
        if (name.Equals("health", StringComparison.OrdinalIgnoreCase) || FalloutBodyPartData.LimbActorValue(name) is not null)
        {
            (_vitals ?? throw new NotSupportedException("Player health/anatomy write requires initialized vitals."))
                .TryChangeActorValue(name, operation, value);
            return;
        }
        if (OpenNV.Runtime.Content.Definitions.FalloutActorValueNames.TryParse(name, out var id) && (int)id is 12 or 54 or 73 or 74 or 75)
        {
            (operation, value) = FalloutActorValueCommands.Directed(operation, value);
            var change = (float)FalloutActorValueCommands.Argument(operation, value); var points = (int)id == 12;
            var now = (int)id switch { 12 => Vitals.ExactActionPoints, 54 => Vitals.RadiationRads, _ => (float)_ingestibles.Need((int)id) };
            // Of radiation, hunger, thirst and tiredness harm is having more, and being made better is having less.
            var next = FalloutActorValueCommands.Operation(operation) switch
            {
                FalloutActorValueOperation.Damage => points ? now - change : now + change,
                FalloutActorValueOperation.Restore => points ? now + change : now - change,
                FalloutActorValueOperation.SetBase or FalloutActorValueOperation.ForceCurrent => change,
                _ => now + change
            };
            if ((int)id == 54) _vitals.Publish(Vitals with { RadiationRads = Math.Max(0, next) });
            else if (points)
            {
                next = Math.Clamp(next, 0, Vitals.MaximumActionPoints); var shown = (int)MathF.Ceiling(next);
                _vitals.Publish(Vitals with { ActionPoints = shown, ActionPointFraction = shown - next });
            }
            else _ingestibles.SetNeed((int)id, Math.Max(0, next));
            return;
        }
        if (_playerSkills.IsSkill(name)) _playerSkills.ChangeSkill(name, operation, value);
        else if (!FalloutPlayerActorValues.HasPool(name) && FalloutPlayerActorValues.IsMade((int)id)) _playerActorValues.ChangeMade((int)id, operation, value, _playerSkills.Value((int)id));
        else _playerActorValues.Change(name, operation, value);
    }
}
