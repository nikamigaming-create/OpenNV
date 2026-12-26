using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal sealed partial class RuntimeNativeActorCombat
{
    private NativeActorWeaponAttachment? _packageWeapon;
    private FalloutWeaponPresentation? _packageBipedWeapon;
    private NativeActorCombatAnimation? _packageAim, _packageGrip;
    private bool _packageWeaponPrepared, _weaponChanged;
    private uint _packageWeaponType;
    private bool _packageAimSneaking;
    private FalloutPluginRecord? _packageWeaponPolicySource;
    private bool _packageWeaponsVisible = true;
    internal uint WeaponAnimationType => _enemyWeapon?.WeaponAnimationType ?? _packageWeaponType;
    internal uint ScriptWeaponAnimationType => _enemyWeapon is not null || _packageWeapon is not null || _packageBipedWeapon is not null
        ? FalloutWeaponPresentation.ScriptAnimationType(WeaponAnimationType) : FalloutWeaponPresentation.BareHands;
    internal float ScriptArmorRating
    {
        get
        {
            var context = _context ?? throw new NotSupportedException("Armor rating has no live equipment context.");
            return _world.Defense(_state.Reference, context.Level(), context.Globals).Resistance;
        }
    }
    internal NativeActorWeaponAttachment? AnimationWeapon => OwnsPose ? _enemyObject : _packageWeaponsVisible ? _packageWeapon : null;

    internal bool PackageIsEquipped(FalloutFormKey item)
    {
        var context = _context ?? throw new NotSupportedException("Actor equipment query has no gameplay context.");
        return _world.IsEquipped(_state.Reference, item, context.Level(), context.Globals);
    }

    /// <summary>Whether what this one fights with, bare hands included, is on a list of weapons.</summary>
    internal bool PackageWeaponInList(FalloutPluginStack records, FalloutFormKey list)
    {
        var context = _context ?? throw new NotSupportedException("Actor equipment query has no gameplay context.");
        var weapon = _world.EquippedObject(_state.Reference, 5, context.Level(), context.Globals) ?? FalloutDefaultUnarmedWeapon.Require(records);
        return FalloutFormList.Entries(records, list, _world.FormLists).Any(member => member == weapon);
    }

    internal void PrepareInventoryChange()
    {
        // In a fight the hands change over at the next free moment, as when a
        // weapon breaks. Out of one, what is held is put away and chosen anew.
        if (_state.Engagement is not null && _engagementPrepared)
        {
            _weaponChanged = true;
            return;
        }
        RetireCombatWeaponPresentation();
        _engagementPrepared = false;
    }

    private void PreparePackageWeapon(FalloutPluginRecord package, bool drawn, bool sneaking)
    {
        if (OwnsPose) return;
        if (_packageWeaponPolicySource != package)
        {
            _packageWeaponsVisible = FalloutScriptPackage.Read(package).WeaponsVisible;
            _packageWeaponPolicySource = package;
        }
        _enemyObject?.Root.Hide();
        if (!drawn || !_packageWeaponsVisible || _actor is not RuntimeNativeNpc)
        {
            _packageWeapon?.Root.Hide();
            Activity.SetWeaponDrawn(false);
            return;
        }
        if (!_packageWeaponPrepared)
        {
            _packageWeaponPrepared = true;
            if (SelectCombatWeapon() is { } item)
            {
                var weapon = _world.WeaponPresentation(item.FormKey, false);
                _packageWeaponType = weapon.WeaponAnimationType;
                _world.Inventory(_state.Reference, _context!.Level(), _context.Globals).Contents.Equip(_records, item.FormKey);
                var bipedModel = weapon.BipedList is not null &&
                    FalloutWeaponBipedModels.Read(_records, weapon.Form, ((RuntimeNativeNpc)_actor).Appearance.Female, _world.FormLists)
                        .Any(part => part.ModelPath is not null);
                var attach = weapon.Model is not null ? NativeActorWeaponAttachment.CanAttachSourceModel(weapon, _content) :
                    !bipedModel && !weapon.DefaultUnarmed;
                if (attach)
                    _packageWeapon = new(weapon, _skeleton, _content);
                else if (bipedModel || weapon.Model is not null) _packageBipedWeapon = weapon;
                var directory = _skeletonPath[.._skeletonPath.LastIndexOf('/')];
                if (weapon.HandGripGroup is { } grip && _content.ActorAnimations.Find(directory, grip) is not null)
                    _packageGrip = new(SelectPath(directory, grip), _content, _skeleton, _packageWeapon, true);
            }
        }
        var selected = _packageWeapon?.Weapon ?? _packageBipedWeapon;
        if (selected is not null && (_packageAim is null || _packageAimSneaking != sneaking))
        {
            var directory = _skeletonPath[.._skeletonPath.LastIndexOf('/')];
            _packageAim = new(SelectPath(directory, (sneaking ? "sneak" : "") + selected.AnimationGroup + "aim"),
                _content, _skeleton, _packageWeapon, true);
            _packageAimSneaking = sneaking;
        }
        _packageWeapon?.Root.Show();
        Activity.SetWeaponDrawn(selected is not null);
    }
}
