using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;

namespace OpenNV.Runtime.World.Cells;

/// <summary>Aiming with hands, blades and thrown things. All of them go for the whole of somebody and not for a part.</summary>
internal partial class RuntimeNativePlayer
{
    // Bare hands are nothing that is carried, yet what is queued for them has to know them again.
    private static readonly Guid BareHands = new("8f0c1f6e-2f64-4d8e-9d0b-6a2f5c1f7b11");
    private float _lungeSeconds, _vatsAfterDrawing;

    /// <summary>Queues so many attacks on whoever is looked at in VATS and lets them happen, for tools.</summary>
    internal string AimAt(int count)
    {
        if (!VatsMenuActive || _vatsPreparing) return $"active={VatsMenuActive} preparing={_vatsPreparing} error={_vatsError} reason={_vatsLastReason}";
        var targets = VatsTargets();
        if (targets.Where(target => target.Visible).MaxBy(target => target.Chance) is not { } best) return $"nobody to aim at among {targets.Count}";
        var queued = 0;
        string? stopped = null;
        for (; queued < count; queued++) try { QueueVatsTarget(best); }
            catch (InvalidOperationException error)
            {
                stopped = error.Message;
                break;
            }
        if (queued > 0) BeginVatsExecution();
        return $"{best.ActorName}/{best.PartName} chance={best.Chance:f0} cost={best.ActionPointCost:f0} of {targets.Count} queued={queued} {stopped}";
    }

    internal string AimState => $"phase={_vats?.CurrentPhase} done={_vats?.CompletedAttacks}/{_vats?.Queue.Count} hits={string.Join(' ', _vats?.Impacts.Select(hit => $"{hit.HealthBefore:f0}>{hit.HealthAfter:f0}") ?? [])} reason={_vatsLastReason} error={_vatsError}";

    private Guid? VatsInstance(FalloutFormKey weapon) => _presentationInventory!.EquippedObject(_presentationRecords!, 5) is null ? BareHands :
        _presentationInventory.SelectedWeapon(weapon).Extra.Instance;

    // Of a stack of thrown things each is as good as the next.
    private bool HoldsQueued(FalloutWeaponPresentation weapon, FalloutVatsSession.Attack attack) =>
        weapon.Form == attack.Weapon && (weapon.IsThrownWeapon || VatsInstance(weapon.Form) == attack.WeaponInstance);

    private static bool AimsAtAll(FalloutWeaponPresentation weapon) => IsMeleeWeapon(weapon) || weapon.IsThrownWeapon;

    /// <summary>The chance of a blow or a throw. The settings are the games' own; how they go together is ours.</summary>
    private float CloseChance(FalloutWeaponPresentation weapon, FalloutProjectile? thrown, float distance, float skill)
    {
        float Setting(string name) => _presentationRecords!.NumericSettings.Float(name);
        var arms = CrippledArms(_vatsVitals!.State);
        float chance;
        if (thrown is null)
        {
            if (distance > Setting("fVATSMeleeMaxDistance")) return 0;
            var sound = weapon.WeaponAnimationType == 1 ? arms.Right ? 0 : 1 : ((arms.Left ? 0 : 1) + (arms.Right ? 0 : 1)) / 2f;
            chance = Setting("fVATSMeleeChanceMult") * (Setting("fVATSMeleeArmConditionBase") + Setting("fVATSMeleeArmConditionMult") * sound);
        }
        else
        {
            var nearest = Setting("fVATSGrenadeRangeMin");
            var speed = PerkValue(FalloutPerkPoint.ThrowSpeed, thrown.Speed, weapon.Form);
            var pull = thrown.Gravity * _configuration.Simulation.GravityMetersPerSecondSquared / UnitsToMeters;
            var farthest = pull > 0 ? speed * speed / pull : thrown.Range;
            if (distance > farthest) return 0;
            var reach = farthest * Setting(weapon.WeaponAnimationType == 13 ? "fVATSThrownWeaponRangeMult" : "fVATSGrenadeRangeMult");
            var share = Setting("fVATSGrenadeSkillFactor");
            chance = Setting("fVATSGrenadeChanceMult") * (1 - share + share * Math.Clamp(skill, 0, 100) / 100) * Math.Clamp(1 - Math.Max(0, distance - nearest) / Math.Max(1, reach - nearest), 0, 1);
            if (arms.Left || arms.Right) chance *= _presentationRecords!.IsStandaloneFallout3 ? .5f : Setting("fVATSCrippledArmThrowingPenalty");
        }
        return Math.Clamp(chance * 100, 0, Setting("fVATSMaxChance"));
    }

    /// <summary>Goes up to whoever is to be struck. True when near enough, false when there is no getting there, and nothing while on the way.</summary>
    private bool? CloseIn(FalloutVatsSession.Attack attack, FalloutWeaponPresentation weapon, float delta)
    {
        if (!_vatsActors.TryGetValue(attack.Target.Reference, out var actor)) return false;
        var (distance, reach) = MeleeDistance(weapon, actor.Combat);
        if (distance <= reach * .9f)
        {
            _lungeSeconds = 0;
            return true;
        }
        if ((_lungeSeconds += delta) > 1.6f)
        {
            _lungeSeconds = 0;
            return distance <= reach;
        }
        // As fast as the farthest leap takes half a second.
        var toward = actor.Node.GlobalPosition - GlobalPosition;
        toward.Y = 0;
        if (toward.LengthSquared() < .0001f) return distance <= reach;
        var step = toward.Normalized() * Math.Min(Math.Max(.05f, distance - reach * .8f), _presentationRecords!.NumericSettings.Float("fVATSMeleeMaxDistance") * UnitsToMeters * 2 * delta);
        using var stopped = MoveAndCollide(step);
        if (stopped is not null) using (MoveAndCollide(stopped.GetRemainder().Slide(stopped.GetNormal()))) { }
        return null;
    }

    private (Node Collider, Vector3 Point, Vector3 Normal)? AimedContact(FalloutVatsSession.Attack attack, FalloutWeaponPresentation weapon)
    {
        if (!_vatsActors.TryGetValue(attack.Target.Reference, out var actor) || !ActorAvailable(actor)) return null;
        var (distance, reach) = MeleeDistance(weapon, actor.Combat);
        var contact = attack.Success && distance <= reach ? actor.Combat.PlayerMeleeContact(DetectionOrigin, SelfQueryBodies) : null;
        GD.Print($"OPENNV_VATS_BLOW target={attack.Target.Reference} success={attack.Success} distance={distance:f2} reach={reach:f2} landed={contact is not null}");
        return contact;
    }

    /// <summary>Which way to throw so that it comes down where it should. Where that is too far, as far as it goes.</summary>
    internal static Vector3 ThrowDirection(Vector3 from, Vector3 to, float speed, float gravity)
    {
        var offset = to - from;
        var flat = new Vector3(offset.X, 0, offset.Z);
        var distance = flat.Length();
        if (gravity <= 0 || distance < .01f || speed <= 0) return offset.Normalized();
        var square = speed * speed;
        var root = square * square - gravity * (gravity * distance * distance + 2 * offset.Y * square);
        var rise = root < 0 ? 1 : (square - MathF.Sqrt(root)) / (gravity * distance);
        return (flat / distance + Vector3.Up * rise).Normalized();
    }
}
