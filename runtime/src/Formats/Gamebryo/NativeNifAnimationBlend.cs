using Godot;

namespace OpenNV.Runtime.Formats.Gamebryo;

/// <summary>Reusable per-skeleton layer reduction; no channel lists or per-bone objects.</summary>
internal sealed class NativeNifAnimationBlend(int boneCount)
{
    internal struct Scalar
    {
        internal RuntimeNifScalarBinding Binding;
        internal FalloutNifBlendWeights Weights;
        internal float Value, Weight;
        internal void Add(float value, float weight)
        {
            Value += value * weight;
            Weight += weight;
        }
    }

    internal struct Bone
    {
        internal bool Active;
        internal byte Priority;
        internal Vector3 Position;
        internal Vector4 Rotation;
        internal Quaternion? Hemisphere;
        internal float PositionWeight, RotationWeight, Scale, ScaleWeight;
        internal FalloutNifBlendWeights Weights;

        // Below this a float loses its digits one by one.
        private const float LeastWeight = 1.18e-38f;

        /// <summary>
        /// The mean turn. The weight is divided out before the length is taken: at the last moment of an ease the weights are so small that
        /// their squares are nothing, and a turn divided by nothing is none.
        /// </summary>
        internal readonly Quaternion? MeanRotation
        {
            get
            {
                if (RotationWeight < LeastWeight) return null;
                var mean = Rotation / RotationWeight;
                return new Quaternion(mean.X, mean.Y, mean.Z, mean.W).Normalized();
            }
        }

        internal void Add(FalloutNifAnimationSample sample, float weight)
        {
            if (sample.Translation is { } translation)
            {
                Position += GamebryoCoordinate.ConvertVector(new(translation.X, translation.Y, translation.Z)) * weight;
                PositionWeight += weight;
            }
            if (sample.Rotation is { } rotation)
            {
                var quaternion = new Quaternion(rotation.X, rotation.Z, -rotation.Y, rotation.W).Normalized();
                Hemisphere ??= quaternion;
                if (Hemisphere.Value.Dot(quaternion) < 0) quaternion = -quaternion;
                Rotation += new Vector4(quaternion.X, quaternion.Y, quaternion.Z, quaternion.W) * weight;
                RotationWeight += weight;
            }
            if (sample.Scale is { } scale)
            {
                Scale += scale * weight;
                ScaleWeight += weight;
            }
        }
    }

    internal Bone[] Bones { get; } = new Bone[boneCount];
    internal Dictionary<FalloutNifScalarTarget, Scalar> Scalars { get; } = [];
    private (RuntimeNativeNifAnimation Animation, float Time, float Ease)[] _layers = [];
    internal Span<(RuntimeNativeNifAnimation Animation, float Time, float Ease)> LayerScratch(int count)
    {
        if (_layers.Length < count) Array.Resize(ref _layers, Math.Max(count, _layers.Length * 2));
        return _layers.AsSpan(0, count);
    }
    internal void Clear()
    {
        Array.Clear(Bones);
        Scalars.Clear();
    }
    internal void Publish(RuntimeNativeNifSkeleton skeleton)
    {
        for (var index = 0; index < Bones.Length; index++)
        {
            ref var bone = ref Bones[index];
            if (!bone.Active) continue;
            if (bone.PositionWeight > 0)
                skeleton.Node.SetBonePosePosition(index, bone.Position / bone.PositionWeight * skeleton.UnitsToMetres);
            if (bone.MeanRotation is { } rotation) skeleton.Node.SetBonePoseRotation(index, rotation);
            if (bone.ScaleWeight > 0) skeleton.Node.SetBonePoseScale(index, Vector3.One * (bone.Scale / bone.ScaleWeight));
        }
    }
}
