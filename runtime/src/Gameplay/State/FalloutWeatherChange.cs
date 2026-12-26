using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

/// <summary>One weather giving way to another, little by little, so that nobody ever sees the sky, the light or the haze jump.</summary>
internal sealed class FalloutWeatherChange
{
    /// <summary>How long it takes. The length is our own.</summary>
    private const float Seconds = 8;

    private float _passed = Seconds;

    internal FalloutWeatherLighting From { get; private set; }
    internal FalloutWeatherLighting To { get; private set; }

    internal FalloutWeatherChange(FalloutWeatherLighting weather) => From = To = weather;

    /// <summary>How much of the new weather is there. It starts and ends gently.</summary>
    internal float Share
    {
        get
        {
            var part = _passed / Seconds;
            return part * part * (3 - 2 * part);
        }
    }

    /// <summary>What the weather consists of at the moment, and how much there is of each.</summary>
    internal IEnumerable<(FalloutWeatherLighting Weather, float Share)> Parts => _passed >= Seconds ? [(To, 1)] : [(From, 1 - Share), (To, Share)];

    internal void Settle(FalloutWeatherLighting weather) => (From, To, _passed) = (weather, weather, Seconds);

    /// <summary>Goes on towards the weather there should be. One that comes while another is still arriving waits its turn.</summary>
    /// <returns>Whether anything looks different now.</returns>
    internal bool Advance(FalloutWeatherLighting weather, float seconds)
    {
        if (_passed < Seconds)
        {
            _passed = Math.Min(Seconds, _passed + seconds);
            return true;
        }
        if (weather.Form == To.Form) return false;
        (From, To, _passed) = (To, weather, 0);
        return true;
    }
}
