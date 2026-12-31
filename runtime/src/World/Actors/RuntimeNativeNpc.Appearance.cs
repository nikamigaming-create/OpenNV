using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.World.Cells;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private long _appearanceRevision = -1;
    private long _worldAppearanceRevision = -1;
    private FalloutReferenceWorld? _appearanceWorld;
    internal Action? AppearanceChanged { get; set; }
    internal string? AppearanceError { get; private set; }
    private (long Revision, FalloutFormKey? Weapon) _refusedAppearance;

    internal bool SynchronizeAppearance(FalloutReferenceWorld world, FalloutPluginStack stack, RuntimeLiveContentSource source,
        Func<FalloutNpcAppearance, FalloutNpcAppearancePart, FalloutNifFile, FalloutNifGeometry, Material?> materialOwner,
        int level = 1, FalloutGlobalState? globals = null)
    {
        var reference = Appearance.Reference ?? throw new InvalidOperationException("Actor appearance has no placed reference.");
        var weapon = world.Get(reference).Inventory?.Contents.EquippedObject(stack, 5);
        var sameWeapon = Appearance.BipedWeapon == weapon;
        // Somebody whose new look could not be put together goes on in the old one until something about it changes again.
        if (AppearanceError is not null && _refusedAppearance == (world.ActorAppearanceRevision(reference), weapon)) return false;
        if (sameWeapon && ReferenceEquals(_appearanceWorld, world) && _worldAppearanceRevision == world.AppearanceRevision) return false;
        if (!ReferenceEquals(_appearanceWorld, world)) _appearanceRevision = -1;
        var revision = world.ActorAppearanceRevision(reference);
        if (sameWeapon && _appearanceRevision == revision)
        {
            _worldAppearanceRevision = world.AppearanceRevision;
            return false;
        }
        var state = world.ActorAppearanceOverride(reference);
        // A newly assembled body can already contain this override. Later
        // revisions still invalidate it even when age-family matching selects
        // the same final race; exact same-race input never creates a revision.
        if (sameWeapon && _appearanceRevision < 0 && FalloutNpcAppearanceResolver.ArmorListsMatch(stack, Appearance, world.FormLists) &&
            (state is null && !Appearance.RuntimeFace && Appearance.Race == world.ActorRace(reference) ||
            state is not null && Appearance.RuntimeFace &&
                (state.Race is null || Appearance.Race == state.Race) &&
                (state.FaceGen is null || Appearance.FaceGen.SymmetricGeometry.AsSpan().SequenceEqual(state.FaceGen.SymmetricGeometry) &&
                    Appearance.FaceGen.AsymmetricGeometry.AsSpan().SequenceEqual(state.FaceGen.AsymmetricGeometry) &&
                    Appearance.FaceGen.SymmetricTexture.AsSpan().SequenceEqual(state.FaceGen.SymmetricTexture))))
        {
            _appearanceRevision = revision;
            _appearanceWorld = world;
            _worldAppearanceRevision = world.AppearanceRevision;
            return false;
        }
        var created = new List<RuntimeNativeNifScene>();
        try
        {
            var appearance = FalloutNpcAppearanceResolver.Resolve(stack, Appearance.Npc, reference,
                world.EquippedArmor(reference, level, globals), state, world.Get(reference).Templates, world.FormLists);
            appearance = FalloutWeaponBipedModels.Apply(stack, appearance, weapon, world.FormLists);
            if (!Appearance.SkeletonPath.Equals(appearance.SkeletonPath, StringComparison.OrdinalIgnoreCase))
                throw new NotSupportedException("Appearance refresh changed the source skeleton and needs animation/contact rebinding.");
            var prepared = FalloutNpcPreparedGeometry.Read(appearance, source);
            var channels = new RuntimeNativeNifMaterialChannels();
            foreach (var part in prepared.Parts)
            {
                var scene = BuildAppearancePart(part, prepared, Skeleton, source, materialOwner, channels);
                scene.Root.Visible = false;
                created.Add(scene);
            }
            channels = Skeleton.MaterialChannels.PrepareReplacement(Parts.Select(part => part.Root).ToHashSet(), channels);
            foreach (var (animation, time) in new[] { (_baseAnimation, _baseAnimationSeconds), (_animation, _animationSeconds) })
                if (animation is not null)
                    foreach (var link in animation.Sequence.ControlledBlocks.Where(link => link.PropertyType.Length != 0))
                        channels.Bind(animation.Source, link)?.Invoke(time);
            var targets = FaceTargets(created);
            // A helmet that hides the whole head takes the face with it, in the middle of a word or a blink too.
            if (_blink is not null && (!targets.ContainsKey("BlinkLeft") || !targets.ContainsKey("BlinkRight"))) _blink = null;
            var previous = Parts;
            Skeleton.MaterialChannels.ReplaceWith(channels);
            Appearance = appearance;
            Skeleton.Node.Scale = Vector3.One * appearance.Height;
            foreach (var combat in GetChildren().OfType<RuntimeNativeActorCombat>()) combat.RefreshAppearanceMovement();
            Parts = created.ToArray();
            _faceTargets.Clear();
            foreach (var (name, bindings) in targets) _faceTargets.Add(name, bindings);
            _faceWeights.Clear();
            _boundSources.Clear();
            foreach (var part in previous) part.Root.Free();
            foreach (var part in Parts) part.Root.Visible = true;
            created.Clear();
            AppearanceError = null;
            if (_blink is null) ConfigureFaceAnimation(stack);
            PublishFace();
            _appearanceRevision = revision;
            _appearanceWorld = world;
            _worldAppearanceRevision = world.AppearanceRevision;
            AppearanceChanged?.Invoke();
            return true;
        }
        catch (Exception error)
        {
            AppearanceError = error.Message;
            _refusedAppearance = (revision, weapon);
            SetMeta("opennv_appearance_divergence", AppearanceError);
            GD.PushError($"OPENNV_ACTOR_APPEARANCE_DIVERGENCE reference={reference} keeps the look it had: {error.Message}");
            return false;
        }
        finally
        {
            foreach (var part in created) part.Root.Free();
        }
    }
}
