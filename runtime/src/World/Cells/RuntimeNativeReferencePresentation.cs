using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Gameplay.State;
using OpenNV.Runtime.Presentation.Rendering;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.World.Cells;

// Resident presentation has a shorter lifetime than reference state. Disabled
// models are constructed on demand through the same cell factory as initial
// loading. Texture changes are per-instance and expire when this cell unloads.
internal partial class RuntimeNativeReferencePresentation : Node
{
    private readonly FalloutReferenceWorld _world;
    private IReadOnlyList<FalloutPlacedReference> _references;
    private Func<FalloutPlacedReference, Node3D?> _materialize;
    private readonly Dictionary<FalloutFormKey, Node3D> _nodes = [];
    private readonly Dictionary<FalloutFormKey, WarmNode> _warmNodes = [];
    private readonly Queue<FalloutFormKey> _leaving = [];
    private Func<FalloutPlacedReference, bool>? _retainWarm;
    private bool _retainPeople;
    private readonly Dictionary<FalloutFormKey, FalloutPlacedReference> _referencesByKey = [];
    private readonly HashSet<FalloutFormKey> _unresolvable = [];
    private readonly Dictionary<FalloutFormKey, bool> _enabled;
    private long _publishedAppearanceRevision = -1;
    // What may have come, gone or faded since it was last looked at; after a change of place that is everything.
    private readonly HashSet<FalloutFormKey> _changed = [];
    private bool _allChanged = true;
    private readonly List<OpenNV.Runtime.World.Actors.RuntimeNativeNpc> _awaitingAppearance = [];
    private readonly Dictionary<FalloutFormKey, GeometryInstance3D[]> _fadeGeometry = [];
    private readonly Dictionary<FalloutFormKey, float> _publishedOpacity = [];
    private readonly FalloutReferenceFadeSettings _fadeSettings;
    private readonly Dictionary<string, Texture2D> _textures = new(StringComparer.OrdinalIgnoreCase);
    internal event Action<FalloutFormKey, Node3D>? Materialized;
    private Action<OpenNV.Runtime.World.Actors.RuntimeNativeNpc>? _synchronizeActorAppearance;
    internal Action<OpenNV.Runtime.World.Actors.RuntimeNativeNpc>? SynchronizeActorAppearance
    {
        get => _synchronizeActorAppearance;
        set
        {
            _synchronizeActorAppearance = value;
            _publishedAppearanceRevision = -1;
        }
    }
    internal string? Error { get; private set; }
    internal IEnumerable<OpenNV.Runtime.World.Actors.RuntimeNativeNpc> Actors => _nodes.Values.OfType<OpenNV.Runtime.World.Actors.RuntimeNativeNpc>();
    internal IReadOnlyDictionary<FalloutFormKey, Node3D> Nodes => _nodes;
    internal int WarmNodeCount => _warmNodes.Count;
    internal bool HasPrepared(FalloutFormKey key) => _nodes.ContainsKey(key) || _unresolvable.Contains(key) ||
        _warmNodes.TryGetValue(key, out var warm) && (_referencesByKey.ContainsKey(key) || Retains(warm));

    /// <summary>A model whose thing is not here at the moment.</summary>
    /// <param name="Active">It has only just left and can still be seen, heard and touched.</param>
    private readonly record struct WarmNode(FalloutPlacedReference Source, Node3D Node, bool Active);

    private bool Retains(WarmNode warm) =>
        (_retainPeople || warm.Node is not CharacterBody3D) && _retainWarm?.Invoke(warm.Source) == true;

    internal async Task PrepareActorAudioTransferAsync(IReadOnlyList<Node> sourceProducers)
    {
        var sourceReferences = _nodes.Keys.Concat(_warmNodes.Keys).Distinct().Where(key =>
            (_nodes.GetValueOrDefault(key) ?? _warmNodes.GetValueOrDefault(key).Node) is
                OpenNV.Runtime.World.Actors.RuntimeNativeNpc or OpenNV.Runtime.World.Actors.RuntimeNativeCreature).ToHashSet();
        if (sourceReferences.Any(key => !_world.Get(key).AnimationSoundsCaptureReady))
        {
            var tree = GetTree();
            var previousPause = tree.Paused;
            try
            {
                using var sounds = _world.PrepareSourceAudioTransfer(sourceReferences);
                using var producers = new RuntimeNativeSaveProducerPause(sourceProducers);
                tree.Paused = true;
                sounds.Activate();
                var started = Time.GetTicksMsec();
                while (sounds.ObservePending().Count != 0)
                {
                    if (Time.GetTicksMsec() - started > RuntimeManualSavePreparation.MaximumWaitMilliseconds)
                        throw new TimeoutException("Actor handoff timed out awaiting its original finite native sound completion.");
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    if (!IsInsideTree() || IsQueuedForDeletion())
                        throw new InvalidOperationException("Actor handoff lost its resident presentation.");
                    producers.Validate();
                }
            }
            // A sound that will not end, or somebody going out just then, is cut short; nobody is kept at the door for it.
            catch (Exception error) when (error is FalloutFiniteSoundSaveDrainInvalidatedException or TimeoutException)
            {
                GD.PushWarning($"OPENNV_ACTOR_SOUND_CUT {error.Message}");
                return;
            }
            finally { tree.Paused = previousPause; }
        }
        foreach (var key in sourceReferences)
            if (!_world.Get(key).AnimationSoundsCaptureReady) _ = _world.Get(key).AnimationSoundEvents.Capture();
    }

    internal void RetireOverlappingActors(IReadOnlyList<FalloutPlacedReference> destination,
        out IReadOnlyList<(FalloutFormKey Reference, Transform3D Pose, Vector3 Velocity)> previous)
    {
        previous = [];
        var actors = destination.Select(reference => reference.FormKey).Distinct().Select(key =>
            (Key: key, Node: _nodes.GetValueOrDefault(key) ?? _warmNodes.GetValueOrDefault(key).Node))
            .Where(value => value.Node is OpenNV.Runtime.World.Actors.RuntimeNativeNpc or OpenNV.Runtime.World.Actors.RuntimeNativeCreature)
            .Select(value => (value.Key, Node: (CharacterBody3D)value.Node!, Resident: _nodes.ContainsKey(value.Key))).ToArray();
        // Warm actors also retain bindings, despite being outside this grid.
        foreach (var (key, node, _) in actors)
            if (!node.IsInsideTree() || node.IsQueuedForDeletion())
                throw new InvalidOperationException($"Overlapping actor {key} has no live presentation to retire.");
        previous = actors.Where(value => value.Resident)
            .Select(value => (value.Key, value.Node.GlobalTransform, value.Node.Velocity)).ToArray();
        foreach (var (key, node, _) in actors) Forget(key, node);
    }

    private void Forget(FalloutFormKey key, Node3D node)
    {
        _nodes.Remove(key);
        _warmNodes.Remove(key);
        UnbindObjectAnimation(key);
        _fadeGeometry.Remove(key);
        _publishedOpacity.Remove(key);
        // Free synchronously: QueueFree leaves source callbacks alive
        // until the next frame, after the replacement factory has run.
        RuntimeCoordinator.ReleaseNativeActorBindings(node);
        NativeOwnedAnimationSoundPlayer.UnloadSourceLoops(node);
        node.Free();
    }

    /// <summary>Makes something as large as a script says, whatever size its record gave it.</summary>
    internal static void Resize(Node3D node, double scale) => node.Scale = Vector3.One * (float)Math.Clamp(scale, .01, 10);

    /// <summary>Builds something anew from the state it is in now, where it stands.</summary>
    internal void Redraw(FalloutFormKey key)
    {
        if (!_nodes.TryGetValue(key, out var node)) return;
        var pose = node.GlobalTransform;
        Forget(key, node);
        if (Resolve(key) is { } fresh) fresh.GlobalTransform = pose;
    }

    internal void RestoreRetiredActors(IReadOnlyList<(FalloutFormKey Reference, Transform3D Pose, Vector3 Velocity)> previous)
    {
        foreach (var (key, pose, velocity) in previous)
        {
            if (Resolve(key) is not CharacterBody3D actor)
                throw new InvalidOperationException($"Previous resident actor {key} could not restore its retained source state.");
            actor.GlobalTransform = pose;
            actor.Velocity = velocity;
        }
    }

    internal void RetireTransferredActor(FalloutFormKey key, OpenNV.Runtime.World.Actors.INativeActorPortal native)
    {
        var actor = native.PortalBody;
        if (!_nodes.TryGetValue(key, out var current) || current != actor || !native.PortalTransferred)
            throw new InvalidOperationException("NPC portal retirement does not own the committed actor.");
        // Retain the completed transition before any replacement binds the same
        // reference. The next residency pass materializes its actual new pose.
        native.PortalCombat.RetireSourceBindings();
        native.RetirePortalBindings();
        foreach (var sound in NodeTraversal.SelfAndDescendants<NativeOwnedAnimationSoundPlayer>(actor)) sound.RetirePlayback();
        GamebryoReferenceEnableRuntime.Apply(actor, false);
        UnbindObjectAnimation(key);
        _nodes.Remove(key);
        _fadeGeometry.Remove(key);
        _publishedOpacity.Remove(key);
        actor.GetParent().RemoveChild(actor);
        actor.QueueFree();
    }

    /// <summary>Makes these the things that are here. The models of those that left are put away, and may be kept for a quick return.</summary>
    /// <param name="retainWarm">Whether a model is worth keeping although its thing has left.</param>
    /// <param name="gradually">Leaves what can wait to <see cref="PutAway"/> and <see cref="Return"/>, because all at once would hold up a frame.</param>
    internal void SetResidency(IReadOnlyList<FalloutPlacedReference> references, Func<FalloutPlacedReference, Node3D?> materialize,
        Func<FalloutPlacedReference, bool>? retainWarm = null, IDictionary<string, double>? timing = null, bool gradually = false)
    {
        var started = System.Diagnostics.Stopwatch.GetTimestamp();
        void Mark(string name)
        {
            var now = System.Diagnostics.Stopwatch.GetTimestamp();
            timing?.Add("reference-residency-" + name, System.Diagnostics.Stopwatch.GetElapsedTime(started, now).TotalMilliseconds);
            started = now;
        }
        var retained = references.Select(reference => reference.FormKey).ToHashSet();
        if (retained.Count != references.Count)
            throw new InvalidDataException("Resident presentation contains duplicate source references.");
        Mark("index");
        // A replacement needs its old bindings gone. Inactive scenery outside
        // both grids can still be destroyed in the ordinary per-frame budget.
        if (gradually)
        {
            while (_leaving.TryDequeue(out var key))
            {
                if (_referencesByKey.ContainsKey(key) || !_warmNodes.TryGetValue(key, out var warm)) continue;
                PutAway(key, retire: retained.Contains(key) || warm.Node is CharacterBody3D);
            }
        }
        else PutAway();
        Mark("departures");
        foreach (var key in _enabled.Keys.Where(key => !retained.Contains(key)).ToArray()) Leave(key);
        foreach (var reference in references)
            if (!_enabled.ContainsKey(reference.FormKey))
                _enabled.Add(reference.FormKey, _world.IsEnabled(reference.FormKey));
        _references = references;
        _materialize = materialize;
        _retainWarm = retainWarm;
        _retainPeople = true;
        _referencesByKey.Clear();
        foreach (var reference in references) _referencesByKey[reference.FormKey] = reference;
        _unresolvable.Clear();
        _allChanged = true;
        // Leave already queued the actors. Silence and disable the scenery
        // before spending time freeing inactive nodes from older grids.
        foreach (var (key, warm) in _warmNodes)
            if (warm.Active && warm.Node is not CharacterBody3D && !retained.Contains(key)) _leaving.Enqueue(key);
        foreach (var (key, warm) in _warmNodes)
            if (!warm.Active && !retained.Contains(key) && !Retains(warm)) _leaving.Enqueue(key);
        Mark("exchange");
        if (gradually) return;
        PutAway();
        foreach (var key in Returning.ToArray()) Return(key);
        Mark("settle");
    }

    /// <summary>Keeps up with the few that came, left or were put elsewhere. All others stay as they are, and so does what is kept for a return.</summary>
    internal void FollowResidency(FalloutResidencyChange change, Func<FalloutPlacedReference, Node3D?> materialize)
    {
        _references = change.Scene.References;
        _materialize = materialize;
        // People live on where nobody sees them, and a body that is kept for them would hold them back.
        _retainPeople = false;
        foreach (var (key, warm) in _warmNodes) if (warm.Node is CharacterBody3D) _leaving.Enqueue(key);
        foreach (var key in change.Left)
        {
            Leave(key);
            _referencesByKey.Remove(key);
            Forget(key);
        }
        foreach (var (key, reference) in change.Placed)
        {
            _referencesByKey[key] = reference;
            _enabled.TryAdd(key, _world.IsEnabled(key));
            Return(key);
        }
        // What could not be put up where it was may be possible now.
        _unresolvable.Clear();
    }

    /// <summary>Somebody or something is no longer here. The model stands idle until there is time to put it away.</summary>
    private void Leave(FalloutFormKey key)
    {
        if (_nodes.Remove(key, out var node))
        {
            UnbindObjectAnimation(key);
            _warmNodes.Add(key, new(_referencesByKey[key], node, Active: true));
            // Somebody who is no longer here must not go on living for even one frame. Out of sight and at rest they are also out of
            // everybody's way; the rest of what they had is taken apart when there is time, and theirs before that of things.
            if (node is CharacterBody3D)
            {
                node.Visible = false;
                node.ProcessMode = ProcessModeEnum.Disabled;
                _leaving.Enqueue(key);
            }
        }
        _enabled.Remove(key);
        _fadeGeometry.Remove(key);
        _publishedOpacity.Remove(key);
    }

    /// <summary>What is here again and whose model has been kept.</summary>
    internal IEnumerable<FalloutFormKey> Returning => _warmNodes.Keys.Where(_referencesByKey.ContainsKey);

    /// <summary>Puts a kept model back in its place, if there is one and its thing is here.</summary>
    internal void Return(FalloutFormKey key)
    {
        if (!_referencesByKey.ContainsKey(key) || !_warmNodes.Remove(key, out var warm)) return;
        Register(key, warm.Node);
        Materialized?.Invoke(key, warm.Node);
    }

    /// <summary>Puts away what has left: all of it, or as much as there is time for but at least one.</summary>
    internal void PutAway(TimeSpan? budget = null)
    {
        var started = System.Diagnostics.Stopwatch.GetTimestamp();
        while (_leaving.TryDequeue(out var key))
        {
            if (!_referencesByKey.ContainsKey(key)) PutAway(key);
            if (budget is { } limit && System.Diagnostics.Stopwatch.GetElapsedTime(started) >= limit) return;
        }
    }

    private void PutAway(FalloutFormKey key, bool retire = true)
    {
        if (!_warmNodes.TryGetValue(key, out var warm)) return;
        if (warm.Active)
        {
            PutOut(warm.Node);
            _warmNodes[key] = warm = warm with { Active = false };
        }
        if (retire && !Retains(warm)) Forget(key);
    }

    /// <summary>Lets go of a kept model at once, as when its thing now stands elsewhere.</summary>
    internal void Forget(FalloutFormKey key)
    {
        if (!_warmNodes.Remove(key, out var warm)) return;
        if (warm.Active) PutOut(warm.Node);
        RuntimeCoordinator.ReleaseNativeActorBindings(warm.Node);
        // Freed here, where its time is counted, and not with all the others at the end of the frame.
        warm.Node.Free();
    }

    // A warm model is only a construction cache. It has left the
    // authoritative resident set, so attached loops unload exactly
    // as they do when its model is freed. Finite voices stay hosted.
    private static void PutOut(Node3D node)
    {
        NativeOwnedAnimationSoundPlayer.UnloadSourceLoops(node);
        GamebryoReferenceEnableRuntime.Apply(node, false);
    }

    internal RuntimeNativeReferencePresentation(FalloutReferenceWorld world, IReadOnlyList<FalloutPlacedReference> references,
        Func<FalloutPlacedReference, Node3D?> materialize)
    {
        Name = "NativeReferencePresentation";
        _world = world;
        _references = references;
        _materialize = materialize;
        foreach (var reference in references) _referencesByKey[reference.FormKey] = reference;
        _enabled = references.ToDictionary(reference => reference.FormKey, reference => world.IsEnabled(reference.FormKey));
        _fadeSettings = FalloutReferenceFadeSettings.Read(FalloutInstallationSettings.Read(
            RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Reference fades need owned installation settings.")));
    }

    internal void Register(FalloutFormKey key, Node3D node)
    {
        _unresolvable.Remove(key);
        if (node is OpenNV.Runtime.World.Actors.RuntimeNativeNpc arrived) _awaitingAppearance.Add(arrived);
        if (_nodes.ContainsKey(key)) throw new InvalidOperationException($"Reference {key} is already registered.");
        RefreshGeometry(key, node);
        if (_world.ScriptFact(FalloutScriptFactKind.Scale, key) is { } sized) Resize(node, sized.Number);
        _nodes.Add(key, node);
        if (node is OpenNV.Runtime.World.Actors.RuntimeNativeNpc actor)
            actor.AppearanceChanged = () => RefreshGeometry(key, node);
        if (node.GetChildren().OfType<RuntimeNativeDestructible>().SingleOrDefault() is { } destruction)
            destruction.ModelChanged = () => RefreshGeometry(key, node);
        GamebryoReferenceEnableRuntime.Apply(node, _world.IsEnabled(key));
        ApplyImposterVisibility(key, node);
        PublishOpacity(key);
        ShowSecuritronFace(key, node);
    }

    private void RefreshGeometry(FalloutFormKey key, Node3D node)
    {
        UnbindObjectAnimation(key);
        BindObjectAnimation(key, node);
        _fadeGeometry[key] = RuntimeNativeReferenceOpacity.Collect(node);
        _publishedOpacity.Remove(key);
        PublishOpacity(key);
    }

    /// <summary>What stands in the world for something placed, or nothing for what has no model or is in a place that is not loaded.</summary>
    internal Node3D? Resolve(FalloutFormKey key)
    {
        if (_nodes.TryGetValue(key, out var node)) return node;
        if (_unresolvable.Contains(key) || !_referencesByKey.TryGetValue(key, out var source)) return null;
        Return(key);
        if (_nodes.TryGetValue(key, out node)) return node;
        node = _materialize(source);
        if (node is null)
        {
            _unresolvable.Add(key);
            return null;
        }
        Register(key, node);
        Materialized?.Invoke(key, node);
        return node;
    }

    internal void Apply(FalloutReferenceScriptEffect effect)
    {
        var key = effect.Target ?? throw new InvalidDataException("Reference presentation effect has no target.");
        if (effect.Kind == FalloutReferenceEffectKind.Texture)
        {
            // Seen by nobody; what it looks like is read again when it is put up.
            if (Resolve(key) is not { } node) return;
            SwapTexture(node, effect.NodeName ?? throw new InvalidDataException("Texture node is absent."),
                effect.TexturePath ?? throw new InvalidDataException("Texture path is absent."));
            return;
        }
        if (effect.Kind == FalloutReferenceEffectKind.DoorOpenState)
        {
            if (Resolve(key)?.GetChildren().OfType<RuntimeNativeDoorMotion>().SingleOrDefault() is { } motion) motion.SetOpen(effect.Enable);
            else if (!_world.SwingUnseen(key, effect.Enable)) _world.Get(key).DoorOpen = effect.Enable; // It moves in other ways, but not to open.
            return;
        }
        if (effect.Kind != FalloutReferenceEffectKind.ReferenceEnable) throw new NotSupportedException("Reference presentation effect is unbound.");
        // This is a command notification. The world update applies queued
        // enable state before the native projection changes visibility.
    }

    internal void Advance(double seconds)
    {
        using var frameWork = OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Measure(OpenNV.Runtime.Diagnostics.RuntimeFrameWork.Owner.ReferencePresentation);
        if (Error is not null) throw new InvalidOperationException(Error);
        try
        {
            _world.AdvanceEnableChanges(seconds, _fadeSettings, key =>
            {
                if (!_enabled.ContainsKey(key)) return false; // No loaded 3D in this cell.
                if (!_nodes.ContainsKey(key) && _world.IsEnabled(key)) _ = Resolve(key);
                return _fadeGeometry.TryGetValue(key, out var geometry) && geometry.Length != 0;
            });
            Synchronize();
        }
        catch (Exception error)
        {
            Error = error.Message;
            throw;
        }
    }

    private void Synchronize()
    {
        foreach (var motion in _doorMotions.Values) motion.Synchronize();
        var appearanceRevision = _world.AppearanceRevision;
        if (_publishedAppearanceRevision != appearanceRevision)
        {
            foreach (var actor in Actors) SynchronizeActorAppearance?.Invoke(actor);
            _publishedAppearanceRevision = appearanceRevision;
            _awaitingAppearance.Clear();
        }
        else if (_awaitingAppearance.Count != 0)
        {
            // Only the arrivals need it: nobody else's clothes have changed.
            var arrivals = _awaitingAppearance.ToArray();
            _awaitingAppearance.Clear();
            foreach (var arrival in arrivals)
                if (IsInstanceValid(arrival) && !arrival.IsQueuedForDeletion()) SynchronizeActorAppearance?.Invoke(arrival);
        }
        if (!_allChanged && _changed.Count == 0) return;
        var changed = _allChanged ? _references.Select(reference => reference.FormKey) : _changed.SelectMany(_world.WithDependants).Distinct().Where(_referencesByKey.ContainsKey);
        // Putting something up can change others; those are looked at in the next frame.
        var now = changed.ToArray();
        _allChanged = false;
        _changed.Clear();
        foreach (var key in now) Synchronize(key);
    }

    private void Synchronize(FalloutFormKey key)
    {
        var enabled = _world.IsEnabled(key);
        if (_enabled[key] != enabled)
        {
            if ((_nodes.GetValueOrDefault(key) ?? (enabled ? Resolve(key) : null)) is { } node)
            {
                GamebryoReferenceEnableRuntime.Apply(node, enabled);
                ApplyImposterVisibility(key, node);
            }
            _enabled[key] = enabled;
        }
        PublishOpacity(key);
    }

    private void Changed(FalloutFormKey key) => _changed.Add(key);

    private void PublishOpacity(FalloutFormKey key)
    {
        if (!_fadeGeometry.TryGetValue(key, out var geometry)) return;
        var opacity = _world.Get(key).Opacity;
        if (_publishedOpacity.TryGetValue(key, out var previous) && previous == opacity) return;
        RuntimeNativeReferenceOpacity.Publish(geometry, opacity);
        _publishedOpacity[key] = opacity;
    }

    private Texture2D ReplacementTexture(string path)
    {
        var logical = "textures/" + path.Replace('\\', '/') + ".dds";
        if (_textures.TryGetValue(logical, out var ready)) return ready;
        var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned resources are absent.");
        if (!content.TryRead(logical, null, out var payload, out var source)) throw new FileNotFoundException($"Texture replacement {logical} is absent.");
        var texture = NativeDdsTexture.Load(payload, source);
        texture.SetMeta("opennv_source_texture", source);
        texture.SetMeta("opennv_logical_texture", logical);
        _textures.Add(logical, texture);
        return texture;
    }

    private static void ShowPicture(ShaderMaterial material, Texture2D picture)
    {
        var (name, used) = material.ResourceName switch
        {
            NativeNifLightingMaterial.ResourceIdentity => ("base_map", "use_base_map"),
            NativeNifEffectMaterial.ResourceIdentity => ("source_texture", "source_has_texture"),
            _ => throw new NotSupportedException($"Texture material {material.ResourceName} has no diffuse owner.")
        };
        material.SetShaderParameter(name, picture);
        material.SetShaderParameter(used, true);
    }

    private void SwapTexture(Node3D reference, string name, string path)
    {
        if (string.IsNullOrWhiteSpace(name) || string.IsNullOrWhiteSpace(path))
            throw new InvalidDataException("Texture replacement has an empty source node/path.");
        var meshes = reference.FindChildren("*", "", true, false).OfType<MeshInstance3D>()
            .Where(mesh => mesh.GetMeta("opennv_nif_source_name", "").AsString() == name).ToArray();
        if (meshes.Length == 0) throw new NotSupportedException($"Texture node {name} has no native geometry binding.");
        if (reference.FindChildren("*", "", true, false).OfType<RuntimeNifControllerPlayer>().Any())
            throw new NotSupportedException("Texture replacement on controller-owned materials requires shared mutation binding.");
        var texture = ReplacementTexture(path);
        var changes = new List<(MeshInstance3D Mesh, int Surface, Material Material)>();
        foreach (var mesh in meshes)
        {
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                var original = mesh.GetActiveMaterial(surface) ?? throw new InvalidDataException("Texture node has no source material.");
                var material = (Material)original.Duplicate();
                if (material is StandardMaterial3D standard) standard.AlbedoTexture = texture;
                else ShowPicture(material as ShaderMaterial ?? throw new NotSupportedException($"Texture material {material.ResourceName} has no diffuse owner."), texture);
                changes.Add((mesh, surface, material));
            }
        }
        foreach (var change in changes) change.Mesh.SetSurfaceOverrideMaterial(change.Surface, change.Material);
    }
}
