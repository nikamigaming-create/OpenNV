using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

/// <summary>Joins what is taken, received or suffered to the rest of the running game.</summary>
internal partial class RuntimeNativeOpeningStageDriver
{
    private readonly HashSet<FalloutFormKey> _effectsWithoutLook = [];
    private readonly RandomNumberGenerator _cravings = new();
    private FalloutFormKey PlayerKey => _pluginStack.RuntimeFormKey(0x14);

    private FalloutPlayerEffectHost PlayerEffects() => new(
        condition => EffectCondition(PlayerKey, PlayerKey, condition),
        (source, effects) => _deliveredEffects.Prepare(PlayerKey, PlayerKey, source, effects),
        () => _cravings.Randf(), PlayerEffectPerk, SayPlainly, HeldWeapon);

    // The games' own looks for being hit and for a head that has been hit too hard.
    private const uint HitLook = 0x162, ConcussedLook = 0x164;

    private void Look(uint modifier)
    {
        if (_pluginStack.TryGetEffective(_pluginStack.RuntimeFormKey(modifier), out var record)) _imageSpaceState.Apply(FalloutImageSpaceModifierReader.Read(record));
        else if (_effectsWithoutLook.Add(_pluginStack.RuntimeFormKey(modifier))) GD.Print($"OPENNV_EFFECT_WITHOUT_LOOK modifier={modifier:x}");
    }

    private float EffectCondition(FalloutFormKey target, FalloutFormKey caster, FalloutCondition condition) =>
        SharedConditions.Evaluate(condition, new(target, caster, _scripts.References!.GetLinkedRef));

    private void BindPlayerEffects()
    {
        _playerSkills.Timed = _ingestibles.Modifiers;
        _playerSkills.Taken = _ingestibles.Taken;
        _playerSkills.States = _ingestibles.States;
        _playerSkills.Limbs = value => DialogueActorValue(PlayerKey, value);
        _playerSkills.Needs = value => (float)_ingestibles.Need(value);
        _playerSkills.World = condition => EffectCondition(PlayerKey, PlayerKey, condition);
        _vitals.Extra = _playerSkills.Extra;
        _player.TakeWeaponPoison = _ingestibles.TakePoison;
        // Hidden by a field or by a chem, one is seen from less far away.
        _player.PlacedBody = reference => ReferencePresentation().Nodes.GetValueOrDefault(reference);
        _player.Visibility = () => _playerSkills.Value(48) > 0 ? 0 : 1 - Math.Clamp(_playerSkills.Value(49), 0, 100) / 100;
        var world = _scripts.References!;
        world.ActorEffectCondition = (actor, condition) => EffectCondition(actor, actor, condition);
        world.ActorEffectScripts = (actor, caster, source, effects) => _deliveredEffects.Prepare(actor, caster, source, effects);
        world.LeftOnTheDead = LeftOnTheDead;
        world.KeepAbility = _deliveredEffects.Keep;
    }

    /// <summary>In a few words what is at work on the player, for tools.</summary>
    internal string EffectState => $"strength={_playerSkills.Value(5):f0} endurance={_playerSkills.Value(7):f0} action={_vitals.State.MaximumActionPoints} resist={_playerSkills.Value(18):f0} seen={_player.Visibility?.Invoke():f2} " +
        $"at_work={_ingestibles.Active.Count}+{_deliveredEffects.Capture()?.Active.Count ?? 0} craves={_ingestibles.Addictions.Count} poison={(_ingestibles.Poison is null ? "no" : "yes")} " +
        $"needs={_ingestibles.Needs.Dehydration:f1}/{_ingestibles.Needs.Hunger:f1}/{_ingestibles.Needs.SleepDeprivation:f1} rads={_vitals.State.RadiationRads:f0}";

    // Every perk that has a say changes the number in its turn.
    private float PlayerEffectPerk(byte entry, float value) => _scripts.References!.Perks.Apply((FalloutPerkPoint)entry, value, PlayerKey);

    private IEnumerable<FalloutFormKey> LeftOnTheDead(FalloutFormKey killer, FalloutFormKey dead) => _pluginStack.RuntimeFormId(killer) != 0x14 ? [] :
        _playerSkills.PerkActions.Where(action => action is { Entry: FalloutPerkAction.LeftOnTheDead, List: not null } && action.Conditions.All(group =>
            FalloutCondition.AllPass(group.Value, condition => group.Key == 0 ? EffectCondition(PlayerKey, dead, condition) : EffectCondition(dead, PlayerKey, condition), evaluateRunOn: true)))
            .Select(action => action.List!.Value).ToArray();

    private FalloutFormKey? HeldWeapon() => _inventory.Equipped.Select(_pluginStack.RuntimeFormKey).Where(key => _pluginStack.GetEffective(key).Signature == "WEAP")
        .Select(key => (FalloutFormKey?)key).FirstOrDefault();

    private void SayPlainly(string words) => _inventory.Notifications.Publish([new(FalloutHudEventKind.Words, PlayerKey, 0, Text: words)]);

    /// <summary>What a hit, a blast or a script does to somebody, apart from the wound itself.</summary>
    private Action PrepareReceivedEffects(FalloutFormKey target, FalloutFormKey caster, FalloutIngestible source)
    {
        var player = _pluginStack.RuntimeFormId(target) == 0x14;
        var world = _scripts.References!;
        // The dead and whoever a script has switched off feel nothing.
        if (!player && (world.IsDead(target) || !world.IsEnabled(target))) return static () => { };
        float Ask(FalloutCondition condition) => EffectCondition(target, caster, condition);
        var chosen = source.Effects.Where(effect => (effect.Flags & 0x2000) == 0 && FalloutCondition.AllPass(effect.Conditions, Ask, evaluateRunOn: true)).ToArray();
        foreach (var effect in chosen) if (effect.AdditionalPresentation && _effectsWithoutLook.Add(effect.Form)) GD.Print($"OPENNV_EFFECT_WITHOUT_LOOK effect={effect.Form}");
        var lasting = chosen.Where(FalloutInstantTouchEffects.Owns).ToArray();
        var rest = chosen.Except(lasting).ToArray();
        var first = lasting.Length == 0 ? null : player ? _playerActorValues.PrepareTouchEnchantment(source with { Effects = lasting }, Ask)
            : world.PrepareActorTouchEnchantment(target, source with { Effects = lasting }, Ask);
        // Checked now, and again when it is done: the wound that comes first changes who receives the rest.
        if (rest.Length != 0)
        {
            if (player) _ = _ingestibles.PrepareReceived(source, rest); else _ = world.PrepareActorReceived(target, caster, source, rest, PlayerLevel, _globals);
        }
        return () =>
        {
            if (player ? _vitals.State.ExactHitPoints <= 0 : world.IsDead(target)) return;
            first?.Invoke();
            if (rest.Length == 0) return;
            if (player) _ = _ingestibles.PrepareReceived(source, rest).Commit(); else world.PrepareActorReceived(target, caster, source, rest, PlayerLevel, _globals)();
        };
    }

    private bool _reeling;

    // Everything that goes on by itself while time passes: what was taken, illness, need, and scripts at work on people.
    private void AdvanceEffects(double seconds, bool asleep)
    {
        _playerAbilities.Synchronize();
        _playerAbilities.Advance(seconds);
        _ingestibles.Advance(seconds);
        _ingestibles.Steady(_playerSkills.SteadyChanges(), seconds);
        var reeling = _ingestibles.Concussed && ReadPlayerActorValue("perceptioncondition", FalloutActorValueRead.Current) <= 0;
        if (reeling && !_reeling) Look(ConcussedLook); else if (!reeling && _reeling) _imageSpaceState.Remove(_pluginStack.RuntimeFormKey(ConcussedLook));
        _reeling = reeling;
        if (_gameTime is { } clock) _ingestibles.Want(seconds * clock.TimeScale / 3600, asleep, clock.TimeScale);
        _deliveredEffects.Advance(seconds);
        AdvanceHelper(seconds);
        AdvanceDeeds(seconds);
        _scripts.References?.AdvanceActorIngestibles(seconds, PlayerLevel, _globals);
    }
}
