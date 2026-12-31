using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativePlayerActor
{
    private Node3D? _projectileNode;
    private NativeActorMuzzle? _muzzle;
    internal object? MuzzleState => _muzzle?.State;

    private Node3D ProjectileNode() => _projectileNode ??= _equippedObject?.Muzzle ?? throw new NotSupportedException("Nothing is held that could fire.");

    internal Transform3D ProjectileTransform() => Weapon is { IsThrownWeapon: true } or { IsMine: true }
        ? _equippedObject!.ReleaseTransform(Skeleton) : _equippedObject!.MuzzleTransform(Skeleton);
    /// <summary>Where the mark that shots leave by lies in the hand that has the gun.</summary>
    internal Transform3D MarkInHand => Skeleton.Node.GetBoneGlobalPose(Skeleton.BoneIndex("Bip01 R Hand")).AffineInverse() * ProjectileTransformInSkeleton();
    private Transform3D ProjectileTransformInSkeleton() => Skeleton.Node.GlobalTransform.AffineInverse() * ProjectileTransform();
    internal Transform3D ShellTransform() => _equippedObject!.Socket(Skeleton, "ShellCasingNode");
    internal bool HasShellSocket => _equippedObject?.HasSocket("ShellCasingNode") == true;

    private Transform3D WeaponNodeInSkeleton(Node3D source) =>
        (_equippedObject ?? throw new InvalidOperationException("Player weapon source attachment is absent."))
            .TransformInSkeleton(Skeleton, source);

    internal void PrepareMuzzle(FalloutProjectile projectile, NativeOwnedAnimationSoundPlayer? sounds = null,
        Func<NodePath, Node3D>? soundEmitter = null)
    {
        if (!projectile.HasMuzzleFlash && projectile.MuzzleLight is null) return;
        _muzzle ??= new(_records, _content, ProjectileNode(), Skeleton.UnitsToMetres);
        _muzzle.Prepare(projectile, _first && _xrLeftArm is null, sounds, soundEmitter);
    }
    internal Node3D MuzzleAddonSoundEmitter(NodePath path) => (_muzzle ??
        throw new NotSupportedException("World muzzle audio emitter is absent.")).AddonSoundEmitter(path);
    internal void FlashMuzzle() => _muzzle?.Flash();
    internal void RetireMuzzleSounds() => _muzzle?.RetireSounds();
    private void AdvanceMuzzle(double delta) => _muzzle?.Advance(delta);
}
