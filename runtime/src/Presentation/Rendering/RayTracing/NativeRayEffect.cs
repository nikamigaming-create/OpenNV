using OpenNV.Runtime.SceneGraph;
using System.Runtime.InteropServices;
using Godot;

namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>What the main thread knows of the light in one frame. It is handed to the render thread whole.</summary>
internal sealed record NativeRayFrame(Vector3 TowardSun, float SunWidth, Vector4 Full, Vector4 Bounds, IReadOnlyList<Vector4> Lamps, int Share, int LampShare);

/// <summary>
/// Follows the rays of one picture, once its depth is known and before anything is lit: toward the sun, into the open sky and to the lamps.
/// The answers are two small pictures that every lit surface reads. It lives on the render thread.
/// </summary>
internal sealed partial class NativeRayEffect : CompositorEffect
{
    private const int SunAndSky = 0, Smoothing = 1, ToLamps = 2;
    private const int ParameterFloats = 16 + 5 * 4 + NativeRayProgram.Lamps * 4;
    private static readonly StringName SeenName = "opennv_ray_seen", LampsName = "opennv_ray_lamps";
    private readonly NativeRayScene _place = null!;
    private readonly Texture2Drd _seen = new(), _lamps = new();
    private readonly List<Rid> _views = [];
    private NativeRayFrame? _frame;
    private Rid _shader, _pipeline, _sampler;
    private volatile bool _failed;
    // The render thread writes into one set of pictures and surfaces read from one. They differ only until the next frame begins.
    private volatile NativeRayPictures? _written, _read;

    public NativeRayEffect() { }

    internal NativeRayEffect(NativeRayScene place)
    {
        _place = place;
        EffectCallbackType = EffectCallbackTypeEnum.PreOpaque;
        AccessResolvedDepth = true;
        Enabled = true;
    }

    /// <summary>
    /// The pictures that surfaces read in the frame that is about to begin, or nothing while there are none. Other pictures take the place of
    /// the old ones here and nowhere else: in the midst of a frame everything that is still to be drawn would lose what it reads.
    /// </summary>
    internal NativeRayPictures? Hang()
    {
        if (_failed) return null;
        if (_written is not { } written || ReferenceEquals(written, _read)) return _read;
        var before = _read;
        _seen.TextureRdRid = written.Seen;
        _lamps.TextureRdRid = written.Lamps;
        RenderingServer.GlobalShaderParameterSet(SeenName, _seen);
        RenderingServer.GlobalShaderParameterSet(LampsName, _lamps);
        _read = written;
        if (before is not null) RenderingServer.CallOnRenderThread(Callable.From(before.Free));
        return written;
    }

    internal void Follow(NativeRayFrame frame) => Volatile.Write(ref _frame, frame);

    public override void _RenderCallback(int effectCallbackType, RenderData renderData)
    {
        if (_failed || !Enabled || Volatile.Read(ref _frame) is not { } frame) return;
        // Where there is only one of the two it stands in for the other: nothing in it is of the kind that is looked for there.
        Rid near = _place.NearWorld.Id, land = _place.Land?.Id ?? default;
        if (!near.IsValid) near = land; else if (!land.IsValid) land = near;
        if (!near.IsValid) return;
        try
        {
            var device = RenderingServer.GetRenderingDevice();
            Prepare(device);
            using var buffers = (RenderSceneBuffersRD)renderData.GetRenderSceneBuffers();
            using var scene = renderData.GetRenderSceneData();
            var size = buffers.GetInternalSize();
            var eyes = (int)buffers.GetViewCount();
            if (size.X <= 0 || size.Y <= 0) return;
            var pictures = PicturesFor(device, new(size, eyes, frame.Share, frame.LampShare));
            for (var eye = 0; eye < eyes; eye++)
            {
                Describe(device, eye, frame, scene, size);
                var depth = buffers.GetDepthLayer((uint)eye);
                // The first pass has no picture of its own to read yet; the depth stands in for it.
                Dispatch(device, SunAndSky, eye, size, frame.Share, 0, near, land, depth, depth, pictures.Raw);
                Dispatch(device, Smoothing, eye, size, frame.Share, 0, near, land, depth, pictures.Raw, pictures.Seen);
                Dispatch(device, ToLamps, eye, size, frame.LampShare, frame.Lamps.Count, near, land, depth, depth, pictures.Lamps);
            }
        }
        catch (Exception error)
        {
            _failed = true;
            GD.PushError($"OPENNV_RAYS_DIVERGENCE {error.Message}");
            Callable.From(NativeRayScene.GiveUp).CallDeferred();
        }
    }

    private NativeRayPictures PicturesFor(RenderingDevice device, NativeRayPictures.Shape shape)
    {
        if (_written is { } standing && standing.Of == shape) return standing;
        // Whatever nobody has begun to read can go at once.
        if (_written is { } unread && !ReferenceEquals(unread, _read)) unread.Free();
        return _written = new NativeRayPictures(device, shape);
    }

    private void Describe(RenderingDevice device, int eye, NativeRayFrame frame, RenderSceneData scene, Vector2I size)
    {
        // This lens gives depth as it is stored: one at the eye, nothing at the horizon.
        var lens = scene.GetViewProjection((uint)eye);
        var stands = scene.GetCamTransform();
        var back = new Projection(stands) * lens.Inverse();
        var values = new Vector4[ParameterFloats / 4];
        for (var column = 0; column < 4; column++) values[column] = back[column];
        values[4] = new(stands.Origin.X, stands.Origin.Y, stands.Origin.Z, lens.Y.Y < 0 ? 1 : -1);
        values[5] = new(frame.TowardSun.X, frame.TowardSun.Y, frame.TowardSun.Z, frame.SunWidth);
        values[6] = new(lens.W.Z, lens.Z.Z, size.X, size.Y);
        values[7] = frame.Full;
        values[8] = frame.Bounds;
        for (var lamp = 0; lamp < frame.Lamps.Count; lamp++) values[9 + lamp] = frame.Lamps[lamp];
        var bytes = MemoryMarshal.AsBytes(values.AsSpan());
        if (_views.Count <= eye) _views.Add(device.UniformBufferCreate((uint)bytes.Length, bytes));
        else device.BufferUpdate(_views[eye], 0, (uint)bytes.Length, bytes);
    }

    private void Dispatch(RenderingDevice device, int pass, int eye, Vector2I size, int share, int lamps, Rid near, Rid land, Rid depth, Rid read, Rid write)
    {
        var answers = NativeRayPictures.Answers(size, share);
        var set = UniformSetCacheRD.GetCache(_shader, 0,
        [
            Bind(0, RenderingDevice.UniformType.AccelerationStructure, near),
            Bind(1, RenderingDevice.UniformType.SamplerWithTexture, _sampler, depth),
            Bind(2, RenderingDevice.UniformType.SamplerWithTexture, _sampler, read),
            Bind(3, RenderingDevice.UniformType.Image, write),
            Bind(4, RenderingDevice.UniformType.UniformBuffer, _views[eye]),
            Bind(5, RenderingDevice.UniformType.AccelerationStructure, land)
        ]);
        var list = device.ComputeListBegin();
        device.ComputeListBindComputePipeline(list, _pipeline);
        device.ComputeListBindUniformSet(list, set, 0);
        device.ComputeListSetPushConstant(list, MemoryMarshal.AsBytes<int>([pass, share, eye * answers.X, lamps]), 16);
        device.ComputeListDispatch(list, Groups(answers.X), Groups(answers.Y), 1);
        device.ComputeListEnd();
    }

    private static uint Groups(int dots) => (uint)((dots + NativeRayProgram.GroupSide - 1) / NativeRayProgram.GroupSide);

    private static RDUniform Bind(int binding, RenderingDevice.UniformType type, params ReadOnlySpan<Rid> ids)
    {
        var uniform = new RDUniform { Binding = binding, UniformType = type };
        foreach (var id in ids) uniform.AddId(id);
        return NativeHold.Keep(uniform);
    }

    private void Prepare(RenderingDevice device)
    {
        if (_pipeline.IsValid) return;
        using var source = new RDShaderSource { Language = RenderingDevice.ShaderLanguage.Glsl, SourceCompute = NativeRayProgram.Tracing };
        using var compiled = device.ShaderCompileSpirVFromSource(source);
        if (compiled.CompileErrorCompute is { Length: > 0 } fault) throw new InvalidOperationException(fault);
        _shader = device.ShaderCreateFromSpirV(compiled, "OpenNV_Rays");
        _pipeline = device.ComputePipelineCreate(_shader, NativeHold.Keep(new Godot.Collections.Array<RDPipelineSpecializationConstant>()));
        using var state = new RDSamplerState();
        _sampler = device.SamplerCreate(state);
    }

    /// <summary>The place is gone; nothing reads its light any more.</summary>
    internal void Retire()
    {
        Enabled = false;
        _failed = true;
        RenderingServer.CallOnRenderThread(Callable.From(() =>
        {
            _seen.TextureRdRid = _lamps.TextureRdRid = default;
            if (!ReferenceEquals(_written, _read)) _written?.Free();
            _read?.Free();
            _written = _read = null;
            if (RenderingServer.GetRenderingDevice() is not { } device) return;
            foreach (var rid in _views.Append(_pipeline).Append(_shader).Append(_sampler)) if (rid.IsValid) device.FreeRid(rid);
            _views.Clear();
            _pipeline = _shader = _sampler = default;
        }));
    }
}
