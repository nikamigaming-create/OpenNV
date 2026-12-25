using Godot;

namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>
/// The lamps that rays are followed to: those nearest to the eye. Each keeps its number while it is one of them and carries it into the
/// materials, which cannot otherwise tell one lamp from another.
/// </summary>
internal sealed class NativeRayLamps
{
    private const ulong ChooseEveryMilliseconds = 150;
    private const float FirstMark = 8, NoMark = .5f, Reach = 60;
    private readonly OmniLight3D?[] _numbers = new OmniLight3D?[NativeRayProgram.Lamps];
    private readonly Vector4[] _places = new Vector4[NativeRayProgram.Lamps];
    private ulong _next;

    /// <summary>Where each of them is now and how far it shines, by number.</summary>
    internal Vector4[] Around(Vector3 eye)
    {
        if (Time.GetTicksMsec() >= _next) { _next = Time.GetTicksMsec() + ChooseEveryMilliseconds; Choose(eye); }
        for (var number = 0; number < _numbers.Length; number++)
        {
            var lamp = _numbers[number];
            if (lamp is null || !GodotObject.IsInstanceValid(lamp) || !lamp.IsInsideTree()) { _numbers[number] = null; _places[number] = Vector4.Zero; continue; }
            var at = lamp.GlobalPosition; _places[number] = new(at.X, at.Y, at.Z, LampShadows.KeptInByWalls(lamp) ? lamp.OmniRange : -lamp.OmniRange);
        }
        return [.. _places];
    }

    private void Choose(Vector3 eye)
    {
        var nearest = LampShadows.Burning(eye, Reach).Take(_numbers.Length).ToHashSet();
        for (var number = 0; number < _numbers.Length; number++)
            if (_numbers[number] is { } lamp && !nearest.Remove(lamp)) Release(number);
        foreach (var lamp in nearest)
        {
            LampShadows.LookAround(lamp);
            var free = Array.IndexOf(_numbers, null);
            _numbers[free] = lamp; lamp.LightSpecular = FirstMark + free;
        }
    }

    private void Release(int number)
    {
        if (_numbers[number] is { } lamp && GodotObject.IsInstanceValid(lamp)) lamp.LightSpecular = NoMark;
        _numbers[number] = null;
    }

    internal void Clear()
    {
        for (var number = 0; number < _numbers.Length; number++) Release(number);
    }
}
