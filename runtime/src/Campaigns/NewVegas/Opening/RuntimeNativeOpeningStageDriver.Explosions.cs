using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.Campaigns.NewVegas.Opening;

internal partial class RuntimeNativeOpeningStageDriver
{
    private void ConfigureScriptExplosions()
    {
        var world = _scripts.References!;
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Script explosions have no owned content source.");
        var owner = new RuntimeNativeScriptExplosions(_pluginStack, world, content, _player,
            () => _activeCell, () => PlayerLevel, _globals ?? throw new InvalidOperationException("Script explosions have no globals."), DamagePlayer);
        AddChild(owner);
    }
}

// This is the presentation of a real transient EXPL reference. A caller that
// has no mesh (for example a source marker) retains its authoritative placement.
internal sealed partial class RuntimeNativeScriptExplosions : Node3D
{
    private readonly FalloutPluginStack _records;
    private readonly FalloutReferenceWorld _world;
    private readonly RuntimeNativePlayer _player;
    private readonly Func<FalloutFormKey> _cell;
    private readonly Func<int> _level;
    private readonly FalloutGlobalState _globals;
    private readonly Action<FalloutWeaponDamage, byte> _damagePlayer;
    private readonly RuntimeNativeShotEffects _effects;
    private readonly Func<FalloutTransientExplosionRequest, FalloutPreparedTransientExplosion?> _prepare;

    internal RuntimeNativeScriptExplosions(FalloutPluginStack records, FalloutReferenceWorld world,
        RuntimeLiveContentSource content, RuntimeNativePlayer player, Func<FalloutFormKey> cell,
        Func<int> level, FalloutGlobalState globals, Action<FalloutWeaponDamage, byte> damagePlayer)
    {
        Name = "OwnedScriptExplosions";
        _records = records;
        _world = world;
        _player = player;
        _cell = cell;
        _level = level;
        _globals = globals;
        _damagePlayer = damagePlayer;
        _effects = new(records, content, player.UnitsToMeters, null, player.CollisionMask | player.CollisionLayer);
        AddChild(_effects);
        _prepare = Prepare;
    }

    public override void _Ready()
    {
        _world.TransientExplosions.Prepare = _prepare;
        _world.TransientExplosions.Adjust = Adjust;
        _world.TransientExplosions.Standing = _world.PlacementNow;
    }

    public override void _ExitTree()
    {
        if (_world.TransientExplosions.Prepare == _prepare) _world.TransientExplosions.RetirePresentation();
    }

    private readonly Dictionary<uint, Node3D> _seen = [];

    private void Adjust(uint id, int axis, float value)
    {
        if (!_seen.TryGetValue(id, out var root) || !IsInstanceValid(root) || !root.IsInsideTree()) return;
        if (axis < 0)
        {
            if (value > 0) root.Scale = Vector3.One * value;
            return;
        }
        var at = root.GlobalPosition;
        value *= _player.UnitsToMeters;
        root.GlobalPosition = axis switch { 0 => at with { X = value }, 1 => at with { Z = -value }, _ => at with { Y = value } };
    }

    private FalloutPreparedTransientExplosion? Prepare(FalloutTransientExplosionRequest request)
    {
        if (!IsInsideTree() || !IsInstanceValid(_player) || !_player.IsInsideTree())
            throw new InvalidOperationException("Script explosion presentation is not resident.");
        if (_records.RuntimeFormId(request.Caller) != 0x14 && !_world.IsResident(request.Caller))
            return null;
        var units = _player.UnitsToMeters;
        var position = _player.GlobalPosition / units;
        var rotation = GamebryoCoordinate.ReferenceEuler(_player.GlobalBasis);
        var player = new FalloutReferencePlacement(_cell(), [position.X, -position.Z, position.Y], [rotation.X, rotation.Y, rotation.Z]);
        var placement = _world.SpawnPlacement(request.Caller, player, units);
        if (request.Distance != 0)
        {
            var turn = placement.RotationRadians[2] + request.Side switch { 1 => MathF.PI, 2 => -MathF.PI / 2, 3 => MathF.PI / 2, _ => 0 };
            placement = placement with { Position = [placement.Position[0] + MathF.Sin(turn) * request.Distance, placement.Position[1] + MathF.Cos(turn) * request.Distance, placement.Position[2]] };
        }
        placement.Validate();
        var callerCell = FalloutCellSceneReader.ReadDefinition(_records, placement.Cell);
        var activeCell = FalloutCellSceneReader.ReadDefinition(_records, player.Cell);
        if (callerCell.Worldspace != activeCell.Worldspace || callerCell.Worldspace is null && callerCell.FormKey != activeCell.FormKey)
            return null;
        var mask = _player.CollisionMask | _player.CollisionLayer;
        if (mask == 0 || !float.IsFinite(units) || units <= 0)
            throw new InvalidDataException("Placed explosion has invalid world physics inputs.");
        var point = GamebryoCoordinate.ConvertVector(new Vector3(placement.Position[0], placement.Position[1], placement.Position[2])) * units;
        if (_player.CanOccupyPosition?.Invoke(point) != true)
            return null;
        var basis = GamebryoCoordinate.ConvertReferenceEuler(new Vector3(placement.RotationRadians[0], placement.RotationRadians[1], placement.RotationRadians[2]), 1);
        var (blast, left) = request.Explosion.Admitted();
        if (left is not null) GD.PushWarning($"OPENNV_SCRIPT_EXPLOSION_PARTIAL source={request.Explosion.Form} {left}");
        var prepared = _effects.PrepareExplosion(blast, new(basis, point));
        return new(placement, (id, completed, failed) =>
        {
            var root = prepared.Start(() =>
            {
                _seen.Remove(id);
                completed();
            }, failed);
            root.SetMeta("opennv_transient_reference", id);
            _seen[id] = root;
            _ = RuntimeNativeExplosionCombat.Detonate(root, root, _records, blast,
                new(blast.Damage, 1, 0, 1), point, mask, units, request.Caller, _level(), _globals, _player, _damagePlayer);
            // What the blast leaves behind: a crater, a fire, a cloud.
            if (request.Explosion.PlacedImpactObject is { } leaves) _ = _world.Place(leaves, placement);
            GD.Print($"OPENNV_SCRIPT_EXPLOSION reference={id:x8} source={request.Explosion.Form} caller={request.Caller}");
        }, prepared.Dispose);
    }
}
