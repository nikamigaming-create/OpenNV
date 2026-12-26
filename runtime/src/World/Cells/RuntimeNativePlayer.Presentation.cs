using OpenNV.Runtime.SceneGraph;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Actors;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.World.Cells;

internal partial class RuntimeNativePlayer
{
    private FalloutPluginStack? _presentationRecords;
    private FalloutPlayerInventory? _presentationInventory;
    private IFalloutFormLists? _presentationFormLists;
    private Func<FalloutNpcAppearance>? _appearance;
    private Func<long>? _appearanceRevision;
    private Func<FalloutScriptSession>? _playerPolicy;
    private long _presentationAppearanceRevision = -1;
    private Func<Color>? _presentationAmbient;
    private RuntimeNativePlayerActor? _firstPerson, _thirdPerson;
    private SubViewport? _firstPersonView;
    private Camera3D? _firstPersonCamera;
    private NativeIsolatedViewLighting? _firstPersonLighting;
    private TextureRect? _firstPersonPixels;
    private uint[]? _presentationEquipment;
    private long _presentationInventoryRevision = -1;
    private byte _presentationWeaponMods;
    private Guid? _presentationWeaponInstance;
    private string? _presentationError;
    private bool _thirdPersonMode, _aiming;
    private FalloutWeaponSight? _weaponSight;
    /// <summary>Whether the player looks down the sights, or points a tracked weapon.</summary>
    internal bool AimsDown => _xr is { BoardActive: false } ? _weaponHandling is { Drawn: true } : WeaponAiming;
    private bool WeaponAiming => _aiming && _weaponHandling is { Drawn: true } && FalloutWeaponSight.CanAim(_firstPerson?.Weapon);
    private readonly Godot.Collections.Array<Rid> _selfQueryBodies = [];
    private float _thirdPersonDistance = 2;
    internal object PresentationState => new
    {
        thirdPerson = _thirdPersonMode,
        hexView = HexWorldView,
        hexInput = HexViewActive,
        hexTarget = _hexTarget?.ToString(),
        zoomMeters = _thirdPersonDistance,
        appearanceRevision = _presentationAppearanceRevision,
        sourceScale = _sourceScale,
        pipBoyLight = PipBoyLightObservation,
        toddler = _playerPolicy?.Invoke().PlayerToddler ?? false,
        aiming = WeaponAiming,
        sight = _weaponSight is null ? null : new
        {
            horizontalDegrees = _weaponSight.HorizontalDegrees,
            targetDegrees = _weaponSight.TargetDegrees,
            transitionSeconds = _weaponSight.TransitionSeconds,
            worldVerticalDegrees = _camera.Fov,
            firstPersonVerticalDegrees = _firstPersonCamera?.Fov,
            projection = _xr is null ? "flat-source-weapon" : "OpenXR-runtime",
            retailTransition = "unverified"
        },
        first = _firstPerson?.State,
        firstPersonLighting = _firstPersonLighting?.State,
        third = _thirdPerson?.State,
        error = _presentationError,
        fatigueKnockout = FatigueKnockoutObservation,
        weaponHandling = WeaponHandlingState,
        limbMovement = LimbMovementState,
        xr = XrState
    };

    internal void ConfigurePresentation(FalloutPluginStack records, FalloutPlayerInventory inventory,
        Func<FalloutNpcAppearance> appearance, Func<Color> ambient, FalloutWeaponHandlingSnapshot? handling = null,
        Func<long>? appearanceRevision = null, Func<FalloutScriptSession>? playerPolicy = null,
        IFalloutFormLists? formLists = null)
    {
        _presentationRecords = records;
        _presentationInventory = inventory;
        _appearance = appearance;
        _presentationAmbient = ambient;
        _appearanceRevision = appearanceRevision;
        _presentationFormLists = formLists;
        _playerPolicy = playerPolicy;
        ConfigurePipBoyLight(records);
        if (playerPolicy is not null) ApplySourceScale(playerPolicy().PlayerScale);
        _weaponHandling = FalloutWeaponHandling.CreatePlayer(inventory);
        if (handling is not null) _weaponHandling.Restore(handling, key => FalloutWeaponPresentation.Read(records, key, formLists: formLists),
            (key, mods) => FalloutWeaponPresentation.Read(records, key, weaponMods: mods, formLists: formLists));
        ApplyFightingPermission();
    }

    private void ApplyFightingPermission()
    {
        if (_weaponHandling?.LowerIfFightingDisabled(SourceControls.Fighting) != true) return;
        Activity.SetWeaponDrawn(false);
        _firstPerson?.SetDrawn(false);
        _thirdPerson?.SetDrawn(false);
    }

    private bool PresentationInput(InputEvent input)
    {
        // Scripted speech can allow looking while holding locomotion.
        // Keep orbit and zoom independent of the walk/activate permission.
        if (!_movementEnabled && HexCanLook && input is InputEventMouse && HexPointerInput(input)) return true;
        if (_modalInput || !_movementEnabled || _furniturePhase != 0 || _sourceCamera is not null) return false;
        if (_inputControls is not null && input.IsActionPressed(InputSystem.RuntimeNativeInputControls.Action(8), allowEcho: false))
        {
            if (SourceControls.Sneaking) Activity.SetMovement(Running, !Activity.Sneaking);
            return true;
        }
        if (HexPointerInput(input)) return true;
        if (WeaponInput(input)) return true;
        if ((_inputControls is not null ? input.IsActionPressed(InputSystem.RuntimeNativeInputControls.Action(13), allowEcho: false)
            : input is InputEventKey { Pressed: true, Echo: false, PhysicalKeycode: Key.F }) && GetMeta("opennv_source_pointofview_enabled", true).AsBool())
        {
            if (HexPresentation) _hexSuspended = !_hexSuspended;
            else _thirdPersonMode = !_thirdPersonMode;
            PublishThirdPersonCamera();
            return true;
        }
        if (_inputControls is not null && (input.IsActionPressed(InputSystem.RuntimeNativeInputControls.Action(6), allowEcho: false) ||
            input.IsActionReleased(InputSystem.RuntimeNativeInputControls.Action(6))))
        {
            _aiming = input.IsActionPressed(InputSystem.RuntimeNativeInputControls.Action(6), allowEcho: false);
            return true;
        }
        if (input is InputEventMouseButton mouse)
        {
            if (_inputControls is null && mouse.ButtonIndex == MouseButton.Right)
            {
                _aiming = mouse.Pressed;
                return true;
            }
            if (mouse.Pressed && mouse.ButtonIndex is MouseButton.WheelUp or MouseButton.WheelDown && GetMeta("opennv_source_pointofview_enabled", true).AsBool())
            {
                if (mouse.ButtonIndex == MouseButton.WheelDown)
                {
                    _thirdPersonDistance = _thirdPersonMode ? Math.Min(5, _thirdPersonDistance + .25f) : .5f;
                    _thirdPersonMode = true;
                }
                else if (_thirdPersonMode)
                {
                    _thirdPersonDistance -= .25f;
                    if (_thirdPersonDistance < .5f) _thirdPersonMode = false;
                }
                PublishThirdPersonCamera();
                return true;
            }
        }
        return false;
    }

    private void PublishThirdPersonCamera()
    {
        PublishSelfCameraVisibility();
        if (_xr is not null) return;
        // Selection owns one completed camera pose for both the live view and
        // its asynchronous fragment sampler. Ordinary modal presentation must
        // not republish an uncorrected orbit while those samples are pending.
        if (_vats?.CurrentPhase == FalloutVatsSession.Phase.Selecting &&
            _vatsCompletedCameraTransform is { } selectedView)
        {
            _camera.GlobalTransform = selectedView;
            return;
        }
        if (_sourceCamera is not null || _furniturePhase != 0)
        {
            _sourceFirstPersonAudioFrame = _camera.GlobalTransform;
            _sourceAudioFramePublished = true;
            return;
        }
        if (!_thirdPersonMode && _firstPerson is { Toddler: true })
        {
            _camera.Transform = _firstPerson.SourceCamera * new Transform3D(new Basis(Vector3.Right, _pitchRadians), Vector3.Zero);
            _sourceFirstPersonAudioFrame = _camera.GlobalTransform;
            _sourceAudioFramePublished = true;
            return;
        }
        var head = EyeFromFeet;
        var basis = new Basis(Vector3.Right, _pitchRadians);
        // The actual first-person eye frame excludes the third-person pullback.
        // Retained first-person sound emitters keep their original source space.
        _sourceFirstPersonAudioFrame = GlobalTransform * new Transform3D(basis, head);
        _sourceAudioFramePublished = true;
        var offset = _thirdPersonMode ? basis.Z * _thirdPersonDistance : Vector3.Zero;
        if (_thirdPersonMode && IsInsideTree())
        {
            var query = NativeRays.Between(ToGlobal(head), ToGlobal(head + offset), CollisionMask);
            query.Exclude = SelfQueryBodies;
            var hit = GetWorld3D().DirectSpaceState.IntersectRay(NativeHold.Keep(query));
            if (hit.TryGetValue("position", out var value))
                offset = offset.Normalized() * Math.Max(0, ToLocal(value.AsVector3()).DistanceTo(head) - .1f);
        }
        _camera.Transform = new(basis, head + offset);
    }

    public override void _Process(double delta)
    {
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.PlayerPresentation);
        try { AdvancePlayerPresentation(delta); }
        finally { PublishPipBoyLightSafely(); }
    }

    private void AdvancePlayerPresentation(double delta)
    {
        if (HexPresentation) UpdateHexView();
        if (!GetTree().Paused) AdvancePendingProjectileImpacts((float)delta);
        if (_presentationRecords is null) return;
        if (FatigueOwnsPose)
        {
            PublishPlayerFatiguePose();
            return;
        }
        var active = !_modalInput && _sourceCamera is null && _furniturePhase == 0 && _movementEnabled;
        if (_firstPersonPixels is not null) _firstPersonPixels.Visible = _presentationError is null && active && !HexWorldView && !_thirdPersonMode && !VatsCameraActive && (_firstPerson?.Weapon is null || _weaponHandling!.Drawn || _weaponAction is not null);
        if (_thirdPerson is not null)
        {
            _thirdPerson.Visible = _presentationError is null && (_xr is not null || _sourceCamera is null &&
                (_furniturePhase == 0 || _furniturePhase == 1 && HexWorldView));
            _thirdPerson.SetViewPolicy(_xr is not null || _thirdPersonMode || HexWorldView || VatsCameraActive, true);
        }
        if (_xr is not null && _firstPerson is not null) _firstPerson.Visible = _presentationError is null;
        PreparePlayerActors();
        if (!active && _xr is null && !(_firstPerson is { Toddler: true } && !_modalInput && _sourceCamera is null && _furniturePhase == 0))
        {
            if (HexWorldView && _presentationError is null && !GetTree().Paused && _furniturePhase < 2)
                _thirdPerson?.Advance(delta, _furniturePhase == 1 ? GlobalBasis.Inverse() * _furnitureVelocity : Vector3.Zero,
                    _furniturePhase == 1 || IsOnFloor(), false);
            PublishThirdPersonCamera();
            PublishSoundPoseBoundary();
            return;
        }
        if (_presentationError is not null) return;
        var simulationDelta = GetTree().Paused ? 0 : delta * VatsPlayerShare;
        AdvanceWeaponHandling(simulationDelta);
        var movement = GlobalBasis.Inverse() * Velocity;
        _firstPerson?.Advance(simulationDelta, movement, IsOnFloor(), WeaponAiming);
        _thirdPerson?.Advance(simulationDelta, movement, IsOnFloor(), WeaponAiming);
        try { PublishXrHands(delta); }
        catch (Exception error)
        {
            _presentationError = error.Message;
            GD.PushError("OPENNV_TRACKED_BODY_UNBOUND " + error.Message);
            return;
        }
        if (_firstPersonCamera is not null && _firstPerson is not null)
        {
            _firstPersonCamera.Transform = _firstPerson.SourceCamera;
            _firstPersonView!.Size = (Vector2I)GetViewport().GetVisibleRect().Size;
        }
        PublishWeaponSight(simulationDelta);
        if (_presentationError is not null) return;
        PublishThirdPersonCamera();
        PublishPendingShot();
        PublishAutomaticReloadAfterDischarge();
        PublishSoundPoseBoundary();
    }

    private void PublishWeaponSight(double seconds)
    {
        if (_xr is not null) return;
        try
        {
            _weaponSight ??= new(_presentationRecords!, new FalloutCameraProjection(_camera.Fov, _camera.Near / UnitsToMeters).ReferenceHorizontalFovDegrees);
            var horizontal = _weaponSight.Advance(seconds, _firstPerson?.Weapon, WeaponAiming);
            _camera.Fov = FalloutCameraProjection.FromReferenceFov(horizontal, _camera.Near / UnitsToMeters).VerticalFovDegrees;
        }
        catch (Exception error)
        {
            _presentationError = error.Message;
            GD.PushError("OPENNV_WEAPON_SIGHT_UNBOUND " + error.Message);
        }
    }

    // Combat can resume in the first physics tick, before a rendered
    // frame. Bind the same source contacts and weapon instance at load
    // without advancing animations, handling, input or projectile timers.
    internal void PreparePlayerActors()
    {
        if (_presentationRecords is null) throw new InvalidOperationException("Player presentation is not configured.");
        var equipment = _presentationEquipment is not null && _presentationInventoryRevision == _presentationInventory!.Revision
            ? _presentationEquipment : _presentationInventory!.Equipped.ToArray();
        var appearanceRevision = _appearanceRevision?.Invoke() ?? 0;
        var equippedWeapon = equipment.Select(_presentationRecords.RuntimeFormKey)
            .FirstOrDefault(form => _presentationRecords.GetEffective(form).Signature == "WEAP");
        if (equippedWeapon.ObjectId != 0) _presentationInventory.EnsureWeaponInstance(equippedWeapon);
        _presentationInventoryRevision = _presentationInventory.Revision;
        var weaponMods = equippedWeapon.ObjectId == 0 ? (byte)0 : _presentationInventory.WeaponModMask(equippedWeapon);
        var weaponInstance = equippedWeapon.ObjectId == 0 ? null : _presentationInventory.SelectedWeapon(equippedWeapon).Extra.Instance;
        if (_presentationEquipment is null || !equipment.SequenceEqual(_presentationEquipment) || appearanceRevision != _presentationAppearanceRevision || weaponMods != _presentationWeaponMods || weaponInstance != _presentationWeaponInstance)
        {
            var changing = _presentationEquipment is not null;
            var weaponChanged = _firstPerson?.Weapon?.Form != (equippedWeapon.ObjectId == 0 ? FalloutDefaultUnarmedWeapon.Form(_presentationRecords) : equippedWeapon) ||
                weaponMods != _presentationWeaponMods || weaponInstance != _presentationWeaponInstance;
            if (weaponChanged)
            {
                // Preparation/action errors belong to the retired instance.
                // World impacts and damage errors keep their independent owners.
                _firePreparationError = _weaponActionError = _muzzleError = null;
                _weaponResourcePreparation = _firePreparationTiming = null;
                _firePreparationMilliseconds = 0;
            }
            _presentationEquipment = equipment;
            _presentationError = null;
            CancelWeaponAction();
            _pendingShotCount = 0;
            _shot = null;
            _presentationAppearanceRevision = appearanceRevision;
            _presentationWeaponMods = weaponMods;
            _presentationWeaponInstance = weaponInstance;
            try { RebuildPresentation(equipment); }
            catch (Exception error)
            {
                _presentationError = error.Message;
                if (_firstPerson is not null) _firstPerson.Visible = false;
                if (_thirdPerson is not null) _thirdPerson.Visible = false;
                if (_firstPersonPixels is not null) _firstPersonPixels.Visible = false;
                PresentationChanged?.Invoke();
                GD.PushError("OPENNV_PLAYER_PRESENTATION_UNBOUND " + error.Message);
            }
            if (changing && _presentationError is null && _weaponHandling!.Drawn) RequestWeaponAction("equip");
        }
        if (_playerPolicy is not null && _presentationError is null)
        {
            var policy = _playerPolicy();
            ApplySourceScale(policy.PlayerScale);
            _firstPerson?.SetToddler(policy.PlayerToddler);
        }
    }

    private void RebuildPresentation(uint[] equipped)
    {
        var records = _presentationRecords!;
        var content = RuntimeLiveContentSource.Current!;
        var appearance = _appearance!();
        var weapon = equipped.Select(records.RuntimeFormKey).Where(key => records.GetEffective(key).Signature == "WEAP")
            .Select(key => (FalloutFormKey?)key).SingleOrDefault() ?? FalloutDefaultUnarmedWeapon.Require(records);
        var ambient = _presentationAmbient!();
        RuntimeNativePlayerActor? first = null, third = null;
        try
        {
            first = new(records, content, appearance, weapon, true, UnitsToMeters, ambient, _presentationWeaponMods, _presentationFormLists);
            third = new(records, content, appearance, weapon, false, UnitsToMeters, ambient, _presentationWeaponMods,
                _presentationFormLists, toddler: _playerPolicy?.Invoke().PlayerToddler == true);
            if (first.Error is not null || third.Error is not null) throw new NotSupportedException(first.Error ?? third.Error);
            third.ConfigureBodyContacts(CollisionLayer);
            if (third.Toddler)
                GD.Print($"OPENNV_PLAYER_GROWTH age=toddler race={appearance.Race} rig={third.PlaySuit?.Garment.Skin.GetBindCount()} " +
                    $"contacts={third.BodyContacts.Count} sourceScale={_sourceScale}");
            first.Actor.SetMeta("opennv_reference_form_key", records.RuntimeFormKey(0x14).ToString());
            third.Actor.SetMeta("opennv_reference_form_key", records.RuntimeFormKey(0x14).ToString());
            third.SetMeta("opennv_reference_form_key", records.RuntimeFormKey(0x14).ToString());
            first.SetViewPolicy(true, false);
            third.SetViewPolicy(_xr is not null || _thirdPersonMode || HexWorldView || VatsCameraActive, true);
            if (_firstPersonView is null && _xr is null)
            {
                var settings = FalloutInstallationSettings.Read(content);
                var projection = FalloutCameraProjection.FromReferenceFov(settings.Number("Display", "fDefault1stPersonFOV"),
                    settings.Number("Display", "fNearDistance"));
                _firstPersonView = new SubViewport
                {
                    Name = "FirstPersonView",
                    OwnWorld3D = true,
                    TransparentBg = true,
                    RenderTargetUpdateMode = SubViewport.UpdateMode.Always,
                    Size = new(1280, 720)
                };
                AddChild(_firstPersonView);
                _firstPersonCamera = new Camera3D
                {
                    Name = "FirstPersonCamera",
                    Current = true,
                    Fov = projection.VerticalFovDegrees,
                    Near = projection.NearGameUnits * UnitsToMeters,
                    Far = 10,
                    KeepAspect = Camera3D.KeepAspectEnum.Height
                };
                _firstPersonCamera.CullMask = FalloutNpcAppearanceSelfView.CameraMask(_firstPersonCamera.CullMask, true);
                _firstPersonView.AddChild(_firstPersonCamera);
                _firstPersonLighting = new();
                _firstPersonLighting.Configure(_camera, _firstPersonCamera,
                    () => _firstPersonPixels?.Visible == true ? _firstPerson : null, UnitsToMeters, UnitsToMeters, solid: CollisionMask);
                _firstPersonView.AddChild(_firstPersonLighting);
                var layer = new CanvasLayer { Name = "FirstPersonLayer", Layer = 1 };
                AddChild(layer);
                _firstPersonPixels = new TextureRect
                {
                    Name = "FirstPersonPixels",
                    Texture = _firstPersonView.GetTexture(),
                    ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
                    StretchMode = TextureRect.StretchModeEnum.Scale,
                    MouseFilter = Control.MouseFilterEnum.Ignore
                };
                layer.AddChild(_firstPersonPixels);
                _firstPersonPixels.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
            }
            if (_firstPerson is not null) _firstPerson.Visible = false;
            if (_thirdPerson is not null)
            {
                _thirdPerson.Visible = false;
                foreach (var contact in _thirdPerson.BodyContacts) contact.CollisionLayer = 0;
            }
            _firstPerson?.RetireMuzzleSounds();
            _thirdPerson?.RetireMuzzleSounds();
            _firstPerson?.QueueFree();
            _thirdPerson?.QueueFree();
            _firstPerson = first;
            _thirdPerson = third;
            first = third = null;
            _firstPerson.SetDrawn(_weaponHandling!.Drawn);
            _thirdPerson?.SetDrawn(_weaponHandling.Drawn);
            if (_xr is null) _firstPersonView!.AddChild(_firstPerson);
            else
            {
                AddChild(_firstPerson);
                var trackedActor = _firstPerson;
                // BoneAttachment3D updates before this later subscription.
                // Input therefore samples the device that this pose renders.
                trackedActor.Skeleton.Node.SkeletonUpdated += () =>
                {
                    if (_firstPerson == trackedActor) _xr.PublishWristInput();
                };
            }
            if (_thirdPerson is not null) AddChild(_thirdPerson);
            _selfQueryBodies.Clear();
            _selfQueryBodies.Add(GetRid());
            foreach (var contact in _thirdPerson!.BodyContacts) _selfQueryBodies.Add(contact.GetRid());
            if (_xr is not null)
            {
                _firstPerson.EnableTrackedArms();
                if (!_xr.BoardActive)
                {
                    _thirdPerson.EnableTrackedArms(_firstPerson);
                    _thirdPerson.ShowTrackedBody(_firstPerson);
                    BindXrContacts();
                }
            }
            PrepareWeaponResources();
            PresentationChanged?.Invoke();
            Activity.SetWeaponDrawn(_weaponHandling.Drawn);
        }
        finally
        {
            first?.Free();
            third?.Free();
        }
    }

    private Godot.Collections.Array<Rid> SelfQueryBodies
    {
        get
        {
            if (_selfQueryBodies.Count == 0) _selfQueryBodies.Add(GetRid());
            return _selfQueryBodies;
        }
    }
}
