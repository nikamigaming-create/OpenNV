using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Ui;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime;

public partial class RuntimeCoordinator
{
    // How far off somebody in the sights is still made out, and how near a grenade has to be to matter to the player.
    private const float FoeInSight = 120, BlastWorry = 12;
    private ulong _hudStealthAsked, _hudRadsAsked;
    private NativeHudStealth _hudStealth;
    private float _hudRadsBefore, _hudRadsRate;

    private ulong _hudAsked;
    private NativeHudStatus? _hudLast;

    // Twenty times a second is as often as anybody can read it, and asking takes a look into the world.
    private NativeHudStatus? NativeHudStatus()
    {
        var now = Time.GetTicksMsec();
        if (_hudLast is null || now - _hudAsked >= 50)
        {
            _hudAsked = now;
            _hudLast = ReadHudStatus();
        }
        return _hudLast;
    }

    private NativeHudStatus? ReadHudStatus()
    {
        if (_nativePlayer is not { } player || _nativeOpeningStageDriver is not { } driver || _nativeReferences is not { } world || _nativePluginStack is not { } records) return null;
        var vitals = driver.Vitals;
        var self = records.RuntimeFormKey(0x14);
        var now = Time.GetTicksMsec();
        if (now - _hudRadsAsked >= 1000)
        {
            // What has built up over the last second. Medicine that takes some away does not count.
            _hudRadsRate = _hudRadsAsked == 0 ? 0 : Math.Max(0, vitals.RadiationRads - _hudRadsBefore) * 1000 / (now - _hudRadsAsked);
            _hudRadsBefore = vitals.RadiationRads;
            _hudRadsAsked = now;
        }
        NativeHudStealth? stealth = null;
        if (player.Activity.Sneaking)
        {
            if (now - _hudStealthAsked >= 250)
            {
                _hudStealthAsked = now;
                _hudStealth = HowHidden(self);
            }
            stealth = _hudStealth;
        }
        var body = _hudBody ??= FalloutBodyPartData.Read(records.GetEffective(records.RuntimeFormKey(0x1d)));
        var crippled = Enumerable.Range(25, 6).Where(limb => vitals.LimbCondition(body, limb) <= 0).ToHashSet();
        var eye = player.Camera.GlobalTransform;
        float Around(Vector3 point)
        {
            var away = point - eye.Origin;
            var ahead = -eye.Basis.Z;
            return Mathf.Wrap(MathF.Atan2(away.X, -away.Z) - MathF.Atan2(ahead.X, -ahead.Z), -MathF.PI, MathF.PI);
        }
        return new(FoeInSights(player, world, self), stealth, vitals.RadiationRads, _hudRadsRate, crippled,
            driver.LastHitBy is { } attacker && _nativeReferencePresentation?.Nodes.GetValueOrDefault(attacker) is { } by && IsInstanceValid(by) ? Around(by.GlobalPosition) : null,
            driver.HitsTaken, [.. RuntimeNativeProjectileFlight.AboutToExplode(GetTree()).Where(point => point.DistanceSquaredTo(player.GlobalPosition) < BlastWorry * BlastWorry).Select(Around)],
            driver.LastArmor, world.LastArmorStruck.Armor, world.LastArmorStruck.Blow, player.AmmunitionKind, BodilyNeeds(driver, records, vitals, crippled.Count != 0),
            FalloutDisplayRules.Severity(records, "RADS", vitals.RadiationRads) ?? 0);
    }

    private FalloutBodyPartData? _hudBody;

    // What the body goes without by now, each once it has reached its first stage. Radiation and broken limbs matter to everybody.
    private static HashSet<string> BodilyNeeds(Campaigns.NewVegas.Opening.RuntimeNativeOpeningStageDriver driver, FalloutPluginStack records, GameplayVitals vitals, bool crippled)
    {
        var result = new HashSet<string>();
        foreach (var (kind, level, tile) in new[] { ("DEHY", driver.Needs.Dehydration, "Dehydration"), ("HUNG", driver.Needs.Hunger, "Hunger"), ("SLPD", driver.Needs.SleepDeprivation, "Sleep"), ("RADS", vitals.RadiationRads, "Rads") })
            if ((driver.Hardcore || kind == "RADS") && FalloutBodilyStage.At(records, kind, level)?.Spell is not null) result.Add(tile);
        if (crippled) result.Add("LMBs");
        return result;
    }

    private (FalloutFormKey? Cell, float Turn) _tacticalNorth;
    private float TacticalNorth(FalloutFormKey? cell)
    {
        if (_tacticalNorth.Cell != cell) _tacticalNorth = (cell, _nativeReferences?.NorthTurn(cell) ?? 0);
        return _tacticalNorth.Turn;
    }

    private (ulong At, bool Danger) _tacticalDanger;
    private Presentation.Ui.TacticalBody TacticalBodyNow()
    {
        var now = Time.GetTicksMsec();
        if (now - _tacticalDanger.At >= 250) _tacticalDanger = (now, RuntimeNativeActorCombat.PlayerMeleeTargets(_nativePlayer!).Any(actor => !actor.Dead && actor.FightsPlayer));
        if (_nativeOpeningStageDriver is not { Hardcore: true } driver) return new(0, 0, 0, _tacticalDanger.Danger);
        static float Share(double level) => (float)Math.Round(Math.Clamp(level / 1000, 0, 1), 3);
        return new(Share(driver.Needs.Dehydration), Share(driver.Needs.Hunger), Share(driver.Needs.SleepDeprivation), _tacticalDanger.Danger);
    }

    // Hidden while nobody notices, detected once somebody does, caution while somebody on edge does or looks for the player, danger once somebody is after them and knows where they are.
    private NativeHudStealth HowHidden(FalloutFormKey self)
    {
        var near = RuntimeNativeActorCombat.PlayerMeleeTargets(_nativePlayer!).Where(actor => !actor.Dead).ToArray();
        if (near.Any(actor => actor.FightsPlayer && !actor.SearchesPlayer)) return NativeHudStealth.Danger;
        if (near.Any(actor => actor.SearchesPlayer)) return NativeHudStealth.Caution;
        var onlookers = RuntimeNativeActorCombat.Onlookers(self);
        return onlookers.Count == 0 ? NativeHudStealth.Hidden : onlookers.Any(actor => actor.WarnsPlayer) ? NativeHudStealth.Caution : NativeHudStealth.Detected;
    }

    private NativeHudFoe? FoeInSights(RuntimeNativePlayer player, FalloutReferenceWorld world, FalloutFormKey self)
    {
        var eye = player.Camera.GlobalTransform;
        using var query = NativeRays.Between(eye.Origin, eye.Origin - eye.Basis.Z * FoeInSight, player.CollisionMask | player.CollisionLayer, NativeHold.Keep(new Godot.Collections.Array<Rid>(player.CombatCollisionRids)));
        // The same way a shot goes, which meets the parts of a body.
        query.CollideWithAreas = true;
        using var hit = player.GetWorld3D().DirectSpaceState.IntersectRay(query);
        if (hit.Count == 0 || hit["collider"].AsGodotObject() is not Node collider || RuntimeNativeActorCombat.Find(collider) is not { Dead: false } actor) return null;
        var hostile = actor.FightsPlayer || actor.WarnsPlayer || world.ActorRelation(actor.Who, self) == 1;
        var health = world.Health(actor.Who);
        var most = Math.Max(1, health.Base + health.Permanent + health.Temporary);
        string? numbers = null;
        if (world.Perks.Has(FalloutPerkPoint.SeesHealth, self, null, actor.Who))
        {
            var defense = world.Defense(actor.Who, _nativeOpeningStageDriver!.PlayerLevel, _nativeGlobals!);
            numbers = $"{MathF.Ceiling(health.Current):0}/{most:0}" + (defense.Threshold > 0 ? $"  DT {defense.Threshold:0}" : "");
        }
        var hurt = FalloutDisplayRules.Hurt(health.Current, most);
        return hurt is null && numbers is null ? null : new(world.ActorDisplayName(actor.Who), hurt, numbers, hostile);
    }
}
