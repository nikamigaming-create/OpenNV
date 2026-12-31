using System.Collections.Concurrent;
using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Presentation.Rendering;

namespace OpenNV.Runtime.Diagnostics.Parity;

// A diagnostic observation owner, never a gameplay or render-state authority.
// It walks the actual scene and bound resources at an explicit draw boundary.
// Scene submission is distinguished from GPU execution and pixel attribution.
internal sealed partial class RuntimeRenderTrace : IDisposable
{
    private readonly Node _owner;
    private readonly string _directory;
    private readonly Func<FalloutPluginStack?> _stack;
    private readonly Func<object> _gameplay;
    private readonly ConcurrentDictionary<string, (FalloutPluginRecord Record, ReadOnlyMemory<byte> Bytes)> _records = new();
    private readonly ConcurrentQueue<object> _events = new();
    private readonly Dictionary<ulong, object> _renderResources = [];
    private readonly Dictionary<string, object> _sources = new(StringComparer.OrdinalIgnoreCase);
    private readonly List<string> _missing = [];
    private readonly List<(string Path, RetailHdrCompositorEffect Effect)> _imageSpaceTraces = [];
    private RenderTraceBlobStore? _blobs;
    private string? _captureDirectory;
    private object? _before;
    private ulong _request;
    private long _eventOrdinal;
    private int _queuedEvents;
    private int _lostEvents;
    private string? _error;
    private string? _lastReport;
    private RuntimeAudioTrace? _audio;
    private readonly List<TemporaryCaptureDirectory> _captures = [];
    private TemporaryCaptureDirectory? _activeCapture;
    private string[] _lastMissing = ["native-GPU-draw-execution", "per-pixel-contributor-IDs", "retail-frame-join", "complete-audio-events"];
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    internal RuntimeRenderTrace(Node owner, string directory, Func<FalloutPluginStack?> stack, Func<object> gameplay)
    {
        _owner = owner;
        _directory = directory;
        _stack = stack;
        _gameplay = gameplay;
    }

    internal bool Enabled { get; private set; }
    internal bool Pending => _request != 0;
    internal object Status => new
    {
        enabled = Enabled,
        pending = Pending,
        events = _eventOrdinal,
        lostEvents = _lostEvents,
        report = _lastReport,
        error = _error,
        coverage = "source-byte-ranges,scene-submission,particles,bound-resources,audio-voices-and-bus-samples,image-space-pass-submission-and-readback,pre-post-draw,pixels",
        missing = Enabled ? _lastMissing : ["trace-disabled; last trace issues retained by count", "native-GPU-draw-execution",
            "per-pixel-contributor-IDs", "retail-frame-join", "complete-audio-events"],
        lastTraceMissingCount = _lastMissing.Length,
    };

    internal void SetEnabled(bool enabled)
    {
        if (Enabled == enabled) return;
        Enabled = enabled;
        if (RuntimeLiveContentSource.Current is { } source)
            source.ResourceReadObserver = enabled ? ObserveResource : null;
        FalloutPluginRecord.ReadObserver = enabled ? ObserveRecord : null;
        RuntimeNifControllerPlayer.TextKeyObserver = enabled ? ObserveTextKey : null;
        NativeOwnedAnimationSoundPlayer.SoundObserver = enabled ? ObserveSound : null;
        if (!enabled)
        {
            _audio?.Dispose();
            _audio = null;
            CancelImageSpaceTraces();
            _request = 0;
            _before = null;
            _blobs = null;
            _records.Clear();
            _events.Clear();
            _queuedEvents = 0;
            _renderResources.Clear();
            _sources.Clear();
            _missing.Clear();
            foreach (var capture in _captures) capture.Dispose();
            _captures.Clear();
            _lastReport = null;
        }
    }

    internal void Request(ulong request)
    {
        if (!Enabled) throw new InvalidOperationException("Enable render telemetry before requesting a trace.");
        if (Pending) throw new InvalidOperationException("A render trace is already pending.");
        _request = request;
    }

    private void Event(string kind, string identity, object? value = null)
    {
        var ordinal = Interlocked.Increment(ref _eventOrdinal);
        if (Interlocked.Increment(ref _queuedEvents) > 100000)
        {
            Interlocked.Decrement(ref _queuedEvents);
            Interlocked.Increment(ref _lostEvents);
            return;
        }
        _events.Enqueue(new { ordinal, nanoseconds = Nanoseconds(), kind, identity, value });
    }

    private void ObserveTextKey(object value) => Event("nif-text-key", "source-controller", value);
    private void ObserveSound(object value) => Event("animation-sound", "source-sound-owner", value);

    private void ObserveResource(string path, string identity, ReadOnlyMemory<byte> bytes) => Event("resource-read", identity);
    private void ObserveRecord(FalloutPluginRecord record, ReadOnlyMemory<byte> bytes)
    {
        _records[record.Plugin.Path + ":" + record.HeaderOffset] = (record, bytes);
        Event("record-read", record.FormKey.ToString());
    }

    internal void BeforeDraw()
    {
        if (!Enabled || !Pending) return;
        try
        {
            _audio ??= new RuntimeAudioTrace();
            if (!_audio.HasInterval) return;
            _error = null;
            _missing.Clear();
            _sources.Clear();
            _renderResources.Clear();
            _captureDirectory = Path.Combine(_directory, $"trace-{_request:D10}");
            if (Directory.Exists(_captureDirectory)) throw new IOException("Trace capture already exists.");
            _activeCapture = new TemporaryCaptureDirectory(_captureDirectory);
            _captures.Add(_activeCapture);
            _blobs = new RenderTraceBlobStore(Path.Combine(_captureDirectory, "blobs"));
            var begin = Nanoseconds();
            var content = RuntimeLiveContentSource.Current ?? throw new InvalidOperationException("Owned content is absent.");
            var nodes = Walk(_owner.GetTree().Root).Select(NodeState).ToArray();
            // Backfill is an inventory of payloads actually held by the live
            // source owner. It is not fabricated history of earlier reads.
            foreach (var (identity, bytes) in content.CachedResources())
            {
                var extent = content.ResourceExtent(identity);
                _sources[identity] = new
                {
                    identity,
                    decoded = _blobs.Put(bytes.Span),
                    storage = DiskRange(extent.File, extent.Offset, extent.StoredBytes),
                    extent.Compressed,
                    evidence = "live-cache-backfill",
                    blocks = NifBlocks(identity, bytes)
                };
            }
            var records = _records.Values.Select(row => RecordState(row.Record, row.Bytes)).ToArray();
            var events = new List<object>();
            while (_events.TryDequeue(out var entry))
            {
                events.Add(entry);
                Interlocked.Decrement(ref _queuedEvents);
            }
            _before = new
            {
                beginNanoseconds = begin,
                endNanoseconds = Nanoseconds(),
                drawCount = Engine.GetFramesDrawn(),
                gameplay = _gameplay(),
                audioBuses = AudioBusState(),
                nodes,
                resources = _renderResources,
                sources = _sources.Values.ToArray(),
                records,
                events
            };
            CancelImageSpaceTraces();
            foreach (var imageSpace in Walk(_owner.GetTree().Root).OfType<RuntimeNativeImageSpace>())
            {
                _imageSpaceTraces.Add((imageSpace.GetPath().ToString(), imageSpace.Effect));
                imageSpace.Effect.BeginRenderTrace(_request);
            }
        }
        catch (Exception exception) { Fail(exception); }
    }

    internal void AfterDraw(Image image)
    {
        if (_before is null || _captureDirectory is null || _blobs is null) return;
        try
        {
            var audio = _audio?.Finish(_blobs, _missing);
            _audio?.Dispose();
            _audio = null;
            var imageSpaces = CaptureImageSpaceTraces();
            var pixels = _blobs.Put(image.GetData());
            var preview = Path.Combine(_captureDirectory, "frame.png");
            File.WriteAllBytes(preview, image.SavePngToBuffer());
            var end = Nanoseconds();
            var viewports = Walk(_owner.GetTree().Root).OfType<Viewport>().Select(viewport =>
            {
                using var buffer = viewport.GetTexture().GetImage();
                var path = Path.Combine(_captureDirectory, "viewport-" + viewport.GetInstanceId() + ".png");
                File.WriteAllBytes(path, buffer.SavePngToBuffer());
                return new
                {
                    path = viewport.GetPath().ToString(),
                    preview = path,
                    width = buffer.GetWidth(),
                    height = buffer.GetHeight(),
                    pixels = _blobs.Put(buffer.GetData()),
                    format = buffer.GetFormat().ToString()
                };
            }).ToArray();
            var missing = _missing.Concat(new[] { "native-GPU-draw-execution", "per-pixel-contributor-IDs",
                "retail-frame-join", "complete-audio-events" }).Distinct().Order().ToArray();
            _lastMissing = missing;
            var report = new
            {
                schema = "opennv-render-trace/v1",
                engine = "opennv",
                process = System.Environment.ProcessId,
                request = _request,
                before = _before,
                after = new { nanoseconds = end, drawCount = Engine.GetFramesDrawn(), gameplay = _gameplay() },
                frame = new { pixels, preview, width = image.GetWidth(), height = image.GetHeight(), format = image.GetFormat().ToString() },
                viewports,
                imageSpaces,
                audio,
                missing,
                lostEvents = _lostEvents,
                parity = "unverified",
                completeness = "incomplete",
                observation = "scene-state-at-pre-draw-and-viewport-readback-at-post-draw"
            };
            _lastReport = Path.Combine(_captureDirectory, "trace.json");
            File.WriteAllText(_lastReport, JsonSerializer.Serialize(report, Json));
            File.WriteAllText(Path.Combine(_directory, "trace-latest.json"), JsonSerializer.Serialize(new { report = _lastReport, preview, missing, pixels }, Json));
            _activeCapture = null;
            _request = 0;
            _before = null;
        }
        catch (Exception exception) { Fail(exception); }
    }

    private void Fail(Exception exception)
    {
        _audio?.Dispose();
        _audio = null;
        if (_activeCapture is { } capture)
        {
            capture.Dispose();
            _captures.Remove(capture);
            _activeCapture = null;
        }
        CancelImageSpaceTraces();
        _error = exception.Message;
        _before = null;
        _request = 0;
        // Failure remains diagnostic state; tracing must not advance, reset or
        // terminate the game when an observation owner fails.
        GD.PushError("OPENNV_RENDER_TRACE_FAILED " + exception);
    }

    private object[] CaptureImageSpaceTraces()
    {
        var result = new List<object>();
        foreach (var (path, effect) in _imageSpaceTraces)
        {
            try
            {
                var trace = effect.CaptureRenderTrace(_request);
                foreach (var surface in trace.Surfaces.Where(surface => surface.Error is not null))
                    _missing.Add(path + ":image-space-surface-" + surface.Resource + ":" + surface.Error);
                result.Add(new
                {
                    path,
                    trace.Request,
                    trace.BeginNanoseconds,
                    trace.EndNanoseconds,
                    trace.SourcePrograms,
                    computeProgram = _blobs!.Put(trace.ComputeSource),
                    passes = trace.Passes.Select(pass => new
                    {
                        pass.Ordinal,
                        pass.View,
                        pass.DrawCount,
                        pass.Nanoseconds,
                        pass.SourceZero,
                        pass.SourceOne,
                        pass.Destination,
                        pass.Submitted,
                        pushConstants = _blobs.Put(pass.PushConstants),
                    }).ToArray(),
                    surfaces = trace.Surfaces.Select(surface => new
                    {
                        surface.Resource,
                        surface.LastWriter,
                        surface.Width,
                        surface.Height,
                        surface.Mipmaps,
                        surface.UsageBits,
                        surface.Format,
                        surface.Error,
                        pixels = _blobs.Put(surface.Pixels),
                    }).ToArray(),
                    observation = "retained-pass-destinations-after-last-writer;viewport-and-retail-frame-join-unverified",
                });
            }
            catch (Exception exception)
            {
                _missing.Add(path + ":image-space-pass-readback");
                result.Add(new { path, error = exception.Message });
            }
        }
        CancelImageSpaceTraces();
        return result.ToArray();
    }

    private void CancelImageSpaceTraces()
    {
        foreach (var (_, effect) in _imageSpaceTraces)
            if (GodotObject.IsInstanceValid(effect)) effect.CancelRenderTrace();
        _imageSpaceTraces.Clear();
    }

    private object NodeState(Node node)
    {
        var path = node.GetPath().ToString();
        var properties = new Dictionary<string, object?>();
        NativeNodeState(node, properties);
        if (node is Node3D spatial)
        {
            properties["localTransform"] = Value(spatial.Transform);
            properties["worldTransform"] = Value(spatial.GlobalTransform);
            properties["visible"] = spatial.IsVisibleInTree();
        }
        if (node is Camera3D camera)
        {
            properties["projection"] = Value(camera.GetCameraProjection());
            properties["cameraTransform"] = Value(camera.GetCameraTransform());
            properties["current"] = camera.Current;
            properties["cullMask"] = camera.CullMask;
        }
        if (node is MeshInstance3D mesh && mesh.Mesh is { } geometry)
        {
            var model = SourceModel(mesh);
            if (model is null) _missing.Add(path + ":source-model");
            properties["sourceModel"] = model;
            properties["geometry"] = ResourceState(geometry);
            properties["bounds"] = Value(mesh.GetAabb());
            properties["projectedBounds"] = ProjectedBounds(mesh);
            properties["layers"] = mesh.Layers;
            properties["skeletonPath"] = mesh.Skeleton.ToString();
            properties["skin"] = mesh.Skin is { } skin ? ResourceState(skin) : null;
            properties["materials"] = Enumerable.Range(0, geometry.GetSurfaceCount()).Select(index => new
            {
                surface = index,
                bound = mesh.GetActiveMaterial(index) is { } material ? ResourceState(material) : null,
            }).ToArray();
            properties["instanceParameters"] = InstanceShaderParameters(mesh)
                .ToDictionary(pair => pair.Key, pair => Value(pair.Value), StringComparer.Ordinal);
            properties["blendShapes"] = Enumerable.Range(0, mesh.GetBlendShapeCount()).Select(index => new
            {
                name = geometry is ArrayMesh shaped ? shaped.GetBlendShapeName(index).ToString() : index.ToString(CultureInfo.InvariantCulture),
                value = Value(mesh.GetBlendShapeValue(index)),
            }).ToArray();
            properties["submissionEvidence"] = "scene-instance;GPU-execution-unobserved";
        }
        if (node is Skeleton3D skeleton)
            properties["bones"] = Enumerable.Range(0, skeleton.GetBoneCount()).Select(index => new
            {
                index,
                name = skeleton.GetBoneName(index),
                parent = skeleton.GetBoneParent(index),
                rest = Value(skeleton.GetBoneRest(index)),
                pose = Value(skeleton.GetBonePose(index)),
                globalPose = Value(skeleton.GetBoneGlobalPose(index)),
            }).ToArray();
        if (node is Light3D or WorldEnvironment or Viewport or Camera3D)
            properties["storageProperties"] = Properties(node);
        if (node is CanvasItem canvas)
        {
            properties["storageProperties"] = Properties(canvas);
            properties["canvasTransform"] = Value(canvas.GetGlobalTransformWithCanvas());
            properties["visible"] = canvas.IsVisibleInTree();
            if (canvas is Control control) properties["rect"] = Value(control.GetGlobalRect());
            if (canvas.Material is { } material) properties["material"] = ResourceState(material);
        }
        return new
        {
            path,
            parent = node.GetParent()?.GetPath().ToString(),
            type = node.GetClass().ToString(),
            viewport = node.GetViewport()?.GetPath().ToString(),
            metadata = Metadata(node),
            properties
        };
    }

    private object ResourceState(Resource resource)
    {
        var id = resource.GetInstanceId();
        if (!_renderResources.ContainsKey(id))
        {
            _renderResources[id] = new { building = true };
            var state = new Dictionary<string, object?>
            {
                ["id"] = id,
                ["type"] = resource.GetClass().ToString(),
                ["name"] = resource.ResourceName,
                ["metadata"] = Metadata(resource)
            };
            state["properties"] = Properties(resource);
            if (resource is Shader shader) state["program"] = shader.Code;
            if (resource is ShaderMaterial material)
                state["uniforms"] = material.Shader?.GetShaderUniformList().Select(item => item.AsGodotDictionary()).ToDictionary(
                    item => item["name"].AsString(), item => Value(material.GetShaderParameter(item["name"].AsString())));
            if (resource is Mesh mesh)
                state["surfaces"] = Enumerable.Range(0, mesh.GetSurfaceCount()).Select(index => new
                {
                    index,
                    format = mesh is ArrayMesh arrays ? arrays.SurfaceGetFormat(index).ToString() : "unobserved",
                    primitive = mesh is ArrayMesh topology ? topology.SurfaceGetPrimitiveType(index).ToString() : "unobserved",
                    arrays = mesh.SurfaceGetArrays(index).Select((value, slot) => new { slot = ((Mesh.ArrayType)slot).ToString(), data = Value(value) }).ToArray(),
                }).ToArray();
            if (resource is MultiMesh multimesh)
            {
                state["instanceCount"] = multimesh.InstanceCount;
                state["visibleInstanceCount"] = multimesh.VisibleInstanceCount;
                state["transformFormat"] = multimesh.TransformFormat.ToString();
                state["useColors"] = multimesh.UseColors;
                state["useCustomData"] = multimesh.UseCustomData;
                state["instanceBuffer"] = Value(multimesh.Buffer);
                state["mesh"] = multimesh.Mesh is { } geometry ? ResourceState(geometry) : null;
            }
            if (resource is Skin skin)
                state["binds"] = Enumerable.Range(0, skin.GetBindCount()).Select(index => new
                { index, bone = skin.GetBindBone(index), name = skin.GetBindName(index).ToString(), pose = Value(skin.GetBindPose(index)) }).ToArray();
            if (resource is Texture2D texture)
            {
                using var image = texture.GetImage();
                if (image is not null && !image.IsEmpty()) state["decodedImage"] = new
                { width = image.GetWidth(), height = image.GetHeight(), format = image.GetFormat().ToString(), bytes = _blobs!.Put(image.GetData()) };
                else _missing.Add("texture:" + id + ":readback");
            }
            _renderResources[id] = state;
        }
        return new { resource = id };
    }

    private Dictionary<string, object?> Properties(GodotObject value) => value.GetPropertyList()
        .Where(item => (item["usage"].AsInt64() & (long)PropertyUsageFlags.Storage) != 0 && item["name"].AsString() != "script")
        .ToDictionary(item => item["name"].AsString(), item => Value(value.Get(item["name"].AsString())));

    private Dictionary<string, object?> Metadata(GodotObject value)
    {
        var metadata = value.GetMetaList().ToDictionary(name => name.ToString(), name => Value(value.GetMeta(name)));
        foreach (var name in value.GetMetaList())
        {
            var content = value.GetMeta(name);
            if (name.ToString().Contains("unbound", StringComparison.Ordinal) || name.ToString().Contains("unresolved", StringComparison.Ordinal))
                _missing.Add(value.GetInstanceId() + ":" + name + "=" + content);
            if (content.VariantType == Variant.Type.String) ObserveForm(content.AsString());
        }
        return metadata;
    }

    private void ObserveForm(string text)
    {
        var split = text.LastIndexOf(':');
        if (split <= 0 || !uint.TryParse(text.AsSpan(split + 1), NumberStyles.HexNumber, CultureInfo.InvariantCulture, out var objectId)) return;
        if (_stack()?.TryGetWinner(new FalloutFormKey(text[..split], objectId), out var record) != true) return;
        var identity = record.Plugin.Path + ":" + record.HeaderOffset;
        if (!_records.ContainsKey(identity)) _records[identity] = (record, record.ReadDataForObservation());
    }

    internal static IReadOnlyDictionary<string, Variant> InstanceShaderParameters(GeometryInstance3D instance) =>
        RenderingServer.InstanceGeometryGetShaderParameterList(instance.GetInstance())
            .Select(property => property["name"].AsString())
            .ToDictionary(name => name, name => instance.GetInstanceShaderParameter(name), StringComparer.Ordinal);

    private object? Value(Variant value)
    {
        if (value.VariantType == Variant.Type.Nil) return null;
        if (value.VariantType == Variant.Type.Object)
        {
            var target = value.AsGodotObject();
            return target is Resource resource ? ResourceState(resource) : new { objectId = target?.GetInstanceId(), type = target?.GetClass().ToString() };
        }
        if (value.VariantType == Variant.Type.Array) return value.AsGodotArray().Select(Value).ToArray();
        if (value.VariantType == Variant.Type.Dictionary)
            return value.AsGodotDictionary().ToDictionary(pair => pair.Key.ToString(), pair => Value(pair.Value));
        var bytes = GD.VarToBytes(value);
        return new
        {
            type = value.VariantType.ToString(),
            display = bytes.Length <= 256 ? value.ToString() : $"{value.VariantType}: {bytes.Length} encoded bytes",
            encoding = "Godot-Variant-little-endian",
            bytes = bytes.Length <= 256 ? (object)Convert.ToBase64String(bytes) : _blobs!.Put(bytes)
        };
    }

    private object RecordState(FalloutPluginRecord record, ReadOnlyMemory<byte> data) => new
    {
        identity = record.FormKey.ToString(),
        record.Signature,
        record.RawFormId,
        record.Flags,
        record.FormVersion,
        plugin = record.Plugin.Path,
        record.HeaderOffset,
        record.DataOffset,
        record.StoredSize,
        record.IsCompressed,
        storage = DiskRange(record.Plugin.Path, record.HeaderOffset, checked(record.StoredSize + (int)(record.DataOffset - record.HeaderOffset))),
        decoded = _blobs!.Put(data.Span),
        evidence = "observed-read-or-current-winning-record-backfill",
    };

    private object DiskRange(string file, long offset, int length)
    {
        using var stream = new FileStream(file, FileMode.Open, System.IO.FileAccess.Read, FileShare.Read);
        stream.Position = offset;
        var bytes = new byte[length];
        stream.ReadExactly(bytes);
        return new { file, offset, length, bytes = _blobs!.Put(bytes), evidence = "disk-range-at-capture" };
    }

    private object? NifBlocks(string identity, ReadOnlyMemory<byte> bytes)
    {
        if (!identity.EndsWith(".nif", StringComparison.OrdinalIgnoreCase) && !identity.EndsWith(".kf", StringComparison.OrdinalIgnoreCase)) return null;
        try
        {
            var reads = new List<FalloutNifReadRange>();
            var source = FalloutNifFile.Read(bytes, reads.Add);
            var envelope = _blobs!.Put(JsonSerializer.SerializeToUtf8Bytes(reads, Json));
            var blocks = source.Blocks.Select(block =>
            {
                reads.Clear();
                string? error = null;
                try { source.ReadObject(block.Index); }
                catch (Exception failure) when (failure is InvalidDataException or NotSupportedException or OverflowException)
                {
                    error = failure.Message;
                    _missing.Add(identity + $":block-{block.Index}:decode:" + error);
                }
                var consumed = reads.Sum(read => read.Length);
                var skipped = reads.Where(read => read.Encoding == "skipped-uninterpreted").Sum(read => read.Length);
                if (consumed != block.Size || skipped != 0)
                    _missing.Add(identity + $":block-{block.Index}:uninterpreted-bytes={block.Size - consumed + skipped}");
                return new
                {
                    block.Index,
                    block.TypeName,
                    block.Offset,
                    block.Size,
                    bytes = _blobs.Put(bytes.Span.Slice(block.Offset, block.Size)),
                    fieldMap = _blobs.Put(JsonSerializer.SerializeToUtf8Bytes(reads, Json)),
                    fieldMapEncoding = "utf8-json:NIF-source-absolute-offset-length-and-reader-field",
                    consumed,
                    skipped,
                    unread = block.Size - consumed,
                    error,
                    runtimeUse = "format-consumption-only;field-to-render-or-gameplay-use-unverified",
                };
            }).ToArray();
            return new { envelope, blocks };
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException)
        {
            _missing.Add(identity + ":block-map:" + error.Message);
            return null;
        }
    }

    private static string? SourceModel(Node node)
    {
        for (Node? current = node; current is not null; current = current.GetParent())
            if (current.HasMeta("opennv_source_model")) return current.GetMeta("opennv_source_model").AsString();
        return null;
    }
    private static object? ProjectedBounds(MeshInstance3D mesh)
    {
        var camera = mesh.GetViewport().GetCamera3D();
        if (camera is null || !mesh.IsVisibleInTree()) return null;
        var bounds = ProjectedBounds(camera, mesh.GetAabb(), mesh.GlobalTransform);
        if (bounds is not { } rect) return null;
        return new
        {
            x = rect.Position.X,
            y = rect.Position.Y,
            width = rect.Size.X,
            height = rect.Size.Y,
            evidence = "near-clipped-static-AABB-candidate;occlusion-alpha-skinning-not-resolved"
        };
    }

    internal static Rect2? ProjectedBounds(Camera3D camera, Aabb bounds, Transform3D worldTransform)
    {
        // A room module can surround the camera while still contributing visible
        // walls. Clip the box's edges at the camera near plane before projection.
        var toCamera = camera.GetCameraTransform().AffineInverse();
        var points = new Vector3[8];
        var distances = new float[8];
        var clipped = new List<Vector3>(20);
        for (var index = 0; index < points.Length; index++)
        {
            var corner = bounds.Position + bounds.Size * new Vector3(
                index & 1, (index >> 1) & 1, (index >> 2) & 1);
            points[index] = worldTransform * corner;
            distances[index] = -(toCamera * points[index]).Z - camera.Near;
            if (distances[index] >= 0) clipped.Add(points[index]);
        }
        for (var index = 0; index < points.Length; index++)
        {
            for (var axis = 1; axis <= 4; axis <<= 1)
            {
                var other = index ^ axis;
                if (index >= other || (distances[index] >= 0) == (distances[other] >= 0)) continue;
                var fraction = distances[index] / (distances[index] - distances[other]);
                clipped.Add(points[index].Lerp(points[other], fraction));
            }
        }
        if (clipped.Count == 0) return null;
        var screen = clipped.Select(camera.UnprojectPosition).ToArray();
        return new Rect2(new Vector2(screen.Min(point => point.X), screen.Min(point => point.Y)),
            new Vector2(screen.Max(point => point.X) - screen.Min(point => point.X),
                screen.Max(point => point.Y) - screen.Min(point => point.Y)));
    }
    private static IEnumerable<Node> Walk(Node root)
    {
        yield return root;
        foreach (var child in root.GetChildren()) foreach (var node in Walk(child)) yield return node;
    }
    private static long Nanoseconds() => checked((long)(Stopwatch.GetTimestamp() * (1_000_000_000.0 / Stopwatch.Frequency)));
    public void Dispose() => SetEnabled(false);
}
