using Godot;

namespace OpenNV.Runtime.Presentation.Rendering.RayTracing;

/// <summary>
/// The lamps that rays are followed to: those nearest to the eye. Each keeps its number while it is one of them and carries it into the
/// materials, which cannot otherwise tell one lamp from another. Behind the number stands how far its shadows have come in.
/// </summary>
internal sealed class NativeRayLamps
{
    private const ulong ChooseEveryMilliseconds = 150;
    // The largest part behind a number stays well below the next one.
    private const float FirstMark = 8, WholePart = .9f, NoMark = .5f, Reach = 60, FadeSeconds = .4f;

    private sealed class Followed(OmniLight3D lamp)
    {
        internal OmniLight3D Lamp { get; } = lamp;
        internal bool Wanted { get; set; } = true;
        internal float Shown { get; set; }
    }

    private readonly Followed?[] _numbers = new Followed?[NativeRayProgram.Lamps];
    private ulong _next, _before;

    /// <summary>Where each of them is now and how far it shines, by number.</summary>
    internal Vector4[] Around(Vector3 eye)
    {
        var now = Time.GetTicksMsec();
        var step = Math.Min(now - _before, 100) / 1000f / FadeSeconds;
        _before = now;
        if (now >= _next)
        {
            _next = now + ChooseEveryMilliseconds;
            Choose(eye);
        }
        var places = new Vector4[_numbers.Length];
        for (var number = 0; number < _numbers.Length; number++)
        {
            if (_numbers[number] is not { } followed) continue;
            var lamp = followed.Lamp;
            if (!GodotObject.IsInstanceValid(lamp) || !lamp.IsInsideTree())
            {
                _numbers[number] = null;
                continue;
            }
            followed.Shown = Mathf.MoveToward(followed.Shown, followed.Wanted ? 1 : 0, step);
            if (!followed.Wanted && followed.Shown == 0)
            {
                Release(number);
                continue;
            }
            lamp.LightSpecular = FirstMark + number + followed.Shown * WholePart;
            var at = lamp.GlobalPosition;
            places[number] = new(at.X, at.Y, at.Z, LampShadows.KeptInByWalls(lamp) ? lamp.OmniRange : -lamp.OmniRange);
        }
        return places;
    }

    // One that has a number keeps it until another is clearly nearer. A new one waits until a number is free.
    private void Choose(Vector3 eye)
    {
        var followed = _numbers.OfType<Followed>().Where(one => one.Wanted).Select(one => one.Lamp).ToHashSet();
        var nearest = LampShadows.Burning(eye, Reach, followed).Take(_numbers.Length).ToList();
        foreach (var one in _numbers.OfType<Followed>()) one.Wanted = nearest.Remove(one.Lamp);
        foreach (var lamp in nearest)
        {
            var free = Array.IndexOf(_numbers, null);
            if (free < 0) return;
            LampShadows.LookAround(lamp);
            _numbers[free] = new(lamp);
        }
    }

    private void Release(int number)
    {
        if (_numbers[number] is { Lamp: var lamp } && GodotObject.IsInstanceValid(lamp)) lamp.LightSpecular = NoMark;
        _numbers[number] = null;
    }

    internal void Clear()
    {
        for (var number = 0; number < _numbers.Length; number++) Release(number);
    }
}
