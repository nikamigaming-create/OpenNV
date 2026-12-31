using Godot;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.World.Actors;

internal partial class RuntimeNativeNpc
{
    private readonly Dictionary<string, List<(MeshInstance3D Mesh, int Index)>> _faceTargets = new(StringComparer.Ordinal);
    private readonly Dictionary<string, float> _faceWeights = new(StringComparer.Ordinal);
    private readonly Dictionary<string, float> _speechFaceWeights = new(StringComparer.Ordinal);
    private readonly Dictionary<string, float> _directedFaceWeights = new(StringComparer.Ordinal);
    private FalloutFaceBlink? _blink;
    internal float BlinkWeight => _blink?.Weight ?? 0;
    internal float FaceWeight(string name) => _faceWeights.GetValueOrDefault(name);

    internal object FaceState => new
    {
        owner = _faceTargets.Count == 0 ? "absent" : "owned-tri",
        targets = _faceTargets.Count,
        surfaces = _faceTargets.Values.SelectMany(value => value).Select(value => value.Mesh).Distinct().Count(),
        active = _faceWeights.Where(value => value.Value != 0).Select(value => new { target = value.Key, weight = value.Value }).ToArray(),
        blink = _blink is null ? null : new
        {
            _blink.Weight,
            _blink.Cycles,
            _blink.DelaySeconds,
            _blink.ElapsedSeconds,
            _blink.PendingTargets,
            _blink.Settings,
            owner = "owned-settings-facegen-queue",
            randomOwner = "opennv-stream-retail-phase-unmatched"
        },
        unbound = new[] { "expression-normal-updates", "head-eye-aiming", "matched-face-blend-timing" },
    };

    internal void ConfigureFaceAnimation(FalloutPluginStack records)
    {
        if (_blink is not null) throw new InvalidOperationException("Face animation is already configured.");
        if (!_faceTargets.ContainsKey("BlinkLeft") || !_faceTargets.ContainsKey("BlinkRight")) return;
        _blink = new(FalloutFaceBlinkSettings.Read(records), _aiRandom.NextUnitFloat);
    }

    internal bool HasSpeechShapes => _faceTargets.ContainsKey("Aah") && _faceTargets.ContainsKey("Oh");
    internal void AnimateSpeechEnvelope(Presentation.Speech.SpeechShape shape)
    {
        if (shape == default)
        {
            ClearSpeechFace();
            return;
        }
        void Set(string name, float value)
        {
            if (_faceTargets.ContainsKey(name)) _speechFaceWeights[name] = value;
        }
        Set("Aah", .45f * shape.Open);
        Set("Oh", .36f * shape.Round);
        Set("Ee", .27f * shape.Wide);
        Set("FV", .48f * shape.Friction);
        PublishFace();
    }

    /// <summary>Whether this face can take every one of these shapes.</summary>
    internal bool HasFaceShapes(IEnumerable<string> names) => names.All(_faceTargets.ContainsKey);

    /// <summary>Sets the mouth to exactly these shapes.</summary>
    internal void ShapeMouth(ReadOnlySpan<(string Shape, float Weight)> shapes)
    {
        _speechFaceWeights.Clear();
        foreach (var (shape, weight) in shapes) _speechFaceWeights[shape] = weight;
        PublishFace();
    }

    /// <summary>
    /// A recorded performance can supply its own eyelid and expression cues. Keep the
    /// procedural state advancing underneath and release it by passing an empty span.
    /// </summary>
    internal void DirectFace(ReadOnlySpan<(string Shape, float Weight)> shapes)
    {
        if (_directedFaceWeights.Count == 0 && shapes.IsEmpty) return;
        _directedFaceWeights.Clear();
        foreach (var (shape, value) in shapes)
        {
            if (!(value >= 0 && value <= 1)) throw new InvalidDataException("Invalid directed face weight.");
            if (_faceTargets.ContainsKey(shape)) _directedFaceWeights.Add(shape, value);
        }
        PublishFace();
    }

    private const float ExpressionChangePerSecond = 1.6f;
    private readonly Dictionary<string, (float Shown, float Wanted)> _expression = new(StringComparer.Ordinal);

    /// <summary>What the face shows beside what it says. It changes from one expression to the next over a moment.</summary>
    internal void Express(IReadOnlyDictionary<string, float> expression)
    {
        foreach (var shape in _expression.Keys.ToArray()) _expression[shape] = _expression[shape] with { Wanted = 0 };
        foreach (var (shape, weight) in expression)
            if (_faceTargets.ContainsKey(shape)) _expression[shape] = _expression.GetValueOrDefault(shape) with { Wanted = weight };
    }

    private void AdvanceExpression(double delta)
    {
        var step = (float)delta * ExpressionChangePerSecond;
        foreach (var (shape, (shown, wanted)) in _expression)
            if (shown != wanted) _expression[shape] = (Mathf.MoveToward(shown, wanted, step), wanted);
    }

    internal void AdvanceFaceAnimation(double delta)
    {
        AdvanceExpression(delta);
        var lookDown = Skeleton.NamedMorphWeights.Where(value => value.Name == "LookDown")
            .Select(value => value.Weight).DefaultIfEmpty(0).Max();
        _blink?.Advance(delta, lookDown);
        PublishFace();
    }

    // What the face is to look like, and which of its shapes the bones ask for. Both are kept only to be filled again for every frame.
    private readonly Dictionary<string, float> _wantedFace = new(StringComparer.Ordinal), _boneFace = new(StringComparer.Ordinal);

    private void PublishFace()
    {
        _wantedFace.Clear();
        _boneFace.Clear();
        // Whatever was shown before and is not asked for any more goes back.
        foreach (var name in _faceWeights.Keys) _wantedFace[name] = 0;
        foreach (var (name, (shown, _)) in _expression) _wantedFace[name] = shown;
        foreach (var (name, weight) in _speechFaceWeights) _wantedFace[name] = weight;
        if (_blink is not null) _wantedFace["BlinkLeft"] = _wantedFace["BlinkRight"] = _blink.Weight;
        foreach (var (name, weight) in _directedFaceWeights) _wantedFace[name] = weight;
        // Native FaceGen copies the procedural channel group, then applies
        // nonzero authored animation channels at their full selected weight.
        foreach (var (_, name, weight) in Skeleton.NamedMorphWeights)
        {
            if (weight == 0 || !_faceTargets.ContainsKey(name)) continue;
            if (!_boneFace.TryAdd(name, weight) && _boneFace[name] != weight)
                throw new NotSupportedException($"Face target {name} has competing source morph owners.");
            _wantedFace[name] = weight;
        }
        foreach (var (name, weight) in _wantedFace)
        {
            if (!float.IsFinite(weight)) throw new InvalidDataException("Face publication contains a non-finite weight.");
            if (_faceWeights.TryGetValue(name, out var shown) && shown == weight) continue;
            foreach (var (mesh, target) in _faceTargets.GetValueOrDefault(name) ?? []) mesh.SetBlendShapeValue(target, weight);
            _faceWeights[name] = weight;
        }
    }

    private void BindFaceTargets()
    {
        _faceTargets.Clear();
        foreach (var (name, bindings) in FaceTargets(Parts)) _faceTargets.Add(name, bindings);
    }

    private static Dictionary<string, List<(MeshInstance3D Mesh, int Index)>> FaceTargets(IEnumerable<OpenNV.Runtime.Formats.Gamebryo.RuntimeNativeNifScene> parts)
    {
        var result = new Dictionary<string, List<(MeshInstance3D Mesh, int Index)>>(StringComparer.Ordinal);
        foreach (var surface in parts.SelectMany(part => part.Root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()))
        {
            if (surface.Mesh is not ArrayMesh mesh) continue;
            for (var index = 0; index < mesh.GetBlendShapeCount(); index++)
            {
                var name = mesh.GetBlendShapeName(index).ToString();
                if (!result.TryGetValue(name, out var bindings)) result.Add(name, bindings = []);
                bindings.Add((surface, index));
            }
        }
        return result;
    }

    private bool _mouthless;
    internal void ValidateSpeechFace(FaceGenLipConfiguration configuration)
    {
        // A closed helmet has no mouth to move, and its wearer still speaks.
        if (_mouthless) return;
        foreach (var name in configuration.MorphTargetNames.OfType<string>().Distinct(StringComparer.Ordinal))
            if (!_faceTargets.ContainsKey(name))
            {
                _mouthless = true;
                GD.Print($"OPENNV_SPEECH_FACE_ABSENT speaker={Appearance.Reference} target={name}");
                return;
            }
    }

    internal void ApplySpeechFace(FaceGenLipConfiguration configuration, IReadOnlyList<float> values)
    {
        if (values.Count != configuration.TargetNames.Length) throw new InvalidDataException("LIP target count changed after binding.");
        for (var index = 0; index < values.Count; index++)
        {
            if (configuration.MorphTargetNames[index] is not { } name) continue;
            var value = values[index];
            if (!float.IsFinite(value)) throw new InvalidDataException("LIP face weight is non-finite.");
            _speechFaceWeights[name] = value;
        }
        PublishFace();
    }

    internal void ClearSpeechFace()
    {
        _speechFaceWeights.Clear();
        PublishFace();
    }
}
